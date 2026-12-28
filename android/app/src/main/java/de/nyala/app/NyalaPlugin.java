package de.nyala.app;

import android.Manifest;
import android.app.Activity;
import android.app.NotificationManager;
import android.content.Intent;
import android.hardware.biometrics.BiometricManager;
import android.hardware.biometrics.BiometricPrompt;
import android.net.Uri;
import android.os.Build;
import android.os.CancellationSignal;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.provider.DocumentsContract;
import android.util.Base64;
import android.view.WindowManager;
import android.view.accessibility.AccessibilityManager;
import androidx.activity.result.ActivityResult;
import com.getcapacitor.JSObject;
import com.getcapacitor.PermissionState;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.ActivityCallback;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.getcapacitor.annotation.Permission;
import com.getcapacitor.annotation.PermissionCallback;
import java.io.IOException;
import java.io.OutputStream;
import java.lang.ref.WeakReference;
import java.util.concurrent.Executor;
import java.util.concurrent.atomic.AtomicBoolean;
import org.json.JSONArray;

/** Alles, was die Web-App nicht selbst kann. Gegenstück: quelle/nativ.js */
@CapacitorPlugin(
    name = "Nyala",
    permissions = { @Permission(alias = "nachricht", strings = { Manifest.permission.POST_NOTIFICATIONS }) }
)
public class NyalaPlugin extends Plugin {

    private static WeakReference<NyalaPlugin> laufend = new WeakReference<>(null);

    private Film film;
    private boolean draussen;
    private OutputStream strom;
    private Uri datei;

    @Override
    public void load() {
        laufend = new WeakReference<>(this);
        film = new Film(getContext());
    }

    /** Aus einer Nachricht wurde etwas abgehakt, während die App noch läuft */
    static void hakenGesetzt() {
        NyalaPlugin p = laufend.get();
        if (p != null) p.notifyListeners("haken", new JSObject());
    }

    @Override
    protected void handleOnNewIntent(Intent intent) {
        super.handleOnNewIntent(intent);
        String ziel = intent == null ? null : intent.getStringExtra("ziel");
        // Aus der App-Übersicht wieder geöffnet: Android schickt dann die alte Nachricht noch einmal mit
        if (ziel == null || (intent.getFlags() & Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY) != 0) return;
        intent.removeExtra("ziel");
        notifyListeners("oeffne", new JSObject().put("ziel", ziel), true);
    }

    @Override
    protected void handleOnResume() {
        super.handleOnResume();
        Erinnerung.wegraeumen(getContext());
        Erinnerung.naechsteStellen(getContext());
        draussen = false;
    }

    /** Im Hintergrund entsteht kein Film. Nur die Auswahl von Android beim Speichern und Teilen zählt nicht als Verlassen */
    @Override
    protected void handleOnStop() {
        super.handleOnStop();
        if (draussen) return;
        film.halt();
        notifyListeners("film", new JSObject().put("weg", true));
    }

    @Override
    protected void handleOnDestroy() {
        if (laufend.get() == this) laufend.clear();
        dateiSchliessen(false);
        film.halt();
        film.arbeit.shutdown();
        super.handleOnDestroy();
    }

    @PluginMethod
    public void bereit(PluginCall call) {
        Activity a = getActivity();
        if (a instanceof MainActivity) ((MainActivity) a).seiteSteht = true;
        call.resolve();
    }

    @PluginMethod
    public void info(PluginCall call) {
        // Mit TalkBack bleibt oben auf „Heute“ alles an seinem Platz
        AccessibilityManager m = getContext().getSystemService(AccessibilityManager.class);
        boolean vorlesen = m != null && m.isTouchExplorationEnabled();
        call.resolve(new JSObject().put("finger", fingerEingerichtet()).put("vorlesen", vorlesen));
    }

    /* Erinnerungen */

    @PluginMethod
    public void plan(PluginCall call) {
        try {
            Erinnerung.plan(getContext(), new JSONArray(call.getString("liste", "[]")));
            call.resolve();
        } catch (Exception e) {
            call.reject("plan", e);
        }
    }

