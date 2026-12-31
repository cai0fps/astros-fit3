/* SPDX-License-Identifier: Apache-2.0 */
/* lua_astro.c v8 (v1.2.0): Giant Animated 3D Moon & Planets Viewer (.f3x)
 * for Samsung Galaxy Fit3 (SM-R390, R390XXU0AZA3, fit3-toolkit).
 *
 * Upgrades vs v7:
 *   - 2x crisp pixel upscale on decompress: 192x192 planets, 240x160 Saturn!
 *   - Per-pixel real-time lunar phase shadow (using reserved palette index 1):
 *     zero slice bugs, zero gaps, zero extra LVGL objects!
 *   - Earth centered on South America with Brazil highlighted in emerald green!
 *   - Smooth live animations: twinkling starfield + gentle orbital float (+-5 px)!
 *   - Long-press anywhere to cycle:
 *       Lua -> Sol -> Marte -> Jupiter -> Saturno -> Terra -> Netuno
 */
#include "ui.h"
#include "planets_data.h"

#define KEEP_SCREEN_ON(on)                  F(0x2c0a7b7c, i32, (u32))(on)
#define RTC_UNIX_SEC()                      F(0x2c0cba4c, u32, (void))()
#define WEATHER_GET(buf, max_n, idx, total) F(0x2c1098dc, u32, (void *, u32, u32, u8 *))(buf, max_n, idx, total)

#define WEATHER_SZ  580u
#define SYNODIC_SEC 2551443u
#define DAY_SEC     86400u
#define DEFAULT_DAY 20817 /* 2026-12-30 */

#define BODY_CX     128
#define BODY_CY     184
#define STAR_N      12

/* Largest raw (1x) = Saturn 120x80 = 4864 B; largest 2x = 240x160 = 19264 B */
#define MAX_RAW_1X  4864u
#define MAX_RAW_2X  19264u

#define C_CYAN      0x5e7f
#define C_DIM       0x6b4d
#define C_MID       0x9cf3

typedef struct {
    i32 base_days;
    i32 last_day;
    u8 body;
    u8 last_body;
    u8 anim_t;
    u8 tick_div;
    u16 cur_w2, cur_h2;
    u8 *px_buf;       /* 2x upscaled LV_IMG_CF_INDEXED_4BIT buffer */
    Icon img_dsc;
    u8 w_buf[WEATHER_SZ];

    lv_obj_t *img_obj;
    lv_obj_t *stars[STAR_N];
    lv_obj_t *l_date, *l_time;
    lv_timer_t *timer;

    char t_date[TXT_MAX], t_time[TXT_MAX];
} AstroState;

static u32 isqrt_u32(u32 n) {
    if (n == 0) return 0;
    u32 x = n, y = (x + 1u) >> 1;
    while (y < x) { x = y; y = (x + n / x) >> 1; }
    return x;
}

static void rle_decode(const u8 *src, u32 src_len, u8 *dst, u32 dst_cap) {
    u32 si = 0, di = 0;
    while (si < src_len && di < dst_cap) {
        u8 tok = src[si++];
        if (tok < 128u) {
            u32 cnt = (u32)tok + 1u;
            while (cnt-- && si < src_len && di < dst_cap) {
                dst[di++] = src[si++];
            }
        } else {
            u32 cnt = (u32)(tok - 128u) + 2u;
            u8 val = (si < src_len) ? src[si++] : 0;
            while (cnt-- && di < dst_cap) {
                dst[di++] = val;
            }
        }
    }
}

static lv_obj_t *mk_decor(lv_obj_t *p, i32 x, i32 y, i32 w, i32 h, i32 r, u16 c) {
    lv_obj_t *o = mk_box(p, x, y, w, h, r, c);
    lv_obj_clear_flag(o, FL_CLICKABLE);
    return o;
}

