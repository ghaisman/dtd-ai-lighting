"""
tools/transcribe_lanes.py — onset LANE transcription for the note-resolution
laser rebuild (RL-BRIEF section 4.7).

WHAT THIS PRODUCES
    docs/shows/<song>_timeline.json  ["lanes"]     additive, NORMATIVE
    docs/shows/<song>_lanes.md                     human lane sheet (16-step
                                                   strings, bar by bar)
    logs/gate/lanes_<tag>_click.wav                audition proof
    logs/gate/lanes_<tag>_metrics.json             every number in the report

WHY IT IS BUILT THE WAY IT IS
    The user distrusts automated analysis. Transcription is the one place it is
    unavoidable, so nothing here is allowed to be a single detector's opinion:

      * EVERY lane is detected by at least three methods, two of which share no
        code and no pre-processing:
            M1 flux-mix    band-limited superflux on the RAW MIX.  No source
                           separation, no third-party detector.  Fully
                           independent of M3.
            M2 flux-stem   the same detector on the demucs (htdemucs) stem for
                           that lane.  Shares the detector with M1, not the
                           audio.
            M3 mm-stem     madmom's CNNOnsetProcessor (in the .venv-mm sidecar)
                           on the same stem.  Shares the audio with M2, not the
                           detector.  Shares NOTHING with M1.
            M4 mm-mix      madmom on the raw mix — lane-agnostic. Used as the
                           global timing/density referee, never as a lane vote.
      * an onset is PUBLISHED only when >= 2 of {M1,M2,M3} agree inside
        AGREE_TOL_S. 3/3 = "high", 2/3 = "med".  A single-method peak is
        published only when it is very strong, and is flagged "low" so a
        choreographer can see exactly which hits are one detector's word.
      * every published onset keeps its RAW time.  The grid snap (bar, beat16)
        and the residual are recorded beside it; residual > OFFGRID_MS is
        flagged, because RL-BRIEF L11 wants those hits authored to `at.t_s`,
        not to the grid.
      * the result is cross-checked against the annex's VERIFIED landmarks.
        A lane that disagrees with a landmark is wrong, not the landmark, so
        those checks are reported as PASS/FAIL, not silently reconciled.

GRID
    Taken verbatim from the annex (`bpm` block).  Never re-estimated here.

USAGE
    .venv/Scripts/python.exe tools/transcribe_lanes.py --song overthinker
    .venv/Scripts/python.exe tools/transcribe_lanes.py --song overthinker --no-write
    optional: --no-demucs (M2/M3 unavailable -> lanes degrade to M1-only and
    every onset is flagged "low"), --no-madmom, --force (ignore caches).

The stem cache lives under logs/cache/stems/<tag>/ (logs/ is gitignored); it is
rebuildable in ~3 min of CPU by deleting it and re-running.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# ── analysis constants ────────────────────────────────────────────────
SR = 44100                 # the annex analysed at 44.1 kHz mono; match it
# MULTI-RESOLUTION, and for a measured reason.  A 2048-point (46 ms) window
# smears a sharp high-band transient ~20 ms EARLY in the flux: with 2048
# everywhere, the crack lane sat at a -14.9 ms systematic residual against the
# grid while the kick lane sat at +1.8 ms.  With 1024 everywhere the crack
# comes right (-3.5 ms) but the 30-110 Hz kick band loses resolution and the
# kick drifts to +9.9 ms.  So each lane names the window its band needs:
# LOW bands take 2048 (frequency), MID/HIGH bands take 1024 (time).
N_FFTS = (1024, 2048)
HOP = 128                  # 2.90 ms -> 344.53 frames/s.  The publishable
                           # precision of every onset time below.
FPS = SR / HOP
RISE_FRAC = 0.60           # attack time = flux crosses this fraction of the
                           # peak, searching back 30 ms (see pick_peaks).
                           # CALIBRATED, not chosen: swept 0.3 / 0.5 / 0.6 /
                           # 0.7 against the annex's five verified instants
                           # (the four impacts + the 202.501 pickup).  0.3 put
                           # the lanes 6.0 ms early on average, 0.6 and 0.7
                           # both 4.4 ms; 0.6 also gives the smallest
                           # song-wide signed residual against the grid
                           # (-2.6 .. +5.0 ms across the five lanes).

AGREE_TOL_S = 0.040        # method-to-method agreement window.  madmom's CNN
                           # runs at 100 fps (10 ms quantisation) and carries a
                           # small systematic offset, so a tighter window would
                           # measure madmom's frame rate, not disagreement.
OFFGRID_MS = 25.0          # RL-BRIEF: flag residual > 25 ms (author to t_s)
SOLO_Z = 6.0               # in DEGRADED mode only (fewer than three
                           # methods available), a lone peak this strong is
                           # published and flagged "low".  With all three
                           # methods live a 1-of-3 detection is NOT
                           # published: M1 sees the raw mix, so its low band
                           # is kick AND bass and it alone cannot tell them
                           # apart (measured: 976 M1 "kicks" against 242 on
                           # the drum stem).
CLICK_SONG_DB = -12.0      # the song sits at -12 dB under the clicks

# ── per-song configuration ────────────────────────────────────────────
SONGS = {
    "overthinker": {
        "tag": "ot",
        "wav": "music/INZO - Overthinker.wav",
        "timeline": "docs/shows/inzo_overthinker_timeline.json",
        "sheet": "docs/shows/inzo_overthinker_lanes.md",
        "steps_per_bar": 16,
        # sections are the annex landmarks, in order
        "sections": [
            ("intro_speech",   0.000,   5.334),
            ("pad_speech",     5.334,  26.667),
            ("groove_speech", 26.667,  48.000),
            ("build1",        48.000,  69.335),
            ("drop1",         69.335,  90.668),
            ("drop1b",        90.668, 114.665),
            ("breakdown",    114.665, 138.664),
            ("return",       138.664, 159.997),
            ("build2",       159.997, 181.335),
            ("drop2",        181.335, 202.728),
            ("drop2b",       202.728, 227.950),
            ("outro",        227.950, 245.328),
            ("tail",         245.328, 268.000),
        ],
        # instants the lanes MUST agree with (RL-BRIEF L16 / the annex)
        "impacts": [69.335, 90.668, 181.335, 202.728],
        "pickups": [202.501],
        # the music's own gap: nothing may be transcribed inside it
        "silences": [(181.020, 181.322)],
        # every speech landmark in the annex, with its kind.  The tool
        # does NOT assume where the monologue ends -- it MEASURES the
        # phrases and then proves each landmark lands inside one.
        # htdemucs cannot separate INZO's dry spoken-word intro, so the MIX
        # is spliced in as the voice carrier there (see ACAP_STEM_DROP_DB).
        "acappella": True,
        "speech_landmarks": [(0.05, "speech_start"), (86.29, "speech"),
                             (118.372, "speech_start"),
                             (138.295, "speech_end"),
                             (179.850, "speech_start"),
                             (181.013, "speech_end"), (200.477, "speech"),
                             (226.662, "speech_start"),
                             (245.306, "speech_end")],
        "drop_sections": ["drop1", "drop1b", "drop2", "drop2b"],
    },
    # GRiZ x Levity - Pop Off.  4 beats per bar at 142.000 BPM, so a bar is 16
    # sixteenths and a step is 105.634 ms.  Every instant below is READ from
    # docs/shows/levity_pop_off_timeline.json (the verified landmark table);
    # this table only says WHICH landmark is which KIND of check.
    # BAR NUMBERING: the annex's landmark table is 1-based; grid bars here are
    # 0-based (t = 0.0374 + bar*1.69014085), so annex bar N = lane-sheet bar N-1.
    "popoff": {
        "tag": "popoff",
        "wav": "music/Levity - Pop Off.wav",
        "timeline": "docs/shows/levity_pop_off_timeline.json",
        "sheet": "docs/shows/levity_pop_off_lanes.md",
        "steps_per_bar": 16,
        "sections": [
            ("intro",       0.000,  13.559),
            ("hookA",      13.559,  40.598),
            ("starve",     40.598,  43.155),
            ("drop2",      43.155,  71.023),
            ("mid_break",  71.023,  84.544),
            ("drop2b",     84.544, 111.593),
            ("breakdown", 111.593, 125.111),
            ("build1",    125.111, 138.629),
            ("build2",    138.629, 152.150),
            ("kill",      152.150, 155.530),
            ("reprise",   155.530, 160.610),
            ("void",      160.610, 162.291),
            ("drop3",     162.291, 188.490),
            ("outro",     188.490, 191.028),
            ("tail",      191.028, 196.116),
        ],
        # (t, tolerance_s).  The tolerance is the LANDMARK's own published
        # precision_ms, not a number chosen to make the check pass.  All five
        # of these are razor edges measured on the RAW WAVEFORM (the annex
        # quotes |y| per 1 ms window at drop 1, drop 2 and drop 3), which is
        # why they are 15-25 ms and not the 60-100 ms a swell would need.
        "impacts": [(13.5587, 0.030), (43.1556, 0.030), (84.5441, 0.030),
                    (155.5304, 0.040), (162.2910, 0.030)],
        # DROP 2 is half a bar early (beat 3 of bar 26) and DROP 1's vocal
        # enters 0.81 s ahead of the impact; both are published as measured.
        "pickups": [12.750],
        # nothing is force-deleted on this track: every verified gap is
        # CHECKED (quiet_windows) rather than enforced, so the check measures
        # the transcription instead of measuring itself.
        "silences": [],
        # (t0, t1, lanes-that-must-be-empty, label, lead_ms).
        # `lead_ms` is a TRAILING allowance: the event that ENDS the gap owns
        # its own attack.  200 ms is one measured re-entry lead on this track
        # (the annex publishes a +28.9 ms sub lag at every impact and a
        # -103 ms anticipation at bar 21).  Anything found inside the
        # allowance is REPORTED, never hidden.
        "quiet_windows": [
            # THE BIGGEST VERIFIED GAP IN THE FILE.  The annex measures the
            # <150 Hz 20 ms RMS median at -64.5 dBFS (max -30.4) across the
            # whole intro: there is no sub at all before DROP 1.
            (0.000, 13.559, ("kick", "wub"),
             "the track carries NO energy below 150 Hz before DROP 1", 200),
            # 1.5 bars of engineered sub void; <150 Hz median -54.6 dBFS.
            (40.900, 43.155, ("kick", "wub"),
             "1.5-bar sub void before DROP 2 (annex bars 25-26.5)", 200),
            # one bar of void; <150 Hz median -44.8 dBFS over 160.85-162.29.
            (160.850, 162.291, ("kick", "wub"),
             "one-bar sub void before DROP 3 (annex bar 96)", 200),
            # the sub is killed at bar 112.5 while the top plays on.
            (188.560, 189.333, ("kick", "wub"),
             "outro sub kill, annex bar 112.5 -> last hit on annex bar 113", 200),
            # <150 Hz median -61.9 dBFS after the final hit.
            (189.700, 196.116, ("kick", "wub"),
             "nothing below 150 Hz survives the final hit", 200),
        ],
        # (lane, t0, t1, period_ms, tol_ms, label).  Nothing on this track
        # behaves like Angst's tape-stop tick train, so this is empty by
        # measurement, not by omission: the only near-silence between 13.6 s
        # and 188.5 s is a single 46 ms window at 160.775 s and the two 10/37
        # ms dips beside it, none of which form a regular train.
        "pulse_trains": [],
        # the vocal is loud and stem-dominant everywhere it exists (dominance
        # 0.0 to -6.6 dB on every phrase the annex publishes), so no window
        # needs the dominance gate relaxed.
        "dominance_relax": [],
        # (lane, t0, t1, label) - the lane MUST carry at least one onset here
        "required_lane_windows": [
            ("vocal", 12.750, 28.100,
             "hook A - the longest continuous vocal in the track (15.35 s)"),
            ("vocal", 32.750, 40.550, "hook A phrase 2"),
            ("vocal", 43.150, 43.850, "the vocal stab ON drop 2"),
            ("vocal", 109.900, 113.500, "vocal through the breakdown edge"),
            ("vocal", 148.200, 152.100,
             "pre-drop vocal - it ends 50 ms before the bar-91 filter kill"),
            ("vocal", 160.850, 162.150,
             "solo vocal inside the final void, ending 141 ms before DROP 3"),
            ("vocal", 188.150, 194.900, "outro vocal over the decay"),
        ],
        # (lanes, t0, t1, label) - ANY of the lanes must fire in the window.
        "required_lane_windows_any": [
            (("kick", "wub"), 13.559, 13.859,
             "DROP 1 - the first sub in the track"),
            (("kick", "wub"), 43.155, 43.455,
             "DROP 2 - anticipated to beat 3 of bar 26"),
            (("kick", "wub"), 84.544, 84.844,
             "DROP 2b, out of a 145 ms total sub void"),
            (("kick", "wub"), 155.530, 155.830, "reprise slam (annex bar 93)"),
            (("kick", "wub"), 162.291, 162.591, "DROP 3 (annex bar 97)"),
            # the annex publishes last_hit at 189.3328 s with a precision of
            # +-25 ms, so the window opens 25 ms before it.  (It matters: the
            # kick lane answers at 189.318 s, 15 ms early.)
            (("kick", "wub", "snare"), 189.308, 189.633,
             "the last hit, exactly on annex bar 113"),
        ],
        # THE single biggest simultaneous low-end event in the file: the annex
        # measures a +50.63 dB 2 s low-band step at DROP 1, the largest in the
        # track, out of 13.5 s with no sub at all.
        # `pair_tol` is 120 ms and the reason is measured: the annex publishes
        # a +28.9 ms median sub lag behind the broadband transient at every
        # impact (sd 0.3 ms over nine of them), so a 60 ms pairing window
        # would be within one standard production offset of splitting one
        # impact into two.
        "max_pair": {"t": 13.5587, "lanes": ("kick", "wub"), "tol": 0.030,
                     "pair_tol": 0.120, "name": "drop 1 - first sub in the track"},
        # NO a cappella carrier on this track, and the reason is measured.
        # The splice's premise is "drums and bass are absent AND the vocals
        # stem has nothing AND the mix is loud, therefore the mix IS the
        # voice".  Nine windows on this track satisfy it and only some of them
        # contain a voice: 0.00-12.60 s is a SYNTH (pyin returns a dead-stable
        # f0 of 164-165 Hz with a harmonic stack at 330/495/660/990/1320/1485
        # Hz - E3, no formant motion), 40.95-41.55 s is the white-noise riser
        # inside the pre-drop sub void, and 195.45-196.05 s is the reverb
        # tail.  Splicing the mix in would transcribe a synth pad, a riser and
        # a tail as speech.  Where there IS a voice it is on the vocals stem
        # at 43-50 dB with a dominance of 0.0 to -6.6 dB, so nothing is lost.
        "acappella": False,
        # Every pair is one PHRASE of the vocals-stem 300-3500 Hz gate
        # (level >= p98-32 dB AND stem within 8 dB of the mix), with gaps
        # shorter than HALF A BAR (0.845 s) treated as breaths and phrases
        # under 0.4 s dropped.  Three vocal-dominant windows the same gate
        # finds are deliberately NOT listed as speech, because pyin says
        # they are not: 10.150-11.000 s is the intro synth's harmonics
        # (f0 pinned at 164-165 Hz), and 137.450-138.550 / 142.200-142.800 s
        # are a SUSTAINED vocal pad in build 2 (f0 385.4 Hz, sd 9.1 Hz -
        # one held G4, no syllable onsets).  The vocal LANE agrees: it
        # transcribes no onsets at all across 137.45-138.55 s.
        "speech_landmarks": [
            (12.750, "speech_start"), (28.100, "speech_end"),
            (32.750, "speech_start"), (40.500, "speech_end"),
            (43.200, "speech_start"), (43.750, "speech_end"),
            (50.050, "speech_start"), (50.950, "speech_end"),
            (52.150, "speech_start"), (57.300, "speech_end"),
            (58.850, "speech_start"), (59.350, "speech_end"),
            (60.550, "speech_start"), (63.650, "speech_end"),
            (65.650, "speech_start"), (67.600, "speech_end"),
            (69.950, "speech_start"), (79.650, "speech_end"),
            (82.900, "speech_start"), (84.500, "speech_end"),
            (86.700, "speech_start"), (87.900, "speech_end"),
            (90.550, "speech_start"), (92.000, "speech_end"),
            (96.550, "speech_start"), (98.550, "speech_end"),
            (100.200, "speech_start"), (101.400, "speech_end"),
            (104.050, "speech_start"), (105.550, "speech_end"),
            (109.900, "speech_start"), (112.600, "speech_end"),
            (115.750, "speech_start"), (118.950, "speech_end"),
            (123.850, "speech_start"), (125.050, "speech_end"),
            (130.650, "speech_start"), (132.000, "speech_end"),
            (148.200, "speech_start"), (152.100, "speech_end"),
            (153.150, "speech_start"), (155.600, "speech_end"),
            (160.850, "speech_start"), (162.150, "speech_end"),
            (174.150, "speech_start"), (175.800, "speech_end"),
            (181.500, "speech_start"), (182.350, "speech_end"),
            (185.350, "speech_start"), (185.800, "speech_end"),
            (188.150, "speech_start"), (194.900, "speech_end"),
        ],
        "drop_sections": ["hookA", "drop2", "drop2b", "drop3"],
        "annex_notes": [
            "DROP 2 IS NOT ON A DOWNBEAT AND THE LANES MUST SHOW IT. The "
            "annex places it at 43.1556 s = beat 3 of bar 26, half a bar "
            "(845 ms) ahead of the bar-27 phrase line, and 19.6 ms behind "
            "that half-bar. In lane-sheet numbering (0-based bars) that is "
            "bar 25, step 8. Any cue authored to a bar line here fires "
            "845 ms late. The batch songbrain artifact made exactly that "
            "mistake (43.9786 s).",
            "THE SUB IS ~29 ms BEHIND THE TRANSIENT AT EVERY IMPACT. "
            "Measured on the raw waveform with a zero-phase filter and a "
            "centred window, the <150 Hz 50 % crossing lands +28.9 ms after "
            "the broadband attack at bars 33/51/53/61/83/103/105/111/113 "
            "(sd 0.3 ms); drop 1 is the only exception at +9.6 ms. It is a "
            "property of the sub sound, not of the analysis - the figure "
            "moves with the filter corner (+44 ms at 80 Hz, +26.6 ms at "
            "200 Hz) and with the crossing fraction (+21 ms at 10 %). "
            "Expect the wub lane to sit systematically later than the kick "
            "lane at section boundaries, and author flashes to the kick.",
            "THE INTRO HAS NO LOW END AT ALL. <150 Hz 20 ms RMS has a median "
            "of -64.5 dBFS and a maximum of -30.4 across 0.05-13.55 s, "
            "against -10.8 dBFS median immediately after DROP 1. The kick "
            "and wub lanes are empty for the first 8 bars by construction, "
            "and that is the music, not a gate. A low-end-driven look will "
            "find nothing before 13.56 s.",
            "THE INTRO IS A SYNTH, NOT A VOICE. pyin over 4-13 s returns a "
            "dead-stable f0 of 164-165 Hz (IQR 164-165) and the spectrum is "
            "a clean harmonic stack at 330/495/660/825/990/1320/1485 Hz on "
            "an E3 fundamental. The demucs vocals stem sits 51-65 dB under "
            "the mix there and the mix is within 0.2 dB of the 'other' stem, "
            "so the LEAD lane carries the intro figure and the VOCAL lane is "
            "correctly empty until 12.75 s.",
            "PERCUSSION RUNS ON STRAIGHT 8ths, WITH NO BACKBEAT. Folding the "
            "superflux drums-stem onsets onto the 16-step bar over the drop "
            "sections gives a snare-lane histogram of 16/6/15/7/16/2/16/5/"
            "16/0/13/3/17/5/15/1 (drop 2) - every even step loaded, every "
            "odd step near-empty - and a kick histogram that is close to "
            "uniform across the even steps. There is no 2-and-4 accent to "
            "hang a look on; the structure lives in the bar and half-bar "
            "fills, not in the groove.",
            "USE `off16`, NOT `offgrid`. At 142.000 BPM in 4/4 the 1/32 "
            "lattice is 52.8 ms, so no onset can be more than 26.4 ms from "
            "some authorable subdivision and OFFGRID_MS is 25.0 - the "
            "offgrid column is arithmetic, not a finding. The informative "
            "column is `off16` (more than 25 ms off the 105.6 ms step): "
            "measured over 13-190 s the superflux kick lane is 33.1 % off16 "
            "and the snare lane 12.2 %, with signed medians of -4.3 ms and "
            "-2.8 ms. The music sits a few milliseconds AHEAD of the 1/16 "
            "grid; author those hits to `at.t_s`.",
            "TWO PHRASE CHAINS. Every section boundary is on an 8-bar line, "
            "but bars 9/17/25 and 97/105/113 are 1 mod 8 while bars "
            "27/35/43/51/67/75/83/91 are 3 mod 8. The 2-bar shift is "
            "introduced by the half-bar-early DROP 2 and undone by the "
            "6-bar pre-drop-3 block (kill 91, reprise 93, void 96, drop 97). "
            "A show authored on a naive 8-bar-from-the-top phrase clock will "
            "be 2 bars out for the entire middle of the track.",
            "THE TRACK IS EXACTLY 116 BARS. 33.9 ms of digital silence, then "
            "the first audible sample on bar 1 (+5 ms); the last sample "
            "above 3e-4 at 196.1076 s against bar 117 at 196.0937 s "
            "(+14 ms). Both edits are on the grid.",
        ],
    },
    # Angst.  3 beats per bar at 150.010 BPM, so a bar is 12 sixteenths and a
    # step is 100.0 ms exactly.  Every instant below is READ from
    # docs/shows/inzo_angst_timeline.json (the verified landmark table); this
    # table only says WHICH landmark is which KIND of check.
    # BAR NUMBERING: the annex's landmark table is 1-based; grid bars here are
    # 0-based (t = 0.176 + bar*1.19992), so annex bar N = lane-sheet bar N-1.
    "angst": {
        "tag": "angst",
        "wav": "music/INZO - Angst.wav",
        "timeline": "docs/shows/inzo_angst_timeline.json",
        "sheet": "docs/shows/inzo_angst_lanes.md",
        "steps_per_bar": 12,
        "sections": [
            ("lead_in",      0.000,   1.654),
            ("intro_pad",    1.654,  20.575),
            ("buildA",      20.575,  39.773),
            ("drop1",       39.773,  58.972),
            ("breakdown",   58.972,  76.971),
            ("void",        76.971,  78.171),
            ("drop2",       78.171,  97.370),
            ("drop2b",      97.370, 112.968),
            ("full_stop",  112.968, 116.568),
            ("reprise",    116.568, 134.400),
            ("act2_close", 134.400, 135.767),
            ("act3",       135.767, 175.364),
            ("outro",      175.364, 191.050),
            ("tail",       191.050, 202.246),
        ],
        # (t, tolerance_s).  The tolerance is the LANDMARK's own published
        # precision_ms, not a number chosen to make the check pass: drop 1 is
        # a SWELL ("there is no single transient", precision +-100 ms) while
        # the sub entry, drop 2 and the restart slam are edges (+-30/40 ms).
        "impacts": [(20.575, 0.060), (39.773, 0.100), (78.171, 0.060),
                    (116.568, 0.060)],
        "pickups": [],
        # nothing is force-deleted on this track: every verified gap is
        # CHECKED (quiet_windows) rather than enforced, so the check measures
        # the transcription instead of measuring itself.
        "silences": [],
        # (t0, t1, lanes-that-must-be-empty, label, lead_ms).
        # `lead_ms` is a TRAILING allowance: the event that ENDS the gap owns
        # its own attack, and on this track the music's returns run ahead of
        # the grid.  The size is measured, not chosen -- the annex itself
        # publishes the bar-111 re-entry as "~185 ms early ... published as
        # measured, not snapped", so 200 ms is one measured re-entry lead.
        # Anything found inside the allowance is REPORTED, never hidden.
        "quiet_windows": [
            (76.971, 78.171, ("kick", "wub"),
             "one-bar engineered sub void before DROP 2", 200),
            (105.769, 106.969, ("kick", "wub"),
             "DROP 2 one-bar total kill (annex bar 89)", 200),
            (122.568, 123.768, ("kick", "wub"),
             "reprise one-bar kill (annex bar 103)", 200),
            (132.167, 133.180, ("kick", "wub"),
             "reprise one-bar kill #2 (annex bar 111)", 200),
            # THE TAPE STOP IS NOT SILENT, and this is measured on the RAW
            # WAVEFORM with no STFT in the path: through 113.46-114.76 s the
            # file carries a burst peaking at -1.0 dBFS every 100 ms (one
            # 16th), which then accelerates to a ~42 ms roll into the restart
            # slam.  What the annex verifies is the LOW BAND and the
            # broadband RMS ("low-band 2 s step -49.43 dB"), and those really
            # are dead -- so the emptiness check is the LOW-END lanes only,
            # and the tick train is checked POSITIVELY in `pulse_trains`.
            # The window opens at 113.100 because the stop is a DECAY FROM A
            # HIT: bar 95's downbeat carries drop 2b's last full hit.
            (113.100, 116.568, ("kick", "wub"),
             "tape stop - the verified low-band / RMS floor", 200),
        ],
        # (lane, t0, t1, period_ms, tol_ms, label) - the lane must find a
        # regular pulse train here.  This is the mirror of a quiet window: a
        # POSITIVE statement about music the annex's level statistics average
        # away (a 20 ms burst every 100 ms is -7 dB of duty cycle before the
        # decay, so a 2 s RMS window reads it as a floor).
        "pulse_trains": [
            ("snare", 113.100, 115.400, 100.0, 20.0,
             "tape-stop 16th-note tick train"),
        ],
        # (t0, t1, relaxed_dominance_db, why) - the vocal lane's dominance
        # gate is MIX-relative and cannot see a voice that the mix drowns.
        # The annex has already proved this voice by an independent method,
        # and the annex wins over a gate.
        "dominance_relax": [
            (114.900, 116.200, -45.0,
             "annex restart_slam evidence: 'vocals-stem speech inside the "
             "gap: 114.974-116.123 s (peak 23.4 dB)'. Measured here, the "
             "vocals stem sits 17-23 dB UNDER the mix across that speech, "
             "because the tape stop is not silent -- it carries the "
             "full-scale 16th tick train above.  The dominance gate is "
             "therefore structurally blind here; the annex is not."),
        ],
        # (lane, t0, t1, label) - the lane MUST carry at least one onset here
        "required_lane_windows": [
            ("vocal", 114.974, 116.123, "speech inside the tape-stop gap"),
            ("vocal", 31.300, 33.414, "Watts line 1a"),
            ("vocal", 36.711, 38.655, "Watts line 1b"),
            ("vocal", 141.767, 147.876, "monologue phrase 1"),
            ("vocal", 154.924, 165.889, "monologue phrase 3 (longest)"),
            ("vocal", 175.723, 179.612, "final line"),
        ],
        # (lanes, t0, t1, label) - ANY of the lanes must fire in the window.
        # After each one-bar kill the music returns EXACTLY one bar later.
        "required_lane_windows_any": [
            (("kick", "wub"), 106.969, 107.269,
             "kill restore, exactly 1 bar later (annex bar 90)"),
            (("kick", "wub"), 123.768, 124.068,
             "reprise kill restore, exactly 1 bar later (annex bar 104)"),
            (("kick", "wub", "snare"), 112.900, 113.100,
             "the tape stop is a DECAY FROM A HIT on the bar-95 downbeat, "
             "not a cut"),
        ],
        # THE single biggest simultaneous low-end event in the file.
        # `pair_tol` is 250 ms and the reason is measured: htdemucs routes the
        # slam's initial transient to the drums stem and the sustained bass
        # note does not start until 116.75 s (bass stem 45-300 Hz reads
        # 5.4 dB at 116.50 and 35.0 dB at 116.75), so a 60 ms pairing window
        # would split ONE impact into two and no kick+wub pair would exist at
        # the loudest moment of the track.
        "max_pair": {"t": 116.568, "lanes": ("kick", "wub"), "tol": 0.060,
                     "pair_tol": 0.250, "name": "restart slam"},
        # NO a cappella carrier on this track, and the reason is measured,
        # not assumed.  The splice's premise is "drums and bass are absent AND
        # the vocals stem has nothing AND the mix is loud, therefore the mix
        # IS the voice".  On Angst that premise is FALSE: the 6.4-20.5 s pad
        # intro, the 59.9-62.3 s breakdown, the 77.1 s sub void and the
        # 180.7-193.8 s outro all satisfy it while containing no voice at all,
        # so splicing the mix in would transcribe a PAD as speech.  Angst
        # never has a bare voice: every Watts line the annex measures sits on
        # the vocals stem at a 38-40 dB peak (31.3 / 36.7 / 141.8 / 175.7 s),
        # and even the speech inside the tape stop reaches 23.4 dB there.
        "acappella": False,
        "speech_landmarks": [(31.300, "speech_start"), (33.414, "speech_end"),
                             (36.711, "speech_start"), (38.655, "speech_end"),
                             (114.974, "speech_start"),
                             (116.123, "speech_end"),
                             (141.767, "speech_start"),
                             (147.876, "speech_end"),
                             (149.293, "speech_start"),
                             (153.107, "speech_end"),
                             (154.924, "speech_start"),
                             (165.889, "speech_end"),
                             (168.101, "speech_start"),
                             (169.895, "speech_end"),
                             (175.723, "speech_start"),
                             (179.612, "speech_end")],
        # DROP 1 is in the drop set even though it has NO drum kit (annex:
        # "drums-stem 2 s mean is -1.9 dB over 41.9-53.9 s while bass stem
        # holds +47.9") - the groove map must SHOW that, not hide it.
        "drop_sections": ["drop1", "drop2", "drop2b", "reprise"],
        "annex_notes": [
            "TAPE STOP: THE 'FULL SILENCE' IS NOT SILENT. Measured on the RAW "
            "WAVEFORM with no STFT in the path, the 112.968-116.568 s stop "
            "carries a burst peaking at -1.0 dBFS every 100 ms — exactly one "
            "16th at 150.010 BPM — from 113.458 s, and the spacing then "
            "collapses (100, 100, ... 101, 86, 72, 43, 44, 41 ms) into an "
            "accelerating roll that lands on the 116.568 restart slam. 44 "
            "bursts in all; their spectral peaks are 1600-1850 Hz and "
            "5300 Hz. What the annex verifies is true and unaffected: the "
            "LOW band (20-120 Hz) and the broadband RMS really are at the "
            "floor, and the snare lane's 23 onsets over 113.154-115.354 s "
            "are the tick train, one per 16th, not detector noise. The "
            "roll's tail is thinned by the snare lane's 90 ms refractory "
            "period, which is deliberate: 42 ms is 24 Hz and no fixture in "
            "the rig can articulate it.",
            "THE MUSIC RUNS EARLY AGAINST THE VERIFIED GRID. The kick, snare "
            "and lead lanes all sit 14-18 ms BEFORE the 1/16 grid (signed "
            "medians below), while the wub lane sits on it. This is not a "
            "detector offset: the raw-waveform peak of each tape-stop tick "
            "lands ~10 ms before its grid step with no detector involved. "
            "The grid is the annex's and is not re-estimated here; the "
            "residual is published per onset so a cue can be authored to "
            "`t_s` where it matters.",
            "DROP 1 HAS NO DRUM KIT and the lanes show it: 0.31 kick/bar "
            "against 2.00 wub/bar over 39.773-58.972 s, versus 2.25 kick/bar "
            "in DROP 2. The annex says the same thing from the other side "
            "('drums-stem 2 s mean is -1.9 dB over 41.9-53.9 s while bass "
            "stem holds +47.9'). A kick-driven look will be empty here.",
            "THE `offgrid` FLAG IS DEGENERATE ON THIS TRACK -- USE `off16`. "
            "At 150.010 BPM with a 3-beat bar the 1/32 lattice is 50.0 ms, "
            "so no onset anywhere in the file can be more than 25.0 ms from "
            "some authorable subdivision, and OFFGRID_MS is 25.0. Every lane "
            "therefore reports 0 truly-off-grid hits, which is arithmetic, "
            "not a finding. The column that carries the information here is "
            "`off16` (more than 25 ms off the 100 ms STEP): kick 38.8 %, "
            "snare 6.3 %, wub 39.1 %, vocal 50.0 %, lead 45.0 %. Author "
            "those to `at.t_s`.",
            "THE OFF-BEAT IS STEP 10. Across the drop sections the busiest "
            "step after the downbeat is step 10 of 12 (the bar's 6th eighth) "
            "in kick, snare and lead. That is an independent confirmation of "
            "the show file's own reading ('the verified off-beat is beat16 "
            "10 ... fold mean 3.86, second only to the downbeat') — arrived "
            "at here by onset counting, not by envelope folding.",
        ],
    },
}

# ── lane definitions ──────────────────────────────────────────────────
#   stem        demucs source that carries the lane
#   mix_bands   bands used by M1 (raw mix, no separation)
#   stem_bands  bands used by M2 (the stem)
#   min_sep_s   refractory period — below it two "onsets" are one event on a
#               25 ms DMX frame anyway (RL-fixture-envelope 3.5)
#   z_abs/z_rel flux thresholds in local-MAD units: an absolute floor, and a
#               floor above the causal running mean
#   level_drop  THE LEVEL GATE.  A flux peak only counts when the band is
#               actually PLAYING: its level must sit within `level_drop` dB of
#               that band's own 98th percentile over the whole track.  Without
#               it a MAD-normalised flux finds "kicks" in a drumless breakdown,
#               because the normaliser has nothing else to measure.
#   dominance   optional: the stem must also be within N dB of the mix (used
#               to keep the vocal lane on the actual voice and off the bleed)
#
# NOTE ON THE TWO DRUM LANES.  `kick` is the LOW-band drum transient and
# `snare` is the MID/HIGH-band (crack) transient — band roles, not a drum-kit
# taxonomy.  A layered kick+clap appears in BOTH lanes, which is what the lane
# map wants: the low hit takes the size stab (T1), the crack takes the gate
# chop (T3), and a hit that is both is the biggest event in the bar.
# THE A CAPPELLA CARRIER.  Measured, not assumed: htdemucs routes INZO's dry
# spoken-word intro (0 - 5.3 s, no music at all) to the "other" stem, not to
# "vocals" — the vocals stem sits 37 dB below the mix there, and a +20 dB
# pre-gain does not change it (a bare voice is out of the model's training
# distribution).  The annex says the same thing from the other side: "Vocal
# stem IS the mix".  So where the rhythm section is absent AND the vocals stem
# has nothing, the MIX is the voice, and the vocal lane's stem methods run on
# a spliced VOICE signal instead.  Onsets found inside such a window are
# capped at "med" confidence and must carry madmom's vote, because there M1
# and M2 are reading the same audio and are no longer independent.
ACAP_STEM_DROP_DB = 25.0    # drums AND bass this far under the mix
ACAP_VOCAL_DROP_DB = 12.0   # ... while the vocals stem is this far under it

LANES = {
    "kick":  {"stem": "drums",  "mix_bands": [(30, 110)],
              "stem_bands": [(30, 110)], "min_sep_s": 0.090, "nfft": 2048,
              "z_abs": 4.5, "z_rel": 3.0, "level_drop": 14.0,
              "role": "T1 aperture stab (RL-BRIEF L5)"},
    "snare": {"stem": "drums",  "mix_bands": [(180, 450), (2000, 8000)],
              "stem_bands": [(180, 450), (2000, 8000)], "min_sep_s": 0.090,
              "nfft": 1024, "z_abs": 4.5, "z_rel": 3.0, "level_drop": 18.0,
              "role": "T3 gate chop"},
    "wub":   {"stem": "bass",   "mix_bands": [(90, 300)],
              "stem_bands": [(45, 300)], "min_sep_s": 0.075, "nfft": 2048,
              "z_abs": 4.0, "z_rel": 2.6, "level_drop": 18.0,
              "role": "T2 size_follow / T1 stab"},
    "vocal": {"stem": "voice", "mix_bands": [(300, 3500)],
              "stem_bands": [(200, 4000)], "min_sep_s": 0.110, "nfft": 1024,
              # the dominance gate already isolates this lane, so the level
              # gate is deliberately loose — the a cappella intro sits 25 dB
              # under the drops and a tight gate would silence Alan Watts
              "z_abs": 4.0, "z_rel": 2.6, "level_drop": 34.0,
              "dominance": -12.0,
              "role": "T6 yflip cut / freeze boundary"},
    "lead":  {"stem": "other",  "mix_bands": [(1200, 6000)],
              "stem_bands": [(400, 5000)], "min_sep_s": 0.090, "nfft": 1024,
              "z_abs": 4.5, "z_rel": 3.0, "level_drop": 18.0,
              "role": "T4 colour stab / T5 x-step"},
}
LANE_ORDER = ["kick", "snare", "wub", "vocal", "lead"]

# LFO note values the wub lane may report, as a multiple of the BEAT period.
# 1/4 note = 1.0 beat, 1/8 = 0.5, 1/8T = 1/3, 1/16 = 0.25, 1/16T = 1/6.
# The wobble rates a `size_follow` lane may be told to run at, as a multiple
# of the BEAT period.  1/2 is deliberately absent — a half-note breath is not
# an LFO, and including it let the estimator answer "1/2" wherever there was
# nothing to measure.
LFO_NOTES = [("1/4", 1.0), ("1/4T", 1.0 / 1.5), ("1/8", 0.5),
             ("1/8T", 1.0 / 3.0), ("1/16", 0.25), ("1/16T", 1.0 / 6.0)]
LFO_LEVEL_DROP = 25.0      # bass must be within this of its own p98 to count
LFO_MIN_REL = 0.40         # candidate vs the strongest 0.5-12 Hz component
LFO_MIN_MARGIN = 1.20      # best candidate vs runner-up

def dump_compact(obj, indent: int = 1, level: int = 0) -> str:
    """json.dumps with one difference: a list whose items are all scalars is
    written on ONE line.  The lane detail is a dozen parallel columns of a
    thousand numbers each; one number per line makes the annex unreadable and
    undiffable."""
    pad, pad2 = " " * (indent * level), " " * (indent * (level + 1))
    if isinstance(obj, dict):
        if not obj:
            return "{}"
        items = ['%s%s: %s' % (pad2, json.dumps(str(k)),
                               dump_compact(v, indent, level + 1))
                 for k, v in obj.items()]
        return "{\n" + ",\n".join(items) + "\n" + pad + "}"
    if isinstance(obj, (list, tuple)):
        if not obj:
            return "[]"
        if all(not isinstance(v, (dict, list, tuple)) for v in obj):
            return json.dumps(list(obj), default=_jsonable)
        items = [pad2 + dump_compact(v, indent, level + 1) for v in obj]
        return "[\n" + ",\n".join(items) + "\n" + pad + "]"
    return json.dumps(obj, ensure_ascii=False, default=_jsonable)


def _jsonable(o):
    if isinstance(o, (bool, np.bool_)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(repr(o))


STEMS = ("drums", "bass", "vocals", "other")


# ══════════════════════════════════════════════════════════════════════
# grid
# ══════════════════════════════════════════════════════════════════════
class Grid:
    """The annex's verified grid.  Never re-estimated, only read."""

    def __init__(self, bpm_block: dict, steps_per_bar: int):
        self.bpm = float(bpm_block["value"])
        self.t0 = float(bpm_block["downbeat0_s"])
        self.beat_s = float(bpm_block["beat_period_s"])
        self.bar_s = float(bpm_block["bar_s"])
        self.bpb = int(bpm_block.get("beats_per_bar", 4))
        self.steps_per_bar = int(steps_per_bar)
        self.step_s = self.bar_s / self.steps_per_bar

    def step_of(self, t: float) -> int:
        return int(round((t - self.t0) / self.step_s))

    def t_of_step(self, s: int) -> float:
        return self.t0 + s * self.step_s

    def snap(self, t: float):
        """(step, bar, beat16, residual_s).  residual = raw - grid."""
        s = self.step_of(t)
        return (s, s // self.steps_per_bar, s % self.steps_per_bar,
                t - self.t_of_step(s))

    def subdivision(self, t: float):
        """(name, residual_s) for the FINEST authorable subdivision this onset
        actually sits on.  A hit on a 32nd is 42 ms off the 1/16 grid by
        construction — that is a subdivision, not sloppiness, and the
        choreographer needs to see the difference.  1/64 is deliberately not a
        candidate: RL-fixture-envelope 3.6 says it is not authorable."""
        best = ("off", 9.9)
        for name, per_bar in (("1/16", self.steps_per_bar),
                              ("1/12", self.bpb * 3),
                              ("1/24", self.bpb * 6),
                              ("1/32", self.steps_per_bar * 2)):
            step = self.bar_s / per_bar
            k = round((t - self.t0) / step)
            r = t - (self.t0 + k * step)
            if abs(r) < abs(best[1]):
                best = (name, r)
        if abs(best[1]) * 1000.0 > OFFGRID_MS:
            return ("off", best[1])
        return best

    def bar_of(self, t: float) -> float:
        return (t - self.t0) / self.bar_s


