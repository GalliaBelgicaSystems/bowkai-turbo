#include "game.h"
#include "sfx.h"

/* Bank 9: Adventure 3-slot Special Arrow Inventory + Flat HUD Text Renderer.
   NORMAL arrows are unlimited (slot 0); up to 3 special arrow types (10 shots
   each) are held in adv_arr_type[0..2] / adv_arr_cnt[0..2] (ADV_BSS) and cycled
   with SELECT. Compiled into BANK9/RODATA9/ADV_BSS (~4 KB free). */

extern void __fastcall__ fast_adv_hud_b9(void);
extern void __fastcall__ fast_adv_oni_oam_b9(void);

static void adv_arr_sync_b9(void) {
    zp_i = adv_arr_sel;
    if (zp_i >= 1 && zp_i <= ADV_ARROW_SLOTS) {
        zp_i--;
        if (adv_arr_type[zp_i] != ARR_NORMAL && adv_arr_cnt[zp_i] > 0) {
            p_arrtype[0] = adv_arr_type[zp_i];
            p_spec_cnt[0] = adv_arr_cnt[zp_i];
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
    if (adv_arr_sel >= 1 && adv_arr_sel <= ADV_ARROW_SLOTS) {
        zp_i = (unsigned char)(adv_arr_sel - 1);
        if (adv_arr_cnt[zp_i] > 0) adv_arr_cnt[zp_i]--;
        if (adv_arr_cnt[zp_i] == 0) {
            while (zp_i < (ADV_ARROW_SLOTS - 1)) {
                adv_arr_type[zp_i] = adv_arr_type[zp_i + 1];
                adv_arr_cnt[zp_i]  = adv_arr_cnt[zp_i + 1];
                zp_i++;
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

/* fn = 6: Prism Arrow (ARR_LASER) 90-degree mirror bounce off 45-degree custom slope tiles.
   Inputs: zp_i = arrow index, zp_sx = old tile col, zp_sy = old tile row (255 if < ARENA_Y_TOP).
   Output: zp_tmp = 1 if reflected, 0 otherwise. */
static void adv_prism_slope_b9(void) {
    static unsigned char i, sc, sr, st, d;
    static signed char vx, vy, nvx, nvy;
    static unsigned int ax, ay, dx, dy;
    i = zp_i;
    ax = adv_ax[i];
    ay = adv_ay[i];
    if (ay < ARENA_Y_TOP) return;
    sc = (unsigned char)(ax >> 3);
    sr = (unsigned char)((ay - ARENA_Y_TOP) >> 3);
    if (sr >= adv.rows || sc >= adv.cols) return;
    if (sc == zp_sx && sr == zp_sy) return;
    st = arena_map[ADV_ROW_OFF(sr, adv.rows, adv.cols) + sc];
    vx = a_vx[i];
    vy = a_vy[i];
    if (st == TILE_CEIL_SLOPE_L || (adv_custom_chr == 7 && st == TILE_ICE_SLOPE_UP) || (st >= adv_rbounds[2] && st < adv_rbounds[3])) {
        nvx = (signed char)(-vy);
        nvy = (signed char)(-vx);
    } else if (st == TILE_CEIL_SLOPE_R || (adv_custom_chr == 7 && st == TILE_ICE_SLOPE_DN) || (st >= adv_rbounds[3] && st < adv_rbounds[4])) {
        nvx = vy;
        nvy = vx;
    } else {
        return;
    }
    if (nvx == vx && nvy == vy) return;
    a_bounce[i]--;
    a_vx[i] = nvx;
    a_vy[i] = nvy;
    ax = ((unsigned int)sc << 3) + 4;
    ay = (unsigned int)ARENA_Y_TOP + ((unsigned int)sr << 3) + 4;
    if (st == TILE_CEIL_SLOPE_L || st == TILE_CEIL_SLOPE_R) {
        /* Exit the COL_SOLID ceiling slope tile immediately along (nvx, nvy) so next frame doesn't wall-bounce */
        if (nvx > 0) ax = ((unsigned int)sc << 3) + 8;
        else if (nvx < 0 && sc > 0) ax = ((unsigned int)sc << 3) - 1;
        if (nvy > 0) ay = (unsigned int)ARENA_Y_TOP + ((unsigned int)sr << 3) + 8;
        else if (nvy < 0 && sr > 0) ay = (unsigned int)ARENA_Y_TOP + ((unsigned int)sr << 3) - 1;
    }
    adv_ax[i] = ax;
    adv_ay[i] = ay;
    a_subx[i] = 0;
    a_suby[i] = 0;
    dx = ax - adv.cam_x;
    dy = ay - adv.cam_y;
    a_px[i] = (dx > 248U) ? 255 : (unsigned char)dx;
    a_py[i] = (dy >= 232U) ? 255 : (unsigned char)dy;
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
    zp_tmp = 1;
}

/* Post-load CHR & Ice-Blue Sprite Palette hook called from adv_load_stage_b2 (BANK2). */
static void adv_oni_postload_b9(void) {
    unsigned char c, has_oni = 0, has_skel = 0, has_spider = 0;
    pal_col(22, (adv.stage >= 3 && adv.stage < 6) ? 0x21 : 0x12);
    if (!adv_boss_rush || adv.has_portal) {
        for (c = 0; c < MAX_ADV_ENEMIES; c++) {
            if (adv.en_type[c] == EN_ONI) has_oni = 1;
            else if (adv.en_type[c] == EN_SKEL) has_skel = 1;
            else if (adv.en_type[c] == EN_SPIDER) has_spider = 1;
        }
        if (has_oni) {
            *(volatile unsigned char *)0x8000 = 3;
            *(volatile unsigned char *)0x8001 = R3_ADV_ICE_ONI;
            *(volatile unsigned char *)0x8000 = 5;
            *(volatile unsigned char *)0x8001 = R5_ADV_ICE_ONI;
        } else if (has_spider) {
            *(volatile unsigned char *)0x8000 = 5;
            *(volatile unsigned char *)0x8001 = R5_ADV_SPIDER;
        } else if (has_skel && (adv.stage < 6 || adv.stage >= 9)) {
            /* Map R5_ADV_ICE_SKEL (251) so Shield Skeleton coexists with Wanyudo (R3) on Ice/non-Hell zones! */
            *(volatile unsigned char *)0x8000 = 5;
            *(volatile unsigned char *)0x8001 = R5_ADV_ICE_SKEL;
        }
    }
}

/* fn = 8: Bottom-left Prism Arrow refill spawner & collector during Tamamo-no-Mae boss fight.
   Input: zp_sx = 1 if player touched the active bottom-left refill crystal, 0 to check empty stock. */
static void adv_tamamo_prism_b9(void) {
    if (zp_sx) {
        zp_st = ARR_LASER;
        zp_sa = ADV_SPEC_MAX;
        zp_sx = 0;
        adv_arr_add_b9();
        adv.en_type[9] = 0;
        bank_sfx(SFX_POWERUP);
        return;
    }
    if (!((adv_arr_type[0] == ARR_LASER && adv_arr_cnt[0] > 0) ||
          (adv_arr_type[1] == ARR_LASER && adv_arr_cnt[1] > 0) ||
          (adv_arr_type[2] == ARR_LASER && adv_arr_cnt[2] > 0))) {
        adv.en_type[9] = 0x55;
    }
}

/* fn = 9: Switch activation (Combo 2-button/2-gate, Custom 1-gate Drill/Prism, Classic/ON-OFF).
   Inputs: zp_i = arrow index, zp_st = hit tile id. Shared loop keeps PRG9 compact. */
static void adv_switch_b9(void) {
    /* zp_sa: 0=classic('D'->open), 1=legacy custom(sw->ON,door->empty),
              2=combo Gate 1 (bit7=1 -> empty), 3=combo Gate 2 (bit7=0 -> empty) */
    if (adv_custom_chr) {
        if (!(sw_flags & SWF_DRILL_DOOR)) return;
        if (sw_flags & SWF_HAS_B) {
            zp_tmp = a_kind[zp_i];
            if (zp_st == TILE_DRILL_SW) {
                if (zp_tmp != ARR_DRILL) return;
                sw_tmr = 150;
                zp_sa = 2;
            } else {
                if ((zp_tmp != ARR_LASER && !(adv.stage == 5 && adv_zone_cur == 1)) ||
                    (sw_flags & SWF_STATE)) return;
                sw_flags |= SWF_STATE;
                zp_sa = 3;
            }
        } else {
            if (sw_flags & SWF_STATE) return;
            sw_flags |= SWF_STATE;
            zp_sa = 1;
        }
        shake_tmr = 10;
    } else if (sw_flags & SWF_HAS_B) {
        if (sw_tmr) return;
        sw_tmr = 12;
        sw_flags = (unsigned char)((sw_flags ^ SWF_STATE) | SWF_PEND);
        bank_sfx(SFX_POWERUP);
        return;
    } else {
        sw_tmr = 240;
        zp_sa = 0;
    }
    for (zp_sx = 0; zp_sx < sw_cnt; zp_sx++) {
        zp_px = sw_c[zp_sx];
        zp_py = sw_r[zp_sx];
        if (zp_sa == 2 && !(zp_py & 0x80)) continue;
        if (zp_sa == 3 && (zp_py & 0x80))  continue;
        zp_tmp = !zp_sa ? TILE_GATE_OPEN
               : ((zp_sa == 1 && (zp_py & 0x80)) ? TILE_DRILL_SW_ON
                                                 : adv_empty_tile_rc((unsigned char)(((zp_py & 1) << 1) | (zp_px & 1))));
        zp_py &= 0x7F;
        arena_map[ADV_ROW_OFF(zp_py, adv.rows, adv.cols) + zp_px] = zp_tmp;
    }
    sw_q_idx = 0;
    bank_sfx(SFX_POWERUP);
}

void __fastcall__ adv_b9_dispatch(unsigned char fn) {
    if (fn == 0)      adv_arr_reset_b9();
    else if (fn == 1) adv_arr_add_b9();
    else if (fn == 2) adv_arr_cycle_b9();
    else if (fn == 3) adv_arr_consume_b9();
    else if (fn == 5) {
        if (adv_ext_mask & EXT_PUP) fast_adv_pup_oam_b9();
        if (adv_ext_mask & (EXT_ONI | EXT_SKEL | EXT_SPIDER)) fast_adv_oni_oam_b9();
    }
    else if (fn == 6) adv_prism_slope_b9();
    else if (fn == 7) adv_oni_postload_b9();
    else if (fn == 8) adv_tamamo_prism_b9();
    else if (fn == 9) adv_switch_b9();
    else              fast_adv_hud_b9();
}
