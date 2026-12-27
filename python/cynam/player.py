"""The reference player: one note of a model, computed plainly and in double precision.

The C++ instrument follows the same rules, and a test measures how far it is from here:

- The levels are computed every `control` frames, for the moment that many frames ahead, and joined by
  straight lines. The release starts such a segment anew at its very frame, a change of pitch at the next
  tick, every TICK frames of a segment.
- A partial goes out between 0.40 and 0.45 times the sample rate. One that a change of pitch takes past
  that keeps its frequency while it goes out: nothing folds.
- Past the seconds learnt, the time stops, and a sound that dies away goes on at the slope it had.
- A release that was learnt plays as learnt, then goes out; otherwise the sound falls by 60 dB in
  `release_seconds`.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from .model import Model, levels_of, multipliers

TICK = 32
GOLDEN = 0.6180339887498949   # Where partial k starts, in turns: k times it. Their peaks do not meet.
NOISE_SECONDS = 2.5           # At least, before the noise comes round again.
SILENCE = 1e-6                # -120 dB: a level under it is zero.
FADE_AFTER_RELEASE = 0.1      # Seconds for 60 dB, once the release learnt is over.
SEED = 0x43794E414D           # Of the noise, the same everywhere.


@dataclass(frozen=True)
class Settings:
    control: int = 64              # Frames between two computations of the network: 32 to 512, by 32.
    partials: int = 256            # The most that play.
    gain_db: float = 0.0
    velocity_db: float = 24.0      # Between velocities 0 and 1, where the model learnt none.
    release_seconds: float = 0.3   # For 60 dB, when the model has not learnt its release.


def mix(values) -> np.ndarray:
    """splitmix64: a random 64-bit number for each number."""
    with np.errstate(over="ignore"):
        x = np.asarray(values, dtype=np.uint64) + np.uint64(0x9E3779B97F4A7C15)
        x = (x ^ (x >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
        x = (x ^ (x >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
        return x ^ (x >> np.uint64(31))


def noise_length(rate: float) -> int:
    return 1 << int(np.ceil(np.log2(NOISE_SECONDS * rate)))


@lru_cache(maxsize=4)
def _noise(edges: tuple, rate: float) -> np.ndarray:
    length = noise_length(rate)
    random = mix(np.arange(length // 2, dtype=np.uint64) + np.uint64(SEED))
    turns = (random >> np.uint64(11)).astype(np.float64) * 2.0 ** -53
    table = np.zeros((len(edges), length), dtype=np.float32)
    for band, (low, high) in enumerate(edges):
        first, last = int(np.ceil(low * length / rate)), int(np.ceil(high * length / rate))
        bins = np.arange(max(first, 1), min(last, length // 2))
        if len(bins):
            spectrum = np.zeros(length // 2 + 1, dtype=np.complex128)
            spectrum[bins] = 0.5 * length / np.sqrt(last - first) * np.exp(2j * np.pi * turns[bins])
            table[band] = np.fft.irfft(spectrum, length)
    return table


def noise_table(bands: np.ndarray, rate: float) -> np.ndarray:
    """[bands, length]: noises of the power of a sine of amplitude 1, that loop without a seam. What a band has
    above half the sample rate is missing, not made up for."""
    return _noise(tuple(map(tuple, np.asarray(bands).tolist())), float(rate))


def noise_places(seed: int, count: int, bands: int, length: int) -> np.ndarray:
    """Where the `count`-th note, from 1, starts in each band."""
    with np.errstate(over="ignore"):
        own = mix(mix(np.uint64(seed)) + np.uint64(count))
        return (mix(own + np.arange(bands, dtype=np.uint64)) % np.uint64(length)).astype(np.int64)


def render(model: Model, note: float, velocity: float, seconds: float, held: float | None = None, rate: float = 48000,
           settings: Settings = Settings(), pitches: list[tuple[int, float]] = (), seed: int = 0, count: int = 1) -> np.ndarray:
    """`held`: when the key goes up, in seconds, or never. `pitches`: the frames where the note changes, and the
    notes it changes to. `seed` and `count` choose the noise."""
    frames = int(round(seconds * rate))
    released = None if held is None else int(round(held * rate))
    pitches = sorted(pitches)
    numbers = model.partials
    tones, bands = len(numbers), len(model.bands)
    table = noise_table(model.bands, rate)
    places = noise_places(seed, count, bands, noise_length(rate))
    own_db = settings.gain_db + settings.velocity_db * (velocity - float(np.clip(velocity, *model.velocities)))
    low, high = model.notes

    def levels(at: int) -> np.ndarray:
        time = at / rate
        since = max(0.0, (at - released) / rate) if released is not None and at >= released else 0.0
        amplitudes = levels_of(model, time, since, note, velocity)
        fall = 0.0
        if time > model.hold_seconds:
            share = (np.clip(note, low, high) - low) / (high - low) if high > low else 0.0
            fall += (model.decays[0] + share * (model.decays[1] - model.decays[0])) * (time - model.hold_seconds)
        if released is not None and at >= released:
            if model.release_seconds > 0:
                fall += 60.0 * max(0.0, since - model.release_seconds) / FADE_AFTER_RELEASE
            else:
                fall += 60.0 * since / settings.release_seconds
        amplitudes = amplitudes * 10.0 ** (-fall / 20.0)
        amplitudes[:tones] *= np.clip((0.45 * rate - wanted) / (0.05 * rate), 0.0, 1.0)
        amplitudes[min(tones, settings.partials):tones] = 0.0
        return np.where(amplitudes < SILENCE, 0.0, amplitudes) * 10.0 ** (own_db / 20.0)

    def frequencies() -> np.ndarray:
        return 440.0 * 2.0 ** ((note - 69.0) / 12.0) * multipliers(model, note)

    out = np.zeros(frames)
    wanted = frequencies()
    playing = np.where(wanted < 0.45 * rate, wanted, 0.0)
    turns = np.remainder(np.arange(1, tones + 1) * GOLDEN, 1.0)
    # The key's state while the first levels are computed: down, unless it goes up at once.
    key, released = released, None
    if key is not None and key <= 0:
        released, key = 0, None
    begin, length = 0, settings.control
    start, target = levels(0), levels(length)
    at = 0
    next_pitch = 0
    while at < frames:
        due = key is not None and at >= key
        changed = False
        while next_pitch < len(pitches) and pitches[next_pitch][0] <= at and (at - begin) % TICK == 0:
            note, changed = pitches[next_pitch][1], True
            next_pitch += 1
        if changed:
            wanted = frequencies()
            playing = np.where(wanted < 0.45 * rate, wanted, playing)
        if due:
            released, key = key, None
        if due or changed or at - begin == length:
            now = start + (target - start) * ((at - begin) / length)
            begin, start, length = at, now, settings.control
            target = levels(begin + length)
        # To the end of the tick, or to the release.
        end = min(frames, begin + ((at - begin) // TICK + 1) * TICK)
        if key is not None:
            end = min(end, key)
        steps = np.arange(end - at)
        amplitudes = start + (target - start) * ((at - begin + steps) / length)[:, None]
        angles = 2.0 * np.pi * (turns + (playing / rate) * steps[:, None])
        out[at:end] = np.sum(np.sin(angles) * amplitudes[:, :tones], axis=1)
        if bands:
            read = (places[:, None] + at + steps) % table.shape[1]
            out[at:end] += np.sum(table[np.arange(bands)[:, None], read].T * amplitudes[:, tones:], axis=1)
        turns = np.remainder(turns + playing / rate * (end - at), 1.0)
        at = end
    return out
