/* BANK0: Audio engine — 22 SFX + 30 banked RETRO//DAW NES 2A03 BGM tracks.
 *
 * BGM songs live in dedicated MMC1 PRG banks (BANK7, BANK8, BANK9), compiled
 * from music .rdaw files by tools/compile_music.py. On each 16th-note boundary,
 * main.c's audio_frame() switches to the song's bank, calls music_step_bN()
 * to decode 1 row (4 channels) into ZEROPAGE, switches back to BANK0, and
 * calls bgm_apply_b0() to trigger notes. Every other frame stays in BANK0 and
 * steps smooth 60Hz software volume envelopes on SQ2, SQ1, and NOISE drums.
 */
#define MUSIC_DEFINE_TABLES
#include "game.h"
#include "sfx.h"

/* 96-note NES 2A03 Pulse period table (MIDI 24..119 = C1..B8), split LO/HI.
 * Matches RETRO//DAW's NES_PULSE_PERIOD[96]; HI has length-counter bit 0x08. */
static const unsigned char pulse_lo[96] = {
    0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xF1, 0x7F, 0x13,
    0xAD, 0x4D, 0xF3, 0x9D, 0x4C, 0x00, 0xB8, 0x74, 0x34, 0xF8, 0xBF, 0x89,
    0x56, 0x26, 0xF9, 0xCE, 0xA6, 0x80, 0x5C, 0x3A, 0x1A, 0xFB, 0xDF, 0xC4,
    0xAB, 0x93, 0x7C, 0x67, 0x52, 0x3F, 0x2D, 0x1C, 0x0C, 0xFD, 0xEF, 0xE1,
    0xD5, 0xC9, 0xBD, 0xB3, 0xA9, 0x9F, 0x96, 0x8E, 0x86, 0x7E, 0x77, 0x70,
    0x6A, 0x64, 0x5E, 0x59, 0x54, 0x4F, 0x4B, 0x46, 0x42, 0x3F, 0x3B, 0x38,
    0x34, 0x31, 0x2F, 0x2C, 0x29, 0x27, 0x25, 0x23, 0x21, 0x1F, 0x1D, 0x1B,
    0x1A, 0x18, 0x17, 0x15, 0x14, 0x13, 0x12, 0x11, 0x10, 0x0F, 0x0E, 0x0D
};
static const unsigned char pulse_hi[96] = {
    0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F, 0x0F,
    0x0E, 0x0E, 0x0D, 0x0D, 0x0D, 0x0D, 0x0C, 0x0C, 0x0C, 0x0B, 0x0B, 0x0B,
    0x0B, 0x0B, 0x0A, 0x0A, 0x0A, 0x0A, 0x0A, 0x0A, 0x0A, 0x09, 0x09, 0x09,
    0x09, 0x09, 0x09, 0x09, 0x09, 0x09, 0x09, 0x09, 0x09, 0x08, 0x08, 0x08,
    0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08,
    0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08,
    0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08,
    0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08
};

/* 96-note NES 2A03 Triangle period table (MIDI 24..119 = C1..B8), split LO/HI.
 * Matches RETRO//DAW's NES_TRIANGLE_PERIOD[96]; HI has length-counter bit 0x08. */
static const unsigned char tri_lo[96] = {
    0xAD, 0x4D, 0xF3, 0x9D, 0x4C, 0x00, 0xB8, 0x74, 0x34, 0xF8, 0xBF, 0x89,
    0x56, 0x26, 0xF9, 0xCE, 0xA6, 0x80, 0x5C, 0x3A, 0x1A, 0xFB, 0xDF, 0xC4,
    0xAB, 0x93, 0x7C, 0x67, 0x52, 0x3F, 0x2D, 0x1C, 0x0C, 0xFD, 0xEF, 0xE1,
    0xD5, 0xC9, 0xBD, 0xB3, 0xA9, 0x9F, 0x96, 0x8E, 0x86, 0x7E, 0x77, 0x70,
    0x6A, 0x64, 0x5E, 0x59, 0x54, 0x4F, 0x4B, 0x46, 0x42, 0x3F, 0x3B, 0x38,
    0x34, 0x31, 0x2F, 0x2C, 0x29, 0x27, 0x25, 0x23, 0x21, 0x1F, 0x1D, 0x1B,
    0x1A, 0x18, 0x17, 0x15, 0x14, 0x13, 0x12, 0x11, 0x10, 0x0F, 0x0E, 0x0D,
    0x0C, 0x0C, 0x0B, 0x0A, 0x0A, 0x09, 0x08, 0x08, 0x07, 0x07, 0x06, 0x06
};
static const unsigned char tri_hi[96] = {
    0x0E, 0x0E, 0x0D, 0x0D, 0x0D, 0x0D, 0x0C, 0x0C, 0x0C, 0x0B, 0x0B, 0x0B,
    0x0B, 0x0B, 0x0A, 0x0A, 0x0A, 0x0A, 0x0A, 0x0A, 0x0A, 0x09, 0x09, 0x09,
    0x09, 0x09, 0x09, 0x09, 0x09, 0x09, 0x09, 0x09, 0x09, 0x08, 0x08, 0x08,
    0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08,
    0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08,
    0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08,
    0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08,
    0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08, 0x08
};

/* 60Hz software volume envelopes (8 frames, last value holds until note-off):
 * 0 = SHINOBUE (warm smooth sustain)
 * 1 = SHAMISEN (snappy bachi pluck)
 * 2 = KOTO     (bright fast pluck)
 * 3 = DRONE    (steady dark foundation)
 * 4 = PROWL    (bold arena lead) */
