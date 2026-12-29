package de.nyala.app;

import android.os.Build;
import android.os.Bundle;
import android.os.SystemClock;
import android.view.WindowManager;
import android.webkit.WebView;
import androidx.activity.OnBackPressedCallback;
import androidx.core.splashscreen.SplashScreen;
import androidx.core.view.WindowCompat;
import androidx.core.view.WindowInsetsCompat;
import androidx.core.view.WindowInsetsControllerCompat;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {

    /** Wird wahr, sobald die erste Seite steht. Bis dahin bleibt das Startbild stehen, höchstens 2,5 Sekunden. */
    volatile boolean seiteSteht = false;

    /** Ab Android 12 legt das System die App bei „Zurück“ selbst in den Hintergrund und zeigt dabei seine eigene Vorschau. Davor übernimmt das Nyala */
    private static final boolean SYSTEM_KANN = Build.VERSION.SDK_INT >= 31;

    private OnBackPressedCallback zurueck;

    /** Die Web-Seite sagt, ob es in ihr etwas zurückzugehen gibt. Sonst gehört die Geste ganz dem System */
    void rueck(boolean kann) {
        if (zurueck != null) zurueck.setEnabled(kann || !SYSTEM_KANN);
    }

    /**
     * In Nyala tritt nur die obere Leiste zurück. Ein Wisch vom oberen Rand holt sie jederzeit kurz wieder, die untere gehört immer dem System.
     * Wirkt beim Start und wenn das Fenster den Fokus zurückbekommt, zum Beispiel nach Benachrichtigungen, Fotoauswahl oder Teilen. Dazwischen greift Nyala nicht ein
     */
    private void leisteWeg() {
        WindowInsetsControllerCompat c = WindowCompat.getInsetsController(getWindow(), getWindow().getDecorView());
        c.setSystemBarsBehavior(WindowInsetsControllerCompat.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
        c.hide(WindowInsetsCompat.Type.statusBars());
    }

    @Override
    public void onWindowFocusChanged(boolean da) {
        super.onWindowFocusChanged(da);
        if (da) leisteWeg();
    }

    @Override
    protected void onCreate(Bundle zustand) {
        SplashScreen startbild = SplashScreen.installSplashScreen(this);
        // Vor dem ersten Bild, damit die App-Übersicht auch beim Start nichts zeigt
        if (Erinnerung.ablage(this).getBoolean("geheim", false)) {
            getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        }
        registerPlugin(NyalaPlugin.class);
        // Der erste Blick ist immer ein Bild. Auch am Kameraloch bleibt es randlos, wenn die Statusleiste zurücktritt
        if (Build.VERSION.SDK_INT >= 28) {
            WindowManager.LayoutParams l = getWindow().getAttributes();
            l.layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES;
            getWindow().setAttributes(l);
        }
        super.onCreate(zustand);
        leisteWeg();

        final long bis = SystemClock.uptimeMillis() + 2500;
        startbild.setKeepOnScreenCondition(() -> !seiteSteht && SystemClock.uptimeMillis() < bis);

        // Zurück: Zuerst entscheidet die App. Hat sie nichts mehr zu schließen, geht sie in den Hintergrund.
        // Es zählt nur die vollendete Geste. Wird sie abgebrochen, erfährt die Web-Seite nichts davon
        zurueck = new OnBackPressedCallback(true) {
            @Override
            public void handleOnBackPressed() {
                WebView w = getBridge() == null ? null : getBridge().getWebView();
                if (w == null) {
                    moveTaskToBack(true);
                    return;
                }
                w.evaluateJavascript("window.APP&&APP.back()?1:0", antwort -> {
                    if (!"1".equals(antwort)) moveTaskToBack(true);
                });
            }
        };
        getOnBackPressedDispatcher().addCallback(this, zurueck);
    }
}
