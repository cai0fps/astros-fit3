/* SPDX-License-Identifier: Apache-2.0 */
/* lua_astro.c v5: Ultra-Minimalist AMOLED Moon & Planets Viewer (.f3x)
 * for Samsung Galaxy Fit3 (SM-R390, R390XXU0AZA3, fit3-toolkit).
 *
 * Layout:
 *   - Top:    Date (DD/MM/YYYY)
 *   - Center: Large smooth celestial body (R=84, 40 slices, zero text clutter)
 *   - Bottom: Large live clock (HH:MM)
 *   - Long-press anywhere to cycle:
 *       Lua -> Sol -> Marte -> Jupiter -> Saturno -> Terra -> Netuno
 */
#include "ui.h"

#define KEEP_SCREEN_ON(on)                  F(0x2c0a7b7c, i32, (u32))(on)
#define RTC_UNIX_SEC()                      F(0x2c0cba4c, u32, (void))()
#define WEATHER_GET(buf, max_n, idx, total) F(0x2c1098dc, u32, (void *, u32, u32, u8 *))(buf, max_n, idx, total)

#define WEATHER_SZ  580u
#define SYNODIC_SEC 2551443u
#define DAY_SEC     86400u
#define DEFAULT_DAY 20817 /* 2026-12-30 */

#define BODY_SLICES 40
#define BODY_R      84
#define BODY_CX     128
#define BODY_CY     180

#define C_CYAN      0x5e7f
#define C_DIM       0x6b4d

enum {
    B_MOON    = 0,
    B_SUN     = 1,
    B_MARS    = 2,
    B_JUPITER = 3,
    B_SATURN  = 4,
    B_EARTH   = 5,
    B_NEPTUNE = 6,
    B_COUNT   = 7
};

typedef struct {
    i32 base_days;
    i32 last_day;
    u8 body;
    u8 last_body;
    u8 w_buf[WEATHER_SZ];

    lv_obj_t *l_date, *l_time;
    lv_obj_t *slices[BODY_SLICES];
    lv_obj_t *lit[BODY_SLICES];
    lv_obj_t *feat[4];    /* planet rings / continents / spot / polar cap */
    lv_timer_t *timer;

    char t_date[TXT_MAX], t_time[TXT_MAX];
} AstroState;