static const unsigned char env_tbl[40] = {
    5, 7, 8, 8, 8, 7, 7, 6,
    9, 8, 6, 5, 4, 3, 2, 1,
    8, 6, 4, 3, 2, 2, 1, 1,
    5, 5, 5, 4, 4, 4, 3, 3,
    8, 8, 7, 6, 5, 4, 3, 2
};

/* NES Noise drum periods & 8-entry power-of-2 decay envelopes (zero 6502 mul!)
 * 1=KICK(O-daiko), 2=SNARE, 3=TOM L, 4=TOM H, 5=CLAP(Hyoshigi), 6=C-HAT, 7=O-HAT */
static const unsigned char drm_lo_tbl[8] = {
    0x00, 0x0F, 0x06, 0x0D, 0x09, 0x04, 0x02, 0x03
};
static const unsigned char drm_env_tbl[64] = {
    0, 0, 0, 0, 0, 0, 0, 0,
    9, 6, 4, 2, 0, 0, 0, 0,
    8, 6, 4, 2, 1, 0, 0, 0,
    7, 5, 3, 1, 0, 0, 0, 0,
    6, 4, 2, 1, 0, 0, 0, 0,
    6, 3, 1, 0, 0, 0, 0, 0,
    3, 1, 0, 0, 0, 0, 0, 0,
    5, 3, 2, 1, 0, 0, 0, 0
};

/* Arena -> dedicated fight theme lookup (matches src/arenas_content.h order) */
static const unsigned char arena_bgm_tbl[ARENA_COUNT] = {
    BGM_ARENA_DOJO,
    BGM_ARENA_TORII,
    BGM_ARENA_ONI,
    BGM_ARENA_PEAKS,
    BGM_ARENA_TEMPLE,
    BGM_ARENA_KEEP
};

/* Boss type (0..17 from src/game.h) -> dedicated Yokai boss theme */
static const unsigned char boss_bgm_tbl[18] = {
    BGM_BOSS_SHOGUN,      /*  0: BOSS_TENGU */
    BGM_BOSS_SHOGUN,      /*  1: BOSS_SHOGUN */
    BGM_BOSS_OROCHI,      /*  2: BOSS_OROCHI */
    BGM_BOSS_TAMAMO,      /*  3: BOSS_TAMAMO */
    BGM_BOSS_SHOGUN,      /*  4: BOSS_KENSHIN */
    BGM_BOSS_SHOGUN,      /*  5: BOSS_NOBUNAGA */
    BGM_BOSS_OROCHI,      /*  6: BOSS_SHINGEN */
    BGM_BOSS_TAMAMO,      /*  7: BOSS_YUKIMURA */
    BGM_BOSS_YUKIONNA,    /*  8: BOSS_YUKIONNA */
    BGM_BOSS_TSUCHIGUMO,  /*  9: BOSS_TSUCHIGUMO */
    BGM_BOSS_ONI,         /* 10: BOSS_ONI */
    BGM_BOSS_GASHADOKURO, /* 11: BOSS_GASHADOKURO */
    BGM_BOSS_OROCHI,      /* 12: BOSS_OROCHI_FULL */
    BGM_BOSS_NUREONNA,    /* 13: BOSS_NUREONNA */
    BGM_BOSS_SHOGUN,      /* 14: BOSS_RAIJIN */
    BGM_BOSS_ONI,         /* 15: BOSS_USHIONI */
    BGM_BOSS_YUKIONNA,    /* 16: BOSS_KAMAITACHI */
    BGM_BOSS_OROCHI       /* 17: BOSS_OTAKEMARU (Final Boss!) */
};

/* ZEROPAGE music decoder state (zero cost in $0300-$07FF BSS / C stack!) */
#pragma bss-name(push, "ZEROPAGE")
unsigned char bgm_local;
unsigned char bgm_need_init;
unsigned char bgm_step_hi;
unsigned char bgm_step_lo;
unsigned char bgm_sq2_cfg;
unsigned char bgm_sq1_cfg;
unsigned int  bgm_total_rows;
unsigned int  bgm_row;
const unsigned char *bgm_p_sq2;
const unsigned char *bgm_p_sq1;
const unsigned char *bgm_p_tri;
unsigned char bgm_w_sq2;
unsigned char bgm_w_sq1;
unsigned char bgm_w_tri;
unsigned char bgm_ev_sq2;
unsigned char bgm_ev_sq1;
unsigned char bgm_ev_tri;
unsigned char bgm_ev_drm;
static unsigned char bgm_track;
static unsigned char bgm_bank;
static unsigned char bgm_paused;
static unsigned char bgm_tick;
static unsigned char bgm_accum_lo;
static unsigned char sq2_on;
static unsigned char sq2_env_pos;
static unsigned char sq1_on;
static unsigned char sq1_env_pos;
static unsigned char drm_kind;
static unsigned char drm_pos;
static unsigned char sfx_id;
static unsigned char sfx_rem;
static unsigned char sfx_last_hi;
static const unsigned char *sfx_cur;
static unsigned char noise_sfx_tmr;
static unsigned char noise_sfx_id;
static unsigned char boss_was_alive;
static unsigned char shriek_active;
static unsigned char shriek_wave;
static unsigned char shriek_sub;
static unsigned char shriek_hi1;
static unsigned char shriek_hi2;
unsigned char nmi_last;
unsigned char bgm_pumping;
static unsigned char bgm_queued;
#pragma bss-name(pop)

