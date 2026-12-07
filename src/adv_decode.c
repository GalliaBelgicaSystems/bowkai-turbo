/* Fixed-bank trampoline (PRG3): maps BANK4, runs the BANK4 unpacker (which
   shares its bank with the stage RLE), then restores BANK2. ~30 bytes. */
#include "game.h"

void adv_decode_rle_fixed(unsigned char stage, unsigned char ncols) {
    mmc1_set_bank(4);
    adv_decode_bank4(stage, ncols);
    mmc1_set_bank(2);
}
