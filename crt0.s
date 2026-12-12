; Startup code for cc65 and Shiru's NES library (BOWKAI)
; based on code by Groepaz/Hitmen <groepaz@gmx.net>, Ullrich von Bassewitz <uz@cc65.org>

	USE_NESLIB_EXTRAS = 1

	.export _exit,__STARTUP__:absolute=1
	.export _mmc1_set_bank,_mmc1_set_chr1,_bank_smoke_oam,_bank_tall_scroll,_bank_adv_actors,_bank_adv_hud,_bank_bot_update,_bank_adv_clouds
	.export _OAM_BUF,_arena_map,_col_at_px,_fast_col,_fast_col_samey,_fast_col_arrow,_fast_spr,_fast_archer_oam,_fast_arrows_oam,_fast_particles_oam,_fast_step_particles,_fast_particle,_fast_move_4_4,_fast_arrow_hit,_fast_arrow_pickup,_fast_dec_timers,_fast_arrow_load,_fast_arrow_save,_fast_arrow_clash,_fast_adv_col,_fast_adv_col_tall,_fast_adv_col_stream,_fast_adv_boss_oam,_fast_adv_copy_run,_fast_adv_col_run,_fast_boss_proj_oam,_fast_boss_proj_step,_adv_draw_hud_b1,_fast_adv_arrow_step,_fast_adv_arrow_en_hit,_fast_adv_sync_screen
	.exportzp _spr_idx,_zp_sx,_zp_sy,_zp_st,_zp_sa,_zp_px,_zp_py,_zp_subx,_zp_suby,_zp_vx,_zp_vy,_zp_tmp,_zp_i
	.exportzp _mmc1_bank,_adv_sp_idx,_adv_sp_x,_adv_sp_c,_nmi_cnt
	.import initlib,push0,popa,popax,_main,zerobss,copydata
	.import _p_alive,_p_invuln,_p_px,_p_py,_p_ammo,_p_dash,_p_catch,_p_drop,_p_dash_cd,_p_tap_tmr,_p_duck,_p_cloak,_p_portal_cd
	.import _a_state,_a_px,_a_py,_a_subx,_a_suby,_a_vx,_a_vy,_a_grace,_a_age,_a_kind,_a_owner,_a_dir,_frame_cnt
	.import _pt_tmr,_pt_x,_pt_y,_pt_tile,_pt_pal
	.import _adv_c_cols,_adv_c_lock,_adv_c_bcol,_adv_c_rows
	.import _adv_ax,_adv_ay,_adv_pwx,_adv_pwy,_smoke_step_oam_b3,_tall_store_scroll_b5,_adv_step_enemies_boss_b5,_bot_update_all_b6,_adv_clouds_oam_b10

	; Linker generated symbols
	.import __RAM_START__   ,__RAM_SIZE__
	.import __ROM0_START__  ,__ROM0_SIZE__
	.import __STARTUP_LOAD__,__STARTUP_RUN__,__STARTUP_SIZE__
	.import	__CODE_LOAD__   ,__CODE_RUN__   ,__CODE_SIZE__
	.import	__RODATA_LOAD__ ,__RODATA_RUN__ ,__RODATA_SIZE__
	.import NES_MAPPER,NES_PRG_BANKS,NES_CHR_BANKS,NES_MIRRORING

	.include "zeropage.inc"


PPU_CTRL	=$2000
PPU_MASK	=$2001
PPU_STATUS	=$2002
PPU_OAM_ADDR	=$2003
PPU_OAM_DATA	=$2004
PPU_SCROLL	=$2005
PPU_ADDR	=$2006
PPU_DATA	=$2007
PPU_OAM_DMA	=$4014
PPU_FRAMECNT	=$4017
DMC_FREQ	=$4010
CTRL_PORT1	=$4016
CTRL_PORT2	=$4017

OAM_BUF		=$0200
_OAM_BUF	=$0200
_arena_map	=$6000
PAL_BUF		=$01c0



.segment "ZEROPAGE"

NTSC_MODE: 		.res 1
FRAME_CNT1:
_nmi_cnt: 		.res 1
FRAME_CNT2: 		.res 1
VRAM_UPDATE: 		.res 1
NAME_UPD_ADR: 		.res 2
NAME_UPD_ENABLE: 	.res 1
PAL_UPDATE: 		.res 1
PAL_BG_PTR: 		.res 2
PAL_SPR_PTR: 		.res 2
SCROLL_X: 		.res 1
SCROLL_Y: 		.res 1
SCROLL_X1: 		.res 1
SCROLL_Y1: 		.res 1
PAD_STATE: 		.res 2		;one byte per controller
PAD_STATEP: 		.res 2
PAD_STATET: 		.res 2
PPU_CTRL_VAR:		.res 1
PPU_CTRL_VAR1:		.res 1
PPU_MASK_VAR: 		.res 1
RAND_SEED: 		.res 2
FT_TEMP: 		.res 3

TEMP: 			.res 11

PAD_BUF			=TEMP+1

PTR			=TEMP	;word
LEN			=TEMP+2	;word
NEXTSPR			=TEMP+4
SCRX			=TEMP+5
SCRY			=TEMP+6
SRC			=TEMP+7	;word
DST			=TEMP+9	;word

RLE_LOW			=TEMP
RLE_HIGH		=TEMP+1
RLE_TAG			=TEMP+2
RLE_BYTE		=TEMP+3

_spr_idx:		.res 1
_zp_sx:			.res 1
_zp_sy:			.res 1
_zp_st:			.res 1
_zp_sa:			.res 1
_zp_px:			.res 1
_zp_py:			.res 1
_zp_subx:		.res 1
_zp_suby:		.res 1
_zp_vx:			.res 1
_zp_vy:			.res 1
_zp_tmp:		.res 1
_zp_i:			.res 1
_mmc1_bank:		.res 1		; shadow of the PRG bank mapped at $8000-$BFFF
_adv_sp_idx:		.res 1		; bit 7 = flat HUD split enabled, bit 0 = slot (0/1)
_adv_sp_x:		.res 2		; double-buffered split X low byte
_adv_sp_c:		.res 2		; double-buffered split NT bit (0/1)



.segment "HEADER"

    .byte $4e,$45,$53,$1a
	.byte <NES_PRG_BANKS
	.byte <NES_CHR_BANKS
	.byte <NES_MIRRORING|$02|(<NES_MAPPER<<4) ; $02 = battery-backed SRAM ($6000-$7FFF)
	.byte <NES_MAPPER&$f0
	.res 8,0



.segment "STARTUP"

start:
_exit:

    sei
    ldx #$ff
    txs
    ; Initialize MMC1 (Mapper 1): Vertical mirroring (10), fix Bank 3 at $C000 (11), 4KB CHR (1)
    lda #$80
    sta $8000
    lda #%00011110
    sta $8000
    lsr a
    sta $8000
    lsr a
    sta $8000
    lsr a
    sta $8000
    lsr a
    sta $8000
    ; CHR0 bank 0 -> $A000 (PT0 background)
    lda #0
    sta $a000
    sta $a000
    sta $a000
    sta $a000
    sta $a000
    ; CHR1 bank 1 -> $C000 (PT1 default sprites)
    lda #1
    jsr _mmc1_set_chr1
    ; PRG bank 0 -> $E000 (bit 4=0 enables 8KB battery WRAM at $6000-$7FFF)
    lda #0
    jsr _mmc1_set_bank
    ldx #0
    stx PPU_MASK
    stx DMC_FREQ
    stx PPU_CTRL		;no NMI

initPPU:

    bit PPU_STATUS
@1:
    bit PPU_STATUS
    bpl @1
@2:
    bit PPU_STATUS
    bpl @2

; no APU frame counter IRQs
	lda #$40
	sta PPU_FRAMECNT

clearPalette:

	lda #$3f
	sta PPU_ADDR
	stx PPU_ADDR
	lda #$0f
	ldx #$20
@1:
	sta PPU_DATA
	dex
	bne @1

clearVRAM:

	txa
	ldy #$20
	sty PPU_ADDR
	sta PPU_ADDR
	ldy #$10