void sfx_init_b0(void) {
    APU_STATUS = 0x0F;
    APU_SQ1_VOL = 0x30;
    APU_SQ2_VOL = 0x30;
    APU_TRI_CTRL = 0x00;
    APU_NOISE_VOL = 0x30;
    sfx_id = SFX_NONE;
    sfx_rem = 0;
    sfx_last_hi = 0xFF;
    noise_sfx_tmr = 0;
    noise_sfx_id = SFX_NONE;
    boss_was_alive = 0;
    shriek_active = 0;
    shriek_wave = 0;
    shriek_sub = 0;
    shriek_hi1 = 0xFF;
    shriek_hi2 = 0xFF;
    bgm_queued = BGM_OFF;
    bgm_track = BGM_OFF;
    bgm_bank = 0;
    bgm_paused = 0;
    sq2_on = 0;
    sq1_on = 0;
    drm_kind = 0;
}

/* Kirby-inspired shaped SFX frame streams: 3 bytes per 60Hz frame (vol, lo, hi).
 * Pre-packed at compile time so step_sfx() needs zero 6502 multiplies or shifts. */
#define SF(v, p) (unsigned char)(v), (unsigned char)((p) & 0xFF), (unsigned char)((((p) >> 8) & 0x07) | 0x08)

/* 1: SFX_JUMP — bubbly upward Kirby boing-chirp (25% pulse, 9f) */
static const unsigned char sfx_jump_s[] = {
    SF(0x77,420), SF(0x78,360), SF(0x78,305), SF(0x77,258), SF(0x76,220),
    SF(0x75,188), SF(0x74,165), SF(0x73,150), SF(0x71,142)
};
/* 2: SFX_DRAW — delicate woody bowstring tension creak (50% pulse, 4f) */
static const unsigned char sfx_draw_s[] = {
    SF(0xB4,440), SF(0xB5,390), SF(0xB4,355), SF(0xB2,330)
};
/* 3: SFX_SHOOT — snappy feathered fwip-twang (25% pulse, 7f + 3f airy puff) */
static const unsigned char sfx_shoot_s[] = {
    SF(0x78,155), SF(0x77,185), SF(0x76,225), SF(0x75,275), SF(0x74,330),
    SF(0x72,380), SF(0x71,420)
};
/* 4: SFX_STICK — crisp hollow wood thok (50% pulse, 4f + 2f wood tap) */
static const unsigned char sfx_stick_s[] = {
    SF(0xB6,340), SF(0xB5,450), SF(0xB3,560), SF(0xB1,640)
};
/* 5: SFX_PICKUP — cheerful 2-note Kirby b'ding! (E5 -> A5, 25% pulse, 7f) */
static const unsigned char sfx_pick_s[] = {
    SF(0x77,169), SF(0x75,169), SF(0x78,126), SF(0x77,126), SF(0x75,126),
    SF(0x73,126), SF(0x71,126)
};
/* 6: SFX_CATCH — sparkling 4-note parry bling! (A4->C5->E5->A5, 50% pulse, 10f) */
static const unsigned char sfx_catch_s[] = {
    SF(0xB8,253), SF(0xB9,213), SF(0xB9,169), SF(0xB9,169), SF(0xB9,126),
    SF(0xB8,126), SF(0xB6,126), SF(0xB4,126), SF(0xB2,126), SF(0xB1,126)
};
/* 7: SFX_DEATH — tumbling bouncy stair-step KO spiral (25% pulse, 16f + 8f puff) */
static const unsigned char sfx_death_s[] = {
    SF(0x78,180), SF(0x78,165), SF(0x78,220), SF(0x77,200), SF(0x77,265), SF(0x76,245),
    SF(0x76,320), SF(0x75,300), SF(0x75,380), SF(0x74,430), SF(0x74,490), SF(0x73,550),
    SF(0x73,620), SF(0x72,690), SF(0x72,760), SF(0x71,820)
};
/* 8: SFX_MENU — cute light Kirby pip (25% pulse, 4f) */
static const unsigned char sfx_menu_s[] = {
    SF(0x76,253), SF(0x75,213), SF(0x73,190), SF(0x71,190)
};
/* 9: SFX_ACCEPT — bright ba-ding confirm (E5 -> A5, 25% pulse, 9f) */
static const unsigned char sfx_acc_s[] = {
    SF(0x77,169), SF(0x76,169), SF(0x74,169), SF(0x78,126), SF(0x77,126),
    SF(0x75,126), SF(0x74,126), SF(0x72,126), SF(0x71,126)
};
/* 10: SFX_WIN — triumphant pentatonic Kirby-samurai chime (50% pulse, 20f) */
static const unsigned char sfx_win_s[] = {
    SF(0xB8,253), SF(0xB7,253), SF(0xB5,253), SF(0xB8,225), SF(0xB6,225),
    SF(0xB8,213), SF(0xB7,213), SF(0xB5,213), SF(0xB9,169), SF(0xB8,169),
    SF(0xB6,169), SF(0xB5,169), SF(0xB9,126), SF(0xB9,126), SF(0xB8,126),
    SF(0xB7,126), SF(0xB5,126), SF(0xB4,126), SF(0xB2,126), SF(0xB1,126)
};
/* 11: SFX_POWERUP — joyful sparkling pickup arpeggio (25% pulse, 14f) */
static const unsigned char sfx_pup_s[] = {
    SF(0x77,253), SF(0x76,253), SF(0x78,213), SF(0x76,213), SF(0x78,169),
    SF(0x76,169), SF(0x79,126), SF(0x77,126), SF(0x77,169), SF(0x79,126),
    SF(0x77,126), SF(0x75,126), SF(0x73,126), SF(0x71,126)
};
/* 12: SFX_BOMB — chunky retro sub-drop + rolling noise boom (50% pulse, 10f + 12f) */
static const unsigned char sfx_bomb_s[] = {
    SF(0xB8,240), SF(0xB7,310), SF(0xB6,390), SF(0xB5,480), SF(0xB4,570),
    SF(0xB3,660), SF(0xB3,740), SF(0xB2,810), SF(0xB1,870), SF(0xB1,920)
};
/* 13: SFX_SHIELD — bouncy bubble-ring pop (50% pulse, 10f + 3f pop) */
static const unsigned char sfx_shd_s[] = {
    SF(0xB7,253), SF(0xB8,213), SF(0xB7,190), SF(0xB8,169), SF(0xB6,190),
    SF(0xB7,169), SF(0xB6,142), SF(0xB4,142), SF(0xB2,142), SF(0xB1,142)
};
/* 14: SFX_DASH — breezy upward zip-whoosh (50% pulse, 6f + 4f wind) */
static const unsigned char sfx_dash_s[] = {
    SF(0xB6,310), SF(0xB7,250), SF(0xB6,200), SF(0xB5,168), SF(0xB3,150), SF(0xB1,140)
};
/* 15: SFX_OVERTIME — urgent double warning chime (E5->F5 x2, 25% pulse, 14f) */
static const unsigned char sfx_ot_s[] = {
    SF(0x78,169), SF(0x76,169), SF(0x79,159), SF(0x77,159), SF(0x75,159), SF(0x73,159), SF(0x71,159),
    SF(0x78,169), SF(0x76,169), SF(0x79,159), SF(0x77,159), SF(0x75,159), SF(0x73,159), SF(0x71,159)
};
/* 16: SFX_BOOT — warm iconic Game-Boy/Kirby startup chime (50% pulse, 16f) */
static const unsigned char sfx_boot_s[] = {
    SF(0xB7,253), SF(0xB6,253), SF(0xB4,253), SF(0xB7,213), SF(0xB6,213), SF(0xB4,213),
    SF(0xB8,169), SF(0xB7,169), SF(0xB5,169), SF(0xB9,126), SF(0xB8,126), SF(0xB7,126),
    SF(0xB5,126), SF(0xB4,126), SF(0xB2,126), SF(0xB1,126)
};
/* 17: SFX_PORTAL — whimsical swirling warp shimmer (50% pulse, 10f) */
static const unsigned char sfx_port_s[] = {
    SF(0xB6,284), SF(0xB7,213), SF(0xB7,169), SF(0xB6,213), SF(0xB7,142),
    SF(0xB6,169), SF(0xB5,126), SF(0xB4,142), SF(0xB2,112), SF(0xB1,126)
};
/* 18: SFX_BREAK — juicy Kirby enemy/boss hit & block pop! (smack + pop, 9f + 4f) */
static const unsigned char sfx_brk_s[] = {
    SF(0x79,215), SF(0x78,165), SF(0x77,255), SF(0x77,310), SF(0x76,225),
    SF(0x75,182), SF(0x74,152), SF(0x72,136), SF(0x71,126)
};
/* 19: SFX_CLANG — crisp metallic armor/parry tink-ring (12.5% pulse, 7f + 2f spark) */
static const unsigned char sfx_clg_s[] = {
    SF(0x38,112), SF(0x36,142), SF(0x37,112), SF(0x35,142), SF(0x34,112), SF(0x32,112), SF(0x31,112)
};
/* 20: SFX_HURT — expressive Kirby ow-wobble downward vibrato (12.5%->25% pulse, 12f + 5f) */
static const unsigned char sfx_hurt_s[] = {
    SF(0x39,190), SF(0x38,235), SF(0x78,205), SF(0x77,265), SF(0x77,230), SF(0x76,305),
    SF(0x76,270), SF(0x75,350), SF(0x74,390), SF(0x73,430), SF(0x72,470), SF(0x71,510)
};

