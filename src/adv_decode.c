/* Fixed-bank trampoline (PRG3): maps BANK4, runs the BANK4 unpacker (which
   shares its bank with the stage RLE), then restores BANK2. ~30 bytes.
   Caller must run from BANK2: there is no readable MMC1 bank shadow, so the
   restore target cannot be saved. Safe against NMI: the NMI handler never
   touches switchable banks, and the only caller (adv_load_stage_b2 during
   start_round) runs with rendering off. */
#include "game.h"

void adv_decode_rle_fixed(unsigned char stage, unsigned char ncols, unsigned char nrows) {
    mmc1_set_bank(4);
    adv_decode_bank4(stage, ncols, nrows);
    mmc1_set_bank(2);
}
