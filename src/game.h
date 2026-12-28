#ifndef GAME_H
#define GAME_H

#include "neslib.h"

/* Screen & Arena dimensions (256x240, 32x30 tiles) */
#define SCREEN_W       256
#define SCREEN_H       240
#define ARENA_COLS     32
#define ARENA_ROWS     26
#define ARENA_Y_TOP    24   /* Top 3 tile rows (0..2) are HUD */
#define ARENA_ROW_OFF  3

/* Fast 8-bit array inc/dec macros (avoids cc65 pushax+staspidx and C stack overhead) */
#define INC_U8(arr, idx) do { zp_tmp = (arr)[idx] + 1; (arr)[idx] = zp_tmp; } while (0)
#define DEC_U8(arr, idx) do { zp_tmp = (arr)[idx]; if (zp_tmp) (arr)[idx] = zp_tmp - 1; } while (0)

/* Fast 8-bit |a - b| < lim check. SCREEN-SPACE ONLY: the casts truncate to
   the low byte, so world Y past 255 mis-hits (a pickup 256px away reads as
   adjacent). World-Y compares must use ABS_DIFF16_LT below. */
#define ABS_DIFF_LT(a, b, lim) ((unsigned char)((unsigned char)(a) - (unsigned char)(b) + ((lim) - 1)) < (((lim) << 1) - 1))
/* Full 16-bit |a - b| < lim check for world coordinates (tall maps reach
   y~=540). Branchless single-eval form (valid for lim < 16384): 3x faster
   and smaller in cc65 than ternary double-eval. */
#define ABS_DIFF16_LT(a, b, lim) ((unsigned int)((unsigned int)(a) - (unsigned int)(b) + (unsigned int)((lim) - 1)) < (unsigned int)(((lim) << 1) - 1))

/* Fixed-point helpers (8-bit 4.4: 16 subpixels per pixel) */
#define FP_SHIFT       4
#define FP_ONE         16

/* Player limits & physics constants (4.4 fixed point, fits in signed char) */
#define MAX_PLAYERS    4
#define MAX_AMMO       3
#define MAX_ARROWS     8
#define MAX_HAZARDS    2
#define MAX_PARTICLES  6   /* must match crt0.s fast_particle/step/oam loops */
#define MAX_PUPS       2

#define PLR_W          12   /* Collision hitbox width */
#define PLR_H          14   /* Collision hitbox height */
#define PLR_OX         2    /* Hitbox left offset inside 16x16 sprite */
#define PLR_OY         2    /* Hitbox top offset inside 16x16 sprite */

#define MOVE_ACCEL     5
#define MOVE_DECEL     6
#define MAX_RUN_VX     26   /* 1.625 px/frame */
#define JUMP_VY        (-58) /* -3.625 px/frame */
#define WALL_JUMP_VX   30
#define WALL_JUMP_VY   (-52)
#define GRAVITY        3
#define MAX_FALL_VY    54
#define WALL_SLIDE_VY  10

#define COYOTE_FRAMES  5
#define JUMP_BUF_FRAMES 5
#define CATCH_FRAMES   12   /* Catch / parry window on pressing B */
#define DASH_FRAMES    8    /* Turbo dash duration */
#define DASH_VX        54   /* 3.375 px/frame horizontal dash burst */
#define DASH_TAP_WIN   12   /* Double-tap window for Turbo Dash */
#define ARROW_GRACE    10   /* Frames before own arrow can hit shooter */
#define ARROW_GRAV_DELAY 12 /* Frames of straight flight before arc */

/* Tile indices — PT0 (Background) */
#define TILE_EMPTY     0x00
#define TILE_BG_DOT    0x01
#define TILE_DIVIDER   0x02
#define TILE_CURSOR    0x03
#define TILE_AMMO_FULL 0x04
#define TILE_AMMO_NONE 0x05
#define TILE_STAR_FULL 0x06
#define TILE_STAR_NONE 0x07
#define TILE_SKULL     0x08
#define TILE_HEART_FULL 0x09
#define TILE_HEART_NONE 0x0A
#define TILE_SPIKE_L    0x0B
#define TILE_SPIKE_R    0x0C
#define TILE_CRUMBLE    0x0D
#define TILE_ICE        0x0E
#define TILE_SPRING     0x0F
/* Raw RLE decode markers for 16x16 Horizontal Sonic Springs (collected into 16x16 OAM sprites in adv_celeste_b13.c) */
#define TILE_RAW_SPR_R  0x05    /* '}' -> 16x16 Horizontal Right Spring (pushes RIGHT) */
#define TILE_RAW_SPR_L  0x07    /* '{' -> 16x16 Horizontal Left Spring  (pushes LEFT)  */
/* 16x16 Sonic Spring OAM sprite tiles (Adventure traversal R2=13/21/22/23 & R4=179/182; MP Bank 19 untouched) */
#define SPR_SPRING_UT   0x3C    /* Vertical Spring TL (H-mirrored for TR) */
#define SPR_SPRING_UB   0x3E    /* Vertical Spring BL (H-mirrored for BR) */
#define SPR_SPRING_COIL 0x40    /* 90-deg symmetric stretched coil stem (centered 5th OAM sprite) */
#define SPR_SPRING_HL   0xBD    /* Horizontal Right Spring TL (V-mirrored BL; H-flipped for Left) */
#define SPR_SPRING_HR   0xBE    /* Horizontal Right Spring TR (V-mirrored BR; H-flipped for Left) */

#define TILE_STONE_TOP 0x10
#define TILE_STONE     0x11
#define TILE_WOOD      0x12
#define TILE_BRIDGE    0x13
#define TILE_SPIKE_UP  0x14
#define TILE_SPIKE_DN  0x15
#define TILE_PILLAR    0x16
#define TILE_PORTAL    0x17
#define TILE_CRACKED   0x18
#define TILE_CASTLE_TOP  0x19
#define TILE_CASTLE_FILL 0x1A
#define TILE_SNOW_TOP    0x1B
#define TILE_SNOW_FILL   0x1C
#define TILE_SAND_TOP    0x1D
#define TILE_SAND_FILL   0x1E
#define TILE_ICICLE_DN   0x1F

/* Custom-CHR 90-deg Ceiling Slopes (all COL_SOLID=4 in adv_col_lut; 90-deg Prism mirrors in BANK9) */
#define TILE_CEIL_FILL    0x19
#define TILE_CEIL_SLOPE_L 0x1A  /* ◤ top-left filled, diagonal '/' */
#define TILE_CEIL_SLOPE_R 0x1B  /* ◥ top-right filled, diagonal '\' */
#define TILE_ICE_SLOPE_UP 0xBE  /* ◢ glossy slippery ice-top 45° slope '/' (Bank 51) */
#define TILE_ICE_SLOPE_DN 0xBF  /* ◣ glossy slippery ice-top 45° slope '\' (Bank 51) */
/* Custom-CHR Wall-Embedded Drill/Prism Switches & Timed/Locked Doors (all COL_SOLID=4 in adv_col_lut) */
#define TILE_TIMED_DOOR  0x10
#define TILE_PRISM_SW    0x16
#define TILE_DRILL_SW_ON 0x1C
#define TILE_DRILL_SW    0x1D
#define TILE_DRILL_DOOR  0x1E

#define TILE_TORII_L   0x80
#define TILE_TORII_M   0x81
#define TILE_TORII_R   0x82
#define TILE_TORII_P   0x83
#define TILE_LANTERN   0x84
#define TILE_BAMBOO    0x85
#define TILE_BAMBOO_LF 0x86
#define TILE_SHOJI     0x87
#define TILE_ROOF_L    0x88
#define TILE_ROOF_R    0x89
#define TILE_MOUNT     0x8A
#define TILE_CACTUS    0x8B
#define TILE_TARGET    0x8C
#define TILE_GATE      0x8D
#define TILE_GATE_OPEN 0x8E
#define TILE_CRUMBLE_SHK 0x8F

/* Tile indices — PT1 (Sprites) */
#define SPR_IDLE       0x00
#define SPR_RUN1       0x04
#define SPR_RUN2       0x08
#define SPR_JUMP       0x0C
#define SPR_DRAW       0x10
#define SPR_WALL       0x14
#define SPR_DEAD       0x18
#define SPR_DUCK       0x1C
#define SPR_DRAW_UP    0x24
#define SPR_WIN        0x2C