static const unsigned char sfx_len_tbl[23] = {
    0, 9, 4, 7, 4, 7, 10, 16, 4, 9, 20, 14, 10, 10, 6, 14, 16, 10, 9, 7, 12, 0, 0
};
static const unsigned char sfx_nlen_tbl[23] = {
    0, 0, 0, 3, 2, 0, 0, 8, 0, 0, 0, 0, 12, 3, 4, 0, 0, 0, 4, 2, 5, 3, 28
};
static const unsigned char * const sfx_ptr_tbl[23] = {
    0, sfx_jump_s, sfx_draw_s, sfx_shoot_s, sfx_stick_s, sfx_pick_s, sfx_catch_s,
    sfx_death_s, sfx_menu_s, sfx_acc_s, sfx_win_s, sfx_pup_s, sfx_bomb_s, sfx_shd_s,
    sfx_dash_s, sfx_ot_s, sfx_boot_s, sfx_port_s, sfx_brk_s, sfx_clg_s, sfx_hurt_s, 0, 0
};

/* Explicit SFX priority tiers (higher value protects active sound from lower-tier clicks) */
static const unsigned char sfx_prio[23] = {
    0, /* SFX_NONE */
    1, /* SFX_JUMP */
    1, /* SFX_DRAW */
    1, /* SFX_SHOOT */
    1, /* SFX_STICK */
    1, /* SFX_PICKUP */
    2, /* SFX_CATCH */
    3, /* SFX_DEATH */
    1, /* SFX_MENU */
    2, /* SFX_ACCEPT */
    4, /* SFX_WIN */
    2, /* SFX_POWERUP */
    2, /* SFX_BOMB */
    2, /* SFX_SHIELD */
    1, /* SFX_DASH */
    3, /* SFX_OVERTIME */
    2, /* SFX_BOOT */
    1, /* SFX_PORTAL */
    2, /* SFX_BREAK (enemy/boss hit!) */
    1, /* SFX_CLANG */
    3, /* SFX_HURT */
    0, /* SFX_SLIDE */
    0  /* SFX_GEYSER (pressurized steam/lava eruption hiss — yields to combat SFX) */
};

