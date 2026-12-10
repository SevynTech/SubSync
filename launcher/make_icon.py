"""Draw subsync.ico: two subtitle lines, the lower one being slid into step, on a teal tile. Only needed if you
want to change the icon.

Usage (from the project folder):  uv run python launcher\\make_icon.py
"""
import struct
from pathlib import Path

import numpy as np

SIZES = (256, 128, 64, 48, 32, 24, 16)
TEAL, WHITE, DARK = (13, 148, 136), (255, 255, 255), (17, 94, 89)


def draw(n):
    """The icon as an n x n RGBA array, drawn 4x too large and averaged down for smooth edges."""
    big = n * 4
    y, x = (np.mgrid[0:big, 0:big] + 0.5) / big
    r, inset = 0.2, 0.04                                           # rounded tile
    cx, cy = np.clip(x, inset + r, 1 - inset - r), np.clip(y, inset + r, 1 - inset - r)
    tile = np.hypot(x - cx, y - cy) <= r

    def bar(x0, x1, yc, h=0.07):                                   # a rounded bar: a line of subtitles
        bx = np.clip(x, x0 + h, x1 - h)
        return np.hypot(x - bx, y - yc) <= h

    top = bar(0.18, 0.82, 0.40)
    low = bar(0.30, 0.74, 0.62)
    arrow = (np.abs(y - 0.62) <= 0.045) & (x >= 0.13) & (x <= 0.25)              # sliding it into place
    head = (x >= 0.22) & (x <= 0.30) & (np.abs(y - 0.62) <= (0.30 - x) * 1.1)
    rgba = np.zeros((big, big, 4))
    rgba[tile] = (*TEAL, 255)
    rgba[tile & (top | low)] = (*WHITE, 255)
    rgba[tile & (arrow | head)] = (*DARK, 255)
    rgba[..., :3] *= rgba[..., 3:] / 255
    small = rgba.reshape(n, 4, n, 4, 4).mean(axis=(1, 3))
    alpha = small[..., 3:]
    small[..., :3] = np.divide(small[..., :3] * 255, alpha, out=np.zeros_like(small[..., :3]), where=alpha > 0)
    return np.clip(small.round(), 0, 255).astype(np.uint8)


def dib(rgba):
    """One icon image in the classic (uncompressed) format every Windows tool accepts."""
    n = rgba.shape[0]
    pixels = rgba[::-1, :, [2, 1, 0, 3]].tobytes()
    mask = bytes(((n + 31) // 32) * 4 * n)
    return struct.pack("<IiiHHIIiiII", 40, n, n * 2, 1, 32, 0, len(pixels) + len(mask), 0, 0, 0, 0) + pixels + mask


def main():
    images = [dib(draw(n)) for n in SIZES]
    out = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    for n, data in zip(SIZES, images):
        out += struct.pack("<BBBBHHII", n % 256, n % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    path = Path(__file__).resolve().parent.parent / "subsync.ico"
    path.write_bytes(out + b"".join(images))
    print(path)


if __name__ == "__main__":
    main()
