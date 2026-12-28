package de.nyala.app;

import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.media.MediaCodec;
import android.media.MediaCodecInfo;
import android.media.MediaCodecList;
import android.media.MediaExtractor;
import android.media.MediaFormat;
import android.media.MediaMuxer;
import android.opengl.EGL14;
import android.opengl.EGLConfig;
import android.opengl.EGLContext;
import android.opengl.EGLDisplay;
import android.opengl.EGLExt;
import android.opengl.EGLSurface;
import android.opengl.GLES20;
import android.opengl.GLUtils;
import android.os.SystemClock;
import android.view.Surface;
import java.io.File;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.FloatBuffer;
import java.util.function.BooleanSupplier;
import java.util.function.IntConsumer;
import org.json.JSONArray;
import org.json.JSONException;

/**
 * Macht aus fertigen Bildebenen einen stummen MP4-Film (H.264). Was wann wo liegt, hat quelle/film.js schon ausgerechnet:
 * Je Einzelbild eine Liste [Ebene, Deckkraft, a, b, c, d, e, f]. Hier wird nur gezeichnet und gespeichert.
 */
final class Filmbau {

    static final class Abgebrochen extends IOException {}

    private static final int RECORDABLE = 0x3142;

    private final File ordner;
    private final String[] ebenen;
    private final JSONArray bilder;
    private final int breite, hoehe, fps;
    private final BooleanSupplier halt;
    private final IntConsumer fortschritt;

    private EGLDisplay anzeige = EGL14.EGL_NO_DISPLAY;
    private EGLContext kontext = EGL14.EGL_NO_CONTEXT;
    private EGLSurface flaeche = EGL14.EGL_NO_SURFACE;
    private Surface eingang;
    private MediaCodec codec;
    private MediaMuxer muxer;
    private boolean muxerLaeuft;
    private int spur = -1;
    private int geschrieben;
    private int[] textur;
    private int programm, ortM, ortA, ortP;

    /** breite und hoehe sind die Maße, in denen die Liste rechnet (1080 × 1920) */
    Filmbau(File ordner, String[] ebenen, JSONArray bilder, int breite, int hoehe, int fps, BooleanSupplier halt, IntConsumer fortschritt) {
        this.ordner = ordner;
        this.ebenen = ebenen;
        this.bilder = bilder;
        this.breite = breite;
        this.hoehe = hoehe;
        this.fps = fps;
        this.halt = halt;
        this.fortschritt = fortschritt;
    }

    /** Erst in voller Größe. Schafft das Gerät das nicht, genau einmal in 720 × 1280 */
    int baue(File ziel, boolean gleichKlein) throws Exception {
        try {
            if (gleichKlein) throw new IOException("Probe des Auswegs");
            einmal(ziel, breite, hoehe, 6_000_000);
            return breite;
        } catch (Abgebrochen e) {
            throw e;
        } catch (Exception e) {
            if (halt.getAsBoolean()) throw new Abgebrochen();
            einmal(ziel, 720, 1280, 3_000_000);
            return 720;
        }
    }

    private void einmal(File ziel, int w, int h, int rate) throws Exception {
        if (ziel.exists() && !ziel.delete()) throw new IOException("alt");
        boolean gut = false;
        spur = -1;
        geschrieben = 0;
        muxerLaeuft = false;
        textur = new int[ebenen.length];
        try {
            starte(ziel, w, h, rate);
            int n = bilder.length();
            int[] zuletzt = letzteBilder(n);
            for (int k = 0; k < n; k++) {
                if (halt.getAsBoolean()) throw new Abgebrochen();
                zeichne(bilder.getJSONArray(k), w, h);
                EGLExt.eglPresentationTimeANDROID(anzeige, flaeche, k * 1_000_000_000L / fps);
                if (!EGL14.eglSwapBuffers(anzeige, flaeche)) throw new IOException("Bild " + k);
                leere(false);
                for (int t = 0; t < textur.length; t++) if (zuletzt[t] == k) weg(t);
                fortschritt.accept((k + 1) * 100 / n);
            }
            codec.signalEndOfInputStream();
            leere(true);
            gut = true;
        } finally {
            boolean zu = raeumeAuf();
            if (!gut || !zu) {
                ziel.delete();
                if (gut) throw new IOException("Film nicht abgeschlossen");
            }
        }
        pruefe(ziel, w, h);
    }