@1:
	sta PPU_DATA
	inx
	bne @1
	dey
	bne @1

clearRAM:

    txa
@1:
    sta $000,x
    sta $100,x
    sta $200,x
    sta $300,x
    sta $400,x
    sta $500,x
    sta $600,x
    sta $700,x
    sta $7D00,x
    sta $7E00,x
    sta $7F00,x
    inx
    bne @1

	lda #4
	jsr _pal_bright
	jsr _pal_clear
	jsr _oam_clear

    jsr	zerobss
	jsr	copydata

    lda #<(__RAM_START__+__RAM_SIZE__)
    sta	sp
    lda	#>(__RAM_START__+__RAM_SIZE__)
    sta	sp+1            ; Set argument stack ptr

	jsr	initlib

	lda #%10000000
	sta <PPU_CTRL_VAR
	sta PPU_CTRL		;enable NMI
	lda #%00000110
	sta <PPU_MASK_VAR

waitSync3:
	lda <FRAME_CNT1
@1:
	cmp <FRAME_CNT1
	beq @1

detectNTSC:
	ldx #52				;blargg's code
	ldy #24
@1:
	dex
	bne @1
	dey
	bne @1

	lda PPU_STATUS
	and #$80
	sta <NTSC_MODE

	jsr _ppu_off

	lda #$fd
	sta <RAND_SEED
	sta <RAND_SEED+1

	lda #0
	sta PPU_SCROLL
	sta PPU_SCROLL
	sta PPU_OAM_ADDR

	jmp _main			;no parameters

	.include "neslib.sinc"

.segment "CODE"
; Switch 16KB MMC1 PRG bank at $8000-$BFFF (A = bank 0..2, bit 4=0 keeps WRAM enabled)
; Keeps a shadow in zero page so wrappers can save/restore without a `back` arg.
_mmc1_set_bank:
	sta <_mmc1_bank
	sta $e000
	lsr a
	sta $e000
	lsr a
	sta $e000
	lsr a
	sta $e000
	lsr a
	sta $e000
	rts

_mmc1_set_chr1:
	sta $c000
	lsr a
	sta $c000
	lsr a
	sta $c000
	lsr a
	sta $c000
	lsr a
	sta $c000
	rts

_bank_smoke_oam:
	lda <_mmc1_bank
	pha
	lda #3
	jsr _mmc1_set_bank
	jsr _smoke_step_oam_b3
	jmp _bank_tramp_ret

_bank_tall_scroll:
	lda <_mmc1_bank
	pha
	lda #5
	jsr _mmc1_set_bank
	jsr _tall_store_scroll_b5
	jmp _bank_tramp_ret

_bank_adv_actors:
	lda <_mmc1_bank
	pha
	lda #5
	jsr _mmc1_set_bank
	jsr _adv_step_enemies_boss_b5
	jmp _bank_tramp_ret

_bank_adv_hud:
	lda <_mmc1_bank
	pha
	lda #1
	jsr _mmc1_set_bank
	jsr _adv_draw_hud_b1
	jmp _bank_tramp_ret

_bank_bot_update:
	lda <_mmc1_bank
	pha
	lda #6
	jsr _mmc1_set_bank
	jsr _bot_update_all_b6
	jmp _bank_tramp_ret

_bank_adv_clouds:
	lda <_mmc1_bank
	pha
	lda #10
	jsr _mmc1_set_bank
	jsr _adv_clouds_oam_b10
_bank_tramp_ret:
	pla
	jmp _mmc1_set_bank

; unsigned char __fastcall__ col_at_px(unsigned char x, unsigned char y);
; unsigned char __fastcall__ fast_col(void);  (inputs: _zp_sx=x, _zp_sy=y)
_col_at_px:
	sta <_zp_sy
	jsr popa
	sta <_zp_sx
_fast_col_arrow:
	lda <_zp_px
	sta <_zp_sx
	lda <_zp_py
	sta <_zp_sy
_fast_col:
	lda <_zp_sy
	cmp #24
	bcc @empty
	sec
	sbc #24
	lsr a
	lsr a
	lsr a
	cmp #26
	bcs @empty
	tax
	lda col_row_lo,x
	sta <PTR
	lda col_row_hi,x
	sta <PTR+1
	lda <_zp_sx
	lsr a
	lsr a
	lsr a
	tay
	lda (PTR),y
	ldx #0
	rts
@empty:
	lda #0
	ldx #0
	rts

col_row_lo:
	.repeat 26, r
	.byte <(_arena_map + (r * 32))
	.endrepeat
col_row_hi:
	.repeat 26, r
	.byte >(_arena_map + (r * 32))
	.endrepeat

; unsigned char __fastcall__ fast_col_samey(void);
; Reuses PTR computed by immediately preceding fast_col() at same _zp_sy, with new _zp_sx.
_fast_col_samey:
	lda <_zp_sy
	cmp #24
	bcc @empty_s
	cmp #232
	bcs @empty_s
	lda <_zp_sx
	lsr a
	lsr a
	lsr a
	tay
	lda (PTR),y
	ldx #0
	rts
@empty_s:
	lda #0
	ldx #0
	rts

; void __fastcall__ fast_spr(void);
_fast_spr:
	ldx <_spr_idx
	lda <_zp_sy
	sta OAM_BUF+0,x
	lda <_zp_st
	sta OAM_BUF+1,x
	lda <_zp_sa
	sta OAM_BUF+2,x
	lda <_zp_sx
	sta OAM_BUF+3,x
	inx
	inx
	inx
	inx
	stx <_spr_idx
	rts

; void __fastcall__ fast_archer_oam(void);
; Emits 16x16 (4-sprite) archer at (_zp_sx, _zp_sy), base tile _zp_st, attr _zp_sa.
; Handles OAM_FLIP_H ($40) tile swapping automatically.
_fast_archer_oam:
	ldx <_spr_idx
	lda <_zp_sy
	sta OAM_BUF+0,x
	sta OAM_BUF+4,x
	clc
	adc #8
	sta OAM_BUF+8,x
	sta OAM_BUF+12,x

	lda <_zp_sx
	sta OAM_BUF+3,x
	sta OAM_BUF+11,x
	clc
	adc #8
	sta OAM_BUF+7,x
	sta OAM_BUF+15,x

	lda <_zp_sa
	sta OAM_BUF+2,x
	sta OAM_BUF+6,x
	sta OAM_BUF+10,x
	sta OAM_BUF+14,x
	and #$40
	bne @flipped

	lda <_zp_st
	sta OAM_BUF+1,x
	clc
	adc #1
	sta OAM_BUF+5,x
	adc #1
	sta OAM_BUF+9,x
	adc #1
	sta OAM_BUF+13,x
	jmp @done

@flipped:
	lda <_zp_st
	sta OAM_BUF+5,x
	clc
	adc #1
	sta OAM_BUF+1,x
	adc #1
	sta OAM_BUF+13,x
	adc #1
	sta OAM_BUF+9,x

@done:
	txa
	clc
	adc #16
	sta <_spr_idx
	rts

; void __fastcall__ fast_move_4_4(void);
; Advances (_zp_px,_zp_subx) and (_zp_py,_zp_suby) by signed (_zp_vx,_zp_vy) in 4.4 fixed point,
; wrapping _zp_py in [24, 232). Constant-time O(1) nibble arithmetic (no subtract loops).
_fast_move_4_4:
	lda <_zp_vx
	beq @done_x
	bmi @neg_x
	clc
	adc <_zp_subx
	tax
	and #$0f
	sta <_zp_subx
	txa
	lsr a
	lsr a
	lsr a
	lsr a
	clc
	adc <_zp_px
	sta <_zp_px
	jmp @done_x
@neg_x:
	eor #$ff
	clc
	adc #1
	sta <TEMP
	lda <_zp_subx
	eor #$0f
	clc
	adc <TEMP
	tax
	and #$0f
	eor #$0f
	sta <_zp_subx
	txa
	lsr a
	lsr a
	lsr a
	lsr a
	sta <TEMP
	lda <_zp_px
	sec
	sbc <TEMP
	sta <_zp_px

