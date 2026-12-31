# SPDX-License-Identifier: Apache-2.0
"""gen_planets.py v2: Generates 7 RLE-compressed 3D ray-shaded sprites (96x96, Saturn 120x80)
designed to be 2x upscaled on the watch into HUGE 192x192 / 240x160 crisp AMOLED images!
Earth features South America & Brazil prominently centered on the front hemisphere.
Moon reserves palette index 1 = dark shadow color (18, 20, 26) for bug-free per-pixel phase masking.
"""
import os, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT_DIR = r"C:\Users\caiok\.gemini\antigravity\scratch\fit3-lua-astro"
IMG_DIR = os.path.join(OUT_DIR, "images")
os.makedirs(IMG_DIR, exist_ok=True)

BAYER4 = (np.array([
    [0,  8,  2, 10],
    [12, 4, 14,  6],
    [3, 11,  1,  9],
    [15, 7, 13,  5]
], dtype=float) / 16.0) - 0.5

def hash2d(ix, iy, seed=0):
    n = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    n = n ^ (n >> 16)
    return n.astype(np.float64) / 4294967295.0

def vnoise(x, y, seed=0):
    ix = np.floor(x).astype(np.int64)
    iy = np.floor(y).astype(np.int64)
    fx = x - ix; fy = y - iy
    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)
    a = hash2d(ix, iy, seed)
    b = hash2d(ix + 1, iy, seed)
    c = hash2d(ix, iy + 1, seed)
    d = hash2d(ix + 1, iy + 1, seed)
    return a + (b - a) * ux + (c - a) * uy + (a - b - c + d) * ux * uy

def fbm(x, y, octaves=4, seed=0):
    val = np.zeros_like(x, dtype=np.float64)
    amp = 0.5; freq = 1.0
    for o in range(octaves):
        val += amp * vnoise(x * freq, y * freq, seed + o * 17)
        freq *= 2.05; amp *= 0.5
    return val

def sphere_coords(w, h, r, cx=None, cy=None):
    if cx is None: cx = w / 2.0
    if cy is None: cy = h / 2.0
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    nx = (xx + 0.5 - cx) / r
    ny = (yy + 0.5 - cy) / r
    r2 = nx * nx + ny * ny
    inside = r2 <= 1.0
    nz = np.sqrt(np.maximum(0.0, 1.0 - r2))
    return nx, ny, nz, r2, inside

def shade_lambert(nx, ny, nz, lx=-0.42, ly=-0.30, lz=0.86, ambient=0.18):
    l = math.sqrt(lx*lx + ly*ly + lz*lz)
    dot = nx*(lx/l) + ny*(ly/l) + nz*(lz/l)
    return np.clip(ambient + (1.0 - ambient) * np.maximum(0.0, dot), 0.0, 1.0)

def poly_mask(lon, lat, pts):
    """Point-in-polygon mask on (lon, lat) arrays."""
    inside = np.zeros(lon.shape, dtype=bool)
    n = len(pts)
    j = n - 1
    for i in range(n):
        xi, yi = pts[i]
        xj, yj = pts[j]
        cond = ((yi > lat) != (yj > lat)) & (lon < (xj - xi) * (lat - yi) / ((yj - yi) + 1e-12) + xi)
        inside ^= cond
        j = i
    return inside

def render_moon(w=96, h=96):
    nx, ny, nz, r2, inside = sphere_coords(w, h, 45.0)
    u = np.arctan2(nx, np.maximum(1e-5, nz)) * 1.6
    v = np.arcsin(np.clip(ny, -1.0, 1.0)) * 1.8
    regolith = fbm(u * 3.0, v * 3.0, 4, seed=11)
    maria = fbm(u * 1.5 + 1.2, v * 1.5 - 0.7, 3, seed=23)
    albedo = 0.60 + 0.34 * regolith
    albedo = np.where(maria < 0.44, albedo * (0.50 + 0.50 * np.clip(maria / 0.44, 0, 1)), albedo)
    for cx, cy, cr in ((-0.34, -0.24, 0.15), (0.28, 0.18, 0.12), (-0.10, 0.42, 0.12), (0.36, -0.32, 0.09)):
        d = np.hypot(nx - cx, ny - cy)
        rim = np.exp(-((d - cr) / (cr * 0.25)) ** 2) * 0.20
        bowl = np.where(d < cr, -0.18 * (1.0 - (d / cr) ** 2), 0.0)
        albedo += rim + bowl
    sh = 0.74 + 0.26 * np.power(nz, 0.45)
    c = np.clip(albedo * sh, 0.0, 1.0)
    rgb = np.stack([c * 244, c * 242, c * 234], axis=-1)
    alpha = np.where(inside, 255.0, 0.0)
    return rgb, alpha

