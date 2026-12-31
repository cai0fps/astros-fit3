# Astros Fit3 (`.f3x`)

Visualizador minimalista AMOLED de **Lua (fase real offline) & Planetas do Sistema Solar** com data e relógio ao vivo para **Samsung Galaxy Fit 3 (`SM-R390`, firmware `R390XXU0AZA3`)** via `fit3-toolkit`.

![Galeria Astros Fit3](images/gallery.png)

## Os 7 Astros

| Lua | Sol | Marte | Júpiter | Saturno | Terra | Netuno |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| ![Lua](images/lua.png) | ![Sol](images/sol.png) | ![Marte](images/marte.png) | ![Júpiter](images/jupiter.png) | ![Saturno](images/saturno.png) | ![Terra](images/terra.png) | ![Netuno](images/netuno.png) |

## Funcionalidades

- **Tela ultra-limpa AMOLED** (fundo preto puro, zero poluição de botões):
  - **Topo:** Data atual (`DD/MM/AAAA`)
  - **Centro:** Astro grande em 40 fatias suaves + estrelinhas
  - **Rodapé:** Relógio ao vivo (`HH:MM`)
- **Toque longo (`long press`)** em qualquer ponto da tela alterna entre **7 astros** (com vibração suave):
  1. **Lua** — fase lunar calculada offline (época `2000-01-06 18:14 UTC`, mês sinódico `29,530588 d`)
  2. **Sol**
  3. **Marte**
  4. **Júpiter** (faixas + Grande Mancha Vermelha)
  5. **Saturno** (esfera + anéis)
  6. **Terra** (oceanos, continentes e nuvem)
  7. **Netuno**
- **Data sincronizada** via RTC (`0x2c0cba4c`) com fallback automático pelo cache de **Clima da Samsung** (`0x2c1098dc`).
- **Baixo consumo:** o astro só é redesenhado quando muda de planeta ou vira o dia.

## Compilação (freestanding ARM Cortex-M4)

Requer [`yksen/fit3-toolkit`](https://github.com/yksen/fit3-toolkit) e `arm-none-eabi-gcc`:

```bash
python3 src/f3x/build_f3x.py lua_astro.c lua_astro.f3x --name "Lua Astro"
python3 src/f3x/build_f3x.py --check lua_astro.f3x
```

## Instalação

Baixe `lua_astro.f3x` na aba **Releases** e instale pelo `fit3-toolkit` no celular.

## Licença

Apache-2.0
