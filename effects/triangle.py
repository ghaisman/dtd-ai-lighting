"""
triangle — dedicated renderer for the booth triangle, a SECOND WLED device at
cfg.TRIANGLE_WLED_IP (not one of the 8 ceiling strips, not wired in sequence
with them). It runs on its own WLEDController and is driven every frame by the
EffectRunner from the same AudioState as the main effect, so its look stays
coherent with the ceiling no matter which effect (or wled_builtin) is selected:

  • ambient  — a slow color glow whose hue eases toward the melody / dominant
               pitch and whose floor brightness breathes with the volume.
  • beat     — every kick / tap / scheduled beat flashes the whole triangle in
               the beat color and launches a bright pulse that laps the
               perimeter once (wrap-around, so it's seamless across the seam).
  • build    — brightness + saturation lift with build_intensity.
  • drop     — a white-hot strobe burst for a short window after the drop lands
               (age of last_drop_t — matches the ceiling's drop effects and the
               manual "D" berserk overlay).

When the EffectRunner hands us the Director's ShowFrame, two of those decisions
stop being ours: the hue eases toward the PALETTE the whole room agreed on
(chasing the melody instead made the triangle argue with the ceiling all night,
which is the exact problem the Director exists to fix), and the drop burst runs
for the room-wide envelope's hit+burst phases instead of a private 0.6 s guess.
Everything else is unchanged, and with no frame (no Director, bench runs, the
old call signature) the legacy behaviour is bit-for-bit intact.

The triangle is treated as a single ring of cfg.TRIANGLE_LEDS pixels; set_pixels
takes a (1, N, 3) buffer (the controller flattens it to the DDP/DNRGB stream).
"""
from __future__ import annotations

import colorsys
import time

import numpy as np

from .base import Effect, AudioState

# ── Genre knobs the triangle consumes (SONGBRAIN 5) ───────────────────
# show/profiles.py (team S3) is the authority once it lands; these name sets
# are the R4 rank-2 fallback so the behaviour is correct before it exists.
_SOFT_FALLBACK = ("house_melodic",)
_WUB_FALLBACK = ("dnb", "dubstep_bass")


def _drop_knobs(profile: str) -> tuple:
    """(soft_drop, wub_follow) for a profile name."""
    try:
        from show.profiles import PROFILES          # lazy: S3's module
        p = PROFILES.get(profile)
        if p is not None:
            return (bool(getattr(p, "soft_drop", profile in _SOFT_FALLBACK)),
                    bool(getattr(p, "wub_follow", profile in _WUB_FALLBACK)))
    except Exception:  # noqa: BLE001 — profiles are modulation, never safety
        pass
    return profile in _SOFT_FALLBACK, profile in _WUB_FALLBACK


def _frame_beat_s(frame) -> float:
    """One musical beat off the frame's grid, 0.5 s (~120 BPM) untrusted."""
    try:
        if bool(getattr(frame, "beat_reliable", False)):
            bpm = float(getattr(frame, "bpm", 0.0) or 0.0)
            if bpm > 0.0:
                return 60.0 / bpm
    except (TypeError, ValueError):
        pass
    return 0.5


