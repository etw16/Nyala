package de.nyala.app;

import android.provider.Settings;
import android.Manifest;
import android.app.Activity;
import android.app.NotificationManager;
import android.content.Intent;
import android.hardware.biometrics.BiometricManager;
import android.hardware.biometrics.BiometricPrompt;
import android.net.Uri;
import android.os.Build;
import android.os.CancellationSignal;
import android.provider.DocumentsContract;
import android.util.Base64;
import android.view.View;
import android.view.Window;
import android.view.WindowManager;
import android.view.accessibility.AccessibilityManager;
import androidx.activity.result.ActivityResult;
import androidx.activity.result.PickVisualMediaRequest;
import androidx.activity.result.contract.ActivityResultContracts;
import androidx.annotation.RequiresApi;
import androidx.core.view.ViewCompat;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.core.view.WindowInsetsControllerCompat;
import androidx.webkit.WebViewCompat;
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
    /** Falsch, sobald die Ansicht abgebaut wird. Danach geht nichts mehr an die Web-Seite */
    private volatile boolean lebt = true;
    private volatile boolean vorn;
    private boolean restBleibt;
    private OutputStream strom;
    private Uri datei;

    @Override
    public void load() {
        laufend = new WeakReference<>(this);
        film = new Film(getContext());
    }

    /* Antworten und Hinweise an die Web-Seite, nur solange es sie gibt. Bei neuer Schriftgröße baut Android die Ansicht neu auf */

    private void gib(PluginCall call) {
        if (lebt) call.resolve();
    }

    private void gib(PluginCall call, JSObject o) {
        if (lebt) call.resolve(o);
    }

    private void nein(PluginCall call, String was) {
        if (lebt) call.reject(was);
    }

    private void nein(PluginCall call, String was, Exception e) {
        if (lebt) call.reject(was, e);
    }

    private void sag(String was, JSObject o) {
        if (lebt) notifyListeners(was, o);
    }

    /** Aus einer Nachricht wurde etwas abgehakt, während die App noch läuft */
    static void hakenGesetzt() {
        NyalaPlugin p = laufend.get();
        if (p != null) p.sag("haken", new JSObject());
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
        vorn = true;
    }

    /** Im Hintergrund entsteht kein Film. Nur die Auswahl von Android beim Speichern und Teilen zählt nicht als Verlassen */
    @Override
    protected void handleOnStop() {
        super.handleOnStop();
        vorn = false;
        if (draussen) return;
        // Baut Android die Ansicht gerade neu auf, gibt es niemanden mehr, dem man es sagen könnte
        if (film.halt() && !getActivity().isChangingConfigurations()) sag("film", new JSObject().put("weg", true));
    }

    @Override
    protected void handleOnDestroy() {
        lebt = false;
        if (laufend.get() == this) laufend.clear();
        dateiSchliessen(false);
        if (fingerHalt != null) fingerHalt.cancel();
        fotoWeg();
        film.halt();
        film.arbeit.shutdown();
        super.handleOnDestroy();
    }

    @PluginMethod
    public void bereit(PluginCall call) {
        Activity a = getActivity();
        if (a instanceof MainActivity) ((MainActivity) a).seiteSteht = true;
        gib(call);
    }

    @PluginMethod
    public void info(PluginCall call) {
        // Mit TalkBack bleibt oben auf „Heute“ alles an seinem Platz
        AccessibilityManager m = getContext().getSystemService(AccessibilityManager.class);
        boolean vorlesen = m != null && m.isTouchExplorationEnabled();
        // Navigiert das Telefon mit Gesten, gehört der Rand links Android. Nur mit Tasten übernimmt Nyala das Wischen selbst
        boolean gesten = Settings.Secure.getInt(getContext().getContentResolver(), "navigation_mode", 0) == 2;
        gib(call, new JSObject().put("finger", fingerEingerichtet()).put("vorlesen", vorlesen).put("gesten", gesten));
    }

    /** Zurücksetzen. Antwortet erst, wenn wirklich nichts mehr da ist, und lässt sich beliebig wiederholen */
    @PluginMethod
    public void allesWeg(PluginCall call) {
        dateiSchliessen(false);
        film.halt();
        film.arbeit.execute(() -> {
            boolean ok = false;
            try {
                ok = Erinnerung.allesWeg(getContext()) & film.allesWeg();
            } catch (Exception e) {
                // Dann meldet die App, dass das Zurücksetzen noch nicht fertig ist
            }
            if (ok) gib(call);
            else nein(call, "rest");
        });
    }

    /* Erinnerungen */

    @PluginMethod
    public void plan(PluginCall call) {
        try {
            Erinnerung.plan(getContext(), new JSONArray(call.getString("liste", "[]")));
            gib(call);
        } catch (Exception e) {
            nein(call, "plan", e);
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
        gib(call, new JSObject().put("ok", m.areNotificationsEnabled()));
    }

    @PluginMethod
    public void abholen(PluginCall call) {
        gib(call, new JSObject().put("liste", Erinnerung.haken(getContext())));
    }

    @PluginMethod
    public void abgeholt(PluginCall call) {
        JSONArray nr = call.getArray("nr");
        if (nr != null && Erinnerung.hakenWeg(getContext(), nr)) gib(call);
        else nein(call, "abgeholt");
    }

    /* Rückweg und Statusleiste */

    @PluginMethod
    public void rueck(PluginCall call) {
        final boolean kann = Boolean.TRUE.equals(call.getBoolean("kann", true));
        getActivity().runOnUiThread(() -> {
            if (getActivity() instanceof MainActivity) ((MainActivity) getActivity()).rueck(kann);
        });
        gib(call);
    }

    /** Nur die obere Leiste, und sie kommt mit einem Wisch jederzeit wieder. Ihre Höhe bleibt der Web-Seite bekannt, damit dort nichts springt */
    @PluginMethod
    public void leiste(PluginCall call) {
        final boolean weg = Boolean.TRUE.equals(call.getBoolean("weg", false));
        getActivity().runOnUiThread(() -> {
            if (!lebt) return;
            Window w = getActivity().getWindow();
            View v = w.getDecorView();
            WindowInsetsCompat i = ViewCompat.getRootWindowInsets(v);
            int hoch = 0;
            if (i != null) {
                int oben = i.getInsetsIgnoringVisibility(WindowInsetsCompat.Type.statusBars()).top;
                int loch = i.getInsets(WindowInsetsCompat.Type.displayCutout()).top;
                // Ältere WebViews rückt Capacitor selbst unter die Leiste. Dann fehlt nur, was beim Ausblenden wegfällt
                boolean selbst = v.getPaddingTop() > 0 || altesWebView();
                hoch = selbst ? (weg ? Math.max(0, oben - loch) : 0) : Math.max(oben, loch);
            }
            float d = getContext().getResources().getDisplayMetrics().density;
            WindowInsetsControllerCompat c = WindowCompat.getInsetsController(w, v);
            c.setSystemBarsBehavior(WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
            if (weg) c.hide(WindowInsetsCompat.Type.statusBars());
            else c.show(WindowInsetsCompat.Type.statusBars());
            gib(call, new JSObject().put("hoch", Math.floor(hoch / d)));
        });
    }

    private boolean altesWebView() {
        try {
            return Integer.parseInt(WebViewCompat.getCurrentWebViewPackage(getContext()).versionName.split("\\.")[0]) < 140;
        } catch (Exception e) {
            return true;
        }
    }

    /* Fotoauswahl von Android. Nyala bekommt nur das eine Bild und braucht dafür keine Berechtigung */

    @PluginMethod
    public void foto(PluginCall call) {
        fotoWeg();
        try {
            Intent i = new ActivityResultContracts.PickVisualMedia().createIntent(
                getContext(),
                new PickVisualMediaRequest.Builder().setMediaType(ActivityResultContracts.PickVisualMedia.ImageOnly.INSTANCE).build()
            );
            startActivityForResult(call, i, "fotoDa");
        } catch (Exception e) {
            // Dann öffnet die Web-Seite ihre eigene Auswahl
            nein(call, "keine");
        }
    }

    @ActivityCallback
    private void fotoDa(PluginCall call, ActivityResult r) {
        if (call == null) return;
        Uri u = r.getResultCode() == Activity.RESULT_OK && r.getData() != null ? r.getData().getData() : null;
        if (u == null) {
            gib(call, new JSObject().put("ok", false));
            return;
        }
        film.arbeit.execute(() -> {
            try {
                long zeit = Fotowahl.zeit(getContext(), u);
                gib(call, new JSObject().put("ok", true).put("pfad", Fotowahl.hole(getContext(), u).getPath()).put("zeit", zeit));
            } catch (Throwable e) {
                fotoWeg();
                nein(call, "bild");
            }
        });
    }

    @PluginMethod
    public void fotoWeg(PluginCall call) {
        fotoWeg();
        gib(call);
    }

    private void fotoWeg() {
        Fotowahl.weg(getContext());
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
        gib(call);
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
        if (Build.VERSION.SDK_INT < 29 || !fingerEingerichtet()) {
            gib(call, new JSObject().put("ok", false));
            return;
        }
        fingerFragen(call);
    }

    /** Läuft gerade eine Abfrage, wird sie beim Abbau der Ansicht beendet */
    private CancellationSignal fingerHalt;

    @RequiresApi(29)
    private void fingerFragen(PluginCall call) {
        final AtomicBoolean fertig = new AtomicBoolean(false);
        getActivity().runOnUiThread(() -> {
            Executor ui = getContext().getMainExecutor();
            BiometricPrompt.Builder b = new BiometricPrompt.Builder(getActivity())
                .setTitle(call.getString("titel", "Nyala"))
                .setNegativeButton(call.getString("pin", "PIN"), ui, (d, w) -> antworte(call, fertig, false));
            if (Build.VERSION.SDK_INT >= 30) b.setAllowedAuthenticators(BiometricManager.Authenticators.BIOMETRIC_STRONG);
            if (fingerHalt != null) fingerHalt.cancel();
            fingerHalt = new CancellationSignal();
            b.build().authenticate(fingerHalt, ui, new BiometricPrompt.AuthenticationCallback() {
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

    private void antworte(PluginCall call, AtomicBoolean fertig, boolean ok) {
        if (fertig.compareAndSet(false, true)) gib(call, new JSObject().put("ok", ok));
    }

    /* Haptik */

    @PluginMethod
    public void impuls(PluginCall call) {
        final String art = call.getString("art", "tipp");
        getActivity().runOnUiThread(() -> {
            if (lebt && vorn) Haptik.gib(getBridge().getWebView(), art);
        });
        gib(call);
    }

    /* Sicherung: Du wählst den Ort, die Datei kommt in Stücken an */

    @PluginMethod
    public void dateiNeu(PluginCall call) {
        dateiSchliessen(false);
        restBleibt = false;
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
            gib(call, new JSObject().put("ok", false));
            return;
        }
        try {
            strom = getContext().getContentResolver().openOutputStream(u, "wt");
            datei = u;
            if (strom == null) throw new IOException("kein Zugriff");
            gib(call, new JSObject().put("ok", true));
        } catch (Exception e) {
            dateiSchliessen(false);
            nein(call, "datei", e);
        }
    }

    @PluginMethod
    public void dateiTeil(PluginCall call) {
        try {
            if (strom == null) throw new IOException("keine Datei offen");
            strom.write(Base64.decode(call.getString("d", ""), Base64.DEFAULT));
            gib(call);
        } catch (Exception e) {
            nein(call, "datei", e);
        }
    }

    @PluginMethod
    public void dateiEnde(PluginCall call) {
        boolean gut = Boolean.TRUE.equals(call.getBoolean("gut", false));
        if (dateiSchliessen(gut) || !gut) gib(call, new JSObject().put("rest", restBleibt));
        else nein(call, "datei");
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
        if (!ok && u != null) restBleibt = !entferne(u);
        return ok;
    }

    /** Nicht jeder Speicherort erlaubt das Löschen. Dann wird die Datei wenigstens geleert. Falsch heißt: Sie liegt noch da */
    private boolean entferne(Uri u) {
        try {
            if (DocumentsContract.deleteDocument(getContext().getContentResolver(), u)) return true;
        } catch (Exception e) {
            // Weiter mit Leeren
        }
        try (OutputStream o = getContext().getContentResolver().openOutputStream(u, "wt")) {
            return false;
        } catch (Exception e) {
            return false;
        }
    }

    /* Film: Die App schickt fertige Bildebenen und die Liste der Einzelbilder. Gegenstück: quelle/film.js */

    @PluginMethod
    public void filmNeu(PluginCall call) {
        if (!vorn) {
            nein(call, "film");
            return;
        }
        try {
            film.neu();
            gib(call);
        } catch (Exception e) {
            nein(call, "voll".equals(e.getMessage()) ? "voll" : "film");
        }
    }

    @PluginMethod
    public void filmEbene(PluginCall call) {
        try {
            film.ebene("jpg".equals(call.getString("art")), Base64.decode(call.getString("d", ""), Base64.DEFAULT));
            gib(call);
        } catch (Exception e) {
            nein(call, "film");
        }
    }

    @PluginMethod
    public void filmStart(PluginCall call) {
        if (film.laeuft) {
            nein(call, "laeuft");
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
                    sag("film", new JSObject().put("p", p));
                });
                film.laeuft = false;
                gib(call, new JSObject().put("pfad", f.getPath()).put("groesse", f.length()).put("ms", android.os.SystemClock.elapsedRealtime() - t));
            } catch (Filmbau.Abgebrochen e) {
                film.laeuft = false;
                nein(call, "halt");
            } catch (Throwable e) {
                film.laeuft = false;
                // Ohne Texte: nur, an welcher Stelle es gehakt hat
                android.util.Log.w("NyalaFilm", e.getClass().getSimpleName() + ": " + e.getMessage());
                nein(call, "film");
            }
        });
    }

    @PluginMethod
    public void filmWeg(PluginCall call) {
        film.halt();
        if (Boolean.TRUE.equals(call.getBoolean("alles", false))) film.arbeit.execute(() -> film.alteGeteilte(0));
        gib(call);
    }

    @PluginMethod
    public void filmSpeichern(PluginCall call) {
        final String name = Film.name(call.getString("name"));
        film.arbeit.execute(() -> {
            if (Build.VERSION.SDK_INT >= 29 && !film.probe("film-waehler")) {
                try {
                    film.inGalerie(name);
                    gib(call, new JSObject().put("ok", true));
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
                    nein(call, "film");
                }
            });
        });
    }

    @ActivityCallback
    private void filmOrt(PluginCall call, ActivityResult r) {
        if (call == null) return;
        Uri u = r.getResultCode() == Activity.RESULT_OK && r.getData() != null ? r.getData().getData() : null;
        if (u == null) {
            gib(call, new JSObject().put("ok", false));
            return;
        }
        film.arbeit.execute(() -> {
            try {
                film.kopiere(film.datei(), u);
                gib(call, new JSObject().put("ok", true));
            } catch (Exception e) {
                entferne(u);
                nein(call, "film");
            }
        });
    }

    /* Nyala weitergeben */

    @PluginMethod
    public void bildNeu(PluginCall call) {
        film.arbeit.execute(() -> {
            try {
                film.bild(Base64.decode(call.getString("d", ""), Base64.DEFAULT));
                gib(call);
            } catch (Exception e) {
                nein(call, "bild");
            }
        });
    }

    /** Nur Text: der feste Satz und die Adresse im Play Store */
    @PluginMethod
    public void textTeilen(PluginCall call) {
        String text = call.getString("text", "");
        if (text.isEmpty() || text.length() > 500) {
            nein(call, "text");
            return;
        }
        Intent i = Intent.createChooser(new Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, text), null);
        getActivity().runOnUiThread(() -> {
            try {
                draussen = true;
                getActivity().startActivity(i);
                gib(call);
            } catch (Exception e) {
                draussen = false;
                nein(call, "text");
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
                        gib(call);
                    } catch (Exception e) {
                        draussen = false;
                        nein(call, "film");
                    }
                });
            } catch (Exception e) {
                nein(call, "film");
            }
        });
    }
}