    @PluginMethod
    public void erlaubnis(PluginCall call) {
        if (Build.VERSION.SDK_INT >= 33 && getPermissionState("nachricht") != PermissionState.GRANTED) {
            requestPermissionForAlias("nachricht", call, "erlaubnisDa");
        } else {
            erlaubnisDa(call);
        }
    }

    @PermissionCallback
    private void erlaubnisDa(PluginCall call) {
        NotificationManager m = getContext().getSystemService(NotificationManager.class);
        call.resolve(new JSObject().put("ok", m.areNotificationsEnabled()));
    }

    @PluginMethod
    public void abholen(PluginCall call) {
        call.resolve(new JSObject().put("liste", Erinnerung.haken(getContext())));
    }

    @PluginMethod
    public void abgeholt(PluginCall call) {
        JSONArray nr = call.getArray("nr");
        if (nr != null && Erinnerung.hakenWeg(getContext(), nr)) call.resolve();
        else call.reject("abgeholt");
    }

    /* Schutz */

    @PluginMethod
    public void geheim(PluginCall call) {
        boolean an = Boolean.TRUE.equals(call.getBoolean("an", false));
        Erinnerung.ablage(getContext()).edit().putBoolean("geheim", an).apply();
        getActivity().runOnUiThread(() -> {
            if (an) getActivity().getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
            else getActivity().getWindow().clearFlags(WindowManager.LayoutParams.FLAG_SECURE);
        });
        call.resolve();
    }

    private boolean fingerEingerichtet() {
        if (Build.VERSION.SDK_INT < 29) return false;
        BiometricManager m = getContext().getSystemService(BiometricManager.class);
        if (m == null) return false;
        int r = Build.VERSION.SDK_INT >= 30 ? m.canAuthenticate(BiometricManager.Authenticators.BIOMETRIC_STRONG) : m.canAuthenticate();
        return r == BiometricManager.BIOMETRIC_SUCCESS;
    }

    @PluginMethod
    public void finger(PluginCall call) {
        if (!fingerEingerichtet()) {
            call.resolve(new JSObject().put("ok", false));
            return;
        }
        final AtomicBoolean fertig = new AtomicBoolean(false);
        getActivity().runOnUiThread(() -> {
            Executor ui = getContext().getMainExecutor();
            BiometricPrompt.Builder b = new BiometricPrompt.Builder(getActivity())
                .setTitle(call.getString("titel", "Nyala"))
                .setNegativeButton(call.getString("pin", "PIN"), ui, (d, w) -> antworte(call, fertig, false));
            if (Build.VERSION.SDK_INT >= 30) b.setAllowedAuthenticators(BiometricManager.Authenticators.BIOMETRIC_STRONG);
            b.build().authenticate(new CancellationSignal(), ui, new BiometricPrompt.AuthenticationCallback() {
                @Override
                public void onAuthenticationSucceeded(BiometricPrompt.AuthenticationResult r) {
                    antworte(call, fertig, true);
                }

                @Override
                public void onAuthenticationError(int code, CharSequence text) {
                    antworte(call, fertig, false);
                }
            });
        });
    }

    private static void antworte(PluginCall call, AtomicBoolean fertig, boolean ok) {
        if (fertig.compareAndSet(false, true)) call.resolve(new JSObject().put("ok", ok));
    }

    /* Vibration */

    @PluginMethod
    public void impuls(PluginCall call) {
        Vibrator v = getContext().getSystemService(Vibrator.class);
        if (v != null && v.hasVibrator()) {
            if ("voll".equals(call.getString("art"))) v.vibrate(VibrationEffect.createWaveform(new long[] { 0, 16, 70, 26 }, -1));
            else if (Build.VERSION.SDK_INT >= 29) v.vibrate(VibrationEffect.createPredefined(VibrationEffect.EFFECT_CLICK));
            else v.vibrate(VibrationEffect.createOneShot(11, VibrationEffect.DEFAULT_AMPLITUDE));
        }
        call.resolve();
    }

