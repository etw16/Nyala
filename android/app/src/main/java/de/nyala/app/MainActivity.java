package de.nyala.app;

import android.os.Bundle;
import android.os.SystemClock;
import android.view.WindowManager;
import android.webkit.WebView;
import androidx.activity.OnBackPressedCallback;
import androidx.core.splashscreen.SplashScreen;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {

    /** Wird wahr, sobald die erste Seite steht. Bis dahin bleibt das Startbild stehen, höchstens 2,5 Sekunden. */
    volatile boolean seiteSteht = false;

    @Override
    protected void onCreate(Bundle zustand) {
        SplashScreen startbild = SplashScreen.installSplashScreen(this);
        // Vor dem ersten Bild, damit die App-Übersicht auch beim Start nichts zeigt
        if (Erinnerung.ablage(this).getBoolean("geheim", false)) {
            getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        }
        registerPlugin(NyalaPlugin.class);
        super.onCreate(zustand);

        final long bis = SystemClock.uptimeMillis() + 2500;
        startbild.setKeepOnScreenCondition(() -> !seiteSteht && SystemClock.uptimeMillis() < bis);

        // Zurück: Zuerst entscheidet die App. Hat sie nichts mehr zu schließen, geht sie in den Hintergrund
        getOnBackPressedDispatcher().addCallback(this, new OnBackPressedCallback(true) {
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
        });
    }
}