/* 24-frame core Yokai Boss Death Shriek contour (4 reverberating echo waves = 96f = 1.6s).
 * SQ1 plays the primary screech, SQ2 plays a real 5-frame (~83ms) delayed & detuned
 * reverb reflection, and NOISE layers an eerie fading dissolution rush. */
static const unsigned int shriek_per[24] = {
    112,  98, 118, 102, 126, 108,
    138, 116, 152, 128, 168, 142,
    184, 158, 202, 174, 224, 194,
    248, 218, 274, 246, 304, 336
};
/* Per-wave (0..3) primary SQ1 duty, detune offset, starting peak vol, echo SQ2 duty, noise period */
static const unsigned char shriek_duty1[4] = { 0x30, 0x70, 0xB0, 0xB0 }; /* 12.5% -> 25% -> 50% -> 50% */
static const unsigned char shriek_duty2[4] = { 0x70, 0xB0, 0xB0, 0xB0 };
static const unsigned char shriek_det[4]   = {    0,   10,   22,   36 };
static const unsigned char shriek_v1[4]    = {   14,    9,    5,    3 };
static const unsigned char shriek_v2[4]    = {   10,    6,    3,    2 };
static const unsigned char shriek_vn[4]    = {    9,    5,    3,    1 };
static const unsigned char shriek_nlo[4]   = { 0x04, 0x07, 0x0A, 0x0C };

static void start_boss_shriek(void) {
    /* Stop all music and competing SFX immediately so the shriek echoes into silence */
    bgm_track = BGM_OFF;
    bgm_bank = 0;
    bgm_need_init = 0;
    bgm_paused = 0;
    sq2_on = 0;
    sq1_on = 0;
    drm_kind = 0;
    sfx_rem = 0;
    sfx_id = SFX_NONE;
    noise_sfx_tmr = 0;
    noise_sfx_id = SFX_NONE;
    APU_TRI_CTRL = 0x00;
    APU_SQ1_SWEEP = 0x08;
    APU_SQ2_SWEEP = 0x08;
    APU_SQ1_VOL = 0x30;
    APU_SQ2_VOL = 0x30;
    APU_NOISE_VOL = 0x30;

    shriek_active = 1;
    shriek_wave = 0;
    shriek_sub = 0;
    shriek_hi1 = 0xFF;
    shriek_hi2 = 0xFF;
}

static void step_boss_shriek(void) {
    unsigned char w = shriek_wave;
    unsigned char f = shriek_sub;
    unsigned char decay = (unsigned char)(f >> 2); /* 0..5 across 24 frames */
    unsigned char v, hi;
    unsigned int p;

    /* SQ1: Primary shriek / echo burst */
    v = shriek_v1[w];
    v = (v > decay) ? (unsigned char)(v - decay) : 0;
    if (v > 0) {
        p = shriek_per[f] + shriek_det[w];
        hi = (unsigned char)((p >> 8) & 0x07) | 0x08;
        APU_SQ1_VOL = shriek_duty1[w] | v;
        APU_SQ1_LO  = (unsigned char)(p & 0xFF);
        if (hi != shriek_hi1) { APU_SQ1_HI = hi; shriek_hi1 = hi; }
    } else {
        APU_SQ1_VOL = 0x30;
    }

    /* SQ2: 5-frame (~83ms) delayed, slightly detuned reverb reflection */
    if (f >= 5 || w > 0) {
        unsigned char f2 = (f >= 5) ? (unsigned char)(f - 5) : (unsigned char)(f + 19);
        unsigned char w2 = (f >= 5) ? w : (unsigned char)(w - 1);
        unsigned char d2 = (unsigned char)(f2 >> 2);
        v = shriek_v2[w2];
        v = (v > d2) ? (unsigned char)(v - d2) : 0;
        if (v > 0) {
            p = shriek_per[f2] + shriek_det[w2] + 4;
            hi = (unsigned char)((p >> 8) & 0x07) | 0x08;
            APU_SQ2_VOL = shriek_duty2[w2] | v;
            APU_SQ2_LO  = (unsigned char)(p & 0xFF);
            if (hi != shriek_hi2) { APU_SQ2_HI = hi; shriek_hi2 = hi; }
        } else {
            APU_SQ2_VOL = 0x30;
        }
    } else {
        APU_SQ2_VOL = 0x30;
    }

    /* NOISE: Supernatural wind/dissolution echo wash */
    v = shriek_vn[w];
    v = (v > decay) ? (unsigned char)(v - decay) : 0;
    if (v > 0) {
        APU_NOISE_VOL = 0x30 | v;
        APU_NOISE_LO  = shriek_nlo[w];
        APU_NOISE_HI  = 0x08;
    } else {
        APU_NOISE_VOL = 0x30;
    }

    shriek_sub++;
    if (shriek_sub >= 24) {
        shriek_sub = 0;
        shriek_wave++;
        if (shriek_wave >= 4) {
            shriek_active = 0;
            shriek_hi1 = 0xFF;
            shriek_hi2 = 0xFF;
            APU_SQ1_VOL = 0x30;
            APU_SQ2_VOL = 0x30;
            APU_NOISE_VOL = 0x30;
            if (bgm_queued != BGM_OFF) {
                unsigned char q = bgm_queued;
                bgm_queued = BGM_OFF;
                bgm_start_b0(q);
            }
        }
    }
}