# ══════════════════════════════════════════════════════════════════════
# audio
# ══════════════════════════════════════════════════════════════════════
def load_mono(path: Path, sr: int = SR):
    import soundfile as sf
    x, in_sr = sf.read(str(path), dtype="float32", always_2d=True)
    x = x.mean(axis=1)
    if in_sr != sr:
        import librosa
        x = librosa.resample(x, orig_sr=in_sr, target_sr=sr,
                             res_type="soxr_hq")
    return np.ascontiguousarray(x.astype(np.float32)), sr


def write_wav(path: Path, x: np.ndarray, sr: int = SR):
    import soundfile as sf
    path.parent.mkdir(parents=True, exist_ok=True)
    sf.write(str(path), x, sr, subtype="PCM_16")


# ══════════════════════════════════════════════════════════════════════
# demucs stems (cached)
# ══════════════════════════════════════════════════════════════════════
def separate(wav: Path, cache: Path, force: bool = False) -> dict:
    """{name: mono float32 @ SR} for the four htdemucs sources, cached."""
    cache.mkdir(parents=True, exist_ok=True)
    want = {s: cache / (s + ".npy") for s in STEMS}
    if not force and all(p.exists() for p in want.values()):
        return {s: np.load(p).astype(np.float32) for s, p in want.items()}

    print("  demucs htdemucs (CPU, ~2-4 min) ...", flush=True)
    t0 = time.time()
    import torch
    from demucs.pretrained import get_model
    from demucs.apply import apply_model
    from demucs.separate import load_track

    model = get_model("htdemucs")
    model.cpu().eval()
    raw = load_track(wav, model.audio_channels, model.samplerate)
    ref = raw.mean(0)
    norm = (raw - ref.mean()) / (ref.std() + 1e-8)
    with torch.no_grad():
        src = apply_model(model, norm[None], device="cpu", progress=False)[0]
    src = src * (ref.std() + 1e-8) + ref.mean()

    out = {}
    for name in STEMS:
        mono = src[model.sources.index(name)].mean(dim=0).cpu().numpy()
        mono = mono.astype(np.float32)
        if int(model.samplerate) != SR:
            import librosa
            mono = librosa.resample(mono, orig_sr=int(model.samplerate),
                                    target_sr=SR, res_type="soxr_hq")
        out[name] = np.ascontiguousarray(mono.astype(np.float32))
        np.save(want[name], out[name])
    print("  demucs done in %.0f s" % (time.time() - t0), flush=True)
    return out


