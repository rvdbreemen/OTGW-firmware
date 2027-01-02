#!/usr/bin/env python3
"""TASK-4047: tests for .claude/skills/dl-remote-telemetry/scripts/sensor_stats.py.

Every series here is synthetic, with a known step, known Gaussian noise and known spikes on top of a slow drift, so the
script's answers can be compared with what was put in. Nothing here is real telemetry.
Run: python tests/test_sensor_stats.py
"""
import contextlib, datetime as dt, io, json, math, os, random, statistics, subprocess, sys, tempfile, unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / ".claude" / "skills" / "dl-remote-telemetry" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import sensor_stats as ss  # noqa: E402

T0 = 1_798_761_600_000     # 2027-01-01T00:00:00Z
UNIT = "abcdef2345"        # a made-up telemetry id, only used as a folder name
RUN = "2027-01-02_0000_24h"
SIGMA = 0.03               # Gaussian noise put on the room sensor, C
STEP = 0.01                # its quantisation step, C
SPIKES = 12                # isolated samples 1.0 C off
N = 4000                   # ticks, one per 30 s
DRIFT = 1.0                # the room itself swings +/- 1.0 C over 6 hours


def iso(ms):
    return dt.datetime.fromtimestamp(ms / 1000.0, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.") + "%03dZ" % (ms % 1000)


def room_series(sigma=SIGMA, step=STEP, spikes=SPIKES, n=N, seed=4047, drift=DRIFT):
    """[(t_ms, value)]: slow drift + Gaussian noise, rounded to `step`, with `spikes` isolated samples 1.0 C off."""
    rnd = random.Random(seed)
    hit = {100 + i * ((n - 200) // max(spikes, 1)) for i in range(spikes)}
    out = []
    for i in range(n):
        v = 20.0 + drift * math.sin(2 * math.pi * i * 30 / 21600.0) + rnd.gauss(0.0, sigma)
        if i in hit:
            v += 1.0 if (i // 7) % 2 else -1.0
        out.append((T0 + i * 30_000, round(round(v / step) * step, 2)))
    return out


def codes(values, scale, every_ms=30_000):
    """[(t_ms, code)] for series_stats from values in C."""
    return [(T0 + i * every_ms, int(round(v / scale))) for i, v in enumerate(values)]


def gauss_values(sigma, step, n=6000, seed=1, hold=1):
    """Flat 20 C with Gaussian noise, rounded to `step`; each source value is repeated `hold` times."""
    rnd, out, v = random.Random(seed), [], 0.0
    for i in range(n):
        if i % hold == 0:
            v = round((20.0 + rnd.gauss(0.0, sigma)) / step) * step
        out.append(v)
    return out


def ema(series, tau_s=45.0):
    """The firmware's room filter (SATcontrol.ino satRoomFiltered: alpha = dt / (45 s + dt))."""
    out, y, last = [], None, None
    for t, v in series:
        if y is None:
            y = v
        else:
            d = (t - last) / 1000.0
            y += d / (tau_s + d) * (v - y)
        last = t
        out.append(y)
    return out


def write_bundle(root, raw, frames=(), out_c=7.2, extra_ticks=(), frames_bytes=None):
    """A bundle folder as dl_telemetry.py leaves it, under <root>/remote-telemetry/<id>/<run>; returns its path."""
    bundle = Path(root) / "remote-telemetry" / UNIT / RUN
    (bundle / "decoded").mkdir(parents=True)
    with open(bundle / "decoded" / "sat_ticks.log", "w", encoding="utf-8", newline="\n") as fh:
        for (t, v), room in zip(raw, ema(raw)):
            out = out_c(t) if callable(out_c) else out_c
            fh.write("%s SATTICK room=%.2f raw=%.2f rv=1 target=20.5 out=%.1f osrc=O curve=33.20 flame=0 flow=47.8 "
                     "ret=45.3 rsrc=OT dhw=0\n" % (iso(t), room, v, out))
        if raw:
            fh.write("%s SATTICK target=20.5 mode=1 flame=1 flow=55.0 ret=40.0 fc=V fage=1 rc=V rage=1 rsrc=OT dhw=1\n"
                     % iso(raw[-1][0] + 30_000))
        for line in extra_ticks:
            fh.write(line + "\n")
    if frames_bytes is not None:
        (bundle / "decoded" / "frames.csv").write_bytes(frames_bytes)
    else:
        with open(bundle / "decoded" / "frames.csv", "w", encoding="utf-8", newline="\n") as fh:
            fh.write("t_utc,t_ms,src,id,name,value,raw,kind\n")
            for t, src, msgid, value, kind in frames:
                word = int(round(value * 256)) & 0xFFFF
                fh.write("%s,%d,%s,%d,x,x,0x%04X,%s\n" % (iso(t), t, src, msgid, word, kind))
    return str(bundle)


def run_main(args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        rc = ss.main(args)
    return rc, out.getvalue(), err.getvalue()


def noise_is_right(stats):
    """The noise of the synthetic room sensor, within 10 % of what was put in (the noise and its rounding)."""
    want = math.sqrt(SIGMA ** 2 + STEP ** 2 / 12.0)
    got = stats["series"]["tick_raw"].get("noise_c")
    return got is not None and abs(got - want) <= 0.10 * want


class KnownSeries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        raw = room_series()
        frames = []
        for i, (t, v) in enumerate(raw):
            frames.append((t + 500, "T", 24, v + 0.30, "WRITE-DATA"))       # thermostat reads 0.30 C higher
            frames.append((t + 600, "B", 24, v + 0.30, "WRITE-ACK"))        # the boiler's echo must not count twice
            frames.append((t + 700, "B", 25, round((45 + 10 * math.sin(i / 300.0)) * 2) / 2.0, "READ-ACK"))  # 0.5 C step
            frames.append((t + 800, "B", 27, 0.0, "DATA-INVALID"))          # a boiler without an outside sensor
        cls.bundle = write_bundle(cls.tmp.name, raw, frames)
        cls.stats = ss.analyse(cls.bundle)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_the_step_is_the_one_put_in(self):
        self.assertEqual(self.stats["series"]["tick_raw"]["step_c"], STEP)
        self.assertEqual(self.stats["series"]["ot25_flow"]["step_c"], 0.5)

    def test_the_noise_is_the_one_put_in_within_ten_percent(self):
        self.assertTrue(noise_is_right(self.stats), self.stats["series"]["tick_raw"])

    def test_a_plain_standard_deviation_of_the_values_fails_the_same_check(self):
        """The drift of the room (+/- 1.0 C) is not noise. An estimator that takes the spread of the values reports
        about 0.7 C and must fail the check the real estimator passes."""
        real = ss.estimate_noise
        ss.estimate_noise = lambda segs, grid=1.0: (statistics.pstdev([c for s in segs for c in s]), False)
        try:
            self.assertFalse(noise_is_right(ss.analyse(self.bundle)), "the check cannot tell noise from drift")
        finally:
            ss.estimate_noise = real
        self.assertTrue(noise_is_right(ss.analyse(self.bundle)))

    def test_every_spike_is_counted_once_and_is_not_a_jump(self):
        s = self.stats["series"]["tick_raw"]
        self.assertEqual((s["spikes"], s["jumps"]), (SPIKES, 0))
        self.assertGreater(s["change_max_c"], 0.8)                 # the spikes are in the maximum ...
        self.assertLess(s["change_p95_c"], 4 * SIGMA)              # ... and not in the 95th percentile
        self.assertAlmostEqual(s["change_p99_c"], 2.576 * math.sqrt(2) * SIGMA, delta=0.012)  # 0.109; the 95th is 0.083
        self.assertAlmostEqual(s["spike_limit_c"], ss.SPIKE_K * s["noise_c"], delta=0.002)

    def test_the_interval_and_the_covered_time_are_the_ones_of_the_ticks(self):
        s = self.stats["series"]["tick_raw"]
        self.assertEqual((s["interval_median_s"], s["interval_max_s"], s["n"]), (30.0, 30.0, N))
        self.assertAlmostEqual(s["covered_h"], (N - 1) * 30 / 3600.0, delta=0.01)

    def test_the_filter_reduction_is_the_one_of_a_45_s_filter_on_noise(self):
        """alpha = 30/(45+30) = 0.4. Variance of the tick-to-tick change, in C^2:
        raw:  2 x (0.03^2 + 0.01^2/12)                = 0.001817   (noise and its rounding)
        room: 0.4^2 x 2 x 0.000908 / (2 - 0.4)        = 0.000182   (the same noise after the filter)
              + 2 x 0.01^2/12                         = 0.000017   (rounding of room= to 0.01 C)
        both: + (2 pi / 720)^2 / 2                    = 0.000038   (the 6 h swing of 1.0 C, which the filter lets through)
        ratio = sqrt(0.001855 / 0.000237) = 2.80; 3.16 without rounding and swing. 2.65 to 2.95 is accepted."""
        f = self.stats["filter"]
        self.assertEqual(f["status"], "ok")
        self.assertGreater(f["reduction"], 2.65)
        self.assertLess(f["reduction"], 2.95)
        self.assertAlmostEqual(f["raw_tick_to_tick_rms_c"], math.sqrt(0.001855), delta=0.003)
        self.assertAlmostEqual(f["left_out_share"], SPIKES * 12 / N, delta=0.005)   # each spike is two changes over 0.5 C
        # raw - room over all ticks: the noise the filter takes off (0.03 x sqrt(1 - 0.25) = 0.026) and the spikes
        self.assertGreater(f["raw_minus_room_rms_c"], 0.026)
        self.assertLess(f["raw_minus_room_rms_c"], 0.07)

    def test_two_sources_show_their_offset_and_their_spread(self):
        o = self.stats["overlap"]["tick_raw_minus_ot24_room"]
        self.assertEqual(o["status"], "ok")
        self.assertAlmostEqual(o["mean_c"], -0.30, delta=0.03)      # 30 s stale thermostat sample against noisy raw
        # difference of two noisy samples 30 s apart: sqrt(2) x 0.030 = 0.043 C, and the 12 spikes of 1.0 C on top
        self.assertGreater(o["stdev_c"], 0.040)
        self.assertLess(o["stdev_c"], 0.095)
        self.assertLess(o["equal_share"], 0.05)

    def test_a_source_that_never_answers_is_not_enough_data_and_never_zero(self):
        s = self.stats["series"]["ot27_outside"]
        self.assertEqual((s["status"], s["n"]), (ss.NOT_ENOUGH, 0))
        self.assertNotIn("noise_c", s)
        self.assertEqual(self.stats["overlap"]["tick_out_minus_ot27_outside"]["status"], ss.NOT_ENOUGH)
        self.assertIn("| Outside, boiler (MsgID 27) | 0 | not enough data |", ss.render_md(self.stats))

    def test_every_figure_carries_window_count_and_method(self):
        s = self.stats["series"]["tick_raw"]
        window = {"from": "2027-01-01T00:00:00Z", "to": "2027-01-02T09:19:30Z"}
        self.assertEqual(s["window"], window)
        self.assertEqual(self.stats["filter"]["window"], window)
        self.assertEqual(self.stats["overlap"]["tick_raw_minus_ot24_room"]["window"],
                         {"from": "2027-01-01T00:00:30Z", "to": "2027-01-02T09:19:30Z"})     # the first tick has no frame yet
        for key in ("window", "step_c", "noise_c", "change_c", "spikes", "jumps", "reversals_per_h", "interval_s", "filter",
                    "overlap"):
            self.assertIn(key, self.stats["methods"])
        md = ss.render_md(self.stats)
        self.assertIn("from 2027-01-01T00:00:00Z to 2027-01-02T09:19:30Z", md)
        self.assertIn("%", md.split("## Room filter")[1].split("##")[0], "the left-out share is printed as a percentage")


class NoiseEstimator(unittest.TestCase):
    """series_stats on flat Gaussian series: what was put in comes out, over the range the method claims."""

    def check(self, sigma, step, scale, tolerance):
        s = ss.series_stats(codes(gauss_values(sigma, step), scale), scale)
        want = math.sqrt(sigma ** 2 + step ** 2 / 12.0)
        self.assertIsNotNone(s["noise_c"], s.get("noise_note"))
        self.assertAlmostEqual(s["noise_c"], want, delta=tolerance * want, msg="sigma %g step %g" % (sigma, step))
        self.assertEqual(s["spikes"], 0, "Gaussian noise alone holds no spike")
        return s

    def test_noise_near_one_step_is_right_within_ten_percent(self):
        self.check(0.012, 0.01, 0.01, 0.10)         # fails with a median that is not interpolated inside its bin
        self.check(0.008, 0.01, 0.01, 0.10)

    def test_a_sensor_with_a_step_of_a_tenth_in_units_of_1_256_is_right_within_ten_percent(self):
        for sigma in (0.06, 0.10, 0.15):            # with bins of one code instead of one step all three read 0.105
            s = self.check(sigma, 0.1, 1 / 256.0, 0.10)
            self.assertAlmostEqual(s["grid_c"], 0.1, delta=0.003)

    def test_a_noisy_fine_sensor_is_right_within_five_percent(self):
        self.check(0.3, 0.01, 0.01, 0.05)
        self.check(0.5, 1 / 256.0, 1 / 256.0, 0.05)

    def test_noise_under_half_a_step_is_not_measurable_and_never_a_number(self):
        for sigma, step, scale in ((0.02, 0.1, 0.01), (0.003, 0.01, 0.01), (0.03, 0.1, 1 / 256.0)):
            s = ss.series_stats(codes(gauss_values(sigma, step), scale), scale)
            self.assertIsNone(s["noise_c"])
            self.assertIn(ss.NOT_MEASURABLE, s["noise_note"])
            self.assertNotIn("noise_below_c", s, "a ceiling would be a number the data does not carry")
            self.assertAlmostEqual(s["step_c"], step, delta=0.003)

    def test_a_source_that_updates_slower_than_it_is_sampled_is_not_measurable(self):
        """0.2 C of noise, each value read twice: half of the differences are 0. That says nothing about the noise, and
        the repeats must not turn the other half into spikes."""
        self.assertAlmostEqual(ss.series_stats(codes(gauss_values(0.2, 0.01), 0.01), 0.01)["noise_c"], 0.2, delta=0.02)
        for hold in (2, 3, 12):
            s = ss.series_stats(codes(gauss_values(0.2, 0.01, hold=hold), 0.01), 0.01)
            self.assertIsNone(s["noise_c"])
            self.assertIn("updates slower than it is sampled", s["noise_note"])
            self.assertLess(s["spikes"], 10, "hold %d" % hold)
            self.assertGreater(s["spike_limit_c"], 0.8)

    def test_a_steady_ramp_is_not_measurable_and_the_note_does_not_claim_zeros(self):
        s = ss.series_stats([(T0 + i * 30_000, 2000 + 3 * i) for i in range(300)], 0.01)
        self.assertEqual((s["noise_c"], s["zero_diff_share"]), (None, 0.0))
        self.assertIn("(0 % are 0)", s["noise_note"])

    def test_the_spike_limit_is_five_sigma(self):
        values = gauss_values(0.03, 0.01, n=4000, seed=3)
        for i in range(200, 3800, 300):
            values[i] += 0.27 if (i // 300) % 2 else -0.27          # 12 excursions of 9 sigma: spikes (not at 10 sigma)
        for i in range(350, 3800, 300):
            values[i] += 0.075                                       # 12 of 2.5 sigma: not spikes
        s = ss.series_stats(codes(values, 0.01), 0.01)
        self.assertAlmostEqual(s["spike_limit_c"], 5 * s["noise_c"], delta=0.002)
        self.assertEqual(s["spikes"], 12)
        wide = ss.series_stats(codes(values, 0.01), 0.01, k=13.0)      # 0.39 C: four sigma above the excursions
        self.assertEqual(wide["spikes"], 0)

    def test_on_a_quiet_sensor_the_spike_limit_comes_from_the_changes_it_does_make(self):
        values = [20.0 + 0.01 * ((i // 40) % 2) for i in range(2000)]      # one code up and down, every 20 minutes
        values[500] += 0.04                                                 # 4 steps: under the limit
        values[1500] += 0.07                                                # 7 steps: a spike
        s = ss.series_stats(codes(values, 0.01), 0.01)
        self.assertIsNone(s["noise_c"])
        self.assertAlmostEqual(s["spike_limit_c"], 0.052, delta=0.001)     # 5 x 1.4826 x 1 step / sqrt(2), over 2.5 steps
        self.assertEqual(s["spikes"], 1)
        coarse = [20.0 + 0.5 * ((i // 40) % 2) + (0.5 if i % 400 == 7 else 0.0) for i in range(2000)]
        s = ss.series_stats(codes(coarse, 1 / 256.0), 1 / 256.0, k=0.5)    # k so small that the floor of 2.5 steps decides
        self.assertAlmostEqual(s["spike_limit_c"], 1.25, delta=0.01)
        self.assertEqual(s["spikes"], 0)

    def test_the_step_is_the_smallest_difference_and_the_mode_the_most_frequent(self):
        values, v = [], 20.0
        for i in range(600):
            v += (0.01 if i % 50 == 0 else 0.02) * (1 if (i // 10) % 2 else -1)
            values.append(v)
        s = ss.series_stats(codes(values, 0.01), 0.01)
        self.assertEqual((s["step_c"], s["step_mode_c"]), (0.01, 0.02))

    def test_temperatures_below_zero_keep_their_sign(self):
        frames = [(T0 + i * 30_000, "B", 27, -3.0 + 0.5 * ((i // 20) % 11), "READ-ACK") for i in range(660)]
        raw = [(T0 + i * 30_000 + 5000, 20.0) for i in range(660)]
        with tempfile.TemporaryDirectory() as tmp:
            stats = ss.analyse(write_bundle(tmp, raw, frames, out_c=lambda t: -3.0 + 0.5 * ((((t - T0) // 30_000) // 20) % 11) + 1.0))
        s = stats["series"]["ot27_outside"]
        self.assertEqual((s["min_c"], s["max_c"], s["step_c"]), (-3.0, 2.0, 0.5))
        self.assertEqual((s["change_max_c"], s["jumps"]), (5.0, 2))     # from +2.0 back to -3.0, twice in three rounds
        o = stats["overlap"]["tick_out_minus_ot27_outside"]
        self.assertEqual((o["status"], o["equal_within_c"]), ("ok", 0.051))
        self.assertAlmostEqual(o["mean_c"], 1.0, delta=0.01)       # the tick's outside source reads 1.0 C higher
        self.assertLess(o["stdev_c"], 0.01)
        self.assertEqual(o["equal_share"], 0.0)


class EdgeCases(unittest.TestCase):
    def test_a_value_that_never_changes_gives_no_step_and_no_noise(self):
        with tempfile.TemporaryDirectory() as tmp:
            s = ss.analyse(write_bundle(tmp, [(T0 + i * 30_000, 20.0) for i in range(200)]))["series"]["tick_raw"]
        self.assertEqual((s["step_c"], s["noise_c"], s["spikes"], s["change_max_c"]), (None, None, 0, 0.0))
        self.assertIn("never changed", s["noise_note"])

    def test_few_samples_are_not_enough_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            stats = ss.analyse(write_bundle(tmp, room_series(n=20, spikes=0)))
        self.assertEqual(stats["series"]["tick_raw"], {"status": ss.NOT_ENOUGH, "n": 20, "needed": ss.MIN_SAMPLES})
        self.assertEqual(stats["filter"]["status"], ss.NOT_ENOUGH)
        s = ss.series_stats(codes(gauss_values(0.03, 0.01, n=49), 0.01), 0.01)
        self.assertEqual(s["status"], ss.NOT_ENOUGH)
        self.assertEqual(ss.series_stats(codes(gauss_values(0.03, 0.01, n=50), 0.01), 0.01)["status"], "ok")

    def test_samples_in_many_short_stretches_are_not_enough_data(self):
        """60 samples with a long pause after every second one: 30 differences inside stretches, under the 49 needed."""
        samples = [(T0 + (i // 2) * 600_000 + (i % 2) * 30_000, 2000 + i % 3) for i in range(60)]
        s = ss.series_stats(samples, 0.01)
        self.assertEqual(s["status"], ss.NOT_ENOUGH)
        self.assertNotIn("noise_c", s)
        self.assertNotIn("spikes", s)

    def test_a_filter_with_too_few_quiet_pairs_is_not_enough_data(self):
        raw = [(T0 + i * 30_000, 20.0 + (1.0 if (i // 8) % 2 else 0.0)) for i in range(60)]    # a 1.0 C jump every 8 ticks
        f = ss.filter_stats([{"t_ms": t, "raw": v, "room": r} for (t, v), r in zip(raw, ema(raw))])
        self.assertEqual(f["status"], ss.NOT_ENOUGH)
        self.assertNotIn("reduction", f)

    def test_chatter_between_two_codes_is_counted_per_hour(self):
        raw = [(T0 + i * 30_000, 20.0 + 0.1 * ((i // 2) % 2)) for i in range(480)]      # 4 h: two ticks low, two high
        with tempfile.TemporaryDirectory() as tmp:
            s = ss.analyse(write_bundle(tmp, raw))["series"]["tick_raw"]
        self.assertAlmostEqual(s["reversals_per_h"], 60.0, delta=1.0)                  # one change a minute, each a way back
        self.assertEqual(s["change_interval_median_s"], 60.0)

    def test_a_slow_square_wave_and_a_wide_one_are_not_chatter(self):
        slow = [2000 + ((i // 20) % 2) for i in range(600)]              # B lasts 20 sample intervals: over the window of 10
        self.assertEqual(ss.series_stats([(T0 + i * 30_000, c) for i, c in enumerate(slow)], 0.01)["reversals_per_h"], 0.0)
        wide = [2000 + i // 20 + (3 if i % 60 in (30, 31) else 0) for i in range(600)]   # a staircase with 10 swings of 3 steps
        s = ss.series_stats([(T0 + i * 30_000, c) for i, c in enumerate(wide)], 0.01)
        self.assertEqual((s["step_mode_c"], s["spikes"]), (0.01, 0))
        self.assertEqual(s["reversals_per_h"], 0.0, "a swing of 3 steps was counted as chatter between adjacent codes")

    def test_a_fast_ramp_at_the_start_of_a_stretch_is_not_a_spike(self):
        """Flow after a burner start: 3 C per sample for a minute, then flat. Nothing in it is a spike."""
        raw = [(T0 + i * 30_000, 30.0 + min(i, 8) * 3.0 + 0.01 * (i % 2)) for i in range(300)]
        with tempfile.TemporaryDirectory() as tmp:
            s = ss.analyse(write_bundle(tmp, raw))["series"]["tick_raw"]
        self.assertEqual(s["spikes"], 0)

    def test_a_spike_next_to_the_edge_of_a_stretch_is_one_spike_and_no_jump(self):
        for at in (1, 150, 298):
            values = [20.0 + 0.01 * (i % 2) for i in range(300)]
            values[at] += 1.0
            s = ss.series_stats(codes(values, 0.01), 0.01, jump_c=0.5)
            self.assertEqual((s["spikes"], s["jumps"]), (1, 0), "spike at sample %d" % at)

    def test_a_pause_is_left_out_of_the_differences_and_shows_as_the_maximum_interval(self):
        raw = room_series(n=400, spikes=0)
        late = [(t + 3_600_000, v + 5.0) for t, v in room_series(n=400, spikes=0, seed=1)]   # an hour later, 5 C higher
        with tempfile.TemporaryDirectory() as tmp:
            stats = ss.analyse(write_bundle(tmp, raw + [(t + 400 * 30_000, v) for t, v in late]))
        s = stats["series"]["tick_raw"]
        self.assertEqual((s["stretches"], s["interval_max_s"], s["spikes"], s["jumps"]), (2, 3630.0, 0, 0))
        self.assertLess(s["change_max_c"], 0.5, "the 5 C difference across the pause was counted as a change")
        self.assertAlmostEqual(s["covered_h"], 2 * 399 * 30 / 3600.0, delta=0.01)
        self.assertAlmostEqual(stats["filter"]["left_out_share"], 11 / 800, delta=0.001)     # the tick after the pause and 10 more
        same = [(t + 3_600_000 + 400 * 30_000, v) for t, v in room_series(n=400, spikes=0, seed=1)]    # a pause, no other level
        f = ss.filter_stats([{"t_ms": t, "raw": v, "room": r} for (t, v), r in zip(raw + same, ema(raw + same))])
        self.assertAlmostEqual(f["left_out_share"], 11 / 800, delta=0.001, msg="a pause alone must leave ticks out")

    def test_a_room_that_moves_3_c_and_stays_is_two_jumps_and_no_spike(self):
        """Seen in the field: the room value drops 3 C between two ticks, stays there, and comes back later."""
        raw = [(t, round(v - (3.0 if 1000 <= i < 2000 else 0.0), 2)) for i, (t, v) in enumerate(room_series(spikes=0))]
        with tempfile.TemporaryDirectory() as tmp:
            stats = ss.analyse(write_bundle(tmp, raw))
        s = stats["series"]["tick_raw"]
        self.assertEqual((s["jumps"], s["spikes"], s["jump_limit_c"]), (2, 0, 0.5))
        self.assertTrue(noise_is_right(stats), "two jumps moved the noise figure: %s" % s)
        f = stats["filter"]
        self.assertAlmostEqual(f["left_out_share"], 22 / N, delta=0.001)       # the jump tick and 10 ticks after it, twice
        self.assertGreater(f["reduction"], 2.65, "the tail of a jump in room= was counted as its noise")
        self.assertIsNone(stats["series"]["ot25_flow"].get("jumps"), "flow has no jump limit")

    def test_the_jump_limit_of_the_room_is_half_a_degree(self):
        for size, jumps in ((0.8, 1), (0.4, 0)):
            values = [20.0 + 0.01 * (i % 2) + (size if i >= 150 else 0.0) for i in range(300)]
            self.assertEqual(ss.series_stats(codes(values, 0.01), 0.01, jump_c=0.5)["jumps"], jumps, "a step of %g C" % size)

    def test_a_change_that_stays_gives_a_filter_ratio_of_two(self):
        """rms of the filter's answer to a step over all ticks is alpha / sqrt(1 - (1 - alpha)^2) = 0.5 of the step."""
        raw = [(T0 + i * 30_000, 20.0 + 0.3 * ((i // 100) % 2)) for i in range(3000)]
        f = ss.filter_stats([{"t_ms": t, "raw": v, "room": r} for (t, v), r in zip(raw, ema(raw))])
        self.assertAlmostEqual(f["reduction"], 2.0, delta=0.02)
        self.assertNotIn("note", f)
        slow = [{"t_ms": T0 + i * 60_000, "raw": t["raw"], "room": t["room"]} for i, t in enumerate(
            {"raw": v, "room": r} for (_, v), r in zip(raw, ema(raw)))]
        self.assertIn("not 30 s apart", ss.filter_stats(slow)["note"])

    def test_the_other_source_is_only_used_while_it_is_fresh(self):
        raw = [(T0 + i * 30_000, 20.0 + 0.01 * (i % 3)) for i in range(1000)]
        frames = [(t - 1000, "T", 24, v, "WRITE-DATA") for t, v in raw[:100]]             # the thermostat stops after 100 ticks
        frames += [(T0 + i * 600_000 - 1000, "B", 27, 7.2, "READ-ACK") for i in range(50)]    # outside every 10 minutes
        with tempfile.TemporaryDirectory() as tmp:
            stats = ss.analyse(write_bundle(tmp, raw, frames))
        o = stats["overlap"]["tick_raw_minus_ot24_room"]
        self.assertEqual(o["n"], 100 + 3, "ticks up to 120 s after the last thermostat sample")
        self.assertGreater(o["equal_share"], 0.95)                   # the same value in the same tick
        self.assertLess(abs(o["mean_c"]), 0.005)
        self.assertEqual(o["window"]["to"], "2027-01-01T00:51:00Z")
        p = stats["overlap"]["tick_out_minus_ot27_outside"]
        self.assertEqual((p["status"], p["n"]), ("ok", 1000))        # 600 s old at most, inside the 900 s
        self.assertEqual((p["equal_share"], p["max_age_s"]), (1.0, 900))

    def test_ticks_without_a_valid_room_are_left_out_and_a_nan_outside_does_not_stop_the_run(self):
        raw = [(T0 + i * 30_000, 20.0 + 0.01 * (i % 2)) for i in range(200)]
        extra = ["%s SATTICK room=21.00 raw=21.00 rv=0 target=20.5 out=7.2 osrc=O dhw=0" % iso(T0 + 200 * 30_000),
                 "%s SATTICK room=20.00 raw=20.00 rv=1 target=20.5 out=nan osrc=O dhw=0" % iso(T0 + 201 * 30_000),
                 "%s SATTICK room=nan raw=inf rv=1 target=20.5 out=7.2 osrc=O dhw=0" % iso(T0 + 202 * 30_000),
                 "%s SATTICK room=20.00 raw=20.00 rv=1 target=20.5 out=7.2 osrc=O dhw=0" % iso(T0 + 201 * 30_000),   # same time again
                 "%s SATTICK room=20.0" % iso(T0 + 203 * 30_000)]                                                      # cut off
        frames = [(t - 1000, "B", 27, 7.2, "READ-ACK") for t, _ in raw]
        with tempfile.TemporaryDirectory() as tmp:
            stats = ss.analyse(write_bundle(tmp, raw, frames, extra_ticks=extra))
        self.assertEqual(stats["series"]["tick_raw"]["n"], 201)
        self.assertEqual(stats["series"]["tick_raw"]["max_c"], 20.01)
        self.assertEqual(stats["overlap"]["tick_out_minus_ot27_outside"]["n"], 200)

    def test_samples_with_the_same_time_are_dropped(self):
        base = codes(gauss_values(0.03, 0.01, n=200), 0.01)
        doubled = sorted(base + base)
        s = ss.series_stats(doubled, 0.01)
        self.assertEqual((s["n"], s["same_time_dropped"], s["stretches"], s["interval_median_s"]), (200, 200, 1, 30.0))
        self.assertIsNotNone(s["noise_c"])

    def test_a_frames_file_that_is_not_utf8_is_read(self):
        rows = "t_utc,t_ms,src,id,name,value,raw,kind\r\n" + "".join(
            "x,%d,T,24,Room temperature,20.35 \u00b0C,0x%04X,WRITE-DATA\r\n" % (T0 + i * 30_000, 0x1459 + i % 3)
            for i in range(100))
        for data in (rows.encode("cp1252"), b"\xef\xbb\xbf" + rows.encode("utf-8")):
            with tempfile.TemporaryDirectory() as tmp:
                stats = ss.analyse(write_bundle(tmp, [], frames_bytes=data))
            self.assertEqual(stats["series"]["ot24_room"]["n"], 100)


class FilesAndPrivacy(unittest.TestCase):
    def test_it_writes_two_files_in_decoded_and_refuses_to_write_them_twice(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = write_bundle(tmp, room_series(n=300, spikes=0))
            before = {p.relative_to(tmp).as_posix() for p in Path(tmp).rglob("*")}
            self.assertEqual(run_main([bundle])[0], 0)
            new = {p.relative_to(tmp).as_posix() for p in Path(tmp).rglob("*")} - before
            run = "remote-telemetry/%s/%s/decoded/" % (UNIT, RUN)
            self.assertEqual(new, {run + "sensor_stats.json", run + "sensor_stats.md"})
            text = (Path(bundle) / "decoded" / "sensor_stats.json").read_text(encoding="utf-8")
            self.assertNotIn(UNIT, text + (Path(bundle) / "decoded" / "sensor_stats.md").read_text(encoding="utf-8"))
            self.assertEqual(json.loads(text)["series"]["tick_raw"]["n"], 300)
            rc, _, err = run_main([bundle])
            self.assertEqual(rc, 2)
            self.assertIn("--force", err)
            self.assertEqual(run_main([bundle, "--force"])[0], 0)
            self.assertEqual({p.relative_to(tmp).as_posix() for p in Path(tmp).rglob("*")} - before, new, "no temporary file stays")

    def test_a_folder_without_decoded_is_refused_and_nothing_is_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            rc, _, err = run_main([tmp])
            self.assertEqual(rc, 2)
            self.assertIn("decoded", err)
            self.assertEqual(os.listdir(tmp), [])

    def test_a_decoded_folder_that_is_a_link_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            real = Path(write_bundle(tmp, room_series(n=300, spikes=0))) / "decoded"
            fake = Path(tmp) / "other" / RUN
            fake.mkdir(parents=True)
            if os.name == "nt":
                made = subprocess.run(["cmd", "/c", "mklink", "/J", str(fake / "decoded"), str(real)],
                                      capture_output=True).returncode == 0
            else:
                os.symlink(real, fake / "decoded", target_is_directory=True)
                made = True
            if not made:
                self.skipTest("cannot make a junction here")
            rc, _, err = run_main([str(fake)])
            self.assertEqual(rc, 2)
            self.assertIn("link", err)
            self.assertEqual(sorted(p.name for p in real.iterdir()), ["frames.csv", "sat_ticks.log"])

    def test_force_replaces_a_hard_linked_file_and_leaves_the_other_name_alone(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = write_bundle(tmp, room_series(n=300, spikes=0))
            victim = Path(tmp) / "victim.txt"
            victim.write_text("VICTIM", encoding="utf-8")
            try:
                os.link(victim, Path(bundle) / "decoded" / "sensor_stats.json")
            except OSError:
                self.skipTest("cannot make a hard link here")
            self.assertEqual(run_main([bundle])[0], 2)
            self.assertEqual(run_main([bundle, "--force"])[0], 0)
            self.assertEqual(victim.read_text(encoding="utf-8"), "VICTIM")

    def test_an_error_message_never_holds_the_path_of_the_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = write_bundle(tmp, room_series(n=300, spikes=0))
            (Path(bundle) / "decoded" / "sensor_stats.md").mkdir()            # the second file cannot be written
            rc, _, err = run_main([bundle, "--force"])
            self.assertEqual(rc, 2)
            self.assertNotIn(UNIT, err)
            self.assertNotIn(RUN, err)
            self.assertFalse((Path(bundle) / "decoded" / "sensor_stats.json").exists(), "half a pair was written")
            (Path(bundle) / "decoded" / "sensor_stats.md").rmdir()
            real = ss.read_frames

            def locked(path):
                raise PermissionError(13, "Permission denied", path)
            ss.read_frames = locked                                            # a file another program holds open
            try:
                rc, _, err = run_main([bundle])
                rc2, _, err2 = run_main(["--aggregate", bundle])
            finally:
                ss.read_frames = real
            self.assertEqual((rc, rc2), (2, 2))
            self.assertIn("frames.csv: Permission denied", err)
            self.assertIn("bundle 1 of 1: cannot read frames.csv", err2)
            self.assertNotIn(UNIT, err + err2)
            os.remove(Path(bundle) / "decoded" / "frames.csv")
            (Path(bundle) / "decoded" / "frames.csv").mkdir()                 # is not a file: read as absent
            os.remove(Path(bundle) / "decoded" / "sat_ticks.log")
            rc, out, err = run_main(["--aggregate", bundle, str(Path(tmp) / "nothing-here")])
            self.assertEqual(rc, 2)
            self.assertIn("bundle 2 of 2", err)
            self.assertNotIn(UNIT, err + out)
            self.assertNotIn("nothing-here", err)

    def test_the_aggregate_table_names_no_unit_and_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = write_bundle(tmp, room_series(n=300, spikes=0))
            before = sorted(p.as_posix() for p in Path(tmp).rglob("*"))
            rc, out, _ = run_main(["--aggregate", bundle, bundle])
            self.assertEqual(rc, 0)
            self.assertEqual(sorted(p.as_posix() for p in Path(tmp).rglob("*")), before)
        self.assertNotIn(UNIT, out)
        self.assertNotIn("2027-01-0", out)
        self.assertIn("| tick_raw | A | 300 |", out)
        self.assertIn("| tick_raw | B | 300 |", out)
        self.assertIn("| tick_raw | 2 of 2 | 0.01 (0.01 to 0.01) | 0 |", out)     # the summary over units
        self.assertIn("| ot27_outside | 0 of 2 | - | 0 | - |", out)               # no unit has it: no number

    def test_the_method_text_names_the_settings_of_the_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = write_bundle(tmp, room_series(n=300, spikes=0))
            self.assertEqual(run_main([bundle, "--k", "3"])[0], 0)
            stats = json.loads((Path(bundle) / "decoded" / "sensor_stats.json").read_text(encoding="utf-8"))
            self.assertEqual(stats["settings"]["spike_k"], 3.0)
            self.assertIn("max(3 x sigma", stats["methods"]["spikes"])
            for bad in (["--min-samples", "1"], ["--min-samples", "0"], ["--k", "0"]):
                rc, _, err = run_main([bundle, "--force"] + bad)
                self.assertEqual(rc, 2, bad)
                self.assertIn(bad[0], err)

    def test_the_script_opens_no_connection(self):
        text = (SCRIPTS / "sensor_stats.py").read_text(encoding="utf-8")
        self.assertNotRegex(text, r"\b(urllib|socket|http\.client|requests|subprocess)\b")


if __name__ == "__main__":
    unittest.main()