void sfx_trigger_b0(unsigned char id) {
    unsigned char n;
    if (id == SFX_NONE || id >= sizeof(sfx_prio)) return;
    /* Let the boss death shriek echo uninterrupted (suppress competing SFX_WIN/BREAK) */
    if (shriek_active && (id == SFX_WIN || id == SFX_BREAK)) return;
    /* Protect higher-priority SFX (e.g. WIN/DEATH/HURT/CATCH/BREAK) from lower-tier replacement */
    if (sfx_rem > 0 && sfx_prio[id] < sfx_prio[sfx_id]) {
        return;
    }
    n = sfx_len_tbl[id];
    if (n > 0) {
        sfx_id = id;
        sfx_rem = n;
        sfx_cur = sfx_ptr_tbl[id];
        sfx_last_hi = 0xFF; /* force clean initial phase load on frame 0 */
        /* Mute BGM SQ1 envelope so SFX owns SQ1 cleanly without stale sustain */
        sq1_on = 0;
    }
    n = sfx_nlen_tbl[id];
    if (n > 0) {
        if (noise_sfx_tmr == 0 || sfx_prio[id] >= sfx_prio[noise_sfx_id]) {
            noise_sfx_id = id;
            noise_sfx_tmr = n;
            drm_kind = 0;
        }
    }
}

void bgm_start_b0(unsigned char track) {
    if (track >= BGM_COUNT) track = BGM_OFF;
    /* If Adventure Clear victory music is requested while the final boss shriek is
     * still echoing, queue it so the shriek fades out cleanly first. */
    if (shriek_active && track == BGM_VICTORY) {
        bgm_queued = BGM_VICTORY;
        return;
    }
    shriek_active = 0;
    bgm_queued = BGM_OFF;
    bgm_track = track;
    bgm_bank = bgm_song_bank[track];
    bgm_local = bgm_song_local[track];
    bgm_need_init = (track != BGM_OFF) ? 1 : 0;
    bgm_tick = 1;
    bgm_accum_lo = 0;
    bgm_paused = 0;
    sq2_on = 0;
    sq1_on = 0;
    drm_kind = 0;
    /* Unconditionally silence noise & held BGM channels on track change so no
     * frozen drum/SFX white noise ever carries across a screen transition. */
    noise_sfx_tmr = 0;
    noise_sfx_id = SFX_NONE;
    APU_SQ2_VOL = 0x30;
    APU_TRI_CTRL = 0x00;
    APU_NOISE_VOL = 0x30;
    if (sfx_rem == 0) APU_SQ1_VOL = 0x30;
}

void bgm_start_round_b0(void) {
    unsigned char trk;
    bgm_pumping = 0;
    boss_was_alive = 0;
    if (!music_on) {
        bgm_start_b0(BGM_OFF);
        return;
    }
    if (game_mode == MODE_ADVENTURE) {
        if (adv_boss_rush || (adv.boss_lock && adv.boss_active)) {
            trk = (adv.boss_type < 18) ? boss_bgm_tbl[adv.boss_type] : BGM_BOSS_SHOGUN;
        } else {
            trk = (unsigned char)(BGM_STAGE1 + ((adv.stage < 12) ? adv.stage : 0));
            /* Changing Zone 0 -> Zone 1 within the same stage: continue seamlessly! */
            if (adv_zone_cur != 0 && bgm_track == trk && !shriek_active) {
                bgm_pause_b0(0);
                return;
            }
        }
    } else if (game_mode == MODE_TRIALS || game_mode == MODE_RANGE) {
        trk = BGM_TRIALS;
    } else {
        trk = arena_bgm_tbl[(arena_idx < ARENA_COUNT) ? arena_idx : 0];
    }
    bgm_start_b0(trk);
}

void bgm_prepare_load_b0(unsigned char stage) {
    /* Sync NMI frame shadow so cooperative audio_pump_fixed() during RLE unpack
     * ticks at exact 60Hz (nmi_cnt - 1 ticks the current frame before ppu_off).
     * Keep stage music running uninterrupted across Zone 0 -> Zone 1 wraps;
     * silence APU cleanly for new stages/arenas. */
    if (music_on && game_mode == MODE_ADVENTURE && !adv_boss_rush && adv_zone_cur != 0 && !shriek_active) {
        unsigned char trk = (unsigned char)(BGM_STAGE1 + ((stage < 12) ? stage : 0));
        if (bgm_track == trk && !bgm_paused) {
            nmi_last = (unsigned char)(nmi_cnt - 1);
            bgm_pumping = 1;
            return;
        }
    }
    nmi_last = nmi_cnt;
    bgm_pumping = 0;
    bgm_stop_b0();
}

void bgm_pause_b0(unsigned char paused) {
    bgm_paused = paused;
    if (paused) {
        /* Hard-silence all 4 APU channels & clear SFX/noise timers so pause and
         * level-load transitions never hold frozen white noise, while preserving
         * BGM stream position for resume / Zone 0 -> Zone 1 continuation. */
        sfx_rem = 0;
        sfx_id = SFX_NONE;
        sfx_last_hi = 0xFF;
        noise_sfx_tmr = 0;
        noise_sfx_id = SFX_NONE;
        sq2_on = 0;
        sq1_on = 0;
        drm_kind = 0;
        shriek_active = 0;
        APU_SQ1_VOL = 0x30;
        APU_SQ2_VOL = 0x30;
        APU_TRI_CTRL = 0x00;
        APU_NOISE_VOL = 0x30;
    }
}