@done_x:
	lda <_zp_vy
	beq @done_y
	bmi @neg_y
	clc
	adc <_zp_suby
	tax
	and #$0f
	sta <_zp_suby
	txa
	lsr a
	lsr a
	lsr a
	lsr a
	clc
	adc <_zp_py
	sta <_zp_py
	jmp @wrap_y
@neg_y:
	eor #$ff
	clc
	adc #1
	sta <TEMP
	lda <_zp_suby
	eor #$0f
	clc
	adc <TEMP
	tax
	and #$0f
	eor #$0f
	sta <_zp_suby
	txa
	lsr a
	lsr a
	lsr a
	lsr a
	sta <TEMP
	lda <_zp_py
	sec
	sbc <TEMP
	sta <_zp_py

@wrap_y:
	lda <_zp_py
	cmp #24
	bcs @chk_hi
	clc
	adc #208
	sta <_zp_py
	rts
@chk_hi:
	cmp #232
	bcc @done_y
	sec
	sbc #208
	sta <_zp_py
@done_y:
	rts

; unsigned char __fastcall__ fast_arrow_hit(void);
; Inputs in ZP: _zp_px = ax, _zp_py = ay, _zp_st = owner, _zp_sa = grace.
; Returns player index 0..3 on hit, or 255 if no hit.
_fast_arrow_hit:
	ldy #3
@loop:
	lda _p_alive,y
	beq @next
	lda <_zp_px
	sec
	sbc _p_px,y
	cmp #13            ; <= PLR_W (12)
	bcs @next
	lda <_zp_py
	sec
	sbc _p_py,y
	cmp #15            ; <= PLR_H (14)
	bcs @next
	lda _p_invuln,y
	bne @next
	lda _p_dash,y
	cmp #3
	bcc @chk_owner
	lda _p_catch,y
	beq @next
@chk_owner:
	cpy <_zp_st
	bne @chk_duck
	lda <_zp_sa
	bne @next
@chk_duck:
	ldx _p_duck,y
	beq @hit_ok
	lda <_zp_py
	sec
	sbc _p_py,y
	cmp #5
	bcc @next
@hit_ok:
	tya
	ldx #0
	rts
@next:
	dey
	bpl @loop
	lda #255
	ldx #0
	rts

; unsigned char __fastcall__ fast_arrow_pickup(void);
; Inputs in ZP: _zp_px = ax, _zp_py = ay.
; Returns player index 0..3 on pickup, or 255 if none.
_fast_arrow_pickup:
	ldy #3
@loop:
	lda _p_alive,y
	beq @next
	lda _p_ammo,y
	cmp #3             ; MAX_AMMO
	bcs @next
	lda _p_px,y
	clc
	adc #17
	sec
	sbc <_zp_px
	cmp #23
	bcs @next
	lda _p_py,y
	clc
	adc #18
	sec
	sbc <_zp_py
	cmp #23
	bcs @next
	tya
	ldx #0
	rts
@next:
	dey
	bpl @loop
	lda #255
	ldx #0
	rts

; void __fastcall__ fast_dec_timers(void);
; Decrements non-zero player timers for index _zp_i in one X-indexed pass.
_fast_dec_timers:
	ldx <_zp_i
	lda _p_invuln,x
	beq @1
	dec _p_invuln,x
@1:	lda _p_catch,x
	beq @2
	dec _p_catch,x
@2:	lda _p_drop,x
	beq @3
	dec _p_drop,x
@3:	lda _p_dash,x
	beq @4
	dec _p_dash,x
@4:	lda _p_dash_cd,x
	beq @5
	dec _p_dash_cd,x
@5:	lda _p_tap_tmr,x
	beq @6
	dec _p_tap_tmr,x
@6:	lda _p_cloak,x
	beq @7
	dec _p_cloak,x
@7:	lda _p_portal_cd,x
	beq @8
	dec _p_portal_cd,x
@8:	rts

; void __fastcall__ fast_arrow_load(void);
; Updates a_grace/a_age/gravity, populates ZP (_zp_px/py/subx/suby/vx/vy/st/sa),
; and tail-calls _fast_move_4_4 for arrow index _zp_i.
_fast_arrow_load:
	ldx <_zp_i
	lda _a_grace,x
	beq @no_gr
	dec _a_grace,x
	lda _a_grace,x
@no_gr:
	sta <_zp_sa
	lda _a_owner,x
	sta <_zp_st
	lda _a_px,x
	sta <_zp_px
	lda _a_py,x
	sta <_zp_py
	lda _a_subx,x
	sta <_zp_subx
	lda _a_suby,x
	sta <_zp_suby
	lda _a_vx,x
	sta <_zp_vx
	lda _a_vy,x
	sta <_zp_vy
	lda _a_age,x
	cmp #255
	beq @age_max
	clc
	adc #1
	sta _a_age,x
@age_max:
	cmp #13            ; > ARROW_GRAV_DELAY (12)
	bcc @do_move
	lda _a_kind,x
	cmp #2             ; ARR_BOLT
	beq @do_move
	cmp #3             ; ARR_LASER
	beq @do_move
	lda <_zp_vy
	clc
	adc #2
	bmi @grav_store
	cmp #61
	bcc @grav_store
	lda #60
@grav_store:
	sta <_zp_vy
	sta _a_vy,x
	lda _a_age,x
	and #3
	bne @do_move
	; Inline 8-way a_dir update from signed (_zp_vx, _zp_vy)
	lda <_zp_vy
	bpl @vy_pos
	cmp #232           ; -24 (signed < -24 means 128..231)
	bcs @vy_mid
	; N / NE / NW
	lda <_zp_vx
	bpl @n_pos
	cmp #232           ; < -24 -> NW (3)
	bcs @dir_n
	lda #3
	bne @set_dir
@n_pos:
	cmp #25            ; > 24 -> NE (1)
	bcc @dir_n
	lda #1
	bne @set_dir
@dir_n:
	lda #2
	bne @set_dir
@vy_pos:
	cmp #25            ; > 24 -> SE/SW/S
	bcc @vy_mid
	lda <_zp_vx
	bpl @s_pos
	cmp #232           ; < -24 -> SW (5)
	bcs @dir_s
	lda #5
	bne @set_dir
@s_pos:
	cmp #25            ; > 24 -> SE (7)
	bcc @dir_s
	lda #7
	bne @set_dir
@dir_s:
	lda #6
	bne @set_dir
@vy_mid:
	lda <_zp_vx
	bmi @dir_w
	lda #0             ; E (0)
	beq @set_dir
@dir_w:
	lda #4             ; W (4)
@set_dir:
	sta _a_dir,x
@do_move:
	jmp _fast_move_4_4

; void __fastcall__ fast_arrow_save(void);
_fast_arrow_save:
	ldx <_zp_i
	lda <_zp_px
	sta _a_px,x
	lda <_zp_py
	sta _a_py,x
	lda <_zp_subx
	sta _a_subx,x
	lda <_zp_suby
	sta _a_suby,x
	rts

; unsigned char __fastcall__ fast_arrow_clash(void);
; Scans j = _zp_i-1..0 for opposing ARROW_FLYING collision with (_zp_px, _zp_py). Returns j or 255.
_fast_arrow_clash:
	ldy <_zp_i
	beq @cl_none
	dey
@cl_loop:
	lda _a_state,y
	cmp #1
	bne @cl_next
	lda <_zp_px
	sec
	sbc _a_px,y
	clc
	adc #6
	cmp #13
	bcs @cl_next
	lda <_zp_py
	sec
	sbc _a_py,y
	clc
	adc #6
	cmp #13
	bcs @cl_next
	lda _a_owner,y
	cmp <_zp_st
	bne @cl_hit
	lda <_zp_vx
	eor _a_vx,y
	bmi @cl_hit
	lda <_zp_vy
	eor _a_vy,y
	bpl @cl_next
@cl_hit:
	tya
	ldx #0
	rts
