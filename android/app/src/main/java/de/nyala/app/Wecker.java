package de.nyala.app;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/** Nimmt Termine, Häkchen aus Nachrichten, Neustart und geänderte Uhrzeit entgegen */
public class Wecker extends BroadcastReceiver {

    @Override
    public void onReceive(Context c, Intent i) {
        String was = i.getAction();
        if (was == null) return;
        switch (was) {
            case Erinnerung.HAKEN:
                Erinnerung.abhaken(c, i.getStringExtra("eintrag"), i.getStringExtra("haken"));
                break;
            case Erinnerung.TERMIN:
            case Intent.ACTION_BOOT_COMPLETED:
                Erinnerung.faellig(c);
                break;
            case Intent.ACTION_MY_PACKAGE_REPLACED:
            case Intent.ACTION_TIME_CHANGED:
            case Intent.ACTION_TIMEZONE_CHANGED:
                Erinnerung.naechsteStellen(c);
                break;
            default:
                break;
        }
    }
}
