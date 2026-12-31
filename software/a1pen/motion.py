"""How long the printer takes: a trapezoid speed profile with look-ahead, limits by axis, and a speed step at corners.

This is how Marlin-like firmware moves. Bambu's is closed, so times from here are calculated, not measured.
"""
import numpy as np


def durations(xyz, speed, accel, axis_accel, jerk):
    """Seconds for each move.

    xyz: n + 1 positions. speed: n, mm/s asked for. accel: n, mm/s2 (M204). axis_accel: 3 (M201). jerk: 3, mm/s (M205).
    """
    return profile(xyz, speed, accel, axis_accel, jerk)[0]


def profile(xyz, speed, accel, axis_accel, jerk):
    """Seconds, entry speed, exit speed, peak speed and acceleration of each move."""
    step = np.diff(np.asarray(xyz, float), axis=0)
    d = np.linalg.norm(step, axis=1)
    n = len(d)
    if n == 0:
        z = np.zeros(0)
        return z, z, z, z, z
    u = step / np.maximum(d, 1e-9)[:, None]
    with np.errstate(divide="ignore"):
        a = np.minimum(np.asarray(accel, float), np.min(np.asarray(axis_accel, float) / np.maximum(np.abs(u), 1e-9), axis=1))
        turn = np.min(np.asarray(jerk, float) / np.maximum(np.abs(np.diff(u, axis=0)), 1e-9), axis=1)
    v = np.asarray(speed, float)
    joint = np.minimum(turn, np.minimum(v[:-1], v[1:]))
    still = (d[:-1] < 1e-6) | (d[1:] < 1e-6)
    joint[still] = 0
    rest = float(min(jerk[:2]) / 2)
    vj = [min(rest, v[0])] + joint.tolist() + [min(rest, v[-1])]
    ad = (2 * a * d).tolist()
    for i in range(n - 1, 0, -1):
        m = (vj[i + 1] ** 2 + ad[i]) ** 0.5
        if vj[i] > m:
            vj[i] = m
    for i in range(n):
        m = (vj[i] ** 2 + ad[i]) ** 0.5
        if vj[i + 1] > m:
            vj[i + 1] = m
    vj = np.array(vj)
    v0, v1 = vj[:-1], vj[1:]
    peak = np.minimum(v, np.sqrt(np.maximum((2 * a * d + v0**2 + v1**2) / 2, 1e-12)))
    peak = np.maximum(peak, np.maximum(v0, v1))
    ramp = (2 * peak - v0 - v1) / a
    flat = np.maximum(d - (2 * peak**2 - v0**2 - v1**2) / (2 * a), 0)
    return ramp + flat / np.maximum(peak, 1e-9), v0, v1, peak, a