@cl_next:
	dey
	bpl @cl_loop
@cl_none:
	lda #255
	ldx #0
	rts

; void __fastcall__ fast_arrows_oam(void);
; Renders all active arrows (0..7) directly into OAM_BUF at _spr_idx.
fast_arr_tile_tbl:
	.byte $20, $22, $21, $22, $20, $22, $21, $22
fast_arr_flip_tbl:
	.byte $00, $00, $00, $40, $40, $C0, $80, $80

_fast_arrows_oam:
	ldx <_spr_idx
	ldy #7
@ao_loop:
	lda _a_state,y
	bne :+
	jmp @ao_next
:	cmp #1             ; ARROW_FLYING
	bne @ao_stuck
	lda _a_kind,y
	cmp #1             ; ARR_BOMB
	bne @ao_norm
	lda _frame_cnt
	and #2
	beq @ao_norm
	lda #$3C           ; SPR_BOMB_FLIGHT
	sta <_zp_st
	lda _a_owner,y
	jmp @ao_emit
@ao_stuck:
	tya
	eor _frame_cnt
	and #31
	bne @ao_norm
	lda #$23           ; SPR_GLINT
	sta <_zp_st
	lda _a_owner,y
	jmp @ao_emit
@ao_norm:
	lda _a_kind,y
	bne @ao_spec
	lda _a_owner,y
	jmp @ao_got_pal
@ao_spec:
	cmp #2             ; ARR_BOLT
	beq @ao_pal3
	cmp #4             ; ARR_DRILL
	beq @ao_pal3
	cmp #3             ; ARR_LASER
	bne @ao_chk_br
	lda _frame_cnt
	and #2
	beq @ao_pal2
	lda #1
	bne @ao_got_pal
@ao_chk_br:
	cmp #5             ; ARR_BRAMBLE
	beq @ao_pal2
	lda _a_owner,y
	jmp @ao_got_pal
@ao_pal3:
	lda #3
	bne @ao_got_pal
@ao_pal2:
	lda #2
@ao_got_pal:
	sta <_zp_sa
	stx <TEMP
	lda _a_dir,y
	tax
	lda fast_arr_tile_tbl,x
	sta <_zp_st
	lda fast_arr_flip_tbl,x
	ora <_zp_sa
	ldx <TEMP
@ao_emit:
	sta OAM_BUF+2,x
	lda _a_py,y
	sec
	sbc #4
	sta OAM_BUF+0,x
	lda <_zp_st
	sta OAM_BUF+1,x
	lda _a_px,y
	sec
	sbc #4
	sta OAM_BUF+3,x
	inx
	inx
	inx
	inx
@ao_next:
	dey
	bmi @ao_done
	jmp @ao_loop
@ao_done:
	stx <_spr_idx
	rts

; void __fastcall__ fast_particles_oam(void);
; Renders active particles (0..5) directly into OAM_BUF at _spr_idx.
_fast_particles_oam:
	ldx <_spr_idx
	ldy #5
@po_loop:
	lda _pt_tmr,y
	beq @po_next
	lda _pt_y,y
	sta OAM_BUF+0,x
	lda _pt_tile,y
	sta OAM_BUF+1,x
	lda _pt_pal,y
	sta OAM_BUF+2,x
	lda _pt_x,y
	sta OAM_BUF+3,x
	inx
	inx
	inx
	inx
@po_next:
	dey
	bpl @po_loop
	stx <_spr_idx
	rts

; void __fastcall__ fast_step_particles(void);
_fast_step_particles:
	ldx #5
@ps_loop:
	lda _pt_tmr,x
	beq @ps_next
	dec _pt_tmr,x
@ps_next:
	dex
	bpl @ps_loop
	rts

; void __fastcall__ fast_particle(void);
_fast_particle:
	ldx #5
@fp_loop:
	lda _pt_tmr,x
	beq @fp_found
	dex
	bpl @fp_loop
	rts
@fp_found:
	lda #12
	sta _pt_tmr,x
	lda <_zp_sx
	sta _pt_x,x
	lda <_zp_sy
	sta _pt_y,x
	lda <_zp_st
	sta _pt_tile,x
	lda <_zp_sa
	sta _pt_pal,x
	rts

; void __fastcall__ fast_adv_copy_run(unsigned char n);
; Copy n bytes from (zp_sx,zp_sy) to (zp_st,zp_sa). Caller presets both ZP
; pairs (they are scratch; the NMI never touches zp_sx..zp_sa). Clobbers A/X/Y.
; Used by the tall-mode VRAM streamer to move tile/attr runs without cc65's
; 16-bit indexed-addressing overhead (~200 cycles/byte -> ~14/byte).
_fast_adv_copy_run:
	tax
	beq @done
	ldy #0
@loop:
	lda (_zp_sx),y
	sta (_zp_st),y
	iny
	dex
	bne @loop
@done:
	rts

; void __fastcall__ fast_adv_col_run(unsigned char n);
; Copy n bytes from (zp_sx,zp_sy) to (zp_st,zp_sa), advancing source by 64 or
; 128 per byte depending on _adv_c_cols. Same ZP/NMI constraints as above.
_fast_adv_col_run:
	tax
	beq @done
	ldy #0
@loop:
	lda (_zp_sx),y
	sta (_zp_st),y
	lda _adv_c_cols
	cmp #65
	lda #64
	bcc @s64
	lda #128
@s64:
	clc
	adc <_zp_sx
	sta <_zp_sx
	bcc @nowrap
	inc <_zp_sy
@nowrap:
	inc <_zp_st
	bne @nowrap2
	inc <_zp_sa
@nowrap2:
	dex
	bne @loop
@done:
	rts

; unsigned char __fastcall__ fast_adv_col_tall(unsigned int wx);
; Fast tall-map (64-stride) tile->col lookup in fixed CODE:
; A/X = wx, _zp_sy/_zp_st = wy. Shared by BANK1 and BANK5 without bank switch.
_fast_adv_col_tall:
	cpx #8
	bcs @ret_solid
	stx <_zp_tmp
	lsr <_zp_tmp
	ror a
	lsr <_zp_tmp
	ror a
	lsr <_zp_tmp
	ror a
	cmp _adv_c_cols
	bcs @ret_solid
	ldx _adv_c_lock
	beq @chk_y
	cmp _adv_c_bcol
	bcc @ret_solid
@chk_y:
	tay
	lda <_zp_sy
	sec
	sbc #24
	sta <_zp_tmp
	lda <_zp_st
	sbc #0
	bcc @ret_empty
	cmp #8
	bcs @ret_empty
	lsr a
	ror <_zp_tmp
	lsr a
	ror <_zp_tmp
	lsr a
	ror <_zp_tmp
	lda <_zp_tmp
	cmp _adv_c_rows
	bcs @ret_empty
	ldx _adv_c_cols
	cpx #65
	bcs @stride128
	lsr a
	ror <PTR
	lsr a
	ror <PTR
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda <PTR
	and #$C0
	jmp @do_read
@stride128:
	lsr a
	ror <PTR
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda <PTR
	and #$80
@do_read:
	sta <PTR
	lda (PTR),y
	tax
	and #$F0
	cmp #$10
	bne @ret_empty
	txa
	and #$0F
	tax
	lda adv_col_lut,x
	ldx #0
	rts
@ret_solid:
	lda #4
	ldx #0
	rts
@ret_empty:
	lda #0
	ldx #0
	rts

.segment "RODATA"
adv_col_lut:
	.include "src/adv_col_lut.inc"   ; shared with the C copies (tools/gen_col_lut.py)

.segment "BANK1"
; unsigned char __fastcall__ fast_adv_col_stream(unsigned char *vbuf, unsigned char pos, unsigned char c);
; Streams 27 column tiles + 8 attribute updates into vbuf[pos..]. Returns pos + 54.
_fast_adv_col_stream:
	sta <_zp_tmp        ; c (0..127)
	jsr popa
	sta <_zp_i          ; pos
	jsr popax
	sta <DST
	stx <DST+1          ; DST = vbuf

	ldy <_zp_i          ; Y = pos
	lda <_zp_tmp        ; c
	and #$20
	bne @nt_b
	lda #$A0            ; ($2000 >> 8) | NT_UPD_VERT
	ldx #$23            ; attr table A high byte
	bne @hdr
