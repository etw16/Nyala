package de.nyala.app;

import android.content.Context;
import android.database.Cursor;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.ImageDecoder;
import android.net.Uri;
import android.os.Build;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

/** Holt das eine gewählte Bild in den privaten Zwischenspeicher, wo die Web-App es liest. Danach wird es gleich wieder gelöscht */
final class Fotowahl {

    private static final long MAX = 80L << 20;
    private static final long MAX_PIXEL = 50_000_000L;

    private Fotowahl() {}

    private static File ordner(Context c) {
        return new File(c.getCacheDir(), "fotowahl");
    }

    static void weg(Context c) {
        File[] l = ordner(c).listFiles();
        if (l != null) for (File f : l) f.delete();
    }

    static File hole(Context c, Uri u) throws IOException {
        weg(c);
        File o = ordner(c);
        if (!o.isDirectory() && !o.mkdirs()) throw new IOException("ordner");
        File f = new File(o, System.nanoTime() + ".bild");
        try (InputStream ein = c.getContentResolver().openInputStream(u); OutputStream aus = new FileOutputStream(f)) {
            if (ein == null) throw new IOException("leer");
            byte[] b = new byte[65536];
            long n = 0;
            for (int k; (k = ein.read(b)) > 0; ) {
                n += k;
                if (n > MAX) throw new IOException("gross");
                aus.write(b, 0, k);
            }
        }
        BitmapFactory.Options m = new BitmapFactory.Options();
        m.inJustDecodeBounds = true;
        BitmapFactory.decodeFile(f.getPath(), m);
        String art = m.outMimeType == null ? "" : m.outMimeType;
        boolean kann = art.equals("image/jpeg") || art.equals("image/png") || art.equals("image/webp");
        // HEIC kann die WebView nicht lesen, sehr große Bilder passen nicht in ihren Speicher. Beides wandelt Android hier auf dem Gerät um
        if ((kann && (long) m.outWidth * m.outHeight <= MAX_PIXEL) || Build.VERSION.SDK_INT < 28) return f;
        File g = new File(o, System.nanoTime() + ".jpg");
        Bitmap b = ImageDecoder.decodeBitmap(ImageDecoder.createSource(f), (d, info, q) -> {
            d.setAllocator(ImageDecoder.ALLOCATOR_SOFTWARE);
            int teil = 1;
            while ((long) info.getSize().getWidth() * info.getSize().getHeight() / ((long) teil * teil) > MAX_PIXEL / 2) teil *= 2;
            d.setTargetSampleSize(teil);
        });
        try (OutputStream aus = new FileOutputStream(g)) {
            if (!b.compress(Bitmap.CompressFormat.JPEG, 97, aus)) throw new IOException("bild");
        } finally {
            b.recycle();
        }
        f.delete();
        return g;
    }

    /** Wann die Datei entstanden ist, soweit Android es zu dieser Auswahl sagt. 0 heißt unbekannt, dann gilt heute. In die Bilddaten selbst wird nicht geschaut */
    static long zeit(Context c, Uri u) {
        for (String s : new String[] { "datetaken", "last_modified", "date_modified" }) {
            try (Cursor q = c.getContentResolver().query(u, new String[] { s }, null, null, null)) {
                if (q == null || !q.moveToFirst() || q.isNull(0)) continue;
                long z = q.getLong(0);
                if (s.equals("date_modified")) z *= 1000;
                if (z > 0) return z;
            } catch (Exception e) {
                // Diese Angabe gibt es hier nicht
            }
        }
        return 0;
    }
}
