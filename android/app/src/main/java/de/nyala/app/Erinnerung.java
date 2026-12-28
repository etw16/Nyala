package de.nyala.app;

import android.app.AlarmManager;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.drawable.Icon;
import android.net.Uri;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.ZoneId;
import java.util.UUID;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

/**
 * Erinnerungen. Die Web-App liefert den Plan für 14 Tage, hier wird immer nur der nächste Termin gestellt.
 * Ohne genaue Wecker: Android darf den Zeitpunkt etwas verschieben, dafür braucht Nyala kein Sonderrecht.
 */
final class Erinnerung {

    static final String KANAL = "erinnerung";
    static final String TERMIN = "de.nyala.app.TERMIN";
    static final String HAKEN = "de.nyala.app.HAKEN";

    private Erinnerung() {}

    static SharedPreferences ablage(Context c) {
        return c.getSharedPreferences("nyala", Context.MODE_PRIVATE);
    }

    static synchronized void plan(Context c, JSONArray liste) {
        ablage(c).edit().putString("plan", liste.toString()).apply();
        naechsteStellen(c);
    }

    private static JSONArray lies(Context c, String was) {
        try {
            return new JSONArray(ablage(c).getString(was, "[]"));
        } catch (JSONException e) {
            return new JSONArray();
        }
    }

    /** Zeitpunkt in der Zeitzone, die jetzt gilt */
    static long wann(JSONObject e) {
        try {
            return LocalDateTime.of(LocalDate.parse(e.getString("tag")), LocalTime.parse(e.getString("zeit")))
                .atZone(ZoneId.systemDefault())
                .toInstant()
                .toEpochMilli();
        } catch (Exception x) {
            return -1;
        }
    }

