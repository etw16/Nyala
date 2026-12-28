package de.nyala.app;

import android.content.ClipData;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.os.Environment;
import android.provider.MediaStore;
import androidx.core.content.FileProvider;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.ArrayList;
import java.util.UUID;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntConsumer;
import org.json.JSONArray;

/** Ein Film nach dem anderen, nur im privaten Zwischenspeicher. Verlässt du die Vorschau, ist er weg, außer du hast ihn gespeichert oder geteilt */
final class Film {

    private static final int EBENEN = 60;
    private static final int GROSS = 12_000_000;
    private static final long TAG = 24 * 60 * 60 * 1000L;

    final ExecutorService arbeit = Executors.newSingleThreadExecutor();
    /** Zählt bei jedem neuen Film und bei jedem Abbruch hoch. Ein Auftrag mit alter Nummer hört auf */
    private final AtomicInteger nummer = new AtomicInteger();
    private final Context k;
    private File ordner;
    private File fertig;
    private ArrayList<String> ebenen = new ArrayList<>();
    volatile boolean laeuft;

    Film(Context k) {
        this.k = k;
        // Reste eines beendeten Programms. Nur, was jetzt schon da liegt: Ein Film, der gleich danach entsteht, bleibt unberührt.
        // Geteilte Dateien dürfen einen Tag bleiben, vielleicht liest sie noch jemand
        final File[] reste = new File(k.getCacheDir(), "film").listFiles();
        arbeit.execute(() -> {
            if (reste != null) for (File r : reste) loesche(r);
            alteGeteilte(TAG);
            halbeWeg();
        });
    }

    synchronized void neu() throws IOException {
        halt();
        ordner = new File(k.getCacheDir(), "film/" + UUID.randomUUID());
        ebenen = new ArrayList<>();
        fertig = null;
        if (!ordner.mkdirs()) throw new IOException("Ordner");
        if (ordner.getUsableSpace() < 80_000_000L) throw new IOException("voll");
    }

    synchronized void ebene(boolean jpg, byte[] d) throws IOException {
        if (ordner == null || laeuft) throw new IOException("kein Film offen");
        if (ebenen.size() >= EBENEN || d.length > GROSS || d.length < 20) throw new IOException("Ebene");
        String name = "e" + ebenen.size() + (jpg ? ".jpg" : ".png");
        try (OutputStream o = new FileOutputStream(new File(ordner, name))) {
            o.write(d);
        }
        ebenen.add(name);
    }

    /** Nyala weitergeben: ein fertiges Bild statt eines Films. Danach gelten dieselben Wege zum Speichern und Teilen */
    synchronized void bild(byte[] d) throws IOException {
        if (d.length > GROSS || d.length < 1000 || (d[0] & 0xFF) != 0xFF || (d[1] & 0xFF) != 0xD8) throw new IOException("Bild");
        halt();
        File o = new File(k.getCacheDir(), "film/" + UUID.randomUUID());
        if (!o.mkdirs()) throw new IOException("Ordner");
        ordner = o;
        File z = new File(o, "bild.jpg");
        try (OutputStream a = new FileOutputStream(z)) {
            a.write(d);
        }
        fertig = z;
    }

    /** Bild oder Film, abgelesen am Namen */
    static boolean istBild(String name) {
        return name.endsWith(".jpg");
    }

    static String art(String name) {
        return istBild(name) ? "image/jpeg" : "video/mp4";
    }

    /** Läuft auf dem Arbeitsfaden. Gibt die Datei zurück oder wirft */
    File baue(int nr, JSONArray bilder, int w, int h, int fps, IntConsumer weiter) throws Exception {
        File o;
        String[] e;
        synchronized (this) {
            if (ordner == null || nr != nummer.get()) throw new Filmbau.Abgebrochen();
            if (w != 1080 || h != 1920 || fps != 24 || bilder.length() < 24 || bilder.length() > 24 * 90) throw new IOException("Maße");
            o = ordner;
            e = ebenen.toArray(new String[0]);
        }
        File ziel = new File(o, "film.mp4");
        try {
            new Filmbau(o, e, bilder, w, h, fps, () -> nr != nummer.get(), weiter).baue(ziel, probe("film-klein"));
            for (String x : e) new File(o, x).delete();
            synchronized (this) {
                if (nr != nummer.get()) throw new Filmbau.Abgebrochen();
                fertig = ziel;
            }
            return ziel;
        } catch (Exception x) {
            loesche(o);
            throw x;
        }
    }

    /** Nur in der Test-App: Eine Datei mit diesem Namen löst einen Ausweg aus, damit er sich prüfen lässt */
    boolean probe(String was) {
        return k.getPackageName().endsWith(".test") && new File(k.getFilesDir(), was).exists();
    }

    int jetzt() {
        return nummer.get();
    }

    synchronized File datei() throws IOException {
        if (fertig == null || !fertig.exists()) throw new IOException("kein Film");
        return fertig;
    }

    /** Hält an und wirft alles weg, was nicht gespeichert oder geteilt ist. Wahr, wenn es etwas gab */
    synchronized boolean halt() {
        nummer.incrementAndGet();
        File o = ordner;
        ordner = null;
        fertig = null;
        if (o != null) arbeit.execute(() -> loesche(o));
        return o != null;
    }