@nt_b:
	lda #$A4            ; ($2400 >> 8) | NT_UPD_VERT
	ldx #$27            ; attr table B high byte
@hdr:
	stx <_zp_sa         ; attr table high byte
	sta (DST),y
	iny
	lda <_zp_tmp
	and #$1F
	sta <_zp_st         ; nc (0..31)
	ora #$60            ; $60 + nc (ARENA_ROW_OFF=3 -> 3<<5)
	sta (DST),y
	iny
	lda #27
	sta (DST),y
	iny

	; Emit 26 rows from arena_map ($6000..$79FF, 256 bytes/row -> 1 row/page)
	ldx <_zp_tmp        ; X = c (0..255)
	.repeat 26, k
	lda _arena_map + (k * $100),x
	sta (DST),y
	iny
	.endrepeat

	; Bottom row: preserve biome solid fill tile from arena_map[(25 << 8) + c] (0 = pit)
	lda _arena_map+$1900,x
	sta (DST),y
	iny

	; Emit 8 attribute bytes from adv_attrs ($7A00..$7BFF, 64 bytes/row)
	lda <_zp_st         ; nc (0..31)
	lsr a
	lsr a
	ora #$C0            ; $C0 + (nc >> 2)
	sta <_zp_st
	lda <_zp_tmp        ; c (0..255)
	lsr a
	lsr a
	tax                 ; X = gcol (0..63)
	.repeat 8, k
	lda <_zp_sa
	sta (DST),y
	iny
	lda <_zp_st
	.if k > 0
	ora #(k * 8)
	.endif
	sta (DST),y
	iny
	lda $7A00 + (k * 64),x
	sta (DST),y
	iny
	.endrepeat

	tya
	ldx #0
	rts

; unsigned char __fastcall__ fast_adv_col(unsigned int wx);
; Fast Adventure tile->col lookup using _zp_sy = wy and 256-stride _arena_map ($6000..$79FF).
_fast_adv_col:
	cpx #8
	bcs @ret_solid
	stx <_zp_tmp
	lsr <_zp_tmp
	ror a
	lsr <_zp_tmp
	ror a
	lsr <_zp_tmp
	ror a
	cmp _adv_c_cols
	bcs @ret_solid
	ldx _adv_c_lock
	beq @chk_y
	cmp _adv_c_bcol
	bcc @ret_solid
@chk_y:
	tay
	lda <_zp_sy
	cmp #24
	bcc @ret_empty
	sec
	sbc #24
	lsr a
	lsr a
	lsr a
	cmp #26
	bcs @ret_empty
	clc
	adc #$60
	sta <PTR+1
	lda #0
	sta <PTR
	lda (PTR),y
	tax
	and #$F0
	cmp #$10
	bne @ret_empty
	txa
	and #$0F
	tax
	lda adv_col_lut,x
	ldx #0
	rts
@ret_solid:
	lda #4
	ldx #0
	rts
@ret_empty:
	lda #0
	ldx #0
	rts

; void adv_draw_hud_b1(void);
; BANK1: fast OAM emitter for tall-stage sprite HUD (3 hearts, 3 ammo, 2 stage
; digits, and up to 12 boss hearts in 2 rows of 8). Cuts ~4,300 cycles/frame.
ADV_HP          = $7C00 + 12
ADV_STAGE       = $7C00 + 14
ADV_BOSS_LOCK   = $7C00 + 16
ADV_BOSS_ACTIVE = $7C00 + 17
ADV_BOSS_HP     = $7C00 + 19
ADV_BOSS_MAX_HP = $7C00 + 20

_adv_draw_hud_b1:
	ldx <_spr_idx
	; 3 Player hearts at x=8,16,24 y=8
	ldy #0
	lda #8
	sta <_zp_sx
@hp_loop:
	lda #8
	sta OAM_BUF+0,x
	cpy ADV_HP
	lda #$4E            ; SPR_HUD_NONE
	bcs @hp_t
	lda #$47            ; SPR_HEART
@hp_t:
	sta OAM_BUF+1,x
	lda #0
	sta OAM_BUF+2,x
	lda <_zp_sx
	sta OAM_BUF+3,x
	clc
	adc #8
	sta <_zp_sx
	inx
	inx
	inx
	inx
	iny
	cpy #3
	bcc @hp_loop

	; 3 Player ammo pips at x=44,52,60 y=8
	ldy #0
	lda #44
	sta <_zp_sx
@am_loop:
	lda #8
	sta OAM_BUF+0,x
	cpy _p_ammo
	lda #$EA            ; SPR_AMMO_EMPTY
	bcs @am_t
	lda #$4F            ; SPR_HUD_AMMO
@am_t:
	sta OAM_BUF+1,x
	lda #0
	sta OAM_BUF+2,x
	lda <_zp_sx
	sta OAM_BUF+3,x
	clc
	adc #8
	sta <_zp_sx
	inx
	inx
	inx
	inx
	iny
	cpy #3
	bcc @am_loop

	; Stage number (adv.stage + 1) as two gold digits at x=232,240 y=16
	lda ADV_STAGE
	clc
	adc #1
	ldy #$E0            ; SPR_DIGIT_BASE ('0')
	cmp #10
	bcc @stg_lt10
	sec
	sbc #10
	iny                 ; '1'
@stg_lt10:
	clc
	adc #$E0            ; ones tile
	sta <_zp_st
	lda #16
	sta OAM_BUF+0,x
	sta OAM_BUF+4,x
	tya
	sta OAM_BUF+1,x
	lda <_zp_st
	sta OAM_BUF+5,x
	lda #3
	sta OAM_BUF+2,x
	sta OAM_BUF+6,x
	lda #232
	sta OAM_BUF+3,x
	lda #240
	sta OAM_BUF+7,x
	txa
	clc
	adc #8
	tax

	; Boss HP bar (up to 12 hearts: 8 on y=17, remainder on y=25, right-aligned from x=248)
	lda ADV_BOSS_LOCK
	beq @hud_done
	lda ADV_BOSS_ACTIVE
	beq @hud_done
	lda ADV_BOSS_HP
	beq @hud_done
	lda ADV_BOSS_MAX_HP
	cmp #12
	bcc @bm_ok
	lda #12
@bm_ok:
	beq @hud_done
	sta <_zp_i          ; m (1..12)
	ldy #0
	lda #248
	sta <_zp_sx
	lda #17
	sta <_zp_sy
@bh_loop:
	cpy #8
	bne @bh_same_row
	lda #248
	sta <_zp_sx
	lda #25
	sta <_zp_sy
@bh_same_row:
	lda <_zp_sy
	sta OAM_BUF+0,x
	cpy ADV_BOSS_HP
	lda #$4E            ; SPR_HUD_NONE
	bcs @bh_t
	lda #$47            ; SPR_HEART
@bh_t:
	sta OAM_BUF+1,x
	lda #0
	sta OAM_BUF+2,x
	lda <_zp_sx
	sta OAM_BUF+3,x
	sec
	sbc #8
	sta <_zp_sx
	inx
	inx
	inx
	inx
	iny
	cpy <_zp_i
	bcc @bh_loop
@hud_done:
	stx <_spr_idx
	rts

; AdvState ($7C00) camera/dimensions addresses (pinned by tools/check_adv_offsets.py)
ADV_CAM_X       = $7C00 + 4
ADV_CAM_Y       = $7C00 + 6
ADV_COLS        = $7C00 + 253
ADV_ROWS        = $7C00 + 254

; unsigned char __fastcall__ fast_adv_arrow_step(unsigned char idx);
; BANK1: advances flying arrow idx (grace, age, gravity, 16-bit 4.4 X/Y move,
; world/camera bounds, a_px/a_py). Returns 1 if alive, 0 if freed (OOB).
_fast_adv_arrow_step:
	tax                 ; X = idx (0..7)
	asl a
	tay                 ; Y = idx * 2
	; Grace & age
	lda _a_owner,x
	bne @no_gr
	lda _a_grace,x
	beq @no_gr
	dec _a_grace,x