static void days_to_date(i32 z, i32 *y_out, i32 *m_out, i32 *d_out) {
    z += 719468;
    i32 era = (z >= 0 ? z : z - 146096) / 146097;
    u32 doe = (u32)(z - era * 146097);
    u32 yoe = (doe - doe / 1460u + doe / 36524u - doe / 146096u) / 365u;
    i32 y = (i32)yoe + era * 400;
    u32 doy = doe - (365u * yoe + yoe / 4u - yoe / 100u);
    u32 mp = (5u * doy + 2u) / 153u;
    u32 d = doy - (153u * mp + 2u) / 5u + 1u;
    u32 m = mp < 10u ? mp + 3u : mp - 9u;
    if (m <= 2u) y++;
    *y_out = y; *m_out = (i32)m; *d_out = (i32)d;
}

static i32 cos_phase_x1000(u32 p1000) {
    i32 t = (p1000 <= 500u) ? (i32)p1000 : (1000 - (i32)p1000);
    if (t <= 250) return 1000 - (t * t * 16) / 1000;
    i32 u = 500 - t;
    return -1000 + (u * u * 16) / 1000;
}

static void sync_date(AstroState *s) {
    u32 rtc = RTC_UNIX_SEC();
    if (rtc >= 1577836800u && rtc <= 2208988800u) {
        s->base_days = (i32)(rtc / DAY_SEC);
        return;
    }
    u8 total = 0;
    fill8(s->w_buf, 0, sizeof(s->w_buf));
    if (WEATHER_GET(s->w_buf, 1u, 0u, &total) > 0) {
        u32 ms = (u32)s->w_buf[224] | ((u32)s->w_buf[225] << 8) |
                 ((u32)s->w_buf[226] << 16) | ((u32)s->w_buf[227] << 24);
        u32 wu = ms / 1000u;
        if (wu >= 1577836800u && wu <= 2208988800u) {
            s->base_days = (i32)(wu / DAY_SEC);
            return;
        }
    }
    s->base_days = DEFAULT_DAY;
}

/* Decompress 1x sprite and upscale 2x directly into LV_IMG_CF_INDEXED_4BIT px_buf.
 * For Moon (body == 0), apply exact curved terminator shadow per-pixel using
 * reserved palette index 1 — zero slice bugs, zero extra LVGL objects! */
static void load_body_2x(AstroState *s, i32 cur_day, u32 sod) {
    const PlanetAsset *pa = &PLANETS[s->body];
    u8 *tmp = (u8 *)app_malloc(MAX_RAW_1X);
    if (!tmp) return;

    fill8(tmp, 0, pa->raw_len);
    rle_decode(pa->rle, pa->rle_len, tmp, pa->raw_len);

    u32 w1 = pa->w, h1 = pa->h;
    u32 s1 = (w1 + 1u) >> 1;
    u32 w2 = w1 << 1, h2 = h1 << 1;
    u32 s2 = w1; /* w2 / 2 bytes per row */

    /* Copy 64-byte BGRA8888 palette */
    mcopy(s->px_buf, tmp, 64u);

    /* Upscale pixels 2x horizontally (each nibble duplicated into a full byte!)
     * and 2x vertically (each row copied twice) */
    const u8 *src_px = tmp + 64u;
    u8 *dst_px = s->px_buf + 64u;
    for (u32 y = 0; y < h1; y++) {
        const u8 *srow = src_px + y * s1;
        u8 *drow0 = dst_px + (y * 2u) * s2;
        u8 *drow1 = drow0 + s2;
        for (u32 x = 0; x < s1; x++) {
            u8 b = srow[x];
            u8 hi = (u8)(b >> 4);
            u8 lo = (u8)(b & 0x0fu);
            u8 b_hi = (u8)((hi << 4) | hi);
            u8 b_lo = (u8)((lo << 4) | lo);
            drow0[x * 2u]      = b_hi;
            drow0[x * 2u + 1u] = b_lo;
            drow1[x * 2u]      = b_hi;
            drow1[x * 2u + 1u] = b_lo;
        }
    }
    app_free(tmp);

    /* Per-pixel lunar phase shadow (index 1 = smooth night color) */
    if (s->body == 0) {
        i32 sec_rel = (cur_day - 10962) * (i32)DAY_SEC + (i32)sod - 65640;
        i32 mod_s = sec_rel % (i32)SYNODIC_SEC;
        if (mod_s < 0) mod_s += (i32)SYNODIC_SEC;
        u32 p1000 = (u32)mod_s / 2551u;
        if (p1000 > 1000u) p1000 = 1000u;

        i32 c1000 = cos_phase_x1000(p1000); /* +1000 = New, -1000 = Full */
        int waxing = (p1000 <= 500u);
        i32 r = 90;
        i32 half = (i32)(w2 >> 1);
        for (i32 y = 0; y < (i32)h2; y++) {
            i32 yc = y - (i32)(h2 >> 1);
            i32 r2 = r * r - yc * yc;
            if (r2 <= 0) continue;
            i32 hw = (i32)isqrt_u32((u32)r2);
            i32 term = (hw * c1000) / 1000;
            i32 x_start = waxing ? (half - hw) : (half - term);
            i32 x_end   = waxing ? (half + term) : (half + hw);
            if (x_start < 0) x_start = 0;
            if (x_end >= (i32)w2) x_end = (i32)w2 - 1;
            u8 *row = dst_px + (u32)y * s2;
            for (i32 x = x_start; x <= x_end; x++) {
                u32 bi = (u32)x >> 1;
                u8 bv = row[bi];
                if ((x & 1) == 0) {
                    if ((bv >> 4) != 0) row[bi] = (u8)((1u << 4) | (bv & 0x0fu));
                } else {
                    if ((bv & 0x0fu) != 0) row[bi] = (u8)((bv & 0xf0u) | 1u);
                }
            }
        }
    }

    s->cur_w2 = (u16)w2;
    s->cur_h2 = (u16)h2;
    s->img_dsc.hdr = ICON_HDR_I4(w2, h2);
    s->img_dsc.data_size = 64u + h2 * s2;
    s->img_dsc.data = s->px_buf;
    s->img_dsc.pad = 0;
    lv_img_set_src(s->img_obj, &s->img_dsc);
    lv_obj_set_pos(s->img_obj, BODY_CX - (i32)w2 / 2, BODY_CY - (i32)h2 / 2);
}

