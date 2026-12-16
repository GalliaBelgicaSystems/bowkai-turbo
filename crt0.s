; Startup code for cc65 and Shiru's NES library (BOWKAI)
; based on code by Groepaz/Hitmen <groepaz@gmx.net>, Ullrich von Bassewitz <uz@cc65.org>

	USE_NESLIB_EXTRAS = 1

	.export _exit,__STARTUP__:absolute=1
	.export _mmc1_set_bank,_mmc1_set_chr1,_mmc3_set_r2,_mmc3_set_r4,_bank_smoke_oam,_bank_tall_scroll,_bank_adv_actors,_bank_adv_hud,_bank_bot_update,_bank_adv_clouds,_bank_call_b11,_bank_call_b13,_fast_adv_boss48_oam_b11,_fast_adv_pcloud_oam_b11,_fast_adv_step_brk_b11,_fast_adv_draw_brk_b2,_fast_adv_pt_oam_b2,_fast_adv_en_oam_b2,_fast_adv_pup_oam_b2,_fast_flat_tile_b11,_fast_adv_put_cell_b11,_fast_adv_slope_probe_b11,_fast_adv_torii_behind_b11,_fast_adv_bomb_brk_b11,_adv_clouds_oam_b10,_adv_nj_fill_b10,_bg_find_floor_b10,_adv_slope_ladder_probe_b10,_fast_vfx,_arrow_vfx,_fast_burst_16_b3,_fast_burst_32_b3,_fast_spec_arrows_b3,_fast_puffs_oam_b3,_fast_oam_hide_b2,_fast_pup_banner_b2,_fast_archer_full_b2
	.export _OAM_BUF,_arena_map,_col_at_px,_fast_col,_fast_col_samey,_fast_col_arrow,_fast_spr,_fast_archer_oam,_fast_arrows_oam,_fast_particles_oam,_fast_step_particles,_fast_particle,_fast_move_4_4,_fast_move_x,_fast_move_y,_fast_plr_save,_fast_arrow_hit,_fast_arrow_pickup,_fast_dec_timers,_fast_arrow_load,_fast_arrow_save,_fast_arrow_clash,_fast_adv_col,_fast_adv_col_tall,_fast_adv_col_stream,_fast_adv_boss_oam,_fast_adv_copy_run,_fast_adv_col_run,_fast_boss_proj_oam,_fast_boss_proj_step,_adv_draw_hud_b1,_fast_adv_arrow_step,_fast_adv_arrow_en_hit,_fast_adv_sync_screen
	.exportzp _spr_idx,_zp_sx,_zp_sy,_zp_st,_zp_sa,_zp_px,_zp_py,_zp_subx,_zp_suby,_zp_vx,_zp_vy,_zp_tmp,_zp_i
	.exportzp _mmc1_bank,_adv_sp_idx,_adv_sp_x,_adv_sp_c,_nmi_cnt
	.import initlib,push0,popa,popax,_main,zerobss,copydata
	.import _p_alive,_p_invuln,_p_px,_p_py,_p_ammo,_p_dash,_p_catch,_p_drop,_p_dash_cd,_p_tap_tmr,_p_duck,_p_cloak,_p_portal_cd
	.import _p_draw,_p_facing,_p_aim,_p_ground,_p_wall,_p_vx,_p_anim,_p_shield,_p_wings,_winner_id,_adv_hero
	.import _a_state,_a_px,_a_py,_a_subx,_a_suby,_a_vx,_a_vy,_a_grace,_a_age,_a_kind,_a_owner,_a_dir,_a_bounce,_frame_cnt
	.import _pt_tmr,_pt_x,_pt_y,_pt_tile,_pt_pal
	.export _adv_tile_col_fast
	.import _adv_c_cols,_adv_c_lock,_adv_c_bcol,_adv_c_rows,_adv_custom_chr,_adv_rbounds
	.import _adv_ax,_adv_ay,_adv_pwx,_adv_pwy,_smoke_step_oam_b3,_tall_store_scroll_b5,_adv_step_enemies_boss_b5,_bot_update_all_b6,_adv_b11_dispatch,_adv_b13_dispatch,_puff_tmr,_puff_x,_puff_y,_puff_pal,_game_mode,_game_state,_br_active_cnt,_br_tmr,_br_x,_br_y
	.import _adv_pcloud_xl,_adv_pcloud_xh,_adv_pcloud_y,_adv_pcloud_kind
	.import _brk_xl,_brk_xh,_brk_yl,_brk_yh,_brk_vy,_brk_active
	.import _p_vy,_p_subx,_p_suby,_pad_trig,_vram_buf,_adv_brk_bx,_adv_brk_by,_shake_tmr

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
    ; Initialize MMC3 (Mapper 4): Vertical mirroring, disable IRQ, enable 8KB WRAM
    ldx #0
    stx $a000           ; Vertical mirroring
    stx $e000           ; Disable MMC3 scanline IRQ
    stx $8000           ; CHR0 R0 = 0
    stx $8001
    inx
    stx $8000           ; CHR0 R1 = 2
    inx
    stx $8001
    lda #$80
    sta $a001           ; Enable 8KB WRAM at $6000-$7FFF (writable)
    ; CHR1 bank 1 -> R2=4..R5=7 (PT1 default sprites $1000-$1FFF)
    lda #1
    jsr _mmc1_set_chr1
    ; PRG bank 0 -> R6=0, R7=1 ($8000-$BFFF)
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
; Switch 16KB PRG bank at $8000-$BFFF via MMC3 R6/R7 (A = 16KB bank 0..14)
; Keeps a shadow in zero page so wrappers can save/restore without a `back` arg.
_mmc1_set_bank:
	sta <_mmc1_bank
	asl a
	ldx #6
	stx $8000
	sta $8001
	inx
	stx $8000
	ora #1
	sta $8001
	rts

; Switch 4KB CHR1 bank at $1000-$1FFF via MMC3 R2..R5 (A = 4KB bank 0..63)
_mmc1_set_chr1:
	asl a
	asl a
	ldx #2
@c1_lp:
	stx $8000
	sta $8001
	clc
	adc #1
	inx
	cpx #6
	bne @c1_lp
	rts