# ══════════════════════════════════════════════════════════════════════
# M1 / M2 — band-limited superflux (this file's own detector)
# ══════════════════════════════════════════════════════════════════════
def logspec(x: np.ndarray, n_fft: int = 2048):
    """(log-magnitude spectrogram [bins, frames], bin centre frequencies)."""
    import librosa
    S = np.abs(librosa.stft(x, n_fft=n_fft, hop_length=HOP,
                            window="hann", center=True)).astype(np.float32)
    freqs = librosa.fft_frequencies(sr=SR, n_fft=n_fft)
    return np.log1p(200.0 * S), freqs


def band_flux(L: np.ndarray, freqs: np.ndarray, bands, mu: int = 2,
              maxfilt: int = 3) -> np.ndarray:
    """Superflux (Boeck): half-wave rectified difference against a
    frequency-max-filtered frame `mu` frames back, summed over the band."""
    from scipy.ndimage import maximum_filter1d
    idx = np.zeros(L.shape[0], dtype=bool)
    for lo, hi in bands:
        idx |= (freqs >= lo) & (freqs < hi)
    B = L[idx]
    ref = maximum_filter1d(B, size=maxfilt, axis=0, mode="nearest")
    d = np.zeros_like(B)
    d[:, mu:] = B[:, mu:] - ref[:, :-mu]
    np.maximum(d, 0.0, out=d)
    return d.sum(axis=0).astype(np.float32)


def band_level_db(L: np.ndarray, freqs: np.ndarray, bands) -> np.ndarray:
    """Level of the band, in dB, on the same frame grid as the flux.

    `L` is log1p(200*|X|); undo it so the sum is an energy, not a log."""
    idx = np.zeros(L.shape[0], dtype=bool)
    for lo, hi in bands:
        idx |= (freqs >= lo) & (freqs < hi)
    mag = (np.expm1(L[idx]) / 200.0)
    return (10.0 * np.log10((mag ** 2).sum(axis=0) + 1e-12)).astype(np.float32)