def render_sun(w=96, h=96):
    nx, ny, nz, r2, inside = sphere_coords(w, h, 39.0)
    dist = np.sqrt(r2)
    gran = fbm(nx * 3.8, ny * 3.8, 4, seed=31)
    turb = fbm(nx * 7.8 + gran * 1.4, ny * 7.8 - gran * 1.4, 3, seed=43)
    spot = np.exp(-((nx - 0.22)**2 + (ny + 0.14)**2) / 0.013) * 0.55
    temp = np.clip(0.55 + 0.48 * turb - 0.34 * (1.0 - nz) - spot, 0.0, 1.0)
    r = np.clip(255.0 * (0.68 + 0.32 * temp), 0, 255)
    g = np.clip(255.0 * np.power(temp, 1.15), 0, 255)
    b = np.clip(255.0 * np.power(np.maximum(0.0, temp - 0.35) / 0.65, 2.0), 0, 255)
    rgb = np.stack([r, g, b], axis=-1)
    corona = np.exp(-np.maximum(0.0, dist - 1.0) * 6.0)
    cr_n = fbm(nx * 2.8, ny * 2.8, 2, seed=55)
    c_val = np.clip(corona * (0.58 + 0.55 * cr_n), 0.0, 1.0)
    c_rgb = np.stack([255.0 * c_val, 155.0 * c_val * c_val, 25.0 * c_val * c_val], axis=-1)
    rgb = np.where(inside[..., None], rgb, c_rgb)
    alpha = np.where(inside, 255.0, np.where(dist < 1.22, 255.0 * (c_val > 0.18), 0.0))
    return rgb, alpha

def render_mars(w=96, h=96):
    nx, ny, nz, r2, inside = sphere_coords(w, h, 45.0)
    u = np.arctan2(nx, np.maximum(1e-5, nz)) * 1.4
    v = np.arcsin(np.clip(ny, -1.0, 1.0)) * 1.6
    n = fbm(u * 2.5, v * 2.5, 4, seed=67)
    dark = fbm(u * 1.4 + 2.0, v * 1.4 + 0.4, 3, seed=71)
    r = 168.0 + 76.0 * n
    g = 68.0 + 48.0 * n
    b = 34.0 + 26.0 * n
    mask_d = np.clip((0.46 - dark) * 3.2, 0.0, 0.65)
    r *= (1.0 - mask_d * 0.55); g *= (1.0 - mask_d * 0.62); b *= (1.0 - mask_d * 0.55)
    cap = np.clip((-ny - 0.78 + 0.08 * n) * 9.0, 0.0, 1.0)
    r = r * (1 - cap) + 235 * cap; g = g * (1 - cap) + 225 * cap; b = b * (1 - cap) + 215 * cap
    sh = shade_lambert(nx, ny, nz, -0.45, -0.32, 0.84, ambient=0.16)
    rgb = np.stack([r, g, b], axis=-1) * sh[..., None]
    alpha = np.where(inside, 255.0, 0.0)
    return rgb, alpha

def render_jupiter(w=96, h=96):
    nx, ny, nz, r2, inside = sphere_coords(w, h, 45.0)
    u = np.arctan2(nx, np.maximum(1e-5, nz))
    v = np.arcsin(np.clip(ny, -1.0, 1.0))
    turb = fbm(u * 2.6, v * 4.5, 3, seed=83) - 0.5
    band = np.sin((v + turb * 0.14) * 15.0) * 0.5 + 0.5
    band2 = np.sin((v + turb * 0.10) * 7.0 + 1.2) * 0.5 + 0.5
    t = 0.62 * band + 0.38 * band2
    r = 160.0 + 82.0 * t; g = 114.0 + 96.0 * t; b = 78.0 + 78.0 * t
    pole = np.power(np.clip(1.0 - np.abs(ny) * 0.72, 0.3, 1.0), 0.7)
    r *= pole; g *= pole; b *= pole
    spot = np.exp(-(((nx - 0.28) / 0.22) ** 2 + ((ny - 0.24) / 0.13) ** 2) * 1.8)
    r = r * (1 - spot) + 214.0 * spot; g = g * (1 - spot) + 74.0 * spot; b = b * (1 - spot) + 44.0 * spot
    sh = shade_lambert(nx, ny, nz, -0.42, -0.28, 0.86, ambient=0.20)
    rgb = np.stack([r, g, b], axis=-1) * sh[..., None]
    alpha = np.where(inside, 255.0, 0.0)
    return rgb, alpha