@no_gr:
	lda _a_age,x
	cmp #255
	beq @age_max
	clc
	adc #1
	sta _a_age,x
@age_max:
	; Gravity: kind != ARR_BOLT(2) && kind != ARR_LASER(3) && age > 12 -> if (vy < 60) vy += 2
	cmp #13
	bcc @no_grav
	lda _a_kind,x
	cmp #2
	beq @no_grav
	cmp #3
	beq @no_grav
	lda _a_vy,x
	bmi @add_grav
	cmp #60
	bcs @no_grav
@add_grav:
	clc
	adc #2
	sta _a_vy,x
@no_grav:
	; 16-bit 4.4 X step
	lda _a_vx,x
	bmi @vx_neg
	clc
	adc _a_subx,x
	sta <TEMP
	and #$0F
	sta _a_subx,x
	lda <TEMP
	lsr a
	lsr a
	lsr a
	lsr a
	clc
	adc _adv_ax,y
	sta _adv_ax,y
	lda _adv_ax+1,y
	adc #0
	sta _adv_ax+1,y
	jmp @do_y
@vx_neg:
	clc
	adc _a_subx,x
	bcs @vx_nocarry_pos ; subx + signed_vx >= 0 -> dx = 0
	sta <TEMP
	and #$0F
	sta _a_subx,x
	lda <TEMP
	lsr a
	lsr a
	lsr a
	lsr a
	ora #$F0            ; arithmetic >> 4 (-8..-1)
	clc
	adc _adv_ax,y
	sta _adv_ax,y
	lda _adv_ax+1,y
	adc #$FF
	sta _adv_ax+1,y
	jmp @do_y
@vx_nocarry_pos:
	and #$0F
	sta _a_subx,x

@do_y:
	; 16-bit 4.4 Y step
	lda _a_vy,x
	bmi @vy_neg
	clc
	adc _a_suby,x
	sta <TEMP
	and #$0F
	sta _a_suby,x
	lda <TEMP
	lsr a
	lsr a
	lsr a
	lsr a
	clc
	adc _adv_ay,y
	sta _adv_ay,y
	lda _adv_ay+1,y
	adc #0
	sta _adv_ay+1,y
	jmp @chk_bounds
@vy_neg:
	clc
	adc _a_suby,x
	bcs @vy_nocarry_pos
	sta <TEMP
	and #$0F
	sta _a_suby,x
	lda <TEMP
	lsr a
	lsr a
	lsr a
	lsr a
	ora #$F0
	clc
	adc _adv_ay,y
	sta _adv_ay,y
	lda _adv_ay+1,y
	adc #$FF
	sta _adv_ay+1,y
	jmp @chk_bounds
@vy_nocarry_pos:
	and #$0F
	sta _a_suby,x

@chk_bounds:
	; World X bound: nx < (ADV_COLS << 3)
	lda _adv_ax+1,y
	cmp #8
	bcs @oob_near
	sta <_zp_tmp
	lda _adv_ax,y
	lsr <_zp_tmp
	ror a
	lsr <_zp_tmp
	ror a
	lsr <_zp_tmp
	ror a
	cmp ADV_COLS
	bcc @chk_wy
@oob_near:
	jmp @oob
@chk_wy:
	; World Y bound: 24 <= ny < 24 + (ADV_ROWS << 3)
	lda _adv_ay,y
	sec
	sbc #24
	sta <TEMP
	lda _adv_ay+1,y
	sbc #0
	bcc @oob_near
	cmp #8
	bcs @oob_near
	lsr a
	ror <TEMP
	lsr a
	ror <TEMP
	lsr a
	ror <TEMP
	lda <TEMP
	cmp ADV_ROWS
	bcs @oob_near

	; Camera X check & a_px[x]: dx = nx - cam_x
	lda _adv_ax,y
	sec
	sbc ADV_CAM_X
	sta <TEMP
	lda _adv_ax+1,y
	sbc ADV_CAM_X+1
	beq @dx_vis         ; 0..255 -> a_px = lo
	cmp #1
	beq @dx_hi
	cmp #$FF
	bne @oob
	lda <TEMP
	cmp #$F0            ; -16..-1 -> a_px = 255
	bcc @oob
	lda #255
	bne @st_px
@dx_hi:
	lda <TEMP
	cmp #24             ; 256..279 -> a_px = 255
	bcs @oob
	lda #255
	bne @st_px
@dx_vis:
	lda <TEMP
@st_px:
	sta _a_px,x

	; Camera Y check & a_py[x]: dy = ny - cam_y
	lda _adv_ay,y
	sec
	sbc ADV_CAM_Y
	sta <TEMP
	lda _adv_ay+1,y
	sbc ADV_CAM_Y+1
	beq @dy_vis
	cmp #$FF
	bne @oob
	lda <TEMP
	cmp #$F8            ; -8..-1 -> a_py = 255
	bcc @oob
	lda #255
	bne @st_py
@dy_vis:
	lda <TEMP
	cmp #240
	bcs @oob
@st_py:
	sta _a_py,x
	lda #1
	ldx #0
	rts
@oob:
	lda #0
	sta _a_state,x
	ldx #0
	rts

; unsigned char __fastcall__ fast_adv_arrow_en_hit(unsigned char idx);
; BANK1: checks arrow idx against all 10 enemies in adv.en_* (ascending order).
; Hit iff (uint16)(ax+3 - en_x) <= 13 && (uint16)(ay+3 - en_y) < 15.
; Returns enemy index 0..9 or 255.
_fast_adv_arrow_en_hit:
	asl a
	tay
	lda _adv_ax,y
	clc
	adc #3
	sta <TEMP+0
	lda _adv_ax+1,y
	adc #0
	sta <TEMP+1
	lda _adv_ay,y
	clc
	adc #3
	sta <TEMP+2
	lda _adv_ay+1,y
	adc #0
	sta <TEMP+3
	ldx #0
	ldy #0
@eh_loop:
	lda ADV_EN_TYPE,x
	beq @eh_next
	lda <TEMP+0
	sec
	sbc ADV_EN_X,y
	sta <_zp_tmp
	lda <TEMP+1
	sbc ADV_EN_X+1,y
	bne @eh_next
	lda <_zp_tmp
	cmp #14
	bcs @eh_next
	lda <TEMP+2
	sec
	sbc ADV_EN_Y,y
	sta <_zp_tmp
	lda <TEMP+3
	sbc ADV_EN_Y+1,y
	bne @eh_next
	lda <_zp_tmp
	cmp #15
	bcs @eh_next
	txa
	ldx #0
	rts
@eh_next:
	iny
	iny
	inx
	cpx #10
	bcc @eh_loop
	lda #255
	ldx #0
	rts

; void __fastcall__ fast_adv_sync_screen(unsigned char tall);
; BANK1: updates a_px/a_py for active arrows and steps+updates pt_x/pt_y for
; active particles relative to (adv.cam_x, adv.cam_y).
_fast_adv_sync_screen:
	sta <_zp_i          ; tall (0 or 1)
	ldx #7
	ldy #14
@sa_loop:
	lda _a_state,x
	beq @sa_next
	lda _adv_ax,y
	sec
	sbc ADV_CAM_X
	sta <TEMP
	lda _adv_ax+1,y
	sbc ADV_CAM_X+1
	beq @sa_xok
	lda #255
	bne @sa_stx
@sa_xok:
	lda <TEMP
@sa_stx:
	sta _a_px,x
	lda <_zp_i
	bne @sa_tall
	lda _adv_ay,y
	jmp @sa_sty
@sa_tall:
	lda _adv_ay,y
	sec
	sbc ADV_CAM_Y
	sta <TEMP
	lda _adv_ay+1,y
	sbc ADV_CAM_Y+1
	bne @sa_yoff
	lda <TEMP
	cmp #240
	bcc @sa_sty
@sa_yoff:
	lda #255