#define SPR_ARROW_R    0x20
#define SPR_ARROW_U    0x21
#define SPR_ARROW_UR   0x22
#define SPR_GLINT      0x23

#define SPR_AIM_DOT    0x28
#define SPR_AIM_R      0x29
#define SPR_AIM_U      0x2A
#define SPR_AIM_UR     0x2B

#define SPR_CATCH1      0x30
#define SPR_CATCH2      0x31
#define SPR_PUFF_S      0x32
#define SPR_PUFF_L      0x33
#define SPR_SPARK       0x34
#define SPR_PUP_SHIELD  0x35
#define SPR_PUP_WINGS   0x36
#define SPR_PUP_BOMB    0x37

#define SPR_SHURIKEN1   0x38
#define SPR_SHURIKEN2   0x39
#define SPR_CROWN       0x3A
#define SPR_PUP_BOLT     0x3B
#define SPR_BOMB_FLIGHT  0x3C
#define SPR_BLAST        0x3D
#define SPR_PUP_RICOCHET 0x3E
#define SPR_PUP_DRILL    0x3F
#define SPR_PUP_BRAMBLE  0x40
#define SPR_PUP_CLOAK    0x41
#define SPR_CHEST        0x42
#define SPR_BRAMBLE      0x43
#define SPR_GHOST        0x44
#define SPR_TARGET       0x45
#define SPR_S0_HIT       0x46
#define SPR_HEART        0x47
#define SPR_HUD_NONE     0x4E
#define SPR_HUD_AMMO     0x4F
#define SPR_PLAT_END     0x4E   /* Adventure moving gondola/elevator end-cap + pulley wheel */
#define SPR_PLAT_MID     0x4F   /* Adventure moving gondola/elevator center beam */
#define SPR_DIGIT_BASE   0xE0   /* Tall-mode HUD stage digits 0-9 */
#define SPR_AMMO_EMPTY   0xEA   /* Tall-mode HUD empty quiver pip */
/* 6-frame death smoke puff (shared across ALL PT1 banks, 4-way H/V mirrored) */
#define MAX_PUFFS        4
#define PUFF_FRAMES      36     /* Hero death: 6 frames x 6 ticks (0.60s) */
#define PUFF_BOSS_FRAMES (0x80 | 48) /* Boss death: 6 frames x 8 ticks (0.80s) */
#define SPR_PUFF_F0      0x5D   /* Frame 0: 8x8 centered spark puff (Pal 3) */
#define SPR_PUFF_F1      0x5E   /* Frame 1: 8x8 TL quad -> 16x16 mirrored (Pal 1) */
#define SPR_PUFF_F2      0x50   /* Frame 2: 2x2 TL quad -> 32x32 mirrored (Pal 1) */
#define SPR_PUFF_F3      0x54   /* Frame 3: 2x2 TL quad -> 32x32 mirrored (Pal 1) */
#define SPR_PUFF_F4      0x48   /* Frame 4: 2x2 TL quad -> 32x32 mirrored (Pal 1) */
#define SPR_PUFF_F5      0xFD   /* Frame 5: 3-tile TL quad -> 32x32 mirrored (Pal 1) */
#define SPR_WANYUDO_0    0x60   /* CHR1 bank 13: 16x16 Wanyudo rolling wheel (4 frames: 0x60..0x6C) */
#define SPR_TENGU_EN_0   0x70   /* CHR1 bank 13: 16x16 Flying Tengu enemy (4 frames: 0x70..0x7C) */
#define SPR_SENTRY16_IDLE 0xC0  /* CHR1 bank 13: 16x16 Hooded Shadow Archer sentry (idle) */
#define SPR_SENTRY16_DRAW 0xC4  /* CHR1 bank 13: 16x16 Hooded Shadow Archer sentry (drawing bow) */
#define SPR_NINJA_RUN1    0x9E  /* R4 bank 179/182: 16x16 Running Ninja run_1 (facing right) */
#define SPR_NINJA_RUN2    0xA2  /* R4 bank 179/182: 16x16 Running Ninja run_2 */
#define SPR_NINJA_WINDUP  0xA6  /* R4 bank 179/182: 16x16 Running Ninja throw_windup */
#define SPR_NINJA_RELEASE 0xAA  /* R4 bank 179/182: 16x16 Running Ninja throw_release */
#define SPR_NINJA_FOLLOW  0xAE  /* R4 bank 179/182: 16x16 Running Ninja throw_follow */
#define SPR_NINJA_SHUR0   0xB2  /* R4 bank 179/182: 8x8 Shuriken frame 0 */
#define SPR_NINJA_SHUR1   0xB3  /* R4 bank 179/182: 8x8 Shuriken frame 1 */
#define SPR_NINJA_SHUR2   0xB4  /* R4 bank 179/182: 8x8 Shuriken frame 2 */
#define R4_ADV_NINJA_LO   179   /* 1KB R4 bank: Ninja + Shuriken + Pickup labels 1..5 + B6..BF */
#define R4_ADV_NINJA_HI   182   /* 1KB R4 bank: Ninja + Shuriken + Pickup labels 6..9 + B6..BF */
#define R3_ADV_RAIJIN     183   /* 1KB R3 bank: Stages 10..12 Ko-Raijin (0x70..0x7F) + 0x40..0x6F */
#define R3_ADV_SKEL       216   /* 1KB R3 bank: Stages 7..9 Shield Skeleton (0x60..0x6F) + Geyser (0x41..0x45) */
#define R3_ADV_ICE        246   /* 1KB R3 bank: Stages 4..6 Ice Traversal Wanyudo/Tengu + Geyser (0x41..0x45) */
#define R3_ADV_ICE_ONI    247   /* 1KB R3 bank: Ice Traversal + Blue Ice Oni tiles (0x60..0x6F) */
#define R5_ADV_ICE_ONI    250   /* 1KB R5 bank: Hero R5 + Blue Ice Oni tiles (0xE0..0xEA, 0xC0..0xC2) */
#define R3_ADV_ICE_ONI_ATK 254  /* 1KB R3 bank: Ice Traversal + Blue Ice Oni Wind/Slam tiles (0x60..0x6F) */
#define R5_ADV_ICE_ONI_ATK 255  /* 1KB R5 bank: Hero R5 + Blue Ice Oni Wind/Slam tiles (0xE0..0xEA, 0xC0) */
#define R5_ADV_ICE_SKEL   251   /* 1KB R5 bank: Hero R5 + Shield Skeleton tiles ($E0..$E7, $C0..$C7) */
/* Animated 8-frame Ice & Hell Geyser OAM sprite tiles (unused MP/Range slots in Adventure traversal) */
#define SPR_GEYSER_CAP_B  0x41
#define SPR_GEYSER_VENT   0x42
#define SPR_GEYSER_BURST  0x43
#define SPR_GEYSER_SPLASH 0x44
#define SPR_GEYSER_CAP_T  0x45
#define SPR_GEYSER_SHAFT0 0xB5
#define SPR_GEYSER_SHAFT1 0x3A
#define SPR_TELE_F0      0xC8   /* CHR1 bank 13: Zone teleport beam F0 (16x8 H-mirrored) */
#define SPR_TELE_F1      0xC9   /* CHR1 bank 13: Zone teleport beam F1 (16x40 H-mirrored) */
#define SPR_TELE_F2_BASE 0xCE   /* CHR1 bank 13: Zone teleport beam F2 base (32x16 H-mirrored) */
#define SPR_TELE_F2_SHFT 0xD2   /* CHR1 bank 13: Zone teleport beam F2 shaft (16x16 tiled) */
#define SPR_TELE_F3      0xD4   /* CHR1 bank 13: Zone teleport beam F3 swirling rings (32x64) */
#define SPR_TELE_STAR_L  0xDE   /* CHR1 bank 20: Zone teleport beam F5 large star */
/* Special arrow flight & impact tiles (shared in Bank 19 Arcade + Bank 13 Adventure) */
#define SPR_ARR_TAIL_H   0xC8
#define SPR_ARR_TAIL_V   0xC9
#define SPR_BOMB_H0      0xCA
#define SPR_BOMB_H1      0xCB
#define SPR_BOMB_V0      0xCC
#define SPR_BOMB_V1      0xCD
#define SPR_BOMB_DIAG    0xCE
#define SPR_BOLT_H0      0xCF
#define SPR_BOLT_H1      0xD1
#define SPR_BOLT_V       0xD3
#define SPR_BOLT_DIAG    0xD4
#define SPR_PRISM_H0     0xD5
#define SPR_PRISM_H1     0xD6
#define SPR_PRISM_V      0xD7
#define SPR_PRISM_DIAG   0xD8
#define SPR_DRILL_H0     0xD9
#define SPR_DRILL_H1     0xDA
#define SPR_DRILL_V      0xDB
#define SPR_DRILL_DIAG   0xDC
#define SPR_BRAMB_H0     0xDD
#define SPR_BRAMB_DIAG   0xDF
#define SPR_IMP_BOMB0    0xEB
#define SPR_IMP_BOMB1    0xEC
#define SPR_IMP_BOMB2    0xF0
#define SPR_IMP_BOLT0    0xF4
#define SPR_IMP_BOLT1    0xF5
#define SPR_IMP_BOLT2    0xF9
#define SPR_IMP_PRISM0   0xFA
#define SPR_IMP_PRISM1   0xFB
#define SPR_IMP_DRILL0   0xFC
#define SPR_IMP_DRILL1   0xB6
#define SPR_BRAMB_SPR0   0xB7
#define SPR_BRAMB_BUSH   0xB9
#define SPR_BRAMB_LEAF0  0xBD
#define SPR_BRICK_CHUNK  0xBF   /* 8x8 breakable brick debris quarter-chunk (rotated via H/V flip) */
/* Impact VFX kinds encoded in high nibble of puff_pal[] (0x00 = death smoke puff) */
#define VFX_BOMB         0x10
#define VFX_BOLT         0x20
#define VFX_PRISM_BOUNCE 0x30
#define VFX_PRISM_SHAT   0x31
#define VFX_DRILL_BORE   0x40
#define VFX_BRAMB_SPROUT 0x50
#define VFX_BRAMB_DESP   0x51
#define SPR_TELE_STAR_S  0xDF   /* CHR1 bank 13: Zone teleport beam F5 small twinkle */
#define SPR_TELE_F4_A    0xEE   /* CHR1 bank 13: Zone teleport beam F4 tiles 0..14 (0xEE..0xFC) */
#define SPR_TELE_F4_B    0xB6   /* CHR1 bank 13: Zone teleport beam F4 tiles 15..17 (0xB6..0xB8) */
#define SPR_BOSS_TENGU_WUP    0x60  /* CHR1 bank 1/24-26: Daitengu/Kenshin 8 poses (0x60..0xDF) */
#define SPR_BOSS_TENGU_WMID   0x70
#define SPR_BOSS_TENGU_WDN    0x80
#define SPR_BOSS_TENGU_RAISE  0x90
#define SPR_BOSS_TENGU_SWING  0xA0
#define SPR_BOSS_TENGU_THRUST 0xB0
#define SPR_BOSS_TENGU_DIVE   0xC0
#define SPR_BOSS_TENGU_HURT   0xD0
#define SPR_TENGU_TORNADO     0xEE  /* 16x16 swirling vertical tornado projectile (2x2) */
#define SPR_TENGU_GUST        0xF2  /* 16x16 horizontal wind cone gust (2x2) */
#define SPR_TENGU_PUFF        0xF6  /* 8x8 wind swirl spark */
#define SPR_BOSS_YUKI_F0    0x60  /* CHR1 bank 2: Yuki-Onna moving pose */
#define SPR_BOSS_YUKI_F1    0x70  /* CHR1 bank 2: Yuki-Onna ice shards attack pose */
#define SPR_BOSS_TSUCHI_W0  0x60  /* CHR1 bank 3: Tsuchigumo walk frame 0 */
#define SPR_BOSS_TSUCHI_W1  0x70  /* CHR1 bank 3: Tsuchigumo walk frame 1 */
#define SPR_BOSS_TSUCHI_W2  0x80  /* CHR1 bank 3: Tsuchigumo walk frame 2 */
#define SPR_BOSS_TSUCHI_ATK 0x90  /* CHR1 bank 3: Tsuchigumo web-spit attack pose */
#define SPR_SPIDER_WEB      0xFA  /* CHR1 bank 3 R5: Spider web projectile (safe from R4 boss poses) */
#define SPR_WEB_STR0        0xA1  /* CHR1 bank 3: Vertical dangling silk thread A */
#define SPR_WEB_STR1        0xA2  /* CHR1 bank 3: Vertical dangling silk thread B */
#define SPR_BOSS_ONI_IDLE   0x60  /* CHR1 bank 4: Oni 8 poses (0x60..0xDF step 0x10) */
#define SPR_BOSS_ONI_W1     0x70
#define SPR_BOSS_ONI_W2     0x80
#define SPR_BOSS_ONI_W3     0x90
#define SPR_BOSS_ONI_JUMP   0xA0
#define SPR_BOSS_ONI_FALL   0xB0
#define SPR_BOSS_ONI_WIND   0xC0
#define SPR_BOSS_ONI_SLAM   0xD0
#define SPR_ONI_WAVE0       0xEE  /* CHR1 bank 4: 16x16 Club Smash Wave frames 0..2 */
#define SPR_ONI_WAVE1       0xF2
#define SPR_ONI_WAVE2       0xF6
#define SPR_ONI_ROCK        0xFA  /* CHR1 bank 4: 8x8 diagonal rising landing debris */
#define SPR_FEMUR_TOP       0xE0  /* CHR1 bank 5: 48x16 spiky lance-tipped femur bone (6x2) */
#define SPR_FEMUR_BOT       0xE6
#define SPR_BOSS_FOX_R1     0x60  /* CHR1 bank 8: 9-Tail Fox (Tamamo/Yukimura) 32x32 poses */
#define SPR_BOSS_FOX_R2     0x70
#define SPR_BOSS_FOX_JUP    0x80
#define SPR_BOSS_FOX_JDN    0x90
#define SPR_BOSS_FOX_SGND   0xA0
#define SPR_BOSS_FOX_SAIR   0xB0
#define SPR_BOSS_FOX_WHIP1  0xC0  /* Dedicated 9-tail-fox-whip.png 3-phase whip */
#define SPR_BOSS_FOX_WHIP2  0xD0
#define SPR_BOSS_FOX_WHIP3  0xE0
#define SPR_FOX_WHIP_TIP    0xF0  /* 24x16 (3x2) extended whip lash + electric spark */
#define SPR_FOX_FIRE0       0xF6  /* 16x8 (2x1) blazing blue Kitsunebi fireball */
#define SPR_FOX_FIRE1       0xF7
#define SPR_OROCHI_AURA      0x60  /* CHR1 bank 11: 16x16 active head elemental charge aura */
#define SPR_OROCHI_FIRE      0x64  /* 16x16 elemental attacks: +0 Fire, +4 Ice, +8 Venom, +12 Boulder */
#define SPR_OROCHI_NECK_G    0x74  /* 8x16 emerald green scaled neck back (top, bot) */
#define SPR_OROCHI_NECK_R    0x76  /* 8x16 crimson ribbed dragon throat (top, bot) */
#define SPR_OROCHI_HEAD_OPEN 0x80  /* 24x24 (3x3) open-jaw lunging dragon head */
#define SPR_OROCHI_MAW       0x89  /* 8x8 crimson open gullet/throat */
#define SPR_OROCHI_HEAD_BITE 0x90  /* 24x24 (3x3) jaws-clamped biting dragon head */
#define SPR_BOSS_NURE_GLIDE  0x60  /* CHR1 bank 12: Nure-onna 7 poses (0x60..0xC0 step 0x10) */
#define SPR_BOSS_NURE_ROAR   0x70
#define SPR_BOSS_NURE_FLOOR  0x80
#define SPR_BOSS_NURE_CEIL   0x90
#define SPR_BOSS_NURE_WALL   0xA0
#define SPR_BOSS_NURE_DIVE   0xB0
#define SPR_BOSS_NURE_RISE   0xC0
#define SPR_NURE_HOLE        0xD0  /* 16x16 dark burrow/water portal hole */
#define SPR_NURE_FIRE        0xD4  /* 16x16 blazing crimson-gold serpent fireball */
/* CHR1 Banks 24..27: New Yokai Boss Projectiles (Raijin, Ushi-oni, Kamaitachi, Otakemaru) */
#define SPR_RAIJIN_ORB       0x60  /* Bank 24: 16x16 bouncing golden thunder orb */
#define SPR_RAIJIN_BOLT      0x64  /* Bank 24: 16x16 vertical lightning column segment */
#define SPR_RAIJIN_SPLASH    0x68  /* Bank 24: 16x16 floor lightning splash */
#define SPR_RAIJIN_SPARK     0x6C  /* Bank 24: 16x16 telegraph electric burst */
#define SPR_USHI_FIRE        0x60  /* Bank 25: 16x16 magma fireball */
#define SPR_USHI_FLAME       0x64  /* Bank 25: 16x16 ground fire burst */
#define SPR_USHI_CLANG       0x68  /* Bank 25: 16x16 frontal horn arrow-deflect spark */
#define SPR_KAMA_BLADE       0x60  /* Bank 26: 16x16 crescent ice-wind slash blade */
#define SPR_KAMA_WAVE        0x64  /* Bank 26: 16x16 wide wind wave */
#define SPR_KAMA_WHIRL       0x68  /* Bank 26: 16x16 mini whirlwind */
#define SPR_OTA_SWORD_G      0x60  /* Bank 27: 16x16 Sacred Gold Sword */
#define SPR_OTA_SWORD_B      0x64  /* Bank 27: 16x16 Sacred Blue Sword */
#define SPR_OTA_SWORD_R      0x68  /* Bank 27: 16x16 Sacred Red Sword */
#define SPR_OTA_BOLT         0x6C  /* Bank 27: 16x16 Dark Storm Lightning Column */
#define SPR_PUP_LBL_BASE     0x80  /* CHR1 banks 1 & 13: 9x 48x8 (6 tiles) floating powerup pickup labels */
#define SPR_ICE_SHARD_H     0xEB  /* Ice shard horizontal (E/W via OAM_FLIP_H) */
#define SPR_ICE_SHARD_D    0xEC  /* Ice shard diagonal (NE/NW/SE/SW via OAM_FLIP_H/V) */
#define SPR_ICE_SHARD_V    0xED  /* Ice shard vertical (N/S via OAM_FLIP_V) */
#define SPR_FIREBALL       0x58
#define SPR_FLAG_TOP       0x59
#define SPR_FLAG_POLE      0x5A
#define SPR_FLAG_0         0x5B
#define SPR_FLAG_1         0x5C

