# Astros Fit3 (`.f3x`)

**English** | [Português (Brasil)](README.pt-BR.md)

Minimalist AMOLED **real-time Moon phase & Solar System 3D viewer** with date and live clock for **Samsung Galaxy Fit 3 (`SM-R390`, firmware `R390XXU0AZA3`)** via `fit3-toolkit`.

![Astros Fit3 Gallery](images/gallery.png?v=1.3.0)

## Features (`v1.3.0`)

- **Clean AMOLED layout** (pure black background, zero button clutter):
  - **Top:** Current date (`DD/MM/YYYY`)
  - **Center:** Crisp **native 1:1** 3D ray-shaded sprite over a twinkling starfield (steady & centered)
  - **Bottom:** Live clock (`HH:MM`)
- **Long-press anywhere on the screen** to cycle through **7 bodies** (with gentle haptic feedback):
  1. **Moon** (`132×132`) — lunar maria & craters with **per-pixel real-time phase shadow** (epoch `2000-01-06 18:14 UTC`, synodic month `29.530588 d`)
  2. **Sun** (`132×132`) — solar granulation, sunspot & corona glow
  3. **Mars** (`132×132`) — rusty terrain & polar ice cap
  4. **Jupiter** (`132×132`) — turbulent bands & Great Red Spot
  5. **Saturn** (`184×120`) — tilted elliptical rings, Cassini division & planet shadow
  6. **Earth** (`132×132`) — centered on South America with natural continents & Brazil
  7. **Neptune** (`132×132`) — deep blue bands & Great Dark Spot
- **Sharp Native Sprites:** `LV_IMG_CF_INDEXED_4BIT` (15 colors + transparent, zero Bayer dithering noise, zero `2×` pixel blur) compressed with PackBits-style RLE and decompressed on demand into a single **11,104-byte** heap buffer (`~31.5 KB` image / `32,768 B` `.f3x` limit).
- **Date Sync:** uses RTC (`0x2c0cba4c`) with automatic fallback to Samsung Weather cache (`0x2c1098dc`, temporary heap buffer freed immediately after sync).

## Files

- `lua_astro.c` — freestanding ARM Cortex-M4 `.f3x` app source
- `planets_data.h` — RLE-compressed native 3D planet sprites
- `gen_planets.py` — procedural Python/NumPy generator for sprites & preview PNGs
- `icon.png` — custom 64×64 crescent moon app icon

## Build

Requires [`yksen/fit3-toolkit`](https://github.com/yksen/fit3-toolkit) and `arm-none-eabi-gcc`:

```bash
python3 gen_planets.py
python3 src/f3x/build_f3x.py lua_astro.c lua_astro.f3x --name "Lua Astro" --icon icon.png
python3 src/f3x/build_f3x.py --check lua_astro.f3x
```

## Install

Download `lua_astro.f3x` from the [Releases](https://github.com/cai0fps/astros-fit3/releases) page and install it via `fit3-toolkit`.

## License

Apache-2.0