void bgm_stop_b0(void) {
    /* Hard silence all 4 APU channels + clear SFX/noise timers so long loads
     * (like Adventure stage RLE unpacking) are 100% silent with zero white noise. */
    sfx_rem = 0;
    sfx_id = SFX_NONE;
    sfx_last_hi = 0xFF;
    noise_sfx_tmr = 0;
    noise_sfx_id = SFX_NONE;
    boss_was_alive = 0;
    shriek_active = 0;
    bgm_queued = BGM_OFF;
    bgm_start_b0(BGM_OFF);
    APU_SQ1_VOL = 0x30;
}

static void step_sfx(void) {
    unsigned char v, nlo, hi;
    if (noise_sfx_tmr > 0) {
        noise_sfx_tmr--;
        if (noise_sfx_id == SFX_SHOOT) {
            v = (unsigned char)((noise_sfx_tmr << 1) + 1);
            nlo = 0x03;
        } else if (noise_sfx_id == SFX_BOMB) {
            v = (noise_sfx_tmr > 9) ? 10 : (unsigned char)(noise_sfx_tmr + 1);
            nlo = (noise_sfx_tmr > 6) ? 0x0E : 0x0F;
        } else if (noise_sfx_id == SFX_DEATH) {
            v = (unsigned char)(noise_sfx_tmr + 1);
            if (v > 7) v = 7;
            nlo = 0x0D;
        } else if (noise_sfx_id == SFX_BREAK) {
            v = (unsigned char)((noise_sfx_tmr << 1) + 1);
            nlo = 0x08;
        } else if (noise_sfx_id == SFX_HURT) {
            v = (unsigned char)(noise_sfx_tmr + 2);
            nlo = 0x0B;
        } else if (noise_sfx_id == SFX_DASH) {
            v = (unsigned char)(noise_sfx_tmr + 2);
            nlo = 0x04;
        } else if (noise_sfx_id == SFX_CLANG) {
            v = (unsigned char)((noise_sfx_tmr << 1) + 2);
            nlo = 0x02;
        } else if (noise_sfx_id == SFX_SLIDE) {
            v = (noise_sfx_tmr > 0) ? 2 : 1;
            nlo = 0x05;
        } else if (noise_sfx_id == SFX_GEYSER) {
            /* Pressurized geyser eruption: low surge -> turbulent steam/lava roar -> tapering spray */
            if (noise_sfx_tmr >= 22) {
                v = (unsigned char)(10 - (noise_sfx_tmr - 22)); /* swell 4..8 */
                if (v > 8) v = 8;
                nlo = (unsigned char)(0x06 + ((noise_sfx_tmr - 22) >> 1)); /* sweep 0x09 -> 0x06 */
            } else if (noise_sfx_tmr >= 10) {
                v = (noise_sfx_tmr >= 16) ? 7 : 6;
                nlo = (noise_sfx_tmr & 2) ? 0x04 : 0x05; /* churning high-velocity hiss */
            } else {
                v = (unsigned char)((noise_sfx_tmr >> 1) + 1); /* fade 5..1 */
                nlo = (noise_sfx_tmr >= 5) ? 0x06 : 0x08;
            }
        } else {
            v = (unsigned char)((noise_sfx_tmr << 1) + 1);
            nlo = (noise_sfx_id == SFX_STICK) ? 0x0A : 0x06;
        }
        APU_NOISE_VOL = 0x30 | v;
        APU_NOISE_LO = nlo;
        APU_NOISE_HI = 0x08;
        if (noise_sfx_tmr == 0) {
            APU_NOISE_VOL = 0x30;
            noise_sfx_id = SFX_NONE;
        }
    }

    if (sfx_rem == 0) return;

    APU_SQ1_SWEEP = 0x08;
    APU_SQ1_VOL = *sfx_cur++;
    APU_SQ1_LO  = *sfx_cur++;
    hi          = *sfx_cur++;
    if (hi != sfx_last_hi) {
        APU_SQ1_HI = hi;
        sfx_last_hi = hi;
    }
    sfx_rem--;
    if (sfx_rem == 0) {
        sfx_id = SFX_NONE;
        sfx_last_hi = 0xFF;
        APU_SQ1_VOL = 0x30;
    }
}

/* Step 60Hz software volume envelopes for SQ2, SQ1, and NOISE drums. */
static void step_bgm_envelopes(void) {
    unsigned char v;
    if (sq2_on) {
        v = env_tbl[(unsigned char)(((bgm_sq2_cfg & 0x07) << 3) | sq2_env_pos)];
        APU_SQ2_VOL = (bgm_sq2_cfg & 0xC0) | 0x30 | v;
        if (sq2_env_pos < 7) sq2_env_pos++;
    }
    if (sfx_rem == 0 && sq1_on && bgm_sq1_cfg != 0xFF) {
        v = env_tbl[(unsigned char)(((bgm_sq1_cfg & 0x07) << 3) | sq1_env_pos)];
        if (v > 2) v -= 2;
        else if (v > 0) v = 1;
        APU_SQ1_VOL = (bgm_sq1_cfg & 0xC0) | 0x30 | v;
        if (sq1_env_pos < 7) sq1_env_pos++;
    }
    if (noise_sfx_tmr == 0 && drm_kind) {
        v = drm_env_tbl[(unsigned char)((drm_kind << 3) | drm_pos)];
        APU_NOISE_VOL = 0x30 | v;
        if (v == 0 || drm_pos >= 5) {
            drm_kind = 0;
        } else {
            drm_pos++;
        }
    }
}

/* Called every frame from main.c's audio_frame().
 * Returns 0 if no music bank decode is needed this frame, or the PRG bank (7..9)
 * to map before calling music_step_bN() and bgm_apply_b0(). */
