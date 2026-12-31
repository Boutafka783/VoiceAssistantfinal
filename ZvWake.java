package com.zevorix.assistant.service;

import java.util.ArrayList;
import java.util.List;

/** Offline, speaker-dependent wake phrase matching (MFCC + DTW). Pure Java: no Android, no network. */
public final class ZvWake {
    public static final int RATE = 16000, CHUNK = 160, SAMPLES = 3;
    private static final int FRAME = 400, HOP = 160, FFT = 512, BANDS = 26, COEFFS = 12;

    /** Cuts a stream of 10 ms chunks into utterances of 0.3 to 2.5 s. */
    public static final class Segmenter {
        private final List<short[]> pre = new ArrayList<>(), voice = new ArrayList<>();
        private double floor = 100;
        private int loud, quiet;
        private boolean active;

        /** @return the finished utterance, or null while there is none. */
        public short[] feed(short[] chunk) {
            double sum = 0;
            for (short s : chunk) sum += (double) s * s;
            double rms = Math.sqrt(sum / chunk.length);
            boolean speech = rms > Math.max(180, floor * 3);
            if (!active) {
                if (!speech) floor = 0.95 * floor + 0.05 * rms;
                pre.add(chunk.clone());
                if (pre.size() > 20) pre.remove(0);
                loud = speech ? loud + 1 : 0;
                if (loud >= 4) { active = true; quiet = 0; voice.clear(); voice.addAll(pre); pre.clear(); }
                return null;
            }
            voice.add(chunk.clone());
            quiet = speech ? 0 : quiet + 1;
            if (voice.size() > 300) { floor = Math.max(floor, rms); reset(); return null; }  // steady noise or long talk
            if (quiet < 35) return null;
            int keep = voice.size() - quiet + 8;
            short[] out = null;
            if (keep >= 40 && keep <= 260) {
                out = new short[keep * CHUNK];
                for (int i = 0; i < keep; i++) System.arraycopy(voice.get(i), 0, out, i * CHUNK, CHUNK);
            }
            reset();
            return out;
        }

        private void reset() { active = false; loud = 0; voice.clear(); }
    }

    public static float[][] features(short[] pcm) {
        int frames = Math.max(0, (pcm.length - FRAME) / HOP + 1);
        float[][] out = new float[frames][COEFFS];
        int[] edge = new int[BANDS + 2];
        double top = mel(7600), low = mel(100);
        for (int i = 0; i < edge.length; i++) {
            double m = low + (top - low) * i / (BANDS + 1);
            edge[i] = (int) Math.round(700 * (Math.pow(10, m / 2595) - 1) * FFT / RATE);
        }
        double[] re = new double[FFT], im = new double[FFT], band = new double[BANDS];
        double[] mean = new double[COEFFS];
        for (int f = 0; f < frames; f++) {
            for (int i = 0; i < FFT; i++) { re[i] = 0; im[i] = 0; }
            for (int i = 0; i < FRAME; i++) {
                int p = f * HOP + i;
                double x = pcm[p] - (p > 0 ? 0.97 * pcm[p - 1] : 0);
                re[i] = x * (0.54 - 0.46 * Math.cos(2 * Math.PI * i / (FRAME - 1)));
            }
            fft(re, im);
            for (int b = 0; b < BANDS; b++) {
                double e = 0;
                for (int k = edge[b]; k < edge[b + 2]; k++) {
                    double w = k < edge[b + 1] ? (k - edge[b]) / (double) Math.max(1, edge[b + 1] - edge[b])
                            : (edge[b + 2] - k) / (double) Math.max(1, edge[b + 2] - edge[b + 1]);
                    e += w * (re[k] * re[k] + im[k] * im[k]);
                }
                band[b] = Math.log(e + 1e4);
            }
            for (int c = 0; c < COEFFS; c++) {
                double v = 0;
                for (int b = 0; b < BANDS; b++) v += band[b] * Math.cos(Math.PI * (c + 1) * (b + 0.5) / BANDS);
                out[f][c] = (float) v;
                mean[c] += v;
            }
        }
        for (float[] row : out) for (int c = 0; c < COEFFS; c++) row[c] -= mean[c] / frames;
        return out;
    }

    /** DTW distance per step; infinite when the two lengths are too different. */
    public static double distance(float[][] a, float[][] b) {
        int n = a.length, m = b.length;
        if (n == 0 || m == 0 || n > m * 1.6 || m > n * 1.6) return Double.POSITIVE_INFINITY;
        int band = Math.max(Math.abs(n - m), Math.max(n, m) / 5) + 1;
        double[] prev = new double[m + 1], cur = new double[m + 1];
        java.util.Arrays.fill(prev, Double.POSITIVE_INFINITY);
        prev[0] = 0;
        for (int i = 1; i <= n; i++) {
            java.util.Arrays.fill(cur, Double.POSITIVE_INFINITY);
            int mid = i * m / n;
            for (int j = Math.max(1, mid - band); j <= Math.min(m, mid + band); j++) {
                double d = 0;
                for (int c = 0; c < COEFFS; c++) { double x = a[i - 1][c] - b[j - 1][c]; d += x * x; }
                cur[j] = Math.sqrt(d) + Math.min(prev[j - 1], Math.min(prev[j], cur[j - 1]));
            }
            double[] t = prev; prev = cur; cur = t;
        }
        return prev[m] / (n + m) * 2;
    }

    /** Acceptance limit learned from the enrolled samples; -1 when they do not sound alike. */
    public static double threshold(List<float[][]> templates) {
        double worst = 0;
        for (int i = 0; i < templates.size(); i++)
            for (int j = i + 1; j < templates.size(); j++)
                worst = Math.max(worst, distance(templates.get(i), templates.get(j)));
        if (!(worst < 30)) return -1;
        return Math.max(9, worst * 1.15);
    }

    public static boolean matches(List<float[][]> templates, double limit, float[][] heard) {
        int close = 0;
        double best = Double.POSITIVE_INFINITY, sum = 0;
        for (float[][] t : templates) {
            double d = distance(t, heard);
            best = Math.min(best, d);
            sum += d;
            if (d <= limit) close++;
        }
        return close >= 2 && best <= limit && sum / templates.size() <= limit * 1.1;
    }

    private static double mel(double hz) { return 2595 * Math.log10(1 + hz / 700); }

    private static void fft(double[] re, double[] im) {
        int n = re.length;
        for (int i = 1, j = 0; i < n; i++) {
            int bit = n >> 1;
            for (; (j & bit) != 0; bit >>= 1) j ^= bit;
            j ^= bit;
            if (i < j) { double t = re[i]; re[i] = re[j]; re[j] = t; t = im[i]; im[i] = im[j]; im[j] = t; }
        }
        for (int len = 2; len <= n; len <<= 1) {
            double ang = -2 * Math.PI / len, wr = Math.cos(ang), wi = Math.sin(ang);
            for (int i = 0; i < n; i += len) {
                double cr = 1, ci = 0;
                for (int k = 0; k < len / 2; k++) {
                    int p = i + k, q = p + len / 2;
                    double xr = re[q] * cr - im[q] * ci, xi = re[q] * ci + im[q] * cr;
                    re[q] = re[p] - xr; im[q] = im[p] - xi; re[p] += xr; im[p] += xi;
                    double t = cr * wr - ci * wi; ci = cr * wi + ci * wr; cr = t;
                }
            }
        }
    }
}
