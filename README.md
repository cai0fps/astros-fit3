# Astros Fit3 (`.f3x`)

**English** | [Português (Brasil)](README.pt-BR.md)

Minimalist AMOLED **real-time Moon phase & Solar System 3D viewer** with date and live clock for **Samsung Galaxy Fit 3 (`SM-R390`, firmware `R390XXU0AZA3`)** via `fit3-toolkit`.

![Astros Fit3 Gallery](images/gallery.png)

## The 7 Celestial Bodies (`v1.1.0`)

| Moon | Sun | Mars | Jupiter | Saturn | Earth | Neptune |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| ![Moon](images/lua.png) | ![Sun](images/sol.png) | ![Mars](images/marte.png) | ![Jupiter](images/jupiter.png) | ![Saturn](images/saturno.png) | ![Earth](images/terra.png) | ![Neptune](images/netuno.png) |

## Features

- **Clean AMOLED layout** (pure black background, zero button clutter):
  - **Top:** Current date (`DD/MM/YYYY`)
  - **Center:** 3D ray-shaded sprite over a minimal starfield
  - **Bottom:** Live clock (`HH:MM`)
- **Long-press anywhere on the screen** to cycle through **7 bodies** (with gentle haptic feedback):
  1. **Moon** (`112×112`) — procedural lunar maria/craters with **dynamic real-time phase shadow** (epoch `2000-01-06 18:14 UTC`, synodic month `29.530588 d`)
  2. **Sun** (`112×112`) — solar granulation, sunspot & corona glow
  3. **Mars** (`112×112`) — rusty terrain & polar ice cap
  4. **Jupiter** (`112×112`) — turbulent bands & Great Red Spot
  5. **Saturn** (`156×104`) — tilted elliptical rings, Cassini division & planet shadow
  6. **Earth** (`112×112`) — oceans, continents, clouds & atmospheric rim
  7. **Neptune** (`112×112`) — deep blue bands & Great Dark Spot
- **3D Sprite Compression:** `LV_IMG_CF_INDEXED_4BIT` (15 colors + transparent) with Bayer 4×4 ordered dithering and PackBits-style RLE compression, decompressed on demand into a single **8,176-byte** heap buffer (`29,280 B` image / `32,768 B` `.f3x` limit).
- **Date Sync:** uses RTC (`0x2c0cba4c`) with automatic fallback to Samsung Weather cache (`0x2c1098dc`).

## Files

- `lua_astro.c` — freestanding ARM Cortex-M4 `.f3x` app source
- `planets_data.h` — RLE-compressed 3D planet sprites
- `gen_planets.py` — procedural Python/NumPy generator for sprites & preview PNGs

## Build

Requires [`yksen/fit3-toolkit`](https://github.com/yksen/fit3-toolkit) and `arm-none-eabi-gcc`:

```bash
python3 gen_planets.py
python3 src/f3x/build_f3x.py lua_astro.c lua_astro.f3x --name "Lua Astro"
python3 src/f3x/build_f3x.py --check lua_astro.f3x
```

## Install

Download `lua_astro.f3x` from the [Releases](https://github.com/cai0fps/astros-fit3/releases) page and install it via `fit3-toolkit`.

## License

Apache-2.0
