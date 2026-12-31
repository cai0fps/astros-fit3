# Astros Fit3 (`.f3x`)

[English](README.md) | **Português (Brasil)**

Visualizador minimalista AMOLED de **fase real da Lua & planetas do Sistema Solar em 3D** com data e relógio ao vivo para **Samsung Galaxy Fit 3 (`SM-R390`, firmware `R390XXU0AZA3`)** via `fit3-toolkit`.

![Galeria Astros Fit3](images/gallery.png)

## Os 7 Astros (`v1.1.0`)

| Lua | Sol | Marte | Júpiter | Saturno | Terra | Netuno |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| ![Lua](images/lua.png) | ![Sol](images/sol.png) | ![Marte](images/marte.png) | ![Júpiter](images/jupiter.png) | ![Saturno](images/saturno.png) | ![Terra](images/terra.png) | ![Netuno](images/netuno.png) |

## Funcionalidades

- **Tela ultra-limpa AMOLED** (fundo preto puro, zero poluição de botões):
  - **Topo:** Data atual (`DD/MM/AAAA`)
  - **Centro:** Sprite 3D com sombreamento real sobre estrelinhas discretas
  - **Rodapé:** Relógio ao vivo (`HH:MM`)
- **Toque longo (`long press`)** em qualquer ponto da tela alterna entre os **7 astros** (com vibração suave):
  1. **Lua** (`112×112`) — mares escuros/crateras com **sombra de fase real dinâmica** (época `2000-01-06 18:14 UTC`, mês sinódico `29,530588 d`)
  2. **Sol** (`112×112`) — granulação solar, mancha solar e coroa quente
  3. **Marte** (`112×112`) — terreno ferrugem e calota polar
  4. **Júpiter** (`112×112`) — faixas turbulentas e Grande Mancha Vermelha
  5. **Saturno** (`156×104`) — anéis elípticos inclinados, divisão de Cassini e sombra do planeta
  6. **Terra** (`112×112`) — oceanos, continentes, nuvens e atmosfera azul
  7. **Netuno** (`112×112`) — azul profundo, faixas ciano e Grande Mancha Escura
- **Compressão de Sprites 3D:** `LV_IMG_CF_INDEXED_4BIT` (15 cores + transparente) com dithering ordenado Bayer 4×4 e compressão RLE, descomprimidos sob demanda em um único buffer de **8.176 bytes** na RAM (imagem **`29.280 B`** / limite **`32.768 B`** do `.f3x`).
- **Data sincronizada** via RTC (`0x2c0cba4c`) com fallback automático pelo cache de **Clima da Samsung** (`0x2c1098dc`).

## Arquivos

- `lua_astro.c` — código-fonte freestanding ARM Cortex-M4 do app `.f3x`
- `planets_data.h` — sprites 3D comprimidos em RLE
- `gen_planets.py` — gerador procedural em Python/NumPy dos sprites e previews PNG

## Compilação

Requer [`yksen/fit3-toolkit`](https://github.com/yksen/fit3-toolkit) e `arm-none-eabi-gcc`:

```bash
python3 gen_planets.py
python3 src/f3x/build_f3x.py lua_astro.c lua_astro.f3x --name "Lua Astro"
python3 src/f3x/build_f3x.py --check lua_astro.f3x
```

## Instalação

Baixe `lua_astro.f3x` na aba [Releases](https://github.com/cai0fps/astros-fit3/releases) e instale pelo `fit3-toolkit` no celular.

## Licença

Apache-2.0