    /* Sicherung: Du wählst den Ort, die Datei kommt in Stücken an */

    @PluginMethod
    public void dateiNeu(PluginCall call) {
        dateiSchliessen(false);
        Intent i = new Intent(Intent.ACTION_CREATE_DOCUMENT)
            .addCategory(Intent.CATEGORY_OPENABLE)
            .setType("application/json")
            .putExtra(Intent.EXTRA_TITLE, call.getString("name", "nyala.json"));
        startActivityForResult(call, i, "dateiGewaehlt");
    }

    @ActivityCallback
    private void dateiGewaehlt(PluginCall call, ActivityResult r) {
        if (call == null) return;
        Uri u = r.getResultCode() == Activity.RESULT_OK && r.getData() != null ? r.getData().getData() : null;
        if (u == null) {
            call.resolve(new JSObject().put("ok", false));
            return;
        }
        try {
            strom = getContext().getContentResolver().openOutputStream(u, "wt");
            datei = u;
            if (strom == null) throw new IOException("kein Zugriff");
            call.resolve(new JSObject().put("ok", true));
        } catch (Exception e) {
            dateiSchliessen(false);
            call.reject("datei", e);
        }
    }

    @PluginMethod
    public void dateiTeil(PluginCall call) {
        try {
            if (strom == null) throw new IOException("keine Datei offen");
            strom.write(Base64.decode(call.getString("d", ""), Base64.DEFAULT));
            call.resolve();
        } catch (Exception e) {
            call.reject("datei", e);
        }
    }

    @PluginMethod
    public void dateiEnde(PluginCall call) {
        boolean gut = Boolean.TRUE.equals(call.getBoolean("gut", false));
        if (dateiSchliessen(gut) || !gut) call.resolve();
        else call.reject("datei");
    }

    /** Schließt die Datei. Eine halbe Sicherung bleibt nicht liegen */
    private synchronized boolean dateiSchliessen(boolean gut) {
        OutputStream s = strom;
        Uri u = datei;
        strom = null;
        datei = null;
        if (s == null && u == null) return false;
        boolean ok = gut && s != null;
        try {
            if (s != null) {
                s.flush();
                s.close();
            }
        } catch (IOException e) {
            ok = false;
        }
        if (!ok && u != null) {
            try {
                DocumentsContract.deleteDocument(getContext().getContentResolver(), u);
            } catch (Exception e) {
                // Nicht jeder Speicherort erlaubt das Löschen
            }
        }
        return ok;
    }

    /* Film: Die App schickt fertige Bildebenen und die Liste der Einzelbilder. Gegenstück: quelle/film.js */

    @PluginMethod
    public void filmNeu(PluginCall call) {
        try {
            film.neu();
            call.resolve();
        } catch (Exception e) {
            call.reject("voll".equals(e.getMessage()) ? "voll" : "film");
        }
    }

    @PluginMethod
    public void filmEbene(PluginCall call) {
        try {
            film.ebene("jpg".equals(call.getString("art")), Base64.decode(call.getString("d", ""), Base64.DEFAULT));
            call.resolve();
        } catch (Exception e) {
            call.reject("film");
        }
    }

    @PluginMethod
    public void filmStart(PluginCall call) {
        if (film.laeuft) {
            call.reject("laeuft");
            return;
        }
        film.laeuft = true;
        final int nr = film.jetzt();
        film.arbeit.execute(() -> {
            long t = android.os.SystemClock.elapsedRealtime();
            try {
                JSONArray bilder = new JSONArray(call.getString("bilder", "[]"));
                int[] zuletzt = { -1 };
                java.io.File f = film.baue(nr, bilder, call.getInt("w", 0), call.getInt("h", 0), call.getInt("fps", 0), p -> {
                    if (p == zuletzt[0]) return;
                    zuletzt[0] = p;
                    notifyListeners("film", new JSObject().put("p", p));
                });
                film.laeuft = false;
                call.resolve(new JSObject().put("pfad", f.getPath()).put("groesse", f.length()).put("ms", android.os.SystemClock.elapsedRealtime() - t));
            } catch (Filmbau.Abgebrochen e) {
                film.laeuft = false;
                call.reject("halt");
            } catch (Throwable e) {
                film.laeuft = false;
                // Ohne Texte: nur, an welcher Stelle es gehakt hat
                android.util.Log.w("NyalaFilm", e.getClass().getSimpleName() + ": " + e.getMessage());
                call.reject("film");
            }
        });
    }

