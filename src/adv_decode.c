/* Fixed-bank trampoline (PRG3): maps BANK4 (Zone 1) or BANK6 (Zone 0), runs
   the banked unpacker + metadata loader, then restores the caller's bank from
   `mmc1_bank`. Safe against NMI: NMI never touches switchable banks, and
   adv_load_stage_b2 runs with rendering off. */
#include "game.h"

unsigned char adv_custom_chr;
unsigned char adv_rbounds[6];

void adv_decode_rle_fixed(unsigned char stage, unsigned char zone) {
    unsigned char back = mmc1_bank;
    if (zone == 0xFF) {
        mmc1_set_bank(4);
        adv_stream_b4(stage);
    } else {
        if (!zone && stage) {
            if (stage >= 7) {
                mmc1_set_bank(6);
                adv_decode_zone0_hi_b6(stage);
            } else {
                mmc1_set_bank(14);
                adv_decode_zone0_b6(stage);
            }
        } else if (stage >= 7) {
            mmc1_set_bank(9);
            adv_decode_bank9(stage);
        } else {
            mmc1_set_bank(4);
            adv_decode_bank4(stage);
        }
        if (!adv_custom_chr) {
            mmc1_set_bank(10);
            adv_paint_backdrop_b10(stage);
        }
        mmc1_set_bank(12);
        adv_apply_custom_stamps_b12();
        if ((adv_custom_chr & 30) == 2) {
            mmc1_set_bank(13);
            adv_b13_dispatch(4);
        } else if ((adv_custom_chr & 8) || ((adv_custom_chr & 20) && zp_tmp)) {
            if (adv.rows > 26 && (adv_custom_chr & 16)) {
                mmc1_set_bank(4);
                adv_paint_para_tall_b4();
            } else {
                mmc1_set_bank(14);
                adv_paint_biome_horizon_b14();
            }
        }
    }
    mmc1_set_bank(back);
}
