package de.nyala.app;

import android.content.Context;
import android.media.AudioAttributes;
import android.os.Build;
import android.os.VibrationAttributes;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.provider.Settings;
import android.view.HapticFeedbackConstants;
import android.view.View;

/**
 * Nyalas Handschrift unter dem Finger. Welches Signal wann kommt, entscheidet die Web-App, und zwar erst nach dem Speichern.
 * Einzelne Ticks gehören der Ansicht, damit gelten die Einstellungen von Android. Folgen gibt es nur, wo das Gerät Stärken abstufen kann,
 * sonst bleibt es bei einem Tick
 */
final class Haptik {

    private Haptik() {}

    static void gib(View v, String art) {
        if (v == null) return;
        switch (art) {
            case "undo":
                v.performHapticFeedback(HapticFeedbackConstants.CLOCK_TICK);
                break;
            case "lampe":
                v.performHapticFeedback(HapticFeedbackConstants.CONTEXT_CLICK);
                break;
            case "licht":
                folge(v, new long[] { 0, 11, 55, 15 }, new int[] { 0, 80, 0, 130 }, new float[] { .35f, .6f }, 50);
                break;
            case "voll":
                folge(v, new long[] { 0, 13, 48, 16, 48, 24 }, new int[] { 0, 80, 0, 140, 0, 210 }, new float[] { .35f, .6f, .9f }, 45);
                break;
            case "abschluss":
                folge(v, new long[] { 0, 16, 60, 22, 60, 34 }, new int[] { 0, 70, 0, 130, 0, 190 }, new float[] { .3f, .55f, .85f }, 60);
                break;
            default:
                v.performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY);
        }
    }

    private static void folge(View v, long[] zeiten, int[] staerken, float[] stufen, int pause) {
        Context c = v.getContext();
        Vibrator m = c.getSystemService(Vibrator.class);
        if (m == null || !m.hasVibrator() || !beruehrungAn(c)) return;
        VibrationEffect e = null;
        if (Build.VERSION.SDK_INT >= 30 && m.areAllPrimitivesSupported(VibrationEffect.Composition.PRIMITIVE_CLICK)) {
            VibrationEffect.Composition k = VibrationEffect.startComposition();
            for (int i = 0; i < stufen.length; i++) k.addPrimitive(VibrationEffect.Composition.PRIMITIVE_CLICK, stufen[i], i == 0 ? 0 : pause);
            e = k.compose();
        } else if (m.hasAmplitudeControl()) {
            e = VibrationEffect.createWaveform(zeiten, staerken, -1);
        }
        if (e == null) {
            v.performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY);
            return;
        }
        if (Build.VERSION.SDK_INT >= 33) m.vibrate(e, VibrationAttributes.createForUsage(VibrationAttributes.USAGE_TOUCH));
        else m.vibrate(e, new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ASSISTANCE_SONIFICATION).setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build());
    }

    /** Ab Android 13 prüft das System das Berührungsfeedback selbst, davor steht es in den Einstellungen */
    @SuppressWarnings("deprecation")
    private static boolean beruehrungAn(Context c) {
        return Build.VERSION.SDK_INT >= 33 || Settings.System.getInt(c.getContentResolver(), Settings.System.HAPTIC_FEEDBACK_ENABLED, 1) != 0;
    }
}
