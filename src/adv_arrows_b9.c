#include "game.h"
#include "sfx.h"

/* Bank 9: Adventure 3-slot Special Arrow Inventory + Flat HUD Text Renderer.
   NORMAL arrows are unlimited (slot 0); up to 3 special arrow types (10 shots
   each) are held in adv_arr_type[0..2] / adv_arr_cnt[0..2] (ADV_BSS) and cycled
   with SELECT. Compiled into BANK9/RODATA9/ADV_BSS (~4 KB free). */

static const char b9_arr_lbl[6][6] = {
    "NORMAL", "BOMB  ", "BOLT  ", "PRISM ", "DRILL ", "BRAMB "
};
static const unsigned char b9_arr_len[6] = { 6, 4, 4, 5, 5, 5 };

static void adv_arr_sync_b9(void) {
    unsigned char s = adv_arr_sel;
    if (s >= 1 && s <= ADV_ARROW_SLOTS) {
        s--;
        if (adv_arr_type[s] != ARR_NORMAL && adv_arr_cnt[s] > 0) {
            p_arrtype[0] = adv_arr_type[s];
            p_spec_cnt[0] = adv_arr_cnt[s];
            return;
        }
    }
    adv_arr_sel = 0;
    p_arrtype[0] = ARR_NORMAL;
    p_spec_cnt[0] = 0;
}

static void adv_arr_reset_b9(void) {
    unsigned char i;
    for (i = 0; i < ADV_ARROW_SLOTS; i++) {
        adv_arr_type[i] = ARR_NORMAL;
        adv_arr_cnt[i] = 0;
    }
    adv_arr_sel = 0;
    adv_arr_sync_b9();
}

/* Inputs: zp_st = arrow kind (1..5), zp_sa = shot amount (1..10),
   zp_sx = 0 (pickup: replace active/oldest if full) or 1 (parry: only if already held or free slot). */
static void adv_arr_add_b9(void) {
    unsigned char kind = zp_st;
    unsigned char amt = zp_sa;
    unsigned char no_ow = zp_sx;
    unsigned char i, v;
    if (kind == ARR_NORMAL || kind > ARR_BRAMBLE || amt == 0) return;

    /* 1. Already held in a slot? Refill (capped at ADV_SPEC_MAX=10) & equip. */
    for (i = 0; i < ADV_ARROW_SLOTS; i++) {
        if (adv_arr_type[i] == kind && adv_arr_cnt[i] > 0) {
            v = (unsigned char)(adv_arr_cnt[i] + amt);
            if (v > ADV_SPEC_MAX) v = ADV_SPEC_MAX;
            adv_arr_cnt[i] = v;
            adv_arr_sel = (unsigned char)(i + 1);
            adv_arr_sync_b9();
            hud_dirty |= 1;
            return;
        }
    }

    /* 2. Free slot available? Store & equip. */
    for (i = 0; i < ADV_ARROW_SLOTS; i++) {
        if (adv_arr_type[i] == ARR_NORMAL || adv_arr_cnt[i] == 0) {
            adv_arr_type[i] = kind;
            adv_arr_cnt[i] = (amt > ADV_SPEC_MAX) ? ADV_SPEC_MAX : amt;
            adv_arr_sel = (unsigned char)(i + 1);
            adv_arr_sync_b9();
            hud_dirty |= 1;
            return;
        }
    }

    /* 3. All 3 special slots full. */
    if (no_ow) return;
    if (adv_arr_sel >= 1 && adv_arr_sel <= ADV_ARROW_SLOTS) {
        i = (unsigned char)(adv_arr_sel - 1);
        adv_arr_type[i] = kind;
        adv_arr_cnt[i] = (amt > ADV_SPEC_MAX) ? ADV_SPEC_MAX : amt;
    } else {
        /* Currently on NORMAL: drop oldest (slot 0), shift left, put new in slot 2 */
        adv_arr_type[0] = adv_arr_type[1];
        adv_arr_cnt[0]  = adv_arr_cnt[1];
        adv_arr_type[1] = adv_arr_type[2];
        adv_arr_cnt[1]  = adv_arr_cnt[2];
        adv_arr_type[2] = kind;
        adv_arr_cnt[2]  = (amt > ADV_SPEC_MAX) ? ADV_SPEC_MAX : amt;
        adv_arr_sel = ADV_ARROW_SLOTS;
    }
    adv_arr_sync_b9();
    hud_dirty |= 1;
}