static u32 isqrt_u32(u32 n) {
    if (n == 0) return 0;
    u32 x = n, y = (x + 1u) >> 1;
    while (y < x) { x = y; y = (x + n / x) >> 1; }
    return x;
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

static u16 slice_color(u8 body, int i) {
    if (body == B_SUN) {
        if (i < 3 || i >= BODY_SLICES - 3) return 0xfa00;
        if (i < 7 || i >= BODY_SLICES - 7) return 0xfd20;
        if (i < 12 || i >= BODY_SLICES - 12) return 0xfee0;
        return 0xfff0;
    }
    if (body == B_MARS) {
        if (i < 3) return 0xef5d; /* north polar cap */
        if (i < 10) return 0xc2c4;
        if (i < 18) return 0xd223;
        if (i < 26) return 0xa9a2;
        if (i < 33) return 0xc9e3;
        return 0x8901;
    }
    if (body == B_JUPITER) {
        if (i < 4) return 0xa448;
        if (i < 8) return 0xde93;
        if (i < 13) return 0xb3c7;
        if (i < 17) return 0xf718;
        if (i < 23) return 0xc3c6;
        if (i < 27) return 0xded3;
        if (i < 33) return 0xa345;
        return 0x8326;
    }
    if (body == B_SATURN) {
        if (i < 7) return 0xb54b;
        if (i < 14) return 0xded3;
        if (i < 20) return 0xf778;
        if (i < 28) return 0xd630;
        return 0xa4a9;
    }
    if (body == B_EARTH) {
        if (i < 3 || i >= BODY_SLICES - 3) return 0xe73c; /* ice caps */
        return (i % 7 == 0) ? 0x1bf6 : 0x0b54;
    }
    if (body == B_NEPTUNE) {
        if (i < 6 || i >= BODY_SLICES - 6) return 0x1999;
        if (i == 12 || i == 24) return 0x3dbf;
        if (i < 18) return 0x1b3f;
        return 0x129a;
    }
    return 0x18e3; /* B_MOON dark side */
}

static void render_body(AstroState *s, i32 cur_day, u32 sod) {
    /* Exact epoch: 2000-01-06 18:14:00 UTC (day 10962, sod 65640) */
    i32 sec_rel = (cur_day - 10962) * (i32)DAY_SEC + (i32)sod - 65640;
    i32 mod_s = sec_rel % (i32)SYNODIC_SEC;
    if (mod_s < 0) mod_s += (i32)SYNODIC_SEC;
    u32 p1000 = (u32)mod_s / 2551u;
    if (p1000 > 1000u) p1000 = 1000u;
    i32 c1000 = cos_phase_x1000(p1000);
    int waxing = (p1000 <= 500u);

    /* Hide all overlay features first */
    for (int k = 0; k < 4; k++) lv_obj_add_flag(s->feat[k], FL_HIDDEN);

    /* Radius slightly smaller for Saturn so rings fit cleanly */
    i32 rad = (s->body == B_SATURN) ? 62 : BODY_R;
    i32 sh = (rad * 2) / BODY_SLICES;
    if (sh < 2) sh = 2;
    i32 y0 = BODY_CY - (sh * BODY_SLICES) / 2;

    for (int i = 0; i < BODY_SLICES; i++) {
        i32 yc = (i - BODY_SLICES / 2) * sh + (sh >> 1);
        i32 r2 = rad * rad - yc * yc;
        if (r2 < 0) r2 = 0;
        i32 hw = (i32)isqrt_u32((u32)r2);
        if (hw < 1) hw = 1;
        i32 sy = y0 + i * sh;

        lv_obj_set_size(s->slices[i], hw * 2, sh + 2);
        lv_obj_set_pos(s->slices[i], BODY_CX - hw, sy);
        set_bg_color(s->slices[i], slice_color(s->body, i));

        if (s->body == B_MOON) {
            i32 term = (hw * c1000) / 1000;
            i32 lx = waxing ? (BODY_CX + term) : (BODY_CX - hw);
            i32 lw = hw - term;
            if (lw <= 0) {
                lv_obj_add_flag(s->lit[i], FL_HIDDEN);
            } else {
                if (lw > hw * 2) lw = hw * 2;
                lv_obj_clear_flag(s->lit[i], FL_HIDDEN);
                lv_obj_set_size(s->lit[i], lw, sh + 2);
                lv_obj_set_pos(s->lit[i], lx, sy);
                set_bg_color(s->lit[i], 0xef5d);
            }
        } else {
            lv_obj_add_flag(s->lit[i], FL_HIDDEN);
        }
    }

    /* Planet-specific signature details */
    if (s->body == B_JUPITER) {
        /* Great Red Spot */
        lv_obj_clear_flag(s->feat[0], FL_HIDDEN);
        lv_obj_set_size(s->feat[0], 34, 20);
        lv_obj_set_pos(s->feat[0], BODY_CX + 8, BODY_CY + 14);
        set_radius(s->feat[0], 10);
        set_bg_color(s->feat[0], 0xc9c3);
    } else if (s->body == B_SATURN) {
        /* Outer & inner horizontal ring bands */
        lv_obj_clear_flag(s->feat[0], FL_HIDDEN);
        lv_obj_set_size(s->feat[0], 224, 22);
        lv_obj_set_pos(s->feat[0], BODY_CX - 112, BODY_CY - 8);
        set_radius(s->feat[0], 11);
        set_bg_color(s->feat[0], 0xd630);

        lv_obj_clear_flag(s->feat[1], FL_HIDDEN);
        lv_obj_set_size(s->feat[1], 196, 8);
        lv_obj_set_pos(s->feat[1], BODY_CX - 98, BODY_CY - 2);
        set_radius(s->feat[1], 4);
        set_bg_color(s->feat[1], 0x8c25);
    } else if (s->body == B_EARTH) {
        /* Green continents & wispy cloud */
        lv_obj_clear_flag(s->feat[0], FL_HIDDEN);
        lv_obj_set_size(s->feat[0], 46, 54);
        lv_obj_set_pos(s->feat[0], BODY_CX - 48, BODY_CY - 40);
        set_radius(s->feat[0], 18);
        set_bg_color(s->feat[0], 0x2ca6);

        lv_obj_clear_flag(s->feat[1], FL_HIDDEN);
        lv_obj_set_size(s->feat[1], 56, 40);
        lv_obj_set_pos(s->feat[1], BODY_CX + 4, BODY_CY - 12);
        set_radius(s->feat[1], 16);
        set_bg_color(s->feat[1], 0x35e7);

        lv_obj_clear_flag(s->feat[2], FL_HIDDEN);
        lv_obj_set_size(s->feat[2], 32, 34);
        lv_obj_set_pos(s->feat[2], BODY_CX - 22, BODY_CY + 24);
        set_radius(s->feat[2], 14);
        set_bg_color(s->feat[2], 0x2c86);

        lv_obj_clear_flag(s->feat[3], FL_HIDDEN);
        lv_obj_set_size(s->feat[3], 64, 10);
        lv_obj_set_pos(s->feat[3], BODY_CX - 30, BODY_CY - 20);
        set_radius(s->feat[3], 5);
        set_bg_color(s->feat[3], 0xef5d);
    }
}

static void render_all(AstroState *s) {
    u32 now = RTC_UNIX_SEC();
    i32 cur_day = s->base_days;
    u32 hh = 0, mn = 0, sod = 0;
    if (now >= 1577836800u && now <= 2208988800u) {
        cur_day = (i32)(now / DAY_SEC);
        sod = now % DAY_SEC;
        hh = sod / 3600u;
        mn = (sod % 3600u) / 60u;
    }

    i32 yy = 2026, mm = 12, dd = 30;
    days_to_date(cur_day, &yy, &mm, &dd);

    /* Only redraw the 40-slice body when planet or day actually changes */
    if (s->body != s->last_body || cur_day != s->last_day) {
        s->last_body = s->body;
        s->last_day = cur_day;
        render_body(s, cur_day, sod);
    }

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

static void on_hold_cb(lv_event_t *e) {
    if (lv_event_get_code(e) != EV_LONG_PRESSED) return;
    AstroState *s = (AstroState *)lv_event_get_user_data(e);
    s->body = (u8)((s->body + 1) % B_COUNT);
    motor_once(1, 1);
    render_all(s);
}

static void tick_cb(lv_timer_t *t) {
    AstroState *s = (AstroState *)timer_user_data(t);
    (void)KEEP_SCREEN_ON(1);
    render_all(s);
}

static void *astro_create(lv_obj_t *root) {
    AstroState *s = (AstroState *)app_malloc(sizeof(AstroState));
    if (!s) return 0;
    fill8(s, 0, sizeof(AstroState));

    s->last_day = -1;
    s->last_body = 0xff;
    (void)KEEP_SCREEN_ON(1);
    sync_date(s);

    /* Full-screen touch area: long-press cycles Moon/Planets */
    lv_obj_t *bg = mk_box(root, 0, 0, SCREEN_W, SCREEN_H, 0, C_BLACK);
    lv_obj_add_event_cb(bg, on_hold_cb, 0, s);

    /* Minimal starfield */
    const u16 sx[] = { 20, 234, 30, 222, 16, 238, 42, 214, 24, 230, 60, 198 };
    const u16 sy[] = { 62, 68, 128, 118, 210, 218, 270, 278, 92, 164, 54, 58 };
    for (int i = 0; i < 12; i++) {
        mk_decor(bg, sx[i], sy[i], (i & 1) ? 2 : 3, (i & 1) ? 2 : 3, 2, (i % 3 == 0) ? C_CYAN : C_DIM);
    }

    /* TOP: Date only */
    s->l_date = mk_text(bg, 0, 22, 256, FT_SMALL, C_CYAN, ALIGN_CENTER, "30/12/2026");
    lv_obj_clear_flag(s->l_date, FL_CLICKABLE);

    /* CENTER: Smooth 40-slice celestial body + overlay features */
    for (int i = 0; i < BODY_SLICES; i++) {
        s->slices[i] = mk_decor(bg, BODY_CX - 10, BODY_CY, 20, 6, 1, 0x18e3);
        s->lit[i]    = mk_decor(bg, BODY_CX, BODY_CY, 10, 6, 1, 0xef5d);
    }
    for (int k = 0; k < 4; k++) {
        s->feat[k] = mk_decor(bg, BODY_CX, BODY_CY, 10, 10, 5, 0x0000);
        lv_obj_add_flag(s->feat[k], FL_HIDDEN);
    }

    /* BOTTOM: Large live clock only */
    s->l_time = mk_text(bg, 0, 326, 256, FT_POINT, C_WHITE, ALIGN_CENTER, "--:--");
    lv_obj_clear_flag(s->l_time, FL_CLICKABLE);

    render_all(s);
    s->timer = lv_timer_create(tick_cb, 1000, s);
    return s;
}

static int astro_back(void *st) { (void)st; return 0; }

static void astro_destroy(void *st) {
    AstroState *s = (AstroState *)st;
    if (s->timer) { lv_timer_del(s->timer); s->timer = 0; }
    (void)KEEP_SCREEN_ON(0);
    app_free(s);
}

APP_EXPORT(lua_astro, "Lua Astro", 0, astro_create, astro_back, astro_destroy)