/* Collision types in arena_map (32x26 = 832 bytes at WRAM $6000) */
/* Ordering: < COL_SOLID are non-solid; >= COL_SOLID (4, 5) are solid */
#define COL_EMPTY      0
#define COL_PORTAL     1
#define COL_ONEWAY     2
#define COL_SPIKE      3
#define COL_SOLID      4
#define COL_CRACKED    5

extern unsigned char arena_map[];
/* Shared VRAM update buffer (WRAM, ADV_BSS): main builds it, screens fills it. */
extern unsigned char vram_buf[];
/* Adventure VRAM publish/ack pair (WRAM, ADV_BSS). */
extern unsigned char adv_vram_seq;
extern unsigned char adv_vram_ack;
/* Deferred cracked-tile nametable clears (main produces, screens flushes). */
extern unsigned int tile_upd_adr[4];
extern unsigned char tile_upd_cnt;
extern unsigned char OAM_BUF[];

extern unsigned char spr_idx;
extern unsigned char zp_sx;
extern unsigned char zp_sy;
extern unsigned char zp_st;
extern unsigned char zp_sa;
extern unsigned char zp_px;
extern unsigned char zp_py;
extern unsigned char zp_subx;
extern unsigned char zp_suby;
extern signed char   zp_vx;
extern signed char   zp_vy;
extern unsigned char zp_tmp;
extern unsigned char zp_i;
/* Shadow of the PRG bank mapped at $8000-$BFFF, kept by mmc1_set_bank.
   Read it to save the current bank; never write it directly. */