    static synchronized void naechsteStellen(Context c) {
        long jetzt = System.currentTimeMillis(), dann = Long.MAX_VALUE;
        JSONArray plan = lies(c, "plan");
        for (int i = 0; i < plan.length(); i++) {
            JSONObject e = plan.optJSONObject(i);
            long w = e == null ? -1 : wann(e);
            if (w > jetzt && w < dann) dann = w;
        }
        AlarmManager m = c.getSystemService(AlarmManager.class);
        PendingIntent p = PendingIntent.getBroadcast(
            c,
            1,
            new Intent(c, Wecker.class).setAction(TERMIN),
            PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE
        );
        m.cancel(p);
        if (dann < Long.MAX_VALUE) m.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, dann, p);
    }

    /** Zeigt, was heute fällig wurde und noch nicht gezeigt ist, und stellt den nächsten Termin */
    static synchronized void faellig(Context c) {
        long jetzt = System.currentTimeMillis(), zuletzt = Math.min(ablage(c).getLong("zuletzt", 0), jetzt);
        String heute = LocalDate.now().toString();
        JSONArray plan = lies(c, "plan");
        for (int i = 0; i < plan.length(); i++) {
            JSONObject e = plan.optJSONObject(i);
            if (e == null || !heute.equals(e.optString("tag"))) continue;
            long w = wann(e);
            if (w > zuletzt && w <= jetzt) zeigen(c, e);
        }
        ablage(c).edit().putLong("zuletzt", jetzt).commit();
        naechsteStellen(c);
    }

    static void zeigen(Context c, JSONObject e) {
        NotificationManager m = c.getSystemService(NotificationManager.class);
        if (!m.areNotificationsEnabled()) return;
        m.createNotificationChannel(new NotificationChannel(KANAL, c.getString(R.string.kanal), NotificationManager.IMPORTANCE_DEFAULT));

        int id = e.optInt("id", 1);
        String titel = e.optString("titel", "Nyala"), text = e.optString("text"), erledigt = e.optString("erledigt");
        PendingIntent auf = PendingIntent.getActivity(
            c,
            id,
            new Intent(c, MainActivity.class)
                .setAction(Intent.ACTION_MAIN)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP)
                .putExtra("ziel", e.optString("ziel", "heute")),
            PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE
        );
        // Auf dem gesperrten Bildschirm stehen keine Namen von Vorhaben
        Notification offen = new Notification.Builder(c, KANAL)
            .setSmallIcon(R.drawable.ic_nachricht)
            .setColor(c.getColor(R.color.licht))
            .setContentTitle(titel)
            .setContentText(text)
            .build();
        String zeile = erledigt.isEmpty() ? text : e.optString("fertig") + " " + erledigt;
        Notification.Builder b = new Notification.Builder(c, KANAL)
            .setSmallIcon(R.drawable.ic_nachricht)
            .setColor(c.getColor(R.color.licht))
            .setContentTitle(titel)
            .setContentText(zeile)
            .setStyle(new Notification.BigTextStyle().bigText(zeile))
            .setContentIntent(auf)
            .setAutoCancel(true)
            .setOnlyAlertOnce(true)
            .setCategory(Notification.CATEGORY_REMINDER)
            .setVisibility(Notification.VISIBILITY_PRIVATE)
            .setPublicVersion(offen);

        JSONArray h = e.optJSONArray("haken");
        for (int i = 0; h != null && i < Math.min(3, h.length()); i++) {
            JSONObject x = h.optJSONObject(i);
            if (x == null) continue;
            Intent t = new Intent(c, Wecker.class)
                .setAction(HAKEN)
                .setData(new Uri.Builder().scheme("nyala").authority("haken").appendPath(e.optString("tag")).appendPath(x.optString("id")).build())
                .putExtra("eintrag", e.toString())
                .putExtra("haken", x.optString("id"));
            PendingIntent p = PendingIntent.getBroadcast(c, 2, t, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
            b.addAction(new Notification.Action.Builder(Icon.createWithResource(c, R.drawable.ic_nachricht), x.optString("name"), p).build());
        }
        if (!erledigt.isEmpty() && (h == null || h.length() == 0)) b.setTimeoutAfter(4000);
        m.notify(id, b.build());
    }

    /** Ein Vorhaben in der Nachricht angetippt: merken, bis die App es übernimmt, und die Nachricht erneuern */
    static synchronized void abhaken(Context c, String eintrag, String wen) {
        try {
            JSONObject e = new JSONObject(eintrag);
            JSONArray alt = e.optJSONArray("haken"), rest = new JSONArray(), merk = lies(c, "haken");
            String name = null;
            for (int i = 0; alt != null && i < alt.length(); i++) {
                JSONObject x = alt.getJSONObject(i);
                if (x.optString("id").equals(wen)) name = x.optString("name");
                else rest.put(x);
            }
            if (name == null) return;
            String tag = e.getString("tag");
            boolean schon = false;
            for (int i = 0; i < merk.length(); i++) {
                JSONObject x = merk.optJSONObject(i);
                if (x != null && wen.equals(x.optString("id")) && tag.equals(x.optString("tag"))) schon = true;
            }
            if (!schon) {
                merk.put(new JSONObject().put("nr", UUID.randomUUID().toString()).put("id", wen).put("tag", tag).put("lauf", e.optString("lauf")));
                // Nur was wirklich auf dem Gerät steht, gilt als abgehakt. Sonst bleibt die Nachricht, wie sie ist
                if (!ablage(c).edit().putString("haken", merk.toString()).commit()) return;
            }
            String bisher = e.optString("erledigt");
            e.put("haken", rest).put("erledigt", bisher.isEmpty() ? name : bisher + ", " + name);
            zeigen(c, e);
            NyalaPlugin.hakenGesetzt();
        } catch (JSONException x) {
            // Eine unlesbare Nachricht ändert nichts
        }
    }

    static synchronized JSONArray haken(Context c) {
        return lies(c, "haken");
    }

    /** Entfernt nur die Häkchen, die die App bestätigt hat */
    static synchronized boolean hakenWeg(Context c, JSONArray nummern) {
        JSONArray l = lies(c, "haken"), rest = new JSONArray();
        for (int i = 0; i < l.length(); i++) {
            JSONObject x = l.optJSONObject(i);
            boolean weg = x == null;
            for (int k = 0; !weg && k < nummern.length(); k++) weg = x.optString("nr").equals(nummern.optString(k));
            if (!weg) rest.put(x);
        }
        return ablage(c).edit().putString("haken", rest.toString()).commit();
    }

    /** Zurücksetzen: kein Wecker, keine Nachricht, kein gespeicherter Text mehr */
    static synchronized boolean allesWeg(Context c) {
        boolean ok = ablage(c).edit().remove("plan").remove("haken").remove("zuletzt").commit();
        naechsteStellen(c);
        wegraeumen(c);
        return ok;
    }

    static void wegraeumen(Context c) {
        c.getSystemService(NotificationManager.class).cancelAll();
    }
}