    private int[] letzteBilder(int n) throws JSONException {
        int[] z = new int[ebenen.length];
        java.util.Arrays.fill(z, -1);
        for (int k = 0; k < n; k++) {
            JSONArray q = bilder.getJSONArray(k);
            for (int i = 0; i < q.length(); i++) z[q.getJSONArray(i).getInt(0)] = k;
        }
        return z;
    }

    /* Encoder und Zeichenfläche */

    private void starte(File ziel, int w, int h, int rate) throws Exception {
        MediaFormat f = MediaFormat.createVideoFormat(MediaFormat.MIMETYPE_VIDEO_AVC, w, h);
        String name = new MediaCodecList(MediaCodecList.REGULAR_CODECS).findEncoderForFormat(f);
        if (name == null) throw new IOException("kein Encoder für " + w);
        f.setInteger(MediaFormat.KEY_COLOR_FORMAT, MediaCodecInfo.CodecCapabilities.COLOR_FormatSurface);
        f.setInteger(MediaFormat.KEY_BIT_RATE, rate);
        f.setInteger(MediaFormat.KEY_FRAME_RATE, fps);
        f.setInteger(MediaFormat.KEY_I_FRAME_INTERVAL, 1);
        f.setInteger(MediaFormat.KEY_COLOR_STANDARD, MediaFormat.COLOR_STANDARD_BT709);
        f.setInteger(MediaFormat.KEY_COLOR_RANGE, MediaFormat.COLOR_RANGE_LIMITED);
        f.setInteger(MediaFormat.KEY_COLOR_TRANSFER, MediaFormat.COLOR_TRANSFER_SDR_VIDEO);
        codec = MediaCodec.createByCodecName(name);
        codec.configure(f, null, null, MediaCodec.CONFIGURE_FLAG_ENCODE);
        eingang = codec.createInputSurface();
        egl();
        codec.start();
        muxer = new MediaMuxer(ziel.getPath(), MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4);
        gl();
    }

    private void egl() throws IOException {
        anzeige = EGL14.eglGetDisplay(EGL14.EGL_DEFAULT_DISPLAY);
        int[] v = new int[2];
        if (!EGL14.eglInitialize(anzeige, v, 0, v, 1)) throw new IOException("EGL");
        int[] will = {
            EGL14.EGL_RED_SIZE, 8, EGL14.EGL_GREEN_SIZE, 8, EGL14.EGL_BLUE_SIZE, 8, EGL14.EGL_ALPHA_SIZE, 8,
            EGL14.EGL_RENDERABLE_TYPE, EGL14.EGL_OPENGL_ES2_BIT, RECORDABLE, 1, EGL14.EGL_NONE
        };
        EGLConfig[] c = new EGLConfig[1];
        int[] zahl = new int[1];
        if (!EGL14.eglChooseConfig(anzeige, will, 0, c, 0, 1, zahl, 0) || zahl[0] < 1) throw new IOException("EGL-Wahl");
        kontext = EGL14.eglCreateContext(anzeige, c[0], EGL14.EGL_NO_CONTEXT, new int[] { EGL14.EGL_CONTEXT_CLIENT_VERSION, 2, EGL14.EGL_NONE }, 0);
        if (kontext == null || kontext == EGL14.EGL_NO_CONTEXT) throw new IOException("EGL-Kontext");
        flaeche = EGL14.eglCreateWindowSurface(anzeige, c[0], eingang, new int[] { EGL14.EGL_NONE }, 0);
        if (flaeche == null || flaeche == EGL14.EGL_NO_SURFACE) throw new IOException("EGL-Fläche");
        if (!EGL14.eglMakeCurrent(anzeige, flaeche, flaeche, kontext)) throw new IOException("EGL-Bindung");
    }