extern unsigned char mmc1_bank;
/* Switch 4KB CHR bank mapped at PPU $1000-$1FFF (PT1 sprites, MMC3 R2..R5). */
void __fastcall__ mmc1_set_chr1(unsigned char bank);
/* Switch 1KB CHR1 slot R2 ($1000-$13FF = hero) or R4 ($1800-$1BFF = boss pose). */
void __fastcall__ mmc3_set_r2(unsigned char k1);
void __fastcall__ mmc3_set_r4(unsigned char k1);
/* Switch 4KB CHR bank mapped at PPU $0000-$0FFF (PT0 background, MMC3 R0/R1). */
#define MMC1_SET_CHR0(b) do { \
    zp_tmp = (unsigned char)((b) << 2); \
    *(volatile unsigned char *)0x8000 = 0; \
    *(volatile unsigned char *)0x8001 = zp_tmp; \
    *(volatile unsigned char *)0x8000 = 1; \
    *(volatile unsigned char *)0x8001 = (unsigned char)(zp_tmp + 2); \
} while (0)
extern unsigned char adv_sp_idx;
extern unsigned char adv_sp_x[2];
extern unsigned char adv_sp_c[2];
extern unsigned char adv_ext_mask;
#define EXT_GEYSER 0x01
#define EXT_ONI    0x02
#define EXT_SKEL   0x04
#define EXT_PUP    0x08
#pragma zpsym("spr_idx")
#pragma zpsym("zp_sx")
#pragma zpsym("zp_sy")
#pragma zpsym("zp_st")
#pragma zpsym("zp_sa")
#pragma zpsym("zp_px")
#pragma zpsym("zp_py")
#pragma zpsym("zp_subx")
#pragma zpsym("zp_suby")
#pragma zpsym("zp_vx")
#pragma zpsym("zp_vy")
#pragma zpsym("zp_tmp")
#pragma zpsym("zp_i")
#pragma zpsym("mmc1_bank")
#pragma zpsym("adv_sp_idx")
#pragma zpsym("adv_sp_x")
#pragma zpsym("adv_sp_c")
#pragma zpsym("adv_ext_mask")

void __fastcall__ fast_tall_clip_oam_b2(void);

unsigned char __fastcall__ col_at_px(unsigned char x, unsigned char y);
unsigned char __fastcall__ fast_col(void);
unsigned char __fastcall__ fast_col_samey(void);
unsigned char __fastcall__ fast_col_arrow(void);
#define FAST_COL(x, y) (zp_sx = (x), zp_sy = (y), fast_col())
#define FAST_COL_SAMEY(x) (zp_sx = (x), fast_col_samey())
void __fastcall__ fast_spr(void);
void __fastcall__ fast_archer_oam(void);
void __fastcall__ fast_arrows_oam(void);
void __fastcall__ fast_particles_oam(void);
void __fastcall__ fast_step_particles(void);
void __fastcall__ fast_particle(void);
void __fastcall__ fast_move_4_4(void);
void __fastcall__ fast_move_x(void);
void __fastcall__ fast_move_y(void);
void __fastcall__ fast_plr_save(void);
unsigned char __fastcall__ fast_arrow_hit(void);
unsigned char __fastcall__ fast_arrow_pickup(void);
unsigned char __fastcall__ fast_arrow_clash(void);
void __fastcall__ fast_dec_timers(void);
void __fastcall__ fast_arrow_load(void);
void __fastcall__ fast_arrow_save(void);

/* Player slot types */
#define SLOT_OFF       0
#define SLOT_HUMAN     1
#define SLOT_CPU       2

/* Bot difficulty / aggro levels */
#define BOT_EASY       0
#define BOT_MEDIUM     1
#define BOT_HARD       2

/* 8 Aim Directions: 0=E, 1=NE, 2=N, 3=NW, 4=W, 5=SW, 6=S, 7=SE */
#define DIR_E          0
#define DIR_NE         1
#define DIR_N          2
#define DIR_NW         3
#define DIR_W          4
#define DIR_SW         5
#define DIR_S          6
#define DIR_SE         7