static void render_clock(AstroState *s, u32 now, i32 cur_day, u32 hh, u32 mn) {
    i32 yy = 2026, mm = 12, dd = 30;
    days_to_date(cur_day, &yy, &mm, &dd);
    char b[TXT_MAX], *p;
    p = putn(b, (u32)dd, 2); *p++ = '/';
    p = putn(p, (u32)mm, 2); *p++ = '/';
    putn(p, (u32)yy, 4);
    set_txt(s->l_date, s->t_date, b);

    if (now >= 1577836800u && now <= 2208988800u) {
        p = putn(b, hh, 2); *p++ = ':';
        putn(p, mn, 2);
        set_txt(s->l_time, s->t_time, b);
    } else {
        set_txt(s->l_time, s->t_time, "--:--");
    }
}

static void step_anim(AstroState *s) {
    /* Smooth vertical orbital bob (+-5 px) */
    static const i32 bob_lut[16] = { 0, 2, 4, 5, 5, 4, 2, 0, -2, -4, -5, -5, -4, -2, 0, 0 };
    s->anim_t = (u8)((s->anim_t + 1u) & 15u);
    i32 by = bob_lut[s->anim_t];
    if (s->img_obj && s->cur_w2) {
        lv_obj_set_pos(s->img_obj, BODY_CX - (i32)s->cur_w2 / 2, BODY_CY - (i32)s->cur_h2 / 2 + by);
    }

    /* Gentle twinkling starfield */
    for (int i = 0; i < STAR_N; i++) {
        u32 ph = (u32)(s->anim_t + i * 3u) & 7u;
        u16 col = (ph == 0) ? C_WHITE : (ph <= 2) ? ((i % 3 == 0) ? C_CYAN : C_MID) : (ph <= 5) ? C_DIM : 0x2104;
        set_bg_color(s->stars[i], col);
    }
}

static void on_hold_cb(lv_event_t *e) {
    if (lv_event_get_code(e) != EV_LONG_PRESSED) return;
    AstroState *s = (AstroState *)lv_event_get_user_data(e);
    s->body = (u8)((s->body + 1) % 7);
    s->last_body = 0xff;
    motor_once(1, 1);

    u32 now = RTC_UNIX_SEC();
    i32 cur_day = (now >= 1577836800u && now <= 2208988800u) ? (i32)(now / DAY_SEC) : s->base_days;
    u32 sod = (now >= 1577836800u && now <= 2208988800u) ? (now % DAY_SEC) : 0;
    load_body_2x(s, cur_day, sod);
    s->last_body = s->body;
    s->last_day = cur_day;
}