    private void gl() throws IOException {
        int vs = schattierer(GLES20.GL_VERTEX_SHADER,
            "attribute vec2 p;uniform mat3 m;varying vec2 t;void main(){t=p;vec3 q=m*vec3(p,1.0);gl_Position=vec4(q.xy,0.0,1.0);}");
        int fs = schattierer(GLES20.GL_FRAGMENT_SHADER,
            "precision highp float;varying vec2 t;uniform sampler2D s;uniform float a;void main(){gl_FragColor=texture2D(s,t)*a;}");
        programm = GLES20.glCreateProgram();
        GLES20.glAttachShader(programm, vs);
        GLES20.glAttachShader(programm, fs);
        GLES20.glLinkProgram(programm);
        int[] ok = new int[1];
        GLES20.glGetProgramiv(programm, GLES20.GL_LINK_STATUS, ok, 0);
        if (ok[0] == 0) throw new IOException("Shader");
        GLES20.glUseProgram(programm);
        ortM = GLES20.glGetUniformLocation(programm, "m");
        ortA = GLES20.glGetUniformLocation(programm, "a");
        ortP = GLES20.glGetAttribLocation(programm, "p");
        FloatBuffer ecken = ByteBuffer.allocateDirect(32).order(ByteOrder.nativeOrder()).asFloatBuffer();
        ecken.put(new float[] { 0, 0, 1, 0, 0, 1, 1, 1 }).position(0);
        GLES20.glEnableVertexAttribArray(ortP);
        GLES20.glVertexAttribPointer(ortP, 2, GLES20.GL_FLOAT, false, 0, ecken);
        GLES20.glEnable(GLES20.GL_BLEND);
        // Die Bilder kommen mit eingerechneter Deckkraft
        GLES20.glBlendFunc(GLES20.GL_ONE, GLES20.GL_ONE_MINUS_SRC_ALPHA);
    }

    private static int schattierer(int art, String text) throws IOException {
        int s = GLES20.glCreateShader(art);
        GLES20.glShaderSource(s, text);
        GLES20.glCompileShader(s);
        int[] ok = new int[1];
        GLES20.glGetShaderiv(s, GLES20.GL_COMPILE_STATUS, ok, 0);
        if (ok[0] == 0) throw new IOException("Shader " + art);
        return s;
    }

    /* Zeichnen */