/* Arenas (auto-generated IDs & ARENA_COUNT from arenas/registry.json) */
#include "arenas_defs.h"

/* Powerups (TowerFall-inspired chest/pedestal pickups) */
#define PUP_NONE       0
#define PUP_SHIELD     1
#define PUP_WINGS      2
#define PUP_BOMB       3
#define PUP_BOLT       4
#define PUP_RICOCHET   5
#define PUP_DRILL      6
#define PUP_BRAMBLE    7
#define PUP_CLOAK      8
#define PUP_HEART      9
#define PUP_CRYSTAL    10

/* Special arrow types */
#define ARR_NORMAL     0
#define ARR_BOMB       1
#define ARR_BOLT       2
#define ARR_LASER      3
#define ARR_DRILL      4
#define ARR_BRAMBLE    5

/* Adventure 3-slot special arrow inventory (NORMAL unlimited + up to 3 special types, 10 shots each) */
#define ADV_ARROW_SLOTS 3
#define ADV_SPEC_MAX    10

/* Game Modes & Match Variants */
#define MODE_FFA       0
#define MODE_TEAMS     1
#define MODE_TRIALS    2
#define MODE_ADVENTURE 3
#define MODE_RANGE     4
#define MODE_COUNT     5
#define MP_MODE_COUNT  3

/* Adventure Mode parameters (up to 256-col scrolling stages + Checkpoint + Boss Chambers) */
#define ADV_MAX_COLS    256
#define ADV_MAX_HP      3
#define ADV_STAGE_COUNT 12
/* Playable campaign stages; the last one is the tall proof ascent. */
#define ADV_CAMPAIGN_COUNT (ADV_STAGE_COUNT - 1)
#define ADV_ATTRS_ADDR  0x7A00
#define adv_attrs       ((unsigned char *)ADV_ATTRS_ADDR)
#define MAX_ADV_ENEMIES 10
#define MAX_ADV_HAZARDS 4
#define MAX_ADV_HAZARDS_EX 8
#define MAX_ADV_HAZARDS_ALL 12
#define MAX_ADV_PUPS    6
#define MAX_ADV_ROM_ENEMIES 32
#define MAX_ADV_ROM_HAZARDS 32
#define MAX_ADV_ROM_PUPS    16

/* Row byte offset inside arena_map ($6000-$79FF):
   flat (rows<=26): stride 256; tall cols<=64: stride 64; cols<=96: stride 96; cols>96: stride 128. */
#define ADV_ROW_OFF(r, rows, cols) \
    (((rows) <= 26) ? ((unsigned int)(r) << 8) : \
     (((cols) > 96) ? ((unsigned int)(r) << 7) : \
      (((cols) > 64) ? (((unsigned int)(r) << 6) + ((unsigned int)(r) << 5)) : \
                       ((unsigned int)(r) << 6))))

#define EN_NONE         0
#define EN_SLIME        1
#define EN_BAT          2
#define EN_ARCHER       3
#define EN_NINJA        4
#define EN_RAIJIN       5
#define EN_SKEL         6
#define EN_ONI          7

/* Adventure hazard kinds; ah_active holds the type, so a firebar is exactly
   HZ_FIREBAR (every bar renders and collides as one tip ball). */
#define HZ_SAW          1
#define HZ_FIREBAR      2
#define HZ_VSAW         3
#define HZ_PLAT         4
#define HZ_VPLAT        5
#define HZ_GEYSER       6

#define BOSS_TENGU      0
#define BOSS_SHOGUN     1
#define BOSS_OROCHI     2
#define BOSS_TAMAMO     3
#define BOSS_KENSHIN    (BOSS_TENGU + 4)
#define BOSS_NOBUNAGA   (BOSS_SHOGUN + 4)
#define BOSS_SHINGEN    (BOSS_OROCHI + 4)
#define BOSS_YUKIMURA   (BOSS_TAMAMO + 4)
#define BOSS_YUKIONNA   8
#define BOSS_TSUCHIGUMO 9
#define BOSS_ONI        10
#define BOSS_GASHADOKURO 11
#define BOSS_OROCHI_FULL 12
#define BOSS_NUREONNA    13
#define BOSS_RAIJIN      14
#define BOSS_USHIONI     15
#define BOSS_KAMAITACHI  16
#define BOSS_OTAKEMARU   17
/* AI handler + metasprite family: PT1 bank 1 holds 4 boss pairs; BOSS_YUKIONNA
   uses CHR1 bank 2, BOSS_TSUCHIGUMO bank 3, BOSS_ONI bank 4. */
#define BOSS_FAMILY(t)  ((t) & 3)
typedef char boss_family_ok[1 - 2 * ((BOSS_FAMILY(BOSS_KENSHIN) - BOSS_TENGU) * (BOSS_FAMILY(BOSS_KENSHIN) - BOSS_TENGU)
                              + (BOSS_FAMILY(BOSS_NOBUNAGA) - BOSS_SHOGUN) * (BOSS_FAMILY(BOSS_NOBUNAGA) - BOSS_SHOGUN)
                              + (BOSS_FAMILY(BOSS_SHINGEN) - BOSS_OROCHI) * (BOSS_FAMILY(BOSS_SHINGEN) - BOSS_OROCHI)
                              + (BOSS_FAMILY(BOSS_YUKIMURA) - BOSS_TAMAMO) * (BOSS_FAMILY(BOSS_YUKIMURA) - BOSS_TAMAMO))];

#define VAR_CLASSIC    0
#define VAR_WINGS      1
#define VAR_SHIELD     2
#define VAR_BOMBS      3
#define VAR_ONESHOT    4
#define VAR_COUNT      5

#define MAX_BRAMBLES   4
#define MAX_GHOSTS     2
#define MAX_TARGETS    6

/* Game States */
#define STATE_SPLASH    0
#define STATE_TITLE     1
#define STATE_MENU      2
#define STATE_ROUND_IN  3
#define STATE_PLAY      4
#define STATE_ROUND_END 5
#define STATE_MATCH_END 6
#define STATE_PAUSED    7

#define SPLASH_FRAMES   150

/* Arrow states */
#define ARROW_FREE     0
#define ARROW_FLYING   1
#define ARROW_STUCK    2

/* Players (Structure-of-Arrays for fast 6502 8-bit indexed access) */
extern unsigned char p_active[MAX_PLAYERS];
extern unsigned char p_alive[MAX_PLAYERS];
extern unsigned char p_subx[MAX_PLAYERS];
extern unsigned char p_suby[MAX_PLAYERS];
extern signed char   p_vx[MAX_PLAYERS];
extern signed char   p_vy[MAX_PLAYERS];
extern unsigned char p_px[MAX_PLAYERS];
extern unsigned char p_py[MAX_PLAYERS];
extern unsigned char p_facing[MAX_PLAYERS];
extern unsigned char p_aim[MAX_PLAYERS];
extern unsigned char p_ground[MAX_PLAYERS];
extern unsigned char p_wall[MAX_PLAYERS];
extern unsigned char p_coyote[MAX_PLAYERS];
extern unsigned char p_jbuf[MAX_PLAYERS];
extern unsigned char p_drop[MAX_PLAYERS];
extern unsigned char p_draw[MAX_PLAYERS];
extern unsigned char p_aim_lock[MAX_PLAYERS];
extern unsigned char p_catch[MAX_PLAYERS];
extern unsigned char p_ammo[MAX_PLAYERS];
extern unsigned char p_wins[MAX_PLAYERS];
extern unsigned char p_anim[MAX_PLAYERS];
extern unsigned char p_invuln[MAX_PLAYERS];
extern unsigned char p_aitmr[MAX_PLAYERS];
extern unsigned char p_aipad[MAX_PLAYERS];
extern unsigned char p_shield[MAX_PLAYERS];
extern unsigned char p_wings[MAX_PLAYERS];
extern unsigned char p_airjump[MAX_PLAYERS];
extern unsigned char p_arrtype[MAX_PLAYERS];
extern unsigned char p_spec_cnt[MAX_PLAYERS];
extern unsigned char p_dash[MAX_PLAYERS];
extern unsigned char p_dash_cd[MAX_PLAYERS];
extern unsigned char p_tap_dir[MAX_PLAYERS];
extern unsigned char p_tap_tmr[MAX_PLAYERS];
extern unsigned char p_duck[MAX_PLAYERS];
extern unsigned char p_cloak[MAX_PLAYERS];
extern unsigned char p_portal_cd[MAX_PLAYERS];

