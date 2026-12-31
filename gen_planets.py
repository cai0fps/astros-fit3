# SPDX-License-Identifier: Apache-2.0
"""gen_planets.py: Generates 7 high-quality 3D ray-shaded procedural planet sprites
(LV_IMG_CF_INDEXED_4BIT, RLE-compressed) for Astros Fit3 (.f3x).

Outputs:
  - planets_data.h  (compact RLE arrays for lua_astro.c)
  - images/*.png    (256x402 watch previews + gallery.png)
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
    fx = x - ix
    fy = y - iy
    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)
    a = hash2d(ix,     iy,     seed)
    b = hash2d(ix + 1, iy,     seed)
    c = hash2d(ix,     iy + 1, seed)
    d = hash2d(ix + 1, iy + 1, seed)
    return a + (b - a) * ux + (c - a) * uy + (a - b - c + d) * ux * uy

def fbm(x, y, octaves=4, seed=0):
    val = np.zeros_like(x, dtype=np.float64)
    amp = 0.5
    freq = 1.0
    for o in range(octaves):
        val += amp * vnoise(x * freq, y * freq, seed + o * 17)
        freq *= 2.05
        amp *= 0.5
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

def shade_lambert(nx, ny, nz, lx=-0.45, ly=-0.35, lz=0.82, ambient=0.14):
    l = math.sqrt(lx*lx + ly*ly + lz*lz)
    dot = nx*(lx/l) + ny*(ly/l) + nz*(lz/l)
    return np.clip(ambient + (1.0 - ambient) * np.maximum(0.0, dot), 0.0, 1.0)

def render_moon(w=112, h=112):
    nx, ny, nz, r2, inside = sphere_coords(w, h, 53.0)
    # Spherical-ish UV
    u = np.arctan2(nx, np.maximum(1e-5, nz)) * 1.6
    v = np.arcsin(np.clip(ny, -1.0, 1.0)) * 1.8
    regolith = fbm(u * 3.0, v * 3.0, 4, seed=11)
    maria = fbm(u * 1.5 + 1.2, v * 1.5 - 0.7, 3, seed=23)
    albedo = 0.58 + 0.34 * regolith
    # Dark lunar maria patches
    albedo = np.where(maria < 0.44, albedo * (0.52 + 0.48 * np.clip(maria / 0.44, 0, 1)), albedo)
    # Add a few crisp craters
    for cx, cy, cr in ((-0.35, -0.25, 0.14), (0.28, 0.18, 0.11), (-0.1, 0.42, 0.12), (0.38, -0.32, 0.09), (0.05, -0.05, 0.08)):
        d = np.hypot(nx - cx, ny - cy)
        rim = np.exp(-((d - cr) / (cr * 0.25)) ** 2) * 0.18
        bowl = np.where(d < cr, -0.16 * (1.0 - (d / cr) ** 2), 0.0)
        albedo += rim + bowl
    # Subtle limb darkening (full moon look; phase mask applied dynamically in C)
    sh = 0.72 + 0.28 * np.power(nz, 0.45)
    c = np.clip(albedo * sh, 0.0, 1.0)
    rgb = np.stack([c * 242, c * 240, c * 232], axis=-1)
    alpha = np.where(inside, 255.0, 0.0)
    return rgb, alpha

def render_sun(w=112, h=112):
    nx, ny, nz, r2, inside = sphere_coords(w, h, 46.0)
    dist = np.sqrt(r2)
    u = nx * 3.8
    v = ny * 3.8
    gran = fbm(u, v, 4, seed=31)
    turb = fbm(u * 2.2 + gran * 1.4, v * 2.2 - gran * 1.4, 3, seed=43)
    # Sunspot
    spot = np.exp(-((nx - 0.22)**2 + (ny + 0.14)**2) / 0.012) * 0.55
    temp = np.clip(0.55 + 0.48 * turb - 0.35 * (1.0 - nz) - spot, 0.0, 1.0)
    r = np.clip(255.0 * (0.65 + 0.35 * temp), 0, 255)
    g = np.clip(255.0 * np.power(temp, 1.15), 0, 255)
    b = np.clip(255.0 * np.power(np.maximum(0.0, temp - 0.35) / 0.65, 2.0), 0, 255)
    rgb = np.stack([r, g, b], axis=-1)
    # Outer corona glow
    corona = np.exp(-np.maximum(0.0, dist - 1.0) * 6.5)
    cr_n = fbm(nx * 2.8, ny * 2.8, 2, seed=55)
    c_val = np.clip(corona * (0.55 + 0.55 * cr_n), 0.0, 1.0)
    c_rgb = np.stack([255.0 * c_val, 155.0 * c_val * c_val, 25.0 * c_val * c_val], axis=-1)
    rgb = np.where(inside[..., None], rgb, c_rgb)
    alpha = np.where(inside, 255.0, np.where(dist < 1.22, 255.0 * (c_val > 0.18), 0.0))
    return rgb, alpha

def render_mars(w=112, h=112):
    nx, ny, nz, r2, inside = sphere_coords(w, h, 53.0)
    u = np.arctan2(nx, np.maximum(1e-5, nz)) * 1.4
    v = np.arcsin(np.clip(ny, -1.0, 1.0)) * 1.6
    n = fbm(u * 2.5, v * 2.5, 4, seed=67)
    dark = fbm(u * 1.4 + 2.0, v * 1.4 + 0.4, 3, seed=71)
    # Base rusty terrain
    r = 165.0 + 75.0 * n
    g = 68.0 + 48.0 * n
    b = 34.0 + 26.0 * n
    # Dark basaltic regions
    mask_d = np.clip((0.46 - dark) * 3.2, 0.0, 0.65)
    r *= (1.0 - mask_d * 0.55)
    g *= (1.0 - mask_d * 0.62)
    b *= (1.0 - mask_d * 0.55)
    # Polar ice cap
    cap = np.clip((-ny - 0.78 + 0.08 * n) * 9.0, 0.0, 1.0)
    r = r * (1 - cap) + 235 * cap
    g = g * (1 - cap) + 225 * cap
    b = b * (1 - cap) + 215 * cap
    sh = shade_lambert(nx, ny, nz, -0.45, -0.32, 0.84, ambient=0.14)
    rgb = np.stack([r, g, b], axis=-1) * sh[..., None]
    alpha = np.where(inside, 255.0, 0.0)
    return rgb, alpha

def render_jupiter(w=112, h=112):
    nx, ny, nz, r2, inside = sphere_coords(w, h, 53.0)
    u = np.arctan2(nx, np.maximum(1e-5, nz))
    v = np.arcsin(np.clip(ny, -1.0, 1.0))
    turb = fbm(u * 2.6, v * 4.5, 3, seed=83) - 0.5
    band = np.sin((v + turb * 0.14) * 15.0) * 0.5 + 0.5
    band2 = np.sin((v + turb * 0.10) * 7.0 + 1.2) * 0.5 + 0.5
    t = 0.62 * band + 0.38 * band2
    r = 158.0 + 82.0 * t
    g = 112.0 + 96.0 * t
    b = 76.0 + 78.0 * t
    # Polar darkening
    pole = np.power(np.clip(1.0 - np.abs(ny) * 0.72, 0.3, 1.0), 0.7)
    r *= pole; g *= pole; b *= pole
    # Great Red Spot
    spot = np.exp(-(((nx - 0.28) / 0.21) ** 2 + ((ny - 0.24) / 0.12) ** 2) * 1.9)
    r = r * (1 - spot) + 210.0 * spot
    g = g * (1 - spot) + 74.0 * spot
    b = b * (1 - spot) + 46.0 * spot
    sh = shade_lambert(nx, ny, nz, -0.42, -0.28, 0.86, ambient=0.18)
    rgb = np.stack([r, g, b], axis=-1) * sh[..., None]
    alpha = np.where(inside, 255.0, 0.0)
    return rgb, alpha

def render_saturn(w=156, h=104):
    cx, cy = w / 2.0, h / 2.0
    sr = 36.0
    nx, ny, nz, r2, inside = sphere_coords(w, h, sr, cx, cy)
    # Tilted ring plane (~20 deg tilt, flattened ellipse)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    dx = xx + 0.5 - cx
    dy = yy + 0.5 - cy
    ang = math.radians(-16.0)
    rx = dx * math.cos(ang) - dy * math.sin(ang)
    ry = (dx * math.sin(ang) + dy * math.cos(ang)) * 3.4
    rd = np.hypot(rx, ry) / sr
    ring_band = (rd >= 1.28) & (rd <= 2.15)
    # Cassini division
    cassini = (rd >= 1.76) & (rd <= 1.85)
    ring_mask = ring_band & (~cassini)
    # Ring texture
    rt = 0.65 + 0.35 * np.sin(rd * 38.0)
    # Shadow of planet cast on back-right of rings
    in_shadow = (ry < 0) & (rx > 0) & (np.abs(ry * 0.28) < sr * 0.92) & (rd < 2.0)
    rsh = np.where(in_shadow, 0.32, 1.0)
    ring_rgb = np.stack([224 * rt * rsh, 200 * rt * rsh, 152 * rt * rsh], axis=-1)

    # Sphere bands
    v = np.arcsin(np.clip(ny, -1.0, 1.0))
    bt = 0.5 + 0.5 * np.sin(v * 11.0)
    sph_r = 192.0 + 48.0 * bt
    sph_g = 170.0 + 52.0 * bt
    sph_b = 118.0 + 40.0 * bt
    sh = shade_lambert(nx, ny, nz, -0.42, -0.30, 0.85, ambient=0.20)
    sph_rgb = np.stack([sph_r, sph_g, sph_b], axis=-1) * sh[..., None]

    # Compose back ring -> sphere -> front ring
    front_ring = ring_mask & (ry > 0)
    back_ring = ring_mask & (ry <= 0)
    rgb = np.zeros((h, w, 3), dtype=np.float64)
    rgb = np.where(back_ring[..., None], ring_rgb, rgb)
    rgb = np.where(inside[..., None], sph_rgb, rgb)
    rgb = np.where(front_ring[..., None], ring_rgb, rgb)
    alpha = np.where(inside | ring_mask, 255.0, 0.0)
    return rgb, alpha

def render_earth(w=112, h=112):
    nx, ny, nz, r2, inside = sphere_coords(w, h, 53.0)
    u = np.arctan2(nx, np.maximum(1e-5, nz)) * 1.4
    v = np.arcsin(np.clip(ny, -1.0, 1.0)) * 1.6
    cont = fbm(u * 1.9 + 0.6, v * 1.9 - 0.3, 4, seed=101)
    clouds = fbm(u * 2.8 - 1.1, v * 2.8 + 0.9, 3, seed=113)
    # Ocean base
    depth = np.clip(cont * 2.0, 0.0, 1.0)
    r = 12.0 + 20.0 * depth
    g = 52.0 + 68.0 * depth
    b = 135.0 + 95.0 * depth
    # Land
    land = cont > 0.51
    desert = fbm(u * 3.0, v * 3.0, 2, seed=127)
    lr = np.where(desert > 0.58, 178.0, 48.0)
    lg = np.where(desert > 0.58, 154.0, 138.0)
    lb = np.where(desert > 0.58, 92.0,  58.0)
    r = np.where(land, lr, r)
    g = np.where(land, lg, g)
    b = np.where(land, lb, b)
    # Polar ice caps
    ice = np.abs(ny) > (0.80 - 0.08 * cont)
    r = np.where(ice, 232.0, r)
    g = np.where(ice, 240.0, g)
    b = np.where(ice, 248.0, b)
    # Clouds
    cl = np.clip((clouds - 0.56) * 3.8, 0.0, 0.85)
    r = r * (1 - cl) + 245.0 * cl
    g = g * (1 - cl) + 248.0 * cl
    b = b * (1 - cl) + 252.0 * cl
    sh = shade_lambert(nx, ny, nz, -0.45, -0.30, 0.84, ambient=0.14)
    # Subtle blue atmosphere rim
    rim = np.power(1.0 - nz, 3.0) * 0.45
    rgb = np.stack([r * sh + 40 * rim, g * sh + 125 * rim, b * sh + 240 * rim], axis=-1)
    alpha = np.where(inside, 255.0, 0.0)
    return rgb, alpha

def render_neptune(w=112, h=112):
    nx, ny, nz, r2, inside = sphere_coords(w, h, 53.0)
    u = np.arctan2(nx, np.maximum(1e-5, nz))
    v = np.arcsin(np.clip(ny, -1.0, 1.0))
    turb = fbm(u * 2.2, v * 3.8, 3, seed=131) - 0.5
    band = np.sin((v + turb * 0.12) * 12.0) * 0.5 + 0.5
    r = 22.0 + 38.0 * band
    g = 62.0 + 96.0 * band
    b = 175.0 + 75.0 * band
    # Great Dark Spot
    spot = np.exp(-(((nx + 0.22) / 0.20) ** 2 + ((ny - 0.16) / 0.11) ** 2) * 2.2)
    r *= (1.0 - 0.55 * spot)
    g *= (1.0 - 0.55 * spot)
    b *= (1.0 - 0.35 * spot)
    # Bright methane streak
    streak = np.exp(-((ny + 0.26 + turb * 0.06) / 0.04) ** 2) * 0.45
    r += 160 * streak; g += 210 * streak; b += 255 * streak
    sh = shade_lambert(nx, ny, nz, -0.45, -0.32, 0.84, ambient=0.18)
    rgb = np.stack([r, g, b], axis=-1) * sh[..., None]
    alpha = np.where(inside, 255.0, 0.0)
    return rgb, alpha

def quantize_i4(rgb, alpha, seed=1):
    """Quantize to 15 solid colors (+ index 0 transparent) with light ordered dithering."""
    h, w, _ = rgb.shape
    solid = alpha >= 128
    rgb_c = np.clip(rgb, 0.0, 255.0)
    # Light Bayer dithering for smooth spherical gradients
    bmat = np.tile(BAYER4, (h // 4 + 1, w // 4 + 1))[:h, :w]
    dithered = np.clip(rgb_c + bmat[..., None] * 18.0, 0.0, 255.0)

    pts = rgb_c[solid].reshape(-1, 3)
    k = 15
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
    for i, c in enumerate(cent, 1):
        r, g, b = (int(round(np.clip(v, 0, 255))) for v in c)
        pal[4*i:4*i+4] = bytes((b, g, r, 255))

    idx = np.zeros((h, w), dtype=np.uint8)
    dpts = dithered[solid].reshape(-1, 3)
    idx[solid] = (np.argmin(((dpts[:, None, :] - cent[None]) ** 2).sum(axis=2), axis=1) + 1).astype(np.uint8)

    stride = (w + 1) // 2
    body = bytearray(h * stride)
    for y in range(h):
        for x in range(w):
            v = int(idx[y, x])
            if (x & 1) == 0:
                body[y * stride + (x >> 1)] |= (v << 4)
            else:
                body[y * stride + (x >> 1)] |= v

    # Also build preview RGBA image using quantized palette
    prev = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = prev.load()
    for y in range(h):
        for x in range(w):
            k_i = int(idx[y, x])
            if k_i > 0:
                bb, gg, rr, aa = pal[4*k_i:4*k_i+4]
                px[x, y] = (rr, gg, bb, aa)
    return bytes(pal) + bytes(body), prev

def rle_encode(raw: bytes) -> bytes:
    """Simple PackBits-style RLE:
       token < 128 : literal run of (token + 1) bytes
       token >= 128: repeat next byte ((token - 128) + 2) times (2..129)
    """
    out = bytearray()
    n = len(raw)
    i = 0
    while i < n:
        # Check for repeat run >= 3
        run = 1
        while i + run < n and raw[i + run] == raw[i] and run < 129:
            run += 1
        if run >= 3:
            out.append(128 + (run - 2))
            out.append(raw[i])
            i += run
        else:
            start = i
            while i < n and (i - start) < 128:
                # stop if a run of >= 3 starts here
                r = 1
                while i + r < n and raw[i + r] == raw[i] and r < 3:
                    r += 1
                if r >= 3:
                    break
                i += 1
            lit_len = i - start
            out.append(lit_len - 1)
            out.extend(raw[start:i])
    return bytes(out)

def rle_decode_check(enc: bytes, expected_len: int) -> bytes:
    out = bytearray()
    i = 0
    while i < len(enc):
        t = enc[i]; i += 1
        if t < 128:
            cnt = t + 1
            out.extend(enc[i:i+cnt]); i += cnt
        else:
            cnt = (t - 128) + 2
            val = enc[i]; i += 1
            out.extend([val] * cnt)
    assert len(out) == expected_len, f"RLE mismatch: {len(out)} != {expected_len}"
    return bytes(out)

PLANETS = [
    ("lua",     render_moon,    112, 112),
    ("sol",     render_sun,     112, 112),
    ("marte",   render_mars,    112, 112),
    ("jupiter", render_jupiter, 112, 112),
    ("saturno", render_saturn,  156, 104),
    ("terra",   render_earth,   112, 112),
    ("netuno",  render_neptune, 112, 112),
]

def main():
    try:
        f_small = ImageFont.truetype("C:/Windows/Fonts/arial.ttf", 21)
        f_time  = ImageFont.truetype("C:/Windows/Fonts/arialbd.ttf", 40)
    except Exception:
        f_small = ImageFont.load_default()
        f_time  = ImageFont.load_default()

    sx = [20, 234, 30, 222, 16, 238, 42, 214, 24, 230, 60, 198]
    sy = [62, 68, 128, 118, 210, 218, 270, 278, 92, 164, 54, 58]

    header = [
        "/* SPDX-License-Identifier: Apache-2.0 */",
        "/* Generated by gen_planets.py — 3D ray-shaded LV_IMG_CF_INDEXED_4BIT RLE sprites */",
        "#ifndef PLANETS_DATA_H",
        "#define PLANETS_DATA_H",
        ""
    ]

    total_rle = 0
    total_raw = 0
    previews = []

    for idx, (slug, fn, w, h) in enumerate(PLANETS):
        rgb, alpha = fn(w, h)
        raw, prev_rgba = quantize_i4(rgb, alpha, seed=idx + 1)
        enc = rle_encode(raw)
        dec = rle_decode_check(enc, len(raw))
        assert dec == raw
        total_raw += len(raw)
        total_rle += len(enc)
        print(f"{slug:8s}: {w}x{h} raw={len(raw):5d} B -> rle={len(enc):5d} B ({100*len(enc)/len(raw):.1f}%)")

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
        im.paste(prev_rgba, (128 - w // 2, 180 - h // 2), prev_rgba)
        if slug == "lua":
            # Preview real waxing/waning shadow (2026-12-30 ~ 60% waning gibbous -> shade right side)
            for yy in range(h):
                yc = yy - h // 2
                r2 = 53*53 - yc*yc
                if r2 <= 0: continue
                hw = int(math.isqrt(r2))
                term = int(hw * 0.14)
                d.line([(128 + term, 180 + yc), (128 + hw + 1, 180 + yc)], fill=(20, 22, 28))
        d.text((128, 350), "21:45", fill=(255, 255, 255), font=f_time, anchor="mm")
        im.save(os.path.join(IMG_DIR, f"{slug}.png"))
        previews.append(im)

    # Struct table
    header.append("typedef struct { u16 w, h, raw_len, rle_len; const u8 *rle; } PlanetAsset;")
    header.append("static const PlanetAsset PLANETS[7] = {")
    for slug, _, w, h in PLANETS:
        raw_len = 64 + h * ((w + 1) // 2)
        header.append(f"    {{ {w}, {h}, {raw_len}, sizeof(p_{slug}_rle), p_{slug}_rle }},")
    header.append("};")
    header.append("")
    header.append("#endif")

    hp = os.path.join(OUT_DIR, "planets_data.h")
    with open(hp, "w", encoding="utf-8") as f:
        f.write("\n".join(header) + "\n")
    print(f"TOTAL raw={total_raw} B -> RLE={total_rle} B (wrote {hp})")

    # Gallery strip
    gap = 12
    gw = len(previews) * 256 + (len(previews) - 1) * gap + 24
    gal = Image.new("RGB", (gw, 426), (10, 12, 16))
    for i, im in enumerate(previews):
        gal.paste(im, (12 + i * (256 + gap), 12))
    gal.save(os.path.join(IMG_DIR, "gallery.png"))
    print("saved gallery.png")

if __name__ == "__main__":
    main()