static void adv_arr_cycle_b9(void) {
    unsigned char old = adv_arr_sel;
    unsigned char s = old;
    unsigned char tries;
    for (tries = 0; tries < (ADV_ARROW_SLOTS + 1); tries++) {
        s = (s >= ADV_ARROW_SLOTS) ? 0 : (unsigned char)(s + 1);
        if (s == 0 || (adv_arr_type[s - 1] != ARR_NORMAL && adv_arr_cnt[s - 1] > 0)) break;
    }
    if (s != old) {
        adv_arr_sel = s;
        adv_arr_sync_b9();
        pup_msg_tmr = 0;
        hud_dirty |= 1;
        bank_sfx(SFX_MENU);
    }
}

static void adv_arr_consume_b9(void) {
    unsigned char s;
    if (adv_arr_sel >= 1 && adv_arr_sel <= ADV_ARROW_SLOTS) {
        s = (unsigned char)(adv_arr_sel - 1);
        if (adv_arr_cnt[s] > 0) adv_arr_cnt[s]--;
        if (adv_arr_cnt[s] == 0) {
            while (s < (ADV_ARROW_SLOTS - 1)) {
                adv_arr_type[s] = adv_arr_type[s + 1];
                adv_arr_cnt[s]  = adv_arr_cnt[s + 1];
                s++;
            }
            adv_arr_type[ADV_ARROW_SLOTS - 1] = ARR_NORMAL;
            adv_arr_cnt[ADV_ARROW_SLOTS - 1]  = 0;
            adv_arr_sel = 0;
        }
        adv_arr_sync_b9();
    } else if (p_spec_cnt[0] > 0) {
        p_spec_cnt[0]--;
        if (p_spec_cnt[0] == 0) p_arrtype[0] = ARR_NORMAL;
    }
}

static unsigned char b9_emit_arr_text(unsigned char pos, unsigned char width) {
    unsigned char kind = p_arrtype[0];
    unsigned char cnt = p_spec_cnt[0];
    unsigned char i, n, col, held = 0;
    if (kind > ARR_BRAMBLE) kind = ARR_NORMAL;
    for (i = 0; i < ADV_ARROW_SLOTS; i++) {
        if (adv_arr_type[i] != ARR_NORMAL && adv_arr_cnt[i] > 0) held++;
    }
    n = b9_arr_len[kind];
    for (i = 0; i < n; i++) vram_buf[pos++] = (unsigned char)b9_arr_lbl[kind][i];
    col = n;
    if (kind != ARR_NORMAL) {
        vram_buf[pos++] = ':';
        if (cnt >= 10) {
            vram_buf[pos++] = '1';
            vram_buf[pos++] = (unsigned char)('0' + (cnt - 10));
        } else {
            vram_buf[pos++] = '0';
            vram_buf[pos++] = (unsigned char)('0' + cnt);
        }
        col = (unsigned char)(col + 3);
    }
    if (width == 12 && held > 0) {
        while (col < 9) { vram_buf[pos++] = ' '; col++; }
        vram_buf[pos++] = (unsigned char)('1' + adv_arr_sel);
        vram_buf[pos++] = '-';
        vram_buf[pos++] = (unsigned char)('1' + held);
        col = 12;
    }
    while (col < width) { vram_buf[pos++] = ' '; col++; }
    return pos;
}

