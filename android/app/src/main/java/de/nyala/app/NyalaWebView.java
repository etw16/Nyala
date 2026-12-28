package de.nyala.app;

import android.content.Context;
import android.util.AttributeSet;
import android.webkit.ValueCallback;
import com.getcapacitor.CapacitorWebView;

/**
 * Baut Android die Ansicht neu auf, etwa bei anderer Schriftgröße, schickt Capacitor der alten noch ein „pause“ hinterher.
 * Nach dem Abbau nimmt sie nichts mehr an. Eingesetzt in res/layout/capacitor_bridge_layout_main.xml
 */
public class NyalaWebView extends CapacitorWebView {

    private boolean abgebaut;

    public NyalaWebView(Context c, AttributeSet a) {
        super(c, a);
    }

    @Override
    public void destroy() {
        abgebaut = true;
        super.destroy();
    }

    @Override
    public void evaluateJavascript(String js, ValueCallback<String> antwort) {
        if (!abgebaut) super.evaluateJavascript(js, antwort);
    }
}
