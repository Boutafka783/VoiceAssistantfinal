package com.zevorix.assistant.service;

import android.media.AudioFormat;
import android.media.AudioRecord;
import android.media.MediaRecorder;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.List;

/** Reads the microphone directly (no SpeechRecognizer, so no beeps). Audio never leaves the phone. */
public final class ZvWakeMic {
    public interface Events {
        /** 0: waiting for samples; 1..6: samples saved (1..3 «إفتح», 4..6 "Open"); -1: samples differ, start again; -2: microphone error. */
        void onEnroll(int step);
        void onWake();
    }

    /** Two wake words («إفتح» then "Open"), ZvWake.SAMPLES recordings each. */
    public static final int TOTAL = 2 * ZvWake.SAMPLES;

    private final File dir;
    private final Events events;
    private volatile boolean running;
    private Thread thread;

    public ZvWakeMic(File filesDir, Events events) {
        this.dir = filesDir;
        this.events = events;
    }

    private static File sample(File dir, int i) { return new File(dir, "zv_wake2_" + i + ".pcm"); }

    public static boolean isEnrolled(File dir) { return sample(dir, TOTAL - 1).exists(); }

    public static void forget(File dir) {
        for (int i = 0; i < TOTAL; i++) {
            sample(dir, i).delete();
            new File(dir, "zv_wake_" + i + ".pcm").delete(); // recordings of the old single phrase
        }
    }

    public synchronized void start() {
        running = true;
        thread = new Thread(this::run, "zv-wake");
        thread.start();
    }

    /** Returns after the microphone is released. */
    public synchronized void stop() {
        running = false;
        if (thread != null && thread != Thread.currentThread()) {
            try { thread.join(500); } catch (InterruptedException e) { Thread.currentThread().interrupt(); }
        }
        thread = null;
    }

    @SuppressWarnings("MissingPermission")
    private void run() {
        AudioRecord mic = null;
        try {
            int min = AudioRecord.getMinBufferSize(ZvWake.RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT);
            mic = new AudioRecord(MediaRecorder.AudioSource.VOICE_RECOGNITION, ZvWake.RATE,
                    AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT, Math.max(min, ZvWake.RATE));
            if (mic.getState() != AudioRecord.STATE_INITIALIZED) throw new IllegalStateException("mic");
            mic.startRecording();
            List<float[][]> templates = load();
            double[] limits = new double[2];
            for (int g = 0; g < 2; g++)
                limits[g] = templates.size() >= (g + 1) * ZvWake.SAMPLES ? ZvWake.threshold(group(templates, g)) : -1;
            if (templates.size() < TOTAL) events.onEnroll(templates.size());
            ZvWake.Segmenter segmenter = new ZvWake.Segmenter();
            short[] chunk = new short[ZvWake.CHUNK];
            int filled = 0;
            while (running) {
                int n = mic.read(chunk, filled, chunk.length - filled);
                if (n < 0) throw new IllegalStateException("read " + n);
                filled += n;
                if (filled < chunk.length) continue;
                filled = 0;
                short[] said = segmenter.feed(chunk);
                if (said == null) continue;
                float[][] heard = ZvWake.features(said);
                if (templates.size() < TOTAL) {
                    save(sample(dir, templates.size()), said);
                    templates.add(heard);
                    if (templates.size() % ZvWake.SAMPLES == 0) {
                        int g = templates.size() / ZvWake.SAMPLES - 1;
                        limits[g] = ZvWake.threshold(group(templates, g));
                        if (limits[g] < 0) { // redo this word only
                            while (templates.size() > g * ZvWake.SAMPLES) {
                                templates.remove(templates.size() - 1);
                                sample(dir, templates.size()).delete();
                            }
                            events.onEnroll(-1);
                            continue;
                        }
                    }
                    events.onEnroll(templates.size());
                } else if (ZvWake.matches(group(templates, 0), limits[0], heard)
                        || ZvWake.matches(group(templates, 1), limits[1], heard)) {
                    running = false;
                    mic.stop();
                    mic.release();
                    mic = null;
                    events.onWake();
                }
            }
        } catch (Exception e) {
            if (running) events.onEnroll(-2);
        } finally {
            if (mic != null) {
                try { mic.stop(); } catch (Exception ignored) { }
                mic.release();
            }
        }
    }

    private static List<float[][]> group(List<float[][]> all, int g) {
        return all.subList(g * ZvWake.SAMPLES, (g + 1) * ZvWake.SAMPLES);
    }

    private List<float[][]> load() throws IOException {
        List<float[][]> out = new ArrayList<>();
        for (int i = 0; i < TOTAL && sample(dir, i).exists(); i++) {
            File f = sample(dir, i);
            byte[] raw = new byte[(int) f.length()];
            try (FileInputStream in = new FileInputStream(f)) {
                for (int off = 0, n; off < raw.length && (n = in.read(raw, off, raw.length - off)) > 0; off += n) { }
            }
            short[] pcm = new short[raw.length / 2];
            ByteBuffer.wrap(raw).asShortBuffer().get(pcm);
            out.add(ZvWake.features(pcm));
        }
        return out;
    }

    private static void save(File f, short[] pcm) throws IOException {
        ByteBuffer b = ByteBuffer.allocate(pcm.length * 2);
        b.asShortBuffer().put(pcm);
        try (FileOutputStream out = new FileOutputStream(f)) { out.write(b.array()); }
    }
}