@sa_sty:
	sta _a_py,x
@sa_next:
	dey
	dey
	dex
	bpl @sa_loop

	ldx #5
	ldy #10
@sp_loop:
	lda _pt_tmr,x
	beq @sp_next
	dec _pt_tmr,x
	lda _adv_pwx,y
	sec
	sbc ADV_CAM_X
	sta <TEMP
	lda _adv_pwx+1,y
	sbc ADV_CAM_X+1
	beq @sp_xok
	lda #255
	bne @sp_stx
@sp_xok:
	lda <TEMP
@sp_stx:
	sta _pt_x,x
	lda <_zp_i
	bne @sp_tall
	lda _adv_pwy,y
	jmp @sp_sty
@sp_tall:
	lda _adv_pwy,y
	sec
	sbc ADV_CAM_Y
	sta <TEMP
	lda _adv_pwy+1,y
	sbc ADV_CAM_Y+1
	bne @sp_yoff
	lda <TEMP
	cmp #240
	bcc @sp_sty
@sp_yoff:
	lda #255
@sp_sty:
	sta _pt_y,x
@sp_next:
	dey
	dey
	dex
	bpl @sp_loop
	rts

.segment "BANK2"
; void __fastcall__ fast_adv_boss_oam(void);
; Emits 32x32 (16-sprite) boss at (_zp_sx, _zp_sy), base tile _zp_st, attr _zp_sa.
_fast_adv_boss_oam:
	ldx <_spr_idx
	cpx #192
	bcc @go
	rts
@go:
	lda #4
	sta <_zp_i
@row_loop:
	lda <_zp_sy
	cmp #239
	bcs @next_row
	sta OAM_BUF+0,x
	sta OAM_BUF+4,x
	sta OAM_BUF+8,x
	sta OAM_BUF+12,x

	lda <_zp_sa
	sta OAM_BUF+2,x
	sta OAM_BUF+6,x
	sta OAM_BUF+10,x
	sta OAM_BUF+14,x

	lda <_zp_sx
	sta OAM_BUF+3,x
	clc
	adc #8
	sta OAM_BUF+7,x
	clc
	adc #8
	sta OAM_BUF+11,x
	clc
	adc #8
	sta OAM_BUF+15,x

	lda <_zp_sa
	and #$40
	bne @flip_row
	lda <_zp_st
	sta OAM_BUF+1,x
	clc
	adc #1
	sta OAM_BUF+5,x
	adc #1
	sta OAM_BUF+9,x
	adc #1
	sta OAM_BUF+13,x
	jmp @adv_x
@flip_row:
	lda <_zp_st
	sta OAM_BUF+13,x
	clc
	adc #1
	sta OAM_BUF+9,x
	adc #1
	sta OAM_BUF+5,x
	adc #1
	sta OAM_BUF+1,x
@adv_x:
	txa
	clc
	adc #16
	tax
@next_row:
	lda <_zp_sy
	clc
	adc #8
	sta <_zp_sy
	lda <_zp_st
	clc
	adc #4
	sta <_zp_st
	dec <_zp_i
	beq @done_boss
	jmp @row_loop
@done_boss:
	stx <_spr_idx
	rts

; AdvState ($7C00) enemy/projectile field addresses (pinned by tools/check_adv_offsets.py)
ADV_EN_TYPE	= $7C00 + 36
ADV_EN_X	= $7C00 + 46
ADV_EN_Y	= $7C00 + 66
ADV_EN_VX	= $7C00 + 86
ADV_EN_VY	= $7C00 + 96
ADV_EN_HP	= $7C00 + 106
ADV_EN_TMR	= $7C00 + 116

; 16-way Yuki-Onna ice shard tile & OAM attribute LUTs (Pal 1: Cobalt/White)
yuki_shard_tile_b2:
	.byte $EB, $EC, $EC, $EC, $ED, $EC, $EC, $EC
	.byte $EB, $EC, $EC, $EC, $ED, $EC, $EC, $EC
yuki_shard_attr_b2:
	.byte $01, $01, $01, $01, $01, $41, $41, $41
	.byte $41, $C1, $C1, $C1, $81, $81, $81, $81

; void __fastcall__ fast_boss_proj_oam(unsigned char boss_type);
; BANK2: emits OAM for Yuki-Onna (8), Tsuchigumo (9), or Oni (10) projectiles
; stored in adv.en_* (12.4 fixed-point coords), rotating slot order each frame.
_fast_boss_proj_oam:
	sta <_zp_i          ; boss_type (8=Yuki, 9=Tsuchi, 10=Oni)
	lda _frame_cnt
	and #$0F
	cmp #10
	bcc @rot_ok
	sbc #10
@rot_ok:
	sta <TEMP+1         ; current slot (0..9)
	lda #10
	sta <TEMP+0         ; remaining slots
	ldx <_spr_idx
@oam_loop:
	cpx #220
	bcc @oam_room
	jmp @oam_done
@oam_room:
	ldy <TEMP+1
	lda ADV_EN_TYPE,y
	bne @oam_active
	jmp @oam_next
@oam_active:
	sta <_zp_tmp        ; t
	tya
	asl a
	tay                 ; Y = slot * 2
	; sx = en_x >> 4
	lda ADV_EN_X+1,y
	asl a
	asl a
	asl a
	asl a
	sta <TEMP+2
	lda ADV_EN_X,y
	lsr a
	lsr a
	lsr a
	lsr a
	ora <TEMP+2
	sta <TEMP+2         ; sx
	; sy = en_y >> 4
	lda ADV_EN_Y+1,y
	asl a
	asl a
	asl a
	asl a
	sta <TEMP+3
	lda ADV_EN_Y,y
	lsr a
	lsr a
	lsr a
	lsr a
	ora <TEMP+3
	sta <TEMP+3         ; sy

	lda <_zp_i          ; boss_type
	cmp #8              ; BOSS_YUKIONNA (hot path)
	bne @oam_not_yuki
	ldy <_zp_tmp
	dey
	tya
	and #$0F
	tay
	lda <TEMP+3
	sta OAM_BUF+0,x
	lda yuki_shard_tile_b2,y
	sta OAM_BUF+1,x
	lda yuki_shard_attr_b2,y
	sta OAM_BUF+2,x
	lda <TEMP+2
	sta OAM_BUF+3,x
	inx
	inx
	inx
	inx
	jmp @oam_next

@oam_not_yuki:
	cmp #10             ; BOSS_ONI
	bne @oam_tsuchi
	lda <_zp_tmp
	cmp #1              ; 16x16 Oni Club Smash Wave
	bne @oam_oni_rock
	cpx #208
	bcs @oam_next
	stx <_spr_idx
	lda <TEMP+2
	sta <_zp_sx
	lda <TEMP+3
	sta <_zp_sy
	ldy <TEMP+1
	lda ADV_EN_HP,y
	cmp #3
	bcc @wave_fok
	lda #0
@wave_fok:
	asl a
	asl a
	clc
	adc #$EE            ; SPR_ONI_WAVE0
	sta <_zp_st
	lda ADV_EN_VX,y
	beq @wave_noflip
	bmi @wave_noflip
	lda #$43            ; 3 | OAM_FLIP_H
	bne @wave_emit
@wave_noflip:
	lda #$03
@wave_emit:
	sta <_zp_sa
	jsr _fast_archer_oam
	ldx <_spr_idx
	jmp @oam_next

@oam_oni_rock:
	lda #$FA            ; SPR_ONI_ROCK
	sta OAM_BUF+1,x
	lda #$03            ; pal 3
	bne @oam_spin

@oam_tsuchi:
	lda #$A0            ; SPR_SPIDER_WEB
	sta OAM_BUF+1,x
	lda #$01            ; pal 1
@oam_spin:
	sta <_zp_sa
	lda _frame_cnt
	clc
	adc <TEMP+1
	tay
	and #$04
	beq @spin_v
	lda <_zp_sa
	ora #$40
	sta <_zp_sa
@spin_v:
	tya
	and #$08
	beq @spin_emit
	lda <_zp_sa
	ora #$80
	sta <_zp_sa
