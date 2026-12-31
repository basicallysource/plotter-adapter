"""One film out of the pictures a camera took at each stop of a page.

Which of them were taken standing still is seen from the pictures: those all
show the same view, and no other two are as much alike. What a room's lamps do
to them, bands across the whole picture, is taken out.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageOps
from scipy.ndimage import gaussian_filter1d
from scipy.sparse.csgraph import connected_components

SMALL = (96, 68)
ALIKE = 0.2  # of their brightness: two pictures of the same view differ by up to 0.17 (someone beside the printer), of two views by 0.32 or more
AS_GOOD = 0.02  # pictures of one stop that differ from the others hardly more than its best one are laid over each other
RATE, MOVES, HOLD = 24, 5.0, 2.0  # pictures a second in the file; the drawing grows for about so many seconds; the last stop stays for so many more


def each(stops: int) -> int:
    """How many of the file's pictures one stop gets: it comes in over the one before, then stands."""
    return round(RATE * min(max(MOVES / stops, 1 / 12), 0.6))


def film(stops: list[list[Path]], out: Path) -> int:
    """Write the film; how many stops are in it. Fewer than three make none."""
    import av  # its own encoder comes with it

    chosen = _still(stops)
    if len(chosen) < 3:
        return 0
    lamp = _bands([_open(pictures[0]) for pictures in chosen[:: max(len(chosen) // 6, 1)]])
    first = _open(chosen[0][0])
    high, wide = (n // 2 * 2 for n in first.shape[:2])
    new = out.with_suffix(".new.mp4")
    with av.open(str(new), "w", options={"movflags": "+faststart"}) as to:
        stream = to.add_stream("libx264", rate=RATE, options={"crf": "20"})
        stream.width, stream.height, stream.pix_fmt = wide, high, "yuv420p"
        stream.codec_context.thread_count = 2
        before, long = None, each(len(chosen))
        for i, pictures in enumerate(chosen):
            laid = np.mean([_as_bright_as(first, _flat(_open(p), lamp)) for p in pictures], axis=0)[:high, :wide]
            for k in range(long + (int(RATE * HOLD) if i == len(chosen) - 1 else 0)):
                come = 1.0 if before is None else min(2 * (k + 1) / long, 1.0)
                shown = laid if come == 1 else before + (laid - before) * come
                for packet in stream.encode(av.VideoFrame.from_ndarray(np.clip(shown, 0, 255).astype(np.uint8), format="rgb24")):
                    to.mux(packet)
            before = laid
        for packet in stream.encode():
            to.mux(packet)
    new.replace(out)
    return len(chosen)


def _open(path: Path) -> np.ndarray:
    with Image.open(path) as picture:
        return np.asarray(picture.convert("RGB"), np.float32)


def _still(stops: list[list[Path]]) -> list[list[Path]]:
    """For each stop the pictures that show the view most of them show; stops without one are left out."""
    paths, stop, small = [], [], []
    for n, pictures in enumerate(stops):
        for path in pictures:
            try:
                with Image.open(path) as picture:
                    a = np.asarray(ImageOps.grayscale(picture).resize(SMALL, Image.BOX), float)
            except (OSError, SyntaxError):  # half a picture
                continue
            paths.append(path), stop.append(n), small.append(a / max(a.mean(), 1))
    if not paths:
        return []
    small = np.array(small)
    apart = np.array([np.abs(small - a).mean((1, 2)) for a in small])
    _, group = connected_components(apart < ALIKE)
    same = group == np.bincount(group).argmax()
    off = np.abs(small - np.median(small[same], axis=0)).mean((1, 2))
    out = []
    for n in range(len(stops)):
        mine = [i for i in np.flatnonzero(same) if stop[i] == n]
        if mine:
            best = min(off[i] for i in mine)
            out.append([paths[i] for i in mine if off[i] <= best + AS_GOOD])
    return out


def _rows(picture: np.ndarray, smooth: float) -> np.ndarray:
    """How bright each place is against what is above and below it, as a logarithm."""
    bright = np.log(picture.mean(2) + 8)
    return bright - gaussian_filter1d(bright, smooth, axis=0)


def _bands(pictures: list[np.ndarray]) -> int:
    """How many bands a lamp that flickers lays across these pictures, from the top to the bottom; 0 for none."""
    high = len(pictures[0])
    window = np.hanning(high)
    waves = np.mean([np.abs(np.fft.rfft(_rows(p, high / 36).mean(1) * window)) for p in pictures if len(p) == high], axis=0)
    around = np.array([np.median(waves[max(k - 8, 0) : k + 9]) for k in range(len(waves))])
    low, top = high // 60, high // 8
    k = low + int(np.argmax((waves / np.maximum(around, 1e-6))[low:top]))
    return k if waves[k] > 5 * around[k] else 0


def _flat(picture: np.ndarray, bands: int) -> np.ndarray:
    """The picture without them. They are level and all of one size, so averaged along a row for a while only they are left."""
    if not bands:
        return picture
    high, wide = picture.shape[:2]
    step, tall = 8, high / bands
    bright = gaussian_filter1d(_rows(picture, tall)[:, ::step], 60 / step, axis=1)
    turn = np.exp(-2j * np.pi * bands * np.arange(high) / high)[:, None]
    wave = bright * turn
    wave = gaussian_filter1d(wave.real, 1.5 * tall, axis=0) + 1j * gaussian_filter1d(wave.imag, 1.5 * tall, axis=0)
    wave = 2 * (wave * turn.conj()).real
    at = np.arange(wide) / step
    left = np.minimum(at.astype(int), wave.shape[1] - 2)
    wave = wave[:, left] + (wave[:, left + 1] - wave[:, left]) * np.minimum(at - left, 1)
    return (picture + 8) * np.exp(-wave)[..., None].astype(np.float32) - 8


def _as_bright_as(first: np.ndarray, picture: np.ndarray) -> np.ndarray:
    """The camera sets its brightness and its colors anew for every picture: most of what it sees has not changed."""
    a, b = first[::16, ::16] + 8, picture[::16, ::16] + 8
    return picture * np.median(a / np.maximum(b, 1), axis=(0, 1))