def render_saturn(w=120, h=80):
    cx, cy = w / 2.0, h / 2.0
    sr = 28.0
    nx, ny, nz, r2, inside = sphere_coords(w, h, sr, cx, cy)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    dx = xx + 0.5 - cx; dy = yy + 0.5 - cy
    ang = math.radians(-16.0)
    rx = dx * math.cos(ang) - dy * math.sin(ang)
    ry = (dx * math.sin(ang) + dy * math.cos(ang)) * 3.3
    rd = np.hypot(rx, ry) / sr
    ring_band = (rd >= 1.26) & (rd <= 2.12)
    cassini = (rd >= 1.75) & (rd <= 1.84)
    ring_mask = ring_band & (~cassini)
    rt = 0.65 + 0.35 * np.sin(rd * 38.0)
    in_shadow = (ry < 0) & (rx > 0) & (np.abs(ry * 0.28) < sr * 0.92) & (rd < 2.0)
    rsh = np.where(in_shadow, 0.32, 1.0)
    ring_rgb = np.stack([228 * rt * rsh, 204 * rt * rsh, 154 * rt * rsh], axis=-1)

    v = np.arcsin(np.clip(ny, -1.0, 1.0))
    bt = 0.5 + 0.5 * np.sin(v * 11.0)
    sph_r = 196.0 + 46.0 * bt; sph_g = 172.0 + 50.0 * bt; sph_b = 120.0 + 40.0 * bt
    sh = shade_lambert(nx, ny, nz, -0.42, -0.30, 0.85, ambient=0.22)
    sph_rgb = np.stack([sph_r, sph_g, sph_b], axis=-1) * sh[..., None]

    front_ring = ring_mask & (ry > 0)
    back_ring = ring_mask & (ry <= 0)
    rgb = np.zeros((h, w, 3), dtype=np.float64)
    rgb = np.where(back_ring[..., None], ring_rgb, rgb)
    rgb = np.where(inside[..., None], sph_rgb, rgb)
    rgb = np.where(front_ring[..., None], ring_rgb, rgb)
    alpha = np.where(inside | ring_mask, 255.0, 0.0)
    return rgb, alpha

