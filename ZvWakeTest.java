import com.zevorix.assistant.service.ZvWake;
import java.util.*;

/** Synthetic vowel sequences, not real voices: checks the logic, not real-world accuracy. */
public class ZvWakeTest {
    static final double[][] V = {{730,1090},{270,2290},{300,870},{530,1840},{570,840}};

    static short[] say(long seed, double speed, int... vowels) {
        Random r = new Random(seed);
        int each = (int) (ZvWake.RATE * 0.18 * speed), n = each * vowels.length;
        short[] out = new short[n + ZvWake.RATE];
        double f0 = 120 + r.nextInt(10);
        for (int i = 0; i < out.length; i++) {
            double x = r.nextGaussian() * 30;
            int p = i - ZvWake.RATE / 3;
            if (p >= 0 && p < n) {
                double[] f = V[vowels[p / each]];
                for (double h = f0; h < 3500; h += f0) {
                    double gain = Math.exp(-Math.pow((h - f[0]) / 130, 2)) + 0.6 * Math.exp(-Math.pow((h - f[1]) / 180, 2)) + 0.01;
                    x += 2500 * gain * Math.sin(2 * Math.PI * h * p / ZvWake.RATE);
                }
            }
            out[i] = (short) Math.max(-32000, Math.min(32000, x));
        }
        return out;
    }

    static List<short[]> cut(short[] pcm) {
        ZvWake.Segmenter s = new ZvWake.Segmenter();
        List<short[]> out = new ArrayList<>();
        for (int i = 0; i + 160 <= pcm.length; i += 160) {
            short[] u = s.feed(Arrays.copyOfRange(pcm, i, i + 160));
            if (u != null) out.add(u);
        }
        return out;
    }

    static float[][] f(short[] pcm) {
        List<short[]> u = cut(pcm);
        check(u.size() == 1, "one utterance, got " + u.size());
        return ZvWake.features(u.get(0));
    }

    static void check(boolean ok, String what) { if (!ok) throw new AssertionError(what); }

    public static void main(String[] args) {
        check(cut(new short[ZvWake.RATE * 3]).isEmpty(), "silence");
        List<float[][]> t = new ArrayList<>();
        t.add(f(say(1, 1.0, 0,1,2,3))); t.add(f(say(2, 1.1, 0,1,2,3))); t.add(f(say(3, 0.92, 0,1,2,3)));
        double limit = ZvWake.threshold(t);
        check(limit > 0, "enrolment");
        for (long s = 10; s < 30; s++)
            check(ZvWake.matches(t, limit, f(say(s, 0.9 + (s % 5) * 0.05, 0,1,2,3))), "same phrase " + s);
        int[][] others = {{3,2,1,0},{4,4,4,4},{1,3,1,3},{2,0,4,1},{0,0,0,0},{4,3,2,1}};
        for (int[] o : others) check(!ZvWake.matches(t, limit, f(say(50, 1.0, o))), "other phrase " + Arrays.toString(o));
        check(!ZvWake.matches(t, limit, f(say(51, 2.0, 0,1,2,3))), "much slower");
        System.out.println("ZvWake: all checks passed, limit=" + limit);
    }
}