static void tick_cb(lv_timer_t *t) {
    AstroState *s = (AstroState *)timer_user_data(t);
    step_anim(s);

    s->tick_div++;
    if (s->tick_div < 5u) return; /* clock + keep_screen_on every ~1s */
    s->tick_div = 0;

    (void)KEEP_SCREEN_ON(1);

    u32 now = RTC_UNIX_SEC();
    i32 cur_day = s->base_days;
    u32 hh = 0, mn = 0, sod = 0;
    if (now >= 1577836800u && now <= 2208988800u) {
        cur_day = (i32)(now / DAY_SEC);
        sod = now % DAY_SEC;
        hh = sod / 3600u;
        mn = (sod % 3600u) / 60u;
    }
    if (cur_day != s->last_day) {
        s->last_day = cur_day;
        load_body_2x(s, cur_day, sod);
    }
    render_clock(s, now, cur_day, hh, mn);
}

static void *astro_create(lv_obj_t *root) {
    AstroState *s = (AstroState *)app_malloc(sizeof(AstroState));
    if (!s) return 0;
    fill8(s, 0, sizeof(AstroState));
    s->px_buf = (u8 *)app_malloc(MAX_RAW_2X);
    if (!s->px_buf) { app_free(s); return 0; }
    s->last_day = -1;
    s->last_body = 0xff;

    (void)KEEP_SCREEN_ON(1);
    sync_date(s);

    lv_obj_t *bg = mk_box(root, 0, 0, SCREEN_W, SCREEN_H, 0, C_BLACK);
    lv_obj_add_event_cb(bg, on_hold_cb, 0, s);

    /* Twinkling starfield */
    const u16 sx[STAR_N] = { 16, 238, 28, 226, 12, 240, 38, 218, 20, 234, 60, 198 };
    const u16 sy[STAR_N] = { 56, 62, 118, 108, 216, 224, 280, 286, 86, 158, 48, 52 };
    for (int i = 0; i < STAR_N; i++) {
        s->stars[i] = mk_decor(bg, sx[i], sy[i], (i & 1) ? 2 : 3, (i & 1) ? 2 : 3, 2, (i % 3 == 0) ? C_CYAN : C_DIM);
    }

    s->l_date = mk_text(bg, 0, 18, 256, FT_SMALL, C_CYAN, ALIGN_CENTER, "30/12/2026");
    lv_obj_clear_flag(s->l_date, FL_CLICKABLE);

    s->img_obj = lv_img_create(bg);
    lv_obj_clear_flag(s->img_obj, FL_CLICKABLE);

    s->l_time = mk_text(bg, 0, 326, 256, FT_POINT, C_WHITE, ALIGN_CENTER, "--:--");
    lv_obj_clear_flag(s->l_time, FL_CLICKABLE);

    u32 now = RTC_UNIX_SEC();
    i32 cur_day = (now >= 1577836800u && now <= 2208988800u) ? (i32)(now / DAY_SEC) : s->base_days;
    u32 sod = (now >= 1577836800u && now <= 2208988800u) ? (now % DAY_SEC) : 0;
    load_body_2x(s, cur_day, sod);
    s->last_body = s->body;
    s->last_day = cur_day;
    render_clock(s, now, cur_day, sod / 3600u, (sod % 3600u) / 60u);

    s->timer = lv_timer_create(tick_cb, 200, s);
    return s;
}

static int astro_back(void *st) { (void)st; return 0; }

static void astro_destroy(void *st) {
    AstroState *s = (AstroState *)st;
    if (s->timer) { lv_timer_del(s->timer); s->timer = 0; }
    (void)KEEP_SCREEN_ON(0);
    if (s->px_buf) { app_free(s->px_buf); s->px_buf = 0; }
    app_free(s);
}

APP_EXPORT(lua_astro, "Lua Astro", 0, astro_create, astro_back, astro_destroy)