/* Match statistics for post-match TowerFall awards */
extern unsigned char stat_kills[MAX_PLAYERS];
extern unsigned char stat_catches[MAX_PLAYERS];
extern unsigned char stat_stomps[MAX_PLAYERS];
extern unsigned char stat_shots[MAX_PLAYERS];

/* Arrows (SoA, 8-bit 4.4 fixed point) */
extern unsigned char a_state[MAX_ARROWS];
extern unsigned char a_subx[MAX_ARROWS];
extern unsigned char a_suby[MAX_ARROWS];
extern signed char   a_vx[MAX_ARROWS];
extern signed char   a_vy[MAX_ARROWS];
extern unsigned char a_px[MAX_ARROWS];
extern unsigned char a_py[MAX_ARROWS];
extern unsigned char a_owner[MAX_ARROWS];
extern unsigned char a_grace[MAX_ARROWS];
extern unsigned char a_dir[MAX_ARROWS];
extern unsigned char a_age[MAX_ARROWS];
extern unsigned char a_kind[MAX_ARROWS];
extern unsigned char a_bounce[MAX_ARROWS];

/* Active Bramble thorn traps */
extern unsigned char br_x[MAX_BRAMBLES];
extern unsigned char br_y[MAX_BRAMBLES];
extern unsigned char br_tmr[MAX_BRAMBLES];
extern unsigned char br_active_cnt;

/* Sudden Death Overtime Revenge Ghosts */
extern unsigned char gh_active[MAX_GHOSTS];
extern unsigned char gh_x[MAX_GHOSTS];
extern unsigned char gh_y[MAX_GHOSTS];

/* Trials Mode target crystals */
extern unsigned char tr_alive[MAX_TARGETS];
extern unsigned char tr_x[MAX_TARGETS];
extern unsigned char tr_y[MAX_TARGETS];
extern unsigned char trials_rem;
extern unsigned char trials_sec;
extern unsigned char trials_sub;

/* Warp portal pair in current arena */
extern unsigned char portal_cnt;
extern unsigned char portal_x[2];
extern unsigned char portal_y[2];

/* Powerup Pedestals (SoA) */
extern unsigned char pup_type[MAX_PUPS];
extern unsigned char pup_x[MAX_PUPS];
extern unsigned char pup_y[MAX_PUPS];
extern unsigned char pup_tmr[MAX_PUPS];

/* Hazards (SoA) */
extern unsigned char h_active[MAX_HAZARDS];
extern unsigned char h_x[MAX_HAZARDS];
extern unsigned char h_y[MAX_HAZARDS];
extern signed char   h_vx[MAX_HAZARDS];
extern signed char   h_vy[MAX_HAZARDS];
extern unsigned char h_minx[MAX_HAZARDS];
extern unsigned char h_maxx[MAX_HAZARDS];
extern unsigned char h_miny[MAX_HAZARDS];
extern unsigned char h_maxy[MAX_HAZARDS];

/* Particles (SoA) */
extern unsigned char pt_tmr[MAX_PARTICLES];
extern unsigned char pt_x[MAX_PARTICLES];
extern unsigned char pt_y[MAX_PARTICLES];
extern unsigned char pt_tile[MAX_PARTICLES];
extern unsigned char pt_pal[MAX_PARTICLES];

/* 6-frame death smoke puffs (hero & boss vanish animations) */
extern unsigned char puff_tmr[MAX_PUFFS];
extern unsigned char puff_x[MAX_PUFFS];
extern unsigned char puff_y[MAX_PUFFS];
extern unsigned char puff_pal[MAX_PUFFS];
extern unsigned char arena_chr0_cur;

extern unsigned char game_state;
extern unsigned char state_timer;
extern unsigned char round_num;
extern unsigned char arena_idx;
extern unsigned char arena_opt;   /* 0..5=arena, ARENA_COUNT(6)=CYCLE */
extern unsigned char target_wins; /* 3 or 5 */
extern unsigned char bot_diff;    /* BOT_EASY / BOT_MEDIUM / BOT_HARD */
extern unsigned char turbo_mode;  /* 1=TURBO, 0=NORMAL */
extern unsigned char game_mode;   /* MODE_FFA / MODE_TEAMS / MODE_TRIALS / MODE_ADVENTURE */
extern unsigned char variant_mode;/* VAR_CLASSIC..VAR_ONESHOT */
extern unsigned char ot_active;   /* 1=Sudden Death Turbo Overtime */
extern unsigned char music_on;
extern unsigned char slot_cfg[MAX_PLAYERS];
extern unsigned char winner_id;   /* 0..3, or 255 for draw */
extern unsigned char frame_cnt;
extern unsigned char sfx_gate_frame;
extern unsigned char shake_tmr;
extern unsigned char hud_dirty;
extern unsigned char arena_has_spikes;

/* Adventure Mode WRAM state ($7C00..$7D3F; $6000..$79FF holds the adv_map;
   horizontal stages use a 256-stride map (26 rows), tall stages a 64-stride
   map (32 cols max on screen, up to 52 rows). $7A00..$7BFF holds adv_attrs.
   Y fields below are WORLD pixels (HUD offset included, like before);
   screen y = world - cam_y. Tall stages scroll the full screen
   (scroll cam_x/cam_y, no split) and draw the HUD as sprites. */
typedef struct {
    unsigned int  px;
    unsigned int  py;
    unsigned int  cam_x;
    unsigned int  cam_y;
    unsigned int  safe_x;
    unsigned int  safe_y;
    unsigned char hp;
    unsigned char hits_taken;
    unsigned char stage;
    unsigned char clear;
    unsigned char boss_lock;
    unsigned char boss_active;
    unsigned char boss_type;
    unsigned char boss_hp;
    unsigned char boss_max_hp;
    unsigned char boss_inv;
    unsigned char boss_phase;
    unsigned char boss_tmr;
    unsigned int  boss_x;
    unsigned int  boss_y;
    signed char   boss_vx;
    signed char   boss_vy;
    unsigned char boss_dir;
    unsigned char last_cam_col;
    unsigned char last_cam_row;
    unsigned char recharge_tmr;
    unsigned char time_sub;
    unsigned char time_sec;

    unsigned char en_type[MAX_ADV_ENEMIES];
    unsigned int  en_x[MAX_ADV_ENEMIES];
    unsigned int  en_y[MAX_ADV_ENEMIES];
    signed char   en_vx[MAX_ADV_ENEMIES];
    signed char   en_vy[MAX_ADV_ENEMIES];
    unsigned char en_hp[MAX_ADV_ENEMIES];
    unsigned char en_tmr[MAX_ADV_ENEMIES];
    unsigned int  en_minx[MAX_ADV_ENEMIES];
    unsigned int  en_maxx[MAX_ADV_ENEMIES];

    unsigned char ah_active[MAX_ADV_HAZARDS];
    unsigned int  ah_x[MAX_ADV_HAZARDS];
    unsigned int  ah_y[MAX_ADV_HAZARDS];
    signed char   ah_vx[MAX_ADV_HAZARDS];
    unsigned int  ah_minx[MAX_ADV_HAZARDS];
    unsigned int  ah_maxx[MAX_ADV_HAZARDS];

    unsigned char ap_type[MAX_ADV_PUPS];
    unsigned int  ap_x[MAX_ADV_PUPS];
    unsigned int  ap_y[MAX_ADV_PUPS];
    unsigned char crack_q_cnt;
    unsigned char crack_q_c[8];
    unsigned char crack_q_r[8];

    unsigned char cols;
    unsigned char rows;
    unsigned char boss_col;
    unsigned int  boss_cam_x;
    unsigned char boss_gnd;
    unsigned char boss_drop;
    unsigned int  boss_floor_y; // world y of arena floor top (lock/camera bands)
    unsigned int  boss_cam_y;   // camera y target once boss locked
    unsigned int  chk_x;
    unsigned int  chk_y;
    unsigned char chk_hit;
    unsigned char chk_anim;
    unsigned int  chk2_x;
    unsigned int  chk2_y;
    unsigned char zone;
    unsigned char has_portal;
} AdvState;
#define adv (*(AdvState *)0x7C00)
/* Adventure arrow/particle world coords (ADV_BSS; readable from any bank).
   They live outside AdvState so it still ends before $7D40. */