def rms_db(x: np.ndarray, win_s: float = 0.100) -> np.ndarray:
    """Broadband short-term level on the flux frame grid (for dominance)."""
    from scipy.ndimage import uniform_filter1d
    n = int(math.ceil(x.size / HOP))
    p = np.zeros(n, dtype=np.float64)
    sq = (x.astype(np.float64) ** 2)
    for i in range(n):
        a = i * HOP
        p[i] = sq[a:a + HOP].mean() if a < sq.size else 0.0
    w = max(3, int(round(win_s * FPS)) | 1)
    p = uniform_filter1d(p, size=w, mode="nearest")
    return (10.0 * np.log10(p + 1e-12)).astype(np.float32)


def mask_windows(mask, gap_s: float, min_s: float, t_end: float):
    """Contiguous True runs of `mask`, gaps under `gap_s` bridged, runs
    under `min_s` dropped.  Turns the vocal-dominance mask into PHRASES."""
    idx = np.flatnonzero(mask)
    if idx.size == 0:
        return []
    out, s0, prev = [], idx[0], idx[0]
    for i in idx[1:]:
        if (i - prev) / FPS > gap_s:
            out.append((s0 / FPS, prev / FPS))
            s0 = i
        prev = i
    out.append((s0 / FPS, prev / FPS))
    return [(round(float(a), 3), round(float(min(b, t_end)), 3))
            for (a, b) in out if b - a >= min_s]


def normalise(flux: np.ndarray, win_s: float = 1.5) -> np.ndarray:
    """Local z-like score: (flux - running median) / running scale."""
    from scipy.ndimage import median_filter
    w = max(3, int(round(win_s * FPS)) | 1)
    med = median_filter(flux, size=w, mode="nearest")
    dev = np.abs(flux - med)
    scale = median_filter(dev, size=w, mode="nearest") * 1.4826
    floor = max(1e-6, float(np.median(scale)) * 0.25)
    return (flux - med) / np.maximum(scale, floor)