unsigned char sfx_pre_b0(void) {
    unsigned int acc;

    /* Fast path during gameplay: check STATE_PLAY first to save cycles on hot 4P frames */
    if (game_state == STATE_PLAY) {
        if (game_mode == MODE_ADVENTURE) {
            if (adv.boss_lock && adv.boss_active && adv.boss_hp > 0) {
                boss_was_alive = 1;
                if (music_on && bgm_track != BGM_VICTORY) {
                    unsigned char want = (adv.boss_type < 18) ? boss_bgm_tbl[adv.boss_type] : BGM_BOSS_SHOGUN;
                    if (bgm_track != want) bgm_start_b0(want);
                }
            } else if (boss_was_alive && adv.boss_hp == 0 && adv.clear == 1) {
                boss_was_alive = 0;
                start_boss_shriek();
            }
        }
    } else if (game_state == STATE_MENU || game_state == STATE_TITLE) {
        boss_was_alive = 0;
        if (shriek_active) {
            shriek_active = 0;
            APU_SQ1_VOL = 0x30;
            APU_SQ2_VOL = 0x30;
            APU_NOISE_VOL = 0x30;
        }
        if (music_on) {
            if (bgm_track != BGM_TITLE) bgm_start_b0(BGM_TITLE);
        } else if (bgm_track != BGM_OFF) {
            bgm_stop_b0();
        }
    }

    if (shriek_active) {
        step_boss_shriek();
        return 0;
    }

    step_sfx();

    if (bgm_track == BGM_OFF || bgm_paused) {
        return 0;
    }

    if (bgm_need_init) {
        return bgm_bank;
    }

    step_bgm_envelopes();

    bgm_tick--;
    if (bgm_tick > 0) {
        return 0;
    }

    /* Exact 8.8 fixed-point 60Hz BPM clock */
    acc = (unsigned int)bgm_accum_lo + (unsigned int)bgm_step_lo;
    bgm_accum_lo = (unsigned char)(acc & 0xFF);
    bgm_tick = (unsigned char)(bgm_step_hi + (unsigned char)(acc >> 8));
    if (bgm_tick == 0) bgm_tick = 1;
    return bgm_bank;
}

/* Called right after music_step_bN() returns to BANK0: writes newly triggered
 * notes to NES 2A03 APU registers and arms 60Hz envelopes (zero-click). */
void bgm_apply_b0(void) {
    unsigned char ev, idx, v;

    /* On first row after bgm_need_init, arm the first row's tempo countdown now
     * that music_step_bN() populated bgm_step_hi/lo. */
    if (bgm_row == 1 && bgm_tick <= 1) {
        unsigned int acc = (unsigned int)bgm_accum_lo + (unsigned int)bgm_step_lo;
        bgm_accum_lo = (unsigned char)(acc & 0xFF);
        bgm_tick = (unsigned char)(bgm_step_hi + (unsigned char)(acc >> 8));
        if (bgm_tick == 0) bgm_tick = 1;
    }

    /* SQ2 (Lead) */
    ev = bgm_ev_sq2;
    if (ev == 97) {
        sq2_on = 0;
        APU_SQ2_VOL = 0x30;
    } else if (ev > 0 && ev <= 96) {
        idx = (unsigned char)(ev - 1);
        sq2_on = 1;
        sq2_env_pos = 1;
        v = env_tbl[(unsigned char)((bgm_sq2_cfg & 0x07) << 3)];
        APU_SQ2_SWEEP = 0x08;
        APU_SQ2_VOL = (bgm_sq2_cfg & 0xC0) | 0x30 | v;
        APU_SQ2_LO = pulse_lo[idx];
        APU_SQ2_HI = pulse_hi[idx];
    }

    /* SQ1 (Rhythm / Drone — yields cleanly to SFX) */
    if (sfx_rem == 0 && bgm_sq1_cfg != 0xFF) {
        ev = bgm_ev_sq1;
        if (ev == 97) {
            sq1_on = 0;
            APU_SQ1_VOL = 0x30;
        } else if (ev > 0 && ev <= 96) {
            idx = (unsigned char)(ev - 1);
            sq1_on = 1;
            sq1_env_pos = 1;
            v = env_tbl[(unsigned char)((bgm_sq1_cfg & 0x07) << 3)];
            if (v > 2) v -= 2;
            else if (v > 0) v = 1;
            APU_SQ1_SWEEP = 0x08;
            APU_SQ1_VOL = (bgm_sq1_cfg & 0xC0) | 0x30 | v;
            APU_SQ1_LO = pulse_lo[idx];
            APU_SQ1_HI = pulse_hi[idx];
        }
    }

    /* TRI (Bass) */
    ev = bgm_ev_tri;
    if (ev == 97) {
        APU_TRI_CTRL = 0x00;
    } else if (ev > 0 && ev <= 96) {
        idx = (unsigned char)(ev - 1);
        APU_TRI_CTRL = 0xFF;
        APU_TRI_LO = tri_lo[idx];
        APU_TRI_HI = tri_hi[idx];
    }

    /* NOISE (Taiko / Action Drums — yields cleanly to noise SFX) */
    if (noise_sfx_tmr == 0) {
        ev = bgm_ev_drm;
        if (ev > 0 && ev < 8) {
            drm_kind = ev;
            drm_pos = 1;
            APU_NOISE_VOL = 0x30 | drm_env_tbl[(unsigned char)(ev << 3)];
            APU_NOISE_LO = drm_lo_tbl[ev];
            APU_NOISE_HI = 0x08;
        }
    }
}