    @PluginMethod
    public void filmWeg(PluginCall call) {
        film.halt();
        if (Boolean.TRUE.equals(call.getBoolean("alles", false))) film.arbeit.execute(() -> film.alteGeteilte(0));
        call.resolve();
    }

    @PluginMethod
    public void filmSpeichern(PluginCall call) {
        final String name = Film.name(call.getString("name"));
        film.arbeit.execute(() -> {
            if (Build.VERSION.SDK_INT >= 29 && !film.probe("film-waehler")) {
                try {
                    film.inGalerie(name);
                    call.resolve(new JSObject().put("ok", true));
                    return;
                } catch (Exception e) {
                    // Dann wählst du den Ort selbst
                }
            }
            draussen = true;
            Intent i = new Intent(Intent.ACTION_CREATE_DOCUMENT)
                .addCategory(Intent.CATEGORY_OPENABLE)
                .setType(Film.art(name))
                .putExtra(Intent.EXTRA_TITLE, name);
            getActivity().runOnUiThread(() -> {
                try {
                    startActivityForResult(call, i, "filmOrt");
                } catch (Exception e) {
                    draussen = false;
                    call.reject("film");
                }
            });
        });
    }

    @ActivityCallback
    private void filmOrt(PluginCall call, ActivityResult r) {
        if (call == null) return;
        Uri u = r.getResultCode() == Activity.RESULT_OK && r.getData() != null ? r.getData().getData() : null;
        if (u == null) {
            call.resolve(new JSObject().put("ok", false));
            return;
        }
        film.arbeit.execute(() -> {
            try {
                film.kopiere(film.datei(), u);
                call.resolve(new JSObject().put("ok", true));
            } catch (Exception e) {
                try {
                    DocumentsContract.deleteDocument(getContext().getContentResolver(), u);
                } catch (Exception x) {
                    // Nicht jeder Speicherort erlaubt das Löschen
                }
                call.reject("film");
            }
        });
    }

    /* Nyala weitergeben */

    @PluginMethod
    public void bildNeu(PluginCall call) {
        film.arbeit.execute(() -> {
            try {
                film.bild(Base64.decode(call.getString("d", ""), Base64.DEFAULT));
                call.resolve();
            } catch (Exception e) {
                call.reject("bild");
            }
        });
    }

    /** Nur Text: der feste Satz und die Adresse im Play Store */
    @PluginMethod
    public void textTeilen(PluginCall call) {
        String text = call.getString("text", "");
        if (text.isEmpty() || text.length() > 500) {
            call.reject("text");
            return;
        }
        Intent i = Intent.createChooser(new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text), null);
        getActivity().runOnUiThread(() -> {
            try {
                draussen = true;
                getActivity().startActivity(i);
                call.resolve();
            } catch (Exception e) {
                draussen = false;
                call.reject("text");
            }
        });
    }

    @PluginMethod
    public void filmTeilen(PluginCall call) {
        final String name = Film.name(call.getString("name"));
        film.arbeit.execute(() -> {
            try {
                Intent i = film.zumTeilen(name);
                getActivity().runOnUiThread(() -> {
                    try {
                        draussen = true;
                        getActivity().startActivity(i);
                        call.resolve();
                    } catch (Exception e) {
                        draussen = false;
                        call.reject("film");
                    }
                });
            } catch (Exception e) {
                call.reject("film");
            }
        });
    }
}