def render_earth_brazil(w=96, h=96):
    """Earth centered right on South America / Brazil (-52 deg lon, -14 deg lat)."""
    nx, ny, nz, r2, inside = sphere_coords(w, h, 45.0)
    # Approximate lat/lon centered at (-52, -14)
    lat = -np.degrees(np.arcsin(np.clip(ny, -1.0, 1.0))) - 14.0
    lon = np.degrees(np.arctan2(nx, np.maximum(1e-5, nz))) - 52.0

    # Deep ocean base
    oc_n = fbm(nx * 2.5, ny * 2.5, 3, seed=99)
    r = 10.0 + 16.0 * oc_n
    g = 54.0 + 42.0 * oc_n
    b = 148.0 + 68.0 * oc_n

    # South America outline (lon, lat)
    sa_pts = [
        (-78, 9), (-72, 11), (-62, 10), (-51, 3), (-44, -2), (-35, -6),
        (-34, -8), (-38, -14), (-39, -20), (-41, -23), (-48, -26),
        (-50, -30), (-53, -34), (-58, -38), (-64, -42), (-66, -47),
        (-68, -54), (-73, -53), (-74, -45), (-72, -35), (-71, -24),
        (-71, -18), (-76, -13), (-81, -5), (-79, 2),
    ]
    # Brazil highlight polygon (distinctive shape!)
    br_pts = [
        (-70, 2), (-60, 4), (-51, 3), (-44, -2), (-35, -6),
        (-34, -8), (-38, -14), (-39, -20), (-41, -23), (-48, -26),
        (-50, -30), (-53, -33), (-57, -30), (-58, -22), (-60, -16),
        (-66, -10), (-72, -9), (-73, -4), (-70, 0),
    ]
    # Central America / Caribbean hint at top-left
    ca_pts = [(-95, 22), (-84, 16), (-77, 10), (-80, 7), (-88, 12), (-96, 17)]
    # Africa tiny edge at far right
    af_pts = [(-17, 15), (-5, 20), (5, 10), (10, -5), (14, -20), (5, -24), (-5, -5), (-13, 6)]

    sa = poly_mask(lon, lat, sa_pts)
    br = poly_mask(lon, lat, br_pts)
    ca = poly_mask(lon, lat, ca_pts)
    af = poly_mask(lon, lat, af_pts)

    tex = fbm(nx * 4.0 + 1.0, ny * 4.0 - 0.5, 3, seed=107)

    # Other land (Andes/Argentina/Peru/CA/Africa)
    r = np.where(sa | ca | af, 128.0 + 38.0 * tex, r)
    g = np.where(sa | ca | af, 118.0 + 34.0 * tex, g)
    b = np.where(sa | ca | af, 72.0 + 24.0 * tex, b)

    # Andes spine in warm brown-gray
    andes = sa & (lon < -68) & (lat < 5) & (lat > -45)
    r = np.where(andes, 138.0 + 26.0 * tex, r)
    g = np.where(andes, 114.0 + 22.0 * tex, g)
    b = np.where(andes, 88.0 + 18.0 * tex, b)

    # BRAZIL prominently in lush emerald green (Amazon) + golden-green cerrado/northeast!
    br_amazon = br & (lat > -12) & (lon < -47)
    br_ne = br & (lon > -44) & (lat > -15)
    r = np.where(br, 44.0 + 28.0 * tex, r)
    g = np.where(br, 156.0 + 46.0 * tex, g)
    b = np.where(br, 48.0 + 20.0 * tex, b)
    # Amazon slightly deeper vibrant green
    r = np.where(br_amazon, 28.0 + 22.0 * tex, r)
    g = np.where(br_amazon, 174.0 + 42.0 * tex, g)
    b = np.where(br_amazon, 46.0 + 18.0 * tex, b)
    # Northeast slightly sunnier gold-green
    r = np.where(br_ne, 98.0 + 36.0 * tex, r)
    g = np.where(br_ne, 172.0 + 36.0 * tex, g)
    b = np.where(br_ne, 52.0 + 20.0 * tex, b)

    # Antarctica white cap at very bottom
    ice = ny > 0.84
    r = np.where(ice, 232.0, r)
    g = np.where(ice, 238.0, g)
    b = np.where(ice, 248.0, b)

    # Very light wispy clouds kept mostly off central Brazil
    clouds = fbm(nx * 3.2 - 0.8, ny * 3.6 + 0.6, 3, seed=119)
    dist_br = np.hypot((lon + 49) / 22.0, (lat + 14) / 20.0)
    cl_mask = np.clip((clouds - 0.60) * 3.2, 0.0, 0.72) * np.clip(dist_br - 0.4, 0.0, 1.0)
    r = r * (1 - cl_mask) + 245.0 * cl_mask
    g = g * (1 - cl_mask) + 248.0 * cl_mask
    b = b * (1 - cl_mask) + 252.0 * cl_mask

    # Crisp lighting + blue atmosphere rim
    sh = shade_lambert(nx, ny, nz, -0.35, -0.25, 0.90, ambient=0.22)
    rim = np.power(1.0 - nz, 3.2) * 0.50
    rgb = np.stack([r * sh + 36 * rim, g * sh + 130 * rim, b * sh + 245 * rim], axis=-1)
    alpha = np.where(inside, 255.0, 0.0)
    return rgb, alpha

def render_neptune(w=96, h=96):
    nx, ny, nz, r2, inside = sphere_coords(w, h, 45.0)
    u = np.arctan2(nx, np.maximum(1e-5, nz))
    v = np.arcsin(np.clip(ny, -1.0, 1.0))
    turb = fbm(u * 2.2, v * 3.8, 3, seed=131) - 0.5
    band = np.sin((v + turb * 0.12) * 12.0) * 0.5 + 0.5
    r = 22.0 + 38.0 * band; g = 62.0 + 96.0 * band; b = 175.0 + 75.0 * band
    spot = np.exp(-(((nx + 0.22) / 0.20) ** 2 + ((ny - 0.16) / 0.11) ** 2) * 2.2)
    r *= (1.0 - 0.55 * spot); g *= (1.0 - 0.55 * spot); b *= (1.0 - 0.35 * spot)
    streak = np.exp(-((ny + 0.26 + turb * 0.06) / 0.04) ** 2) * 0.45
    r += 160 * streak; g += 210 * streak; b += 255 * streak
    sh = shade_lambert(nx, ny, nz, -0.45, -0.32, 0.84, ambient=0.20)
    rgb = np.stack([r, g, b], axis=-1) * sh[..., None]
    alpha = np.where(inside, 255.0, 0.0)
    return rgb, alpha

