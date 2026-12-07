#ifndef SFX_H
#define SFX_H

#define APU_SQ1_VOL   (*(volatile unsigned char *)0x4000)
#define APU_SQ1_SWEEP (*(volatile unsigned char *)0x4001)
#define APU_SQ1_LO    (*(volatile unsigned char *)0x4002)
#define APU_SQ1_HI    (*(volatile unsigned char *)0x4003)

#define APU_SQ2_VOL   (*(volatile unsigned char *)0x4004)
#define APU_SQ2_SWEEP (*(volatile unsigned char *)0x4005)
#define APU_SQ2_LO    (*(volatile unsigned char *)0x4006)
#define APU_SQ2_HI    (*(volatile unsigned char *)0x4007)

#define APU_TRI_CTRL  (*(volatile unsigned char *)0x4008)
#define APU_TRI_LO    (*(volatile unsigned char *)0x400A)
#define APU_TRI_HI    (*(volatile unsigned char *)0x400B)

#define APU_NOISE_VOL (*(volatile unsigned char *)0x400C)
#define APU_NOISE_LO  (*(volatile unsigned char *)0x400E)
#define APU_NOISE_HI  (*(volatile unsigned char *)0x400F)
#define APU_STATUS    (*(volatile unsigned char *)0x4015)

#define SFX_NONE    0
#define SFX_JUMP    1
#define SFX_DRAW    2
#define SFX_SHOOT   3
#define SFX_STICK   4
#define SFX_PICKUP  5
#define SFX_CATCH   6
#define SFX_DEATH   7
#define SFX_MENU    8
#define SFX_ACCEPT  9
#define SFX_WIN     10
#define SFX_POWERUP 11
#define SFX_BOMB     12
#define SFX_SHIELD   13
#define SFX_DASH     14
#define SFX_OVERTIME 15
#define SFX_BOOT     16
#define SFX_PORTAL   17
#define SFX_BREAK    18
#define SFX_CLANG    19
#define SFX_HURT     20
#define SFX_SLIDE    21

#define BGM_OFF     0
#define BGM_TITLE   1
#define BGM_BATTLE  2
#define BGM_VICTORY 3
#define BGM_STAGE1  4
#define BGM_STAGE2  5
#define BGM_STAGE3  6
#define BGM_STAGE4  7

#endif