def pick_peaks(z: np.ndarray, z_abs: float, z_rel: float, min_sep_s: float,
               level: np.ndarray = None, level_floor: float = None,
               mask: np.ndarray = None, pre_avg_s: float = 0.12):
    """Local maxima above an adaptive threshold, with a refractory period.

    Returns (times, z-values).  The TIME is the ATTACK RISE, not the flux
    peak: the frame at which the flux first exceeds 30 % of the peak inside
    the 30 ms before it.  This convention was chosen because a sub kick's
    energy peaks ~70 ms after its transient — landing a laser on the peak
    lands it visibly late — and it is the convention that reproduces the
    annex's verified impact instants to within +-14 ms (see the report).

    `level`/`level_floor` are THE LEVEL GATE: the band must be playing at
    the onset (max level in the following 60 ms >= level_floor).
    `mask` is an optional per-frame veto (the vocal dominance gate)."""
    from scipy.ndimage import maximum_filter1d, uniform_filter1d
    w = max(1, int(round(0.009 * FPS)))              # +-9 ms local max
    loc = maximum_filter1d(z, size=2 * w + 1, mode="nearest")
    pw = max(3, int(round(pre_avg_s * FPS)) | 1)      # odd, so the causal
    pre = uniform_filter1d(np.maximum(z, 0.0), size=pw,  # origin is legal
                           origin=pw // 2, mode="nearest")
    ok = (z >= loc - 1e-9) & (z >= np.maximum(z_abs, pre + z_rel))
    if level is not None and level_floor is not None:
        fw = max(3, int(round(0.060 * FPS)) | 1)      # odd -> legal origin
        fwd = maximum_filter1d(level, size=fw, origin=-(fw // 2),
                               mode="nearest")
        ok &= (fwd[:ok.size] >= level_floor)
    if mask is not None:
        m = np.asarray(mask, dtype=bool)[:ok.size]
        if m.size < ok.size:                      # a stem shorter than the
            pad = np.full(ok.size - m.size,       # mix by a frame or two:
                          bool(m[-1]) if m.size else False)   # hold, do not
            m = np.concatenate([m, pad])                      # veto
        ok &= m
    cand = np.flatnonzero(ok)

    back = int(round(0.030 * FPS))
    sep = int(round(min_sep_s * FPS))

    def rise_time(i):
        j = max(0, i - back)
        seg = z[j:i + 1]
        thr30 = RISE_FRAC * z[i]
        for m in range(seg.size - 1, -1, -1):
            if seg[m] < thr30:
                return (j + m + 1) / FPS
        return j / FPS

    out_t, out_z, last = [], [], -10 ** 9
    for i in cand:
        if i - last < sep:
            if out_z and z[i] > out_z[-1]:           # keep the stronger twin
                out_z[-1] = float(z[i])
                out_t[-1] = rise_time(i)
                last = i
            continue
        out_t.append(rise_time(i))
        out_z.append(float(z[i]))
        last = i
    return np.asarray(out_t, dtype=np.float64), np.asarray(out_z,
                                                           dtype=np.float64)


# ══════════════════════════════════════════════════════════════════════
# M3 / M4 — madmom in the .venv-mm sidecar
# ══════════════════════════════════════════════════════════════════════
_MM_WORKER = r'''
import json, sys
import numpy as np
from madmom.features.onsets import CNNOnsetProcessor, OnsetPeakPickingProcessor

jobs = json.load(open(sys.argv[1], "r", encoding="utf-8"))
cnn = CNNOnsetProcessor()
for job in jobs:
    try:
        act = cnn(job["audio"])
        pp = OnsetPeakPickingProcessor(threshold=float(job.get("threshold", 0.30)),
                                       smooth=0.0, pre_max=0.01, post_max=0.01,
                                       pre_avg=0.10, post_avg=0.0,
                                       combine=float(job.get("combine", 0.03)),
                                       fps=100)
        ons = pp(act)
        res = {"ok": True, "onsets": [round(float(t), 4) for t in ons],
               "act_fps": 100}
    except Exception as exc:
        res = {"ok": False, "error": "%s: %s" % (type(exc).__name__, exc)}
    with open(job["out"], "w", encoding="utf-8") as fh:
        json.dump(res, fh)
    print("JOB %s %s" % (job["name"], "ok" if res["ok"] else "err"), flush=True)
'''


def madmom_onsets(tracks: dict, workdir: Path, force: bool = False) -> dict:
    """{name: np.ndarray of onset times} via the madmom sidecar.

    `tracks` is {name: mono float32}.  Each is written to a temporary WAV
    because the sidecar is deliberately dependency-free and talks in files.
    Results are cached in workdir so a re-run costs nothing."""
    from songbrain import paths
    py = paths.madmom_python()
    if not Path(py).exists():
        raise RuntimeError("madmom sidecar missing at %s" % py)

    workdir.mkdir(parents=True, exist_ok=True)
    worker = workdir / "_mm_onset_worker.py"
    worker.write_text(_MM_WORKER, encoding="utf-8")

    jobs, out = [], {}
    for name, x in tracks.items():
        res_p = workdir / ("mm_%s.json" % name)
        if res_p.exists() and not force:
            d = json.loads(res_p.read_text(encoding="utf-8"))
            if d.get("ok"):
                out[name] = np.asarray(d["onsets"], dtype=np.float64)
                continue
        wav_p = workdir / ("mm_%s.wav" % name)
        if not wav_p.exists() or force:
            write_wav(wav_p, x, SR)
        jobs.append({"name": name, "audio": str(wav_p), "out": str(res_p)})

    if jobs:
        jf = workdir / "mm_jobs.json"
        jf.write_text(json.dumps(jobs), encoding="utf-8")
        print("  madmom sidecar: %d job(s) ..." % len(jobs), flush=True)
        p = subprocess.run([str(py), str(worker), str(jf)],
                           capture_output=True, text=True)
        if p.returncode != 0:
            raise RuntimeError("madmom worker failed: %s"
                               % (p.stderr or p.stdout)[-800:])
        for job in jobs:
            d = json.loads(Path(job["out"]).read_text(encoding="utf-8"))
            if not d.get("ok"):
                raise RuntimeError("madmom job %s: %s"
                                   % (job["name"], d.get("error")))
            out[job["name"]] = np.asarray(d["onsets"], dtype=np.float64)
        # the sidecar talks in files; the WAVs are ~130 MB and the JSON
        # results are the cache, so the WAVs go once they have been read
        for job in jobs:
            try:
                Path(job["audio"]).unlink()
            except OSError:
                pass
    return out


# ══════════════════════════════════════════════════════════════════════
# agreement / fusion
# ══════════════════════════════════════════════════════════════════════
def fuse(method_hits: dict, order, tol: float = AGREE_TOL_S,
         min_sep_s: float = 0.070, solo_z: float = SOLO_Z,
         allow_solo: bool = False):
    """Cluster {method: (times, z)} into published onsets.

    Canonical time comes from the highest-priority method present in the
    cluster (`order`), because M1/M2 run at 344 fps and madmom at 100 fps.
    Returns a list of dicts."""
    events = []
    for m in order:
        t, z = method_hits.get(m, (np.empty(0), np.empty(0)))
        for i in range(len(t)):
            events.append((float(t[i]), m, float(z[i]) if len(z) else 0.0))
    events.sort(key=lambda e: e[0])

    clusters, cur = [], []
    for ev in events:
        if cur and ev[0] - cur[-1][0] > tol:
            clusters.append(cur)
            cur = []
        cur.append(ev)
    if cur:
        clusters.append(cur)

    prio = {m: i for i, m in enumerate(order)}
    out = []
    for cl in clusters:
        methods = sorted({e[1] for e in cl}, key=lambda m: prio[m])
        best = min(cl, key=lambda e: (prio[e[1]], -e[2]))
        strength = max(e[2] for e in cl)
        times = [e[0] for e in cl]
        out.append({
            "t": round(float(best[0]), 4),
            "methods": methods,
            "agree": len(methods),
            "z": round(float(strength), 2),
            "spread_ms": round(1000.0 * (max(times) - min(times)), 1),
        })

    # refractory pass — two clusters closer than min_sep are one visible event
    merged = []
    for e in out:
        if merged and e["t"] - merged[-1]["t"] < min_sep_s:
            a = merged[-1]
            if e["z"] > a["z"]:
                e["methods"] = sorted(set(a["methods"]) | set(e["methods"]),
                                      key=lambda m: prio[m])
                e["agree"] = len(e["methods"])
                merged[-1] = e
            else:
                a["methods"] = sorted(set(a["methods"]) | set(e["methods"]),
                                      key=lambda m: prio[m])
                a["agree"] = len(a["methods"])
            continue
        merged.append(e)

    published, rejected = [], []
    for e in merged:
        if e["agree"] >= 3:
            e["conf"] = "high"
        elif e["agree"] == 2:
            e["conf"] = "med"
        elif allow_solo and e["z"] >= solo_z:
            e["conf"] = "low"
        else:
            e["why"] = e.get("why") or ("only %s fired" % e["methods"][0])
            rejected.append(e)
            continue
        published.append(e)
    return published, rejected


# ══════════════════════════════════════════════════════════════════════
# wub LFO rate segmentation
# ══════════════════════════════════════════════════════════════════════
def lfo_segments(bass: np.ndarray, grid: Grid, wub_times: np.ndarray,
                 t_end: float, sections):
    """Per-bar bass LFO rate, by TWO methods, published only when it is CLEAR.

        A) envelope spectrum — the 40-300 Hz bass envelope over a 2-bar Hann
           window, evaluated (Goertzel-style) at exactly the candidate note
           rates and scored against the strongest component anywhere in
           0.5-12 Hz.  `rel` = that ratio, `margin` = best / runner-up.
        B) onset count — published `wub` onsets in the bar.

    A bar is published only when the bass is actually PLAYING (its band level
    is within LFO_LEVEL_DROP dB of the track's own p98) and the spectral
    answer is unambiguous (rel >= LFO_MIN_REL and margin >= LFO_MIN_MARGIN).
    Everything else is deliberately left blank: a `size_follow` lane with no
    segment over it must fall back to the `wub` ONSET lane
    (`grid: {"onsets": "wub"}`, RL-BRIEF 4.3) rather than follow a number this
    tool is not sure of.  Consecutive equal-rate bars merge into a segment."""
    L, freqs = logspec(bass, 2048)
    lvl = band_level_db(L, freqs, [(40, 300)])
    from scipy.ndimage import uniform_filter1d
    env = uniform_filter1d(lvl.astype(np.float64),
                           size=max(3, int(0.015 * FPS) | 1), mode="nearest")
    env = env - uniform_filter1d(env, size=max(3, int(grid.bar_s * FPS) | 1),
                                 mode="nearest")
    present_floor = float(np.percentile(lvl, 98)) - LFO_LEVEL_DROP
    beat = grid.beat_s
    cands = [(name, 1.0 / (mult * beat)) for name, mult in LFO_NOTES]
    probe_hz = np.linspace(0.5, 12.0, 120)

    nbars = int(math.floor((t_end - grid.t0) / grid.bar_s))
    per_bar = {}
    for b in range(nbars):
        b0 = grid.t0 + b * grid.bar_s
        i0, i1 = int(round(b0 * FPS)), int(round((b0 + grid.bar_s) * FPS))
        if i1 > lvl.size:
            continue
        bar_lvl = float(np.percentile(lvl[i0:i1], 60))
        c = b0 + 0.5 * grid.bar_s
        a0 = int(round((c - grid.bar_s) * FPS))
        a1 = int(round((c + grid.bar_s) * FPS))
        if a0 < 0 or a1 > env.size:
            continue
        seg = env[a0:a1]
        w = np.hanning(seg.size)
        sw = (seg - seg.mean()) * w
        n = np.arange(seg.size) / FPS
        sc = np.array([abs(complex(np.dot(sw, np.exp(-2j * np.pi * hz * n))))
                       for _nm, hz in cands])
        tot = max(float(max(abs(complex(np.dot(sw, np.exp(-2j * np.pi * h * n))))
                            for h in probe_hz)), 1e-9)
        order = np.argsort(-sc)
        rel = float(sc[order[0]] / tot)
        margin = float(sc[order[0]] / (sc[order[1]] + 1e-9))
        rate_a = cands[int(order[0])][0]

        k = int(np.sum((wub_times >= b0) & (wub_times < b0 + grid.bar_s)))
        per_beat = k / float(grid.bpb or 4)
        rate_b = None
        if k >= 2:
            rate_b = min(LFO_NOTES,
                         key=lambda nm: abs(1.0 / nm[1] - per_beat))[0]

        per_bar[b] = {"bar": b, "rate": rate_a, "rate_onsets": rate_b,
                      "onsets": k, "rel": round(rel, 3),
                      "margin": round(margin, 2), "level_db": round(bar_lvl, 1),
                      "present": bool(bar_lvl >= present_floor),
                      "clear": bool(rel >= LFO_MIN_REL
                                    and margin >= LFO_MIN_MARGIN)}

    segs = []
    for b in sorted(per_bar):
        d = per_bar[b]
        if not (d["present"] and d["clear"]):
            continue
        if d["rate_onsets"] == d["rate"]:
            conf = "high"
        elif d["rate_onsets"] is None:
            conf = "low"
        else:
            names = [nm for nm, _m in LFO_NOTES]
            adj = abs(names.index(d["rate_onsets"]) - names.index(d["rate"]))
            conf = "med" if adj <= 1 else "low"
        row = {"t0": round(grid.t0 + b * grid.bar_s, 4),
               "t1": round(grid.t0 + (b + 1) * grid.bar_s, 4),
               "rate": d["rate"], "onsets": d["onsets"],
               "rel": d["rel"], "margin": d["margin"], "confidence": conf}
        rank = {"high": 0, "med": 1, "low": 2}
        if segs and segs[-1]["rate"] == row["rate"] \
                and abs(segs[-1]["t1"] - row["t0"]) < 1e-6:
            segs[-1]["t1"] = row["t1"]
            segs[-1]["bars"][1] = b
            segs[-1]["onsets"] += row["onsets"]
            segs[-1]["rel"] = round(min(segs[-1]["rel"], row["rel"]), 3)
            segs[-1]["margin"] = round(min(segs[-1]["margin"],
                                           row["margin"]), 2)
            if rank[conf] > rank[segs[-1]["confidence"]]:
                segs[-1]["confidence"] = conf
        else:
            row["bars"] = [b, b]
            segs.append(row)
    return segs, per_bar


# ══════════════════════════════════════════════════════════════════════
# step strings
# ══════════════════════════════════════════════════════════════════════
def step_string(onsets, grid: Grid, bar: int, _unused: float = 1.0):
    """One PATTERN-grammar step string for one bar of one lane.

    Grammar (RL-BRIEF 4.3): '.' rest, 'x' hit at the lane's `hit` value,
    '1'-'9' hit scaled n/9 toward `hit`.  A hit whose detected strength is in
    the lane's top decile gets 'x'; everything else gets its strength as a
    digit, so a weak kick authors a smaller stab than a slam.  '+' marks a
    slot that carries TWO onsets (32nd-note activity the 16-step grid cannot
    hold); those bars are listed in the sheet's off-grid table."""
    cells = ["."] * grid.steps_per_bar
    extra = []
    lo = bar * grid.steps_per_bar
    for o in onsets:
        s, b, st, res = grid.snap(o["t"])
        if b != bar:
            continue
        if cells[st] != ".":
            extra.append((st, o))
            cells[st] = "+"
            continue
        v = float(o.get("lvl", 1.0))
        cells[st] = "x" if v >= 0.85 else str(int(np.clip(round(9.0 * v),
                                                          1, 9)))
    return "".join(cells), extra


# ══════════════════════════════════════════════════════════════════════
# click track
# ══════════════════════════════════════════════════════════════════════
def _ruler(grid: Grid) -> str:
    """Column ruler for the sheet: one character per step of the bar.
    16 steps -> "0123456789abcdef"; Angst's 12 -> "0123456789ab"."""
    return "0123456789abcdefghijklmnopqrstuvwxyz"[:grid.steps_per_bar]


CLICK_HZ = {"kick": 1200.0, "snare": 1800.0, "wub": 600.0,
            "vocal": 2600.0, "lead": 3400.0}
CLICK_DB = {"kick": -8.0, "snare": -9.0, "wub": -11.0,
            "vocal": -13.0, "lead": -13.0}


def render_click(mix: np.ndarray, lanes: dict, grid: Grid, out: Path,
                 t_end: float):
    n = mix.size
    bus = np.zeros(n, dtype=np.float32)

    def blip(t, hz, amp, ms=14.0):
        i0 = int(round(t * SR))
        ln = int(round(ms * SR / 1000.0))
        if i0 < 0 or i0 + ln > n:
            return
        k = np.arange(ln) / SR
        env = np.exp(-k * (4000.0 / ms))
        bus[i0:i0 + ln] += (amp * env * np.sin(2 * np.pi * hz * k)
                            ).astype(np.float32)

    for name in LANE_ORDER:
        hz = CLICK_HZ[name]
        amp = 10.0 ** (CLICK_DB[name] / 20.0)
        for o in lanes.get(name, []):
            blip(o["t"], hz, amp)
    # bar line reference so a listener can hear the GRID as well as the lanes
    b = 0
    while True:
        t = grid.t0 + b * grid.bar_s
        if t > t_end:
            break
        blip(t, 320.0, 10.0 ** (-20.0 / 20.0), ms=25.0)
        b += 1

    song = mix * (10.0 ** (CLICK_SONG_DB / 20.0))
    y = np.stack([song + bus, song + bus], axis=1)
    peak = float(np.max(np.abs(y)) + 1e-9)
    if peak > 0.99:
        y = y * (0.99 / peak)
    write_wav(out, y.astype(np.float32), SR)
    return float(peak)


# ══════════════════════════════════════════════════════════════════════
# main
# ══════════════════════════════════════════════════════════════════════
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--song", default="overthinker", choices=sorted(SONGS))
    ap.add_argument("--no-demucs", action="store_true")
    ap.add_argument("--no-madmom", action="store_true")
    ap.add_argument("--no-write", action="store_true",
                    help="analyse and report; do not touch the annex/sheet")
    ap.add_argument("--no-click", action="store_true")
    ap.add_argument("--force", action="store_true", help="ignore caches")
    ap.add_argument("--workdir", default=None)
    ap.add_argument("--rise", type=float, default=None)
    ap.add_argument("--dump-bars", default=None,
                    help="A:B — print every lane event in bars A..B and the "
                         "per-lane 16th-slot histogram (spot-check aid)")
    args = ap.parse_args(argv)
    global RISE_FRAC
    if args.rise:
        RISE_FRAC = float(args.rise)

    cfg = SONGS[args.song]
    tag = cfg["tag"]
    wav = ROOT / cfg["wav"]
    tlp = ROOT / cfg["timeline"]
    if not wav.exists():
        print("no audio at %s" % wav)
        return 2
    tl = json.loads(tlp.read_text(encoding="utf-8"))
    grid = Grid(tl["bpm"], cfg["steps_per_bar"])
    workdir = Path(args.workdir) if args.workdir else (ROOT / "logs" / "cache"
                                                      / ("lanes_" + tag))
    workdir.mkdir(parents=True, exist_ok=True)

    print("== %s : %.3f BPM, bar %.4f s, step %.4f s, downbeat0 %.4f s"
          % (tl["song"], grid.bpm, grid.bar_s, grid.step_s, grid.t0))

    mix, _ = load_mono(wav)
    t_end = min(float(tl.get("duration_s") or 0.0) or mix.size / SR,
                mix.size / SR)

    stems = {}
    if not args.no_demucs:
        stems = separate(wav, ROOT / "logs" / "cache" / "stems" / tag,
                         force=args.force)

    acap_win = []
    if stems and cfg.get("acappella", True):
        mlv = rms_db(mix, 0.150)
        dlv = rms_db(stems["drums"], 0.150)
        blv = rms_db(stems["bass"], 0.150)
        vlv0 = rms_db(stems["vocals"], 0.150)
        n = min(mlv.size, dlv.size, blv.size, vlv0.size)
        acap = ((dlv[:n] <= mlv[:n] - ACAP_STEM_DROP_DB)
                & (blv[:n] <= mlv[:n] - ACAP_STEM_DROP_DB)
                & (vlv0[:n] < mlv[:n] - ACAP_VOCAL_DROP_DB)
                & (mlv[:n] > np.percentile(mlv, 98) - 40.0))
        acap_win = mask_windows(acap, gap_s=0.50, min_s=0.50, t_end=t_end)
        voice = stems["vocals"].copy()
        xf = int(0.050 * SR)
        for (a, b) in acap_win:                     # splice the mix in
            i0, i1 = int(a * SR), min(int(b * SR), voice.size, mix.size)
            if i1 - i0 < 2 * xf:
                continue
            r = np.linspace(0.0, 1.0, xf, dtype=np.float32)
            voice[i0:i0 + xf] = (voice[i0:i0 + xf] * (1 - r)
                                 + mix[i0:i0 + xf] * r)
            voice[i0 + xf:i1 - xf] = mix[i0 + xf:i1 - xf]
            voice[i1 - xf:i1] = (voice[i1 - xf:i1] * r
                                 + mix[i1 - xf:i1] * (1 - r))
        stems["voice"] = voice
        if acap_win:
            print("  a cappella windows (mix used as the voice carrier): %s"
                  % [(round(a, 2), round(b, 2)) for a, b in acap_win])

    if stems and "voice" not in stems:
        stems["voice"] = stems["vocals"]          # no splice: the stem IS it

    mm = {}
    if not args.no_madmom:
        tracks = {"mix": mix}
        tracks.update({s: stems[s] for s in tuple(STEMS) + ("voice",)
                       if s in stems})
        try:
            mm = madmom_onsets(tracks, workdir, force=args.force)
        except Exception as exc:                        # noqa: BLE001
            print("  !! madmom unavailable: %s" % exc)
            mm = {}

    # ── per-lane detection ────────────────────────────────────────────
    print("  flux detectors ...", flush=True)
    spec_cache = {}

    def SP(sig_name, n_fft):
        """log-spectrogram + freqs for (signal, window), computed once."""
        key = (sig_name, n_fft)
        if key not in spec_cache:
            x = mix if sig_name == "mix" else stems[sig_name]
            spec_cache[key] = logspec(x, n_fft)
        return spec_cache[key]

    # the vocal-dominance mask: measured, then cross-checked against the
    # annex's speech landmarks in the report.
    dom_mask, dom_db, vocal_phrases = None, None, []
    if "vocals" in stems:
        vlv = rms_db(stems["vocals"], 0.150)
        dom_raw = vlv - rms_db(mix, 0.150)
        dom_db = dom_raw.copy()
        dom_db[vlv < np.percentile(vlv, 98) - 30.0] = -99.0
        for (a, b) in acap_win:                     # the mix IS the voice here
            dom_db[int(a * FPS):int(b * FPS)] = 0.0
        # Inside a `dominance_relax` window the -99 veto has to come off too,
        # otherwise the relaxation is dead letter: the veto fires on the
        # ABSOLUTE loudness of the vocals stem, and the whole point of these
        # windows is a voice the annex proved while the stem is quiet.  The
        # measured value is restored -- not a pass, just the real number.
        for (r0, r1, _rdb, _why) in cfg.get("dominance_relax", []):
            i0 = max(0, int(r0 * FPS))
            i1 = min(dom_db.size, int(r1 * FPS) + 1)
            dom_db[i0:i1] = dom_raw[i0:i1]

    lanes, detail, rejects, meth_counts, gates = {}, {}, {}, {}, {}
    zmaxes = {}
    for name in LANE_ORDER:
        spec = LANES[name]
        hits = {}
        mask = mask_mix = None
        if spec.get("dominance") is not None and dom_db is not None:
            thr = np.full(dom_db.shape, float(spec["dominance"]),
                          dtype=np.float32)
            mask_mix = dom_db >= thr                  # M1 keeps the hard gate
            for (r0, r1, rdb, _why) in cfg.get("dominance_relax", []):
                i0 = max(0, int(r0 * FPS))
                i1 = min(thr.size, int(r1 * FPS) + 1)
                thr[i0:i1] = float(rdb)
            mask = dom_db >= thr                      # M2/M3 get the relaxed
            dom_mask = mask
            vocal_phrases = mask_windows(mask, gap_s=0.60, min_s=0.50,
                                         t_end=t_end)

        nf = int(spec.get("nfft", 2048))
        Lmix, freqs = SP("mix", nf)
        lv1 = band_level_db(Lmix, freqs, spec["mix_bands"])
        f1 = float(np.percentile(lv1, 98)) - spec["level_drop"]
        z1 = normalise(band_flux(Lmix, freqs, spec["mix_bands"]))
        t1, v1 = pick_peaks(z1, spec["z_abs"], spec["z_rel"],
                            spec["min_sep_s"], level=lv1, level_floor=f1,
                            mask=(mask_mix if mask is not None else None))
        hits["M1"] = (t1, v1)
        gates[name] = {"mix_floor_db": round(f1, 1)}

        if spec["stem"] in stems:
            Lst, _ = SP(spec["stem"], nf)
            lv2 = band_level_db(Lst, freqs, spec["stem_bands"])
            f2 = float(np.percentile(lv2, 98)) - spec["level_drop"]
            z2 = normalise(band_flux(Lst, freqs, spec["stem_bands"]))
            t2, v2 = pick_peaks(z2, spec["z_abs"], spec["z_rel"],
                                spec["min_sep_s"], level=lv2, level_floor=f2,
                                mask=mask)
            hits["M2"] = (t2, v2)
            gates[name]["stem_floor_db"] = round(f2, 1)
        else:
            z2 = None

        if spec["stem"] in mm:
            t3 = mm[spec["stem"]]
            if spec["stem"] in stems:
                # M3 gets the SAME level / dominance gates as M1 and M2 — a
                # vote only counts where the lane's band is actually playing.
                keep = []
                for t in t3:
                    i = int(round(t * FPS))
                    a, b = i, min(lv2.size, i + int(0.060 * FPS))
                    if b <= a or float(lv2[a:b].max()) < f2:
                        continue
                    if mask is not None and (i >= mask.size or not mask[i]):
                        continue
                    keep.append(float(t))
                t3 = np.asarray(keep, dtype=np.float64)
            hits["M3"] = (t3, np.full(t3.shape, 3.0))

        # the drums stem carries kick AND snare; split the madmom drums list
        # by which band actually steps at that instant, so M3 is a real vote
        # for the lane rather than "a drum happened".
        if name in ("kick", "snare") and "M3" in hits and z2 is not None:
            Ld2, fd2 = SP("drums", 2048)
            Ld1, fd1 = SP("drums", 1024)
            zlo = normalise(band_flux(Ld2, fd2, [(30, 110)]))
            zhi = normalise(band_flux(Ld1, fd1, [(180, 450), (2000, 8000)]))
            keep_t, keep_z = [], []
            for t in hits["M3"][0]:
                i = int(round(t * FPS))
                a = int(max(0, i - int(0.020 * FPS)))
                b = int(min(zlo.size, i + int(0.030 * FPS)))
                if b <= a:
                    continue
                lo_z, hi_z = float(zlo[a:b].max()), float(zhi[a:b].max())
                want_lo = (name == "kick")
                if (lo_z >= hi_z) == want_lo:
                    keep_t.append(t)
                    keep_z.append(3.0)
            hits["M3"] = (np.asarray(keep_t), np.asarray(keep_z))

        order = [m for m in ("M2", "M1", "M3") if m in hits]
        pub, rej = fuse(hits, order, min_sep_s=spec["min_sep_s"],
                        allow_solo=(len(order) < 3))

        # kick bleed guard on the snare lane: a kick transient reaches
        # 2-8 kHz.  If the low band steps twice as hard as the snare bands at
        # the same instant, it is the kick, not a layered clap.
        if name == "snare" and "drums" in stems:
            Ld2, fd2 = SP("drums", 2048)
            zlo = normalise(band_flux(Ld2, fd2, [(30, 110)]))
            zhi = normalise(band_flux(Lst, freqs, spec["stem_bands"]))
            # The guard exists because a kick's beater click reaches 2-8 kHz.
            # It must NOT fire on a genuine layered kick+clap, which is most
            # of DROP 1B ("kick-driven slam", annex) — an early 2.0x ratio
            # threw away the real claps on bars 34.0 and 34.4, both of which a
            # hand read of the spectrogram finds at 43-44 dB peak with a
            # 27-31 dB rise.  So the guard now needs the crack band to be
            # BOTH relatively and absolutely feeble.
            lvhi = band_level_db(Lst, freqs, spec["stem_bands"])
            hi_floor = float(np.percentile(lvhi, 98)) - 22.0
            kept, dropped = [], []
            for e in pub:
                i = int(round(e["t"] * FPS))
                a = int(max(0, i - int(0.015 * FPS)))
                b = int(min(zlo.size, i + int(0.030 * FPS)))
                lo_z = float(zlo[a:b].max()) if b > a else 0.0
                hi_z = float(zhi[a:b].max()) if b > a else 0.0
                pk = float(lvhi[i:min(lvhi.size,
                                      i + int(0.060 * FPS))].max()) \
                    if i < lvhi.size else -99.0
                if lo_z > 4.0 * max(hi_z, 0.5) and pk < hi_floor:
                    e["why"] = "kick-bleed"
                    dropped.append(e)
                else:
                    kept.append(e)
            rej.extend(dropped)
            pub = kept

        # inside an a cappella window M1 and M2 read the same audio, so the
        # two of them are ONE vote: madmom must agree, and the onset can never
        # be called "high".
        if name == "vocal" and acap_win:
            kept, dropped = [], []
            for e in pub:
                if any(a <= e["t"] < b for (a, b) in acap_win):
                    e["carrier"] = "mix"
                    if "M3" not in e["methods"]:
                        e["why"] = "a cappella window without madmom's vote"
                        dropped.append(e)
                        continue
                    if e["conf"] == "high":
                        e["conf"] = "med"
                        e["agree"] = 2
                kept.append(e)
            rej.extend(dropped)
            pub = kept

        # the music's own gaps are gaps: nothing is transcribed inside them
        for (s0, s1) in cfg["silences"]:
            drop = [e for e in pub if s0 <= e["t"] < s1]
            for e in drop:
                e["why"] = "inside verified silence"
            rejects.setdefault(name, []).extend(drop)
            pub = [e for e in pub if not (s0 <= e["t"] < s1)]

        pub = [e for e in pub if 0.0 <= e["t"] <= t_end]

        # flag anything the annex had to unlock, so a reader can see exactly
        # which onsets exist only because a verified landmark overruled a
        # gate -- and cap it at "med", because inside a relaxed window M1 is
        # still barred and the two surviving methods share their audio.
        if spec.get("dominance") is not None:
            for e in pub:
                if any(r0 <= e["t"] < r1
                       for (r0, r1, _db, _why) in cfg.get("dominance_relax",
                                                          [])):
                    e["relaxed"] = True
                    if e["conf"] == "high":
                        e["conf"] = "med"
                        e["agree"] = 2

        # LOUDNESS, not detector excitement, drives the step-string digit.
        # `z` is a local-MAD score: a hi-hat in a quiet bar can out-score a
        # slam.  The band's peak LEVEL over the 60 ms after the attack is what
        # a choreographer means by "how big is this hit", so it is measured
        # here, published as `db`, normalised between the lane's own level
        # gate and its p98, and it is what the sheet and the annex quantise
        # into `1`-`9` / `x`.
        lvl_for = lv2 if spec["stem"] in stems else lv1
        top = float(np.percentile(lvl_for, 98))
        flo = f2 if spec["stem"] in stems else f1
        span = max(top - flo, 6.0)
        fw = max(3, int(round(0.060 * FPS)) | 1)
        # ... and HOW FAR IT ROSE to get there.  `db` alone cannot separate a
        # slam out of an engineered silence from an equally loud hit in the
        # middle of a busy bar; the two are completely different events to a
        # laser.  `step_db` is the peak minus the band's own quiet floor (20th
        # percentile) over the preceding 500 ms, which is the same quantity
        # the annex measures when it calls the restart slam "the largest
        # positive step in the track".
        pre_n = max(fw, int(round(0.500 * FPS)))
        pre_n2 = max(fw, int(round(2.000 * FPS)))
        for e in pub:
            i = int(round(e["t"] * FPS))
            j = min(lvl_for.size, i + fw)
            e["db"] = round(float(lvl_for[i:j].max()) if j > i else -99.0, 1)
            e["lvl"] = round(float(np.clip((e["db"] - flo) / span, 0.0, 1.0)),
                             3)
            a = max(0, i - pre_n)
            e["pre_db"] = round(float(np.percentile(lvl_for[a:i], 20))
                                if i > a else -99.0, 1)
            e["step_db"] = round(e["db"] - e["pre_db"], 1)
            # ... and the rise measured the way the ANNEX measures it: the
            # peak against the MEAN of the band over the previous 2 s ("2 s
            # -window steps: low +50.01 dB ... the largest positive steps in
            # the track").  The mean is the whole point and the p20 above is
            # not a substitute: a re-entry out of a one-bar kill sits over
            # 1 s of silence AND 1 s of full music, so its p20 floor is the
            # silence and looks identical to a restart out of a 3.6 s stop,
            # while its 2 s MEAN is 14 dB higher.  Checked against the raw
            # waveform with no STFT in the path: broadband RMS steps are
            # +10.48 dB at the 116.568 restart and +4.21 dB at the 133.180
            # re-entry, and low-band 20-120 Hz steps +50.5 / +27.1 dB.
            a2 = max(0, i - pre_n2)
            e["step2_db"] = round(e["db"]
                                  - (float(np.mean(lvl_for[a2:i]))
                                     if i > a2 else -99.0), 1)
        zmaxes[name] = 1.0
        lanes[name] = pub
        rejects.setdefault(name, []).extend(rej)
        meth_counts[name] = {m: int(len(hits[m][0])) for m in hits}
        print("    %-6s %4d published (%d high / %d med / %d low), %d rejected"
              % (name, len(pub),
                 sum(1 for e in pub if e["conf"] == "high"),
                 sum(1 for e in pub if e["conf"] == "med"),
                 sum(1 for e in pub if e["conf"] == "low"),
                 len(rejects[name])), flush=True)

    # ── grid snap ─────────────────────────────────────────────────────
    for name in LANE_ORDER:
        for e in lanes[name]:
            s, bar, st, res = grid.snap(e["t"])
            sub, subres = grid.subdivision(e["t"])
            e["step"] = int(s)
            e["bar"] = int(bar)
            e["beat16"] = int(st)
            e["res_ms"] = round(1000.0 * res, 1)
            e["sub"] = sub
            e["sub_res_ms"] = round(1000.0 * subres, 1)
            # "off-grid" in the L11 sense = off EVERY authorable subdivision.
            # A hit that is merely on a 32nd or a triplet is on-grid musically
            # but still needs `at.t_s` against the 1/16 step string, so both
            # facts are published.
            e["offgrid"] = bool(abs(subres) * 1000.0 > OFFGRID_MS)
            e["off16"] = bool(abs(res) * 1000.0 > OFFGRID_MS)

    # Section boundaries are landmark times; the drops land ON bar lines and
    # a 1.3 ms difference must not push the impact bar into the build.  Snap
    # any boundary within 100 ms of a bar line onto it (the 202.728 slam drags
    # 64 ms behind bar 76 by design, and its SECTION still starts at bar 76).
    def _snap_sec(t):
        b = round((t - grid.t0) / grid.bar_s)
        tb = grid.t0 + b * grid.bar_s
        return tb if abs(tb - t) <= 0.100 else t

    sections = [(nm, _snap_sec(a0), _snap_sec(a1))
                for (nm, a0, a1) in cfg["sections"]]         or [("song", 0.0, t_end)]

    for name in LANE_ORDER:
        r = [e["res_ms"] for e in lanes[name] if e["conf"] in ("high", "med")]
        print("    %-6s signed median residual %+6.1f ms (n=%d hi+med)"
              % (name, float(np.median(r)) if r else 0.0, len(r)))

    if args.dump_bars:
        a, b = [int(v) for v in args.dump_bars.split(":")]
        for name in LANE_ORDER:
            sel = [e for e in lanes[name] if a <= e["bar"] <= b]
            print("  -- %s (%d in bars %d..%d)" % (name, len(sel), a, b))
            for e in sel:
                print("     %8.3f  bar%3d.%02d  res %+6.1f ms  z %5.1f  "
                      "%s %s" % (e["t"], e["bar"], e["beat16"], e["res_ms"],
                                 e["z"], "".join(e["methods"]), e["conf"]))
        for name in LANE_ORDER:
            for lab, want in (("all", None), ("hi+med", ("high", "med"))):
                h = np.zeros(grid.steps_per_bar, dtype=int)
                for e in lanes[name]:
                    if want and e["conf"] not in want:
                        continue
                    if any(x <= e["t"] < y for (nm, x, y) in sections
                           if nm in cfg["drop_sections"]):
                        h[e["beat16"]] += 1
                print("  hist %-6s %-6s %s" % (name, lab, list(h)))

    # ── wub LFO ───────────────────────────────────────────────────────
    if "bass" in stems:
        wub_t = np.asarray([e["t"] for e in lanes["wub"]])
        lfo, lfo_bars = lfo_segments(stems["bass"], grid, wub_t, t_end,
                                     cfg["sections"])
    else:
        lfo, lfo_bars = [], {}

    # ── sections / coverage / density ─────────────────────────────────
    coverage = []
    for (nm, a, b) in sections:
        bars = (b - a) / grid.bar_s
        row = {"section": nm, "t0": a, "t1": b, "bars": round(bars, 2),
               "beats": round((b - a) / grid.beat_s, 1), "lanes": {}}
        tot = 0
        for name in LANE_ORDER:
            sel = [e for e in lanes[name] if a <= e["t"] < b]
            tot += len(sel)
            hi = sum(1 for e in sel if e["conf"] == "high")
            md = sum(1 for e in sel if e["conf"] == "med")
            row["lanes"][name] = {
                "n": len(sel),
                "per_bar": round(len(sel) / bars, 2) if bars > 0 else 0.0,
                "high": hi, "med": md, "low": len(sel) - hi - md,
                "offgrid": sum(1 for e in sel if e["offgrid"]),
                "off16": sum(1 for e in sel if e["off16"]),
                "mean_agree": round(
                    float(np.mean([e["agree"] for e in sel])), 2) if sel else 0.0,
                "strong": sum(1 for e in sel if e["lvl"] >= 0.6),
            }
        row["onsets_total"] = tot
        row["onsets_per_bar"] = round(tot / bars, 2) if bars > 0 else 0.0
        # beats touched by any lane — what L4 prices against
        first = int(math.floor((a - grid.t0) / grid.beat_s))
        last = int(math.ceil((b - grid.t0) / grid.beat_s))
        beats = set(range(first, last))
        touched = set()
        for name in LANE_ORDER:
            for e in lanes[name]:
                if a <= e["t"] < b:
                    touched.add(int(math.floor((e["t"] - grid.t0)
                                               / grid.beat_s)))
        touched &= beats
        row["beats_touched_pct"] = round(100.0 * len(touched)
                                         / max(1, len(beats)), 1)
        if "mix" in mm:
            row["madmom_mix_onsets"] = int(np.sum((mm["mix"] >= a)
                                                  & (mm["mix"] < b)))
        coverage.append(row)

    # ── landmark cross-checks ─────────────────────────────────────────
    checks = []

    def near(name, t, tol):
        arr = [e["t"] for e in lanes[name]]
        if not arr:
            return None
        d = min(arr, key=lambda x: abs(x - t))
        return d if abs(d - t) <= tol else None

    # An impact may carry its OWN tolerance: the annex publishes a
    # `precision_ms` per landmark, and a swell drop ("there is no single
    # transient") cannot be held to a transient's 60 ms.  A bare float keeps
    # the historical 60 ms.
    for item in cfg["impacts"]:
        t, tol = item if isinstance(item, (tuple, list)) else (item, 0.060)
        best, who = None, None
        for name in ("kick", "wub", "snare", "lead"):
            d = near(name, t, tol)
            if d is not None and (best is None or abs(d - t) < abs(best - t)):
                best, who = d, name
        checks.append({
            "check": "impact %.3f s answered (+-%d ms)" % (t, round(tol * 1e3)),
            "pass": best is not None,
            "detail": ("%s at %.3f s (%+.0f ms)" % (who, best,
                                                    1000.0 * (best - t)))
            if best is not None else ("no lane onset within %d ms"
                                      % round(tol * 1e3)),
        })
    for t in cfg["pickups"]:
        best, who = None, None
        for name in LANE_ORDER:
            d = near(name, t, 0.060)
            if d is not None and (best is None or abs(d - t) < abs(best - t)):
                best, who = d, name
        checks.append({
            "check": "pickup %.3f s present" % t,
            "pass": best is not None,
            "detail": ("%s at %.3f s (%+.0f ms)" % (who, best,
                                                    1000.0 * (best - t)))
            if best is not None else "no lane onset within 60 ms",
        })
    for (s0, s1) in cfg["silences"]:
        inside = [(n, e["t"]) for n in LANE_ORDER for e in lanes[n]
                  if s0 <= e["t"] < s1]
        checks.append({
            "check": "verified gap %.3f-%.3f s stays empty" % (s0, s1),
            "pass": not inside,
            "detail": "clear" if not inside else str(inside[:5]),
        })

    # QUIET WINDOWS.  Unlike `silences`, nothing inside these was deleted:
    # the lanes were transcribed blind and are only now measured against the
    # annex, so a PASS here is evidence and a FAIL is real information.
    for row in cfg.get("quiet_windows", []):
        q0, q1, qlanes, label = row[:4]
        lead = (float(row[4]) / 1000.0) if len(row) > 4 else 0.0
        body = [(n, round(e["t"], 3), e["conf"], e["db"])
                for n in qlanes for e in lanes.get(n, [])
                if q0 <= e["t"] < q1 - lead]
        tailz = [(n, round(e["t"], 3), round(1000.0 * (q1 - e["t"])))
                 for n in qlanes for e in lanes.get(n, [])
                 if q1 - lead <= e["t"] < q1]
        body.sort(key=lambda r: r[1])
        tailz.sort(key=lambda r: r[1])
        note = ("" if not tailz else
                "; in the %d ms attack-lead allowance (the returning event's "
                "own rise): %s" % (round(lead * 1000), tailz))
        checks.append({
            "check": "%s -- %s empty over %.3f-%.3f s"
                     % (label, "/".join(qlanes), q0, q1 - lead),
            "pass": not body,
            "detail": ("clear" + note) if not body
                      else "%d onset(s): %s%s" % (len(body), body[:6], note),
        })

    # PULSE TRAINS -- the positive mirror of a quiet window.
    for (lane, w0, w1, per_ms, tol_ms, label) in cfg.get("pulse_trains", []):
        ts = sorted(e["t"] for e in lanes.get(lane, []) if w0 <= e["t"] < w1)
        gaps = [1000.0 * (ts[i + 1] - ts[i]) for i in range(len(ts) - 1)]
        med = float(np.median(gaps)) if gaps else 0.0
        want = int(round((w1 - w0) / (per_ms / 1000.0)))
        ok = bool(gaps) and abs(med - per_ms) <= tol_ms and len(ts) >= want - 2
        checks.append({
            "check": "%s -- %s lane finds a %.0f ms pulse train over "
                     "%.3f-%.3f s" % (label, lane, per_ms, w0, w1),
            "pass": ok,
            "detail": "%d onsets (expected ~%d), median gap %.1f ms "
                      "(min %.1f / max %.1f)"
                      % (len(ts), want, med, min(gaps) if gaps else 0.0,
                         max(gaps) if gaps else 0.0),
        })

    # ... and the mirror image: a window the lane MUST occupy.
    for (lane, w0, w1, label) in cfg.get("required_lane_windows", []):
        sel = [e for e in lanes.get(lane, []) if w0 <= e["t"] < w1]
        checks.append({
            "check": "%s lane carries %s (%.3f-%.3f s)" % (lane, label, w0, w1),
            "pass": bool(sel),
            "detail": ("%d onset(s), first %.3f s (%s), last %.3f s"
                       % (len(sel), sel[0]["t"], sel[0]["conf"], sel[-1]["t"]))
                      if sel else "EMPTY",
        })
    for (wlanes, w0, w1, label) in cfg.get("required_lane_windows_any", []):
        sel = sorted([(e["t"], n) for n in wlanes for e in lanes.get(n, [])
                      if w0 <= e["t"] < w1])
        checks.append({
            "check": "%s -- any of %s fires in %.3f-%.3f s"
                     % (label, "/".join(wlanes), w0, w1),
            "pass": bool(sel),
            "detail": ("%s at %.3f s" % (sel[0][1], sel[0][0])) if sel
                      else "EMPTY",
        })

    # THE BIGGEST SIMULTANEOUS LOW-END EVENT.  Two lanes agreeing inside
    # `tol` are ONE visible impact; its size is the sum of the two bands'
    # measured peak levels in dB, never a detector score.  The annex says the
    # restart slam carries "the largest positive steps in the track", so it
    # must win here too -- a RANKING test, not a threshold test.
    mp = cfg.get("max_pair")
    if mp and all(lanes.get(n) for n in mp["lanes"]):
        a_lane, b_lane = mp["lanes"]
        ptol = float(mp.get("pair_tol", mp["tol"]))
        pairs, seen = [], set()
        for ea in lanes[a_lane]:
            eb = min(lanes[b_lane], key=lambda e: abs(e["t"] - ea["t"]))
            if abs(eb["t"] - ea["t"]) > ptol:
                continue
            key = round(min(ea["t"], eb["t"]), 3)
            if key in seen:
                continue
            seen.add(key)
            pairs.append({"t": key,
                          "peak": round(ea["db"] + eb["db"], 1),
                          "step": round(ea["step_db"] + eb["step_db"], 1),
                          "step2": round(ea["step2_db"] + eb["step2_db"], 1)})

        def _rank(key):
            order = sorted(pairs, key=lambda r: -r[key])
            i = next((k + 1 for k, r in enumerate(order)
                      if abs(r["t"] - mp["t"]) <= mp["tol"]), None)
            return i, [(r[key], r["t"]) for r in order[:5]]

        r_peak, top_peak = _rank("peak")
        r_step, top_step = _rank("step")
        r_st2, top_st2 = _rank("step2")
        checks.append({
            "check": "%s (%.3f s) is the largest %s agreement in the file, "
                     "measured as the annex measures it (2 s step)"
                     % (mp["name"], mp["t"], "+".join(mp["lanes"])),
            "pass": r_st2 == 1,
            "detail": "2 s STEP (the annex's own scale): rank %s of %d pairs, "
                      "top 5 %s || 500 ms step: rank %s, top 5 %s || absolute "
                      "PEAK: rank %s, top 5 %s"
                      % (r_st2, len(pairs), top_st2, r_step, top_step,
                         r_peak, top_peak),
        })
    if vocal_phrases and cfg["speech_landmarks"]:
        # 2.0 s tolerance because the annex itself documents one landmark
        # (226.662) as "the speech starts BEFORE the music falls away" — a
        # dominance measure cannot see a voice that is not yet dominant, and
        # the annex's own evidence puts dominance at 228.65 s.
        missed = [(t, k) for (t, k) in cfg["speech_landmarks"]
                  if not any(a - 2.0 <= t <= b + 2.0
                             for (a, b) in vocal_phrases)]
        relaxw = cfg.get("dominance_relax", [])
        asserted = [(a, b) for (a, b) in vocal_phrases
                    if any(r0 < b and a < r1 for (r0, r1, _d, _w) in relaxw)]
        checks.append({
            "check": "every verified speech landmark is covered by a "
                     "measured vocal-dominant phrase",
            "pass": not missed,
            "detail": ("all %d covered by %d phrases (%.1f s of "
                       "vocal-dominant audio)%s"
                       % (len(cfg["speech_landmarks"]), len(vocal_phrases),
                          sum(b - a for a, b in vocal_phrases),
                          "" if not asserted else
                          "; %d of them ANNEX-ASSERTED, not independently "
                          "measured (dominance_relax): %s"
                          % (len(asserted), asserted)))
            if not missed else "uncovered: %s" % missed,
        })
        edge = []
        for (t, kind) in cfg["speech_landmarks"]:
            if kind not in ("speech_start", "speech_end"):
                continue
            d = min((min(abs(t - a), abs(t - b))
                     for (a, b) in vocal_phrases), default=99.0)
            edge.append((kind, t, round(d, 3)))
        worst = max((d for (_k, _t, d) in edge), default=0.0)
        checks.append({
            "check": "measured phrase edges land on the annex's "
                     "speech_start / speech_end landmarks",
            "pass": worst <= 2.0,
            "detail": "worst edge error %.3f s; %s" % (worst, edge),
        })
    # half-time law: beat 1 and beat 3 must be the busiest slots of the drop
    # bar in the drum lanes.  Stated as a MODAL-SLOT test, not an exclusivity
    # test — this track cracks on every beat, and the check must measure the
    # music rather than assume a textbook pattern.
    for lane in ("kick", "snare"):
        drops = [e for e in lanes[lane]
                 if any(a <= e["t"] < b for (nm, a, b) in sections
                        if nm in cfg["drop_sections"])]
        if drops:
            hist = np.zeros(grid.steps_per_bar, dtype=int)
            for e in drops:
                hist[e["beat16"]] += 1
            top = [int(v) for v in np.argsort(-hist)[:4]]
            checks.append({
                "check": "%s lane's busiest drop slots are the beats" % lane,
                "pass": bool(int(np.argmax(hist)) % 4 == 0),
                "detail": "modal slot %d; top 4 slots %s; on-beat share %.0f %%"
                          % (int(np.argmax(hist)), top,
                             100.0 * sum(hist[0::4]) / max(1, hist.sum())),
            })

    # ── the numbers the report is made of ─────────────────────────────
    # THE GROOVE MAP.  Median residual per 16th slot inside the drops: proof
    # that this is a transcription and not a grid generator, and a working
    # tool — an author who puts a tick on slot 9 needs to know the music sits
    # ~50 ms behind it there (8th-triplet territory) while slot 0 is exact.
    groove = {}
    for lane in LANE_ORDER:
        rows = {}
        for e in lanes[lane]:
            if not any(a <= e["t"] < b for (nm, a, b) in sections
                       if nm in cfg["drop_sections"]):
                continue
            rows.setdefault(e["beat16"], []).append(e["res_ms"])
        groove[lane] = {str(k): {"n": len(v),
                                 "median_res_ms": round(float(np.median(v)), 1)}
                        for k, v in sorted(rows.items())}

    metrics = {
        "song": tl["song"], "tag": tag,
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "grid": {"bpm": grid.bpm, "downbeat0_s": grid.t0,
                 "beat_period_s": grid.beat_s, "bar_s": grid.bar_s,
                 "steps_per_bar": grid.steps_per_bar, "step_s": grid.step_s},
        "methods": {
            "M1": ("band superflux on the raw mix (this file, %g fps, "
                   "per-lane 1024/2048 window)" % FPS),
            "M2": ("band superflux on the htdemucs stem (this file, %g fps)"
                   % FPS) if stems else "UNAVAILABLE (--no-demucs)",
            "M3": ("madmom CNNOnsetProcessor on the htdemucs stem "
                   "(.venv-mm, 100 fps)") if mm else "UNAVAILABLE",
            "M4": ("madmom CNNOnsetProcessor on the raw mix — referee only")
                  if "mix" in mm else "UNAVAILABLE",
        },
        "method_raw_counts": meth_counts,
        "level_gates_db": gates,
        "thresholds": {n: {k: LANES[n][k] for k in
                           ("z_abs", "z_rel", "level_drop", "min_sep_s",
                            "nfft")}
                       for n in LANE_ORDER},
        "lane_totals": {n: len(lanes[n]) for n in LANE_ORDER},
        "lane_confidence": {
            n: {
                "high": sum(1 for e in lanes[n] if e["conf"] == "high"),
                "med": sum(1 for e in lanes[n] if e["conf"] == "med"),
                "low": sum(1 for e in lanes[n] if e["conf"] == "low"),
                "mean_agree": round(float(np.mean([e["agree"]
                                                   for e in lanes[n]])), 3)
                if lanes[n] else 0.0,
                "agree3_pct": round(100.0 * sum(1 for e in lanes[n]
                                                if e["agree"] >= 3)
                                    / max(1, len(lanes[n])), 1),
                "offgrid": sum(1 for e in lanes[n] if e["offgrid"]),
                "offgrid_pct": round(100.0 * sum(1 for e in lanes[n]
                                                 if e["offgrid"])
                                     / max(1, len(lanes[n])), 1),
                "off16": sum(1 for e in lanes[n] if e["off16"]),
                "off16_pct": round(100.0 * sum(1 for e in lanes[n]
                                               if e["off16"])
                                   / max(1, len(lanes[n])), 1),
                "subdivisions": {k: sum(1 for e in lanes[n] if e["sub"] == k)
                                 for k in ("1/16", "1/12", "1/24", "1/32",
                                           "off")},
                "median_abs_sub_res_ms": round(float(np.median(
                    [abs(e["sub_res_ms"]) for e in lanes[n]])), 1)
                if lanes[n] else 0.0,
                "median_abs_res_ms": round(float(np.median(
                    [abs(e["res_ms"]) for e in lanes[n]])), 1)
                if lanes[n] else 0.0,
                "median_spread_ms": round(float(np.median(
                    [e["spread_ms"] for e in lanes[n]])), 1)
                if lanes[n] else 0.0,
                "rejected": len(rejects.get(n, [])),
            } for n in LANE_ORDER},
        "coverage": coverage,
        "landmark_checks": checks,
        "lfo_segments": lfo,
        "groove_map_drops": groove,
        "vocal_phrases": [{"t0": a, "t1": b} for (a, b) in vocal_phrases],
        "acappella_windows": [{"t0": a, "t1": b} for (a, b) in acap_win],
        "madmom_mix_total": int(len(mm.get("mix", []))),
    }

    outdir = ROOT / "logs" / "gate"
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / ("lanes_%s_metrics.json" % tag)).write_text(
        json.dumps(metrics, indent=1, default=_jsonable), encoding="utf-8")

    # ── click proof ───────────────────────────────────────────────────
    if not args.no_click:
        p = outdir / ("lanes_%s_click.wav" % tag)
        render_click(mix, lanes, grid, p, t_end)
        print("  click track -> %s" % p)

    # ── write the annex + the lane sheet ──────────────────────────────
    if not args.no_write:
        write_lanes(tl, tlp, lanes, lfo, grid, metrics, cfg)
        write_sheet(ROOT / cfg["sheet"], tl, lanes, lfo, grid, metrics,
                    sections, lfo_bars, cfg)
        print("  annex   -> %s" % tlp)
        print("  sheet   -> %s" % (ROOT / cfg["sheet"]))
    print("  metrics -> %s" % (outdir / ("lanes_%s_metrics.json" % tag)))

    bad = [c for c in checks if not c["pass"]]
    print("  landmark checks: %d/%d pass" % (len(checks) - len(bad),
                                             len(checks)))
    for c in bad:
        print("    FAIL %s — %s" % (c["check"], c["detail"]))
    return 0 if not bad else 1


# ══════════════════════════════════════════════════════════════════════
# writers
# ══════════════════════════════════════════════════════════════════════
def write_lanes(tl: dict, path: Path, lanes: dict, lfo, grid: Grid,
                metrics: dict, cfg: dict):
    """Additive: only tl['lanes'] is touched.  Landmarks are never altered."""
    nbars = int(math.ceil(grid.bar_of(float(tl["duration_s"]))))
    steps = {}
    for name in LANE_ORDER:
        rows = []
        for b in range(nbars):
            s, _extra = step_string(lanes[name], grid, b)
            rows.append(s)
        steps[name] = rows

    detail = {}
    for name in LANE_ORDER:
        ev = lanes[name]
        detail[name] = {
            "t":       [e["t"] for e in ev],
            "step":    [e["step"] for e in ev],
            "res_ms":  [e["res_ms"] for e in ev],
            "agree":   [e["agree"] for e in ev],
            "sub":     [e["sub"] for e in ev],
            "sub_res_ms": [e["sub_res_ms"] for e in ev],
            "conf":    ["hml".index(e["conf"][0]) for e in ev],
            "methods": ["".join(m[1] for m in e["methods"]) for e in ev],
            "z":       [e["z"] for e in ev],
            "db":      [e["db"] for e in ev],
            "step_db": [e["step_db"] for e in ev],
            "step2_db": [e["step2_db"] for e in ev],
            "relaxed": [1 if e.get("relaxed") else 0 for e in ev],
            "lvl":     [e["lvl"] for e in ev],
            "offgrid": [1 if e["offgrid"] else 0 for e in ev],
            "off16":   [1 if e["off16"] else 0 for e in ev],
        }

    tl["lanes"] = {
        "schema": 1,
        "generated": metrics["generated"],
        "tool": "tools/transcribe_lanes.py",
        "normative": ("onset LANES for RL-BRIEF 4.7 / L5.  Times are RAW "
                      "onsets — author every hit to its t_s when `offgrid` "
                      "is set; the grid snap is beside it for the PATTERN "
                      "grammar."),
        "grid": metrics["grid"],
        "methods": metrics["methods"],
        "kick":  [e["t"] for e in lanes["kick"]],
        "snare": [e["t"] for e in lanes["snare"]],
        "wub":   [e["t"] for e in lanes["wub"]],
        "wub_lfo": lfo,
        "vocal": [e["t"] for e in lanes["vocal"]],
        "vocal_phrases": metrics["vocal_phrases"],
        "lead":  [e["t"] for e in lanes["lead"]],
        "detail": detail,
        "detail_key": {
            "t": "raw onset time (s) — the authored instant",
            "step": ("grid step index from downbeat0 (%d per bar)"
                     % grid.steps_per_bar),
            "res_ms": "raw - the 1/16 AUTHORING grid, ms",
            "sub": "finest authorable subdivision the onset sits on: "
                   "1/16 | 1/12 (8th triplet) | 1/24 (16th triplet) | "
                   "1/32 | off",
            "sub_res_ms": "raw - that subdivision, ms",
            "off16": "1 = more than %g ms off the 1/16 step (%.1f ms), so "
                     "the step string places it approximately and the cue "
                     "needs t_s" % (OFFGRID_MS, grid.step_s * 1000.0),
            "agree": "how many of M1/M2/M3 detected it",
            "conf": "0 high (3/3), 1 med (2/3), 2 low (1 strong method)",
            "methods": "digits of the methods that fired, e.g. '123'",
            "z": "detector strength in local-MAD units (diagnostic only)",
            "db": "peak level of the lane's band in the 60 ms after the "
                  "attack — HOW BIG the hit is",
            "step_db": "that peak minus the band's own p20 over the previous "
                       "500 ms — HOW FAR THE MUSIC ROSE into the hit. A slam "
                       "out of an engineered silence and an equally loud hit "
                       "inside a busy bar have the same `db` and completely "
                       "different `step_db`; the second is what a laser slam "
                       "should be priced against",
            "step2_db": "peak minus the band's MEAN over the previous 2 s "
                        "— the annex's own step definition, and the one that "
                        "separates a restart out of a 3.6 s stop from a "
                        "re-entry out of a one-bar kill",
            "relaxed": "1 = published inside a `dominance_relax` window, i.e. "
                       "the vocal lane's mix-relative gate was overruled by a "
                       "VERIFIED annex speech landmark (see lanes.gates)",
            "lvl": "db mapped 0..1 between the lane's level gate and its p98; "
                   "this is what the step string quantises into 1-9 / x",
            "offgrid": "1 = more than %g ms off EVERY authorable "
                       "subdivision — a genuinely dragged / pushed hit "
                       "(RL-BRIEF L11: author it to t_s)" % OFFGRID_MS,
        },
        "steps": steps,
        "steps_key": ("one %d-char PATTERN step-string per bar per lane "
                      "(%d beats/bar), bar 0 first. '.' rest; 'x' hit at the "
                      "lane's `hit` value; "
                      % (grid.steps_per_bar, grid.bpb) +
                      "'1'-'9' scaled hit (the onset's `lvl`, i.e. its "
                      "measured loudness inside the lane); "
                      "'+' two onsets in one slot (32nd activity — see the "
                      "lane sheet's off-grid table)."),
        "notes": list(cfg.get("annex_notes", [])) + [
            "SIGNED MEDIAN RESIDUAL vs the 1/16 grid (high+med onsets): "
            + ", ".join("%s %+.1f ms" % (n, float(np.median(
                [e["res_ms"] for e in lanes[n]
                 if e["conf"] in ("high", "med")] or [0.0])))
                        for n in LANE_ORDER) + ".",
        ],
        "gates": {
            "level_gates_db": metrics["level_gates_db"],
            "thresholds": metrics["thresholds"],
            "agree_tol_s": AGREE_TOL_S,
            "offgrid_ms": OFFGRID_MS,
            "rise_frac": RISE_FRAC,
            "acappella_carrier": bool(cfg.get("acappella", True)),
            "dominance_relax": [
                {"t0": r0, "t1": r1, "dominance_db": rdb, "why": why}
                for (r0, r1, rdb, why) in cfg.get("dominance_relax", [])],
            "quiet_windows": [
                {"t0": r[0], "t1": r[1], "lanes": list(r[2]), "label": r[3],
                 "attack_lead_ms": (r[4] if len(r) > 4 else 0)}
                for r in cfg.get("quiet_windows", [])],
            "pulse_trains": [
                {"lane": r[0], "t0": r[1], "t1": r[2], "period_ms": r[3],
                 "tol_ms": r[4], "label": r[5]}
                for r in cfg.get("pulse_trains", [])],
        },
        "coverage": metrics["coverage"],
        "confidence": metrics["lane_confidence"],
        "landmark_checks": metrics["landmark_checks"],
        "groove_map_drops": metrics["groove_map_drops"],
        "density_for_L4": {
            r["section"]: {"bars": r["bars"],
                           "onsets_per_bar": r["onsets_per_bar"],
                           "beats_touched_pct": r["beats_touched_pct"],
                           "kick_per_bar": r["lanes"]["kick"]["per_bar"],
                           "snare_per_bar": r["lanes"]["snare"]["per_bar"],
                           "wub_per_bar": r["lanes"]["wub"]["per_bar"]}
            for r in metrics["coverage"]},
    }
    # ADDITIVE, byte-for-byte: the annex's existing keys are re-dumped with
    # the indent they were written with, and the lanes block is spliced on as
    # the last key.  A diff of this file must show insertions ONLY — the
    # landmarks are verified evidence and nothing here may touch them.
    # It is a TEXT splice, not a re-serialisation: re-dumping the annex would
    # rewrite "t": 179.850 as 179.85 and put a formatting change on a line of
    # verified evidence.  Splicing keeps every pre-existing byte, and cutting
    # at the same marker makes a re-run idempotent.
    marker = ',\n  "lanes": '
    body = dump_compact(tl["lanes"], indent=2, level=1)
    raw = path.read_text(encoding="utf-8")
    i = raw.find(marker)
    if i >= 0:
        head = raw[:i]
    else:
        head = raw.rstrip()
        if not head.endswith("}"):
            raise ValueError("%s: not a JSON object" % path)
        head = head[:-1].rstrip().rstrip(",")
    path.write_text(head + marker + body + "\n}\n", encoding="utf-8")


def write_sheet(path: Path, tl: dict, lanes: dict, lfo, grid: Grid,
                metrics: dict, sections, lfo_bars: dict, cfg: dict):
    nbars = int(math.ceil(grid.bar_of(float(tl["duration_s"]))))
    sec_of = {}
    for (nm, a, b) in sections:
        for bb in range(nbars):
            t = grid.t_of_step(bb * grid.steps_per_bar) + 0.030
            if a <= t < b:
                sec_of[bb] = nm
    lfo_of = {}
    for seg in lfo:
        for bb in range(seg["bars"][0], seg["bars"][1] + 1):
            lfo_of[bb] = seg["rate"]

    L = []
    A = L.append
    # the song name already carries its own artist credit; do not prepend
    # one (this used to read "# INZO — %s" and mislabelled every non-INZO
    # track the tool was pointed at).
    A("# %s · LANE SHEET" % tl["song"])
    A("")
    A("**Generated** %s by `tools/transcribe_lanes.py` · **grid** %.4f BPM, "
      "bar %.4f s, 1/16 %.4f s, downbeat0 %.4f s (verbatim from the annex, "
      "never re-estimated)."
      % (metrics["generated"], grid.bpm, grid.bar_s, grid.step_s, grid.t0))
    A("")
    A("This is the note-resolution transcription the choreography is authored "
      "against (RL-BRIEF §4.7, L5). Every step string below is directly "
      "copy-pasteable into a `lasers.pattern` cue's `steps` field.")
    A("")
    A("## How to read it")
    A("")
    A("| symbol | meaning |")
    A("|---|---|")
    A("| `.` | rest |")
    A("| `x` | full hit at the lane's `hit` value (`lvl` >= 0.85) |")
    A("| `1`–`9` | scaled hit — `base + (hit − base)·n/9`, n = the onset's "
      "measured LOUDNESS `lvl` (its band level between the lane's gate and "
      "its p98), not the detector's excitement |")
    A("| `+` | **two onsets in one 16th slot** — 32nd activity; the exact "
      "times are in §4 |")
    A("")
    beat_cols = list(range(0, grid.steps_per_bar,
                           max(1, grid.steps_per_bar // max(1, grid.bpb))))
    A("A bar row is %d characters = one bar of %d/4 at %.3f BPM (%d beats, "
      "%d sixteenths, one step = %.1f ms). The BEAT columns are %s; every "
      "other column is an off-beat sixteenth."
      % (grid.steps_per_bar, grid.bpb, grid.bpm, grid.bpb,
         grid.steps_per_bar, grid.step_s * 1000.0,
         "/".join(str(c) for c in beat_cols)))
    A("")
    A("**Off-grid law (RL-BRIEF L11).** Any onset whose residual exceeds "
      "%g ms is authored to `at.t_s`, not to the step. Those are listed per "
      "bar in §4 and flagged `offgrid` in the annex." % OFFGRID_MS)
    A("")

    A("## 1. Method agreement — what you are trusting")
    A("")
    for k in ("M1", "M2", "M3", "M4"):
        A("* **%s** — %s" % (k, metrics["methods"][k]))
    A("")
    A("An onset is published only when ≥ 2 of M1/M2/M3 fire within %d ms. "
      "M1 and M3 share no code and no pre-processing." % int(AGREE_TOL_S * 1000))
    A("")
    A("| lane | published | 3/3 high | 2/3 med | 1 strong (low) | mean agree | "
      "3/3 % | median inter-method spread | median &#124;res&#124; vs 1/16 | "
      "off the 1/16 step | truly off-grid | rejected |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for n in LANE_ORDER:
        c = metrics["lane_confidence"][n]
        A("| **%s** | %d | %d | %d | %d | %.2f | %.1f | %.1f ms | %.1f ms | "
          "%d (%.1f %%) | %d (%.1f %%) | %d |"
          % (n, metrics["lane_totals"][n], c["high"], c["med"], c["low"],
             c["mean_agree"], c["agree3_pct"], c["median_spread_ms"],
             c["median_abs_res_ms"], c["off16"], c["off16_pct"],
             c["offgrid"], c["offgrid_pct"], c["rejected"]))
    A("")
    A("**Where the notes actually sit.** A hit on a 32nd is 42 ms off the 1/16 "
      "grid by construction — that is a subdivision, not sloppiness. The "
      "`sub` column below is the finest authorable position each onset "
      "matches (1/64 is never a candidate: RL-fixture-envelope §3.6). "
      "\"Truly off-grid\" above means off EVERY one of them — those are the "
      "hits RL-BRIEF L11 wants authored to `at.t_s`.")
    A("")
    A("| lane | on 1/16 | on 1/12 (8th T) | on 1/24 (16th T) | on 1/32 | "
      "off everything | median &#124;res&#124; vs its own subdivision |")
    A("|---|---|---|---|---|---|---|")
    for n in LANE_ORDER:
        c = metrics["lane_confidence"][n]
        sd = c["subdivisions"]
        A("| %s | %d | %d | %d | %d | %d | %.1f ms |"
          % (n, sd["1/16"], sd["1/12"], sd["1/24"], sd["1/32"], sd["off"],
             c["median_abs_sub_res_ms"]))
    A("")
    A("| lane | role in the lane map (RL-BRIEF L5) | raw detections M1 / M2 / M3 |")
    A("|---|---|---|")
    for n in LANE_ORDER:
        mc = metrics["method_raw_counts"].get(n, {})
        A("| %s | %s | %d / %d / %d |"
          % (n, LANES[n]["role"], mc.get("M1", 0), mc.get("M2", 0),
             mc.get("M3", 0)))
    A("")

    if cfg.get("annex_notes"):
        A("## 1.1 What the transcription found that the landmark table "
          "does not say")
        A("")
        for note in cfg["annex_notes"]:
            A("* %s" % note)
        A("")
    if cfg.get("dominance_relax"):
        A("**Gates the annex overruled.** A `dominance_relax` window is a "
          "place where a VERIFIED annex landmark proves a voice that the "
          "vocal lane's mix-relative dominance gate is structurally unable "
          "to see. Inside one, only the stem methods (M2/M3) are unlocked — "
          "M1 reads the raw mix and would transcribe whatever else is loud "
          "there — so such an onset can never be `high`, and it is flagged "
          "`relaxed` in the annex.")
        A("")
        A("| window | dominance | why |")
        A("|---|---|---|")
        for (r0, r1, rdb, why) in cfg["dominance_relax"]:
            A("| %.3f–%.3f s | %.0f dB | %s |" % (r0, r1, rdb, why))
        A("")

    A("## 2. Landmark cross-checks (the annex wins, always)")
    A("")
    A("| check | result | detail |")
    A("|---|---|---|")
    for c in metrics["landmark_checks"]:
        A("| %s | %s | %s |" % (c["check"], "PASS" if c["pass"] else "**FAIL**",
                                c["detail"]))
    A("")

    A("## 3. Coverage and density per section (what L4 is priced against)")
    A("")
    A("| section | t0 | bars | onsets | onsets/bar | beats touched | kick/bar | "
      "snare/bar | wub/bar | vocal/bar | lead/bar | mean agree |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in metrics["coverage"]:
        ag = [r["lanes"][n]["mean_agree"] for n in LANE_ORDER
              if r["lanes"][n]["n"]]
        A("| %s | %.3f | %.1f | %d | %.2f | %.1f %% | %.2f | %.2f | %.2f | "
          "%.2f | %.2f | %.2f |"
          % (r["section"], r["t0"], r["bars"], r["onsets_total"],
             r["onsets_per_bar"], r["beats_touched_pct"],
             r["lanes"]["kick"]["per_bar"], r["lanes"]["snare"]["per_bar"],
             r["lanes"]["wub"]["per_bar"], r["lanes"]["vocal"]["per_bar"],
             r["lanes"]["lead"]["per_bar"],
             float(np.mean(ag)) if ag else 0.0))
    A("")
    A("### 3.1 wub LFO rate segments (RL-BRIEF L7e — the size lane must follow "
      "these)")
    A("")
    A("| bars | t0 | t1 | rate | onsets | confidence |")
    A("|---|---|---|---|---|---|")
    for s in lfo:
        A("| %d–%d | %.3f | %.3f | **%s** | %d | %s |"
          % (s["bars"][0], s["bars"][1], s["t0"], s["t1"], s["rate"],
             s["onsets"], s["confidence"]))
    A("")

    A("## 4. The groove map — where the notes actually sit")
    A("")
    A("Median residual (raw − 1/16 step) per 16th slot, drops only. Slot %s "
      "are the beats. A large residual on an off-slot is the track's own "
      % "/".join(str(c) for c in beat_cols) +
      "feel, not detector noise: this drop leans on 8th triplets (the 1/12 "
      "column in §1) and the odd slots pull tens of milliseconds. **Author a "
      "tick on one of those slots to `t_s`, not to the step.**")
    A("")
    A("| lane | " + " | ".join(str(i) for i in range(grid.steps_per_bar))
      + " |")
    A("|---" * (grid.steps_per_bar + 1) + "|")
    for lane in LANE_ORDER:
        row = metrics["groove_map_drops"].get(lane, {})
        cells = []
        for i in range(grid.steps_per_bar):
            d = row.get(str(i))
            cells.append("%+d<br>n=%d" % (round(d["median_res_ms"]), d["n"])
                         if d else "·")
        A("| %s | %s |" % (lane, " | ".join(cells)))
    A("")

    A("## 5. The bars")
    A("")
    A("Bars are numbered from the annex's downbeat0. `LFO` is the wub rate in "
      "force for that bar.")
    A("")
    cur = None
    for b in range(nbars):
        nm = sec_of.get(b, "-")
        if nm != cur:
            cur = nm
            A("")
            A("### %s" % nm)
            A("")
            A("```")
            A("bar    t0       lane   %s   LFO" % _ruler(grid))
            A("```")
            A("")
        rows, extras = [], []
        any_hit = False
        for n in LANE_ORDER:
            s, ex = step_string(lanes[n], grid, b)
            rows.append((n, s))
            extras.extend([(n, st, o) for (st, o) in ex])
            if s.strip("."):
                any_hit = True
        offg = [(n, e) for n in LANE_ORDER for e in lanes[n]
                if e["bar"] == b and e["off16"]]
        if not any_hit and not offg:
            continue
        A("```")
        t0 = grid.t_of_step(b * grid.steps_per_bar)
        for i, (n, s) in enumerate(rows):
            head = ("%-6d %-8.3f" % (b, t0)) if i == 0 else (" " * 15)
            lfo_tag = ("  %s" % lfo_of.get(b, "")) if i == 0 else ""
            A("%s %-6s %s%s" % (head, n, s, lfo_tag))
        A("```")
        if offg or extras:
            bits = []
            for (n, e) in offg:
                bits.append("%s@%.3f s (step %d, %+.0f ms vs 1/16; sits on "
                            "%s %+.0f ms) — author to t_s"
                            % (n, e["t"], e["beat16"], e["res_ms"],
                               e["sub"], e["sub_res_ms"]))
            for (n, st, o) in extras:
                bits.append("%s 2nd onset in slot %d @%.3f s" % (n, st, o["t"]))
            A("")
            A("> " + "; ".join(bits))
        A("")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