extern unsigned int adv_ax[MAX_ARROWS];
extern unsigned int adv_ay[MAX_ARROWS];
extern unsigned int adv_pwx[MAX_PARTICLES];
extern unsigned int adv_pwy[MAX_PARTICLES];
extern unsigned char adv_arr_type[ADV_ARROW_SLOTS];
extern unsigned char adv_arr_cnt[ADV_ARROW_SLOTS];
extern unsigned char adv_arr_sel;
extern unsigned int  adv_seen_pups;
extern unsigned char adv_pup_dlg;
#define MAX_BRK_DEBRIS 8
extern unsigned int  adv_brk_bx;
extern unsigned int  adv_brk_by;
extern unsigned char brk_xl[MAX_BRK_DEBRIS];
extern unsigned char brk_xh[MAX_BRK_DEBRIS];
extern unsigned char brk_yl[MAX_BRK_DEBRIS];
extern unsigned char brk_yh[MAX_BRK_DEBRIS];
extern signed char   brk_vy[MAX_BRK_DEBRIS];
extern unsigned char brk_active;
void fast_adv_step_brk_b11(void);
void fast_adv_draw_brk_b2(void);
void fast_adv_pt_oam_b2(void);
void fast_adv_en_oam_b2(void);
void fast_adv_pup_oam_b9(void);
unsigned char __fastcall__ fast_flat_tile_b11(unsigned char col);
void fast_adv_put_cell_b11(void);
unsigned char fast_adv_slope_probe_b1(void);
unsigned char __fastcall__ fast_adv_arrows_pass_b1(unsigned char start_i);
void __fastcall__ fast_adv_torii_behind_b2(unsigned char oam_start);
void fast_adv_bomb_brk_b11(void);
extern unsigned char adv_stage_opt;
extern unsigned char adv_hero;      /* 0=Bowkai, 1=Samurai, 2=Ninja, 3=Ashigaru */
extern unsigned char adv_godmode;  /* 1=GODMODE (player can't die), 0=normal */
extern unsigned char adv_boss_rush; /* 1=BOSS RUSH (fight all bosses in sequence), 0=normal */
extern unsigned char adv_cp_active;
extern unsigned char adv_cp_stage;
extern unsigned char adv_cp_zone;
extern unsigned char adv_zone_cur;
extern unsigned int  adv_cp_x;
extern unsigned int  adv_cp_y;

typedef struct {
    unsigned char type;
    unsigned int  x;
    unsigned int  y;
    signed char   vx;
    unsigned int  minx;
    unsigned int  maxx;
    unsigned char tmr;
} AdvEnDef;

typedef struct {
    unsigned char type;
    unsigned int  x;
    unsigned int  y;
} AdvPupDef;

/* Tall helpers live in BANK5 (src/adv_tall_b5.c); horizontal paths stay in place. */
/* Adventure helpers (Bank 1: src/adventure.c, Bank 2: src/adv_load.c) */
void adv_step_b1(unsigned char *vbuf);
unsigned char __fastcall__ fast_adv_col_stream(unsigned char *vbuf, unsigned char pos, unsigned char c);
void __fastcall__ fast_adv_copy_run(unsigned char n);
void __fastcall__ fast_adv_col_run(unsigned char n);
unsigned char __fastcall__ fast_adv_col(unsigned int wx);
/* Tall-map (64-stride) collision, fixed CODE: wx in A/X, wy lo/hi in zp_sy/zp_st */
unsigned char __fastcall__ fast_adv_col_tall(unsigned int wx);
void __fastcall__ fast_adv_boss_oam(void);
void __fastcall__ fast_boss_proj_oam(unsigned char boss_type);
unsigned char __fastcall__ fast_boss_proj_step(unsigned char mode);
unsigned char __fastcall__ fast_adv_arrow_step(unsigned char idx);
unsigned char __fastcall__ fast_adv_arrow_en_hit(unsigned char idx);
void __fastcall__ fast_adv_sync_screen(unsigned char tall);
extern unsigned char adv_c_cols, adv_c_lock, adv_c_bcol, adv_c_rows, adv_custom_chr;
extern unsigned char adv_rbounds[6];
unsigned char __fastcall__ adv_tile_col_fast(unsigned char t);
/* Tall-mode stream scheduler (BANK5): streams one pending row or column */
unsigned char __fastcall__ tall_stream_b5(unsigned char pos);
/* Tall-mode gated scroll store (BANK5): clamps camera into streamed window */
void tall_store_scroll_b5(void);
/* Adventure actors (BANK5): enemies, hazards, pickups, boss AI */
void adv_step_enemies_boss_b5(void);
/* BANK1 re-entry points used by BANK5 actors (reached via src/bank_x.c) */
void adv_hurt_player_b1(unsigned char is_pit);
void adv_draw_hud_b1(void);
unsigned char adv_fire_arrow_b1(unsigned char owner, unsigned int wx, unsigned int wy, unsigned char dir, unsigned char kind);

/* Fixed-bank cross-bank call wrappers (src/bank_x.c): they switch, call the
   banked target, and restore the caller's bank from the mmc1_bank shadow in
   stable code. */
unsigned char bank_adv_col(unsigned int wx, unsigned int wy, unsigned char tall);
void bank_adv_actors(void);
void __fastcall__ bank_call_b11(unsigned char fn);
void __fastcall__ fast_adv_boss48_oam_b11(void);
void __fastcall__ adv_b11_dispatch(unsigned char fn);
void __fastcall__ bank_call_b13(unsigned char fn);
void __fastcall__ adv_b13_dispatch(unsigned char fn);
void __fastcall__ bank_call_b9(unsigned char fn);
void __fastcall__ adv_b9_dispatch(unsigned char fn);
extern unsigned char adv_on_ice;
extern unsigned char adv_spr_lock;
#define MAX_B13_SPRINGS 12
extern unsigned char b13_spr_cnt;
extern unsigned char b13_spr_c[MAX_B13_SPRINGS];
extern unsigned char b13_spr_r[MAX_B13_SPRINGS];
extern unsigned char b13_spr_d[MAX_B13_SPRINGS];
extern unsigned char adv_b13_mask;
extern unsigned char adv_b5_shot;
#define SWF_HAS_B      0x01
#define SWF_STATE      0x02
#define SWF_PEND       0x04
#define SWF_DRILL_DOOR 0x08
extern unsigned char sw_tmr;
extern unsigned char sw_cnt;
extern unsigned char sw_c[16];
extern unsigned char sw_r[16];
extern unsigned char sw_flags;
extern unsigned char sw_q_idx;
extern unsigned char ah2_active[MAX_ADV_HAZARDS_EX];
extern unsigned int  ah2_x[MAX_ADV_HAZARDS_EX];
extern unsigned int  ah2_y[MAX_ADV_HAZARDS_EX];
extern signed char   ah2_vx[MAX_ADV_HAZARDS_EX];
extern unsigned int  ah2_minx[MAX_ADV_HAZARDS_EX];
extern unsigned int  ah2_maxx[MAX_ADV_HAZARDS_EX];
extern unsigned char fb_tick2[MAX_ADV_HAZARDS_EX];
extern unsigned char ah_mode[MAX_ADV_HAZARDS + MAX_ADV_HAZARDS_EX];
extern unsigned char ah_wait[MAX_ADV_HAZARDS + MAX_ADV_HAZARDS_EX];
extern unsigned char en_dead_bits[4];
extern unsigned char pup_got_bits[2];
extern unsigned char adv_str_bank;
extern unsigned char adv_str_en_cnt;
extern unsigned char adv_str_haz_cnt;
extern unsigned char adv_str_pup_cnt;
extern const AdvEnDef *adv_str_en_ptr;
extern const AdvEnDef *adv_str_haz_ptr;
extern const AdvPupDef *adv_str_pup_ptr;
extern unsigned char adv_str_cx;
extern unsigned char adv_str_cy;
extern unsigned char adv_str_st;
extern unsigned char adv_str_ri;
extern unsigned char adv_str_buf[11];
extern unsigned char en_src_id[MAX_ADV_ENEMIES];
extern unsigned char ah_src_id[MAX_ADV_HAZARDS_ALL];
extern unsigned char ap_src_id[MAX_ADV_PUPS];
typedef union {
    struct { unsigned char pr, pc, pp, pp3, dx, dy; unsigned int stride, idx; } u;
    struct { unsigned char x0, x1, y0, y1, tall, bud; } s;
} AdvB4Scratch;
extern AdvB4Scratch b4_str_scratch;
void __fastcall__ adv_str_copy_fixed(unsigned char len);
void adv_stream_b4(unsigned char mode);
extern unsigned int  adv_chk3_x;
extern unsigned int  adv_chk3_y;
extern unsigned char adv_chk3_hit;
extern unsigned char crys_tmr[MAX_ADV_PUPS];
extern unsigned char bw_do_stream;
unsigned char __fastcall__ bank_adv_work(unsigned char pos);
void bank_tall_scroll(void);
void bank_adv_hud(void);
void bank_hurt_player(unsigned char is_pit);
unsigned char bank_fire_arrow(unsigned char owner, unsigned int wx, unsigned int wy,
                              unsigned char dir, unsigned char kind);