@spin_emit:
	lda <TEMP+3
	sta OAM_BUF+0,x
	lda <_zp_sa
	sta OAM_BUF+2,x
	lda <TEMP+2
	sta OAM_BUF+3,x
	inx
	inx
	inx
	inx

@oam_next:
	inc <TEMP+1
	lda <TEMP+1
	cmp #10
	bcc @oam_dec
	lda #0
	sta <TEMP+1
@oam_dec:
	dec <TEMP+0
	beq @oam_done
	jmp @oam_loop
@oam_done:
	stx <_spr_idx
	rts

.segment "BANK5"
; unsigned char __fastcall__ fast_boss_proj_step(unsigned char mode);
; BANK5: steps all 10 custom boss projectiles (12.4 fixed point in adv.en_*),
; applies bounds/timer expiry, and checks player hitboxes.
; Returns bits 0..6 = count of 8x8 projectile hits (killed on hit),
; bit 7 = Oni 16x16 ground shockwave hit (persists, uncatchable).
_fast_boss_proj_step:
	cmp #2
	bne @not_m2
	lda #$80
	bne @st_m
@not_m2:
	lda #0
@st_m:
	sta <_zp_i          ; bit 7 set iff mode == 2 (Oni)
	lda #0
	sta <_zp_st         ; hit result bitmask/count
	sta <_zp_sa         ; can_hit = 0
	lda _p_alive
	beq @no_hit
	lda _p_px
	cmp #248
	bcs @no_hit
	lda _p_py
	cmp #232
	bcs @no_hit
	lda _p_dash
	cmp #3
	bcc @can_hit
	lda _p_catch
	beq @no_hit
@can_hit:
	lda #1
	sta <_zp_sa         ; can_hit = 1
	lda _p_px
	sec
	sbc #4
	sta <_zp_sx         ; px - 4
	lda _p_py
	sec
	sbc #4
	sta <_zp_sy         ; py - 4
@no_hit:
	ldx #9
	ldy #18
@step_loop:
	lda ADV_EN_TYPE,x
	bne @step_act
	jmp @step_next
@step_act:
	; nx = en_x + (signed char)en_vx
	lda ADV_EN_VX,x
	bpl @vx_pos
	clc
	adc ADV_EN_X,y
	sta ADV_EN_X,y
	lda ADV_EN_X+1,y
	adc #$FF
	jmp @chk_x
@vx_pos:
	clc
	adc ADV_EN_X,y
	sta ADV_EN_X,y
	lda ADV_EN_X+1,y
	adc #$00
@chk_x:
	sta ADV_EN_X+1,y
	; 0 <= nx < (244 << 4) = $0F40
	cmp #$0F
	bcc @x_ok
	bne @step_kill
	lda ADV_EN_X,y
	cmp #$40
	bcs @step_kill
@x_ok:
	; ny = en_y + (signed char)en_vy
	lda ADV_EN_VY,x
	bpl @vy_pos
	clc
	adc ADV_EN_Y,y
	sta ADV_EN_Y,y
	lda ADV_EN_Y+1,y
	adc #$FF
	jmp @chk_y
@vy_pos:
	clc
	adc ADV_EN_Y,y
	sta ADV_EN_Y,y
	lda ADV_EN_Y+1,y
	adc #$00
@chk_y:
	sta ADV_EN_Y+1,y
	; (12 << 4) = $00C0 <= ny < (232 << 4) = $0E80
	beq @chk_ylo
	cmp #$0E
	bcc @y_ok
	bne @step_kill
	lda ADV_EN_Y,y
	bmi @step_kill
	bpl @y_ok
@chk_ylo:
	lda ADV_EN_Y,y
	cmp #$C0
	bcc @step_kill
@y_ok:
	dec ADV_EN_TMR,x
	bne @chk_hit
@step_kill:
	lda #0
	sta ADV_EN_TYPE,x
	jmp @step_next

@chk_hit:
	lda <_zp_sa         ; can_hit
	bne @do_hit
	jmp @step_next
@do_hit:
	; Compute sx = en_x >> 4
	lda ADV_EN_X+1,y
	asl a
	asl a
	asl a
	asl a
	sta <_zp_tmp
	lda ADV_EN_X,y
	lsr a
	lsr a
	lsr a
	lsr a
	ora <_zp_tmp        ; A = sx
	; Oni 16x16 wave check only when mode == 2 (bit 7 of _zp_i) && en_type == 1
	bit <_zp_i
	bpl @hit8
	sta <TEMP+0         ; save sx
	lda ADV_EN_TYPE,x
	cmp #1
	bne @hit8_reload
	; Oni 16x16 wave hitbox:
	; p_px + 12 >= sx + 2 (sx <= p_px + 10) && p_px <= sx + 14
	lda <TEMP+0
	clc
	adc #14
	bcs @ow_x2
	cmp _p_px
	bcc @step_next
@ow_x2:
	lda _p_px
	clc
	adc #10
	bcs @ow_y
	cmp <TEMP+0
	bcc @step_next
@ow_y:
	; Compute sy = en_y >> 4
	lda ADV_EN_Y+1,y
	asl a
	asl a
	asl a
	asl a
	sta <_zp_tmp
	lda ADV_EN_Y,y
	lsr a
	lsr a
	lsr a
	lsr a
	ora <_zp_tmp        ; A = sy
	sta <TEMP+1
	; p_py + 14 >= sy + 4 (p_py + 10 >= sy) && p_py <= sy + 15
	clc
	adc #15
	cmp _p_py
	bcc @step_next
	lda _p_py
	clc
	adc #10
	cmp <TEMP+1
	bcc @step_next
	lda <_zp_st
	ora #$80
	sta <_zp_st
	jmp @step_next

@hit8_reload:
	lda <TEMP+0         ; A = sx
@hit8:
	sec
	sbc <_zp_sx         ; sx - (p_px - 4) == sx + 4 - p_px
	cmp #13             ; <= PLR_W (12)
	bcs @step_next
	; X overlapped: now compute sy = en_y >> 4
	lda ADV_EN_Y+1,y
	asl a
	asl a
	asl a
	asl a
	sta <_zp_tmp
	lda ADV_EN_Y,y
	lsr a
	lsr a
	lsr a
	lsr a
	ora <_zp_tmp        ; A = sy
	sec
	sbc <_zp_sy         ; sy - (p_py - 4) == sy + 4 - p_py
	cmp #15             ; <= PLR_H (14)
	bcs @step_next
	; Hit! Kill projectile and increment hit counter
	lda #0
	sta ADV_EN_TYPE,x
	inc <_zp_st
@step_next:
	dey
	dey
	dex
	bmi @step_done
	jmp @step_loop
@step_done:
	lda <_zp_st
	ldx #0
	rts

.segment "CHARS"
	.incbin "assets/tiles.chr"

; Hardware-safe MMC1 reset stubs in switchable banks 0..2 ($BFF0..$BFFF -> $FFF0..$FFFF)
.macro MMC1_STUB
	sei
	lda #$80
	sta $8000
	jmp start
	.byte 0
	.word nmi
	.word $fff0
	.word irq
.endmacro

.segment "STUB0"
	MMC1_STUB
.segment "STUB1"
	MMC1_STUB
.segment "STUB2"
	MMC1_STUB
.segment "STUB3"
	MMC1_STUB
.segment "STUB4"
	MMC1_STUB
.segment "STUB5"
	MMC1_STUB
.segment "STUB6"
	MMC1_STUB
.segment "STUB7"
	MMC1_STUB
.segment "STUB8"
	MMC1_STUB
.segment "STUB9"
	MMC1_STUB
.segment "STUB10"
	MMC1_STUB
.segment "STUB11"
	MMC1_STUB
.segment "STUB12"
	MMC1_STUB
.segment "STUB13"
	MMC1_STUB
.segment "STUB14"
	MMC1_STUB

.segment "VECTORS"

	.word nmi	;$fffa vblank nmi
	.word start	;$fffc reset
	.word irq	;$fffe irq / brk