; Switch 1KB CHR1 slot R2 ($1000-$13FF = hero) or R4 ($1800-$1BFF = boss pose)
_mmc3_set_r2:
	ldx #2
	.byte $2c		; BIT abs skips next 2 bytes (ldx #4)
_mmc3_set_r4:
	ldx #4
	stx $8000
	sta $8001
	rts

_bank_smoke_oam:
	lda <_mmc1_bank
	pha
	lda #3
	jsr _mmc1_set_bank
	jsr _smoke_entry_b3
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

_bank_call_b11:
	tay
	lda <_mmc1_bank
	pha
	lda #11
	jsr _mmc1_set_bank
	tya
	jsr _adv_b11_dispatch
	jmp _bank_tramp_ret

_bank_call_b13:
	tay
	lda <_mmc1_bank
	pha
	lda #13
	jsr _mmc1_set_bank
	tya
	jsr _adv_b13_dispatch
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

; void __fastcall__ arrow_vfx(unsigned char kind); (A=kind, uses zp_px/zp_py)
_arrow_vfx:
	sta <_zp_st
	lda <_zp_px
	sta <_zp_sx
	lda <_zp_py
	sta <_zp_sy
	lda #12
	ldx <_zp_st
	cpx #$20           ; VFX_BOLT = 15 frames
	bne :+
	lda #15
:	sta <_zp_sa
; void __fastcall__ fast_vfx(void);  (inputs: _zp_sx=x, _zp_sy=y, _zp_st=kind, _zp_sa=dur)
_fast_vfx:
	ldx #3
@fv_lp:
	lda _puff_tmr,x
	beq @fv_set
	dex
	bne @fv_lp
	lda _puff_pal
	and #$F0
	bne @fv_set
	ldx #3
@fv_set:
	lda <_zp_sx
	cmp #16
	bcs :+
	lda #16
:	cmp #240
	bcc :+
	lda #240
:	sta _puff_x,x
	lda <_zp_sy
	cmp #24
	bcs :+
	lda #24
:	cmp #212
	bcc :+
	lda #212
:	sta _puff_y,x
	lda <_zp_st
	sta _puff_pal,x
	lda <_zp_sa
	sta _puff_tmr,x
	rts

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

; void __fastcall__ fast_move_x(void); / fast_move_4_4(void); / fast_move_y(void);
; Advances (_zp_px,_zp_subx) and (_zp_py,_zp_suby) by signed (_zp_vx,_zp_vy) in 4.4 fixed point,
; wrapping _zp_py in [24, 232). Constant-time O(1) nibble arithmetic (no subtract loops).
_fast_move_x:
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
	rts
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
	rts

_fast_move_4_4:
	jsr _fast_move_x
_fast_move_y:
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
@8:	lda _p_px,x
	sta <_zp_px
	lda _p_py,x
	sta <_zp_py
	lda _p_subx,x
	sta <_zp_subx
	lda _p_suby,x
	sta <_zp_suby
	lda _p_vx,x
	sta <_zp_vx
	lda _p_vy,x
	sta <_zp_vy
	rts

_fast_plr_save:
	ldx <_zp_i
	lda <_zp_px
	sta _p_px,x
	lda <_zp_py
	sta _p_py,x
	lda <_zp_subx
	sta _p_subx,x
	lda <_zp_suby
	sta _p_suby,x
	lda <_zp_vx
	sta _p_vx,x
	lda <_zp_vy
	sta _p_vy,x
	rts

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
	; Burrowing Drill Arrow (kind==4 && bounce==2): skip gravity & halve speed while in wall!
	ldy _a_kind,x
	cpy #4             ; ARR_DRILL
	bne @not_burrow
	ldy _a_bounce,x
	cpy #2
	bne @not_burrow
	lda <_zp_vx
	cmp #$80           ; sign bit -> C (arithmetic >> 1)
	ror a
	sta <_zp_vx
	lda <_zp_vy
	cmp #$80
	ror a
	sta <_zp_vy
	jmp _fast_move_4_4
@not_burrow:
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
	lda #0
	sta <_zp_tmp       ; non-zero if any flying special arrow needs PRG3 renderer
	ldx <_spr_idx
	ldy #7
@ao_loop:
	lda _a_state,y
	beq @ao_next
	cmp #1             ; ARROW_FLYING
	bne @ao_stuck
	lda _a_kind,y
	beq @ao_norm
	inc <_zp_tmp
	bne @ao_next
@ao_stuck:
	lda _a_kind,y
	cmp #1             ; ARR_BOMB ticking on wall -> PRG3 sizzling bomb!
	bne :+
	inc <_zp_tmp
	bne @ao_next
:	tya
	eor _frame_cnt
	and #31
	bne @ao_norm
	lda #$23           ; SPR_GLINT
	sta <_zp_st
	lda _a_owner,y
	jmp @ao_emit
@ao_norm:
	lda _a_owner,y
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
	bcc @s64
	cmp #97
	bcc @s96
	lda #128
	bne @add_step
@s96:
	lda #96
	bne @add_step
@s64:
	lda #64
@add_step:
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
adv_t_solid:
	lda #4
	ldx #0
	rts
_fast_adv_col_tall:
	cpx #8
	bcs adv_t_solid
	stx <_zp_tmp
	lsr <_zp_tmp
	ror a
	lsr <_zp_tmp
	ror a
	lsr <_zp_tmp
	ror a
	cmp _adv_c_cols
	bcs adv_t_solid
	ldx _adv_c_lock
	beq @chk_y
	cmp _adv_c_bcol
	bcc adv_t_solid
@chk_y:
	tay
	lda <_zp_sy
	sec
	sbc #24
	sta <_zp_tmp
	lda <_zp_st
	sbc #0
	bcc adv_c_empty
	cmp #8
	bcs adv_c_empty
	lsr a
	ror <_zp_tmp
	lsr a
	ror <_zp_tmp
	lsr a
	ror <_zp_tmp
	lda <_zp_tmp
	cmp _adv_c_rows
	bcs adv_c_empty
	ldx _adv_c_cols
	cpx #65
	bcc @stride64
	cpx #97
	bcs @stride128
	; stride 96: row*96 = (row*3)*32 (row <= 67 -> row*3 <= 201 fits in 8 bits)
	sta <_zp_tmp
	asl a
	clc
	adc <_zp_tmp
	lsr a
	ror <PTR
	lsr a
	ror <PTR
	lsr a
	ror <PTR
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda <PTR
	and #$E0
	jmp @do_read
@stride64:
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
_adv_tile_col_fast:
	beq adv_c_ret_a
	cmp #$60
	bcs adv_c_hi
	cmp #$20
	bcs adv_c_empty
	cmp #$10
	bcc adv_c_lo
	and #$0F
	tax
	lda adv_col_lut,x
adv_c_ret_a:
	ldx #0
	rts
adv_c_solid:
	lda #4
	bne adv_c_ret_a
adv_c_empty:
	lda #0
	beq adv_c_ret_a
adv_c_spike:
	lda #3
	bne adv_c_ret_a
adv_c_lo:
	cmp #$0B
	bcc adv_c_empty
	cmp #$0D
	bcc adv_c_spike
	cmp #$0F
	bcc adv_c_solid
	bcs adv_c_empty
adv_c_hi:
	tax
	lda _adv_custom_chr
	beq adv_c_celeste
	cpx _adv_rbounds+0
	bcc adv_c_solid
	cpx _adv_rbounds+1
	bcc adv_c_oneway
	cpx _adv_rbounds+2
	bcs adv_c_empty
	lda #3
	bne adv_c_ret_a
adv_c_celeste:
	cpx #$8C
	beq adv_c_solid
	cpx #$8D
	beq adv_c_solid
	cpx #$8F
	beq adv_c_solid
	bne adv_c_empty
adv_c_oneway:
	lda #2
	bne adv_c_ret_a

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
	jmp _adv_tile_col_fast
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
	sta <_zp_i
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
	; Check if burrowing Drill Arrow (kind==4 && bounce==2): skip gravity & halve speed in wall!
	lda #0
	sta <TEMP+1
	lda _a_kind,x
	cmp #4             ; ARR_DRILL
	bne @adv_chk_grav
	lda _a_bounce,x
	cmp #2
	bne @adv_chk_grav
	inc <TEMP+1        ; burrowing flag = 1
	bne @no_grav
@adv_chk_grav:
	; Gravity: kind != ARR_BOLT(2) && kind != ARR_LASER(3) && age > 12 -> if (vy < 60) vy += 2
	lda _a_age,x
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
	; 16-bit 4.4 X step (halved while burrowing)
	lda _a_vx,x
	ldx <TEMP+1
	beq :+
	cmp #$80
	ror a
:	ldx <_zp_i
	ora #0              ; restore N flag from A after ldx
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
	; 16-bit 4.4 Y step (halved while burrowing)
	lda _a_vy,x
	ldx <TEMP+1
	beq :+
	cmp #$80
	ror a
:	ldx <_zp_i
	ora #0              ; restore N flag from A after ldx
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

; void __fastcall__ fast_oam_hide_b2(unsigned char prev_spr);
_fast_oam_hide_b2:
	sta <TEMP
	ldx <_spr_idx
	cpx <TEMP
	bcs @oh_done
	lda #$FF
@oh_lp:
	sta OAM_BUF,x
	inx
	inx
	inx
	inx
	cpx <TEMP
	bcc @oh_lp
@oh_done:
	rts

; void fast_adv_draw_brk_b2(void);
; Emits up to 8 spinning 8x8 breakable brick debris chunks directly into OAM_BUF (~250 cyc).
_fast_adv_draw_brk_b2:
	lda _frame_cnt
	lsr a
	lsr a
	sta <TEMP+0		; rot_base = frame_cnt >> 2
	ldx <_spr_idx
	ldy #7
@db_lp:
	lda _brk_vy,y
	cmp #127
	beq @db_next
	cpx #248
	bcs @db_done
	sec
	lda _brk_xl,y
	sbc ADV_CAM_X
	sta <TEMP+1
	lda _brk_xh,y
	sbc ADV_CAM_X+1
	bne @db_next
	lda <TEMP+1
	cmp #248
	bcs @db_next
	sec
	lda _brk_yl,y
	sbc ADV_CAM_Y
	sta <TEMP+2
	lda _brk_yh,y
	sbc ADV_CAM_Y+1
	bne @db_next
	lda <TEMP+2
	cmp #232
	bcs @db_next
	sta OAM_BUF+0,x
	lda #$BF		; SPR_BRICK_CHUNK
	sta OAM_BUF+1,x
	tya
	clc
	adc <TEMP+0
	and #$03
	ror a
	ror a
	ror a
	and #$C0		; (((frame_cnt >> 2) + y) & 3) << 6
	sta OAM_BUF+2,x
	lda <TEMP+1
	sta OAM_BUF+3,x
	inx
	inx
	inx
	inx
@db_next:
	dey
	bpl @db_lp
@db_done:
	stx <_spr_idx
	rts

; ============================================================================
; BANK2: Fast Adventure clipped particles OAM emitter (~90 cycles vs ~450 in C)
; ============================================================================
_fast_adv_pt_oam_b2:
	ldx <_spr_idx
	ldy #5
@apt_lp:
	lda _pt_tmr,y
	beq @apt_next
	lda _pt_y,y
	cmp #232
	bcs @apt_next
	sta <TEMP+0
	lda _pt_x,y
	cmp #248
	bcs @apt_next
	cpx #252
	bcs @apt_done
	sta OAM_BUF+3,x
	lda <TEMP+0
	sta OAM_BUF+0,x
	lda _pt_tile,y
	sta OAM_BUF+1,x
	lda _pt_pal,y
	sta OAM_BUF+2,x
	inx
	inx
	inx
	inx
@apt_next:
	dey
	bpl @apt_lp
@apt_done:
	stx <_spr_idx
	rts

; ============================================================================
; BANK2: Fast Adventure enemies OAM emitter (~300 cycles vs ~1500 in C)
; ============================================================================
ADV_AP_TYPE = $7C00 + 206
ADV_AP_X    = $7C00 + 212
ADV_AP_Y    = $7C00 + 224

_fast_adv_en_oam_b2:
	lda _frame_cnt
	and #$0C
	sta <TEMP+0		; d_base (0, 4, 8, 12)
	ldy #0
@aen_lp:
	lda ADV_EN_TYPE,y
	bne @aen_has
@aen_j_next:
	jmp @aen_next
@aen_has:
	sta <TEMP+1		; et
	tya
	asl a
	tax			; x = i * 2
	; dx = en_x[i] - cam_x
	lda ADV_EN_X,x
	sec
	sbc ADV_CAM_X
	sta <TEMP+2		; dx_lo
	lda ADV_EN_X+1,x
	sbc ADV_CAM_X+1
	bne @aen_j_next
	lda <TEMP+2
	cmp #248
	bcs @aen_j_next
	; sy
	lda ADV_ROWS
	cmp #27
	bcc @aen_flaty
	lda ADV_EN_Y,x
	sec
	sbc ADV_CAM_Y
	sta <TEMP+3
	lda ADV_EN_Y+1,x
	sbc ADV_CAM_Y+1
	bne @aen_j_next
	lda <TEMP+3
	cmp #224
	bcs @aen_j_next
	jmp @aen_yok
@aen_flaty:
	lda ADV_EN_Y,x
@aen_yok:
	sta <TEMP+3		; sy
	; zp_sx = dx - 4; check < 240 && spr_idx < 240
	lda <TEMP+2
	sec
	sbc #4
	cmp #240
	bcs @aen_j_next
	sta <_zp_sx
	lda <_spr_idx
	cmp #240
	bcs @aen_j_next
	; zp_sy = sy - ((et == 2) ? 4 : 8)
	lda <TEMP+1
	cmp #2
	beq @aen_baty
	lda <TEMP+3
	sec
	sbc #8
	jmp @aen_syok
@aen_baty:
	lda <TEMP+3
	sec
	sbc #4
@aen_syok:
	sta <_zp_sy
	lda <TEMP+1
	cmp #3
	bcs @aen_sentry
	; Slime (1 -> $60) or Bat (2 -> $70)
	cmp #1
	beq @aen_slime
	lda #$70
	bne @aen_setst
@aen_slime:
	lda #$60
@aen_setst:
	clc
	adc <TEMP+0
	sta <_zp_st
	lda ADV_EN_VX,y
	bmi @aen_noflip
	lda #$40
	bne @aen_setsa
@aen_noflip:
	lda #0
@aen_setsa:
	sta <_zp_sa
	jsr _fast_archer_oam
	jmp @aen_next
@aen_sentry:
	cmp #4
	beq @aen_ninja
	lda ADV_EN_TMR,y
	cmp #24
	bcc @aen_sdraw
	lda #$C0
	bne @aen_sst
@aen_sdraw:
	lda #$C4
@aen_sst:
	sta <_zp_st
	; (adv.px > en_x[i]) ? $41 : $01
	lda ADV_EN_X,x
	cmp ADV_PX
	lda ADV_EN_X+1,x
	sbc ADV_PX+1
	bcc @aen_sflip
	lda #$01
	bne @aen_setsa
@aen_sflip:
	lda #$41
	bne @aen_setsa
@aen_ninja:
	; EN_NINJA (4): R4 Bank 179/182, 5 poses at $9E..$AE (facing right in CHR, Pal 0)
	lda ADV_EN_VY,y
	cmp #2
	bcs @aen_next		; off-screen turnaround pause: don't draw
	lda ADV_EN_TMR,y
	beq @aen_nrun
	cmp #17
	bcs @aen_nrun
	cmp #11
	bcs @aen_nwu
	cmp #5
	bcs @aen_nrel
	lda #$AE		; throw_follow
	bne @aen_nst
@aen_nwu:
	lda #$A6		; throw_windup
	bne @aen_nst
@aen_nrel:
	lda #$AA		; throw_release
	bne @aen_nst
@aen_nrun:
	lda _frame_cnt
	and #$08
	beq @aen_nr1
	lda #$A2		; run_2
	bne @aen_nst
@aen_nr1:
	lda #$9E		; run_1
@aen_nst:
	sta <_zp_st
	lda ADV_EN_VX,y
	bmi @aen_nflip
	lda #$00		; running right: unflipped Pal 0
	beq @aen_setsa
@aen_nflip:
	lda #$40		; running left: H-flipped Pal 0
	bne @aen_setsa
@aen_next:
	iny
	cpy #10
	beq @aen_ret
	jmp @aen_lp
@aen_ret:
	rts

; ============================================================================
; BANK2: Fast Adventure pickups OAM emitter (~180 cycles vs ~750 in C)
; ============================================================================
_adv_pup_tiles_b2:
	.byte $00, $35, $36, $37, $3B, $3E, $3F, $40, $41, $47
_adv_pup_pals_b2:
	.byte $00, $01, $00, $00, $03, $01, $03, $02, $01, $00

_fast_adv_pup_oam_b2:
	lda _frame_cnt
	and #$08
	beq @ap_bob0
	lda #1
@ap_bob0:
	sta <TEMP+0		; d_d (0 or 1)
	ldy #0
@ap_lp:
	lda ADV_AP_TYPE,y
	beq @ap_next
	cmp #10
	bcs @ap_next
	sta <TEMP+1		; pt
	tya
	asl a
	tax			; x = i * 2
	lda ADV_AP_X,x
	sec
	sbc ADV_CAM_X
	sta <TEMP+2		; dx_lo
	lda ADV_AP_X+1,x
	sbc ADV_CAM_X+1
	bne @ap_next
	lda <TEMP+2
	cmp #248
	bcs @ap_next
	lda ADV_ROWS
	cmp #27
	bcc @ap_flaty
	lda ADV_AP_Y,x
	sec
	sbc ADV_CAM_Y
	sta <TEMP+3
	lda ADV_AP_Y+1,x
	sbc ADV_CAM_Y+1
	bne @ap_next
	lda <TEMP+3
	cmp #224
	bcs @ap_next
	jmp @ap_yok
@ap_flaty:
	lda ADV_AP_Y,x
@ap_yok:
	sec
	sbc <TEMP+0		; - d_d
	sta <TEMP+3
	ldx <_spr_idx
	cpx #252
	bcs @ap_ret
	sta OAM_BUF+0,x
	lda <TEMP+2
	sta OAM_BUF+3,x
	sty <TEMP+4
	ldy <TEMP+1
	lda _adv_pup_tiles_b2,y
	sta OAM_BUF+1,x
	lda _adv_pup_pals_b2,y
	sta OAM_BUF+2,x
	ldy <TEMP+4
	inx
	inx
	inx
	inx
	stx <_spr_idx
@ap_next:
	iny
	cpy #6
	bne @ap_lp
@ap_ret:
	rts

; void __fastcall__ fast_pup_banner_b2(void); (zp_sx=x, zp_sy=y, zp_st=base, zp_sa=attr)
; Emits 6 consecutive 8x8 tiles horizontally into OAM_BUF (~130 cyc vs ~450 in C).
_fast_pup_banner_b2:
	ldx <_spr_idx
	cpx #228
	bcs @pb_done
	ldy #6
@pb_lp:
	lda <_zp_sy
	sta OAM_BUF+0,x
	lda <_zp_st
	sta OAM_BUF+1,x
	inc <_zp_st
	lda <_zp_sa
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
	dey
	bne @pb_lp
	stx <_spr_idx
@pb_done:
	rts

aim_ox_b2:   .byte 15, 12, 2, 248, 245, 248, 2, 12
aim_oy_b2:   .byte  3, 249, 246, 249, 3, 13, 16, 13
aim_tile_b2: .byte $29, $2B, $2A, $2B, $29, $2B, $2A, $2B
aim_flip_b2: .byte $00, $00, $00, $40, $40, $C0, $80, $80
hero_pal_b2: .byte 0, 0, 1, 3
tele_win_b2: .byte $2C, $00, $04, $08

; void __fastcall__ fast_archer_full_b2(void);
; Full 16x16 archer + catch + aim + shield/wings + crown OAM emitter for player _zp_i.
; Replaces C draw_archer_oam_b2 (~120 cyc/player vs ~420 in C -> ~1200 cyc saved/frame in 4P).
_fast_archer_full_b2:
	ldy <_zp_i
	lda _p_px,y
	sta <_zp_px
	sec
	sbc #2             ; PLR_OX
	sta <_zp_sx
	sta <TEMP+0
	lda _p_py,y
	sta <_zp_py
	sec
	sbc #3             ; PLR_OY + 1
	sta <_zp_sy
	sta <TEMP+1
	lda _p_draw,y
	sta <_zp_vx
	lda _p_alive,y
	sta <_zp_vy
	bne @af_alive
	lda _game_state
	cmp #1             ; STATE_TITLE
	beq :+
	rts
:	lda #$18           ; SPR_DEAD
	jmp @af_pose

@af_alive:
	lda _p_invuln,y
	beq @af_noinv
	lda _frame_cnt
	and #2
	beq @af_noinv
	rts
@af_noinv:
	lda _p_cloak,y
	beq @af_noclk
	lda <_zp_vx
	bne @af_noclk
	lda _frame_cnt
	eor <_zp_i
	and #7
	beq @af_noclk
	rts
@af_noclk:
	lda _game_mode
	cmp #3             ; MODE_ADVENTURE
	bne @af_not_adv
	lda $7C00+15       ; adv.clear
	beq @af_adv_inv
	cmp #2
	bne @af_win
	lda _puff_tmr
	cmp #25
	bcc @af_tele_hide
	ldx _adv_hero
	lda tele_win_b2,x  ; Bank 20 SPR_WIN per hero ($2C=Bowkai, $00=Samurai, $04=Ninja, $08=Ashigaru)
	jmp @af_pose
@af_tele_hide:
	rts
@af_adv_inv:
	lda _p_invuln,y
	cmp #56
	bcc @af_std
	lda #$14           ; SPR_WALL (hurt pose)
	bne @af_pose

@af_not_adv:
	lda _game_state
	cmp #6             ; STATE_MATCH_END
	bne @af_std
	lda _game_mode
	cmp #1             ; MODE_TEAMS
	tya
	bne :+
	and #1
:	cmp _winner_id
	bne @af_std
@af_win:
	lda #$2C           ; SPR_WIN
	bne @af_pose

@af_std:
	lda <_zp_vx        ; p_draw[y]
	beq @af_nodraw
	lda _p_aim,y
	cmp #1
	beq @af_dup
	cmp #2
	beq @af_dup
	cmp #3
	beq @af_dup
	lda #$10           ; SPR_DRAW
	bne @af_pose
@af_dup:
	lda #$24           ; SPR_DRAW_UP
	bne @af_pose
@af_nodraw:
	lda _p_duck,y
	beq @af_noduck
	lda #$1C           ; SPR_DUCK
	bne @af_pose
@af_noduck:
	lda _p_ground,y
	bne @af_gnd
	lda _p_wall,y
	beq @af_jmp
	lda #$14           ; SPR_WALL
	bne @af_pose
@af_jmp:
	lda #$0C           ; SPR_JUMP
	bne @af_pose
@af_gnd:
	lda _p_vx,y
	beq @af_idle
	lda _p_anim,y
	and #8
	beq @af_r2
	lda #$04           ; SPR_RUN1
	bne @af_pose
@af_r2:
	lda #$08           ; SPR_RUN2
	bne @af_pose
@af_idle:
	lda #$00           ; SPR_IDLE

@af_pose:
	sta <_zp_st
	sta <TEMP+2
	tya
	bne @af_pal_ok
	ldx _game_mode
	cpx #3             ; MODE_ADVENTURE (3) or MODE_RANGE (4)
	bcc @af_pal_ok
	ldx _adv_hero
	lda hero_pal_b2,x
@af_pal_ok:
	ldx _p_facing,y
	beq :+
	ora #$40
:	sta <_zp_sa
	lda <_spr_idx
	cmp #237
	bcc :+
	rts
:
	jsr _fast_archer_oam

	lda <_zp_vy        ; p_alive[y]
	bne @af_extras
	rts

@af_extras:
	lda _p_catch,y
	beq @af_nocatch
	and #4
	beq :+
	lda #$30           ; SPR_CATCH1
	bne @af_cgo
:	lda #$31           ; SPR_CATCH2
@af_cgo:
	sta <_zp_st
	lda <TEMP+0
	clc
	adc #4
	sta <_zp_sx
	lda <TEMP+1
	clc
	adc #3
	sta <_zp_sy
	sty <_zp_sa
	jsr @af_spr

@af_nocatch:
	lda _p_ammo,y
	beq @af_noammo
	ldx _p_aim,y
	lda <_zp_px
	clc
	adc aim_ox_b2,x
	sta <_zp_sx
	lda <_zp_py
	clc
	adc aim_oy_b2,x
	sta <_zp_sy
	lda <_zp_vx        ; p_draw[y]
	beq @af_aimdot
	lda aim_tile_b2,x
	sta <_zp_st
	tya
	ora aim_flip_b2,x
	sta <_zp_sa
	bne @af_aimgo
	beq @af_aimgo
@af_aimdot:
	lda #$28           ; SPR_AIM_DOT
	sta <_zp_st
	sty <_zp_sa
@af_aimgo:
	jsr @af_spr

@af_noammo:
	lda _p_shield,y
	ora _p_wings,y
	beq @af_nosw
	lda <TEMP+0
	clc
	adc #10
	sta <_zp_sx
	lda <TEMP+1
	clc
	adc #2
	sta <_zp_sy
	lda _p_shield,y
	beq @af_wings
	lda _p_wings,y
	beq @af_shld
	lda _frame_cnt
	and #4
	beq @af_wings
@af_shld:
	lda #$35           ; SPR_PUP_SHIELD
	sta <_zp_st
	lda #1
	bne @af_swgo
@af_wings:
	lda #$36           ; SPR_PUP_WINGS
	sta <_zp_st
	lda #2
@af_swgo:
	sta <_zp_sa
	jsr @af_spr

@af_nosw:
	lda <TEMP+2
	cmp #$2C           ; SPR_WIN
	bne @af_ret
	lda _game_state
	cmp #6             ; STATE_MATCH_END
	bne @af_ret
	lda _game_mode
	cmp #3             ; MODE_ADVENTURE
	beq @af_ret
	lda <TEMP+0
	clc
	adc #4
	sta <_zp_sx
	lda <TEMP+1
	sec
	sbc #9
	sta <_zp_sy
	lda #$3A           ; SPR_CROWN
	sta <_zp_st
	lda #3
	sta <_zp_sa
	jmp @af_spr
@af_spr:
	lda <_spr_idx
	cmp #252
	bcs @af_ret
	jmp _fast_spr
@af_ret:
	rts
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
	lda #$FA            ; SPR_SPIDER_WEB (CHR1 bank 3 R5, safe from R4 48x48 poses)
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

; ============================================================================
; BANK3 fast OAM helpers for special arrows + 4-way mirrored 16x16/32x32 bursts
; ============================================================================
.segment "BANK3"

; Fast ASM entry for bank_smoke_oam: handles hot Arcade STATE_PLAY with zero C overhead
_smoke_entry_b3:
	lda _game_state
	cmp #4             ; STATE_PLAY
	bne @se_c
	lda _game_mode
	cmp #3             ; MODE_ADVENTURE (3) or MODE_RANGE (4)
	bcs @se_c
	lda <_zp_tmp
	beq :+
	jsr _fast_spec_arrows_b3
:	jmp _fast_puffs_oam_b3
@se_c:
	jmp _smoke_step_oam_b3

; void __fastcall__ fast_burst_16_b3(void); (zp_sx=cx, zp_sy=cy, zp_st=tile, zp_sa=pal)
_fast_burst_16_b3:
	ldx <_spr_idx
	cpx #240
	bcs @fb16_done
	lda <_zp_sy
	sec
	sbc #8
	sta OAM_BUF+0,x
	sta OAM_BUF+4,x
	lda <_zp_sy
	sta OAM_BUF+8,x
	sta OAM_BUF+12,x
	lda <_zp_st
	sta OAM_BUF+1,x
	sta OAM_BUF+5,x
	sta OAM_BUF+9,x
	sta OAM_BUF+13,x
	lda <_zp_sx
	sec
	sbc #8
	sta OAM_BUF+3,x
	sta OAM_BUF+11,x
	lda <_zp_sx
	sta OAM_BUF+7,x
	sta OAM_BUF+15,x
	lda <_zp_sa
	sta OAM_BUF+2,x
	ora #$40
	sta OAM_BUF+6,x
	lda <_zp_sa
	ora #$80
	sta OAM_BUF+10,x
	ora #$40
	sta OAM_BUF+14,x
	txa
	clc
	adc #16
	sta <_spr_idx
@fb16_done:
	rts

; void __fastcall__ fast_burst_32_b3(void); (zp_sx=cx, zp_sy=cy, zp_st=base, zp_sa=pal, zp_i=cnt)
_fast_burst_32_b3:
	ldx <_spr_idx
	cpx #192
	bcc :+
	rts
:	ldy #0
@fb32_lp:
	tya
	and #1
	bne @fb32_x8
	lda <_zp_sx
	sec
	sbc #16
	sta <_zp_px
	lda <_zp_sx
	clc
	adc #8
	sta <_zp_subx
	jmp @fb32_y
@fb32_x8:
	lda <_zp_sx
	sec
	sbc #8
	sta <_zp_px
	lda <_zp_sx
	sta <_zp_subx
@fb32_y:
	tya
	and #2
	bne @fb32_y8
	lda <_zp_sy
	sec
	sbc #16
	sta <_zp_py
	lda <_zp_sy
	clc
	adc #8
	sta <_zp_suby
	jmp @fb32_emit
@fb32_y8:
	lda <_zp_sy
	sec
	sbc #8
	sta <_zp_py
	lda <_zp_sy
	sta <_zp_suby
@fb32_emit:
	lda <_zp_py
	sta OAM_BUF+0,x
	sta OAM_BUF+4,x
	lda <_zp_suby
	sta OAM_BUF+8,x
	sta OAM_BUF+12,x
	tya
	clc
	adc <_zp_st
	sta OAM_BUF+1,x
	sta OAM_BUF+5,x
	sta OAM_BUF+9,x
	sta OAM_BUF+13,x
	lda <_zp_px
	sta OAM_BUF+3,x
	sta OAM_BUF+11,x
	lda <_zp_subx
	sta OAM_BUF+7,x
	sta OAM_BUF+15,x
	lda <_zp_sa
	sta OAM_BUF+2,x
	ora #$40
	sta OAM_BUF+6,x
	lda <_zp_sa
	ora #$80
	sta OAM_BUF+10,x
	ora #$40
	sta OAM_BUF+14,x
	txa
	clc
	adc #16
	tax
	iny
	cpy <_zp_i
	bcs :+
	jmp @fb32_lp
:	stx <_spr_idx
@fb32_done:
	rts

sa_pal_b3:    .byte 0, 0, 3, 1, 3, 2
sa_hhead0_b3: .byte 0, $CA, $D0, $D5, $D9, $DE
sa_hhead1_b3: .byte 0, $CB, $D2, $D6, $DA, $DE
sa_vhead_b3:  .byte 0, $CC, $D3, $D7, $DB, $DF
sa_diag_b3:   .byte 0, $CE, $D4, $D8, $DC, $DF
sa_dflip_b3:  .byte $00, $00, $00, $40, $40, $C0, $80, $80

; void __fastcall__ fast_spec_arrows_b3(void);
_fast_spec_arrows_b3:
	lda _frame_cnt
	lsr a
	lsr a
	and #1
	sta <_zp_i         ; 2-frame flight anim toggle (0/1)
	ldy #7
@sa_lp:
	lda _a_state,y
	cmp #1             ; ARROW_FLYING
	beq @sa_fly
	cmp #2             ; ARROW_STUCK: only ticking ARR_BOMB uses PRG3 sizzling render
	beq :+
	jmp @sa_next
:	lda _a_kind,y
	cmp #1             ; ARR_BOMB
	beq @sa_ok_kind
	jmp @sa_next
@sa_fly:
	lda _a_kind,y
	bne @sa_ok_kind
	jmp @sa_next       ; skip normal arrows
@sa_ok_kind:
	ldx _game_mode
	cpx #3             ; MODE_ADVENTURE
	bne @sa_ok_own
	lda _a_owner,y
	beq @sa_ok_own
	jmp @sa_next       ; Adventure enemy projectiles stay in bank2
@sa_ok_own:
	lda _a_px,y
	cmp #248
	bcc :+
	jmp @sa_next
:	sta <_zp_px        ; cx
	lda _a_py,y
	cmp #232
	bcc :+
	jmp @sa_next
:	sta <_zp_py        ; cy
	ldx <_spr_idx
	cpx #244
	bcc :+
	rts
:	ldx _a_kind,y      ; X = kind (1..5)
	stx <_zp_vx        ; save kind
	lda sa_pal_b3,x
	sta <_zp_sa
	lda _a_state,y
	cmp #2             ; stuck ticking bomb: force bright sizzling fuse + rapid Pal0/Pal3 pulse!
	bne @sa_not_tick
	lda #1
	sta <_zp_i
	lda _frame_cnt
	and #2
	beq @sa_not_tick
	lda #3             ; gold-white flash right before detonation
	sta <_zp_sa
@sa_not_tick:
	; Burrowing Drill Arrow (kind==4 && bounce==2): play continuous 16x16 drill-sparks / stone-rubble burst!
	cpx #4             ; ARR_DRILL
	bne @sa_not_burrow
	lda _a_bounce,y
	cmp #2
	bne @sa_not_burrow
	lda <_zp_px
	sta <_zp_sx
	lda <_zp_py
	sta <_zp_sy
	lda _frame_cnt
	and #4
	bne @sa_br_rub
	lda #$FC           ; SPR_IMP_DRILL0 (golden drill sparks)
	sta <_zp_st
	lda #3
	bne @sa_br_go
@sa_br_rub:
	lda #$B6           ; SPR_IMP_DRILL1 (flying stone rubble)
	sta <_zp_st
	lda #1
@sa_br_go:
	sta <_zp_sa
	jsr _fast_burst_16_b3
	ldx <_spr_idx
	cpx #244
	bcc :+
	jmp @sa_drawn
:	ldx #4             ; restore X = ARR_DRILL and Pal 3 for spinning auger tip
	lda #3
	sta <_zp_sa
@sa_not_burrow:
	lda _a_dir,y
	sta <_zp_vy        ; save dir (0..7)
	and #3
	bne :+
	jmp @sa_horiz
:	cmp #2
	bne :+
	jmp @sa_vert
:	; --- Diagonal (NE=1, NW=3, SW=5, SE=7) ---
	lda sa_diag_b3,x
	sta <_zp_st
	lda <_zp_i
	beq @sa_diag_pal
	cpx #1             ; ARR_BOMB spark flicker
	bne :+
	lda #3
	sta <_zp_sa
	bne @sa_diag_pal
:	cpx #2             ; ARR_BOLT crackle flash
	bne @sa_diag_pal
	lda #1
	sta <_zp_sa
@sa_diag_pal:
	ldx <_zp_vy        ; dir
	lda sa_dflip_b3,x
	ora <_zp_sa
	ldx <_spr_idx
	sta OAM_BUF+2,x
	lda <_zp_py
	sec
	sbc #4
	sta OAM_BUF+0,x
	lda <_zp_st
	sta OAM_BUF+1,x
	lda <_zp_px
	sec
	sbc #4
	sta OAM_BUF+3,x
	txa
	clc
	adc #4
	sta <_spr_idx
@sa_drawn:
	dec <_zp_tmp
	beq @sa_done
@sa_next:
	dey
	bmi @sa_done
	jmp @sa_lp
@sa_done:
	rts

@sa_horiz:
	; X = kind (1..5)
	lda <_zp_i
	bne :+
	lda sa_hhead0_b3,x
	jmp @sa_hgot
:	lda sa_hhead1_b3,x
@sa_hgot:
	sta <_zp_st        ; head tile
	cpx #2             ; ARR_BOLT: tail = head - 1
	bne :+
	sec
	sbc #1
	jmp @sa_htail
:	cpx #5             ; ARR_BRAMBLE: tail = $DD
	bne :+
	lda #$DD
	jmp @sa_htail
:	lda #$C8           ; SPR_ARR_TAIL_H
@sa_htail:
	sta <_zp_subx      ; tail tile
	lda <_zp_px
	cmp #8
	bcs :+
	lda #0
	beq @sa_hlx
:	sec
	sbc #8
@sa_hlx:
	sta <_zp_sx        ; lx
	lda <_zp_py
	sec
	sbc #4
	sta <_zp_sy        ; ty
	ldx <_spr_idx
	sta OAM_BUF+0,x
	sta OAM_BUF+4,x
	lda <_zp_sx
	sta OAM_BUF+3,x
	lda <_zp_px
	sta OAM_BUF+7,x
	lda <_zp_vy        ; dir (0=E, 4=W)
	bne @sa_west
	lda <_zp_sa
	sta OAM_BUF+2,x
	sta OAM_BUF+6,x
	lda <_zp_subx      ; tail on left
	sta OAM_BUF+1,x
	lda <_zp_st        ; head on right
	sta OAM_BUF+5,x
	jmp @sa_adv8
@sa_west:
	lda <_zp_sa
	ora #$40
	sta OAM_BUF+2,x
	sta OAM_BUF+6,x
	lda <_zp_st        ; head on left
	sta OAM_BUF+1,x
	lda <_zp_subx      ; tail on right
	sta OAM_BUF+5,x
@sa_adv8:
	txa
	clc
	adc #8
	sta <_spr_idx
	jmp @sa_drawn

@sa_vert:
	; X = kind (1..5)
	lda sa_vhead_b3,x
	cpx #1             ; ARR_BOMB anim
	bne :+
	ldx <_zp_i
	beq :+
	lda #$CD           ; SPR_BOMB_V1
:	sta <_zp_st        ; head_v tile
	ldx <_zp_vx        ; kind
	cpx #2             ; ARR_BOLT -> 1 tile
	beq @sa_v1
	cpx #5             ; ARR_BRAMBLE -> 1 tile
	beq @sa_v1
	; 2-tile vertical (Bomb/Prism/Drill)
	lda <_zp_sa
	cpx #4             ; ARR_DRILL spin
	bne :+
	ldx <_zp_i
	beq :+
	ora #$40
:	ldx <_zp_vy        ; dir (2=N, 6=S)
	ora sa_dflip_b3,x
	sta <_zp_sa
	lda <_zp_px
	sec
	sbc #4
	sta <_zp_sx
	lda <_zp_py
	cmp #8
	bcs :+
	lda #0
	beq @sa_vty
:	sec
	sbc #8
@sa_vty:
	ldx <_spr_idx
	sta OAM_BUF+0,x
	lda <_zp_py
	sta OAM_BUF+4,x
	lda <_zp_sx
	sta OAM_BUF+3,x
	sta OAM_BUF+7,x
	lda <_zp_sa
	sta OAM_BUF+2,x
	sta OAM_BUF+6,x
	lda <_zp_vy
	cmp #2             ; DIR_N
	bne @sa_south
	lda <_zp_st
	sta OAM_BUF+1,x
	lda #$C9           ; SPR_ARR_TAIL_V
	sta OAM_BUF+5,x
	jmp @sa_adv8
@sa_south:
	lda #$C9
	sta OAM_BUF+1,x
	lda <_zp_st
	sta OAM_BUF+5,x
	jmp @sa_adv8

@sa_v1:
	ldx <_zp_vy
	lda sa_dflip_b3,x
	ora <_zp_sa
	ldx <_zp_i
	beq :+
	ora #$40
:	ldx <_spr_idx
	sta OAM_BUF+2,x
	lda <_zp_py
	sec
	sbc #4
	sta OAM_BUF+0,x
	lda <_zp_st
	sta OAM_BUF+1,x
	lda <_zp_px
	sec
	sbc #4
	sta OAM_BUF+3,x
	txa
	clc
	adc #4
	sta <_spr_idx
	jmp @sa_drawn

puff_quad_b3: .byte $50, $54, $48, $FD

; void __fastcall__ fast_puffs_oam_b3(void);
; Ultra-fast 6502 ASM renderer for 16x16 Bramble bushes, all 5 Special-Arrow impact VFX,
; and 6-frame Death Smoke puffs (BANK3). Zero C loop overhead on hot 4P frames.
_fast_puffs_oam_b3:
	lda _br_active_cnt
	beq @fp_chk_puffs
	lda _game_mode
	cmp #3             ; MODE_ADVENTURE
	bne @br_go_lp
	lda _adv_c_lock
	bne @fp_chk_puffs  ; skip bramble tiles during boss banks
@br_go_lp:
	ldy #3
@br_lp:
	lda _br_tmr,y
	beq @br_nx
	lda _br_x,y
	cmp #248
	bcs @br_nx
	lda _br_y,y
	cmp #232
	bcs @br_nx
	ldx <_spr_idx
	cpx #240
	bcs @fp_chk_puffs
	lda _br_x,y
	sec
	sbc #4
	sta <_zp_sx
	lda _br_y,y
	sec
	sbc #8
	sta <_zp_sy
	lda #$B9           ; SPR_BRAMB_BUSH
	sta <_zp_st
	lda _br_tmr,y
	and #16
	beq :+
	lda #$42           ; Pal 2 | OAM_FLIP_H
	bne @br_go
:	lda #2
@br_go:
	sta <_zp_sa
	sty <TEMP
	jsr _fast_archer_oam
	ldy <TEMP
@br_nx:
	dey
	bpl @br_lp

@fp_chk_puffs:
	lda _puff_tmr+0
	ora _puff_tmr+1
	ora _puff_tmr+2
	ora _puff_tmr+3
	bne :+
	rts
:	lda #0
	sta <_zp_vx        ; burst32_used flag (0 or 1)
	ldy #0
@pf_lp:
	sty <_zp_vy        ; save slot index i
	lda _puff_tmr,y
	bne :+
	jmp @pf_nx
:	sta <_zp_tmp       ; raw timer
	lda _puff_pal,y
	tax                ; X = k
	and #$F0
	bne :+
	jmp @pf_smoke
:	; --- Special-arrow impact VFX (A = rem = k & 0xF0, X = k) ---
	sta <TEMP          ; save rem
	lda <_zp_tmp
	sec
	sbc #1
	sta _puff_tmr,y
	bne :+
	sta _puff_pal,y    ; clear kind when timer hits 0
:	lda _game_mode
	cmp #3             ; MODE_ADVENTURE
	bne @vfx_ok
	lda _adv_c_lock
	beq @vfx_ok
	jmp @pf_nx
@vfx_ok:
	lda _puff_x,y
	sta <_zp_sx
	lda _puff_y,y
	sta <_zp_sy
	lda <TEMP          ; rem
	cmp #$50           ; VFX_BRAMB_SPROUT / DESP
	bne @vfx_not_br
	; 16x16 H-mirrored sprout ($B7..$B8) or leaf scatter ($BD..$BE), Pal 2
	txa
	and #1
	beq :+
	lda #$BD
	bne @vfx_br_go
:	lda #$B7
@vfx_br_go:
	sta <_zp_st
	ldx <_spr_idx
	cpx #240
	bcc :+
	jmp @pf_nx
:	lda <_zp_sy
	sec
	sbc #8
	sta OAM_BUF+0,x
	sta OAM_BUF+4,x
	lda <_zp_sy
	sta OAM_BUF+8,x
	sta OAM_BUF+12,x
	lda <_zp_sx
	sec
	sbc #8
	sta OAM_BUF+3,x
	sta OAM_BUF+11,x
	lda <_zp_sx
	sta OAM_BUF+7,x
	sta OAM_BUF+15,x
	lda <_zp_st
	sta OAM_BUF+1,x
	sta OAM_BUF+5,x
	clc
	adc #1
	sta OAM_BUF+9,x
	sta OAM_BUF+13,x
	lda #2
	sta OAM_BUF+2,x
	sta OAM_BUF+10,x
	lda #$42
	sta OAM_BUF+6,x
	sta OAM_BUF+14,x
	txa
	clc
	adc #16
	sta <_spr_idx
	jmp @pf_nx

@vfx_not_br:
	cmp #$10           ; VFX_BOMB
	beq @vfx_bomb
	cmp #$20           ; VFX_BOLT
	beq @vfx_bolt
	cmp #$30           ; VFX_PRISM
	beq @vfx_prism
	; VFX_DRILL ($40)
	lda <_zp_tmp       ; raw
	cmp #7
	bcc :+
	lda #$FC           ; SPR_IMP_DRILL0
	ldx #3
	bne @vfx_emit16
:	lda #$B6           ; SPR_IMP_DRILL1
	ldx #1
	bne @vfx_emit16

@vfx_prism:
	lda #$FA           ; SPR_IMP_PRISM0
	txa
	and #1
	beq @vfx_p0
	lda <_zp_tmp
	cmp #7
	bcs @vfx_p0
	lda #$FB           ; SPR_IMP_PRISM1
	ldx #1
	bne @vfx_emit16
@vfx_p0:
	lda #$FA
	ldx #1
	bne @vfx_emit16

@vfx_bomb:
	lda <_zp_tmp
	cmp #16
	bcc :+
	lda #$EB           ; SPR_IMP_BOMB0 (16x16 flash)
	ldx #3
	bne @vfx_emit16
:	cmp #11
	bcc :+
	lda #$EC           ; SPR_IMP_BOMB1 (32x32 red fireball)
	ldx #0
	beq @vfx_emit32
:	cmp #7
	bcc :+
	lda #$EC           ; SPR_IMP_BOMB1 (32x32 gold flash)
	ldx #3
	bne @vfx_emit32
:	lda #$F0           ; SPR_IMP_BOMB2 (32x32 smoke ring)
	ldx #1
	bne @vfx_emit32

@vfx_bolt:
	lda <_zp_tmp
	cmp #12
	bcc :+
	lda #$F4           ; SPR_IMP_BOLT0 (16x16 flash)
	ldx #3
	bne @vfx_emit16
:	cmp #6
	bcc :+
	lda #$F5           ; SPR_IMP_BOLT1 (32x32 jagged starburst)
	ldx #3
	bne @vfx_emit32
:	lda <_zp_tmp
	and #2
	beq :+
	ldx #3
	bne @vfx_b2
:	ldx #1
@vfx_b2:
	lda #$F9           ; SPR_IMP_BOLT2 (16x16 fading sparks)

@vfx_emit16:
	sta <_zp_st
	stx <_zp_sa
	jsr _fast_burst_16_b3
	jmp @pf_nx

@vfx_emit32:
	sta <_zp_st
	stx <_zp_sa
	lda <_zp_vx
	beq :+
	lda <_zp_st
	clc
	adc #3             ; fallback to 16x16 core if another 32x32 burst already ran
	sta <_zp_st
	jsr _fast_burst_16_b3
	jmp @pf_nx
:	inc <_zp_vx
	lda #4
	sta <_zp_i
	jsr _fast_burst_32_b3
	jmp @pf_nx

@pf_smoke:
	; --- 6-frame Death Smoke Puff (zp_tmp = raw, Y = i) ---
	lda <_zp_tmp
	bpl @sm_hero
	and #$7F           ; rem (1..48)
	tax
	sec
	sbc #1
	lsr a
	lsr a
	lsr a              ; (rem-1) >> 3
	eor #$FF
	clc
	adc #6             ; f = 5 - ((rem-1)>>3)
	cmp #6
	bcc :+
	lda #5
:	sta <TEMP          ; f
	dex
	txa
	beq :+
	ora #$80
:	sta _puff_tmr,y
	jmp @sm_pos
@sm_hero:
	tax
	dex
	txa
	sta _puff_tmr,y
	lda <_zp_tmp
	ldx #5
	cmp #7
	bcc @sm_hf
	dex                ; 4
	cmp #13
	bcc @sm_hf
	dex                ; 3
	cmp #19
	bcc @sm_hf
	dex                ; 2
	cmp #25
	bcc @sm_hf
	dex                ; 1
	cmp #31
	bcc @sm_hf
	dex                ; 0
@sm_hf:
	stx <TEMP          ; f (0..5)
@sm_pos:
	lda _puff_x,y
	cmp #16
	bcs :+
	lda #16
:	cmp #240
	bcc :+
	lda #240
:	sta <_zp_sx
	lda _puff_y,y
	cmp #24
	bcs :+
	lda #24
:	cmp #212
	bcc :+
	lda #212
:	sta <_zp_sy
	lda _game_mode
	cmp #3             ; MODE_ADVENTURE
	beq :+
	tya                ; Multiplayer: player-colored smoke (pal = i)
	jmp @sm_pal
:	lda #1
@sm_pal:
	sta <_zp_sa
	ldx <TEMP          ; f
	bne @sm_f1
	; f == 0: 8x8 center spark ($5D)
	lda _game_mode
	cmp #3
	bne :+
	lda #3
	sta <_zp_sa
:	ldx <_spr_idx
	cpx #252
	bcs @pf_nx
	lda <_zp_sy
	sec
	sbc #4
	sta OAM_BUF+0,x
	lda #$5D
	sta OAM_BUF+1,x
	lda <_zp_sa
	sta OAM_BUF+2,x
	lda <_zp_sx
	sec
	sbc #4
	sta OAM_BUF+3,x
	txa
	clc
	adc #4
	sta <_spr_idx
	jmp @pf_nx
@sm_f1:
	cpx #1
	bne @sm_f2
	lda #$5E           ; SPR_PUFF_F1
	sta <_zp_st
	jsr _fast_burst_16_b3
	jmp @pf_nx
@sm_f2:
	lda puff_quad_b3-2,x
	sta <_zp_st
	lda <_zp_vx
	beq :+
	lda <_zp_st
	clc
	adc #3
	sta <_zp_st
	jsr _fast_burst_16_b3
	jmp @pf_nx
:	inc <_zp_vx
	lda #4
	cpx #5
	bne :+
	lda #3
:	sta <_zp_i
	jsr _fast_burst_32_b3
@pf_nx:
	ldy <_zp_vy
	iny
	cpy #4
	bcs :+
	jmp @pf_lp
:	rts

; ============================================================================
; BANK10 fast OAM_BEHIND multi-layer parallax sky clouds (~340 cycles vs 3290 C)
; ============================================================================
.segment "BANK10"

cl_attr_b10:
	.byte $21, $21, $21, $21, $21, $21, $20, $20, $20, $20, $21, $23

; void __fastcall__ adv_clouds_oam_b10(void);
; Emits 4 disjoint-Y twin-wrapped parallax clouds (0.25x far, 0.50x mid) behind BG.
; Because the twin wrap period is 256px (exact NES screen width), each tile's X
; wraps seamlessly mod 256 with zero 16-bit math or edge clipping branches.
_adv_clouds_oam_b10:
	ldy ADV_STAGE
	bne @cl_not0
	; Stage 1 (Sakura Countryside): 2-frame animated water_01/water_02 via MMC3 R0 (56 <-> 180)
	lda #0
	sta $8000
	lda _frame_cnt
	and #16
	beq :+
	lda #180
	bne :++
:	lda #56
:	sta $8001
@cl_not0:
	cpy #12
	bcs @cl_ret
	cpy #6
	beq @cl_chk_p
	cpy #7
	bne @cl_ok
@cl_chk_p:
	lda $7C00+275      ; adv.has_portal
	bne @cl_ok
@cl_ret:
	rts

@cl_ok:
	lda cl_attr_b10,y
	sta <_zp_sa        ; cl_a
	ora #$40
	sta <TEMP+0        ; cl_ah = cl_a | OAM_FLIP_H
	tya
	and #7
	asl a
	asl a
	asl a
	asl a
	sta <TEMP+1        ; so = (stg & 7) << 4

	; mid = (cam_x >> 1) & 255, far = (cam_x >> 2) & 255
	lda ADV_CAM_X+1
	lsr a
	tay
	lda ADV_CAM_X
	ror a
	sta <TEMP+2        ; mid
	tya
	lsr a
	lda <TEMP+2
	ror a
	sta <TEMP+3        ; far

	; yoff = (rows > 26 && (cam_y>>3) < 48) ? (48 - (cam_y>>3)) : 0
	lda #0
	ldy ADV_ROWS
	cpy #27
	bcc @cl_yok
	lda ADV_CAM_Y+1
	lsr a
	tay
	lda ADV_CAM_Y
	ror a
	sta <_zp_tmp
	tya
	lsr a
	tay
	lda <_zp_tmp
	ror a
	sta <_zp_tmp
	tya
	lsr a
	lda <_zp_tmp
	ror a
	cmp #48
	bcs @cl_yz
	eor #$FF
	sec
	adc #48
	bne @cl_yok
@cl_yz:
	lda #0
@cl_yok:
	sta <TEMP+4        ; yoff

	ldx <_spr_idx

	; --- Cloud 0: 4x2 cumulus (6 sprites), base=56-24=32, y=32+yoff, far ---
	cpx #232
	bcs @cl_c1
	lda #32
	clc
	adc <TEMP+1
	sec
	sbc <TEMP+3        ; sx = (32 + so - far) & 255
	sta <_zp_sx
	lda #32
	clc
	adc <TEMP+4        ; y
	sta OAM_BUF+0,x
	sta OAM_BUF+4,x
	clc
	adc #8
	sta OAM_BUF+8,x
	sta OAM_BUF+12,x
	sta OAM_BUF+16,x
	sta OAM_BUF+20,x
	lda #$4C           ; SPR_CLOUD_TOP
	sta OAM_BUF+1,x
	sta OAM_BUF+5,x
	lda #$5F           ; SPR_CLOUD_EDGE
	sta OAM_BUF+9,x
	sta OAM_BUF+21,x
	lda #$4D           ; SPR_CLOUD_MID
	sta OAM_BUF+13,x
	sta OAM_BUF+17,x
	lda <_zp_sa
	sta OAM_BUF+2,x
	sta OAM_BUF+10,x
	sta OAM_BUF+14,x
	lda <TEMP+0
	sta OAM_BUF+6,x
	sta OAM_BUF+18,x
	sta OAM_BUF+22,x
	lda <_zp_sx
	sta OAM_BUF+11,x
	clc
	adc #8
	sta OAM_BUF+3,x
	sta OAM_BUF+15,x
	clc
	adc #8
	sta OAM_BUF+7,x
	sta OAM_BUF+19,x
	clc
	adc #8
	sta OAM_BUF+23,x
	txa
	clc
	adc #24
	tax

	; --- Cloud 1: 2x1 wisp (2 sprites), base=188-24=164, y=52+yoff, mid ---
@cl_c1:
	cpx #248
	bcc :+
	jmp @cl_done
:	lda #164
	clc
	adc <TEMP+1
	sec
	sbc <TEMP+2
	sta OAM_BUF+3,x
	clc
	adc #8
	sta OAM_BUF+7,x
	lda #52
	clc
	adc <TEMP+4
	sta OAM_BUF+0,x
	sta OAM_BUF+4,x
	lda #$5F           ; SPR_CLOUD_EDGE
	sta OAM_BUF+1,x
	sta OAM_BUF+5,x
	lda <_zp_sa
	sta OAM_BUF+2,x
	lda <TEMP+0
	sta OAM_BUF+6,x
	txa
	clc
	adc #8
	tax

	; --- Cloud 2: 3x2 cumulus (4 sprites), base=216-24=192, y=64+yoff, far ---
	cpx #240
	bcs @cl_c3
	lda #192
	clc
	adc <TEMP+1
	sec
	sbc <TEMP+3
	sta OAM_BUF+7,x
	clc
	adc #8
	sta OAM_BUF+3,x
	sta OAM_BUF+11,x
	clc
	adc #8
	sta OAM_BUF+15,x
	lda #64
	clc
	adc <TEMP+4
	sta OAM_BUF+0,x
	clc
	adc #8
	sta OAM_BUF+4,x
	sta OAM_BUF+8,x
	sta OAM_BUF+12,x
	lda #$4C           ; SPR_CLOUD_TOP
	sta OAM_BUF+1,x
	lda #$5F           ; SPR_CLOUD_EDGE
	sta OAM_BUF+5,x
	sta OAM_BUF+13,x
	lda #$4D           ; SPR_CLOUD_MID
	sta OAM_BUF+9,x
	lda <_zp_sa
	sta OAM_BUF+2,x
	sta OAM_BUF+6,x
	sta OAM_BUF+10,x
	lda <TEMP+0
	sta OAM_BUF+14,x
	txa
	clc
	adc #16
	tax

	; --- Cloud 3: 2x1 wisp (2 sprites), base=92-24=68, y=84+yoff, mid ---
@cl_c3:
	cpx #248
	bcs @cl_done
	lda #68
	clc
	adc <TEMP+1
	sec
	sbc <TEMP+2
	sta OAM_BUF+3,x
	clc
	adc #8
	sta OAM_BUF+7,x
	lda #84
	clc
	adc <TEMP+4
	sta OAM_BUF+0,x
	sta OAM_BUF+4,x
	lda #$5F           ; SPR_CLOUD_EDGE
	sta OAM_BUF+1,x
	sta OAM_BUF+5,x
	lda <_zp_sa
	sta OAM_BUF+2,x
	lda <TEMP+0
	sta OAM_BUF+6,x
	txa
	clc
	adc #8
	tax

@cl_done:
	stx <_spr_idx
	rts

nj_dirt_16x16:
	.byte $11,$1A,$1B,$1C
nj_stone_16x16:
	.byte $10,$19,$11,$1A, $1B,$1C,$1D,$1E

; void __fastcall__ adv_nj_fill_b10(unsigned char stage); (A=stage, zp_tmp=cmax)
; Ultra-fast ZP row scan (~1.5 frames total) for Level 1-3 v2 16x16 metatiles:
;  - Row 0 (Stages 1-2): replace 0x16 ceiling pillars with 0x12 timber beam
;  - Rows 2..9: strip legacy floating 0x8A TILE_MOUNT triangles from sky
;  - Rows 10..25: 16x8 grass_01 (0x10/0x19) + 16x16 dirt_fill_01 (0x11/0x1A/0x1B/0x1C)
;                 + dirt corners (0x1D/0x1E) on Stage 0; dual 16x16 stone_block_01/02
;                 (0x10/0x19/0x11/0x1A + 0x1B/0x1C/0x1D/0x1E) on Stages 1 & 2.
_adv_nj_fill_b10:
	sta <TEMP+2        ; stage (0, 1, or 2)
	lda #0
	sta <TEMP+0        ; row ptr low = $00
	; Row 0: on Stages 1-2 replace 0x16 (TILE_PILLAR) ceiling with 0x12 (TILE_WOOD)
	ldx <TEMP+2
	beq @nj_strip
	lda #$60
	sta <TEMP+1
	ldy #1
@nj_r0:
	lda (TEMP+0),y
	cmp #$16
	bne @nj_r0n
	lda #$12
	sta (TEMP+0),y
@nj_r0n:
	iny
	cpy <_zp_tmp
	bcc @nj_r0
@nj_strip:
	; Rows 2..9: strip legacy floating TILE_MOUNT (0x8A) sky pyramids
	lda #$62
	sta <TEMP+1
@nj_srow:
	ldy #1
@nj_scol:
	lda (TEMP+0),y
	cmp #$8A
	bne @nj_snx
	lda #0
	sta (TEMP+0),y
@nj_snx:
	iny
	cpy <_zp_tmp
	bcc @nj_scol
	inc <TEMP+1
	lda <TEMP+1
	cmp #$6A
	bcc @nj_srow
	; Rows 10..25 ($6A00..$79FF): seamless 16x16 metatile terrain variation
@nj_row:
	ldy #1
@nj_col:
	lda (TEMP+0),y
	beq @nj_next
	cmp #$8A
	bne @nj_ter
	lda #0
	sta (TEMP+0),y
	beq @nj_next
@nj_ter:
	ldx <TEMP+2
	bne @nj_s12
	; Stage 0: 16x8 grass_01 (0x10/0x19) & 16x16 dirt_fill_01 (0x11/0x1A/0x1B/0x1C) + corners
	cmp #$10
	bne @nj_s0d
	tya
	and #1
	beq @nj_next
	lda #$19           ; grass_01 right half
	sta (TEMP+0),y
	bne @nj_next
@nj_s0d:
	cmp #$11
	bne @nj_next
	dey
	lda (TEMP+0),y
	iny
	bne @nj_s0r
	lda #$1D           ; dirt_corner_l
	sta (TEMP+0),y
	bne @nj_next
@nj_s0r:
	iny
	lda (TEMP+0),y
	dey
	bne @nj_s0f
	lda #$1E           ; dirt_corner_r
	sta (TEMP+0),y
	bne @nj_next
@nj_s0f:
	; 2x2 dirt metatile index = ((row & 1) << 1) | (col & 1)
	lda <TEMP+1
	and #1
	asl a
	sta <TEMP+3
	tya
	and #1
	ora <TEMP+3
	tax
	lda nj_dirt_16x16,x
	sta (TEMP+0),y
	bne @nj_next
@nj_s12:
	; Stages 1 & 2: dual 16x16 stone_block_01/02 metatiles for 0x10/0x11/0x19/0x1A
	cmp #$10
	beq @nj_st
	cmp #$11
	beq @nj_st
	cmp #$19
	beq @nj_st
	cmp #$1A
	bne @nj_next
@nj_st:
	; idx = (col & 1) | ((row & 1) << 1) | ((((row>>1) ^ (col>>1)) & 1) << 2)
	lda <TEMP+1
	and #1
	asl a
	sta <TEMP+3
	tya
	and #1
	ora <TEMP+3
	sta <TEMP+3
	tya
	eor <TEMP+1
	and #2             ; bit 1 == ((row>>1) ^ (col>>1)) & 1
	asl a              ; shift into bit 2 (0 or 4)
	ora <TEMP+3
	tax
	lda nj_stone_16x16,x
	sta (TEMP+0),y
@nj_next:
	iny
	cpy <_zp_tmp
	bcs @nj_rn
	jmp @nj_col
@nj_rn:
	inc <TEMP+1
	lda <TEMP+1
	cmp #$7A           ; end at row 26 ($7A00)
	bcs @nj_dn
	jmp @nj_row
@nj_dn:
	rts

; unsigned char __fastcall__ adv_slope_ladder_probe_b10(void);
; Fast ~140-cycle ASM probe: returns 1 only when P1 is touching a slope (0x8C/0x8D)
; or Stage 2 climbable ladder (0x87), avoiding C overhead on normal frames.
_adv_slope_ladder_probe_b10:
	lda ADV_STAGE
	cmp #3
	bcs @slp_no
	lda $7CFE          ; adv.rows
	cmp #27
	bcs @slp_no
	lda _p_alive
	beq @slp_no
	lda $7C0F          ; adv.clear
	bne @slp_no
	lda $7C00          ; adv.px lo + 6
	clc
	adc #6
	sta <TEMP+0
	lda $7C01          ; adv.px hi
	adc #0
	lsr a
	ror <TEMP+0
	lsr a
	ror <TEMP+0
	lsr a
	ror <TEMP+0
	tax                ; test high byte A (ror clobbered Z!)
	bne @slp_no
	ldy <TEMP+0
	cpy ADV_COLS
	bcs @slp_no
	lda $7C03          ; adv.py hi (flat stage -> 0)
	bne @slp_no
	lda $7C02          ; (adv.py + 14 - 24) >> 3
	sec
	sbc #10
	cmp #208
	bcs @slp_no
	lsr a
	lsr a
	lsr a
	clc
	adc #$60
	sta <TEMP+1
	lda #0
	sta <TEMP+0
	lda (TEMP+0),y
	cmp #$8C
	beq @slp_yes
	cmp #$8D
	beq @slp_yes
	cmp #$87
	beq @slp_lad
	lda <TEMP+1
	cmp #$61
	bcc @slp_no
	dec <TEMP+1
	lda (TEMP+0),y
	cmp #$8C
	beq @slp_yes
	cmp #$8D
	beq @slp_yes
	cmp #$87
	beq @slp_lad
@slp_no:
	lda #0
	ldx #0
	rts
@slp_lad:
	lda ADV_STAGE
	cmp #1
	bne @slp_no
@slp_yes:
	lda #1
	ldx #0
	rts

solid_1x_b10:
	.byte 1,1,1,0, 0,0,1,1, 0,1,1,1, 1,1,1,1

; unsigned char __fastcall__ bg_find_floor_b10(unsigned char col);
; Fast ZP scan of flat arena_map column A for first empty->solid floor row (8..24).
_bg_find_floor_b10:
	tay
	lda #0
	sta <TEMP+0
	lda #$67           ; row 7 ($6700)
	sta <TEMP+1
	lda (TEMP+0),y
	sta <TEMP+2        ; prev_t
	inc <TEMP+1        ; row 8 ($6800)
@ff_lp:
	lda (TEMP+0),y
	sta <TEMP+3        ; cur_t
	lda <TEMP+2
	bne @ff_nx
	lda <TEMP+3
	and #$F0
	cmp #$10
	bne @ff_nx
	lda <TEMP+3
	and #$0F
	tax
	lda solid_1x_b10,x
	beq @ff_nx
	lda <TEMP+1
	sec
	sbc #$60
	rts
@ff_nx:
	lda <TEMP+3
	sta <TEMP+2
	inc <TEMP+1
	lda <TEMP+1
	cmp #$79           ; rows 8..24
	bcc @ff_lp
	lda #0
	rts

; ============================================================================
; BANK11: Blazing-fast sparse 48x48 multi-palette boss OAM emitter
;   Inputs: zp_sx, zp_sy = screen top-left; zp_sa = 0 or $40 (OAM_FLIP_H);
;           (zp_px/zp_py) = pointer to 36-byte per-tile attr table ($FF = skip)
;   MMC3 R4 ($1800-$1BFF, tiles $80..$A3) already mapped to current pose bank.
; ============================================================================
.segment "BANK11"

b48_row_y:
	.byte  0,  0,  0,  0,  0,  0
	.byte  8,  8,  8,  8,  8,  8
	.byte 16, 16, 16, 16, 16, 16
	.byte 24, 24, 24, 24, 24, 24
	.byte 32, 32, 32, 32, 32, 32
	.byte 40, 40, 40, 40, 40, 40
b48_col_x:
	.byte  0,  8, 16, 24, 32, 40
	.byte  0,  8, 16, 24, 32, 40
	.byte  0,  8, 16, 24, 32, 40
	.byte  0,  8, 16, 24, 32, 40
	.byte  0,  8, 16, 24, 32, 40
	.byte  0,  8, 16, 24, 32, 40
b48_col_fx:
	.byte 40, 32, 24, 16,  8,  0
	.byte 40, 32, 24, 16,  8,  0
	.byte 40, 32, 24, 16,  8,  0
	.byte 40, 32, 24, 16,  8,  0
	.byte 40, 32, 24, 16,  8,  0
	.byte 40, 32, 24, 16,  8,  0

_fast_adv_boss48_oam_b11:
	ldx <_spr_idx
	ldy #0
@b48_lp:
	lda (<_zp_px),y
	bmi @b48_next		; $FF = empty transparent tile -> skip!
	cpx #248
	bcs @b48_done
	ora <_zp_sa		; combine per-tile palette (0..3) with flip bit ($00/$40)
	sta OAM_BUF+2,x
	lda b48_row_y,y
	clc
	adc <_zp_sy
	cmp #232
	bcs @b48_next		; off bottom of screen -> skip
	sta OAM_BUF+0,x
	tya
	ora #$80		; tiles $80..$A3 in MMC3 R4
	sta OAM_BUF+1,x
	lda <_zp_sa
	bne @b48_flp
	lda b48_col_x,y
	jmp @b48_xok
@b48_flp:
	lda b48_col_fx,y
@b48_xok:
	clc
	adc <_zp_sx
	sta OAM_BUF+3,x
	inx
	inx
	inx
	inx
@b48_next:
	iny
	cpy #36
	bne @b48_lp
@b48_done:
	stx <_spr_idx
	rts

; ============================================================================
; BANK11: Fast 1px OAM_BEHIND custom parallax clouds (clouds_02 @ 0.50x, clouds_06 @ 0.25x)
;   Inputs: zp_px = start cloud index, zp_py = end index (exclusive)
;   Uses R5 $1C00-$1FFF slots $E0..$E5 (clouds_02) and $E6..$E9 (clouds_06)
; ============================================================================
_fast_adv_pcloud_oam_b11:
	lda ADV_CAM_X+1
	lsr a
	sta <TEMP+3
	lda ADV_CAM_X
	ror a
	sta <TEMP+0		; sh0_lo = (cam_x >> 1) & $FF
	ldy <TEMP+3
	tya
	and #$01
	sta <TEMP+1		; sh0_hi
	tya
	lsr a
	lda <TEMP+0
	ror a
	sta <TEMP+2		; sh1_lo = (cam_x >> 2) & $FF
	tya
	lsr a
	and #$01
	sta <TEMP+3		; sh1_hi

	ldx <_spr_idx
	ldy <_zp_px
@pc_lp:
	cpy <_zp_py
	bcc @pc_body
@pc_done:
	stx <_spr_idx
	rts
@pc_body:
	lda _adv_pcloud_kind,y
	bne @pc_k1
	; kind 0: clouds_02 (width 3, tile base $E0, shift 0.50x)
	lda #3
	sta <TEMP+4
	lda #$E0
	sta <_zp_st
	sec
	lda _adv_pcloud_xl,y
	sbc <TEMP+0
	sta <_zp_sx
	lda _adv_pcloud_xh,y
	sbc <TEMP+1
	jmp @pc_xchk
@pc_k1:
	; kind 1: clouds_06 (width 2, tile base $E6, shift 0.25x)
	lda #2
	sta <TEMP+4
	lda #$E6
	sta <_zp_st
	sec
	lda _adv_pcloud_xl,y
	sbc <TEMP+2
	sta <_zp_sx
	lda _adv_pcloud_xh,y
	sbc <TEMP+3
@pc_xchk:
	and #$01
	sta <_zp_subx		; 9-bit wrap high bit (0 or 1)
	beq @pc_sub0
	jmp @pc_wrap
@pc_sub0:
	; Fast unrolled path when completely on-screen (subx==0 && sx <= 232)
	lda <_zp_sx
	cmp #233
	bcc @pc_onscr
@pc_j_vis:
	jmp @pc_vis
@pc_onscr:
	lda <TEMP+4
	cmp #3
	bne @pc_fast2
	; Kind 0: 3x2 cloud (tiles $E0..$E5, 6 sprites = 24 OAM bytes)
	cpx #228
	bcs @pc_j_vis
	lda _adv_pcloud_y,y
	sta OAM_BUF+0,x
	sta OAM_BUF+8,x
	sta OAM_BUF+16,x
	clc
	adc #8
	sta OAM_BUF+4,x
	sta OAM_BUF+12,x
	sta OAM_BUF+20,x
	lda <_zp_sa
	sta OAM_BUF+2,x
	sta OAM_BUF+6,x
	sta OAM_BUF+10,x
	sta OAM_BUF+14,x
	sta OAM_BUF+18,x
	sta OAM_BUF+22,x
	lda #$E0
	sta OAM_BUF+1,x
	lda #$E3
	sta OAM_BUF+5,x
	lda #$E1
	sta OAM_BUF+9,x
	lda #$E4
	sta OAM_BUF+13,x
	lda #$E2
	sta OAM_BUF+17,x
	lda #$E5
	sta OAM_BUF+21,x
	lda <_zp_sx
	sta OAM_BUF+3,x
	sta OAM_BUF+7,x
	clc
	adc #8
	sta OAM_BUF+11,x
	sta OAM_BUF+15,x
	adc #8
	sta OAM_BUF+19,x
	sta OAM_BUF+23,x
	txa
	clc
	adc #24
	tax
	jmp @pc_next
@pc_fast2:
	; Kind 1: 2x2 cloud (tiles $E6..$E9, 4 sprites = 16 OAM bytes)
	cpx #236
	bcs @pc_vis
	lda _adv_pcloud_y,y
	sta OAM_BUF+0,x
	sta OAM_BUF+8,x
	clc
	adc #8
	sta OAM_BUF+4,x
	sta OAM_BUF+12,x
	lda <_zp_sa
	sta OAM_BUF+2,x
	sta OAM_BUF+6,x
	sta OAM_BUF+10,x
	sta OAM_BUF+14,x
	lda #$E6
	sta OAM_BUF+1,x
	lda #$E8
	sta OAM_BUF+5,x
	lda #$E7
	sta OAM_BUF+9,x
	lda #$E9
	sta OAM_BUF+13,x
	lda <_zp_sx
	sta OAM_BUF+3,x
	sta OAM_BUF+7,x
	clc
	adc #8
	sta OAM_BUF+11,x
	sta OAM_BUF+15,x
	txa
	clc
	adc #16
	tax
	jmp @pc_next
@pc_wrap:
	lda <_zp_sx
	cmp #232
	bcc @pc_next		; 256..487 -> completely off-screen
@pc_vis:
	lda _adv_pcloud_y,y
	sta <TEMP+5		; top row Y
	clc
	adc #8
	sta <TEMP+6		; bottom row Y
	lda <TEMP+4
	sta <_zp_tmp		; column countdown
@pc_col:
	lda <_zp_subx
	bne @pc_skipcol
	cpx #248
	bcc @pc_oamok
	jmp @pc_done
@pc_oamok:
	lda <TEMP+5
	sta OAM_BUF+0,x
	lda <TEMP+6
	sta OAM_BUF+4,x
	lda <_zp_st
	sta OAM_BUF+1,x
	clc
	adc <TEMP+4
	sta OAM_BUF+5,x
	lda <_zp_sa		; OAM_BEHIND | biome cloud pal
	sta OAM_BUF+2,x
	sta OAM_BUF+6,x
	lda <_zp_sx
	sta OAM_BUF+3,x
	sta OAM_BUF+7,x
	txa
	clc
	adc #8
	tax
@pc_skipcol:
	lda <_zp_sx
	clc
	adc #8
	sta <_zp_sx
	bcc @pc_nohi
	lda <_zp_subx
	eor #$01
	sta <_zp_subx
@pc_nohi:
	inc <_zp_st
	dec <_zp_tmp
	bne @pc_col
@pc_next:
	iny
	jmp @pc_lp

; ============================================================================
; BANK11: Fast brick debris physics step (~400 cycles flat vs ~7900 in C)
; ============================================================================
_fast_adv_step_brk_b11:
	lda #0
	sta <TEMP+2		; any = 0
	lda ADV_ROWS
	cmp #27
	bcc @sbf_start
	jmp @sb_tall
@sbf_start:
	; Flat-map fast path (cam_y == 0, brk_yh == 0, kill at y < 0 or y >= 240)
	ldx #7
@sbf_lp:
	lda _brk_vy,x
	cmp #127
	beq @sbf_next
	; X += (x & 1) ? +1 : -1 (clamped at 0)
	txa
	lsr a
	bcc @sbf_left
	inc _brk_xl,x
	bne @sbf_ystep
	inc _brk_xh,x
	jmp @sbf_ystep
@sbf_left:
	lda _brk_xl,x
	bne @sbf_declo
	lda _brk_xh,x
	beq @sbf_ystep
	dec _brk_xh,x
@sbf_declo:
	dec _brk_xl,x
@sbf_ystep:
	lda _brk_vy,x
	cmp #$80
	ror a			; signed dy = vy >> 1
	bmi @sbf_yup
	clc
	adc _brk_yl,x
	bcs @sbf_kill
	cmp #240
	bcs @sbf_kill
	sta _brk_yl,x
	jmp @sbf_grav
@sbf_yup:
	clc
	adc _brk_yl,x
	bcc @sbf_kill
	sta _brk_yl,x
@sbf_grav:
	lda _brk_vy,x
	cmp #16
	beq @sbf_alive
	inc _brk_vy,x
@sbf_alive:
	inc <TEMP+2
	jmp @sbf_next
@sbf_kill:
	lda #127
	sta _brk_vy,x
@sbf_next:
	dex
	bpl @sbf_lp
	lda <TEMP+2
	bne @sbf_done
	sta _brk_active
@sbf_done:
	rts

@sb_tall:
	lda ADV_CAM_Y
	clc
	adc #240
	sta <TEMP+0		; bot_lo
	lda ADV_CAM_Y+1
	adc #0
	sta <TEMP+1		; bot_hi
	ldx #7
@sb_lp:
	lda _brk_vy,x
	cmp #127
	beq @sb_next
	; X += (x & 1) ? +1 : -1 (clamped at 0)
	txa
	lsr a
	bcc @sb_left
	inc _brk_xl,x
	bne @sb_ystep
	inc _brk_xh,x
	jmp @sb_ystep
@sb_left:
	lda _brk_xl,x
	bne @sb_declo
	lda _brk_xh,x
	beq @sb_ystep
	dec _brk_xh,x
@sb_declo:
	dec _brk_xl,x
@sb_ystep:
	; dy = vy >> 1 (signed arithmetic shift right)
	lda _brk_vy,x
	cmp #$80
	ror a
	sta <TEMP+3		; dy_lo
	lda #0
	bit <TEMP+3
	bpl @sb_dypos
	lda #$FF
@sb_dypos:
	sta <TEMP+4		; dy_hi
	clc
	lda _brk_yl,x
	adc <TEMP+3
	sta _brk_yl,x
	lda _brk_yh,x
	adc <TEMP+4
	bmi @sb_kill
	sta _brk_yh,x
	; gravity: if (vy < 16) vy++
	lda _brk_vy,x
	bmi @sb_incvy
	cmp #16
	bcs @sb_chkbot
@sb_incvy:
	clc
	adc #1
	sta _brk_vy,x
@sb_chkbot:
	; if (brk_y >= cam_y + 240) kill
	lda _brk_yh,x
	cmp <TEMP+1
	bcc @sb_alive
	bne @sb_kill
	lda _brk_yl,x
	cmp <TEMP+0
	bcc @sb_alive
@sb_kill:
	lda #127
	sta _brk_vy,x
	jmp @sb_next
@sb_alive:
	inc <TEMP+2
@sb_next:
	dex
	bpl @sb_lp
	lda <TEMP+2
	bne @sb_done
	sta _brk_active
@sb_done:
	rts

ADV_PX          = $7C00 + 0
ADV_PY          = $7C00 + 2
ADV_CRACK_CNT   = $7C00 + 236
ADV_CRACK_C     = $7C00 + 237
ADV_CRACK_R     = $7C00 + 245

; ============================================================================
; BANK11: Fast flat-map tile read: A = col, zp_py = row -> A = arena_map[r*256+c]
; ============================================================================
_fast_flat_tile_b11:
	tay
	lda <_zp_py
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda #0
	sta <PTR
	lda (PTR),y
	ldx #0
	rts

; ============================================================================
; BANK11: Fast flat-map tile write + optional VRAM update (for cld/wtr anim)
;   Inputs: zp_px=col, zp_py=row, zp_st=tile, zp_sx=cam_col, zp_tmp=vpos
;   Updates arena_map[row*256+col] = tile, appends 3 bytes to _vram_buf if visible.
; ============================================================================
_fast_adv_put_cell_b11:
	lda <_zp_py
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda #0
	sta <PTR
	ldy <_zp_px
	lda <_zp_st
	sta (PTR),y
	; visible if (col - cam_col) < 33 && vpos < 93
	tya
	sec
	sbc <_zp_sx
	cmp #33
	bcs @pc_ret
	ldx <_zp_tmp
	cpx #93
	bcs @pc_ret
	; r = row + 3 (ARENA_ROW_OFF)
	lda <_zp_py
	clc
	adc #3
	sta <TEMP+0
	; MSB = ($20 or $24 if col & 32) | (r >> 3)
	lsr a
	lsr a
	lsr a
	ora #$20
	sta <TEMP+1
	tya
	and #$20
	beq @pc_nt0
	lda <TEMP+1
	ora #$04
	sta <TEMP+1
@pc_nt0:
	lda <TEMP+1
	sta _vram_buf,x
	; LSB = ((r & 7) << 5) | (col & 31)
	lda <TEMP+0
	and #$07
	asl a
	asl a
	asl a
	asl a
	asl a
	sta <TEMP+1
	tya
	and #$1F
	ora <TEMP+1
	sta _vram_buf+1,x
	lda <_zp_st
	sta _vram_buf+2,x
	inx
	inx
	inx
	stx <_zp_tmp
@pc_ret:
	rts

; ============================================================================
; BANK11: Fast flat-map slope snap + ladder probe (~200-300 cycles even on slopes!)
;   Performs flat-map 45-deg '/' and '\' slope snapping directly in ASM.
;   Returns A=1 ONLY if player overlaps a ladder tile (falls back to C climb), else A=0.
;   NOTE: PTR aliases TEMP+0..1, so persistent temps use TEMP+2..TEMP+5.
; ============================================================================
_fast_adv_slope_probe_b11:
	lda #0
	sta <PTR
	; 1. Slope check: p_vy[0] >= 0 && rbounds[2] < rbounds[4] && py >= 10
	lda _p_vy
	bpl @sp_vyok
@sp_j_lad:
	jmp @sp_chk_lad
@sp_vyok:
	lda _adv_rbounds+2
	cmp _adv_rbounds+4
	bcs @sp_j_lad
	lda ADV_PY
	sec
	sbc #10			; py + PLR_H(14) - ARENA_Y_TOP(24)
	sta <TEMP+2
	lda ADV_PY+1
	sbc #0
	bmi @sp_j_lad
	cmp #8
	bcs @sp_j_lad
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lda <TEMP+2
	cmp ADV_ROWS
	bcs @sp_j_lad
	sta <TEMP+3		; py_row
	; u2 + 4 = py + 18 (1 byte on flat maps since py <= 217)
	lda ADV_PY
	clc
	adc #18
	sta <TEMP+5		; u2 + 4
	; 1a. Upward slope '/': col = (px + 11) >> 3
	lda _adv_rbounds+2
	cmp _adv_rbounds+3
	bcs @sp_chk_dn
	lda ADV_PX
	clc
	adc #11
	sta <TEMP+2
	lda ADV_PX+1
	adc #0
	cmp #8
	bcs @sp_chk_dn
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	ldy <TEMP+2
	cpy ADV_COLS
	bcs @sp_chk_dn
	lda <TEMP+3
	sta <TEMP+4		; hit_row = py_row
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda (PTR),y
	cmp _adv_rbounds+2
	bcc @sp_up_prev
	cmp _adv_rbounds+3
	bcc @sp_up_snap
@sp_up_prev:
	lda <TEMP+3
	beq @sp_chk_dn
	dec <PTR+1
	dec <TEMP+4
	lda (PTR),y
	cmp _adv_rbounds+2
	bcc @sp_chk_dn
	cmp _adv_rbounds+3
	bcs @sp_chk_dn
@sp_up_snap:
	; subx = (px + 11) & 7; off = (subx >= 5) ? 0 : (7 - subx)
	lda ADV_PX
	clc
	adc #11
	and #$07
	cmp #5
	bcc @sp_up_off
	lda #0
	beq @sp_up_add
@sp_up_off:
	eor #$07		; 7 - subx (since subx in 0..4)
@sp_up_add:
	sta <TEMP+2
	lda <TEMP+4		; hit_row
	asl a
	asl a
	asl a
	clc
	adc #24
	adc <TEMP+2
	sta <TEMP+2		; maxx
	lda <TEMP+5		; u2 + 4
	cmp <TEMP+2
	bcc @sp_chk_dn
	jmp @sp_do_snap
@sp_chk_dn:
	; 1b. Downward slope '\': col = (px + 1) >> 3
	lda _adv_rbounds+3
	cmp _adv_rbounds+4
	bcc @sp_dn_go
	jmp @sp_chk_lad
@sp_dn_go:
	lda ADV_PX
	clc
	adc #1
	sta <TEMP+2
	lda ADV_PX+1
	adc #0
	cmp #8
	bcs @sp_chk_lad
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	ldy <TEMP+2
	cpy ADV_COLS
	bcs @sp_chk_lad
	lda <TEMP+3
	sta <TEMP+4		; hit_row = py_row
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda (PTR),y
	cmp _adv_rbounds+3
	bcc @sp_dn_prev
	cmp _adv_rbounds+4
	bcc @sp_dn_snap
@sp_dn_prev:
	lda <TEMP+3
	beq @sp_chk_lad
	dec <PTR+1
	dec <TEMP+4
	lda (PTR),y
	cmp _adv_rbounds+3
	bcc @sp_chk_lad
	cmp _adv_rbounds+4
	bcs @sp_chk_lad
@sp_dn_snap:
	; subx = (px + 1) & 7; off = (subx <= 1) ? 0 : subx
	lda ADV_PX
	clc
	adc #1
	and #$07
	cmp #2
	bcs @sp_dn_add
	lda #0
@sp_dn_add:
	sta <TEMP+2
	lda <TEMP+4		; hit_row
	asl a
	asl a
	asl a
	clc
	adc #24
	adc <TEMP+2
	sta <TEMP+2		; maxx
	lda <TEMP+5		; u2 + 4
	cmp <TEMP+2
	bcc @sp_chk_lad
@sp_do_snap:
	; adv.py = maxx - 14; p_suby[0]=0; p_vy[0]=0; p_ground[0]=1; p_py[0]=adv.py-cam_y
	lda <TEMP+2
	sec
	sbc #14
	sta ADV_PY
	lda #0
	sta ADV_PY+1
	sta _p_suby
	sta _p_vy
	lda #1
	sta _p_ground
	lda ADV_PY
	sec
	sbc ADV_CAM_Y
	sta _p_py
@sp_chk_lad:
	; 2. Ladder check: !(pad_trig[0] & PAD_A) && rbounds[4] < rbounds[5] && py >= 17
	lda _pad_trig
	and #$01		; PAD_A = 0x01
	beq @sp_lad_ok
@sp_j_miss:
	jmp @sp_miss
@sp_lad_ok:
	lda _adv_rbounds+4
	cmp _adv_rbounds+5
	bcs @sp_j_miss
	lda ADV_PY
	sec
	sbc #17			; py + 7 - ARENA_Y_TOP(24)
	sta <TEMP+2
	lda ADV_PY+1
	sbc #0
	bmi @sp_j_miss
	cmp #8
	bcs @sp_j_miss
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lda <TEMP+2
	sta <TEMP+4		; r_top
	; col = (px + 6) >> 3
	lda ADV_PX
	clc
	adc #6
	sta <TEMP+2
	lda ADV_PX+1
	adc #0
	cmp #8
	bcs @sp_miss
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	ldy <TEMP+2
	cpy ADV_COLS
	bcs @sp_miss
	; Check r_top
	lda <TEMP+4
	cmp ADV_ROWS
	bcs @sp_lad_bot
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda (PTR),y
	cmp _adv_rbounds+4
	bcc @sp_lad_bot
	cmp _adv_rbounds+5
	bcc @sp_hit
@sp_lad_bot:
	; r_bot = (py - 10) >> 3
	lda ADV_PY
	sec
	sbc #10
	sta <TEMP+2
	lda ADV_PY+1
	sbc #0
	bmi @sp_miss
	cmp #8
	bcs @sp_miss
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lda <TEMP+2
	cmp ADV_ROWS
	bcs @sp_miss
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda (PTR),y
	cmp _adv_rbounds+4
	bcc @sp_miss
	cmp _adv_rbounds+5
	bcc @sp_hit
@sp_miss:
	lda #0
	ldx #0
	rts
@sp_hit:
	lda #1
	ldx #0
	rts

; ============================================================================
; BANK11: Fast flat-map Torii right-leg probe (~155 cycles when not near Torii)
;   Inputs: zp_st=rleg[0], zp_sa=rleg[1], zp_sy=rleg[2] (preserves zp_tmp!)
;   Returns A=1 (and zp_subx = hit col) if overlapping a Torii right-leg tile, else A=0.
;   NOTE: PTR aliases TEMP+0..1, so locals use TEMP+2..TEMP+6.
; ============================================================================
_fast_adv_torii_behind_b11:
	; r0 = (py >= 24) ? ((py - 24) >> 3) : 0
	lda ADV_PY
	sec
	sbc #24
	sta <TEMP+2
	lda ADV_PY+1
	sbc #0
	bpl @tb_r0pos
	lda #0
	beq @tb_r0set
@tb_r0pos:
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lda <TEMP+2
@tb_r0set:
	sta <TEMP+3		; r0
	; r1 = (py >= 11) ? ((py - 11) >> 3) : 0, clamped to ADV_ROWS - 1
	lda ADV_PY
	sec
	sbc #11
	sta <TEMP+2
	lda ADV_PY+1
	sbc #0
	bpl @tb_r1pos
	lda #0
	beq @tb_r1set
@tb_r1pos:
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lda <TEMP+2
@tb_r1set:
	cmp ADV_ROWS
	bcc @tb_r1ok
	lda ADV_ROWS
	sec
	sbc #1
@tb_r1ok:
	sta <TEMP+4		; r1
	; c0 = (px >= 4) ? ((px - 4) >> 3) : 0
	lda ADV_PX
	sec
	sbc #4
	sta <TEMP+2
	lda ADV_PX+1
	sbc #0
	bpl @tb_c0pos
	lda #0
	beq @tb_c0set
@tb_c0pos:
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lda <TEMP+2
@tb_c0set:
	sta <TEMP+5		; c0
	; c1 = (px + 17) >> 3, clamped to ADV_COLS - 1
	lda ADV_PX
	clc
	adc #17
	sta <TEMP+2
	lda ADV_PX+1
	adc #0
	cmp #8
	bcs @tb_c1clmp
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lda <TEMP+2
	cmp ADV_COLS
	bcc @tb_c1ok
@tb_c1clmp:
	lda ADV_COLS
	sec
	sbc #1
@tb_c1ok:
	sta <TEMP+6		; c1
	; Scan row r0 (and row r1 if r1 != r0)
	lda #0
	sta <PTR
	lda <TEMP+3
@tb_row:
	clc
	adc #>(_arena_map)
	sta <PTR+1
	ldy <TEMP+5
@tb_col:
	lda (PTR),y
	cmp <_zp_st
	beq @tb_hit
	cmp <_zp_sa
	beq @tb_hit
	cmp <_zp_sy
	beq @tb_hit
	cpy <TEMP+6
	bcs @tb_nextrow
	iny
	bne @tb_col
@tb_nextrow:
	lda <TEMP+3
	cmp <TEMP+4
	beq @tb_miss
	lda <TEMP+4
	sta <TEMP+3
	jmp @tb_row
@tb_hit:
	sty <_zp_subx
	lda #1
	ldx #0
	rts
@tb_miss:
	lda #0
	ldx #0
	rts

; ============================================================================
; BANK11: Fast flat-map Bomb Arrow breakable block destruction (~500 cycles vs ~7550 C)
;   Inputs: zp_st = lo, zp_sa = hi (caller checked lo < hi && adv_brk_by >= 24 && rows <= 26)
;   NOTE: PTR aliases TEMP+0..1, so locals use TEMP+2..TEMP+9.
; ============================================================================
_fast_adv_bomb_brk_b11:
	; cx = adv_brk_bx >> 3
	lda _adv_brk_bx
	sta <TEMP+2
	lda _adv_brk_bx+1
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lda <TEMP+2		; cx
	; c_min = (cx > 0) ? cx - 1 : 0
	beq @bb_cmin0
	sec
	sbc #1
@bb_cmin0:
	sta <TEMP+4		; c_min
	; c_max = (cx + 1 < ADV_COLS) ? cx + 1 : ADV_COLS - 1
	lda <TEMP+2
	clc
	adc #1
	cmp ADV_COLS
	bcc @bb_cmaxok
	lda ADV_COLS
	sec
	sbc #1
@bb_cmaxok:
	sta <TEMP+5		; c_max
	; cy = (adv_brk_by - 24) >> 3
	lda _adv_brk_by
	sec
	sbc #24
	sta <TEMP+2
	lda _adv_brk_by+1
	sbc #0
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lda <TEMP+2		; cy
	; r_min = (cy > 0) ? cy - 1 : 0
	beq @bb_rmin0
	sec
	sbc #1
@bb_rmin0:
	sta <_zp_sx		; rr (starts at r_min)
	; r_max = (cy + 1 < ADV_ROWS) ? cy + 1 : ADV_ROWS - 1
	lda <TEMP+2
	clc
	adc #1
	cmp ADV_ROWS
	bcc @bb_rmaxok
	lda ADV_ROWS
	sec
	sbc #1
@bb_rmaxok:
	sta <TEMP+3		; r_max

	lda #0
	sta <PTR
	sta <TEMP+6		; broke = 0

@bb_rlp:
	lda <_zp_sx
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda <TEMP+4
	sta <_zp_sy		; cc = c_min
@bb_clp:
	ldy <_zp_sy
	lda (PTR),y
	cmp <_zp_st
	bcc @bb_jcnext
	cmp <_zp_sa
	bcc @bb_hit
@bb_jcnext:
	jmp @bb_cnext
@bb_hit:
	; Found breakable tile in [lo, hi)!
	ldx ADV_CRACK_CNT
	cpx #5
	bcc @bb_qok
	jmp @bb_finish
@bb_qok:
	; q = (t - lo) & 3
	sec
	sbc <_zp_st
	and #$03
	sta <TEMP+9		; q
	; c0 = cc - ((q & 1) && cc > 0)
	tya
	lsr <TEMP+9		; C = q & 1, TEMP+9 = q >> 1
	bcc @bb_c0ok
	beq @bb_c0ok
	sec
	sbc #1
@bb_c0ok:
	sta <TEMP+8		; c0
	; r0 = rr - ((q & 2) && rr > 0)
	lda <_zp_sx
	lsr <TEMP+9		; C = (q & 2) != 0
	bcc @bb_r0ok
	beq @bb_r0ok
	sec
	sbc #1
@bb_r0ok:
	sta <TEMP+7		; r0

	; Clear 2x2 cells (r0..r0+1, c0..c0+1)
	sta <_zp_py		; qr = r0
	clc
	adc #2
	sta <_zp_suby		; r0 + 2
	lda <TEMP+8
	clc
	adc #2
	sta <_zp_subx		; c0 + 2
@bb_qrlp:
	lda <_zp_py
	cmp <_zp_suby
	bcs @bb_spawn
	cmp ADV_ROWS
	bcs @bb_spawn
	clc
	adc #>(_arena_map)
	sta <PTR+1
	ldy <TEMP+8		; qc = c0
@bb_qclp:
	cpy <_zp_subx
	bcs @bb_qrnext
	cpy ADV_COLS
	bcs @bb_qrnext
	lda (PTR),y
	cmp <_zp_st
	bcc @bb_qcnext
	cmp <_zp_sa
	bcs @bb_qcnext
	lda #0			; TILE_EMPTY
	sta (PTR),y
	ldx ADV_CRACK_CNT
	cpx #8
	bcs @bb_qcnext
	tya
	sta ADV_CRACK_C,x
	lda <_zp_py
	sta ADV_CRACK_R,x
	inc ADV_CRACK_CNT
@bb_qcnext:
	iny
	bne @bb_qclp
@bb_qrnext:
	inc <_zp_py
	bne @bb_qrlp

@bb_spawn:
	; Choose slot 0..3 if brk_vy[0..3] are all 127, else 4..7
	ldx #0
	lda #127
	cmp _brk_vy+0
	bne @bb_slot4
	cmp _brk_vy+1
	bne @bb_slot4
	cmp _brk_vy+2
	bne @bb_slot4
	cmp _brk_vy+3
	beq @bb_slotok
@bb_slot4:
	ldx #4
@bb_slotok:
	; bx = (c0 << 3)
	lda #0
	sta <TEMP+9
	lda <TEMP+8
	asl a
	rol <TEMP+9
	asl a
	rol <TEMP+9
	asl a
	rol <TEMP+9
	sta <_zp_px		; bx_lo
	lda <TEMP+9
	sta <_zp_tmp		; bx_hi
	; bx + 8 -> TEMP+2 / TEMP+9
	lda <_zp_px
	clc
	adc #8
	sta <TEMP+2		; bx8_lo
	lda <_zp_tmp
	adc #0
	sta <TEMP+9		; bx8_hi
	; by = (r0 << 3) + 24 (<= 224 on flat maps -> yh = 0)
	lda <TEMP+7
	asl a
	asl a
	asl a
	clc
	adc #24
	tay			; by_top
	clc
	adc #8			; A = by_bot
	; Write all 4 chunks unrolled!
	sta _brk_yl+2,x
	sta _brk_yl+3,x
	tya
	sta _brk_yl+0,x
	sta _brk_yl+1,x
	lda #0
	sta _brk_yh+0,x
	sta _brk_yh+1,x
	sta _brk_yh+2,x
	sta _brk_yh+3,x
	lda <_zp_px
	sta _brk_xl+0,x
	sta _brk_xl+2,x
	lda <_zp_tmp
	sta _brk_xh+0,x
	sta _brk_xh+2,x
	lda <TEMP+2
	sta _brk_xl+1,x
	sta _brk_xl+3,x
	lda <TEMP+9
	sta _brk_xh+1,x
	sta _brk_xh+3,x
	lda #$F8		; -8
	sta _brk_vy+0,x
	sta _brk_vy+1,x
	lda #$FB		; -5
	sta _brk_vy+2,x
	sta _brk_vy+3,x
	lda #2			; 2 = freshly spawned (defer first physics step to next frame)
	sta _brk_active
	sta <TEMP+6		; broke = 1
	; Restore PTR+1 for outer row rr
	lda <_zp_sx
	clc
	adc #>(_arena_map)
	sta <PTR+1

@bb_cnext:
	lda <_zp_sy
	cmp <TEMP+5
	bcs @bb_rnext
	inc <_zp_sy
	jmp @bb_clp
@bb_rnext:
	lda <_zp_sx
	cmp <TEMP+3
	bcs @bb_finish
	inc <_zp_sx
	jmp @bb_rlp
@bb_finish:
	lda <TEMP+6
	beq @bb_ret
	lda _shake_tmr
	cmp #6
	bcs @bb_ret
	lda #6
	sta _shake_tmr
@bb_ret:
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