static void adv_append_hud_b9(void) {
    unsigned char i, hp, am, dark, pos;
    if (adv.rows > 26) return;
    pos = zp_tmp;
    hp = adv.hp;
    am = p_ammo[0];
    dark = (unsigned char)(adv_custom_chr & 2);

    vram_buf[pos++] = 0x20 | NT_UPD_HORZ;
    vram_buf[pos++] = dark ? 0x26 : 0x22;
    vram_buf[pos++] = dark ? ADV_MAX_HP : (unsigned char)(1 + ADV_MAX_HP + MAX_AMMO);
    vram_buf[pos++] = (hp > 0) ? TILE_HEART_FULL : TILE_HEART_NONE;
    vram_buf[pos++] = (hp > 1) ? TILE_HEART_FULL : TILE_HEART_NONE;
    vram_buf[pos++] = (hp > 2) ? TILE_HEART_FULL : TILE_HEART_NONE;

    if (dark) {
        vram_buf[pos++] = 0x20 | NT_UPD_HORZ;
        vram_buf[pos++] = 0x48;
        vram_buf[pos++] = (unsigned char)(MAX_AMMO + 1 + 12);
        vram_buf[pos++] = (am > 0) ? TILE_AMMO_FULL : TILE_AMMO_NONE;
        vram_buf[pos++] = (am > 1) ? TILE_AMMO_FULL : TILE_AMMO_NONE;
        vram_buf[pos++] = (am > 2) ? TILE_AMMO_FULL : TILE_AMMO_NONE;
        vram_buf[pos++] = ' ';
        pos = b9_emit_arr_text(pos, 12);
    } else {
        vram_buf[pos++] = TILE_EMPTY;
        vram_buf[pos++] = (am > 0) ? TILE_AMMO_FULL : TILE_AMMO_NONE;
        vram_buf[pos++] = (am > 1) ? TILE_AMMO_FULL : TILE_AMMO_NONE;
        vram_buf[pos++] = (am > 2) ? TILE_AMMO_FULL : TILE_AMMO_NONE;
        vram_buf[pos++] = 0x20 | NT_UPD_HORZ;
        if (adv.boss_lock) {
            vram_buf[pos++] = 0x2A;
            vram_buf[pos++] = 8;
            pos = b9_emit_arr_text(pos, 8);
        } else {
            vram_buf[pos++] = 0x32;
            vram_buf[pos++] = 12;
            pos = b9_emit_arr_text(pos, 12);
        }
    }

    if (adv.boss_lock) {
        vram_buf[pos++] = 0x20 | NT_UPD_HORZ;
        vram_buf[pos++] = dark ? 0x36 : 0x34;
        vram_buf[pos++] = (unsigned char)(2 + adv.boss_max_hp);
        vram_buf[pos++] = 'B';
        vram_buf[pos++] = ':';
        for (i = 0; i < adv.boss_max_hp; i++) {
            vram_buf[pos++] = (i < adv.boss_hp) ? TILE_HEART_FULL : TILE_HEART_NONE;
        }
    }
    zp_tmp = pos;
}

/* fn = 6: Prism Arrow (ARR_LASER) 90-degree mirror bounce off 45-degree custom slope tiles.
   Inputs: zp_i = arrow index, zp_sx = old tile col, zp_sy = old tile row (255 if < ARENA_Y_TOP).
   Output: zp_tmp = 1 if reflected, 0 otherwise. */
static void adv_prism_slope_b9(void) {
    unsigned char i = zp_i;
    unsigned int ax = adv_ax[i];
    unsigned int ay = adv_ay[i];
    unsigned char sc, sr, st;
    signed char vx, vy, nvx, nvy;
    unsigned int dx, dy;
    if (ay < ARENA_Y_TOP) return;
    sc = (unsigned char)(ax >> 3);
    sr = (unsigned char)((ay - ARENA_Y_TOP) >> 3);
    if (sr >= adv.rows || sc >= adv.cols) return;
    if (sc == zp_sx && sr == zp_sy) return;
    st = arena_map[ADV_ROW_OFF(sr, adv.rows, adv.cols) + sc];
    if (st < adv_rbounds[2] || st >= adv_rbounds[4]) return;
    vx = a_vx[i];
    vy = a_vy[i];
    if (st < adv_rbounds[3]) {
        nvx = (signed char)(-vy);
        nvy = (signed char)(-vx);
    } else {
        nvx = vy;
        nvy = vx;
    }
    if (nvx == vx && nvy == vy) return;
    a_bounce[i]--;
    a_vx[i] = nvx;
    a_vy[i] = nvy;
    ax = ((unsigned int)sc << 3) + 4;
    ay = (unsigned int)ARENA_Y_TOP + ((unsigned int)sr << 3) + 4;
    adv_ax[i] = ax;
    adv_ay[i] = ay;
    a_subx[i] = 0;
    a_suby[i] = 0;
    dx = ax - adv.cam_x;
    dy = ay - adv.cam_y;
    a_px[i] = (dx > 248U) ? 255 : (unsigned char)dx;
    a_py[i] = (dy >= 232U) ? 255 : (unsigned char)dy;
    {
        unsigned char d;
        if (nvy < -24) {
            if (nvx > 24)       d = DIR_NE;
            else if (nvx < -24) d = DIR_NW;
            else                d = DIR_N;
        } else if (nvy > 24) {
            if (nvx > 24)       d = DIR_SE;
            else if (nvx < -24) d = DIR_SW;
            else                d = DIR_S;
        } else {
            d = (nvx >= 0) ? DIR_E : DIR_W;
        }
        a_dir[i] = d;
    }
    zp_tmp = 1;
}

void __fastcall__ adv_b9_dispatch(unsigned char fn) {
    if (fn == 0)      adv_arr_reset_b9();
    else if (fn == 1) adv_arr_add_b9();
    else if (fn == 2) adv_arr_cycle_b9();
    else if (fn == 3) adv_arr_consume_b9();
    else if (fn == 5) fast_adv_pup_oam_b9();
    else if (fn == 6) adv_prism_slope_b9();
    else              adv_append_hud_b9();
}
