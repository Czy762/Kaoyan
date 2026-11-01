# -*- coding: utf-8 -*-
"""Generate tabBar icons (81x81 RGBA PNG) for the mini-program, pure stdlib."""
import math
import os
import struct
import zlib

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "images")
SIZE = 81
SS = 4  # supersampling factor


def png_write(path, pixels, w, h):
    raw = bytearray()
    for y in range(h):
        raw.append(0)  # filter: none
        for x in range(w):
            raw += bytes(pixels[y][x])
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def render(shape_fn, color):
    pixels = [[[0, 0, 0, 0] for _ in range(SIZE)] for _ in range(SIZE)]
    for py in range(SIZE):
        for px in range(SIZE):
            hit = 0
            for sy in range(SS):
                for sx in range(SS):
                    x = (px + (sx + 0.5) / SS) / SIZE
                    y = (py + (sy + 0.5) / SS) / SIZE
                    if shape_fn(x, y):
                        hit += 1
            if hit:
                a = int(round(hit / (SS * SS) * 255))
                pixels[py][px] = [color[0], color[1], color[2], a]
    return pixels


def in_poly(pts, x, y):
    inside = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def in_rect(x, y, x0, y0, x1, y1):
    return x0 <= x <= x1 and y0 <= y <= y1


def in_circle(x, y, cx, cy, r):
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def in_rrect(x, y, x0, y0, x1, y1, r):
    if not in_rect(x, y, x0, y0, x1, y1):
        return False
    if x < x0 + r and y < y0 + r:
        return in_circle(x, y, x0 + r, y0 + r, r)
    if x > x1 - r and y < y0 + r:
        return in_circle(x, y, x1 - r, y0 + r, r)
    if x < x0 + r and y > y1 - r:
        return in_circle(x, y, x0 + r, y1 - r, r)
    if x > x1 - r and y > y1 - r:
        return in_circle(x, y, x1 - r, y1 - r, r)
    return True


def shape_home(x, y):
    roof = in_poly([(0.50, 0.06), (0.04, 0.46), (0.96, 0.46)], x, y)
    body = in_rrect(x, y, 0.18, 0.44, 0.82, 0.94, 0.04)
    door = in_rrect(x, y, 0.42, 0.60, 0.58, 0.94, 0.02)
    return roof or (body and not door)


def shape_chat(x, y):
    bubble = in_rrect(x, y, 0.08, 0.14, 0.92, 0.70, 0.20)
    tail = in_poly([(0.18, 0.62), (0.18, 0.90), (0.42, 0.68)], x, y)
    dot = (in_circle(x, y, 0.30, 0.42, 0.055)
           or in_circle(x, y, 0.50, 0.42, 0.055)
           or in_circle(x, y, 0.70, 0.42, 0.055))
    return (bubble or tail) and not dot


def shape_exercise(x, y):
    doc = in_rrect(x, y, 0.22, 0.08, 0.78, 0.92, 0.06)
    line1 = in_rrect(x, y, 0.34, 0.30, 0.66, 0.37, 0.02)
    line2 = in_rrect(x, y, 0.34, 0.47, 0.66, 0.54, 0.02)
    line3 = in_rrect(x, y, 0.34, 0.64, 0.66, 0.71, 0.02)
    return doc and not (line1 or line2 or line3)


def shape_profile(x, y):
    head = in_circle(x, y, 0.50, 0.30, 0.17)
    body = in_circle(x, y, 0.50, 0.88, 0.34)
    return head or body


def main():
    os.makedirs(OUT, exist_ok=True)
    gray = (181, 165, 150)   # #B5A596 暖米灰（未选中）
    blue = (194, 59, 46)     # #C23B2E 中国红（选中）
    icons = {
        "home": shape_home,
        "chat": shape_chat,
        "exercise": shape_exercise,
        "profile": shape_profile,
    }
    for name, fn in icons.items():
        for state, color in (("normal", gray), ("active", blue)):
            px = render(fn, color)
            png_write(os.path.join(OUT, "tab_%s_%s.png" % (name, state)), px, SIZE, SIZE)
    print("generated:", sorted(os.listdir(OUT)))


if __name__ == "__main__":
    main()