void bank_sfx(unsigned char id);
void bank_step_ninjas_b6(void);
void adv_step_ninjas_b6(void);
void bank_bot_update(void);
void bank_arena_load(unsigned char idx);
void bank_arena_restore(unsigned char idx);
void bank_arena_name(unsigned char idx, char *out, unsigned char max);
void bank_arena_label(unsigned char idx, char *out, unsigned char max);
void bank_smoke_oam(void);
void bank_adv_clouds(void);
void adv_clouds_oam_b10(void);
#define SPR_CLOUD_TOP  0x4C
#define SPR_CLOUD_MID  0x4D
#define SPR_CLOUD_EDGE 0x5F
void adv_load_stage_b2(unsigned char stage);
const char *adv_stage_name_b0(unsigned char stage);
/* Rotating-firebar baked arm offsets (fixed PRG3, src/firebar.c): (cos*24)//128.
   Sin offset = table[(phase+8)&31]. Must match tools/adv_gen/validator.py. */
extern const signed char fb_off[32];
/* Rotating-firebar tick counters (uchar, wraps; advanced by vx each frame).
   Defined in adv_actors_b5.c (ADV_BSS); stepped by BANK5 actors, drawn by
   bank-2, reset per stage by the BANK2 loader. */
extern unsigned char fb_tick[MAX_ADV_HAZARDS];
void adv_draw_init_vram_b2(void);
void adv_restore_view_vram_b2(void);
/* Banked stage RLE + metadata (fixed-decode trampoline reads BANK4 or BANK6 while caller is BANK2) */
void adv_decode_rle_fixed(unsigned char stage, unsigned char zone);
void adv_decode_bank4(unsigned char stage);
void adv_decode_bank9(unsigned char stage);
void adv_decode_zone0_b6(unsigned char stage);
void adv_decode_zone0_hi_b6(unsigned char stage);
void adv_paint_backdrop_b10(unsigned char stage);
void adv_apply_custom_stamps_b12(void);
void adv_paint_para_tall_b4(void);
void adv_paint_biome_horizon_b14(void);
void adv_geysers_b14(void);
void bank_adv_geysers_b14(void);
void spawn_bramble_b10(unsigned char bx, unsigned char by, unsigned char owner);
unsigned char bolt_zap_b10(unsigned char bx, unsigned char by, unsigned char owner, unsigned char age, unsigned char is_teams);
unsigned char bomb_detonate_b10(unsigned char bx, unsigned char by);
void step_range_b10(void);
void adv_step_brambles_b10(void);
extern unsigned char adv_br_pend;
void build_match_award_b0(char *out);
void build_adv_award_b0(char *out, unsigned char hits, unsigned char sec);

/* Bank 1 -> Bank 0 -> Bank 1 SFX bridge (shared with bank_sfx in fixed bank) */
#define play_sfx_b1 bank_sfx

extern unsigned char pad_cur[MAX_PLAYERS];
extern unsigned char pad_prev[MAX_PLAYERS];
extern unsigned char pad_trig[MAX_PLAYERS];
extern unsigned char title_sel;
extern unsigned char menu_cursor;
extern unsigned char mp_mode;

/* Arena helpers (Bank 3: src/arenas.c) */
void load_arena_b3(unsigned char idx);
void restore_banner_area_b3(unsigned char idx);
void arena_name_b3(unsigned char idx, char *out, unsigned char max);
void arena_menu_label_b3(unsigned char idx, char *out, unsigned char max);
void smoke_step_oam_b3(void);

/* Screen / Menu helpers (Bank 0: src/screens.c, Bank 12: src/adv_stamps_b12.c) */
void draw_splash_screen_b0(void);
void draw_title_screen_b12(void);
void step_title_lightning_b6(void);
void build_title_cur_b0(unsigned char *buf, unsigned char sel);
void draw_menu_screen_b0(void);
void update_menu_cursor_b0(unsigned char cursor);
unsigned char handle_menu_b0(unsigned char *buf);
void draw_hud_static_b0(void);
void refresh_hud_vram_b0(void);
void draw_banner_b0(const char *line1, const char *line2);
void draw_range_banner_b0(void);
void draw_pause_banner_b0(void);
void draw_trials_fail_b0(void);
void adv_draw_banner_b0(const char *line1, const char *line2);
void draw_pup_dialog_b0(unsigned char pt);
const unsigned char *adv_bg_pal_b0(unsigned char stage);
void draw_award_banner_b0(const char *line1, const char *line2, const char *line3);
void init_title_demo_b0(void);
void adv_clear_arena_nt_b0(void);

/* Audio helpers (Bank 0: src/sfx.c + fixed-bank cooperative NMI pump) */
extern volatile unsigned char nmi_cnt;
#pragma zpsym("nmi_cnt");
extern unsigned char nmi_last;
#pragma zpsym("nmi_last");
extern unsigned char bgm_pumping;
#pragma zpsym("bgm_pumping");
void audio_pump_fixed(void);
void sfx_init_b0(void);
void sfx_trigger_b0(unsigned char id);
void bgm_start_b0(unsigned char track);
void bgm_start_round_b0(void);
void bgm_prepare_load_b0(unsigned char stage);
void bgm_pause_b0(unsigned char paused);
void bgm_stop_b0(void);
unsigned char sfx_pre_b0(void);
void bgm_apply_b0(void);

/* CPU Bot (Bank 6: src/bot.c) */
void bot_update_all_b6(void);

/* Secondary Mechanics & Sprites (Bank 2: src/bank2.c) */
unsigned char step_world_b2(unsigned char double_haz);
extern unsigned char b2_kill_mask;
extern unsigned char b2_killer[MAX_PLAYERS];
extern unsigned char br_owner[MAX_BRAMBLES];
extern unsigned char orochi_ox, orochi_oy, orochi_tx, orochi_ty, orochi_cx, orochi_cy;
extern unsigned char pup_msg_id, pup_msg_tmr, pup_msg_p;
void update_particles_b2(void);
void drop_quiver_arrows_b2(unsigned char idx);
void step_title_demo_b2(void);
void render_sprites_b2(void);

/* Main-bank helpers */
void spawn_particle(unsigned char x, unsigned char y, unsigned char tile, unsigned char pal);
void fast_vfx(void);
void __fastcall__ arrow_vfx(unsigned char kind);
void fast_burst_16_b3(void);
void fast_burst_32_b3(void);
void fast_spec_arrows_b3(void);
void fast_puffs_oam_b3(void);
void __fastcall__ fast_oam_hide_b2(unsigned char prev_spr);
void fast_pup_banner_b2(void);
void fast_archer_full_b2(void);
#define SPAWN_VFX(vx, vy, vk, vd) do { \
    zp_sx = (vx); zp_sy = (vy); zp_st = (vk); zp_sa = (vd); \
    fast_vfx(); \
} while (0)
void fast_particle(void);
#define SPAWN_PARTICLE(px, py, tile, pal) do { \
    zp_sx = (px); zp_sy = (py); zp_st = (tile); zp_sa = (pal); \
    fast_particle(); \
} while (0)

#endif