    private void zeichne(JSONArray q, int w, int h) throws Exception {
        GLES20.glViewport(0, 0, w, h);
        GLES20.glClearColor(0, 0, 0, 1);
        GLES20.glClear(GLES20.GL_COLOR_BUFFER_BIT);
        float x = 2f / breite, y = 2f / hoehe;
        for (int i = 0; i < q.length(); i++) {
            JSONArray v = q.getJSONArray(i);
            GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, lade(v.getInt(0)));
            GLES20.glUniform1f(ortA, (float) v.getDouble(1));
            float a = (float) v.getDouble(2), b = (float) v.getDouble(3), c = (float) v.getDouble(4), d = (float) v.getDouble(5);
            float e = (float) v.getDouble(6), f = (float) v.getDouble(7);
            // Spaltenweise: Einheitsquadrat → Bildpunkte → Koordinaten von −1 bis 1, y nach oben
            GLES20.glUniformMatrix3fv(ortM, 1, false, new float[] { a * x, -b * y, 0, c * x, -d * y, 0, e * x - 1, 1 - f * y, 1 }, 0);
            GLES20.glDrawArrays(GLES20.GL_TRIANGLE_STRIP, 0, 4);
        }
        int fehler = GLES20.glGetError();
        if (fehler != GLES20.GL_NO_ERROR) throw new IOException("GL " + fehler);
    }

    /** Eine Ebene wird erst geladen, wenn sie zum ersten Mal zu sehen ist */
    private int lade(int nr) throws IOException {
        if (textur[nr] != 0) return textur[nr];
        BitmapFactory.Options o = new BitmapFactory.Options();
        o.inScaled = false;
        Bitmap b = BitmapFactory.decodeFile(new File(ordner, ebenen[nr]).getPath(), o);
        if (b == null) throw new IOException("Ebene " + nr);
        int[] t = new int[1];
        GLES20.glGenTextures(1, t, 0);
        GLES20.glBindTexture(GLES20.GL_TEXTURE_2D, t[0]);
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MIN_FILTER, GLES20.GL_LINEAR);
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_MAG_FILTER, GLES20.GL_LINEAR);
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_S, GLES20.GL_CLAMP_TO_EDGE);
        GLES20.glTexParameteri(GLES20.GL_TEXTURE_2D, GLES20.GL_TEXTURE_WRAP_T, GLES20.GL_CLAMP_TO_EDGE);
        GLUtils.texImage2D(GLES20.GL_TEXTURE_2D, 0, b, 0);
        b.recycle();
        return textur[nr] = t[0];
    }

    private void weg(int nr) {
        if (textur[nr] == 0) return;
        GLES20.glDeleteTextures(1, new int[] { textur[nr] }, 0);
        textur[nr] = 0;
    }

    /* Fertige Bilder vom Encoder in die Datei */

    private void leere(boolean ende) throws IOException {
        MediaCodec.BufferInfo i = new MediaCodec.BufferInfo();
        long bis = SystemClock.elapsedRealtime() + 20_000;
        while (true) {
            int b = codec.dequeueOutputBuffer(i, ende ? 10_000 : 0);
            if (b == MediaCodec.INFO_TRY_AGAIN_LATER) {
                if (!ende) return;
                if (halt.getAsBoolean()) throw new Abgebrochen();
                if (SystemClock.elapsedRealtime() > bis) throw new IOException("Encoder antwortet nicht");
            } else if (b == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) {
                if (muxerLaeuft) throw new IOException("Format");
                spur = muxer.addTrack(codec.getOutputFormat());
                muxer.start();
                muxerLaeuft = true;
            } else if (b >= 0) {
                ByteBuffer d = codec.getOutputBuffer(b);
                boolean config = (i.flags & MediaCodec.BUFFER_FLAG_CODEC_CONFIG) != 0;
                if (d != null && i.size > 0 && !config) {
                    if (!muxerLaeuft) throw new IOException("Reihenfolge");
                    d.position(i.offset);
                    d.limit(i.offset + i.size);
                    muxer.writeSampleData(spur, d, i);
                    geschrieben++;
                }
                codec.releaseOutputBuffer(b, false);
                if ((i.flags & MediaCodec.BUFFER_FLAG_END_OF_STREAM) != 0) return;
            }
        }
    }

    /** Gibt alles wieder frei, auch nach einem Fehler. false heißt: Die Datei ist nicht sauber abgeschlossen */
    private boolean raeumeAuf() {
        boolean gut = true;
        if (textur != null && kontext != EGL14.EGL_NO_CONTEXT) for (int t = 0; t < textur.length; t++) weg(t);
        if (codec != null) {
            try {
                codec.stop();
            } catch (Exception e) {
                // Der Encoder war schon stehen geblieben
            }
            codec.release();
            codec = null;
        }
        if (anzeige != EGL14.EGL_NO_DISPLAY) {
            EGL14.eglMakeCurrent(anzeige, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_CONTEXT);
            if (flaeche != EGL14.EGL_NO_SURFACE) EGL14.eglDestroySurface(anzeige, flaeche);
            if (kontext != EGL14.EGL_NO_CONTEXT) EGL14.eglDestroyContext(anzeige, kontext);
            EGL14.eglReleaseThread();
            EGL14.eglTerminate(anzeige);
        }
        anzeige = EGL14.EGL_NO_DISPLAY;
        kontext = EGL14.EGL_NO_CONTEXT;
        flaeche = EGL14.EGL_NO_SURFACE;
        if (eingang != null) eingang.release();
        eingang = null;
        if (muxer != null) {
            try {
                if (muxerLaeuft) muxer.stop();
                else gut = false;
            } catch (Exception e) {
                gut = false;
            }
            muxer.release();
            muxer = null;
        }
        return gut;
    }

    /** Eine Spur, H.264, richtige Größe, alle Bilder da. Sonst gilt der Film als misslungen */
    private void pruefe(File datei, int w, int h) throws IOException {
        MediaExtractor x = new MediaExtractor();
        try {
            x.setDataSource(datei.getPath());
            if (x.getTrackCount() != 1) throw new IOException("Spuren");
            MediaFormat f = x.getTrackFormat(0);
            if (!MediaFormat.MIMETYPE_VIDEO_AVC.equals(f.getString(MediaFormat.KEY_MIME))) throw new IOException("Format");
            if (f.getInteger(MediaFormat.KEY_WIDTH) != w || f.getInteger(MediaFormat.KEY_HEIGHT) != h) throw new IOException("Größe");
            long soll = bilder.length() * 1_000_000L / fps, ist = f.getLong(MediaFormat.KEY_DURATION);
            if (geschrieben != bilder.length() || Math.abs(soll - ist) > 200_000) throw new IOException("Dauer");
        } finally {
            x.release();
        }
    }
}