    /** Zurücksetzen, auf dem Arbeitsfaden. Was du selbst gespeichert hast, liegt außerhalb der App und bleibt */
    boolean allesWeg() {
        halbeWeg();
        File f = new File(k.getCacheDir(), "film"), t = new File(k.getCacheDir(), "teilen");
        loesche(f);
        loesche(t);
        return !f.exists() && !t.exists();
    }

    /* Speichern in der Galerie, ab Android 10. Sichtbar wird die Datei erst, wenn sie vollständig ist */

    void inGalerie(String name) throws IOException {
        File f = datei();
        ContentResolver r = k.getContentResolver();
        ContentValues v = new ContentValues();
        v.put(MediaStore.MediaColumns.DISPLAY_NAME, name);
        v.put(MediaStore.MediaColumns.MIME_TYPE, art(name));
        v.put(MediaStore.MediaColumns.RELATIVE_PATH, (istBild(name) ? Environment.DIRECTORY_PICTURES : Environment.DIRECTORY_MOVIES) + "/Nyala");
        v.put(MediaStore.MediaColumns.IS_PENDING, 1);
        Uri u = r.insert(istBild(name) ? MediaStore.Images.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY) : MediaStore.Video.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY), v);
        if (u == null) throw new IOException("Galerie");
        Erinnerung.ablage(k).edit().putString("halb", u.toString()).commit();
        try {
            kopiere(f, u);
            if (probe("ende-vor")) android.os.Process.killProcess(android.os.Process.myPid());
            ContentValues fertigWerte = new ContentValues();
            fertigWerte.put(MediaStore.MediaColumns.IS_PENDING, 0);
            if (r.update(u, fertigWerte, null, null) < 1) throw new IOException("Galerie");
            if (probe("ende-nach")) android.os.Process.killProcess(android.os.Process.myPid());
        } catch (Exception e) {
            try {
                r.delete(u, null, null);
            } catch (Exception x) {
                // Android räumt unfertige Einträge selbst weg
            }
            throw new IOException("Galerie", e);
        } finally {
            Erinnerung.ablage(k).edit().remove("halb").apply();
        }
    }

    void kopiere(File f, Uri u) throws IOException {
        long n = 0;
        try (InputStream i = new FileInputStream(f); OutputStream o = k.getContentResolver().openOutputStream(u, "w")) {
            if (o == null) throw new IOException("kein Zugriff");
            byte[] b = new byte[65536];
            for (int x; (x = i.read(b)) > 0; n += x) o.write(b, 0, x);
            o.flush();
        }
        if (n != f.length() || n == 0) throw new IOException("unvollständig");
    }

    /** Ein Rest vom letzten Mal, falls das Programm mitten im Speichern beendet wurde */
    private void halbeWeg() {
        String u = Erinnerung.ablage(k).getString("halb", null);
        if (u == null) return;
        // Brach es genau nach dem Veröffentlichen ab, ist die Datei fertig und gehört dir. Gelöscht wird nur, was Android noch als halb führt
        Uri uri = Uri.parse(u);
        boolean fertigDa = false;
        try (android.database.Cursor q = k.getContentResolver().query(uri, new String[] { MediaStore.MediaColumns.IS_PENDING }, null, null, null)) {
            fertigDa = q != null && q.moveToFirst() && q.getInt(0) == 0;
        } catch (Exception e) {
            // Dann ist sie nicht lesbar und nicht fertig
        }
        try {
            if (!fertigDa) k.getContentResolver().delete(uri, null, null);
        } catch (Exception e) {
            // Schon weg
        }
        Erinnerung.ablage(k).edit().remove("halb").apply();
    }

    /* Teilen: eine eigene Kopie in einem eigenen Ordner, nur lesbar und nur für die gewählte App */

    Intent zumTeilen(String name) throws IOException {
        File f = datei(), o = new File(k.getCacheDir(), "teilen/" + UUID.randomUUID());
        alteGeteilte(TAG);
        if (!o.mkdirs()) throw new IOException("Ordner");
        File z = new File(o, name);
        try (InputStream i = new FileInputStream(f); OutputStream a = new FileOutputStream(z)) {
            byte[] b = new byte[65536];
            for (int x; (x = i.read(b)) > 0;) a.write(b, 0, x);
        }
        if (z.length() != f.length()) throw new IOException("unvollständig");
        Uri u = FileProvider.getUriForFile(k, k.getPackageName() + ".fileprovider", z);
        Intent s = new Intent(Intent.ACTION_SEND)
            .setType(art(name))
            .putExtra(Intent.EXTRA_STREAM, u)
            .addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        s.setClipData(ClipData.newRawUri("Nyala", u));
        return Intent.createChooser(s, null);
    }

    void alteGeteilte(long alter) {
        File[] l = new File(k.getCacheDir(), "teilen").listFiles();
        if (l != null) for (File o : l) if (System.currentTimeMillis() - o.lastModified() >= alter) loesche(o);
    }

    static void loesche(File f) {
        File[] l = f.listFiles();
        if (l != null) for (File x : l) loesche(x);
        f.delete();
    }

    /** Der Name kommt aus der App und enthält nie eigene Texte. Zur Sicherheit wird er trotzdem geprüft */
    static String name(String n) {
        return n != null && n.matches("Nyala-[A-Za-z]{3,20}-\\d{4}-\\d{2}-\\d{2}\\.(mp4|jpg)") ? n : "Nyala-Film.mp4";
    }
}
