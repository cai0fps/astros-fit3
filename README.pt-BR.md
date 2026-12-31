# Astros Fit3 (`.f3x`)

[English](README.md) | **Português (Brasil)**

Visualizador minimalista AMOLED de **fase real da Lua & planetas do Sistema Solar em 3D** com data e relógio ao vivo para **Samsung Galaxy Fit 3 (`SM-R390`, firmware `R390XXU0AZA3`)** via `fit3-toolkit`.

![Galeria Astros Fit3](images/gallery.png?v=1.3.0)

## Funcionalidades (`v1.3.0`)

- **Tela ultra-limpa AMOLED** (fundo preto puro, zero poluição de botões):
  - **Topo:** Data atual (`DD/MM/AAAA`)
  - **Centro:** Sprite 3D em **resolução nativa 1:1** sobre estrelas cintilantes (astro fixo e centralizado)
  - **Rodapé:** Relógio ao vivo (`HH:MM`)
- **Toque longo (`long press`)** em qualquer ponto da tela alterna entre os **7 astros** (com vibração suave):
  1. **Lua** (`132×132`) — mares escuros e crateras com **sombra de fase real por pixel** (época `2000-01-06 18:14 UTC`, mês sinódico `29,530588 d`)
  2. **Sol** (`132×132`) — granulação solar, mancha solar e coroa quente
  3. **Marte** (`132×132`) — terreno ferrugem e calota polar
  4. **Júpiter** (`132×132`) — faixas turbulentas e Grande Mancha Vermelha
  5. **Saturno** (`184×120`) — anéis elípticos inclinados, divisão de Cassini e sombra do planeta
  6. **Terra** (`132×132`) — centrada na América do Sul com Brasil e continentes em tons naturais
  7. **Netuno** (`132×132`) — azul profundo, faixas ciano e Grande Mancha Escura
- **Sprites Nativos Nítidos:** `LV_IMG_CF_INDEXED_4BIT` (15 cores + transparente, sem ruído de dithering Bayer e sem borrado de upscale `2×`), comprimidos em RLE e descomprimidos sob demanda em um único buffer de **11.104 bytes** na RAM (imagem **`~31.5 KB`** / limite **`32.768 B`** do `.f3x`).
- **Data sincronizada** via RTC (`0x2c0cba4c`) com fallback automático pelo cache de **Clima da Samsung** (`0x2c1098dc`, liberado da memória logo após a leitura).

## Arquivos

- `lua_astro.c` — código-fonte freestanding ARM Cortex-M4 do app `.f3x`
- `planets_data.h` — sprites 3D nativos comprimidos em RLE
- `gen_planets.py` — gerador procedural em Python/NumPy dos sprites e previews PNG
- `icon.png` — ícone customizado 64×64 de Lua crescente

## Compilação

Requer [`yksen/fit3-toolkit`](https://github.com/yksen/fit3-toolkit) e `arm-none-eabi-gcc`:

```bash
python3 gen_planets.py
python3 src/f3x/build_f3x.py lua_astro.c lua_astro.f3x --name "Lua Astro" --icon icon.png
python3 src/f3x/build_f3x.py --check lua_astro.f3x
```

## Instalação

Baixe `lua_astro.f3x` na aba [Releases](https://github.com/cai0fps/astros-fit3/releases) e instale pelo `fit3-toolkit` no celular.

## Licença

Apache-2.0