def quantize_i4(rgb, alpha, seed=1, reserve_shadow=False):
    h, w, _ = rgb.shape
    solid = alpha >= 128
    rgb_c = np.clip(rgb, 0.0, 255.0)
    bmat = np.tile(BAYER4, (h // 4 + 1, w // 4 + 1))[:h, :w]
    dithered = np.clip(rgb_c + bmat[..., None] * 16.0, 0.0, 255.0)

    k = 14 if reserve_shadow else 15
    start_idx = 2 if reserve_shadow else 1

    pts = rgb_c[solid].reshape(-1, 3)
    rng = np.random.default_rng(seed)
    cent = [pts[rng.integers(len(pts))]]
    for _ in range(k - 1):
        d = np.min([((pts - c) ** 2).sum(axis=1) for c in cent], axis=0)
        cent.append(pts[np.argmax(d)])
    cent = np.array(cent, dtype=np.float64)
    for _ in range(28):
        lab = np.argmin(((pts[:, None, :] - cent[None]) ** 2).sum(axis=2), axis=1)
        for i in range(k):
            if (lab == i).any():
                cent[i] = pts[lab == i].mean(axis=0)

    pal = bytearray(4 * 16) # index 0 = transparent (0,0,0,0)
    if reserve_shadow:
        # index 1 = smooth dark lunar night side (B=28, G=22, R=18, A=255)
        pal[4:8] = bytes((28, 22, 18, 255))
    for i, c in enumerate(cent, start_idx):
        r, g, b = (int(round(np.clip(v, 0, 255))) for v in c)
        pal[4*i:4*i+4] = bytes((b, g, r, 255))

    idx = np.zeros((h, w), dtype=np.uint8)
    dpts = dithered[solid].reshape(-1, 3)
    idx[solid] = (np.argmin(((dpts[:, None, :] - cent[None]) ** 2).sum(axis=2), axis=1) + start_idx).astype(np.uint8)

    stride = (w + 1) // 2
    body = bytearray(h * stride)
    for y in range(h):
        for x in range(w):
            v = int(idx[y, x])
            if (x & 1) == 0:
                body[y * stride + (x >> 1)] |= (v << 4)
            else:
                body[y * stride + (x >> 1)] |= v

    # Preview RGBA upscaled 2x (matching watch!)
    prev = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = prev.load()
    for y in range(h):
        for x in range(w):
            ki = int(idx[y, x])
            if ki > 0:
                bb, gg, rr, aa = pal[4*ki:4*ki+4]
                px[x, y] = (rr, gg, bb, aa)
    prev2x = prev.resize((w * 2, h * 2), Image.NEAREST)
    return bytes(pal) + bytes(body), prev2x

def rle_encode(raw: bytes) -> bytes:
    out = bytearray(); n = len(raw); i = 0
    while i < n:
        run = 1
        while i + run < n and raw[i + run] == raw[i] and run < 129:
            run += 1
        if run >= 3:
            out.append(128 + (run - 2)); out.append(raw[i]); i += run
        else:
            start = i
            while i < n and (i - start) < 128:
                r = 1
                while i + r < n and raw[i + r] == raw[i] and r < 3:
                    r += 1
                if r >= 3: break
                i += 1
            out.append(i - start - 1); out.extend(raw[start:i])
    return bytes(out)

def rle_decode_check(enc: bytes, expected_len: int) -> bytes:
    out = bytearray(); i = 0
    while i < len(enc):
        t = enc[i]; i += 1
        if t < 128:
            cnt = t + 1; out.extend(enc[i:i+cnt]); i += cnt
        else:
            cnt = (t - 128) + 2; val = enc[i]; i += 1; out.extend([val] * cnt)
    assert len(out) == expected_len
    return bytes(out)

PLANETS = [
    ("lua",     render_moon,         96,  96, True),
    ("sol",     render_sun,          96,  96, False),
    ("marte",   render_mars,         96,  96, False),
    ("jupiter", render_jupiter,      96,  96, False),
    ("saturno", render_saturn,      120,  80, False),
    ("terra",   render_earth_brazil, 96,  96, False),
    ("netuno",  render_neptune,      96,  96, False),
]

def main():
    try:
        f_small = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 21)
        f_time  = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 40)
    except Exception:
        f_small = ImageFont.load_default(); f_time = ImageFont.load_default()

    sx = [20, 234, 30, 222, 16, 238, 42, 214, 24, 230, 60, 198]
    sy = [62, 68, 128, 118, 210, 218, 270, 278, 92, 164, 54, 58]

    header = [
        "/* SPDX-License-Identifier: Apache-2.0 */",
        "/* Generated by gen_planets.py v2 — 96x96 (Saturn 120x80) RLE sprites, 2x upscaled on watch */",
        "#ifndef PLANETS_DATA_H",
        "#define PLANETS_DATA_H",
        ""
    ]

    total_rle = 0
    previews = []

    for idx, (slug, fn, w, h, res_sh) in enumerate(PLANETS):
        rgb, alpha = fn(w, h)
        raw, prev2x = quantize_i4(rgb, alpha, seed=idx + 1, reserve_shadow=res_sh)
        enc = rle_encode(raw)
        assert rle_decode_check(enc, len(raw)) == raw
        total_rle += len(enc)
        print(f"{slug:8s}: {w}x{h} -> 2x {w*2}x{h*2}  raw={len(raw):5d} B  rle={len(enc):5d} B")

        header.append(f"static const u8 p_{slug}_rle[{len(enc)}] = {{")
        for i in range(0, len(enc), 16):
            header.append("    " + ", ".join(f"0x{b:02x}" for b in enc[i:i+16]) + ",")
        header.append("};")
        header.append("")

        # Compose 256x402 watch preview
        im = Image.new("RGB", (256, 402), (0, 0, 0))
        d = ImageDraw.Draw(im)
        for i in range(12):
            sz = 2 if (i & 1) else 3
            col = (92, 207, 255) if (i % 3 == 0) else (108, 108, 108)
            d.rounded_rectangle([sx[i], sy[i], sx[i]+sz, sy[i]+sz], radius=1, fill=col)
        d.text((128, 30), "30/12/2026", fill=(92, 207, 255), font=f_small, anchor="mm")

        if slug == "lua":
            # Preview exact waning gibbous phase (2026-12-30 ~ 60% waning, right side dark)
            ppx = prev2x.load()
            pw, ph = prev2x.size
            for yy in range(ph):
                yc = yy - ph // 2
                r2 = 90*90 - yc*yc
                if r2 <= 0: continue
                hw = int(math.isqrt(r2))
                term = int(hw * 0.14)
                for xx in range(pw // 2 - term, pw // 2 + hw + 1):
                    if 0 <= xx < pw and ppx[xx, yy][3] > 0:
                        ppx[xx, yy] = (18, 22, 28, 255)

        im.paste(prev2x, (128 - w, 184 - h), prev2x)
        d.text((128, 352), "21:58", fill=(255, 255, 255), font=f_time, anchor="mm")
        im.save(os.path.join(IMG_DIR, f"{slug}.png"))
        previews.append(im)

    header.append("typedef struct { u16 w, h, raw_len, rle_len; const u8 *rle; } PlanetAsset;")
    header.append("static const PlanetAsset PLANETS[7] = {")
    for slug, _, w, h, _ in PLANETS:
        raw_len = 64 + h * ((w + 1) // 2)
        header.append(f"    {{ {w}, {h}, {raw_len}, sizeof(p_{slug}_rle), p_{slug}_rle }},")
    header.append("};")
    header.append("")
    header.append("#endif")

    hp = os.path.join(OUT_DIR, "planets_data.h")
    with open(hp, "w", encoding="utf-8") as f:
        f.write("\n".join(header) + "\n")
    print(f"TOTAL RLE = {total_rle} B")

    gap = 12
    gw = len(previews) * 256 + (len(previews) - 1) * gap + 24
    gal = Image.new("RGB", (gw, 426), (10, 12, 16))
    for i, im in enumerate(previews):
        gal.paste(im, (12 + i * (256 + gap), 12))
    gal.save(os.path.join(IMG_DIR, "gallery.png"))
    print("saved gallery.png")

if __name__ == "__main__":
    main()