class TriangleRenderer(Effect):
    name = "triangle"

    AMBIENT_BRI = 0.08           # baseline glow between beats
    FLASH_DECAY_S = 0.22         # beat flash → ambient decay
    PULSE_TRAVEL_S = 0.18        # time for the pulse to lap the perimeter once
    DROP_BURST_S = 0.6           # white-hot window after a drop lands
    HUE_EASE = 0.05              # per-frame easing toward the target hue

    def __init__(self, wled, cfg):
        super().__init__(wled, cfg)
        # This device is a single "strip" of its own length, independent of the
        # ceiling rig's LEDS_PER_STRIP / NUM_STRIPS.
        self.n = int(getattr(cfg, "TRIANGLE_LEDS", 60))
        self._buf = np.zeros((1, self.n, 3), dtype=np.uint8)
        self._x = np.arange(self.n, dtype=np.float32)
        self._last_beat_t = 0.0
        self._beat_color = (255, 255, 255)
        self._hue = 0.0
        # Palette hue memo: one name -> one hue, so the per-frame path is a
        # dict compare instead of an import + colour conversion. The accent
        # rides the same memo (v3 soft-drop bloom / moment pops paint in it).
        self._pal_name: str | None = None
        self._pal_hue: float | None = None
        self._pal_accent: tuple | None = None
        self._wub_seen_t = -1e9      # last time frame.wub was live (sustain)
        # The triangle's own send-ahead: ceiling transport plus the 30.4 ms
        # WS2812 shift time of 1014 pixels on one data line, plus the send
        # skew against the ceiling (R1). Config knob, bench-calibrated.
        self._beat_lead_s = float(getattr(cfg, "TRIANGLE_BEAT_LEAD_S", 0.040))

    # ── Palette anchor hue (the room's colour agreement) ─────────────────
    def _palette_hue(self, frame) -> float | None:
        """Hue of the palette's MID anchor — the middle of the gradient the
        ceiling is painting, so the triangle lands in the same family instead
        of on whichever end happens to be first. None = no usable palette,
        caller falls back to the melody hue."""
        name = str(getattr(frame, "palette", "") or "")
        if name == self._pal_name:
            return self._pal_hue
        hue = None
        accent = None
        try:
            from show.palettes import PALETTES     # lazy: optional layer
            p = PALETTES.get(name)
            if p is not None:
                r, g, b = p.led_gradient(0.5)
                hue = float(colorsys.rgb_to_hsv(r / 255.0, g / 255.0,
                                                b / 255.0)[0])
                a = getattr(p, "accent", None)
                if a is not None and len(a) == 3:
                    accent = (float(a[0]), float(a[1]), float(a[2]))
        except Exception:  # noqa: BLE001 - colour is decoration, never fatal
            hue = None
            accent = None
        self._pal_name, self._pal_hue, self._pal_accent = name, hue, accent
        return hue

    def _accent_rgb(self, frame) -> tuple:
        """The palette's accent (hit colour), memoised with the hue; the
        latched beat colour when no palette resolves."""
        self._palette_hue(frame)                   # refresh the memo
        return self._pal_accent if self._pal_accent is not None \
            else tuple(float(c) for c in self._beat_color)

    def on_enter(self) -> None:
        # Blank the triangle (segment 0 on its own controller).
        self.wled.set_all_segments_solid([(0, 0, 0)])
        self._last_beat_t = 0.0
        self._buf[:] = 0

    def blackout(self) -> None:
        """Park the triangle dark (dashboard disable): push one black frame so
        it goes out immediately, then power the device off so it stays dark
        after the realtime override times out."""
        self._buf[:] = 0
        self.wled.set_pixels(self._buf)
        self.wled.set_power(False)
        self._last_beat_t = 0.0

    def update(self, state: AudioState, frame=None) -> None:
        now = time.perf_counter()
        n = self.n

        # ── Hue target: the room's palette when there is one, else melody ─
        target_hue = self._palette_hue(frame) if frame is not None else None
        if target_hue is None:
            pitch = (state.melody_freq if state.melody_mag > 0
                     else state.fft_major_peak)
            target_hue = self.freq_to_hue(pitch)
        # Shortest-path easing around the hue circle (no red↔violet snap).
        self._hue = (self._hue
                     + self.HUE_EASE * (((target_hue - self._hue + 0.5) % 1.0) - 0.5)) % 1.0

        # ── Beat flash: latch color + reset the perimeter pulse ──────────
        # SCHEDULED BEAT ONLY (SONGBRAIN 1.5). The old gate also took
        # state.is_kick, which lands ~19 ms AFTER the grid line while the
        # scheduled beat fires ~14 ms before it: both inside PULSE_TRAVEL_S, so
        # the perimeter pulse restarted 18% into its lap on every single beat
        # and the lap never completed (R1). One authority, one lap.
        if self.accent_due(now, frame, self._beat_lead_s, state):
            self._last_beat_t = now
            # Desaturate a touch as a build peaks so the flash reads brighter.
            sat = 0.9 - 0.35 * float(np.clip(state.build_intensity, 0.0, 1.0))
            self._beat_color = self.hsv_to_rgb(self._hue, sat, 1.0)

        since = now - self._last_beat_t
        if self._last_beat_t == 0.0:
            envelope = self.AMBIENT_BRI
        else:
            envelope = max(self.AMBIENT_BRI,
                           float(np.exp(-since / self.FLASH_DECAY_S)))
        # Volume breathing lifts the ambient floor with loudness.
        envelope = min(1.0, envelope + 0.15 * self.scale(state.sample_smth))

        strip = np.tile(np.array(self._beat_color, dtype=np.float32) * envelope,
                        (n, 1))

        # ── Perimeter pulse: one lap after each beat, wrap-around Gaussian ─
        if self._last_beat_t > 0.0 and since < self.PULSE_TRAVEL_S:
            pos = (since / self.PULSE_TRAVEL_S) * n
            d = np.abs(self._x - pos)
            d = np.minimum(d, n - d)                 # shortest distance on the ring
            sigma = max(1.0, n * 0.06)
            pulse = np.exp(-(d ** 2) / (2.0 * sigma ** 2))
            strip += np.array(self._beat_color, dtype=np.float32) * pulse[:, None]

        # ── Build ramp: lift the whole triangle as energy rises ──────────
        bi = float(np.clip(state.build_intensity, 0.0, 1.0))
        if bi > 0.0:
            strip += np.array(self.hsv_to_rgb(self._hue, 0.6, 1.0),
                              dtype=np.float32) * (0.25 * bi)

        # ── Drop burst: white-hot strobe for a short window post-drop ────
        # With a ShowFrame the window is the room's own hit+burst phases and
        # the brightness is its envelope, so the triangle, the ceiling, the
        # movers and the lasers come down together. Without one, the private
        # DROP_BURST_S timer (unchanged legacy behaviour).
        if frame is not None:
            phase = str(getattr(frame, "drop_phase", "none"))
            profile = str(getattr(frame, "profile", "default") or "default")
            soft, wub_follow = _drop_knobs(profile)
            if phase in ("hit", "burst"):
                drop_age = max(0.0, now - float(getattr(frame, "last_drop_t", 0.0)))
                k = float(np.clip(getattr(frame, "drop_env", 1.0), 0.0, 1.0))
                if soft:
                    # SOFT DROP (SONGBRAIN 5.3, house_melodic): no white
                    # strobe — the triangle BLOOMS to the palette accent over
                    # a bar, in step with the movers' canopy glide.
                    bar = 4.0 * _frame_beat_s(frame)
                    t = min(1.0, drop_age / bar)
                    bloom = t * t * (3.0 - 2.0 * t)
                    strip += (np.array(self._accent_rgb(frame),
                                       dtype=np.float32) * (0.7 * k * bloom))
                # Gate phase from the WALL CLOCK, not from a per-frame counter
                # parity. The legacy `int(age*40) % 2` is a 20 Hz square, and
                # the EffectRunner's wled_builtin cadence is exactly 20 fps, so
                # age*40 advanced by exactly 2.0 every frame and the parity
                # never flipped: the burst became a solid 2.6 s white wash, or
                # skipped entirely, depending on which side of a 25 ms boundary
                # the drop landed. 8 Hz read off the timestamp (the same form
                # the laser gate-strobe uses) reads as a strobe at 20, 50 or
                # 72 fps alike, and stays under the 10 Hz house rule.
                elif ((drop_age * 8.0) % 1.0) < 0.5:
                    strip += 255.0 * k
            elif phase == "sustain":
                # SUSTAIN plateau (SONGBRAIN 5.4): the drop is a SECTION.
                # dnb/dubstep ride the wub follower — frame.wub, the 40-120 Hz
                # envelope at the wub rate — so the triangle breathes with the
                # mover dimmers and the laser size; other profiles hold a
                # steady accent plateau on the room envelope.
                k = float(np.clip(getattr(frame, "drop_env", 0.0), 0.0, 1.0))
                wub = float(np.clip(getattr(frame, "wub", 0.0), 0.0, 1.0))
                acc = np.array(self._accent_rgb(frame), dtype=np.float32)
                # Latched: ride through the wub's own zero crossings, hand
                # back within a second if the field stops being published.
                if wub > 0.0:
                    self._wub_seen_t = now
                if wub_follow and (now - self._wub_seen_t) < 1.0:
                    strip += acc * (0.15 + 0.85 * wub) * 0.9
                else:
                    strip += acc * (0.55 * k)
        elif state.last_drop_t > 0.0:
            drop_age = now - state.last_drop_t
            if 0.0 <= drop_age < self.DROP_BURST_S:
                k = 1.0 - drop_age / self.DROP_BURST_S
                # ~20 Hz on/off within the burst so it reads as a drop, not a wash.
                if int(drop_age * 40.0) % 2 == 0:
                    strip += 255.0 * k

        # ── v3 room grammar (SONGBRAIN 5): ceremony + moments, dark last ──
        # Everything below is a no-op while the Director publishes nothing
        # (all fields at their frozen defaults) — the v2 fallback doctrine.
        if frame is not None:
            strip = self._room_overlays(frame, strip, now)

        self._buf[0] = np.clip(strip, 0, 255).astype(np.uint8)
        self.wled.set_pixels(self._buf)

    # ── Ceremony + moment overlays (SONGBRAIN 5.3 / 5.5) ─────────────────
    def _room_overlays(self, frame, strip, now: float):
        """The triangle's voice in the room-wide gestures. Layered OVER the
        running look off the shared clocks (bars_to_drop, moment_t0), and the
        gasp's darkness always wins — it is the last word here."""
        beat = _frame_beat_s(frame)

        # −1 bar: room-wide unison blinks with the movers (ceremony >= 1).
        try:
            btd = float(getattr(frame, "bars_to_drop", -1.0))
        except (TypeError, ValueError):
            btd = -1.0
        blink_bars = float(getattr(self.cfg, "CEREMONY_BLINK_BARS", 1.0))
        if (int(getattr(frame, "drop_ceremony", 0) or 0) >= 1
                and 0.0 <= btd <= blink_bars
                and self._last_beat_t > 0.0
                and (now - self._last_beat_t) < 0.12):
            strip[:] = 255.0                      # the blink: full white, all

        moment = str(getattr(frame, "moment", "") or "")
        if not moment:
            return strip
        t0 = float(getattr(frame, "moment_t0", 0.0) or 0.0)
        age = now - t0 if t0 > 0.0 else -1.0
        bar = 4.0 * beat
        if moment == "room_wave" and 0.0 <= age < 0.5 * beat:
            # The wavefront STARTS here: triangle flash, then ceiling rows,
            # front line, floor line, laser pop (R4 3d — the depth axis).
            strip += np.array(self._accent_rgb(frame), dtype=np.float32)
        elif moment == "unison_hit" and 0.0 <= age < beat:
            strip += np.array(self._accent_rgb(frame),
                              dtype=np.float32) * 0.8
        elif moment == "re_hit" and 0.0 <= age < beat:
            # RD R2c: the 1-bar re-hit accent — the WHITE pop the whole
            # room shares on the accent's first beat, decaying across it.
            strip += 255.0 * (1.0 - age / beat)
        elif moment == "spotlight" and 0.0 <= age < 2.0 * bar:
            strip *= 0.2                          # the room dips for the voice
        elif moment == "heartbeat" and 0.0 <= age < 2.0 * bar:
            ph = (age % (2.0 * beat)) / (2.0 * beat)
            strip *= 0.35 + 0.65 * float(np.exp(-4.0 * ph))
        elif moment == "laser_statement" and 0.0 <= age < 2.0 * beat:
            strip *= 0.55                         # hold: the laser arrives
        elif moment == "gasp" and 0.0 <= age < beat:
            strip[:] = 0.0                        # THE GASP — darkness wins
        return strip
