; Startup code for cc65 and Shiru's NES library (BOWKAI)
; based on code by Groepaz/Hitmen <groepaz@gmx.net>, Ullrich von Bassewitz <uz@cc65.org>

	USE_NESLIB_EXTRAS = 1

	.export _exit,__STARTUP__:absolute=1
	.export _mmc1_set_bank,_mmc1_set_chr1,_mmc3_set_r2,_mmc3_set_r4,_bank_smoke_oam,_bank_tall_scroll,_bank_adv_actors,_bank_bot_update,_bank_adv_clouds,_bank_call_b11,_bank_call_b13,_bank_call_b9,_bank_step_ninjas_b6,_bank_adv_geysers_b14,_bank_hurt_player,_bank_arena_load,_bank_arena_restore,_fast_adv_boss48_oam_b11,_fast_kt_draw_b11,_fast_kt_step_b11,_fast_adv_pcloud_oam_b11,_fast_adv_step_brk_b11,_fast_adv_draw_brk_b2,_fast_adv_pt_oam_b2,_fast_adv_en_oam_b2,_fast_adv_pup_oam_b9,_fast_adv_oni_oam_b9,_fast_adv_hud_b9,_fast_adv_arr_oam_b2,_fast_flat_tile_b11,_fast_adv_put_cell_b11,_fast_adv_wtr_step_b11,_fast_adv_wf_b11,_fast_adv_slope_probe_b1,_fast_adv_arrows_pass_b1,_fast_adv_torii_behind_b2,_fast_adv_bomb_brk_b11,_adv_clouds_oam_b10,_adv_nj_fill_b10,_bg_find_floor_b10,_adv_slope_ladder_probe_b10,_fast_vfx,_arrow_vfx,_fast_burst_16_b3,_fast_burst_32_b3,_fast_spec_arrows_b3,_fast_puffs_oam_b3,_fast_tall_clip_oam_b2,_fast_oam_hide_b2,_fast_pup_banner_b2,_fast_archer_full_b2,_fast_n_tile_b6,_fast_ninja_step_b6,_fast_ninja_tick_b6,_fast_spider_step_b6,_fast_b13_tile_at,_fast_b13_plr_tiles,_fast_b13_step_ent,_fast_b13_step_plats,_fast_b13_step_icicles,_fast_b13_oam,_fast_b13_find_tile,_fast_b13_springs_step,_fast_b13_portal_oam,_fast_b13_springs_oam,_fast_b13_drill_open,_fast_tall_stream_col_b5,_fast_tall_stream_row_b5
	.export _OAM_BUF,_arena_map,_col_at_px,_fast_col,_fast_col_samey,_fast_col_arrow,_fast_spr,_fast_archer_oam,_fast_arrows_oam,_fast_particles_oam,_fast_step_particles,_fast_particle,_fast_move_4_4,_fast_move_x,_fast_move_y,_fast_plr_save,_fast_arrow_hit,_fast_arrow_pickup,_fast_dec_timers,_fast_arrow_load,_fast_arrow_save,_fast_arrow_clash,_fast_adv_col,_fast_adv_col_tall,_fast_adv_col_stream,_fast_adv_boss_oam,_fast_adv_copy_run,_fast_adv_col_run,_fast_boss_proj_oam,_fast_boss_proj_step,_adv_draw_hud_b1,_fast_adv_arrow_step,_fast_adv_arrow_en_hit,_fast_adv_sync_screen,_fast_adv_plr_post_b1,_fast_adv_portal_chk_b1,_fast_adv_flush_crack_q_b1,_fast_adv_gnd_still_b1,_fast_adv_stuck_b1
	.exportzp _spr_idx,_zp_sx,_zp_sy,_zp_st,_zp_sa,_zp_px,_zp_py,_zp_subx,_zp_suby,_zp_vx,_zp_vy,_zp_tmp,_zp_i
	.exportzp _mmc1_bank,_adv_sp_idx,_adv_sp_x,_adv_sp_c,_nmi_cnt
	.import initlib,push0,popa,popax,_main,zerobss,copydata
	.import _p_alive,_p_invuln,_p_px,_p_py,_p_ammo,_p_dash,_p_catch,_p_drop,_p_dash_cd,_p_tap_tmr,_p_duck,_p_cloak,_p_portal_cd
	.import _p_draw,_p_facing,_p_aim,_p_ground,_p_wall,_p_vx,_p_anim,_p_shield,_p_wings,_winner_id,_adv_hero
	.import _a_state,_a_px,_a_py,_a_subx,_a_suby,_a_vx,_a_vy,_a_grace,_a_age,_a_kind,_a_owner,_a_dir,_a_bounce,_frame_cnt
	.import _pt_tmr,_pt_x,_pt_y,_pt_tile,_pt_pal
	.export _adv_tile_col_fast,_adv_empty_tile_rc,_adv_geysers_b14,_fast_step_oni_b14,_fast_adv_enemies_b5,_fast_adv_hazards_b5,_fast_aim_8way_b5,_fast_adv_pickups_b5,_tall_store_scroll_b5,_adv_str_copy_fixed
	.import _adv_c_cols,_adv_c_lock,_adv_c_bcol,_adv_c_rows,_adv_custom_chr,_adv_rbounds
	.import _adv_ax,_adv_ay,_adv_pwx,_adv_pwy,_smoke_step_oam_b3,_adv_step_enemies_boss_b5,_bot_update_all_b6,_adv_b11_dispatch,_adv_b13_dispatch,_adv_b9_dispatch,_adv_step_oni_b14,_puff_tmr,_puff_x,_puff_y,_puff_pal,_game_mode,_game_state,_br_active_cnt,_br_tmr,_br_x,_br_y
	.import _p_arrtype,_p_spec_cnt,_pup_msg_tmr,_adv_arr_type,_adv_arr_cnt,_adv_arr_sel
	.import _adv_pcloud_xl,_adv_pcloud_xh,_adv_pcloud_y,_adv_pcloud_kind
	.import _brk_xl,_brk_xh,_brk_yl,_brk_yh,_brk_vy,_brk_active
	.import _p_vy,_p_subx,_p_suby,_pad_cur,_pad_trig,_vram_buf,_adv_brk_bx,_adv_brk_by,_shake_tmr
	.import _adv_b13_mask,_adv_on_ice,_ah2_active,_ah2_x,_ah2_y,_ah2_vx,_ah2_minx,_ah2_maxx,_ah_mode,_ah_wait,_fb_tick,_fb_tick2,_adv_chk3_x,_adv_chk3_y,_adv_chk3_hit,_crys_tmr,_fb_off
	.import _ic_cnt,_ic_c,_ic_r,_ic_dy,_ic_st,_p_coyote,_p_airjump,_bank_sfx,_adv_hurt_player_b1,_adv_step_ninjas_b6,_load_arena_b3,_restore_banner_area_b3,_hud_dirty
	.import _adv_spr_lock,_b13_spr_cnt,_b13_spr_c,_b13_spr_r,_b13_spr_d,_adv_str_bank,_adv_str_buf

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
_adv_sp_idx:		.res 1		; bit 7 = flat HUD split, bit 6 = tall HUD MMC3 IRQ split, bit 0 = slot
_adv_sp_x:		.res 2		; double-buffered split X low byte
_adv_sp_c:		.res 2		; double-buffered split NT bit (0/1)
_irq_phase:		.res 1		; 0 = scanline-23 HUD split, 1 = row-29 wrap split
_irq_nn:		.res 1		; (PPU_CTRL_VAR & 1) << 2 ($00=$2000, $04=$2400)
_irq_sy:		.res 1		; playfield split Y (0..238)
_irq_vlo:		.res 1		; ((irq_sy & $F8) << 2) | (SCROLL_X >> 3)
_irq_xhi:		.res 1		; SCROLL_X >> 3
_irq_rem:		.res 1		; scanlines until row-29 wrap (0 = none)
_irq_sx:		.res 1		; latched SCROLL_X for current frame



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
	cli				; allow MMC3 scanline IRQs (only fires when NMI arms $E001)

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

; Copy `A` bytes from (_zp_sx/_zp_sy) in `_adv_str_bank` into `_adv_str_buf`, restoring `_mmc1_bank`.
_adv_str_copy_fixed:
	sta <TEMP+0
	lda <_mmc1_bank
	pha
	lda _adv_str_bank
	jsr _mmc1_set_bank
	ldy <TEMP+0
	dey
@scf_lp:
	lda (_zp_sx),y
	sta _adv_str_buf,y
	dey
	bpl @scf_lp
	pla
	jmp _mmc1_set_bank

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

_bank_call_b9:
	tay
	lda <_mmc1_bank
	pha
	lda #9
	jsr _mmc1_set_bank
	tya
	jsr _adv_b9_dispatch
	jmp _bank_tramp_ret

_bank_step_ninjas_b6:
	lda <_mmc1_bank
	pha
	lda #6
	jsr _mmc1_set_bank
	jsr _adv_step_ninjas_b6
	jmp _bank_tramp_ret
_bank_adv_geysers_b14:
	lda <_mmc1_bank
	pha
	lda #14
	jsr _mmc1_set_bank
	jsr _adv_geysers_b14
	jmp _bank_tramp_ret
_bank_hurt_player:
	tay
	lda <_mmc1_bank
	pha
	lda #1
	jsr _mmc1_set_bank
	tya
	jsr _adv_hurt_player_b1
	jmp _bank_tramp_ret
_bank_arena_load:
	tay
	lda <_mmc1_bank
	pha
	lda #3
	jsr _mmc1_set_bank
	tya
	jsr _load_arena_b3
	jmp _bank_tramp_ret
_bank_arena_restore:
	tay
	lda <_mmc1_bank
	pha
	lda #3
	jsr _mmc1_set_bank
	tya
	jsr _restore_banner_area_b3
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
	lda _adv_c_cols
	cmp #65
	bcc @s64
	cmp #97
	bcc @s96
	lda #128
	bne @set_st
@s96:
	lda #96
	bne @set_st
@s64:
	lda #64
@set_st:
	sta <TEMP+0
	ldy #0
@loop:
	lda (_zp_sx),y
	sta (_zp_st),y
	lda <_zp_sx
	clc
	adc <TEMP+0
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
	bcc adv_c_chk_crk
	cpx _adv_rbounds+1
	bcc adv_c_oneway
	cpx _adv_rbounds+2
	bcs adv_c_hi_ice
	lda #3
	bne adv_c_ret_a
adv_c_hi_ice:
	cmp #7                  ; Bank 51 Ice Biome: 0xB4..0xBD = solid 2x2 Slippery Ice / Frozen Lake / Ice-Top
	bne adv_c_empty
	cpx #$B4
	bcc adv_c_empty
	cpx #$BE
	bcc adv_c_solid
	bcs adv_c_empty
adv_c_chk_crk:
	cpx #$69
	bcc adv_c_solid
	lda #5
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

; ASM entry: A = row, Y = col. Preserves Y and PTR; falls into _adv_empty_tile_rc.
_adv_empty_tile_ay:
	and #1
	asl a
	sta <TEMP+0
	tya
	and #1
	ora <TEMP+0
; unsigned char __fastcall__ adv_empty_tile_rc(unsigned char rc);
; Input: A = ((row & 1) << 1) | (col & 1). Preserves Y and PTR.
; Returns $C4 | (A & 3) when Hell custom CHR (adv_custom_chr & 8), else 0.
_adv_empty_tile_rc:
	pha
	lda _adv_custom_chr
	and #8
	beq @aet_zero
	ldx #0
	pla
	and #3
	ora #$C4
	rts
@aet_zero:
	pla
	ldx #0
	lda #0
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
	jmp _adv_tile_col_fast
@ret_solid:
	lda #4
	ldx #0
	rts
@ret_empty:
	lda #0
	ldx #0
	rts

; Tall sprite HUD (_adv_draw_hud_b1) lives in BANK14 to preserve PRG1 headroom.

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
	; Precompute terrain collision class c1 = adv_col_at(adv_ax[y], adv_ay[y]) -> _zp_sa!
	; Preserves X=idx, Y=idx*2 via _zp_i (already set to idx).
	lda _adv_ay,y
	sta <_zp_sy
	lda _adv_ay+1,y
	sta <_zp_st
	lda #0
	sta <PTR+1
	lda _adv_ax,y
	ldx _adv_ax+1,y
	ldy ADV_ROWS
	cpy #27
	bcc @as_cflat
	jsr _fast_adv_col_tall
	jmp @as_cdone
@as_cflat:
	jsr _fast_adv_col
@as_cdone:
	sta <_zp_sa         ; return terrain col class in _zp_sa!
	lda #0
	ldx <PTR+1
	beq @as_t0
	lda (PTR),y
@as_t0:
	sta <_zp_st         ; return raw tile byte in _zp_st!
	ldx #0
	lda #1
	rts
@oob:
	lda #0
	sta _a_state,x
	ldx #0
	rts

; unsigned char __fastcall__ fast_adv_plr_post_b1(void);
; BANK1: fast ASM player safe-ledge save + 3-point spike collision check (~250 cyc vs ~1300 in C).
; Returns 1 if player hit a spike (caller calls adv_hurt_player_b1), else 0.
ADV_SAFE_X      = $7C00 + 8
ADV_SAFE_Y      = $7C00 + 10

b1_pprobe:
	; Input: A = dx (0..15), Y = dy (0..15). Returns collision class in A.
	clc
	adc ADV_PX
	pha
	lda ADV_PX+1
	adc #0
	tax
	tya
	clc
	adc ADV_PY
	sta <_zp_sy
	lda ADV_PY+1
	adc #0
	sta <_zp_st
	pla
	ldy ADV_ROWS
	cpy #27
	bcc @b1_pp_flat
	jmp _fast_adv_col_tall
@b1_pp_flat:
	jmp _fast_adv_col

_fast_adv_plr_post_b1:
	; do_safe = (p_ground[0] != 0 && boss_lock == 0 && (frame_cnt & 3) == 0)
	lda #0
	sta <TEMP+4
	lda _p_ground
	beq @pp_nosafe
	lda ADV_BOSS_LOCK
	bne @pp_nosafe
	lda _frame_cnt
	and #3
	bne @pp_nosafe
	inc <TEMP+4
@pp_nosafe:
	lda _p_invuln
	beq @pp_run
	lda <TEMP+4
	bne @pp_run
	lda #0
	ldx #0
	rts
@pp_run:
	lda #3
	ldy #12                 ; PLR_H - 2
	jsr b1_pprobe
	sta <TEMP+2             ; c1
	lda #8                  ; PLR_W - 4
	ldy #12
	jsr b1_pprobe
	sta <TEMP+3             ; c2
	lda <TEMP+4
	beq @pp_chk_sp
	lda <TEMP+2
	cmp #3                  ; COL_SPIKE
	beq @pp_chk_sp
	lda <TEMP+3
	cmp #3
	beq @pp_chk_sp
	lda #6
	ldy #15                 ; PLR_H + 1
	jsr b1_pprobe
	cmp #4                  ; COL_SOLID
	bcc @pp_chk_sp
	lda ADV_PX
	sta ADV_SAFE_X
	lda ADV_PX+1
	sta ADV_SAFE_X+1
	lda ADV_PY
	sta ADV_SAFE_Y
	lda ADV_PY+1
	sta ADV_SAFE_Y+1
@pp_chk_sp:
	lda _p_invuln
	bne b1_pp_ret0
	lda <TEMP+2
	cmp #3
	beq b1_pp_ret1
	lda <TEMP+3
	cmp #3
	beq b1_pp_ret1
	lda #6                  ; PLR_W >> 1
	ldy #3
	jsr b1_pprobe
	cmp #3
	beq b1_pp_ret1
b1_pp_ret0:
	lda #0
	ldx #0
	rts
b1_pp_ret1:
	lda #1
	ldx #0
	rts

; unsigned char __fastcall__ fast_adv_portal_chk_b1(void);
; BANK1: checks if adv.px + 256 >= (adv.cols << 3) and any of 3 mid-body points is COL_PORTAL (1).
_fast_adv_portal_chk_b1:
	lda ADV_COLS
	asl a
	sta <TEMP+2
	lda #0
	rol a
	asl <TEMP+2
	rol a
	asl <TEMP+2
	rol a
	sta <TEMP+3             ; TEMP+2..3 = adv.cols << 3
	lda ADV_PX+1
	clc
	adc #1                  ; high byte of adv.px + 256
	cmp <TEMP+3
	bcc b1_pp_ret0
	bne @pt_in
	lda ADV_PX
	cmp <TEMP+2
	bcc b1_pp_ret0
@pt_in:
	lda #6                  ; PLR_W >> 1
	ldy #7                  ; PLR_H >> 1
	jsr b1_pprobe
	cmp #1                  ; COL_PORTAL
	beq b1_pp_ret1
	lda #6                  ; upper body (catches floor-2 portals even if 1x1)
	ldy #2
	jsr b1_pprobe
	cmp #1
	beq b1_pp_ret1
	lda #2
	ldy #7
	jsr b1_pprobe
	cmp #1
	beq b1_pp_ret1
	lda #9                  ; PLR_W - 3
	ldy #7
	jsr b1_pprobe
	cmp #1
	beq b1_pp_ret1
	jmp b1_pp_ret0

; unsigned char __fastcall__ fast_adv_flush_crack_q_b1(unsigned char vpos);
; BANK1: fast flat-map crack_q nametable flush (up to 4 tiles/frame in ~200 cyc vs ~3340 in C).
_fast_adv_flush_crack_q_b1:
	tax                     ; X = vpos
	; cam_col = adv.cam_x >> 3
	lda ADV_CAM_X+1
	sta <TEMP+2
	lda ADV_CAM_X
	lsr <TEMP+2
	ror a
	lsr <TEMP+2
	ror a
	lsr <TEMP+2
	ror a
	sta <TEMP+2             ; TEMP+2 = cam_col
@fcq_lp:
	cpx #10                 ; vpos <= 9
	bcs @fcq_done
	ldy ADV_CRACK_CNT
	beq @fcq_done
	dey
	sty ADV_CRACK_CNT
	lda ADV_CRACK_C,y
	sta <TEMP+3             ; qc
	clc
	adc #1
	sec
	sbc <TEMP+2             ; qc + 1 - cam_col
	cmp #35                 ; visible within 34 cols
	bcs @fcq_lp
	lda ADV_CRACK_R,y       ; cr
	sta <TEMP+4
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda #0
	sta <PTR
	ldy <TEMP+3
	lda (PTR),y
	sta <TEMP+5             ; tile byte
	lda <TEMP+4
	clc
	adc #3                  ; r = cr + ARENA_ROW_OFF
	sta <TEMP+4
	lsr a
	lsr a
	lsr a
	ora #$20
	sta <TEMP+6
	lda <TEMP+3
	and #$20
	beq @fcq_nt0
	lda <TEMP+6
	ora #$04
	sta <TEMP+6
@fcq_nt0:
	lda <TEMP+6
	sta _vram_buf,x
	lda <TEMP+4
	and #$07
	asl a
	asl a
	asl a
	asl a
	asl a
	sta <TEMP+6
	lda <TEMP+3
	and #$1F
	ora <TEMP+6
	sta _vram_buf+1,x
	lda <TEMP+5
	sta _vram_buf+2,x
	inx
	inx
	inx
	bne @fcq_lp
@fcq_done:
	txa
	ldx #0
	rts

; unsigned char __fastcall__ fast_adv_gnd_still_b1(void);
; BANK1: fast grounded vertical check when gnd==1, vy==0, suby==0, p_drop==0, dash==0.
; Verifies (adv.py + PLR_H) is tile-aligned and left/right foot rests on COL_SOLID(>=4) or COL_ONEWAY(2).
_fast_adv_gnd_still_b1:
	lda ADV_PY
	clc
	adc #14                 ; PLR_H (ARENA_Y_TOP=24 is multiple of 8)
	and #7
	bne b1_gs_no
	lda #1
	ldy #14
	jsr b1_pprobe
	cmp #4
	bcs b1_gs_yes
	cmp #2
	beq b1_gs_yes
	lda #10                 ; PLR_W - 2
	ldy #14
	jsr b1_pprobe
	cmp #4
	bcs b1_gs_yes
	cmp #2
	beq b1_gs_yes
b1_gs_no:
	lda #0
	ldx #0
	rts
b1_gs_yes:
	lda #1
	ldx #0
	rts

; unsigned char __fastcall__ fast_adv_stuck_b1(unsigned char idx);
; BANK1: fast non-Bomb stuck arrow age + 30Hz offscreen/age cull + player pickup check (~35 cyc vs ~450 in C).
; Returns 0 = still stuck, 1 = freed (offscreen or age>=240), 2 = picked up by player.
_fast_adv_stuck_b1:
	tax
	ldy _a_age,x
	cpy #255
	beq @ast_noinc
	iny
	tya
	sta _a_age,x
@ast_noinc:
	txa
	eor _frame_cnt
	and #1
	beq @ast_even
	lda #0
	ldx #0
	rts
@ast_even:
	lda _a_age,x
	cmp #240
	bcc @ast_ageok
	jmp @ast_cull
@ast_ageok:
	txa
	asl a
	tay
	; Check (ax + 8 - ADV_CAM_X) >= 272
	lda _adv_ax,y
	clc
	adc #8
	sec
	sbc ADV_CAM_X
	sta <TEMP+0
	lda _adv_ax+1,y
	adc #0
	sbc ADV_CAM_X+1
	beq @ast_xok
	cmp #1
	bne @ast_cull
	lda <TEMP+0
	cmp #16
	bcs @ast_cull
@ast_xok:
	; Check (ay - ADV_CAM_Y) >= 240
	lda _adv_ay,y
	sec
	sbc ADV_CAM_Y
	sta <TEMP+0
	lda _adv_ay+1,y
	sbc ADV_CAM_Y+1
	bne @ast_cull
	lda <TEMP+0
	cmp #240
	bcs @ast_cull
	; Check player pickup: _p_alive && _p_ammo < 3 && (ax+10-ADV_PX) <= 30 && (ay+4-ADV_PY) < 23
	lda _p_alive
	beq @ast_keep
	lda _p_ammo
	cmp #3
	bcs @ast_keep
	lda _adv_ax,y
	clc
	adc #10
	sec
	sbc ADV_PX
	sta <TEMP+0
	lda _adv_ax+1,y
	adc #0
	sbc ADV_PX+1
	bne @ast_keep
	lda <TEMP+0
	cmp #31
	bcs @ast_keep
	lda _adv_ay,y
	clc
	adc #4
	sec
	sbc ADV_PY
	sta <TEMP+0
	lda _adv_ay+1,y
	adc #0
	sbc ADV_PY+1
	bne @ast_keep
	lda <TEMP+0
	cmp #23
	bcs @ast_keep
	lda #0
	sta _a_state,x
	ldx #0
	lda #2
	rts
@ast_cull:
	lda #0
	sta _a_state,x
	ldx #0
	lda #1
	rts
@ast_keep:
	lda #0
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
	cmp #7
	beq @eh_oni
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
@eh_oni:
	lda <TEMP+0
	sec
	sbc ADV_EN_X,y
	sta <_zp_tmp
	lda <TEMP+1
	sbc ADV_EN_X+1,y
	bne @eh_next
	lda <_zp_tmp
	cmp #30
	bcs @eh_next
	lda <TEMP+2
	sec
	sbc ADV_EN_Y,y
	sta <_zp_tmp
	lda <TEMP+3
	sbc ADV_EN_Y+1,y
	bne @eh_next
	lda <_zp_tmp
	cmp #32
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

; ============================================================================
; BANK1: Fast ASM multi-arrow loop driver (~80-450 cyc for all 8 slots vs ~4500 C!)
; unsigned char __fastcall__ fast_adv_arrows_pass_b1(unsigned char start_i);
; ============================================================================
_fast_adv_arrows_pass_b1:
	sta <TEMP+10
@aap_lp:
	ldx <TEMP+10
	cpx #8
	bcc @aap_in
	lda #0
	ldx #0
	rts
@aap_in:
	lda _a_state,x
	bne @aap_act
@aap_jnx0:
	jmp @aap_nx
@aap_act:
	cmp #2
	bne @aap_fly
	lda _a_kind,x
	cmp #1			; ARR_BOMB
	bne @aap_st_nb
	stx <_zp_i
	lda #1
	ldx #0
	rts
@aap_st_nb:
	lda #1
	sta <_zp_suby
	txa
	jsr _fast_adv_stuck_b1
	beq @aap_jnx0
	sta <_zp_px
	ldx <TEMP+10
	stx <_zp_i
	lda #2
	ldx #0
	rts

@aap_fly:
	txa
	asl a
	tay
	lda _adv_ax,y
	sta <_zp_px
	lda _adv_ax+1,y
	sta <_zp_py
	lda _adv_ay,y
	sta <_zp_vx
	lda _adv_ay+1,y
	sta <_zp_vy
	txa
	jsr _fast_adv_arrow_step
	beq @aap_jnx0
	ldx <TEMP+10
	lda _a_owner,x
	beq @aap_plr
	txa
	asl a
	tay
	lda _adv_ax,y
	sec
	sbc ADV_PX
	sta <_zp_tmp
	lda _adv_ax+1,y
	sbc ADV_PX+1
	bne @aap_en_ter
	lda <_zp_tmp
	cmp #13
	bcc @aap_r3_near
@aap_en_ter:
	lda <_zp_sa
	cmp #2			; COL_ONEWAY (2)
	bcc @aap_jnx1
	lda #0
	sta _a_state,x
@aap_jnx1:
	jmp @aap_nx
@aap_r3_near:
	stx <_zp_i
	lda #3
	ldx #0
	rts

@aap_plr:
	lda ADV_BOSS_LOCK
	bne @aap_r3_near
	lda _p_catch
	beq @aap_ncatch
	lda _a_grace,x
	bne @aap_ncatch
	lda _a_kind,x
	cmp #4
	bne @aap_cchk
	lda _a_bounce,x
	cmp #2
	beq @aap_ncatch
@aap_cchk:
	txa
	asl a
	tay
	lda _adv_ax,y
	sec
	sbc ADV_PX
	sta <_zp_tmp
	lda _adv_ax+1,y
	sbc ADV_PX+1
	bne @aap_ncatch
	lda <_zp_tmp
	cmp #13
	bcc @aap_r3_near
@aap_ncatch:
	lda _a_kind,x
	cmp #4
	bne @aap_enh
	lda _a_bounce,x
	cmp #2
	bne @aap_enh
	lda <_zp_sa
	cmp #4
	bcc @aap_enh
	lda <_zp_st
	cmp #$1D
	beq @aap_r3_near
	cmp #$8C
	beq @aap_r3_near
	bne @aap_jnx1
@aap_enh:
	txa
	jsr _fast_adv_arrow_en_hit
	cmp #$FF
	beq @aap_ter
	sta <_zp_px
	ldx <TEMP+10
	stx <_zp_i
	lda #4
	ldx #0
	rts
@aap_ter:
	ldx <TEMP+10
	lda <_zp_sa
	cmp #2			; COL_ONEWAY (2)
	bcs @aap_ret3
	lda _a_kind,x
	cmp #4
	bne @aap_chk_lsr
	lda _a_bounce,x
	cmp #2
	beq @aap_ret3
	bne @aap_nx
@aap_chk_lsr:
	cmp #3
	bne @aap_nx
	lda _a_bounce,x
	beq @aap_nx
	lda _adv_custom_chr
	beq @aap_nx
	lda <_zp_st
	cmp _adv_rbounds+2
	bcc @aap_lsr_ice
	cmp _adv_rbounds+4
	bcc @aap_ret3
@aap_lsr_ice:
	lda _adv_custom_chr
	cmp #7
	bne @aap_nx
	lda <_zp_st
	cmp #$BE
	beq @aap_ret3
	cmp #$BF
	beq @aap_ret3
@aap_nx:
	inc <TEMP+10
	jmp @aap_lp
@aap_ret3:
	stx <_zp_i
	lda #3
	ldx #0
	rts

; ============================================================================
; BANK1: In-bank 45-deg slope snapper + ladder overlap probe (0 bank switches!)
; Returns A=1 ONLY if player overlaps a ladder tile (falls back to BANK11 C climb).
; ============================================================================
_fast_adv_slope_probe_b1:
	lda _p_vy
	bpl @sp1_vyok
@sp1_j_lad:
	jmp @sp1_chk_lad
@sp1_vyok:
	lda _adv_rbounds+2
	cmp _adv_rbounds+4
	bcs @sp1_j_lad
	lda ADV_PY
	sec
	sbc #10
	sta <TEMP+2
	lda ADV_PY+1
	sbc #0
	bmi @sp1_j_lad
	cmp #8
	bcs @sp1_j_lad
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lda <TEMP+2
	cmp ADV_ROWS
	bcs @sp1_j_lad
	sta <TEMP+3
	lda ADV_PY
	clc
	adc #21			; +7px snap margin below feet keeps fast 45-deg ice slides glued across seams
	sta <_zp_sx
	lda ADV_PY+1
	adc #0
	sta <_zp_sy
	lda _adv_rbounds+2
	cmp _adv_rbounds+3
	bcs @sp1_chk_dn
	lda ADV_PX
	clc
	adc #11
	sta <TEMP+2
	lda ADV_PX+1
	adc #0
	cmp #8
	bcs @sp1_chk_dn
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	ldy <TEMP+2
	cpy ADV_COLS
	bcs @sp1_chk_dn
	lda <TEMP+3
	sta <TEMP+4
	jsr b1_set_row_ptr
	lda (PTR),y
	jsr @sp1_is_up
	bcs @sp1_up_snap
	lda <TEMP+3
	beq @sp1_up_p1
	dec <TEMP+4
	lda <TEMP+4
	jsr b1_set_row_ptr
	lda (PTR),y
	jsr @sp1_is_up
	bcs @sp1_up_snap
@sp1_up_p1:
	lda <TEMP+3
	clc
	adc #1
	cmp ADV_ROWS
	bcs @sp1_chk_dn
	sta <TEMP+4
	jsr b1_set_row_ptr
	lda (PTR),y
	jsr @sp1_is_up
	bcc @sp1_chk_dn
@sp1_up_snap:
	lda ADV_PX
	clc
	adc #11
	and #$07
	ldx <TEMP+5
	cpx #$BE
	beq @sp1_up_off		; Ice slope: exact linear 45-deg surface (zero stair-step shelf!)
	cmp #5
	bcc @sp1_up_off
	lda #0
	beq @sp1_up_add
@sp1_up_off:
	eor #$07
@sp1_up_add:
	jsr @sp1_calc_maxx
	bcs @sp1_do_snap
@sp1_chk_dn:
	lda _adv_rbounds+3
	cmp _adv_rbounds+4
	bcc @sp1_dn_go
@sp1_j_lad2:
	jmp @sp1_chk_lad
@sp1_dn_go:
	lda ADV_PX
	clc
	adc #1
	sta <TEMP+2
	lda ADV_PX+1
	adc #0
	cmp #8
	bcs @sp1_j_lad2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	ldy <TEMP+2
	cpy ADV_COLS
	bcs @sp1_j_lad2
	lda <TEMP+3
	sta <TEMP+4
	jsr b1_set_row_ptr
	lda (PTR),y
	jsr @sp1_is_dn
	bcs @sp1_dn_snap
	lda <TEMP+3
	beq @sp1_dn_p1
	dec <TEMP+4
	lda <TEMP+4
	jsr b1_set_row_ptr
	lda (PTR),y
	jsr @sp1_is_dn
	bcs @sp1_dn_snap
@sp1_dn_p1:
	lda <TEMP+3
	clc
	adc #1
	cmp ADV_ROWS
	bcs @sp1_j_lad2
	sta <TEMP+4
	jsr b1_set_row_ptr
	lda (PTR),y
	jsr @sp1_is_dn
	bcc @sp1_j_lad2
@sp1_dn_snap:
	lda ADV_PX
	clc
	adc #1
	and #$07
	ldx <TEMP+5
	cpx #$BF
	beq @sp1_dn_add		; Ice slope: exact linear 45-deg surface (zero stair-step shelf!)
	cmp #2
	bcs @sp1_dn_add
	lda #0
@sp1_dn_add:
	jsr @sp1_calc_maxx
	bcc @sp1_chk_lad
@sp1_do_snap:
	lda <_zp_st
	sec
	sbc #14
	sta ADV_PY
	lda <_zp_sa
	sbc #0
	sta ADV_PY+1
	lda #0
	sta _p_suby
	sta _p_vy
	lda #1
	sta _p_ground
	lda ADV_PY
	sec
	sbc ADV_CAM_Y
	sta _p_py
	lda <TEMP+5
	cmp #$BE
	beq @sp1_ice_l
	cmp #$BF
	beq @sp1_ice_r
	lda #0
	sta _adv_on_ice
	beq @sp1_chk_lad
@sp1_ice_l:
	lda #1
	sta _adv_on_ice
	lda _pad_cur
	bmi @sp1_chk_lad
	lda _p_vx
	sec
	sbc #3
	cmp #$CC		; -52 (-3.25 px/frame fast smooth ice slide)
	bpl @sp1_set_vx
	lda #$CC
	bne @sp1_set_vx
@sp1_ice_r:
	lda #1
	sta _adv_on_ice
	lda _pad_cur
	and #$40
	bne @sp1_chk_lad
	lda _p_vx
	clc
	adc #3
	cmp #52			; +52 (+3.25 px/frame fast smooth ice slide)
	bmi @sp1_set_vx
	lda #52
@sp1_set_vx:
	sta _p_vx
@sp1_chk_lad:
	lda _pad_trig
	and #$01
	beq @sp1_lad_ok
@sp1_j_miss:
	jmp @sp1_miss
@sp1_lad_ok:
	lda _adv_rbounds+4
	cmp _adv_rbounds+5
	bcs @sp1_j_miss
	lda ADV_PY
	sec
	sbc #17
	sta <TEMP+2
	lda ADV_PY+1
	sbc #0
	bmi @sp1_j_miss
	cmp #8
	bcs @sp1_j_miss
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lda <TEMP+2
	sta <TEMP+4
	lda ADV_PX
	clc
	adc #6
	sta <TEMP+2
	lda ADV_PX+1
	adc #0
	cmp #8
	bcs @sp1_miss
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	ldy <TEMP+2
	cpy ADV_COLS
	bcs @sp1_miss
	lda <TEMP+4
	cmp ADV_ROWS
	bcs @sp1_lad_bot
	jsr b1_set_row_ptr
	lda (PTR),y
	cmp _adv_rbounds+4
	bcc @sp1_lad_bot
	cmp _adv_rbounds+5
	bcc @sp1_hit
@sp1_lad_bot:
	lda ADV_PY
	sec
	sbc #10
	sta <TEMP+2
	lda ADV_PY+1
	sbc #0
	bmi @sp1_miss
	cmp #8
	bcs @sp1_miss
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lda <TEMP+2
	cmp ADV_ROWS
	bcs @sp1_miss
	jsr b1_set_row_ptr
	lda (PTR),y
	cmp _adv_rbounds+4
	bcc @sp1_miss
	cmp _adv_rbounds+5
	bcc @sp1_hit
@sp1_miss:
	lda #0
	ldx #0
	rts
@sp1_hit:
	lda #1
	ldx #0
	rts

@sp1_is_up:
	sta <TEMP+5
	cmp #$BE
	beq @sp1_chk_ice
	cmp _adv_rbounds+2
	bcc @sp1_no
	cmp _adv_rbounds+3
	bcc @sp1_yes
@sp1_no:
	clc
	rts
@sp1_is_dn:
	sta <TEMP+5
	cmp #$BF
	beq @sp1_chk_ice
	cmp _adv_rbounds+3
	bcc @sp1_no
	cmp _adv_rbounds+4
	bcc @sp1_yes
	clc
	rts
@sp1_chk_ice:
	lda _adv_custom_chr
	cmp #7
	bne @sp1_no
@sp1_yes:
	sec
	rts

@sp1_calc_maxx:
	sta <TEMP+2
	lda #0
	sta <_zp_sa
	lda <TEMP+4
	asl a
	rol <_zp_sa
	asl a
	rol <_zp_sa
	asl a
	rol <_zp_sa
	clc
	adc #24
	bcc @cm1_c1
	inc <_zp_sa
@cm1_c1:
	clc
	adc <TEMP+2
	sta <_zp_st
	bcc @cm1_c2
	inc <_zp_sa
@cm1_c2:
	lda <_zp_sx
	cmp <_zp_st
	lda <_zp_sy
	sbc <_zp_sa
	rts

b1_set_row_ptr:
	ldx ADV_ROWS
	cpx #27
	bcs @spr1_tall
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda #0
	sta <PTR
	rts
@spr1_tall:
	ldx ADV_COLS
	cpx #65
	bcc @spr1_s64
	cpx #97
	bcs @spr1_s128
	sta <PTR
	asl a
	clc
	adc <PTR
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
	sta <PTR
	rts
@spr1_s128:
	lsr a
	sta <PTR+1
	lda #0
	ror a
	sta <PTR
	lda <PTR+1
	clc
	adc #>(_arena_map)
	sta <PTR+1
	rts
@spr1_s64:
	lsr a
	ror <PTR
	lsr a
	ror <PTR
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda <PTR
	and #$C0
	sta <PTR
	rts

.segment "BANK2"

; void __fastcall__ fast_tall_clip_oam_b2(void);
; Clips tall-stage sprites entering the top 24px Midnight HUD band (~220 cyc vs ~1,700 cyc in C!).
_fast_tall_clip_oam_b2:
	ldx #0
	cpx <_spr_idx
	beq @tc_done
@tc_lp:
	lda OAM_BUF,x
	cmp #23
	bcs @tc_nx
	lda #240
	sta OAM_BUF,x
@tc_nx:
	inx
	inx
	inx
	inx
	cpx <_spr_idx
	bcc @tc_lp
@tc_done:
	rts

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
; BANK2: Fast Adventure non-boss arrows OAM emitter (~240 cycles vs ~2200 C!)
; void __fastcall__ fast_adv_arr_oam_b2(void);
; Sets _zp_tmp = count of special player arrows needing BANK3 VFX draw.
; ============================================================================
b2_arr_tile: .byte $20,$22,$21,$22,$20,$22,$21,$22
b2_arr_flip: .byte $00,$00,$00,$40,$40,$C0,$80,$80
b2_shur_f:   .byte $B2,$B3,$B4,$B3

_fast_adv_arr_oam_b2:
	lda #0
	sta <_zp_tmp
	lda _frame_cnt
	and #$07
	tay			; i = frame_cnt & 7
	lda #8
	sta <TEMP+2		; k = 8..1
@ao_lp:
	lda _a_state,y
	beq @ao_jnx		; ARROW_FREE (0)
	sta <TEMP+3		; state (1=FLYING, 2=STUCK)
	lda _a_py,y
	cmp #232
	bcs @ao_jnx
	sec
	sbc #4
	sta <_zp_sy
	lda _a_px,y
	cmp #248
	bcc @ao_xok
@ao_jnx:
	jmp @ao_nx
@ao_xok:
	sec
	sbc #4
	sta <_zp_sx
	lda _a_owner,y
	beq @ao_plr
	; Enemy projectile (owner 5 = ninja shuriken, 6 = spider web/fire web, else fireball)
	cmp #5
	bne @ao_not5
	lda _frame_cnt
	lsr a
	and #$03
	tax
	lda b2_shur_f,x
	sta <_zp_st
	lda #1
	sta <_zp_sa
	jsr _fast_spr
	jmp @ao_nx
@ao_not5:
	cmp #6
	bne @ao_fb
	; Spider Web (Pal 1) / Hell Fire Web (stages 6..8, flashing Pal 0/3), spinning H/V flip
	lda #$F9		; SPR_SPIDER_ORB
	sta <_zp_st
	lda ADV_STAGE
	cmp #6
	bcc @ao_w_ice
	cmp #9
	bcs @ao_w_ice
	lda _frame_cnt
	and #$02
	beq @ao_w_p3
	lda #0
	beq @ao_w_flp
@ao_w_p3:
	lda #3
	bne @ao_w_flp
@ao_w_ice:
	lda #1
@ao_w_flp:
	sta <_zp_sa
	lda _frame_cnt
	and #$04
	beq @ao_w_vf
	lda <_zp_sa
	ora #$40
	sta <_zp_sa
@ao_w_vf:
	lda _frame_cnt
	and #$08
	beq @ao_w_go
	lda <_zp_sa
	ora #$80
	sta <_zp_sa
@ao_w_go:
	jsr _fast_spr
	jmp @ao_nx
@ao_fb:
	lda #$58		; SPR_FIREBALL
	sta <_zp_st
	lda _frame_cnt
	and #$02
	beq @ao_fb3
	lda #0
	beq @ao_fb0
@ao_fb3:
	lda #3
@ao_fb0:
	sta <_zp_sa
	jsr _fast_spr
	jmp @ao_nx
@ao_plr:
	lda _a_kind,y
	beq @ao_norm
	; Non-normal player arrow: if FLYING (1) or ARR_BOMB (1), defer to BANK3 special VFX
	ldx <TEMP+3
	cpx #1			; ARROW_FLYING
	beq @ao_spec
	cmp #1			; ARR_BOMB
	beq @ao_spec
@ao_norm:
	; Stuck glint check: state==2 && ((i ^ frame_cnt) & 31) == 0
	lda <TEMP+3
	cmp #2
	bne @ao_dir
	tya
	eor _frame_cnt
	and #$1F
	bne @ao_dir
	lda #$23		; SPR_GLINT
	sta <_zp_st
	lda #0
	sta <_zp_sa
	jsr _fast_spr
	jmp @ao_nx
@ao_spec:
	inc <_zp_tmp
	jmp @ao_nx
@ao_dir:
	ldx _a_dir,y
	lda b2_arr_tile,x
	sta <_zp_st
	lda b2_arr_flip,x
	ldx _a_kind,y
	cpx #2			; ARR_BOLT
	beq @ao_pal3
	cpx #4			; ARR_DRILL
	beq @ao_pal3
	cpx #3			; ARR_LASER
	bne @ao_emit
	sta <TEMP+4
	lda _frame_cnt
	and #$02
	beq @ao_lp2
	lda #1
	bne @ao_lp0
@ao_lp2:
	lda #2
@ao_lp0:
	ora <TEMP+4
	bne @ao_emit
@ao_pal3:
	ora #3
@ao_emit:
	sta <_zp_sa
	jsr _fast_spr
@ao_nx:
	iny
	tya
	and #$07
	tay
	dec <TEMP+2
	beq @ao_done
	jmp @ao_lp
@ao_done:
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
	cmp #6
	bcs @aen_j_next		; EN_SKEL (6) & EN_ONI (7) rendered in BANK9 ASM!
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
	; zp_sy = sy - ((et == 2) ? 4 : (et == 4) ? 9 : 8)
	lda <TEMP+1
	cmp #2
	beq @aen_baty
	cmp #4
	beq @aen_ninjay
	lda <TEMP+3
	sec
	sbc #8
	jmp @aen_syok
@aen_ninjay:
	lda <TEMP+3
	sec
	sbc #9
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
	bcs @aen_raijin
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
	bcc @aen_nvis
	jmp @aen_next		; off-screen turnaround pause: don't draw
@aen_nvis:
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
@aen_raijin:
	; EN_RAIJIN (5): R3 Bank 183, 4 poses at $70..$7C (Pal 2)
	lda ADV_EN_TMR,y
	cmp #12
	bcc @aen_rcast
	cmp #26
	bcc @aen_rdrum
	lda _frame_cnt
	and #$08
	lsr a			; 0 or 4
	ora #$70
	bne @aen_rst
@aen_rdrum:
	lda #$78
	bne @aen_rst
@aen_rcast:
	lda #$7C
@aen_rst:
	sta <_zp_st
	lda ADV_EN_VX,y
	bmi @aen_rl
	lda #$42		; facing right: H-flipped Pal 2
	.byte $2c		; BIT abs skips lda #$02
@aen_rl:
	lda #$02		; facing left: unflipped Pal 2
	jmp @aen_setsa
@aen_next:
	iny
	cpy #10
	beq @aen_ret
	jmp @aen_lp
@aen_ret:
	rts

; Adventure 8x16 pickups OAM emitter (_fast_adv_pup_oam_b9) moved to BANK9 to free PRG2.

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

; 24-bullet Yuki-Onna Touhou danmaku pool in idle adv_attrs ($7A00..$7B1F, 0 new BSS!)
; 8.8 fixed-point pre-split velocities (vy >= 0 ALWAYS, precomputed OAM tile/attr for 60fps!)
YUKI_MAX  = 20
YUKI_DIR  = $7A00
YUKI_X    = $7A18
YUKI_Y    = $7A30
YUKI_FX   = $7A48
YUKI_FY   = $7A60
YUKI_VXL  = $7A78
YUKI_VXH  = $7A90
YUKI_VYL  = $7AA8
YUKI_VYH  = $7AC0
YUKI_TMR  = $7AD8
YUKI_TILE = $7AF0
YUKI_ATTR = $7B08

; void __fastcall__ fast_boss_proj_oam(unsigned char boss_type);
; BANK2: emits OAM for Yuki-Onna (8 -> 24-bullet precomputed OAM in $7A00), Tsuchigumo (9), or Oni (10)
_fast_boss_proj_oam:
	cmp #8              ; BOSS_YUKIONNA -> ultra-fast 6-instruction OAM loop!
	bne @proj10_oam
	lda ADV_EN_HP       ; sentinel == $AA (only after camera settled!)
	cmp #$AA
	beq @yk_oam_go
	rts
@yk_oam_go:
	ldx <_spr_idx
	ldy #(YUKI_MAX - 1)
@yk_oam_loop:
	cpx #248
	bcs @yk_oam_done
	lda YUKI_DIR,y
	beq @yk_oam_next
	lda YUKI_Y,y
	sta OAM_BUF+0,x
	lda YUKI_TILE,y
	sta OAM_BUF+1,x
	lda YUKI_ATTR,y
	sta OAM_BUF+2,x
	lda YUKI_X,y
	sta OAM_BUF+3,x
	inx
	inx
	inx
	inx
@yk_oam_next:
	dey
	bpl @yk_oam_loop
@yk_oam_done:
	stx <_spr_idx
	rts

@proj10_oam:
	sta <_zp_i          ; boss_type (9=Tsuchi, 10=Oni)
	lda _frame_cnt
	and #$07
	sta <TEMP+1         ; current slot (0..7 start)
	lda #10
	sta <TEMP+0         ; remaining slots
	ldx <_spr_idx
@oam_loop:
	cpx #220
	bcs @yk_oam_done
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

; ============================================================================
; BANK2: In-bank Torii right-leg OAM_BEHIND probe (~125 cycles, 0 bank switches!)
; void __fastcall__ fast_adv_torii_behind_b2(unsigned char oam_start);
; Preserves _zp_tmp!
; ============================================================================
_fast_adv_torii_behind_b2:
	sta <TEMP+4		; oam_start
	lda ADV_PY
	sec
	sbc #17
	sta <TEMP+2
	lda ADV_PY+1
	sbc #0
	bpl @tb2_rp
	lda #0
	beq @tb2_rs
@tb2_rp:
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lda <TEMP+2
	cmp ADV_ROWS
	bcc @tb2_rs
	lda ADV_ROWS
	sec
	sbc #1
@tb2_rs:
	ldx ADV_ROWS
	cpx #27
	bcs @tb2_tall
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda #0
	sta <PTR
	beq @tb2_c0
@tb2_tall:
	ldx ADV_COLS
	cpx #65
	bcc @tb2_s64
	cpx #97
	bcs @tb2_s128
	sta <PTR
	asl a
	clc
	adc <PTR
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
	sta <PTR
	jmp @tb2_c0
@tb2_s128:
	lsr a
	sta <PTR+1
	lda #0
	ror a
	sta <PTR
	lda <PTR+1
	clc
	adc #>(_arena_map)
	sta <PTR+1
	jmp @tb2_c0
@tb2_s64:
	lsr a
	ror <PTR
	lsr a
	ror <PTR
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda <PTR
	and #$C0
	sta <PTR
@tb2_c0:
	lda ADV_PX
	and #$07
	cmp #3
	lda #1
	adc #0			; 1 step after c0 if (px&7)<3, else 2 steps
	sta <TEMP+5
	lda ADV_PX
	sta <TEMP+2
	lda ADV_PX+1
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	ldy <TEMP+2
@tb2_clp:
	cpy ADV_COLS
	bcs @tb2_done
	lda (PTR),y
	cmp #$A5
	beq @tb2_hit
	cmp #$A7
	beq @tb2_hit
	cmp #$A9
	beq @tb2_hit
	dec <TEMP+5
	bmi @tb2_done
	iny
	bne @tb2_clp
@tb2_done:
	rts
@tb2_hit:
	lda #0
	sta <TEMP+3
	tya
	asl a
	rol <TEMP+3
	asl a
	rol <TEMP+3
	asl a
	rol <TEMP+3
	sec
	sbc ADV_CAM_X
	sta <TEMP+2
	lda <TEMP+3
	sbc ADV_CAM_X+1
	sta <TEMP+3
	ldx <TEMP+4
@tb2_olp:
	cpx <_spr_idx
	bcs @tb2_done
	lda OAM_BUF+0,x
	cmp #239
	bcs @tb2_onx
	lda OAM_BUF+3,x
	clc
	adc #7
	sec
	sbc <TEMP+2
	tay
	lda #0
	adc #0
	sbc <TEMP+3
	bne @tb2_onx
	cpy #15
	bcs @tb2_onx
	lda OAM_BUF+2,x
	ora #$20
	sta OAM_BUF+2,x
@tb2_onx:
	inx
	inx
	inx
	inx
	jmp @tb2_olp

.segment "BANK5"
; unsigned char __fastcall__ fast_boss_proj_step(unsigned char mode);
; BANK5: steps all 10 custom boss projectiles (12.4 fixed point in adv.en_*),
; applies bounds/timer expiry, and checks player hitboxes.
; Returns bits 0..6 = count of 8x8 projectile hits (killed on hit),
; bit 7 = Oni 16x16 ground shockwave hit (persists, uncatchable).
; Signed cosine derivative table for 16-step curving shmup cosine-wave bullets (30Hz)
yuki_cos_dx_b5:
	.byte 3, 3, 2, 1, 0, <(-1), <(-2), <(-3)
	.byte <(-3), <(-3), <(-2), <(-1), 0, 1, 2, 3

_fast_boss_proj_step:
	cmp #0
	bne @not_m0
	jmp @yuki32_step
@not_m0:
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
	jmp @step_loop_body

; Ultra-fast zero-shift 8.8 24-bullet Yuki-Onna danmaku stepper ($7A00..$7AEF, vy >= 0 ALWAYS!)
@yuki32_step:
	lda ADV_EN_HP
	cmp #$AA
	beq @yk32_go
	lda #0
	tax
	rts
@yk32_go:
	lda #0
	sta <_zp_st         ; hit count
	sta <_zp_sa         ; can_hit
	lda _p_alive
	beq @yk32_nohit
	lda _p_px
	cmp #248
	bcs @yk32_nohit
	lda _p_py
	cmp #232
	bcs @yk32_nohit
	lda _p_dash
	cmp #3
	bcc @yk32_canhit
	lda _p_catch
	beq @yk32_nohit
@yk32_canhit:
	lda #1
	sta <_zp_sa
	lda _p_px
	sec
	sbc #2              ; fair Touhou graze box: x in [p_px-2 .. p_px+7]
	sta <_zp_sx
	lda _p_py
	sec
	sbc #2              ; y in [p_py-2 .. p_py+9]
	sta <_zp_sy
@yk32_nohit:
	; 30Hz split-step (12 bullets/frame: odd slots on odd frames, even slots on even frames!)
	lda _frame_cnt
	and #$01
	ora #(YUKI_MAX - 2) ; 22 on even frames, 23 on odd frames -> dex; dex steps 12 slots!
	tax
@yk32_loop:
	lda YUKI_DIR,x
	bne @yk32_act
	jmp @yk32_next
@yk32_act:
	bmi @yk32_cos       ; bit 7 set -> curving COSINE-WAVE bullet!
	; Linear bullet: zero-shift 8.8 X step (20 cycles!)
	lda YUKI_FX,x
	clc
	adc YUKI_VXL,x
	sta YUKI_FX,x
	lda YUKI_X,x
	adc YUKI_VXH,x
	jmp @yk32_xchk
@yk32_cos:
	; Cosine-wave bullet: VXL = phase (0..15), VXH = signed base drift, VYL = 0 (skip FY add!)
	lda YUKI_VXL,x
	clc
	adc #1
	and #$0F
	sta YUKI_VXL,x
	tay
	lda YUKI_X,x
	clc
	adc yuki_cos_dx_b5,y
	clc
	adc YUKI_VXH,x
	sta YUKI_X,x
	cmp #2
	bcc @yk32_kill
	cmp #246
	bcs @yk32_kill
	lda YUKI_Y,x
	clc
	adc YUKI_VYH,x
	jmp @yk32_ychk
@yk32_xchk:
	sta YUKI_X,x
	cmp #2
	bcc @yk32_kill
	cmp #246
	bcs @yk32_kill
	; Zero-shift 8.8 Y step (vy >= 0 always -> no top check needed!)
	lda YUKI_FY,x
	clc
	adc YUKI_VYL,x
	sta YUKI_FY,x
	lda YUKI_Y,x
	adc YUKI_VYH,x
@yk32_ychk:
	sta YUKI_Y,x
	cmp #224
	bcs @yk32_kill
	; Timer expiry
	dec YUKI_TMR,x
	beq @yk32_kill
	; Tight danmaku hitbox vs player
	lda <_zp_sa
	beq @yk32_next
	lda YUKI_X,x
	sec
	sbc <_zp_sx
	cmp #10
	bcs @yk32_next
	lda YUKI_Y,x
	sec
	sbc <_zp_sy
	cmp #12
	bcs @yk32_next
	inc <_zp_st
@yk32_kill:
	lda #0
	sta YUKI_DIR,x
@yk32_next:
	dex
	dex
	bmi @yk32_done
	jmp @yk32_loop
@yk32_done:
	lda <_zp_st
	ldx #0
	rts

@step_loop_body:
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
; BANK5: Fast ASM tall-map column & row VRAM streamers (~1600 cycles vs ~6800 C)
; ============================================================================
ADV_ATTRS_ADDR = $7A00

b5_nt_row:
	.byte  3, 4, 5, 6, 7, 8, 9,10,11,12,13,14,15,16,17,18
	.byte 19,20,21,22,23,24,25,26,27,28,29, 0, 1, 2, 3, 4
	.byte  5, 6, 7, 8, 9,10,11,12,13,14,15,16,17,18,19,20
	.byte 21,22,23,24,25,26,27,28,29, 0, 1, 2, 3, 4, 5, 6
	.byte  7, 8, 9,10,11,12,13,14,15,16,17,18,19,20,21,22
	.byte 23,24,25,26,27,28,29, 0, 1, 2, 3, 4, 5, 6, 7, 8

; Helper: set (_zp_sx, _zp_sy) = &_arena_map[row_off(A)] + _zp_px (tall strides 64/96/128)
; Preserves TEMP+2..TEMP+6, _zp_px, _zp_py.
b5_set_src_col:
	ldx ADV_COLS
	cpx #65
	bcc @b5s_64
	cpx #97
	bcs @b5s_128
	; stride 96 = (row * 3) * 32
	sta <_zp_sx
	asl a
	clc
	adc <_zp_sx
	lsr a
	ror <_zp_sx
	lsr a
	ror <_zp_sx
	lsr a
	ror <_zp_sx
	clc
	adc #>(_arena_map)
	sta <_zp_sy
	lda <_zp_sx
	and #$E0
	clc
	adc <_zp_px
	sta <_zp_sx
	bcc @b5s_ret
	inc <_zp_sy
@b5s_ret:
	rts
@b5s_128:
	lsr a
	sta <_zp_sy
	lda #0
	ror a
	clc
	adc <_zp_px
	sta <_zp_sx
	lda <_zp_sy
	adc #>(_arena_map)
	sta <_zp_sy
	rts
@b5s_64:
	lsr a
	ror <_zp_sx
	lsr a
	ror <_zp_sx
	clc
	adc #>(_arena_map)
	sta <_zp_sy
	lda <_zp_sx
	and #$C0
	clc
	adc <_zp_px
	sta <_zp_sx
	bcc @b5s_ret
	inc <_zp_sy
	rts

; Helper: set (_zp_st, _zp_sa) = &_vram_buf[TEMP+2]
b5_set_vbuf_dst:
	lda #<(_vram_buf)
	clc
	adc <TEMP+2
	sta <_zp_st
	lda #>(_vram_buf)
	adc #0
	sta <_zp_sa
	rts

; unsigned char __fastcall__ fast_tall_stream_col_b5(unsigned char pos);
; Caller presets _zp_px = c, _zp_py = r0. Returns updated pos in A (X=0).
_fast_tall_stream_col_b5:
	sta <TEMP+2		; pos
	ldy <_zp_py
	lda b5_nt_row,y
	sta <TEMP+3		; R
	; n1 = 30 - R
	lda #30
	sec
	sbc <TEMP+3
	sta <TEMP+4		; n1
	; size = (R == 0) ? 33 : 36
	lda <TEMP+3
	beq @tsc_sz33
	lda #36
	bne @tsc_attrchk
@tsc_sz33:
	lda #33
@tsc_attrchk:
	ldx #0
	stx <TEMP+5		; do_attr = 0
	ldx ADV_COLS
	cpx #65
	bcc @tsc_budg
	ldx <_zp_px
	txa
	and #3
	beq @tsc_add24
	cmp #3
	bne @tsc_budg_r
@tsc_add24:
	lda <TEMP+3
	beq @tsc_a33
	lda #60			; 36 + 24
	bne @tsc_aok
@tsc_a33:
	lda #57			; 33 + 24
@tsc_aok:
	inc <TEMP+5		; do_attr = 1
	bne @tsc_budg
@tsc_budg_r:
	lda <TEMP+3
	beq @tsc_r33
	lda #36
	bne @tsc_budg
@tsc_r33:
	lda #33
@tsc_budg:
	; if (pos + size + 1 > 96) i.e. pos + size >= 96 -> return pos
	clc
	adc <TEMP+2
	cmp #96
	bcc @tsc_fit
	lda <TEMP+2
	ldx #0
	rts
@tsc_fit:
	; base_hi = (c & 32) ? $24 : $20 -> TEMP+6
	lda #$20
	ldx <_zp_px
	txa
	and #32
	beq @tsc_bh0
	lda #$24
	bne @tsc_bh1
@tsc_bh0:
	lda #$20
@tsc_bh1:
	sta <TEMP+6
	; Emit header 1 at vram_buf[pos]
	ldx <TEMP+2
	lda <TEMP+3		; R
	lsr a
	lsr a
	lsr a
	ora <TEMP+6
	ora #$80		; NT_UPD_VERT
	sta _vram_buf,x
	inx
	lda <TEMP+3
	and #7
	asl a
	asl a
	asl a
	asl a
	asl a
	sta <TEMP+0
	lda <_zp_px
	and #31
	ora <TEMP+0
	sta _vram_buf,x
	inx
	lda <TEMP+4		; n1
	sta _vram_buf,x
	inx
	stx <TEMP+2
	; Copy n1 column bytes via fast_adv_col_run
	lda <_zp_py
	jsr b5_set_src_col
	jsr b5_set_vbuf_dst
	lda <TEMP+4
	jsr _fast_adv_col_run
	lda <TEMP+2
	clc
	adc <TEMP+4
	sta <TEMP+2
	; If n1 < 30, emit wrap-around half (n2 = 30 - n1)
	lda <TEMP+4
	cmp #30
	bcs @tsc_do_attr
	lda #30
	sec
	sbc <TEMP+4
	sta <TEMP+1		; n2 (save briefly, move to _zp_subx before fast_adv_col_run)
	sta <_zp_subx
	ldx <TEMP+2
	lda <TEMP+6
	ora #$80
	sta _vram_buf,x
	inx
	lda <_zp_px
	and #31
	sta _vram_buf,x
	inx
	lda <_zp_subx
	sta _vram_buf,x
	inx
	stx <TEMP+2
	lda <_zp_py
	clc
	adc <TEMP+4
	jsr b5_set_src_col
	jsr b5_set_vbuf_dst
	lda <_zp_subx
	jsr _fast_adv_col_run
	lda <TEMP+2
	clc
	adc <_zp_subx
	sta <TEMP+2
@tsc_do_attr:
	lda <TEMP+5
	beq @tsc_done
	; 8 attribute triples: ahi = base_hi + 3 ($23 or $27), alo = $C0 + ((c & 31) >> 2)
	lda <TEMP+6
	clc
	adc #3
	sta <TEMP+6		; ahi
	lda <_zp_px
	and #31
	lsr a
	lsr a
	ora #$C0
	sta <TEMP+3		; alo
	; PTR = $7A00 + (c >> 2)
	lda <_zp_px
	lsr a
	lsr a
	sta <PTR
	lda #>(ADV_ATTRS_ADDR)
	sta <PTR+1
	ldx <TEMP+2
	ldy #0
	lda #8
	sta <TEMP+4
@tsc_alp:
	lda <TEMP+6
	sta _vram_buf,x
	inx
	lda <TEMP+3
	sta _vram_buf,x
	inx
	clc
	adc #8
	sta <TEMP+3
	lda (PTR),y
	sta _vram_buf,x
	inx
	lda <PTR
	clc
	adc #64
	sta <PTR
	bcc @tsc_an
	inc <PTR+1
@tsc_an:
	dec <TEMP+4
	bne @tsc_alp
	stx <TEMP+2
@tsc_done:
	lda <TEMP+2
	ldx #0
	rts

; unsigned char __fastcall__ fast_tall_stream_row_b5(unsigned char pos);
; Caller presets _zp_px = c0, _zp_py = w. Returns updated pos in A (X=0).
_fast_tall_stream_row_b5:
	sta <TEMP+2		; pos
	; win_cols = ADV_COLS - c0; if c0 >= ADV_COLS return pos
	lda ADV_COLS
	sec
	sbc <_zp_px
	bcc @tsr_jret
	beq @tsr_jret
	cmp #34
	bcc @tsr_w0
	lda #34
@tsr_w0:
	sta <TEMP+4		; win_cols
	; Budget: pos + win_cols + 10 > 96 -> pos + win_cols >= 87
	clc
	adc <TEMP+2
	cmp #87
	bcc @tsr_ok
@tsr_jret:
	jmp @tsr_ret
@tsr_ok:
	ldy <_zp_py
	lda b5_nt_row,y
	sta <TEMP+3		; R
	; Precompute row_base = &_arena_map[row_off(w)] into (_zp_subx, _zp_suby)
	lda <_zp_px
	sta <TEMP+6		; save c0
	lda #0
	sta <_zp_px
	lda <_zp_py
	jsr b5_set_src_col
	lda <_zp_sx
	sta <_zp_subx
	lda <_zp_sy
	sta <_zp_suby
	lda <TEMP+6
	sta <_zp_px		; restore c0
@tsr_lp:
	lda <TEMP+4
	beq @tsr_ret
	; n = 32 - (c0 & 31); if n > win_cols: n = win_cols
	lda <_zp_px
	and #31
	sta <TEMP+0
	lda #32
	sec
	sbc <TEMP+0
	cmp <TEMP+4
	bcc @tsr_nok
	lda <TEMP+4
@tsr_nok:
	sta <TEMP+5		; n
	; Header at _vram_buf[pos]
	ldx <TEMP+2
	lda <_zp_px
	and #32
	beq @tsr_nt0
	lda #$24
	bne @tsr_nt1
@tsr_nt0:
	lda #$20
@tsr_nt1:
	sta <TEMP+6
	lda <TEMP+3		; R
	lsr a
	lsr a
	lsr a
	ora <TEMP+6
	ora #$40		; NT_UPD_HORZ
	sta _vram_buf,x
	inx
	lda <TEMP+3
	and #7
	asl a
	asl a
	asl a
	asl a
	asl a
	sta <TEMP+0
	lda <_zp_px
	and #31
	ora <TEMP+0
	sta _vram_buf,x
	inx
	lda <TEMP+5		; n
	sta _vram_buf,x
	inx
	stx <TEMP+2
	; (_zp_sx, _zp_sy) = row_base + c0
	lda <_zp_subx
	clc
	adc <_zp_px
	sta <_zp_sx
	lda <_zp_suby
	adc #0
	sta <_zp_sy
	jsr b5_set_vbuf_dst
	lda <TEMP+5
	jsr _fast_adv_copy_run
	lda <TEMP+2
	clc
	adc <TEMP+5
	sta <TEMP+2
	lda <_zp_px
	clc
	adc <TEMP+5
	sta <_zp_px
	lda <TEMP+4
	sec
	sbc <TEMP+5
	sta <TEMP+4
	bne @tsr_lp
@tsr_ret:
	lda <TEMP+2
	ldx #0
	rts

; ============================================================================
; BANK5: Fast 6502 ASM Adventure Enemy Loop (all 5 non-ninja types + hitbox)
; unsigned char __fastcall__ fast_adv_enemies_b5(void);
; Processes 5 staggered slots per frame (frame_cnt & 1, +2): screen clip,
; movement, timers, and player headstomp/hurt collision in ~150..500 cycles
; (vs ~2,500..4,800 cycles in C!).
; Returns event bitmask:
;   bit 0 ($01): EN_RAIJIN ready to fire bolt (slot in _zp_st)
;   bit 1 ($02): EN_ARCHER ready to fire bolt (slot in _zp_sa)
;   bit 2 ($04): Enemy headstomped (slot in _zp_i; p_vy & en_type already updated)
;   bit 3 ($08): Player touched enemy -> call adv_hurt_player(0)
; ============================================================================
FE_IDX  = TEMP+4
FE_EVT  = TEMP+5
FE_ET   = TEMP+6

; Helper: unsigned 16-bit compare (TEMP+0,TEMP+1) vs (TEMP+2,TEMP+3).
; Sets C=1 if A >= B, C=0 if A < B. Clobbers A. Preserves X, Y, TEMP+4..6.
b5_cmp16:
	lda <TEMP+1
	cmp <TEMP+3
	bne @bc16_r
	lda <TEMP+0
	cmp <TEMP+2
@bc16_r:
	rts

; Helper: read _arena_map[row=A, col=_zp_px] (flat & tall).
; Clobbers A, X, Y, PTR (TEMP+0..1). Preserves TEMP+2..6, _zp_px, _zp_py, _zp_sx, _zp_sy, _zp_tmp.
b5_tile_rc:
	cmp ADV_ROWS
	bcs @b5t_0
	ldy <_zp_px
	cpy ADV_COLS
	bcs @b5t_0
	ldx ADV_ROWS
	cpx #27
	bcs @b5t_tall
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda #0
	sta <PTR
	lda (PTR),y
	rts
@b5t_tall:
	ldx ADV_COLS
	cpx #65
	bcc @b5t_64
	cpx #97
	bcs @b5t_128
	sta <PTR
	asl a
	clc
	adc <PTR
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
	sta <PTR
	lda (PTR),y
	rts
@b5t_128:
	lsr a
	sta <PTR+1
	lda #0
	ror a
	sta <PTR
	lda <PTR+1
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda (PTR),y
	rts
@b5t_64:
	lsr a
	ror <PTR
	lsr a
	ror <PTR
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda <PTR
	and #$C0
	sta <PTR
	lda (PTR),y
	rts
@b5t_0:
	lda #0
	rts

; Helper: EN_SLIME (Wanyudo) 45-deg custom-tileset slope & flat ground snapping.
; Entry: TEMP+0..1 = new ex, Y = i*2 (ADV_EN word index). Preserves FE_IDX/FE_EVT/FE_ET; reloads Y=i*2 on exit.
b5_slime_slope:
	lda _adv_custom_chr
	beq @bss_ret
	lda _adv_rbounds+2
	cmp _adv_rbounds+4
	bcs @bss_ret
	; cx = ex + 4 -> _zp_tmp = cx & 7 (subx), _zp_px = cx >> 3 (col)
	lda <TEMP+0
	clc
	adc #4
	sta <_zp_px
	and #7
	sta <_zp_tmp
	lda <TEMP+1
	adc #0
	cmp #8
	bcs @bss_ret
	lsr a
	ror <_zp_px
	lsr a
	ror <_zp_px
	lsr a
	ror <_zp_px
	; r = (ey - 16) >> 3 -> _zp_py
	lda ADV_EN_Y,y
	sec
	sbc #16
	sta <_zp_py
	lda ADV_EN_Y+1,y
	sbc #0
	bmi @bss_ret
	cmp #8
	bcs @bss_ret
	lsr a
	ror <_zp_py
	lsr a
	ror <_zp_py
	lsr a
	ror <_zp_py
	lda <_zp_py
	cmp ADV_ROWS
	bcc @bss_go
@bss_ret:
	rts
@bss_go:
	; 1. Check r - 1 for slope (uphill entry / multi-tile climb)
	lda <_zp_py
	beq @bss_chkr
	sec
	sbc #1
	sta <TEMP+2
	jsr b5_tile_rc
	sta <TEMP+3		; save t_above
	cmp _adv_rbounds+2
	bcc @bss_chkr
	cmp _adv_rbounds+4
	bcc @bss_sl_hit
@bss_chkr:
	; 2. Check r for slope
	lda <_zp_py
	sta <TEMP+2
	jsr b5_tile_rc
	sta <_zp_sx		; save t_curr
	cmp _adv_rbounds+2
	bcc @bss_chkr1
	cmp _adv_rbounds+4
	bcc @bss_sl_hit
@bss_chkr1:
	; 3. Check r + 1 for slope (downhill continuation / drop-in)
	lda <_zp_py
	clc
	adc #1
	sta <TEMP+2
	jsr b5_tile_rc
	sta <_zp_sy		; save t_below
	cmp _adv_rbounds+2
	bcc @bss_flat
	cmp _adv_rbounds+4
	bcc @bss_sl_hit
	bcs @bss_flat
@bss_sl_hit:
	; A = slope tile, TEMP+2 = cand_r, _zp_tmp = subx (0..7)
	cmp _adv_rbounds+3
	lda <_zp_tmp
	bcs @bss_off_ok
	eor #7			; '/' slope_l: 7 - subx
@bss_off_ok:
	sta <TEMP+3
	jmp @bss_set_ey
@bss_flat:
	; Transition cleanly off slope onto flat ground at r or r+1 (without snapping onto walls)
	lda <_zp_sx		; t_curr
	jsr _adv_tile_col_fast
	cmp #3
	beq @bss_fl_below
	cmp #2
	bcc @bss_fl_below
	lda <_zp_py
	beq @bss_fl_r
	lda <TEMP+3		; t_above
	jsr _adv_tile_col_fast
	cmp #4
	bcs @bss_done		; wall at r-1 -> keep ey unchanged
@bss_fl_r:
	lda <_zp_py
	sta <TEMP+2
	lda #0
	sta <TEMP+3
	beq @bss_set_ey
@bss_fl_below:
	lda <_zp_sy		; t_below
	jsr _adv_tile_col_fast
	cmp #3
	beq @bss_done
	cmp #2
	bcc @bss_done
	lda <_zp_py
	clc
	adc #1
	cmp ADV_ROWS
	bcs @bss_done
	sta <TEMP+2
	lda #0
	sta <TEMP+3
@bss_set_ey:
	; ey = (TEMP+2 << 3) + 16 + TEMP+3
	lda #0
	sta <TEMP+1
	lda <TEMP+2
	asl a
	rol <TEMP+1
	asl a
	rol <TEMP+1
	asl a
	rol <TEMP+1
	clc
	adc #16
	bcc @bss_c1
	inc <TEMP+1
@bss_c1:
	clc
	adc <TEMP+3
	bcc @bss_c2
	inc <TEMP+1
@bss_c2:
	sta <TEMP+0
	ldx <FE_IDX
	txa
	asl a
	tay
	lda <TEMP+0
	sta ADV_EN_Y,y
	lda <TEMP+1
	sta ADV_EN_Y+1,y
	rts
@bss_done:
	ldx <FE_IDX
	txa
	asl a
	tay
	rts

; unsigned char __fastcall__ fast_adv_pickups_b5(void);
; BANK5: 30Hz pickup overlap probe (checks 3 of 6 slots/frame in ~70 cyc vs ~350 in C).
; Returns pickup index 0..5 if touched by P1, else 255.
_fast_adv_pickups_b5:
	lda _p_alive
	beq @pk_none
	lda ADV_PX
	clc
	adc #12                 ; PLR_W
	sta <TEMP+0
	lda ADV_PX+1
	adc #0
	sta <TEMP+1
	lda ADV_PY
	clc
	adc #21                 ; py + 7 + 14 (ABS_DIFF16_LT(py+7, ap_y, 15) => (py+21 - ap_y) < 29)
	sta <TEMP+2
	lda ADV_PY+1
	adc #0
	sta <TEMP+3
	lda _frame_cnt
	and #1
	tax
@pk_lp:
	lda ADV_AP_TYPE,x
	beq @pk_nx
	cmp #10                 ; PUP_CRYSTAL
	beq @pk_nx
	txa
	asl a
	tay
	; (uint16)(px + PLR_W - ap_x) <= PLR_W + 10 (22) => < 23
	lda <TEMP+0
	sec
	sbc ADV_AP_X,y
	sta <TEMP+4
	lda <TEMP+1
	sbc ADV_AP_X+1,y
	bne @pk_nx
	lda <TEMP+4
	cmp #23
	bcs @pk_nx
	; ABS_DIFF16_LT(py+7, ap_y, 15) => (uint16)(py + 21 - ap_y) < 29
	lda <TEMP+2
	sec
	sbc ADV_AP_Y,y
	sta <TEMP+4
	lda <TEMP+3
	sbc ADV_AP_Y+1,y
	bne @pk_nx
	lda <TEMP+4
	cmp #29
	bcs @pk_nx
	txa
	ldx #0
	rts
@pk_nx:
	inx
	inx
	cpx #6
	bcc @pk_lp
@pk_none:
	lda #255
	ldx #0
	rts

_fast_adv_enemies_b5:
	lda #0
	sta <FE_EVT
	lda _frame_cnt
	and #1
	sta <FE_IDX

@fe_lp:
	ldx <FE_IDX
	lda ADV_EN_TYPE,x
	beq @fe_next_j		; EN_NONE
	cmp #4			; EN_NINJA (handled in BANK6)
	beq @fe_next_j
	cmp #7			; EN_ONI / EN_SPIDER (handled in BANK6/BANK14)
	bcs @fe_next_j
	sta <FE_ET
	txa
	asl a
	tay			; Y = word index (i * 2)

	; X screen clip: (unsigned int)(ex + 24 - cam_x) < 304 ($0130)
	lda ADV_EN_X,y
	clc
	adc #24
	sta <TEMP+0
	lda ADV_EN_X+1,y
	adc #0
	sta <TEMP+1
	lda <TEMP+0
	sec
	sbc ADV_CAM_X
	sta <TEMP+0
	lda <TEMP+1
	sbc ADV_CAM_X+1
	beq @fe_x_ok
	cmp #1
	bne @fe_next_j
	lda <TEMP+0
	cmp #48
	bcs @fe_next_j
@fe_x_ok:
	; Y screen clip (tall stages only): 0 <= (ey - cam_y) < 232
	lda ADV_ROWS
	cmp #27
	bcc @fe_y_ok
	lda ADV_EN_Y,y
	sec
	sbc ADV_CAM_Y
	sta <TEMP+0
	lda ADV_EN_Y+1,y
	sbc ADV_CAM_Y+1
	bcc @fe_next_j
	bne @fe_next_j
	lda <TEMP+0
	cmp #232
	bcc @fe_y_ok
@fe_next_j:
	jmp @fe_next

@fe_y_ok:
	; Dispatch by enemy type (FE_ET)
	lda <FE_ET
	cmp #5			; EN_RAIJIN
	bne @fe_not_rj
	jmp @fe_raijin
@fe_not_rj:
	cmp #1			; EN_SLIME
	beq @fe_slime_bat
	cmp #2			; EN_BAT
	beq @fe_is_bat
	jmp @fe_not_bat
@fe_is_bat:
	lda ADV_EN_VX,x
	bne @fe_slime_bat
	jmp @fe_vbat
@fe_slime_bat:
	; Horizontal patrol: ex +=/-= 2, bounce at [en_minx, en_maxx]
	lda ADV_EN_VX,x
	beq @fe_sb_l
	bmi @fe_sb_l
	; Right: ex += 2
	lda ADV_EN_X,y
	clc
	adc #2
	sta <TEMP+0
	lda ADV_EN_X+1,y
	adc #0
	sta <TEMP+1
	lda ADV_EN_MAXX,y
	sta <TEMP+2
	lda ADV_EN_MAXX+1,y
	sta <TEMP+3
	jsr b5_cmp16
	bcc @fe_sb_stx
	lda <TEMP+2
	sta <TEMP+0
	lda <TEMP+3
	sta <TEMP+1
	lda #$FF
	sta ADV_EN_VX,x
	bne @fe_sb_stx
@fe_sb_l:
	; Left: ex -= 2
	lda ADV_EN_X,y
	sec
	sbc #2
	sta <TEMP+2
	lda ADV_EN_X+1,y
	sbc #0
	sta <TEMP+3
	lda ADV_EN_MINX,y
	sta <TEMP+0
	lda ADV_EN_MINX+1,y
	sta <TEMP+1
	jsr b5_cmp16		; C=1 if minx >= ex (i.e. ex <= minx)
	bcc @fe_sb_l_ok
	lda <TEMP+0
	sta <TEMP+2
	lda <TEMP+1
	sta <TEMP+3
	lda #1
	sta ADV_EN_VX,x
@fe_sb_l_ok:
	lda <TEMP+2
	sta <TEMP+0
	lda <TEMP+3
	sta <TEMP+1
@fe_sb_stx:
	lda <TEMP+0
	sta ADV_EN_X,y
	lda <TEMP+1
	sta ADV_EN_X+1,y
	; EN_BAT bobbing: if (et == EN_BAT && (frame_cnt & 3) == 0); else EN_SLIME slope-following
	lda <FE_ET
	cmp #2
	beq @fe_bat_bob
	jsr b5_slime_slope
	jmp @fe_plr_chk
@fe_bat_bob:
	lda _frame_cnt
	and #3
	bne @fe_plr_j1
	lda _frame_cnt
	and #$20
	beq @fe_bat_up
	lda ADV_EN_Y,y
	clc
	adc #2
	sta ADV_EN_Y,y
	bcc @fe_plr_j1
	lda ADV_EN_Y+1,y
	adc #0
	sta ADV_EN_Y+1,y
	jmp @fe_plr_chk
@fe_bat_up:
	lda ADV_EN_Y,y
	sec
	sbc #2
	sta ADV_EN_Y,y
	bcs @fe_plr_j1
	lda ADV_EN_Y+1,y
	sbc #0
	sta ADV_EN_Y+1,y
@fe_plr_j1:
	jmp @fe_plr_chk

@fe_vbat:
	; Vertical-patrol guide bat (en_vx == 0)
	lda ADV_EN_VY,x
	bmi @fe_vb_up
	lda ADV_EN_Y,y
	clc
	adc #1
	sta <TEMP+0
	lda ADV_EN_Y+1,y
	adc #0
	sta <TEMP+1
	sta ADV_EN_Y+1,y
	lda <TEMP+0
	sta ADV_EN_Y,y
	lda ADV_EN_MAXX,y
	sta <TEMP+2
	lda ADV_EN_MAXX+1,y
	sta <TEMP+3
	jsr b5_cmp16
	bcc @fe_plr_j1
	lda #$FF
	sta ADV_EN_VY,x
	jmp @fe_plr_chk
@fe_vb_up:
	lda ADV_EN_Y,y
	sec
	sbc #1
	sta <TEMP+2
	lda ADV_EN_Y+1,y
	sbc #0
	sta <TEMP+3
	sta ADV_EN_Y+1,y
	lda <TEMP+2
	sta ADV_EN_Y,y
	lda ADV_EN_MINX,y
	sta <TEMP+0
	lda ADV_EN_MINX+1,y
	sta <TEMP+1
	jsr b5_cmp16		; C=1 if minx >= ey
	bcc @fe_plr_j1
	lda #1
	sta ADV_EN_VY,x
	jmp @fe_plr_chk

@fe_not_bat:
	cmp #6			; EN_SKEL
	beq @fe_is_skel
	jmp @fe_archer
@fe_is_skel:
	; Shield Skeleton: tmr = (tmr >= 2) ? tmr - 2 : 118
	lda ADV_EN_TMR,x
	cmp #2
	bcc @fe_sk_rst
	sec
	sbc #2
	jmp @fe_sk_ts
@fe_sk_rst:
	lda #118
@fe_sk_ts:
	sta ADV_EN_TMR,x
	cmp #54
	bcs @fe_sk_march
	; Face player: en_vx = (px0 > ex) ? 1 : -1
	lda ADV_EN_X+1,y
	cmp ADV_PX+1
	bcc @fe_sk_fr
	bne @fe_sk_fl
	lda ADV_EN_X,y
	cmp ADV_PX
	bcc @fe_sk_fr
@fe_sk_fl:
	lda #$FF
	bne @fe_sk_fs
@fe_sk_fr:
	lda #1
@fe_sk_fs:
	sta ADV_EN_VX,x
	jmp @fe_plr_chk
@fe_sk_march:
	lda ADV_EN_VX,x
	beq @fe_sk_ml
	bmi @fe_sk_ml
	; ++ex; if (ex >= en_maxx) en_vx = -1
	lda ADV_EN_X,y
	clc
	adc #1
	sta <TEMP+0
	sta ADV_EN_X,y
	lda ADV_EN_X+1,y
	adc #0
	sta <TEMP+1
	sta ADV_EN_X+1,y
	lda ADV_EN_MAXX,y
	sta <TEMP+2
	lda ADV_EN_MAXX+1,y
	sta <TEMP+3
	jsr b5_cmp16
	bcc @fe_plr_j2
	lda #$FF
	sta ADV_EN_VX,x
	jmp @fe_plr_chk
@fe_sk_ml:
	; --ex; if (ex <= en_minx) en_vx = 1
	lda ADV_EN_X,y
	sec
	sbc #1
	sta <TEMP+2
	sta ADV_EN_X,y
	lda ADV_EN_X+1,y
	sbc #0
	sta <TEMP+3
	sta ADV_EN_X+1,y
	lda ADV_EN_MINX,y
	sta <TEMP+0
	lda ADV_EN_MINX+1,y
	sta <TEMP+1
	jsr b5_cmp16
	bcc @fe_plr_j2
	lda #1
	sta ADV_EN_VX,x
@fe_plr_j2:
	jmp @fe_plr_chk

@fe_archer:
	; EN_ARCHER (3): decrement timer by 2, request shot when 0
	lda ADV_EN_TMR,x
	cmp #2
	bcc @fe_ar_fire
	sec
	sbc #2
	sta ADV_EN_TMR,x
	bne @fe_plr_j2
@fe_ar_fire:
	lda <FE_EVT
	and #$02
	beq @fe_ar_set
	lda #2			; stagger 2nd simultaneous shot by 2 frames
	sta ADV_EN_TMR,x
	bne @fe_plr_j2
@fe_ar_set:
	lda #0
	sta ADV_EN_TMR,x
	stx <_zp_sa
	lda <FE_EVT
	ora #$02
	sta <FE_EVT
	jmp @fe_plr_chk

@fe_raijin:
	; --- Ko-Raijin (EN_RAIJIN = 5) ---
	; Target X: ay = (frame_cnt & 64) ? (px+44) : ((px > 44) ? (px-44) : 8)
	lda _frame_cnt
	and #$40
	beq @rj_tx_l
	lda ADV_PX
	clc
	adc #44
	sta <TEMP+0
	lda ADV_PX+1
	adc #0
	sta <TEMP+1
	jmp @rj_tx_cl
@rj_tx_l:
	lda ADV_PX+1
	bne @rj_tx_sub
	lda ADV_PX
	cmp #45
	bcs @rj_tx_sub
	lda #8
	sta <TEMP+0
	lda #0
	sta <TEMP+1
	beq @rj_tx_cl
@rj_tx_sub:
	lda ADV_PX
	sec
	sbc #44
	sta <TEMP+0
	lda ADV_PX+1
	sbc #0
	sta <TEMP+1
@rj_tx_cl:
	lda ADV_EN_MINX,y
	sta <TEMP+2
	lda ADV_EN_MINX+1,y
	sta <TEMP+3
	jsr b5_cmp16
	bcs @rj_tx_max
	lda <TEMP+2
	sta <TEMP+0
	lda <TEMP+3
	sta <TEMP+1
	jmp @rj_mx
@rj_tx_max:
	lda ADV_EN_MAXX,y
	sta <TEMP+2
	lda ADV_EN_MAXX+1,y
	sta <TEMP+3
	jsr b5_cmp16
	bcc @rj_mx
	lda <TEMP+2
	sta <TEMP+0
	lda <TEMP+3
	sta <TEMP+1
@rj_mx:
	lda ADV_EN_X,y
	clc
	adc #3
	sta <TEMP+2
	lda ADV_EN_X+1,y
	adc #0
	sta <TEMP+3
	lda <TEMP+3
	cmp <TEMP+1
	bcc @rj_inc_x
	bne @rj_chk_decx
	lda <TEMP+2
	cmp <TEMP+0
	bcc @rj_inc_x
@rj_chk_decx:
	lda <TEMP+0
	clc
	adc #3
	sta <TEMP+2
	lda <TEMP+1
	adc #0
	sta <TEMP+3
	lda <TEMP+3
	cmp ADV_EN_X+1,y
	bcc @rj_dec_x
	bne @rj_ty
	lda <TEMP+2
	cmp ADV_EN_X,y
	bcs @rj_ty
@rj_dec_x:
	lda ADV_EN_X,y
	sec
	sbc #1
	sta ADV_EN_X,y
	bcs @rj_ty
	lda ADV_EN_X+1,y
	sbc #0
	sta ADV_EN_X+1,y
	jmp @rj_ty
@rj_inc_x:
	lda ADV_EN_X,y
	clc
	adc #1
	sta ADV_EN_X,y
	bcc @rj_ty
	lda ADV_EN_X+1,y
	adc #0
	sta ADV_EN_X+1,y
@rj_ty:
	lda ADV_PY+1
	bne @rj_ty_sub
	lda ADV_PY
	cmp #39
	bcs @rj_ty_sub
	lda #16
	sta <TEMP+0
	lda #0
	sta <TEMP+1
	beq @rj_ty_bob
@rj_ty_sub:
	lda ADV_PY
	sec
	sbc #26
	sta <TEMP+0
	lda ADV_PY+1
	sbc #0
	sta <TEMP+1
@rj_ty_bob:
	lda _frame_cnt
	and #$20
	beq @rj_ty_dn
	lda <TEMP+1
	bne @rj_ty_s12
	lda <TEMP+0
	cmp #35
	bcc @rj_ty_cl
@rj_ty_s12:
	lda <TEMP+0
	sec
	sbc #12
	sta <TEMP+0
	lda <TEMP+1
	sbc #0
	sta <TEMP+1
	jmp @rj_ty_cl
@rj_ty_dn:
	lda <TEMP+0
	clc
	adc #10
	sta <TEMP+0
	lda <TEMP+1
	adc #0
	sta <TEMP+1
@rj_ty_cl:
	lda <TEMP+1
	bne @rj_ty_max
	lda <TEMP+0
	cmp #30
	bcs @rj_ty_max
	lda #30
	sta <TEMP+0
	jmp @rj_my
@rj_ty_max:
	lda #0
	sta <TEMP+3
	lda ADV_ROWS
	asl a
	rol <TEMP+3
	asl a
	rol <TEMP+3
	asl a
	rol <TEMP+3
	sec
	sbc #20
	sta <TEMP+2
	lda <TEMP+3
	sbc #0
	sta <TEMP+3
	jsr b5_cmp16
	bcc @rj_my
	lda <TEMP+2
	sta <TEMP+0
	lda <TEMP+3
	sta <TEMP+1
@rj_my:
	lda ADV_EN_Y,y
	clc
	adc #3
	sta <TEMP+2
	lda ADV_EN_Y+1,y
	adc #0
	sta <TEMP+3
	lda <TEMP+3
	cmp <TEMP+1
	bcc @rj_inc_y
	bne @rj_chk_decy
	lda <TEMP+2
	cmp <TEMP+0
	bcc @rj_inc_y
@rj_chk_decy:
	lda <TEMP+0
	clc
	adc #3
	sta <TEMP+2
	lda <TEMP+1
	adc #0
	sta <TEMP+3
	lda <TEMP+3
	cmp ADV_EN_Y+1,y
	bcc @rj_dec_y
	bne @rj_face
	lda <TEMP+2
	cmp ADV_EN_Y,y
	bcs @rj_face
@rj_dec_y:
	lda ADV_EN_Y,y
	sec
	sbc #1
	sta ADV_EN_Y,y
	bcs @rj_face
	lda ADV_EN_Y+1,y
	sbc #0
	sta ADV_EN_Y+1,y
	jmp @rj_face
@rj_inc_y:
	lda ADV_EN_Y,y
	clc
	adc #1
	sta ADV_EN_Y,y
	bcc @rj_face
	lda ADV_EN_Y+1,y
	adc #0
	sta ADV_EN_Y+1,y
@rj_face:
	lda ADV_EN_X+1,y
	cmp ADV_PX+1
	bcc @rj_fr
	bne @rj_fl
	lda ADV_EN_X,y
	cmp ADV_PX
	bcc @rj_fr
@rj_fl:
	lda #$FF
	bne @rj_fset
@rj_fr:
	lda #1
@rj_fset:
	sta ADV_EN_VX,x
	lda ADV_EN_TMR,x
	cmp #2
	bcc @rj_fire
	sec
	sbc #2
	sta ADV_EN_TMR,x
	bne @fe_plr_chk
@rj_fire:
	lda <FE_EVT
	and #$01
	beq @rj_f_set
	lda #2			; stagger 2nd simultaneous Raijin shot
	sta ADV_EN_TMR,x
	bne @fe_plr_chk
@rj_f_set:
	lda #0
	sta ADV_EN_TMR,x
	stx <_zp_st
	lda <FE_EVT
	ora #$01
	sta <FE_EVT

@fe_plr_chk:
	; Player headstomp / hurt check
	lda _p_alive
	beq @fe_next
	; X: 0 <= (ADV_PX + 12) - ex <= 21 (< 22)
	lda ADV_PX
	clc
	adc #12
	sta <TEMP+0
	lda ADV_PX+1
	adc #0
	sta <TEMP+1
	lda <TEMP+0
	sec
	sbc ADV_EN_X,y
	sta <TEMP+0
	lda <TEMP+1
	sbc ADV_EN_X+1,y
	bne @fe_next
	lda <TEMP+0
	cmp #22
	bcs @fe_next
	; Y: d = (ADV_PY + 18) - ey (pyb + 4 - ey)
	;   Stomp (falling, p_vy > 0): 0 <= d < 12 (pyb in [ey-4..ey+7], 12px tall)
	;   Hurt  (otherwise):         4 <= d < 28 (pyb in [ey..ey+23])
	lda ADV_PY
	clc
	adc #18
	sta <TEMP+0
	lda ADV_PY+1
	adc #0
	sta <TEMP+1
	lda <TEMP+0
	sec
	sbc ADV_EN_Y,y
	sta <TEMP+0
	lda <TEMP+1
	sbc ADV_EN_Y+1,y
	bne @fe_next
	lda <TEMP+0
	cmp #28
	bcs @fe_next
	; Headstomp if p_vy[0] > 0 && d < 12
	cmp #12
	bcs @fe_hurt
	lda _p_vy
	bmi @fe_chk_hurt
	beq @fe_chk_hurt
	lda #$D2		; -46
	sta _p_vy
	ldx <FE_IDX		; restore slot index (in case helper clobbered X)
	lda #0			; EN_NONE
	sta ADV_EN_TYPE,x
	stx <_zp_i
	lda <FE_EVT
	ora #$04
	sta <FE_EVT
	bne @fe_next
@fe_chk_hurt:
	lda <TEMP+0
	cmp #4			; pyb < ey -> grazing top while rising/clearing, no hurt
	bcc @fe_next
@fe_hurt:
	lda <FE_EVT
	ora #$08
	sta <FE_EVT

@fe_next:
	lda <FE_IDX
	clc
	adc #2
	sta <FE_IDX
	cmp #10			; MAX_ADV_ENEMIES
	bcs @fe_done
	jmp @fe_lp
@fe_done:
	lda <FE_EVT
	ldx #0
	rts

; unsigned char __fastcall__ fast_aim_8way_b5(void);
; Inputs: (_zp_sx,_zp_sy) = ox, (_zp_px,_zp_py) = oy. Returns DIR_* (0..7) in A (X=0).
_fast_aim_8way_b5:
	; sdx = (ADV_PX + 6) - ox -> abs in (TEMP+0,TEMP+1), sign bit in TEMP+4
	lda ADV_PX
	clc
	adc #6
	sta <TEMP+0
	lda ADV_PX+1
	adc #0
	sta <TEMP+1
	lda <TEMP+0
	sec
	sbc <_zp_sx
	sta <TEMP+0
	lda <TEMP+1
	sbc <_zp_sy
	sta <TEMP+1
	sta <TEMP+4
	bpl @a8_dy
	lda #0
	sec
	sbc <TEMP+0
	sta <TEMP+0
	lda #0
	sbc <TEMP+1
	sta <TEMP+1
@a8_dy:
	; sdy = (ADV_PY + 7) - oy -> abs in (TEMP+2,TEMP+3), sign bit in TEMP+5
	lda ADV_PY
	clc
	adc #7
	sta <TEMP+2
	lda ADV_PY+1
	adc #0
	sta <TEMP+3
	lda <TEMP+2
	sec
	sbc <_zp_px
	sta <TEMP+2
	lda <TEMP+3
	sbc <_zp_py
	sta <TEMP+3
	sta <TEMP+5
	bpl @a8_cmp1
	lda #0
	sec
	sbc <TEMP+2
	sta <TEMP+2
	lda #0
	sbc <TEMP+3
	sta <TEMP+3
@a8_cmp1:
	; if ((adx >> 1) >= ady) return (sdx >= 0) ? DIR_E (0) : DIR_W (4)
	lda <TEMP+1
	lsr a
	sta <TEMP+7
	lda <TEMP+0
	ror a
	sta <TEMP+6
	lda <TEMP+7
	cmp <TEMP+3
	bcc @a8_cmp2
	bne @a8_ew
	lda <TEMP+6
	cmp <TEMP+2
	bcc @a8_cmp2
@a8_ew:
	lda #0			; DIR_E
	bit <TEMP+4
	bpl @a8_ret
	lda #4			; DIR_W
	bne @a8_ret
@a8_cmp2:
	; if ((ady >> 1) >= adx) return (sdy >= 0) ? DIR_S (6) : DIR_N (2)
	lda <TEMP+3
	lsr a
	sta <TEMP+7
	lda <TEMP+2
	ror a
	sta <TEMP+6
	lda <TEMP+7
	cmp <TEMP+1
	bcc @a8_diag
	bne @a8_ns
	lda <TEMP+6
	cmp <TEMP+0
	bcc @a8_diag
@a8_ns:
	lda #6			; DIR_S
	bit <TEMP+5
	bpl @a8_ret
	lda #2			; DIR_N
	bne @a8_ret
@a8_diag:
	bit <TEMP+5
	bpl @a8_south
	lda #1			; DIR_NE
	bit <TEMP+4
	bpl @a8_ret
	lda #3			; DIR_NW
	bne @a8_ret
@a8_south:
	lda #7			; DIR_SE
	bit <TEMP+4
	bpl @a8_ret
	lda #5			; DIR_SW
@a8_ret:
	ldx #0
	rts

; ============================================================================
; BANK5: Fast ASM step for primary HZ_SAW (1) & HZ_FIREBAR (2) in slots 0..3
; unsigned char __fastcall__ fast_adv_hazards_b5(void);
; Returns A=1 (X=0) if player hit, else A=0. (~160 cycles vs ~1,600 in C!)
; ============================================================================
b5_haz_hit:
	lda <TEMP+8
	beq @b5h_no
	lda ADV_PX
	clc
	adc #12
	sec
	sbc <_zp_sx
	sta <TEMP+2
	lda ADV_PX+1
	adc #0
	sbc <_zp_sy
	bne @b5h_no
	lda <TEMP+2
	cmp #21
	bcs @b5h_no
	lda ADV_PY
	clc
	adc #16
	sec
	sbc <_zp_px
	sta <TEMP+2
	lda ADV_PY+1
	adc #0
	sbc <_zp_py
	bne @b5h_no
	lda <TEMP+2
	cmp #19
	bcs @b5h_no
	lda #1
	sta <TEMP+7
@b5h_no:
	rts

_fast_adv_hazards_b5:
	lda #0
	sta <TEMP+7
	lda _p_alive
	beq @bh5_ch0
	lda _p_invuln
	bne @bh5_ch0
	lda #1
	bne @bh5_chs
@bh5_ch0:
	lda #0
@bh5_chs:
	sta <TEMP+8
	ldy #0
@bh5_lp:
	lda ADV_AH_ACTIVE,y
	beq @bh5_skip
	cmp #3			; HZ_VSAW / HZ_PLAT / HZ_VPLAT / HZ_GEYSER skipped here
	bcc @bh5_has
@bh5_skip:
	jmp @bh5_nx
@bh5_has:
	cmp #2			; HZ_FIREBAR
	beq @bh5_fbgo
	jmp @bh5_jsaw
@bh5_fbgo:
	lda _fb_tick,y
	clc
	adc ADV_AH_VX,y
	sta _fb_tick,y
	lda <TEMP+8
	beq @bh5_skip
	tya
	asl a
	tax
	lda ADV_PX
	clc
	adc #43
	sec
	sbc ADV_AH_MINX,x
	sta <TEMP+2
	lda ADV_PX+1
	adc #0
	sbc ADV_AH_MINX+1,x
	bne @bh5_skip
	lda <TEMP+2
	cmp #75
	bcs @bh5_skip
	lda ADV_PY
	clc
	adc #42
	sec
	sbc ADV_AH_Y,x
	sta <TEMP+2
	lda ADV_PY+1
	adc #0
	sbc ADV_AH_Y+1,x
	bne @bh5_jnx
	lda <TEMP+2
	cmp #71
	bcs @bh5_jnx
	sty <TEMP+6
	lda _fb_tick,y
	lsr a
	lsr a
	lsr a
	clc
	adc ADV_AH_MAXX,x
	and #$1F
	sta <TEMP+3
	tay
	lda _fb_off,y
	sta <TEMP+2
	lda #0
	ldy <TEMP+2
	bpl @bh5_fsx
	lda #$FF
@bh5_fsx:
	sta <_zp_sy
	lda ADV_AH_MINX,x
	clc
	adc <TEMP+2
	sta <_zp_sx
	lda ADV_AH_MINX+1,x
	adc <_zp_sy
	sta <_zp_sy
	lda <_zp_sx
	sec
	sbc #4
	sta <_zp_sx
	bcs @bh5_fc1
	dec <_zp_sy
@bh5_fc1:
	lda <TEMP+3
	clc
	adc #8
	and #$1F
	tay
	lda _fb_off,y
	sta <TEMP+2
	lda #0
	ldy <TEMP+2
	bpl @bh5_fsy
	lda #$FF
@bh5_fsy:
	sta <_zp_py
	lda ADV_AH_Y,x
	clc
	adc <TEMP+2
	sta <_zp_px
	lda ADV_AH_Y+1,x
	adc <_zp_py
	sta <_zp_py
	ldy <TEMP+6
	jsr b5_haz_hit
@bh5_jnx:
	jmp @bh5_nx
@bh5_jsaw:
	tya
	eor _frame_cnt
	and #$01
	bne @bh5_jnx
	lda _ah_wait,y
	beq @bh5_sact
	sec
	sbc #1
	sta _ah_wait,y
	jmp @bh5_nx
@bh5_sact:
	tya
	asl a
	tax
	lda ADV_AH_VX,y
	bne @bh5_ssp
	lda #1
@bh5_ssp:
	sta <TEMP+9
	bmi @bh5_sl
	asl a
	clc
	adc ADV_AH_X,x
	sta <_zp_sx
	lda ADV_AH_X+1,x
	adc #0
	sta <_zp_sy
	lda <_zp_sx
	cmp ADV_AH_MAXX,x
	lda <_zp_sy
	sbc ADV_AH_MAXX+1,x
	bcs @bh5_shr
	jmp @bh5_ssv
@bh5_shr:
	lda _ah_mode,y
	beq @bh5_sbr
	sec
	sbc #1
	sta _ah_wait,y
	lda ADV_AH_MINX,x
	sta <_zp_sx
	lda ADV_AH_MINX+1,x
	sta <_zp_sy
	jmp @bh5_ssv
@bh5_sbr:
	lda ADV_AH_MAXX,x
	sta <_zp_sx
	lda ADV_AH_MAXX+1,x
	sta <_zp_sy
	lda #0
	sec
	sbc <TEMP+9
	sta <TEMP+9
	jmp @bh5_ssv
@bh5_sl:
	eor #$FF
	clc
	adc #1
	asl a
	sta <TEMP+3
	lda ADV_AH_MINX,x
	clc
	adc <TEMP+3
	sta <TEMP+4
	lda ADV_AH_MINX+1,x
	adc #0
	sta <TEMP+5
	lda <TEMP+4
	cmp ADV_AH_X,x
	lda <TEMP+5
	sbc ADV_AH_X+1,x
	bcc @bh5_ssub
	lda _ah_mode,y
	beq @bh5_sbl
	sec
	sbc #1
	sta _ah_wait,y
	lda ADV_AH_MAXX,x
	sta <_zp_sx
	lda ADV_AH_MAXX+1,x
	sta <_zp_sy
	jmp @bh5_ssv
@bh5_sbl:
	lda ADV_AH_MINX,x
	sta <_zp_sx
	lda ADV_AH_MINX+1,x
	sta <_zp_sy
	lda #0
	sec
	sbc <TEMP+9
	sta <TEMP+9
	jmp @bh5_ssv
@bh5_ssub:
	lda ADV_AH_X,x
	sec
	sbc <TEMP+3
	sta <_zp_sx
	lda ADV_AH_X+1,x
	sbc #0
	sta <_zp_sy
@bh5_ssv:
	lda <_zp_sx
	sta ADV_AH_X,x
	lda <_zp_sy
	sta ADV_AH_X+1,x
	lda <TEMP+9
	sta ADV_AH_VX,y
	lda _ah_wait,y
	bne @bh5_nx
	lda ADV_AH_Y,x
	clc
	adc #4
	sta <_zp_px
	lda ADV_AH_Y+1,x
	adc #0
	sta <_zp_py
	jsr b5_haz_hit
@bh5_nx:
	iny
	cpy #4
	bcs @bh5_ret
	jmp @bh5_lp
@bh5_ret:
	lda <TEMP+7
	ldx #0
	rts

; ============================================================================
; BANK5: Pure 6502 ASM gated tall scroll store (~70 cycles vs ~490 in C!)
; void tall_store_scroll_b5(void);
; ============================================================================
ADV_LAST_CAM_COL = $7C00 + 31
ADV_LAST_CAM_ROW = $7C00 + 32

_tall_store_scroll_b5:
	; lox = last_cam_col << 3 -> TEMP+2..3
	lda #0
	sta <TEMP+3
	lda ADV_LAST_CAM_COL
	asl a
	rol <TEMP+3
	asl a
	rol <TEMP+3
	asl a
	rol <TEMP+3
	sta <TEMP+2
	; scx = clamp(ADV_CAM_X, lox, lox + 23) -> TEMP+0..1
	lda ADV_CAM_X
	sta <TEMP+0
	lda ADV_CAM_X+1
	sta <TEMP+1
	lda <TEMP+0
	cmp <TEMP+2
	lda <TEMP+1
	sbc <TEMP+3
	bcs @tss_xhi
	lda <TEMP+2
	sta <TEMP+0
	lda <TEMP+3
	sta <TEMP+1
	jmp @tss_ydo
@tss_xhi:
	lda <TEMP+2
	clc
	adc #23
	sta <TEMP+4
	lda <TEMP+3
	adc #0
	sta <TEMP+5
	lda <TEMP+4
	cmp <TEMP+0
	lda <TEMP+5
	sbc <TEMP+1
	bcs @tss_ydo
	lda <TEMP+4
	sta <TEMP+0
	lda <TEMP+5
	sta <TEMP+1

@tss_ydo:
	; loy = (last_cam_row + 3) << 3 -> TEMP+4..5
	lda #0
	sta <TEMP+5
	lda ADV_LAST_CAM_ROW
	clc
	adc #3
	asl a
	rol <TEMP+5
	asl a
	rol <TEMP+5
	asl a
	rol <TEMP+5
	sta <TEMP+4
	; scy = clamp(ADV_CAM_Y, loy, loy + 7) -> TEMP+2..3
	lda ADV_CAM_Y
	sta <TEMP+2
	lda ADV_CAM_Y+1
	sta <TEMP+3
	lda <TEMP+2
	cmp <TEMP+4
	lda <TEMP+3
	sbc <TEMP+5
	bcs @tss_yhi
	lda <TEMP+4
	sta <TEMP+2
	lda <TEMP+5
	sta <TEMP+3
	jmp @tss_shk
@tss_yhi:
	lda <TEMP+4
	clc
	adc #7
	sta <TEMP+6
	lda <TEMP+5
	adc #0
	sta <TEMP+7
	lda <TEMP+6
	cmp <TEMP+2
	lda <TEMP+7
	sbc <TEMP+3
	bcs @tss_shk
	lda <TEMP+6
	sta <TEMP+2
	lda <TEMP+7
	sta <TEMP+3

@tss_shk:
	lda _shake_tmr
	beq @tss_wrap
	and #2
	beq @tss_sx_sub
	lda <TEMP+0
	clc
	adc #2
	sta <TEMP+0
	bcc @tss_sy_shk
	inc <TEMP+1
	jmp @tss_sy_shk
@tss_sx_sub:
	lda <TEMP+1
	bne @tss_sxs_do
	lda <TEMP+0
	cmp #2
	bcs @tss_sxs_do
	lda #0
	sta <TEMP+0
	beq @tss_sy_shk
@tss_sxs_do:
	lda <TEMP+0
	sec
	sbc #2
	sta <TEMP+0
	bcs @tss_sy_shk
	dec <TEMP+1
@tss_sy_shk:
	lda _shake_tmr
	and #1
	beq @tss_sy_sub
	lda <TEMP+2
	clc
	adc #2
	sta <TEMP+2
	bcc @tss_wrap
	inc <TEMP+3
	jmp @tss_wrap
@tss_sy_sub:
	lda <TEMP+3
	bne @tss_sys_do
	lda <TEMP+2
	cmp #2
	bcs @tss_sys_do
	lda #0
	sta <TEMP+2
	beq @tss_wrap
@tss_sys_do:
	lda <TEMP+2
	sec
	sbc #2
	sta <TEMP+2
	bcs @tss_wrap
	dec <TEMP+3

@tss_wrap:
	; if (scy >= 480 [$01E0]) scy -= 480
	lda <TEMP+3
	cmp #2
	bcs @tss_sub480
	cmp #1
	bne @tss_scr
	lda <TEMP+2
	cmp #$E0
	bcc @tss_scr
@tss_sub480:
	lda <TEMP+2
	sec
	sbc #$E0
	sta <TEMP+2
	lda <TEMP+3
	sbc #1
	sta <TEMP+3
@tss_scr:
	; Inline neslib scroll(scx, scy) directly (0 stack push/pop!)
	lda <TEMP+3
	bne @tss_nt2
	lda <TEMP+2
	cmp #240
	bcs @tss_nt2
	sta <SCROLL_Y
	lda #0
	beq @tss_ctrl
@tss_nt2:
	lda <TEMP+2
	sec
	sbc #240
	sta <SCROLL_Y
	lda #2
@tss_ctrl:
	sta <TEMP+4
	lda <TEMP+0
	sta <SCROLL_X
	lda <TEMP+1
	and #$01
	ora <TEMP+4
	sta <TEMP+4
	lda <PPU_CTRL_VAR
	and #$FC
	ora <TEMP+4
	sta <PPU_CTRL_VAR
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
	.byte $21, $21, $21, $21, $21, $21, $20, $20, $20, $21, $21, $21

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
	lda _adv_custom_chr
	and #8
	bne @cl_ret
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
	; Paradise stages (10..12): add gentle slow 4-step floating bob (+0,+1,+2,+1) to OAM clouds
	ldy ADV_STAGE
	cpy #9
	bcc @cl_nobob
	sta <TEMP+4
	lda _frame_cnt
	lsr a
	lsr a
	lsr a
	lsr a
	and #3
	cmp #3
	bne :+
	lda #1
:	clc
	adc <TEMP+4
@cl_nobob:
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

	.export _kt_x,_kt_h,_kt_vx,_kt_vy,_kt_hp,_kt_tmr,_kt_st,_kt_pose,_kt_flg,_kt_inv
_kt_x    := $7A00
_kt_h    := $7A02
_kt_vx   := $7A04
_kt_vy   := $7A06
_kt_hp   := $7A08
_kt_tmr  := $7A0A
_kt_st   := $7A0C
_kt_pose := $7A0E
_kt_flg  := $7A10
_kt_inv  := $7A12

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
; ============================================================================
; BANK11: Twin Kamaitachi (Kama=0 red scarf R4, Taichi=1 blue scarf R5)
;   32x32 dual-register OAM drawer + full sandwich AI + arrow/stomp/contact!
;   Zero FIXED, zero ZP, zero ADV_BSS added! Uses $7A00..$7A13 (idle adv_attrs).
; ============================================================================
KT_FLOOR_Y    = $7C00 + 260
KT_BOSS_CAM_X = $7C00 + 256
KT_BOSS_DROP  = $7C00 + 259
KT_BOSS_CLEAR = $7C00 + 15
KT_BOSS_INV   = $7C00 + 21
KT_BOSS_PHASE = $7C00 + 22
KT_BOSS_TMR   = $7C00 + 23
KT_BOSS_DIR   = $7C00 + 30

KT_ST_FLANK      = 0
KT_ST_WINDUP     = 1
KT_ST_SLASH      = 2
KT_ST_LOW_SWEEP  = 3
KT_ST_WIND_TOSS  = 4
KT_ST_SPIN_DASH  = 5
KT_ST_JUMP_WALL  = 6
KT_ST_WALL_CLING = 7
KT_ST_WALL_KICK  = 8
KT_ST_AIR_DIVE   = 9
KT_ST_LAND       = 10
KT_ST_DODGE      = 11
KT_ST_GUARD      = 12
KT_ST_TAUNT      = 13
KT_ST_HURT       = 14
KT_ST_DIZZY      = 15
KT_ST_DEFEATED   = 16
KT_ST_SLIDE      = 17

KT_F_DIR    = $01
KT_F_FLANK  = $02
KT_F_ENRAGE = $04

kt_row_y: .byte 0,0,0,0, 8,8,8,8, 16,16,16,16, 24,24,24,24
kt_col_x: .byte 0,8,16,24, 0,8,16,24, 0,8,16,24, 0,8,16,24
kt_col_fx:.byte 24,16,8,0, 24,16,8,0, 24,16,8,0, 24,16,8,0

; Inputs: _zp_px/_zp_py = &kt_attr[pose][0], _zp_sx = sx, _zp_sy = sy,
;         _zp_st = tbase, _zp_sa = flip ($00/$40), _zp_i = w (0=Kama, 1=Taichi)
_fast_kt_draw_b11:
	ldx <_spr_idx
	ldy #0
@lp:
	lda (<_zp_px),y
	bmi @nxt		; $FF = empty tile
	cpx #248
	bcs @done
	cmp #4			; $04 = dynamic scarf tile (Pal 0 red Kama / Pal 1 blue Taichi)
	bne @norm
	lda <_zp_i
@norm:
	and #3
	ora <_zp_sa
	sta OAM_BUF+2,x
	lda kt_row_y,y
	clc
	adc <_zp_sy
	cmp #232
	bcs @nxt
	sta OAM_BUF+0,x
	tya
	clc
	adc <_zp_st
	sta OAM_BUF+1,x
	lda <_zp_sa
	bne @flp
	lda kt_col_x,y
	jmp @xok
@flp:
	lda kt_col_fx,y
@xok:
	clc
	adc <_zp_sx
	sta OAM_BUF+3,x
	inx
	inx
	inx
	inx
@nxt:
	iny
	cpy #16
	bne @lp
@done:
	stx <_spr_idx
	rts

; Local ZP scratch inside _fast_kt_step_b11 (only used during BANK11 boss step):
;   _zp_i   = w (0=Kama, 1=Taichi)
;   _zp_tmp = kfl (floor screen Y)
;   _zp_subx= kpx (player screen X + 6)
;   _zp_suby= kpy (player screen Y)
;   TEMP+0  = kst, TEMP+1 = kflg, TEMP+2 = ksx, TEMP+3 = ktmr
;   TEMP+4  = enr, TEMP+5 = dl,   TEMP+6 = ksy/tmp, TEMP+7 = arrow idx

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
; BANK11: Fast top_water scan + 4x2 stamp emitter (~220 cyc scan / ~450 cyc stamp)
;   Inputs: A = cnt, zp_px/zp_py = ptr to adv_wtr_col+off, zp_subx/zp_suby = ptr to adv_wtr_row+off,
;           zp_st = tile0 (0x7B or 0x83), zp_sx = cam_col, zp_tmp = 0
; ============================================================================
_fast_adv_wtr_step_b11:
	sta <TEMP+8		; cnt
	lda <_zp_px
	sta <TEMP+4
	lda <_zp_py
	sta <TEMP+5		; TEMP+4..5 = col_ptr
	lda <_zp_subx
	sta <TEMP+6
	lda <_zp_suby
	sta <TEMP+7		; TEMP+6..7 = row_ptr
	ldy #0
@ws_lp:
	lda (TEMP+4),y		; col
	sta <TEMP+2
	clc
	adc #3
	sec
	sbc <_zp_sx
	cmp #35
	bcs @ws_next
	lda (TEMP+6),y		; row
	sta <TEMP+3
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda #0
	sta <PTR
	sty <TEMP+9
	ldy <TEMP+2
	lda (PTR),y
	cmp <_zp_st
	bne @ws_stamp
	ldy <TEMP+9
@ws_next:
	iny
	cpy <TEMP+8
	bcc @ws_lp
	rts
@ws_stamp:
	lda <TEMP+2
	sta <_zp_px
	lda <TEMP+3
	sta <_zp_py
	lda #2
	sta <TEMP+3
@ws_row:
	lda #4
	sta <TEMP+2
@ws_col:
	jsr _fast_adv_put_cell_b11
	inc <_zp_st
	inc <_zp_px
	dec <TEMP+2
	bne @ws_col
	lda <_zp_px
	sec
	sbc #4
	sta <_zp_px
	inc <_zp_py
	dec <TEMP+3
	bne @ws_row
	rts

; ============================================================================
; BANK11: Fast Stage 3-2 big waterfall animator (cols 24..31, rows 12..23)
;   Input/Output: A = phase (0..11). Cascades 2-row Sparkling Sea Top (0xC7/0xC8
;   + 0xC9/0xCA) downward to row 23 and repeats via _fast_adv_put_cell_b11.
; ============================================================================
_fast_adv_wf_b11:
	sta <TEMP+3
	lda _shake_tmr
	ora ADV_CRACK_CNT
	ora ADV_CAM_X+1
	bne @wf_ret
	lda _adv_vram_ack
	cmp _adv_vram_seq
	bne @wf_ret
	lda ADV_CAM_X
	lsr a
	lsr a
	lsr a
	sta <_zp_sx
	lda _arena_map+(12*256)+24
	cmp #$C7
	bne @wf_inc
	lda #0
	sta <TEMP+3
@wf_inc:
	inc <TEMP+3
	lda <TEMP+3
	cmp #12
	bcc @wf_go
	lda #0
	sta <TEMP+3
@wf_go:
	lda #0
	sta <_zp_tmp
	lda <TEMP+3
	beq @wf_r23
	clc
	adc #11
	bne @wf_rclr
@wf_r23:
	lda #23
@wf_rclr:
	sta <_zp_py
	ldx #$B4
	ldy #$B5
	lsr a
	bcc @wf_dp
	ldx #$B5
	ldy #$B4
@wf_dp:
	jsr @wf_row
	lda <TEMP+3
	clc
	adc #12
	sta <_zp_py
	ldx #$C7
	ldy #$C8
	jsr @wf_row
	lda <TEMP+3
	cmp #11
	bcs @wf_done
	inc <_zp_py
	ldx #$C9
	ldy #$CA
	jsr @wf_row
@wf_done:
	ldx <_zp_tmp
	lda #$FF
	sta _vram_buf,x
	lda #<(_vram_buf)
	ldx #>(_vram_buf)
	jsr _set_vram_update
	inc _adv_vram_seq
@wf_ret:
	lda <TEMP+3
	ldx #0
	rts

@wf_row:
	stx <TEMP+4
	sty <TEMP+5
	lda #24
	sta <_zp_px
@wfr_l:
	lda <TEMP+4
	sta <_zp_st
	jsr _fast_adv_put_cell_b11
	inc <_zp_px
	lda <TEMP+5
	sta <_zp_st
	jsr _fast_adv_put_cell_b11
	inc <_zp_px
	lda <_zp_px
	cmp #32
	bne @wfr_l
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
	lda <_zp_py
	jsr _adv_empty_tile_ay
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

; ============================================================================
; BANK6: Fast arena_map[row_off(r) + zp_px] tile lookup for Running Ninja AI
; unsigned char __fastcall__ fast_n_tile_b6(unsigned char r);
; Caller presets _zp_px = col. Handles flat (256) and tall (64/96/128) strides.
; ============================================================================
.segment "BANK6"
_fast_n_tile_b6:
	cmp ADV_ROWS
	bcs @nt_zero
	ldy <_zp_px
	cpy ADV_COLS
	bcs @nt_zero
	ldx ADV_ROWS
	cpx #27
	bcs @nt_tall
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda #0
	sta <PTR
	lda (PTR),y
	ldx #0
	rts
@nt_tall:
	ldx ADV_COLS
	cpx #65
	bcc @nt_s64
	cpx #97
	bcs @nt_s128
	sta <PTR
	asl a
	clc
	adc <PTR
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
	sta <PTR
	lda (PTR),y
	ldx #0
	rts
@nt_s128:
	lsr a
	sta <PTR+1
	lda #0
	ror a
	sta <PTR
	lda <PTR+1
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda (PTR),y
	ldx #0
	rts
@nt_s64:
	lsr a
	ror <PTR
	lsr a
	ror <PTR
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda <PTR
	and #$C0
	sta <PTR
	lda (PTR),y
	ldx #0
	rts
@nt_zero:
	lda #0
	ldx #0
	rts

; ============================================================================
; BANK6: Fast ASM Running Ninja state-1 step (~400 cycles vs ~5,366 C!)
; unsigned char __fastcall__ fast_ninja_step_b6(unsigned char slot);
; Returns event mask: bit0=throw shuriken, bit1=throw SFX, bit2=stomped, bit3=hurt player
; ============================================================================
ADV_EN_MINX = $7C00 + 126
ADV_EN_MAXX = $7C00 + 146

; Helper: tile at (A=row, _zp_px=col), preserves TEMP+2..10. Returns tile in A.
b6_tile_rc:
	cmp ADV_ROWS
	bcs @b6t_0
	ldy <_zp_px
	cpy ADV_COLS
	bcs @b6t_0
	ldx ADV_ROWS
	cpx #27
	bcs @b6t_tall
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda #0
	sta <PTR
	lda (PTR),y
	rts
@b6t_tall:
	ldx ADV_COLS
	cpx #65
	bcc @b6t_64
	cpx #97
	bcs @b6t_128
	sta <PTR
	asl a
	clc
	adc <PTR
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
	sta <PTR
	lda (PTR),y
	rts
@b6t_128:
	lsr a
	sta <PTR+1
	lda #0
	ror a
	sta <PTR
	lda <PTR+1
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda (PTR),y
	rts
@b6t_64:
	lsr a
	ror <PTR
	lsr a
	ror <PTR
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda <PTR
	and #$C0
	sta <PTR
	lda (PTR),y
	rts
@b6t_0:
	lda #0
	rts

; Helper: C=1 iff (A=row, _zp_px=col) is solid. Preserves TEMP+2..10.
b6_solid_rc:
	cmp ADV_ROWS
	bcs @b6s_no
	ldy <_zp_px
	cpy ADV_COLS
	bcs @b6s_yes
	jsr b6_tile_rc
	jsr _adv_tile_col_fast
	cmp #4			; COL_SOLID (handles custom CHR + 0x0D crumble + 0x0E ice!)
	rts			; C=1 if >= 4
@b6s_no:
	clc
	rts
@b6s_yes:
	sec
	rts

; Helper: C=1 iff tile A is standable (solid or one-way, never spike). Preserves TEMP+2..10.
b6_is_stand:
	jsr _adv_tile_col_fast
	cmp #3			; COL_SPIKE: not standable
	beq @b6st_no
	cmp #2			; COL_ONEWAY (2) or COL_SOLID (4+)
	rts
@b6st_no:
	clc
	rts

; Helper: (_zp_sx, _zp_sy) = (A << 3) + 16  (i.e. ARENA_Y_TOP - 8)
b6_row_to_ey:
	ldx #0
	stx <_zp_sy
	asl a
	rol <_zp_sy
	asl a
	rol <_zp_sy
	asl a
	rol <_zp_sy
	clc
	adc #16
	sta <_zp_sx
	bcc @b6r_ok
	inc <_zp_sy
@b6r_ok:
	rts

; Helper: col = (ex + A) >> 3 -> _zp_px. Preserves TEMP+2..10.
b6_ex_col:
	clc
	adc <TEMP+4
	sta <_zp_px
	lda <TEMP+5
	adc #0
	lsr a
	ror <_zp_px
	lsr a
	ror <_zp_px
	lsr a
	ror <_zp_px
	rts

; Helper: row = (ey + A - 24) >> 3 -> A (or $FF if negative). Preserves TEMP+2..10.
b6_ey_row:
	clc
	adc <TEMP+6
	sta <_zp_py
	lda <TEMP+7
	adc #0
	tax
	lda <_zp_py
	sec
	sbc #24
	sta <_zp_py
	txa
	sbc #0
	bmi @b6er_neg
	lsr a
	ror <_zp_py
	lsr a
	ror <_zp_py
	lsr a
	ror <_zp_py
	lda <_zp_py
	rts
@b6er_neg:
	lda #$FF
	rts

_fast_ninja_step_b6:
	sta <TEMP+2		; i
	asl a
	sta <TEMP+3		; i*2
	tax
	lda ADV_EN_X,x
	sta <TEMP+4		; ex_lo
	lda ADV_EN_X+1,x
	sta <TEMP+5		; ex_hi
	lda ADV_EN_Y,x
	sta <TEMP+6		; ey_lo
	lda ADV_EN_Y+1,x
	sta <TEMP+7		; ey_hi
	lda ADV_EN_MINX,x
	sta <TEMP+9		; ny_vy
	lda ADV_EN_MINX+1,x
	sta <TEMP+10		; gnd
	ldy <TEMP+2
	lda ADV_EN_VX,y
	sta <TEMP+8		; vx

	; max_x = (ADV_COLS << 3) - 16 -> (_zp_subx, _zp_suby)
	lda #0
	sta <_zp_suby
	lda ADV_COLS
	asl a
	rol <_zp_suby
	asl a
	rol <_zp_suby
	asl a
	rol <_zp_suby
	sec
	sbc #16
	sta <_zp_subx
	bcs @nj_mxok
	dec <_zp_suby
@nj_mxok:
	; Horizontal exit & nx/wx_lead
	lda <TEMP+8
	bpl @nj_right
	; Moving left: exit if ex <= 6 || ex + 10 <= cam0
	lda <TEMP+5
	bne @nj_l_cchk
	lda <TEMP+4
	cmp #7
	bcc @nj_exit_l
@nj_l_cchk:
	lda <TEMP+4
	clc
	adc #10
	sta <_zp_sx
	lda <TEMP+5
	adc #0
	sta <_zp_sy
	; if cam0 >= ex+10 -> exit_l (i.e. ex+10 <= cam0 -> !(cam0 < ex+10))
	lda ADV_CAM_X
	cmp <_zp_sx
	lda ADV_CAM_X+1
	sbc <_zp_sy
	bcs @nj_exit_l
	; nx = ex - 3 -> (_zp_sx, _zp_sy); wx_lead = nx + 1
	lda <TEMP+4
	sec
	sbc #3
	sta <_zp_sx
	lda <TEMP+5
	sbc #0
	sta <_zp_sy
	lda <_zp_sx
	clc
	adc #1
	sta <_zp_px
	lda <_zp_sy
	adc #0
	jmp @nj_wshift
@nj_exit_l:
	ldy <TEMP+2
	lda #1
	sta ADV_EN_VX,y
	lda #15
	sta ADV_EN_VY,y
	ldx <TEMP+3
	lda ADV_CAM_X
	sec
	sbc #28
	sta ADV_EN_X,x
	lda ADV_CAM_X+1
	sbc #0
	bpl @nj_el_ok
	lda #0
	sta ADV_EN_X,x
@nj_el_ok:
	sta ADV_EN_X+1,x
	lda #0
	ldx #0
	rts
@nj_right:
	; Moving right: exit if ex >= cam0 + 258 || ex >= max_x
	lda ADV_CAM_X
	clc
	adc #2			; cam0 + 258 = (cam0_lo + 2, cam0_hi + 1 + C)
	sta <_zp_sx
	lda ADV_CAM_X+1
	adc #1
	sta <_zp_sy
	lda <TEMP+4
	cmp <_zp_sx
	lda <TEMP+5
	sbc <_zp_sy
	bcs @nj_exit_r
	lda <TEMP+4
	cmp <_zp_subx
	lda <TEMP+5
	sbc <_zp_suby
	bcs @nj_exit_r
	; nx = ex + 3 -> (_zp_sx, _zp_sy); wx_lead = nx + 11
	lda <TEMP+4
	clc
	adc #3
	sta <_zp_sx
	lda <TEMP+5
	adc #0
	sta <_zp_sy
	lda <_zp_sx
	clc
	adc #11
	sta <_zp_px
	lda <_zp_sy
	adc #0
	jmp @nj_wshift
@nj_exit_r:
	ldy <TEMP+2
	lda #$FF		; -1
	sta ADV_EN_VX,y
	lda #15
	sta ADV_EN_VY,y
	ldx <TEMP+3
	lda ADV_CAM_X
	clc
	adc #16			; cam0 + 272 = (lo + 16, hi + 1 + C)
	sta ADV_EN_X,x
	lda ADV_CAM_X+1
	adc #1
	sta ADV_EN_X+1,x
	lda #0
	ldx #0
	rts

@nj_wshift:
	; _zp_px = wx_lead >> 3 (A = wx_lead_hi)
	lsr a
	ror <_zp_px
	lsr a
	ror <_zp_px
	lsr a
	ror <_zp_px
	; r = (ey + 2 - 24) >> 3
	lda #2
	jsr b6_ey_row
	sta <_zp_st		; save r
	jsr b6_solid_rc
	bcc @nj_no_wall
	; Hit solid wall!
	lda <TEMP+10		; gnd?
	beq @nj_air_wall
	lda <_zp_st
	cmp #2
	bcc @nj_flip_vx
	sec
	sbc #1
	jsr b6_solid_rc
	bcc @nj_wall_jmp
	lda <_zp_st
	sec
	sbc #2
	jsr b6_solid_rc
	bcs @nj_flip_vx
@nj_wall_jmp:
	lda #$F8		; -8
	sta <TEMP+9
	lda #0
	sta <TEMP+10
	beq @nj_after_x
@nj_air_wall:
	lda <TEMP+9		; if ny_vy >= 2: flip vx
	bmi @nj_after_x
	cmp #2
	bcc @nj_after_x
@nj_flip_vx:
	lda #0
	sec
	sbc <TEMP+8
	sta <TEMP+8
	jmp @nj_after_x
@nj_no_wall:
	lda <_zp_sx
	sta <TEMP+4
	lda <_zp_sy
	sta <TEMP+5

@nj_after_x:
	; 2. Grounded vs Airborne
	lda <TEMP+10
	bne @nj_gnd
	jmp @nj_air
@nj_gnd:
	lda #6
	jsr b6_ex_col		; _zp_px = (ex + 6) >> 3
	lda #8
	jsr b6_ey_row		; A = r
	sta <_zp_st		; r
	jsr b6_tile_rc
	sta <_zp_sa		; t
	; Check slopes ONLY if _adv_custom_chr && rbounds[2] < rbounds[4]
	lda #$FF
	sta <_zp_tmp		; sl_r = 255
	lda _adv_custom_chr
	beq @nj_g_nosl1
	lda _adv_rbounds+2
	cmp _adv_rbounds+4
	bcs @nj_g_nosl1
	lda <_zp_sa
	cmp _adv_rbounds+2
	bcc @nj_g_slp
	cmp _adv_rbounds+4
	bcs @nj_g_slp
	lda <_zp_st
	sta <_zp_tmp		; sl_r = r
	lda <_zp_sa
	sta <_zp_i		; sl_t = t
	jmp @nj_g_sl_snap
@nj_g_slp:
	lda <_zp_st
	beq @nj_g_nosl1
	sec
	sbc #1
	jsr b6_tile_rc
	cmp _adv_rbounds+2
	bcc @nj_g_nosl1
	cmp _adv_rbounds+4
	bcs @nj_g_nosl1
	sta <_zp_i
	lda <_zp_st
	sec
	sbc #1
	sta <_zp_tmp
	jmp @nj_g_sl_snap
@nj_g_nosl1:
	; If !N_IS_STAND(t), check r+1 for slope or 1px step-down
	lda <_zp_sa
	jsr b6_is_stand
	bcs @nj_g_stand
	lda <_zp_st
	clc
	adc #1
	jsr b6_tile_rc
	sta <_zp_i		; t2
	lda _adv_custom_chr
	beq @nj_g_stepd
	lda _adv_rbounds+2
	cmp _adv_rbounds+4
	bcs @nj_g_stepd
	lda <_zp_i
	cmp _adv_rbounds+2
	bcc @nj_g_stepd
	cmp _adv_rbounds+4
	bcs @nj_g_stepd
	lda <_zp_st
	clc
	adc #1
	sta <_zp_tmp
	jmp @nj_g_sl_snap
@nj_g_stepd:
	lda #9
	jsr b6_ey_row
	cmp <_zp_st
	beq @nj_g_fall
	lda <_zp_i
	jsr b6_is_stand
	bcc @nj_g_fall
	inc <_zp_st
	jmp @nj_g_stand
@nj_g_fall:
	lda #0
	sta <TEMP+10		; gnd = 0
	lda #1
	sta <TEMP+9		; ny_vy = 1
	jmp @nj_save
@nj_g_sl_snap:
	; k = (ex + 6) & 7; if sl_t < rbounds[3]: k = 7 - k
	lda <TEMP+4
	clc
	adc #6
	and #7
	ldx <_zp_i
	cpx _adv_rbounds+3
	bcs @nj_g_slk
	eor #7
@nj_g_slk:
	sta <_zp_vx
	lda <_zp_tmp
	jsr b6_row_to_ey
	lda <_zp_sx
	clc
	adc <_zp_vx
	sta <TEMP+6
	lda <_zp_sy
	adc #0
	sta <TEMP+7
	lda #0
	sta <TEMP+9
	jmp @nj_save
@nj_g_stand:
	; ey = (r << 3) + 16; ny_vy = 0
	lda <_zp_st
	jsr b6_row_to_ey
	lda <_zp_sx
	sta <TEMP+6
	lda <_zp_sy
	sta <TEMP+7
	lda #0
	sta <TEMP+9
	; Pit-jump lookahead: c2 = ((vx > 0) ? (ex + 12) : ex) >> 3
	lda <_zp_px
	sta <_zp_tmp		; save old n_c
	lda <TEMP+8
	bmi @nj_p_left
	lda #12
	bne @nj_p_c2
@nj_p_left:
	lda #0
@nj_p_c2:
	jsr b6_ex_col
	lda <_zp_px
	cmp <_zp_tmp
	beq @nj_save_j
	; Check r then r+1 at c2
	lda <_zp_st
	jsr b6_tile_rc
	sta <_zp_i
	lda _adv_custom_chr
	beq @nj_p_s1
	lda _adv_rbounds+2
	cmp _adv_rbounds+4
	bcs @nj_p_s1
	lda <_zp_i
	cmp _adv_rbounds+2
	bcc @nj_p_s1
	cmp _adv_rbounds+4
	bcc @nj_save_j
@nj_p_s1:
	lda <_zp_i
	jsr b6_is_stand
	bcs @nj_save_j
	lda <_zp_st
	clc
	adc #1
	jsr b6_tile_rc
	sta <_zp_i
	lda _adv_custom_chr
	beq @nj_p_s2
	lda _adv_rbounds+2
	cmp _adv_rbounds+4
	bcs @nj_p_s2
	lda <_zp_i
	cmp _adv_rbounds+2
	bcc @nj_p_s2
	cmp _adv_rbounds+4
	bcc @nj_save_j
@nj_p_s2:
	lda <_zp_i
	jsr b6_is_stand
	bcs @nj_save_j
	lda #$F9		; -7 (pit jump!)
	sta <TEMP+9
	lda #0
	sta <TEMP+10
@nj_save_j:
	jmp @nj_save

@nj_air:
	; 3. Airborne: apply ny_vy + ceiling check + gravity + slope/floor landing
	lda <TEMP+9
	bpl @nj_a_down
	; Rising: k = -ny_vy; ey = max(24, ey - k)
	eor #$FF
	clc
	adc #1
	sta <_zp_tmp
	lda <TEMP+6
	sec
	sbc <_zp_tmp
	sta <TEMP+6
	lda <TEMP+7
	sbc #0
	sta <TEMP+7
	bne @nj_a_ceil
	lda <TEMP+6
	cmp #24
	bcs @nj_a_ceil
	lda #24
	sta <TEMP+6
@nj_a_ceil:
	; if ey >= 30: check solid at (ex+6, ey-6)
	lda <TEMP+7
	bne @nj_a_cgo
	lda <TEMP+6
	cmp #30
	bcc @nj_a_grav
@nj_a_cgo:
	lda #6
	jsr b6_ex_col
	; row = (ey - 30) >> 3
	lda <TEMP+6
	sec
	sbc #30
	sta <_zp_py
	lda <TEMP+7
	sbc #0
	lsr a
	ror <_zp_py
	lsr a
	ror <_zp_py
	lsr a
	ror <_zp_py
	lda <_zp_py
	jsr b6_solid_rc
	bcc @nj_a_grav
	lda #0
	sta <TEMP+9
	beq @nj_a_grav
@nj_a_down:
	clc
	adc <TEMP+6
	sta <TEMP+6
	bcc @nj_a_grav
	inc <TEMP+7
@nj_a_grav:
	lda <TEMP+9
	bmi @nj_a_incv
	cmp #6
	bcs @nj_a_land
@nj_a_incv:
	inc <TEMP+9
@nj_a_land:
	lda <TEMP+9
	bpl @nj_a_lgo
	jmp @nj_a_pit
@nj_a_lgo:
	; Landing probe at (ex+6, ey+8)
	lda #6
	jsr b6_ex_col
	lda #8
	jsr b6_ey_row
	cmp #$FF
	beq @nj_a_pit
	sta <_zp_st
	jsr b6_tile_rc
	sta <_zp_i
	lda _adv_custom_chr
	beq @nj_a_std
	lda _adv_rbounds+2
	cmp _adv_rbounds+4
	bcs @nj_a_std
	lda <_zp_i
	cmp _adv_rbounds+2
	bcc @nj_a_std
	cmp _adv_rbounds+4
	bcs @nj_a_std
	; Slope landing
	lda <TEMP+4
	clc
	adc #6
	and #7
	ldx <_zp_i
	cpx _adv_rbounds+3
	bcs @nj_a_slk
	eor #7
@nj_a_slk:
	sta <_zp_vx
	lda <_zp_st
	jsr b6_row_to_ey
	lda <_zp_sx
	clc
	adc <_zp_vx
	sta <_zp_sx
	bcc @nj_a_slc
	inc <_zp_sy
@nj_a_slc:
	; if ey >= slope_ey: snap
	lda <TEMP+6
	cmp <_zp_sx
	lda <TEMP+7
	sbc <_zp_sy
	bcc @nj_a_pit
	lda <_zp_sx
	sta <TEMP+6
	lda <_zp_sy
	sta <TEMP+7
	lda #0
	sta <TEMP+9
	lda #1
	sta <TEMP+10
	bne @nj_save
@nj_a_std:
	lda <_zp_i
	jsr b6_is_stand
	bcc @nj_a_pit
	lda <_zp_st
	jsr b6_row_to_ey
	lda <_zp_sx
	sta <TEMP+6
	lda <_zp_sy
	sta <TEMP+7
	lda #0
	sta <TEMP+9
	lda #1
	sta <TEMP+10
	bne @nj_save
@nj_a_pit:
	; Bottom pit check: ey >= (ADV_ROWS << 3) + 16
	lda ADV_ROWS
	jsr b6_row_to_ey
	lda <TEMP+6
	cmp <_zp_sx
	lda <TEMP+7
	sbc <_zp_sy
	bcc @nj_save
	ldy <TEMP+2
	lda #1
	sta ADV_EN_VX,y
	lda #15
	sta ADV_EN_VY,y
	ldx <TEMP+3
	lda #0
	sta ADV_EN_MINX,x
	lda #1
	sta ADV_EN_MINX+1,x
	lda ADV_CAM_X
	sec
	sbc #28
	sta ADV_EN_X,x
	lda ADV_CAM_X+1
	sbc #0
	bpl @nj_ap_ok
	lda #0
	sta ADV_EN_X,x
@nj_ap_ok:
	sta ADV_EN_X+1,x
	lda #0
	ldx #0
	rts

@nj_save:
	ldx <TEMP+3
	lda <TEMP+4
	sta ADV_EN_X,x
	lda <TEMP+5
	sta ADV_EN_X+1,x
	lda <TEMP+6
	sta ADV_EN_Y,x
	lda <TEMP+7
	sta ADV_EN_Y+1,x
	lda <TEMP+9
	sta ADV_EN_MINX,x
	lda <TEMP+10
	sta ADV_EN_MINX+1,x
	ldy <TEMP+2
	lda <TEMP+8
	sta ADV_EN_VX,y

	; Shuriken timer & player hitbox -> return event bitmask in _zp_tmp
	lda #0
	sta <_zp_tmp
	lda ADV_EN_TMR,y
	sec
	sbc #2
	bcs @nj_tok
	lda #0
@nj_tok:
	cmp #10
	bne @nj_t8
	ora #0
	sta ADV_EN_TMR,y
	lda #1
	sta <_zp_tmp		; bit0 = throw shuriken
	bne @nj_hit
@nj_t8:
	cmp #8
	bne @nj_t0
	sta ADV_EN_TMR,y
	; Only play SFX if on-screen: (ex - cam0) < 244
	lda <TEMP+4
	sec
	sbc ADV_CAM_X
	sta <_zp_sx
	lda <TEMP+5
	sbc ADV_CAM_X+1
	bne @nj_hit
	lda <_zp_sx
	cmp #244
	bcs @nj_hit
	lda #2
	sta <_zp_tmp		; bit1 = shoot SFX
	bne @nj_hit
@nj_t0:
	bne @nj_tsave
	lda #32
@nj_tsave:
	sta ADV_EN_TMR,y

@nj_hit:
	; Player collision: p_alive && (px+12 - ex) <= 21 && py+14 >= ey && py <= ey+9
	lda _p_alive
	beq @nj_ret
	lda ADV_PX
	clc
	adc #12
	sec
	sbc <TEMP+4
	sta <_zp_sx
	lda ADV_PX+1
	adc #0
	sbc <TEMP+5
	bne @nj_ret
	lda <_zp_sx
	cmp #22
	bcs @nj_ret
	; pyb = py + 14 >= ey
	lda ADV_PY
	clc
	adc #14
	sta <_zp_sx
	lda ADV_PY+1
	adc #0
	sta <_zp_sy
	lda <_zp_sx
	cmp <TEMP+6
	lda <_zp_sy
	sbc <TEMP+7
	bcc @nj_ret
	; py <= ey + 9  <=>  !(ey + 9 < py)
	lda <TEMP+6
	clc
	adc #9
	sta <_zp_px
	lda <TEMP+7
	adc #0
	sta <_zp_py
	lda <_zp_px
	cmp ADV_PY
	lda <_zp_py
	sbc ADV_PY+1
	bcc @nj_ret
	; Headstomp check: p_vy[0] > 8 && pyb <= ey + 6
	lda _p_vy
	bmi @nj_hurt
	cmp #9
	bcc @nj_hurt
	lda <TEMP+6
	clc
	adc #6
	sta <_zp_px
	lda <TEMP+7
	adc #0
	sta <_zp_py
	lda <_zp_px
	cmp <_zp_sx
	lda <_zp_py
	sbc <_zp_sy
	bcc @nj_hurt
	lda <_zp_tmp
	ora #4			; bit2 = stomped!
	ldx #0
	rts
@nj_hurt:
	lda <_zp_tmp
	ora #8			; bit3 = hurt player!
	ldx #0
	rts
@nj_ret:
	lda <_zp_tmp
	ldx #0
	rts

; ============================================================================
; BANK6: Fast ASM Ninja wake + round-robin picker + step (~70-420 cyc vs ~2400 C!)
; unsigned char __fastcall__ fast_ninja_tick_b6(unsigned char rr);
; Sets _zp_sa = new n_rr, _zp_i = slot (when returning nonzero).
; Returns 0 = done, $80 = respawn slot _zp_i in C, 1..15 = ev from _fast_ninja_step_b6.
; ============================================================================
_fast_ninja_tick_b6:
	sta <_zp_sa
	lda _frame_cnt
	and #$07
	beq @nt6_w0
	jmp @nt6_pick
@nt6_w0:
	ldy #0
@nt6_wlp:
	lda ADV_EN_TYPE,y
	cmp #4
	bne @nt6_wjnx
	lda ADV_EN_VY,y
	bne @nt6_wjnx
	tya
	asl a
	tax
	lda ADV_EN_X,x
	clc
	adc #8
	sec
	sbc ADV_CAM_X
	sta <TEMP+2
	lda ADV_EN_X+1,x
	adc #0
	sbc ADV_CAM_X+1
	cmp #2
	bcs @nt6_wjnx
	cmp #1
	bne @nt6_wy
	lda <TEMP+2
	cmp #8
	bcs @nt6_wjnx
@nt6_wy:
	lda ADV_ROWS
	cmp #27
	bcc @nt6_wake
	lda ADV_EN_Y,x
	sec
	sbc ADV_CAM_Y
	sta <TEMP+2
	lda ADV_EN_Y+1,x
	sbc ADV_CAM_Y+1
	bne @nt6_wjnx
	lda <TEMP+2
	cmp #232
	bcc @nt6_wake
@nt6_wjnx:
	jmp @nt6_wnx
@nt6_wake:
	lda #1
	sta ADV_EN_VY,y
	lda #18
	sta ADV_EN_TMR,y
	lda #0
	sta ADV_EN_MINX,x
	lda #1
	sta ADV_EN_MINX+1,x
	lda ADV_EN_MAXX,x
	ora ADV_EN_MAXX+1,x
	bne @nt6_wvx
	lda ADV_EN_Y,x
	sta ADV_EN_MAXX,x
	lda ADV_EN_Y+1,x
	sta ADV_EN_MAXX+1,x
@nt6_wvx:
	lda ADV_PX
	cmp ADV_EN_X,x
	lda ADV_PX+1
	sbc ADV_EN_X+1,x
	lda #1
	bcs @nt6_wvs
	lda #$FF
@nt6_wvs:
	sta ADV_EN_VX,y
@nt6_wnx:
	iny
	cpy #10
	bcs @nt6_wret
	jmp @nt6_wlp
@nt6_wret:
	lda #0
	ldx #0
	rts

@nt6_pick:
	ldy <_zp_sa
	cpy #10
	bcc @nt6_p0
	ldy #0
@nt6_p0:
	lda #0
	sta <TEMP+4
	lda #$FF
	sta <TEMP+5
	ldx #10
@nt6_plp:
	lda ADV_EN_TYPE,y
	cmp #4
	bne @nt6_pnx
	lda ADV_EN_VY,y
	beq @nt6_pnx
	inc <TEMP+4
	lda <TEMP+5
	bpl @nt6_pnx
	sty <TEMP+5
@nt6_pnx:
	iny
	cpy #10
	bcc @nt6_pdec
	ldy #0
@nt6_pdec:
	dex
	bne @nt6_plp
	lda <TEMP+4
	beq @nt6_ret0
	cmp #1
	bne @nt6_go
	lda _frame_cnt
	and #$01
	bne @nt6_ret0
@nt6_go:
	ldy <TEMP+5
	sty <_zp_i
	iny
	cpy #10
	bcc @nt6_rrs
	ldy #0
@nt6_rrs:
	sty <_zp_sa
	ldy <TEMP+5
	lda ADV_EN_VY,y
	cmp #2
	bcc @nt6_step1
	sec
	sbc #1
	sta ADV_EN_VY,y
	cmp #2
	bcc @nr6_resp
@nt6_ret0:
	lda #0
	ldx #0
	rts
@nt6_step1:
	lda <_zp_sa
	pha
	tya
	jsr _fast_ninja_step_b6
	tay
	pla
	sta <_zp_sa
	lda <TEMP+2
	sta <_zp_i
	tya
	ldx #0
	rts
@nr6_resp:
	; Off-screen Ninja finished cooldown -> respawn at screen edge in ASM (~110 cyc vs ~1500 C!)
	lda <_zp_sa
	pha
	sty <TEMP+2
	tya
	asl a
	sta <TEMP+3
	tax
	lda ADV_EN_VX,y
	bmi @nr6_left
	; vx > 0: ex = (cam_x >= 6) ? (cam_x - 6) : 2
	lda ADV_CAM_X+1
	bne @nr6_csub6
	lda ADV_CAM_X
	cmp #6
	bcs @nr6_csub6
	lda #2
	sta <TEMP+4
	lda #0
	sta <TEMP+5
	beq @nr6_ey0
@nr6_csub6:
	lda ADV_CAM_X
	sec
	sbc #6
	sta <TEMP+4
	lda ADV_CAM_X+1
	sbc #0
	sta <TEMP+5
	jmp @nr6_ey0
@nr6_left:
	; vx < 0: ex = min(cam_x + 252, (ADV_COLS << 3) - 16)
	lda #0
	sta <_zp_suby
	lda ADV_COLS
	asl a
	rol <_zp_suby
	asl a
	rol <_zp_suby
	asl a
	rol <_zp_suby
	sec
	sbc #16
	sta <_zp_subx
	bcs @nr6_mxok
	dec <_zp_suby
@nr6_mxok:
	lda ADV_CAM_X
	clc
	adc #252
	sta <TEMP+4
	lda ADV_CAM_X+1
	adc #0
	sta <TEMP+5
	lda <TEMP+4
	cmp <_zp_subx
	lda <TEMP+5
	sbc <_zp_suby
	bcc @nr6_ey0
	lda <_zp_subx
	sta <TEMP+4
	lda <_zp_suby
	sta <TEMP+5
@nr6_ey0:
	; ey0 = (ADV_PY >= 24) ? ADV_PY : 24
	lda ADV_PY+1
	bne @nr6_pyok
	lda ADV_PY
	cmp #24
	bcs @nr6_pyok
	lda #24
	sta <TEMP+6
	lda #0
	sta <TEMP+7
	beq @nr6_scan
@nr6_pyok:
	lda ADV_PY
	sta <TEMP+6
	lda ADV_PY+1
	sta <TEMP+7
@nr6_scan:
	lda #6
	jsr b6_ex_col
	lda #9
	jsr b6_ey_row
	sta <_zp_st
	lda #8
	sta <TEMP+8
@nr6_lp:
	lda <_zp_st
	cmp ADV_ROWS
	bcs @nr6_miss
	ldy <_zp_px
	cpy ADV_COLS
	bcs @nr6_hit
	jsr b6_tile_rc
	jsr _adv_tile_col_fast
	cmp #2			; COL_ONEWAY (2)
	bcs @nr6_hit
	inc <_zp_st
	dec <TEMP+8
	bne @nr6_lp
@nr6_miss:
	ldx <TEMP+3
	lda ADV_EN_MAXX,x
	ora ADV_EN_MAXX+1,x
	beq @nr6_fb_py
	lda ADV_EN_MAXX,x
	sta <_zp_sx
	lda ADV_EN_MAXX+1,x
	sta <_zp_sy
	jmp @nr6_store
@nr6_fb_py:
	lda ADV_PY
	sta <_zp_sx
	lda ADV_PY+1
	sta <_zp_sy
	jmp @nr6_store
@nr6_hit:
	lda <_zp_st
	jsr b6_row_to_ey
	ldx <TEMP+3
@nr6_store:
	lda <TEMP+4
	sta ADV_EN_X,x
	lda <TEMP+5
	sta ADV_EN_X+1,x
	lda <_zp_sx
	sta ADV_EN_Y,x
	lda <_zp_sy
	sta ADV_EN_Y+1,x
	lda #0
	sta ADV_EN_MINX,x
	lda #1
	sta ADV_EN_MINX+1,x
	ldy <TEMP+2
	lda #22
	sta ADV_EN_TMR,y
	pla
	sta <_zp_sa
	lda #0
	ldx #0
	rts

; ============================================================================
; BANK6: Fast ASM Wall-Crawling Spider / Hell Fire-Web Spider (EN_SPIDER = 8)
; unsigned char __fastcall__ fast_spider_step_b6(unsigned char start_slot);
; Returns event mask: bit0=spit web, bit1=jump sfx, bit2=stomped, bit3=hurt
; Sets _zp_i = slot when returning nonzero; returns 0 when all slots done.
; ============================================================================
sp_step_ex:
	ldy #0
	tax
	bpl @spx_p
	ldy #$FF
@spx_p:
	txa
	clc
	adc <TEMP+4
	sta <TEMP+4
	tya
	adc <TEMP+5
	sta <TEMP+5
	rts

sp_step_ey:
	ldy #0
	tax
	bpl @spy_p
	ldy #$FF
@spy_p:
	txa
	clc
	adc <TEMP+6
	sta <TEMP+6
	tya
	adc <TEMP+7
	sta <TEMP+7
	rts

sp_col_to_ex:
	ldx #0
	stx <TEMP+5
	asl a
	rol <TEMP+5
	asl a
	rol <TEMP+5
	asl a
	rol <TEMP+5
	sta <TEMP+4
	rts

sp_snap_wl:
	lda <_zp_px
	clc
	adc #1
	jsr sp_col_to_ex
	lda #4
	jmp sp_step_ex

sp_snap_wr:
	lda <_zp_px
	cmp #2
	bcc @swr_ok
	jsr sp_col_to_ex
	lda #$F4		; -12
	jmp sp_step_ex
@swr_ok:
	rts

; C=1 iff |signed16(Y:X)| < A
sp_in_range:
	sta <_zp_tmp
	cpy #0
	bne @sir_neg
	txa
	cmp <_zp_tmp
	bcc @sir_yes
	bcs @sir_no
@sir_neg:
	cpy #$FF
	bne @sir_no
	txa
	eor #$FF
	clc
	adc #1
	beq @sir_no
	cmp <_zp_tmp
	bcc @sir_yes
@sir_no:
	clc
	rts
@sir_yes:
	sec
	rts

; Probe collision at (ex + sext(X), ey + sext(A)).
; Returns COL_* in A; leaves col in _zp_px, row in _zp_py.
sp_col_off:
	pha
	stx <_zp_tmp
	ldy #0
	lda <_zp_tmp
	bpl @sco_xp
	ldy #$FF
@sco_xp:
	clc
	adc <TEMP+4
	sta <_zp_px
	tya
	adc <TEMP+5
	bmi @sco_e1
	lsr a
	ror <_zp_px
	lsr a
	ror <_zp_px
	lsr a
	ror <_zp_px
	tax
	bne @sco_e1
	ldy #0
	pla
	bpl @sco_yp
	ldy #$FF
@sco_yp:
	clc
	adc <TEMP+6
	sta <_zp_py
	tya
	adc <TEMP+7
	sta <_zp_tmp
	lda <_zp_py
	sec
	sbc #24
	sta <_zp_py
	lda <_zp_tmp
	sbc #0
	bmi @sco_e0
	lsr a
	ror <_zp_py
	lsr a
	ror <_zp_py
	lsr a
	ror <_zp_py
	tax
	bne @sco_e0
	lda <_zp_py
	jsr b6_tile_rc
	jmp _adv_tile_col_fast
@sco_e1:
	pla
@sco_e0:
	lda #0
	rts

; C=1 iff standable (COL_ONEWAY=2 or COL_SOLID/CRACKED>=4, never COL_SPIKE=3)
sp_is_stand_off:
	jsr sp_col_off
	cmp #3
	beq @sis_no
	cmp #2
	rts
@sis_no:
	clc
	rts

_fast_spider_step_b6:
	sta <TEMP+2		; start slot
@sp_loop:
	ldy <TEMP+2
	cpy #10
	bcc @sp_chk
	ldx #0
	lda #0
	rts
@sp_chk:
	lda ADV_EN_TYPE,y
	cmp #8			; EN_SPIDER
	beq @sp_load
@sp_jnext:
	jmp @sp_next
@sp_load:
	tya
	asl a
	sta <TEMP+3
	tax
	lda ADV_EN_X,x
	sta <TEMP+4
	lda ADV_EN_X+1,x
	sta <TEMP+5
	lda ADV_EN_Y,x
	sta <TEMP+6
	lda ADV_EN_Y+1,x
	sta <TEMP+7
	lda ADV_EN_VX,y
	sta <TEMP+8
	lda ADV_EN_VY,y
	sta <TEMP+9
	lda ADV_EN_MINX,x
	sta <_zp_i		; st
	lda ADV_EN_MINX+1,x
	sta <TEMP+10		; ph
	lda ADV_EN_MAXX,x
	sta <_zp_st		; prev_st

	; Screen cull X: (ex + 24) - cam_x < 304
	lda <TEMP+4
	clc
	adc #24
	sta <_zp_sx
	lda <TEMP+5
	adc #0
	sta <_zp_sy
	lda <_zp_sx
	sec
	sbc ADV_CAM_X
	sta <_zp_sx
	lda <_zp_sy
	sbc ADV_CAM_X+1
	cmp #2
	bcs @sp_jnext
	cmp #1
	bne @sp_cy
	lda <_zp_sx
	cmp #48
	bcs @sp_jnext
@sp_cy:
	lda ADV_ROWS
	cmp #27
	bcc @sp_delta
	; Screen cull Y (tall): (ey + 24) - cam_y < 272
	lda <TEMP+6
	clc
	adc #24
	sta <_zp_sx
	lda <TEMP+7
	adc #0
	sta <_zp_sy
	lda <_zp_sx
	sec
	sbc ADV_CAM_Y
	sta <_zp_sx
	lda <_zp_sy
	sbc ADV_CAM_Y+1
	cmp #2
	bcc @sp_cy1
	jmp @sp_next
@sp_cy1:
	cmp #1
	bne @sp_delta
	lda <_zp_sx
	cmp #16
	bcc @sp_delta
	jmp @sp_next

@sp_delta:
	; dx = ADV_PX - ex
	lda ADV_PX
	sec
	sbc <TEMP+4
	sta <_zp_subx
	lda ADV_PX+1
	sbc <TEMP+5
	sta <_zp_suby
	; dy = (ADV_PY + 3) - ey
	lda ADV_PY
	clc
	adc #3
	sta <_zp_sx
	lda ADV_PY+1
	adc #0
	sta <_zp_sy
	lda <_zp_sx
	sec
	sbc <TEMP+6
	sta <_zp_vx
	lda <_zp_sy
	sbc <TEMP+7
	sta <_zp_vy

	lda <TEMP+10
	eor #1
	sta <TEMP+10		; ph ^= 1
	lda #0
	sta <_zp_sa		; ev = 0

	; State dispatch
	lda <_zp_i
	beq @sp_st0
	cmp #3
	bcc @sp_jw
	beq @sp_j3
	cmp #4
	beq @sp_j4
	jmp @sp_st5
@sp_jw:	jmp @sp_st12
@sp_j3:	jmp @sp_st3
@sp_j4:	jmp @sp_st4

; --- State 0: INIT (auto-latch left wall, right wall, floor, or air) ---
@sp_st0:
	ldx #$FB		; -5
	lda #0
	jsr sp_col_off
	cmp #4
	bcc @s0_r
	jsr sp_snap_wl
	lda #1
	sta <_zp_i
	sta <TEMP+8
	sta <TEMP+9
	bne @s0_tmr
@s0_r:
	ldx #12
	lda #0
	jsr sp_col_off
	cmp #4
	bcc @s0_f
	jsr sp_snap_wr
	lda #2
	sta <_zp_i
	lda #$FF
	sta <TEMP+8
	lda #1
	sta <TEMP+9
	bne @s0_tmr
@s0_f:
	ldx #4
	lda #8
	jsr sp_is_stand_off
	bcc @s0_a
	lda #3
	sta <_zp_i
	lda <_zp_suby
	bmi @s0_fl
	lda #1
	.byte $2C
@s0_fl:	lda #$FF
	sta <TEMP+8
	lda #0
	sta <TEMP+9
	beq @s0_tmr
@s0_a:
	lda #4
	sta <_zp_i
	lda #0
	sta <TEMP+9
@s0_tmr:
	ldy <TEMP+2
	lda #26
	sta ADV_EN_TMR,y
	jmp @sp_save

; --- State 1/2: WALL_L / WALL_R ---
@sp_st12:
	lda <TEMP+10
	and #1
	beq @sw_tmr
	lda <TEMP+6
	sta <_zp_sx
	lda <TEMP+7
	sta <_zp_sy
	lda <TEMP+9
	jsr sp_step_ey
	ldx #12
	lda <_zp_i
	cmp #1
	bne @sw_wp
	ldx #$FB		; -5
@sw_wp:
	lda #0
	jsr sp_col_off
	cmp #4
	bcc @sw_rev
	ldx #4
	lda <TEMP+9
	bmi @sw_up
	lda #8
	bne @sw_cf
@sw_up:	lda #$F7		; -9
@sw_cf:
	jsr sp_col_off
	cmp #4
	bcc @sw_tmr
@sw_rev:
	lda <_zp_sx
	sta <TEMP+6
	lda <_zp_sy
	sta <TEMP+7
	lda #0
	sec
	sbc <TEMP+9
	sta <TEMP+9
@sw_tmr:
	ldy <TEMP+2
	lda ADV_EN_TMR,y
	beq @sw_act
	sec
	sbc #1
	sta ADV_EN_TMR,y
	jmp @sp_save
@sw_act:
	lda #144
	ldx <_zp_subx
	ldy <_zp_suby
	jsr sp_in_range
	bcc @sw_idle
	lda #112
	ldx <_zp_vx
	ldy <_zp_vy
	jsr sp_in_range
	bcs @sw_do
@sw_idle:
	ldy <TEMP+2
	lda #16
	sta ADV_EN_TMR,y
	jmp @sp_save
@sw_do:
	lda <TEMP+10
	eor #2
	sta <TEMP+10
	and #2
	bne @sw_spit
	; Pounce only if dy >= -8
	lda <_zp_vy
	bpl @sw_pounce
	cmp #$FF
	bne @sw_spit
	lda <_zp_vx
	cmp #$F8
	bcc @sw_spit
@sw_pounce:
	lda <_zp_i
	sta <_zp_st
	lda #4
	sta <_zp_i
	; vx from dx: <-72 -> -2, <0 -> -1, >72 -> 2, >=0 -> 1
	lda <_zp_suby
	bpl @sw_px
	cmp #$FF
	bne @sw_m2
	lda <_zp_subx
	cmp #$B8		; -72
	bcc @sw_m2
	lda #$FF
	bne @sw_svx
@sw_m2:	lda #$FE
	bne @sw_svx
@sw_px:
	bne @sw_p2
	lda <_zp_subx
	cmp #73
	bcs @sw_p2
	lda #1
	bne @sw_svx
@sw_p2:	lda #2
@sw_svx:
	sta <TEMP+8
	lda <_zp_st
	cmp #1
	bne @sw_cl2
	lda <TEMP+8
	beq @sw_f1
	bpl @sw_pok
@sw_f1:	lda #1
	sta <TEMP+8
	bne @sw_pok
@sw_cl2:
	lda <TEMP+8
	bmi @sw_pok
	lda #$FF
	sta <TEMP+8
@sw_pok:
	lda #$FE		; -2
	sta <TEMP+9
	ldy <TEMP+2
	lda #30
	sta ADV_EN_TMR,y
	lda <_zp_sa
	ora #2			; SFX_JUMP
	sta <_zp_sa
	jmp @sp_save
@sw_spit:
	lda <_zp_i
	sta <_zp_st
	lda #5
	sta <_zp_i
	lda <_zp_suby
	bmi @sw_sl
	lda #1
	.byte $2C
@sw_sl:	lda #$FF
	sta <TEMP+8
	ldy <TEMP+2
	lda #20
	sta ADV_EN_TMR,y
	jmp @sp_save

; --- State 3: FLOOR ---
@sp_st3:
	lda <TEMP+10
	and #1
	beq @sf_tmr
	lda <TEMP+4
	sta <_zp_sx
	lda <TEMP+5
	sta <_zp_sy
	lda <TEMP+8
	jsr sp_step_ex
	ldx #12
	lda <TEMP+8
	bpl @sf_wp
	ldx #$FB		; -5
@sf_wp:
	lda #0
	jsr sp_col_off
	cmp #4
	bcc @sf_ldg
	lda <_zp_sx
	sta <TEMP+4
	lda <_zp_sy
	sta <TEMP+5
	ldy <TEMP+2
	lda ADV_EN_TMR,y
	cmp #9
	bcc @sf_rev
	lda <TEMP+8
	bmi @sf_cl1
	jsr sp_snap_wr
	lda #2
	sta <_zp_i
	lda #$FF
	sta <TEMP+8
	bne @sf_cly
@sf_cl1:
	jsr sp_snap_wl
	lda #1
	sta <_zp_i
	sta <TEMP+8
@sf_cly:
	lda #$FF
	sta <TEMP+9
	ldy <TEMP+2
	lda #28
	sta ADV_EN_TMR,y
	jmp @sp_save
@sf_ldg:
	ldx #12
	lda <TEMP+8
	bpl @sf_lp
	ldx #$FB
@sf_lp:
	lda #10
	jsr sp_is_stand_off
	bcs @sf_tmr
	lda <_zp_sx
	sta <TEMP+4
	lda <_zp_sy
	sta <TEMP+5
@sf_rev:
	lda #0
	sec
	sbc <TEMP+8
	sta <TEMP+8
@sf_tmr:
	ldy <TEMP+2
	lda ADV_EN_TMR,y
	beq @sf_act
	sec
	sbc #1
	sta ADV_EN_TMR,y
	jmp @sp_save
@sf_act:
	lda #160
	ldx <_zp_subx
	ldy <_zp_suby
	jsr sp_in_range
	bcc @sf_idle
	lda #96
	ldx <_zp_vx
	ldy <_zp_vy
	jsr sp_in_range
	bcs @sf_do
@sf_idle:
	ldy <TEMP+2
	lda #18
	sta ADV_EN_TMR,y
	jmp @sp_save
@sf_do:
	lda <_zp_suby
	bmi @sf_dl
	lda #1
	.byte $2C
@sf_dl:	lda #$FF
	sta <TEMP+8
	lda <TEMP+10
	eor #2
	sta <TEMP+10
	and #2
	beq @sf_hop
	lda #3
	sta <_zp_st
	lda #5
	sta <_zp_i
	ldy <TEMP+2
	lda #20
	sta ADV_EN_TMR,y
	jmp @sp_save
@sf_hop:
	lda #4
	sta <_zp_i
	lda #$FC		; -4
	sta <TEMP+9
	lda #24
	ldx <_zp_subx
	ldy <_zp_suby
	jsr sp_in_range
	bcc @sf_hok
	lda #0
	sec
	sbc <TEMP+8
	sta <TEMP+8
@sf_hok:
	ldy <TEMP+2
	lda #30
	sta ADV_EN_TMR,y
	lda <_zp_sa
	ora #2			; SFX_JUMP
	sta <_zp_sa
	jmp @sp_save

; --- State 4: AIR ---
@sp_st4:
	lda <TEMP+4
	sta <_zp_sx
	lda <TEMP+5
	sta <_zp_sy
	lda <TEMP+8
	jsr sp_step_ex
	ldx #12
	lda <TEMP+8
	bpl @sa_wp
	ldx #$FB
@sa_wp:
	lda #0
	jsr sp_col_off
	cmp #4
	bcc @sa_grav
	lda <TEMP+8
	bmi @sa_wl
	jsr sp_snap_wr
	lda #2
	sta <_zp_i
	lda #$FF
	sta <TEMP+8
	bne @sa_wy
@sa_wl:
	jsr sp_snap_wl
	lda #1
	sta <_zp_i
	sta <TEMP+8
@sa_wy:
	lda #$FF
	sta <TEMP+9
	ldy <TEMP+2
	lda #28
	sta ADV_EN_TMR,y
	jmp @sp_save
@sa_grav:
	lda <TEMP+9
	jsr sp_step_ey
	lda <TEMP+10
	lsr a
	lsr a
	and #3
	clc
	adc #1
	cmp #3
	bcc @sa_gok
	lda <TEMP+9
	bmi @sa_inc
	cmp #4
	bcs @sa_grs
@sa_inc:
	inc <TEMP+9
@sa_grs:
	lda #0
@sa_gok:
	asl a
	asl a
	sta <_zp_tmp
	lda <TEMP+10
	and #3
	ora <_zp_tmp
	sta <TEMP+10
	lda <TEMP+9
	bpl @sa_flr
	ldx #4
	lda #$F7		; -9
	jsr sp_col_off
	cmp #4
	bcc @sp_save
	lda #0
	sta <TEMP+9
	beq @sp_save
@sa_flr:
	ldx #4
	lda #8
	jsr sp_is_stand_off
	bcc @sa_pit
	lda <_zp_py
	jsr b6_row_to_ey
	lda <_zp_sx
	sta <TEMP+6
	lda <_zp_sy
	sta <TEMP+7
	lda #3
	sta <_zp_i
	lda #0
	sta <TEMP+9
	ldy <TEMP+2
	lda #36
	sta ADV_EN_TMR,y
	jmp @sp_save
@sa_pit:
	lda ADV_ROWS
	jsr b6_row_to_ey
	lda <TEMP+6
	cmp <_zp_sx
	lda <TEMP+7
	sbc <_zp_sy
	bcc @sp_save
	ldy <TEMP+2
	lda #0
	sta ADV_EN_TYPE,y
	jmp @sp_next

; --- State 5: SPIT_WINDUP ---
@sp_st5:
	ldy <TEMP+2
	lda ADV_EN_TMR,y
	beq @s5_end
	sec
	sbc #1
	sta ADV_EN_TMR,y
	cmp #8
	bne @s5_z
	lda <_zp_sa
	ora #1			; spit web!
	sta <_zp_sa
	bne @sp_save
@s5_z:
	bne @sp_save
@s5_end:
	lda <_zp_st
	bne @s5_rs
	lda #3
@s5_rs:
	sta <_zp_i
	ldy <TEMP+2
	lda #42
	sta ADV_EN_TMR,y

@sp_save:
	ldx <TEMP+3
	lda <TEMP+4
	sta ADV_EN_X,x
	lda <TEMP+5
	sta ADV_EN_X+1,x
	lda <TEMP+6
	sta ADV_EN_Y,x
	lda <TEMP+7
	sta ADV_EN_Y+1,x
	lda <_zp_i
	sta ADV_EN_MINX,x
	lda <TEMP+10
	sta ADV_EN_MINX+1,x
	lda <_zp_st
	sta ADV_EN_MAXX,x
	lda #0
	sta ADV_EN_MAXX+1,x
	ldy <TEMP+2
	lda <TEMP+8
	sta ADV_EN_VX,y
	lda <TEMP+9
	sta ADV_EN_VY,y

	; Player contact / headstomp collision
	lda _p_alive
	bne @sp_palv
	jmp @sp_retchk
@sp_palv:
	lda ADV_PX
	clc
	adc #12
	sta <_zp_sx
	lda ADV_PX+1
	adc #0
	sta <_zp_sy
	lda <_zp_sx
	sec
	sbc <TEMP+4
	sta <_zp_sx
	lda <_zp_sy
	sbc <TEMP+5
	bne @sp_retchk
	lda <_zp_sx
	cmp #22
	bcs @sp_retchk
	; pyb = ADV_PY + 14 >= ey
	lda ADV_PY
	clc
	adc #14
	sta <_zp_sx
	lda ADV_PY+1
	adc #0
	sta <_zp_sy
	lda <_zp_sx
	cmp <TEMP+6
	lda <_zp_sy
	sbc <TEMP+7
	bcc @sp_retchk
	; ey + 9 >= ADV_PY
	lda <TEMP+6
	clc
	adc #9
	sta <_zp_px
	lda <TEMP+7
	adc #0
	sta <_zp_py
	lda <_zp_px
	cmp ADV_PY
	lda <_zp_py
	sbc ADV_PY+1
	bcc @sp_retchk
	; Headstomp: p_vy[0] > 0 && ey + 9 >= pyb (_zp_px/_zp_py already hold ey + 9)
	lda _p_vy
	beq @sp_hurt
	bmi @sp_hurt
	lda <_zp_px
	cmp <_zp_sx
	lda <_zp_py
	sbc <_zp_sy
	bcc @sp_hurt
	lda <_zp_sa
	ora #4			; stomped!
	sta <_zp_sa
	bne @sp_retchk
@sp_hurt:
	lda <_zp_sa
	ora #8			; hurt player!
	sta <_zp_sa

@sp_retchk:
	lda <_zp_sa
	beq @sp_next
	lda <TEMP+2
	sta <_zp_i
	ldx #0
	lda <_zp_sa
	rts
@sp_next:
	inc <TEMP+2
	jmp @sp_loop

; ============================================================================
; BANK13: Fast Celeste tile lookup & OAM renderer (~300 cycles vs ~6,500 in C)
; ============================================================================
.segment "BANK13"

ADV_AH_ACTIVE = $7C00 + 166
ADV_AH_X      = $7C00 + 170
ADV_AH_Y      = $7C00 + 178

; unsigned char __fastcall__ fast_b13_tile_at(unsigned char row);
; Caller presets _zp_px = col. Returns tile in A (X=0), or 0 if out of bounds.
_fast_b13_tile_at:
	cmp ADV_ROWS
	bcs @bt_zero
	ldy <_zp_px
	cpy ADV_COLS
	bcs @bt_zero
	ldx ADV_ROWS
	cpx #27
	bcs @bt_tall
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda #0
	sta <PTR
	lda (PTR),y
	ldx #0
	rts
@bt_tall:
	ldx ADV_COLS
	cpx #65
	bcc @bt_s64
	cpx #97
	bcs @bt_s128
	sta <PTR
	asl a
	clc
	adc <PTR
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
	sta <PTR
	lda (PTR),y
	ldx #0
	rts
@bt_s128:
	lsr a
	sta <PTR+1
	lda #0
	ror a
	sta <PTR
	lda <PTR+1
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda (PTR),y
	ldx #0
	rts
@bt_s64:
	lsr a
	ror <PTR
	lsr a
	ror <PTR
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda <PTR
	and #$C0
	sta <PTR
	lda (PTR),y
	ldx #0
	rts
@bt_zero:
	lda #0
	ldx #0
	rts

; Helper: set PTR = &_arena_map[row_off(A)] for BANK13 (flat & tall). Preserves Y & TEMP+2..6.
b13_set_row_ptr:
	ldx ADV_ROWS
	cpx #27
	bcs @b13r_tall
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda #0
	sta <PTR
	rts
@b13r_tall:
	ldx ADV_COLS
	cpx #65
	bcc @b13r_s64
	cpx #97
	bcs @b13r_s128
	sta <PTR
	asl a
	clc
	adc <PTR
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
	sta <PTR
	rts
@b13r_s128:
	lsr a
	sta <PTR+1
	lda #0
	ror a
	sta <PTR
	lda <PTR+1
	clc
	adc #>(_arena_map)
	sta <PTR+1
	rts
@b13r_s64:
	lsr a
	ror <PTR
	lsr a
	ror <PTR
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda <PTR
	and #$C0
	sta <PTR
	rts

; unsigned char __fastcall__ fast_b13_plr_tiles(void);
; Checks ice (sets _adv_on_ice), spring (bit 0), feet crumble (bit 1 -> zp_sx/zp_sy),
; and 2nd/wall crumble (bit 2 -> zp_st/zp_sa) in ~140 cycles!
_fast_b13_plr_tiles:
	lda #0
	sta _adv_on_ice
	sta <TEMP+5		; ret bitmask
	lda _p_alive
	bne @bpt_alive
	ldx #0
	rts
@bpt_alive:
	; 1. Feet row = (py + 15 - 24) >> 3 = (py - 9) >> 3 (only if grounded)
	lda _p_ground
	bne @bpt_gnd
@bpt_jspr:
	jmp @bpt_wall
@bpt_gnd:
	lda ADV_PY
	sec
	sbc #9
	sta <TEMP+2
	lda ADV_PY+1
	sbc #0
	bmi @bpt_jspr
	cmp #8
	bcs @bpt_jspr
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lda <TEMP+2
	cmp ADV_ROWS
	bcs @bpt_jspr
	sta <TEMP+3		; feet row
	jsr b13_set_row_ptr
	; Center foot: col = (px + 6) >> 3 -> check TILE_ICE ($0E)
	lda ADV_PX
	clc
	adc #6
	sta <TEMP+2
	lda ADV_PX+1
	adc #0
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	ldy <TEMP+2
	cpy ADV_COLS
	bcs @bpt_fleft
	lda (PTR),y
	cmp #$0E		; TILE_ICE
	bne @bpt_fleft
	lda #1
	sta _adv_on_ice
@bpt_fleft:
	; Left foot: col = (px + 2) >> 3 -> check TILE_CRUMBLE ($0D)
	lda ADV_PX
	clc
	adc #2
	sta <TEMP+2
	lda ADV_PX+1
	adc #0
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	ldy <TEMP+2
	cpy ADV_COLS
	bcs @bpt_fright
	lda (PTR),y
	cmp #$0D		; TILE_CRUMBLE
	bne @bpt_fright
	sty <_zp_sx
	lda <TEMP+3
	sta <_zp_sy
	lda <TEMP+5
	ora #$02
	sta <TEMP+5
@bpt_fright:
	; Right foot: col = (px + 9) >> 3 -> check TILE_CRUMBLE ($0D)
	lda ADV_PX
	clc
	adc #9
	sta <TEMP+2
	lda ADV_PX+1
	adc #0
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	ldy <TEMP+2
	cpy ADV_COLS
	bcs @bpt_wall
	lda (PTR),y
	cmp #$0D		; TILE_CRUMBLE
	bne @bpt_wall
	sty <_zp_st
	lda <TEMP+3
	sta <_zp_sa
	lda <TEMP+5
	ora #$04
	sta <TEMP+5

@bpt_wall:
	; 2. Wall-slide crumble check (only if p_wall != 0)
	lda _p_wall
	beq @bpt_done
	lda ADV_PY
	sec
	sbc #18			; py + 6 - 24
	sta <TEMP+2
	lda ADV_PY+1
	sbc #0
	bmi @bpt_done
	cmp #8
	bcs @bpt_done
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lda <TEMP+2
	cmp ADV_ROWS
	bcs @bpt_done
	sta <TEMP+3
	jsr b13_set_row_ptr
	lda _p_wall
	cmp #1
	bne @bpt_wr
	lda ADV_PX
	sec
	sbc #1
	sta <TEMP+2
	lda ADV_PX+1
	sbc #0
	jmp @bpt_wsh
@bpt_wr:
	lda ADV_PX
	clc
	adc #12
	sta <TEMP+2
	lda ADV_PX+1
	adc #0
@bpt_wsh:
	bmi @bpt_done
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	lsr a
	ror <TEMP+2
	ldy <TEMP+2
	cpy ADV_COLS
	bcs @bpt_done
	lda (PTR),y
	cmp #$0D		; TILE_CRUMBLE
	bne @bpt_done
	sty <_zp_st
	lda <TEMP+3
	sta <_zp_sa
	lda <TEMP+5
	ora #$04
	sta <TEMP+5
@bpt_done:
	lda <TEMP+5
	ldx #0
	rts

; ============================================================================
; BANK13: Fast ASM step for Vertical Saws, Extra Hazards, Dash Crystals & Chk1..3
; unsigned char __fastcall__ fast_b13_step_ent(void);
; Returns event mask: bit0=hurt, bit1=crys_respawn(_zp_st), bit2=crys_grab(_zp_sa),
;                     bit3=chk1, bit4=chk2, bit5=chk3. (~300 cycles vs ~2,723 C!)
; ============================================================================
ADV_AH_VX     = $7C00 + 186
ADV_AH_MINX   = $7C00 + 190
ADV_AH_MAXX   = $7C00 + 198
ADV_CHK_X     = $7C00 + 264
ADV_CHK_Y     = $7C00 + 266
ADV_CHK_HIT   = $7C00 + 268
ADV_CHK2_X    = $7C00 + 270
ADV_CHK2_Y    = $7C00 + 272

; Helper: check hazard hitbox vs player. Inputs: (_zp_sx,_zp_sy)=hx, (_zp_px,_zp_py)=ay.
; Sets TEMP+7 |= 1 if hit. Preserves X, Y, TEMP+7..10.
b13_haz_hit:
	lda <TEMP+8
	beq @bhh_no
	; (ADV_PX + 12 - hx) <= 20  (< 21)
	lda ADV_PX
	clc
	adc #12
	sec
	sbc <_zp_sx
	sta <TEMP+2
	lda ADV_PX+1
	adc #0
	sbc <_zp_sy
	bne @bhh_no
	lda <TEMP+2
	cmp #21
	bcs @bhh_no
	; |(ADV_PY + 7) - ay| < 10  <=>  (ADV_PY + 16 - ay) < 19
	lda ADV_PY
	clc
	adc #16
	sec
	sbc <_zp_px
	sta <TEMP+2
	lda ADV_PY+1
	adc #0
	sbc <_zp_py
	bne @bhh_no
	lda <TEMP+2
	cmp #19
	bcs @bhh_no
	lda <TEMP+7
	ora #$01
	sta <TEMP+7
@bhh_no:
	rts

_fast_b13_step_ent:
	lda #0
	sta <TEMP+7		; event mask
	; TEMP+8 = can_hurt (_p_alive && !_p_invuln)
	lda _p_alive
	beq @bse_ch0
	lda _p_invuln
	bne @bse_ch0
	lda #1
	bne @bse_chs
@bse_ch0:
	lda #0
@bse_chs:
	sta <TEMP+8

	; 1. Vertical Saws in slots 0..3 (B13_VSAW = $02, 30Hz staggered)
	lda _adv_b13_mask
	and #$02
	bne @bse_vs_go
	jmp @bse_ex
@bse_vs_go:
	lda _frame_cnt
	and #$01
	tay
@bse_vs_lp:
	lda ADV_AH_ACTIVE,y
	cmp #3			; HZ_VSAW
	beq @bse_vs_has
	jmp @bse_vs_nx
@bse_vs_has:
	lda _ah_wait,y
	beq @bse_vs_act
	sec
	sbc #1
	sta _ah_wait,y
	jmp @bse_vs_nx
@bse_vs_act:
	tya
	asl a
	tax
	lda ADV_AH_VX,y
	bne @bse_vs_sp
	lda #1
@bse_vs_sp:
	sta <TEMP+9		; spd
	bmi @bse_vs_up
	; Moving down: y += spd*2; clamp to ah_maxx (or 1-way wrap to ah_minx)
	asl a
	clc
	adc ADV_AH_Y,x
	sta <_zp_px
	lda ADV_AH_Y+1,x
	adc #0
	sta <_zp_py
	lda <_zp_px
	cmp ADV_AH_MAXX,x
	lda <_zp_py
	sbc ADV_AH_MAXX+1,x
	bcs @bse_vs_hit_d
	jmp @bse_vs_sv
@bse_vs_hit_d:
	lda _ah_mode,y
	beq @bse_vs_bnc_d
	sec
	sbc #1
	sta _ah_wait,y
	lda ADV_AH_MINX,x
	sta <_zp_px
	lda ADV_AH_MINX+1,x
	sta <_zp_py
	jmp @bse_vs_sv
@bse_vs_bnc_d:
	lda ADV_AH_MAXX,x
	sta <_zp_px
	lda ADV_AH_MAXX+1,x
	sta <_zp_py
	lda #0
	sec
	sbc <TEMP+9
	sta <TEMP+9
	jmp @bse_vs_sv
@bse_vs_up:
	; Moving up: s = (-spd)*2; if y <= minx + s -> bounce or 1-way wrap to maxx
	eor #$FF
	clc
	adc #1
	asl a
	sta <TEMP+3		; s
	lda ADV_AH_MINX,x
	clc
	adc <TEMP+3
	sta <TEMP+4
	lda ADV_AH_MINX+1,x
	adc #0
	sta <TEMP+5
	; if (minx+s) >= y -> clamp
	lda <TEMP+4
	cmp ADV_AH_Y,x
	lda <TEMP+5
	sbc ADV_AH_Y+1,x
	bcc @bse_vs_sub
	lda _ah_mode,y
	beq @bse_vs_bnc_u
	sec
	sbc #1
	sta _ah_wait,y
	lda ADV_AH_MAXX,x
	sta <_zp_px
	lda ADV_AH_MAXX+1,x
	sta <_zp_py
	jmp @bse_vs_sv
@bse_vs_bnc_u:
	lda ADV_AH_MINX,x
	sta <_zp_px
	lda ADV_AH_MINX+1,x
	sta <_zp_py
	lda #0
	sec
	sbc <TEMP+9
	sta <TEMP+9
	jmp @bse_vs_sv
@bse_vs_sub:
	lda ADV_AH_Y,x
	sec
	sbc <TEMP+3
	sta <_zp_px
	lda ADV_AH_Y+1,x
	sbc #0
	sta <_zp_py
@bse_vs_sv:
	lda <_zp_px
	sta ADV_AH_Y,x
	lda <_zp_py
	sta ADV_AH_Y+1,x
	lda <TEMP+9
	sta ADV_AH_VX,y
	lda _ah_wait,y
	bne @bse_vs_nx
	; Hitbox: hx = ah_x, ay = y + 4
	lda ADV_AH_X,x
	sta <_zp_sx
	lda ADV_AH_X+1,x
	sta <_zp_sy
	lda <_zp_px
	clc
	adc #4
	sta <_zp_px
	bcc @bse_vs_h
	inc <_zp_py
@bse_vs_h:
	jsr b13_haz_hit
@bse_vs_nx:
	iny
	iny
	cpy #4
	bcs @bse_ex
	jmp @bse_vs_lp

	; 2. Extra Hazards in slots 4..7 (B13_EX_HZ = $04)
@bse_ex:
	lda _adv_b13_mask
	and #$04
	bne @bse_ex_go
	jmp @bse_crys
@bse_ex_go:
	ldy #0
@bse_ex_lp:
	lda _ah2_active,y
	beq @bse_ex_skip
	cmp #4			; HZ_PLAT / HZ_VPLAT handled in BANK13 C
	bcc @bse_ex_has
@bse_ex_skip:
	jmp @bse_ex_nx
@bse_ex_has:
	sta <TEMP+10		; kind
	tya
	asl a
	tax
	lda <TEMP+10
	cmp #2			; HZ_FIREBAR
	bne @bse_ex_jsaw
	; Firebar: 60Hz tick
	lda _fb_tick2,y
	clc
	adc _ah2_vx,y
	sta _fb_tick2,y
	lda <TEMP+8
	beq @bse_ex_jnx1
	; Rough AABB: |(px+6) - ah2_minx| < 38 <=> (px+43 - ah2_minx) < 75
	lda ADV_PX
	clc
	adc #43
	sec
	sbc _ah2_minx,x
	sta <TEMP+2
	lda ADV_PX+1
	adc #0
	sbc _ah2_minx+1,x
	bne @bse_ex_jnx1
	lda <TEMP+2
	cmp #75
	bcc @bse_ex_fby
@bse_ex_jnx1:
	jmp @bse_ex_nx
@bse_ex_jsaw:
	jmp @bse_ex_sawchk
@bse_ex_fby:
	; Rough Y: |(py+7) - ah2_y| < 36 <=> (py+42 - ah2_y) < 71
	lda ADV_PY
	clc
	adc #42
	sec
	sbc _ah2_y,x
	sta <TEMP+2
	lda ADV_PY+1
	adc #0
	sbc _ah2_y+1,x
	bne @bse_ex_jnx
	lda <TEMP+2
	cmp #71
	bcs @bse_ex_jnx
	; Exact tip position: ang = (ah2_maxx + (fb_tick2 >> 3)) & 31
	sty <TEMP+6		; save slot
	lda _fb_tick2,y
	lsr a
	lsr a
	lsr a
	clc
	adc _ah2_maxx,x
	and #$1F
	sta <TEMP+3		; ang
	tay
	lda _fb_off,y
	sta <TEMP+2
	lda #0
	ldy <TEMP+2
	bpl @bse_fb_sx
	lda #$FF
@bse_fb_sx:
	sta <_zp_sy
	lda _ah2_minx,x
	clc
	adc <TEMP+2
	sta <_zp_sx
	lda _ah2_minx+1,x
	adc <_zp_sy
	sta <_zp_sy
	lda <_zp_sx
	sec
	sbc #4
	sta <_zp_sx
	bcs @bse_fb_c1
	dec <_zp_sy
@bse_fb_c1:
	lda <TEMP+3
	clc
	adc #8
	and #$1F
	tay
	lda _fb_off,y
	sta <TEMP+2
	lda #0
	ldy <TEMP+2
	bpl @bse_fb_sy
	lda #$FF
@bse_fb_sy:
	sta <_zp_py
	lda _ah2_y,x
	clc
	adc <TEMP+2
	sta <_zp_px
	lda _ah2_y+1,x
	adc <_zp_py
	sta <_zp_py
	ldy <TEMP+6		; restore slot
	jsr b13_haz_hit
@bse_ex_jnx:
	jmp @bse_ex_nx
@bse_ex_sawchk:
	; 30Hz stagger for HZ_SAW and HZ_VSAW
	tya
	eor _frame_cnt
	and #$01
	bne @bse_ex_jnx
	lda <TEMP+10
	cmp #3			; HZ_VSAW
	beq @bse_ev_go
	jmp @bse_ex_hsaw
@bse_ev_go:
	; Extra HZ_VSAW (slot 4+y)
	lda _ah_wait+4,y
	beq @bse_ev_act
	sec
	sbc #1
	sta _ah_wait+4,y
	jmp @bse_ex_nx
@bse_ev_act:
	lda _ah2_vx,y
	bne @bse_ev_sp
	lda #1
@bse_ev_sp:
	sta <TEMP+9
	bmi @bse_ev_up
	asl a
	clc
	adc _ah2_y,x
	sta <_zp_px
	lda _ah2_y+1,x
	adc #0
	sta <_zp_py
	lda <_zp_px
	cmp _ah2_maxx,x
	lda <_zp_py
	sbc _ah2_maxx+1,x
	bcs @bse_ev_hit_d
	jmp @bse_ev_sv
@bse_ev_hit_d:
	lda _ah_mode+4,y
	beq @bse_ev_bnc_d
	sec
	sbc #1
	sta _ah_wait+4,y
	lda _ah2_minx,x
	sta <_zp_px
	lda _ah2_minx+1,x
	sta <_zp_py
	jmp @bse_ev_sv
@bse_ev_bnc_d:
	lda _ah2_maxx,x
	sta <_zp_px
	lda _ah2_maxx+1,x
	sta <_zp_py
	lda #0
	sec
	sbc <TEMP+9
	sta <TEMP+9
	jmp @bse_ev_sv
@bse_ev_up:
	eor #$FF
	clc
	adc #1
	asl a
	sta <TEMP+3
	lda _ah2_minx,x
	clc
	adc <TEMP+3
	sta <TEMP+4
	lda _ah2_minx+1,x
	adc #0
	sta <TEMP+5
	lda <TEMP+4
	cmp _ah2_y,x
	lda <TEMP+5
	sbc _ah2_y+1,x
	bcc @bse_ev_sub
	lda _ah_mode+4,y
	beq @bse_ev_bnc_u
	sec
	sbc #1
	sta _ah_wait+4,y
	lda _ah2_maxx,x
	sta <_zp_px
	lda _ah2_maxx+1,x
	sta <_zp_py
	jmp @bse_ev_sv
@bse_ev_bnc_u:
	lda _ah2_minx,x
	sta <_zp_px
	lda _ah2_minx+1,x
	sta <_zp_py
	lda #0
	sec
	sbc <TEMP+9
	sta <TEMP+9
	jmp @bse_ev_sv
@bse_ev_sub:
	lda _ah2_y,x
	sec
	sbc <TEMP+3
	sta <_zp_px
	lda _ah2_y+1,x
	sbc #0
	sta <_zp_py
@bse_ev_sv:
	lda <_zp_px
	sta _ah2_y,x
	lda <_zp_py
	sta _ah2_y+1,x
	lda <TEMP+9
	sta _ah2_vx,y
	lda _ah_wait+4,y
	bne @bse_ex_jnx2
	lda _ah2_x,x
	sta <_zp_sx
	lda _ah2_x+1,x
	sta <_zp_sy
	lda <_zp_px
	clc
	adc #4
	sta <_zp_px
	bcc @bse_ev_h
	inc <_zp_py
@bse_ev_h:
	jsr b13_haz_hit
@bse_ex_jnx2:
	jmp @bse_ex_nx
@bse_ex_hsaw:
	; Extra HZ_SAW (slot 4+y): signed speed |vx|*2 + 1-way loop support
	lda _ah_wait+4,y
	beq @bse_eh_act
	sec
	sbc #1
	sta _ah_wait+4,y
	jmp @bse_ex_nx
@bse_eh_act:
	lda _ah2_vx,y
	bne @bse_eh_sp
	lda #1
@bse_eh_sp:
	sta <TEMP+9
	bmi @bse_eh_l
	asl a
	clc
	adc _ah2_x,x
	sta <_zp_sx
	lda _ah2_x+1,x
	adc #0
	sta <_zp_sy
	lda <_zp_sx
	cmp _ah2_maxx,x
	lda <_zp_sy
	sbc _ah2_maxx+1,x
	bcs @bse_eh_hit_r
	jmp @bse_eh_sv
@bse_eh_hit_r:
	lda _ah_mode+4,y
	beq @bse_eh_bnc_r
	sec
	sbc #1
	sta _ah_wait+4,y
	lda _ah2_minx,x
	sta <_zp_sx
	lda _ah2_minx+1,x
	sta <_zp_sy
	jmp @bse_eh_sv
@bse_eh_bnc_r:
	lda _ah2_maxx,x
	sta <_zp_sx
	lda _ah2_maxx+1,x
	sta <_zp_sy
	lda #0
	sec
	sbc <TEMP+9
	sta <TEMP+9
	jmp @bse_eh_sv
@bse_eh_l:
	eor #$FF
	clc
	adc #1
	asl a
	sta <TEMP+3
	lda _ah2_minx,x
	clc
	adc <TEMP+3
	sta <TEMP+4
	lda _ah2_minx+1,x
	adc #0
	sta <TEMP+5
	lda <TEMP+4
	cmp _ah2_x,x
	lda <TEMP+5
	sbc _ah2_x+1,x
	bcc @bse_eh_sub
	lda _ah_mode+4,y
	beq @bse_eh_bnc_l
	sec
	sbc #1
	sta _ah_wait+4,y
	lda _ah2_maxx,x
	sta <_zp_sx
	lda _ah2_maxx+1,x
	sta <_zp_sy
	jmp @bse_eh_sv
@bse_eh_bnc_l:
	lda _ah2_minx,x
	sta <_zp_sx
	lda _ah2_minx+1,x
	sta <_zp_sy
	lda #0
	sec
	sbc <TEMP+9
	sta <TEMP+9
	jmp @bse_eh_sv
@bse_eh_sub:
	lda _ah2_x,x
	sec
	sbc <TEMP+3
	sta <_zp_sx
	lda _ah2_x+1,x
	sbc #0
	sta <_zp_sy
@bse_eh_sv:
	lda <_zp_sx
	sta _ah2_x,x
	lda <_zp_sy
	sta _ah2_x+1,x
	lda <TEMP+9
	sta _ah2_vx,y
	lda _ah_wait+4,y
	bne @bse_ex_nx
	lda _ah2_y,x
	clc
	adc #4
	sta <_zp_px
	lda _ah2_y+1,x
	adc #0
	sta <_zp_py
	jsr b13_haz_hit
@bse_ex_nx:
	iny
	cpy #8
	bcs @bse_crys
	jmp @bse_ex_lp

	; 3. Dash Crystals (B13_CRYS = $08, 30Hz staggered)
@bse_crys:
	lda _adv_b13_mask
	and #$08
	beq @bse_chk
	lda _frame_cnt
	and #$01
	tay
@bse_cr_lp:
	lda ADV_AP_TYPE,y
	cmp #10			; PUP_CRYSTAL
	bne @bse_cr_nx
	lda _crys_tmr,y
	beq @bse_cr_act
	sec
	sbc #2
	bcs @bse_cr_svt
	lda #0
@bse_cr_svt:
	sta _crys_tmr,y
	bne @bse_cr_nx
	sty <_zp_st		; crystal respawned slot
	lda <TEMP+7
	ora #$02
	sta <TEMP+7
	bne @bse_cr_nx
@bse_cr_act:
	lda _p_alive
	beq @bse_cr_nx
	tya
	asl a
	tax
	; (ADV_PX + 12 - ap_x) <= 22 (< 23)
	lda ADV_PX
	clc
	adc #12
	sec
	sbc ADV_AP_X,x
	sta <TEMP+2
	lda ADV_PX+1
	adc #0
	sbc ADV_AP_X+1,x
	bne @bse_cr_nx
	lda <TEMP+2
	cmp #23
	bcs @bse_cr_nx
	; |(ADV_PY + 7) - (ap_y + 4)| < 12 <=> (ADV_PY + 14 - ap_y) < 23
	lda ADV_PY
	clc
	adc #14
	sec
	sbc ADV_AP_Y,x
	sta <TEMP+2
	lda ADV_PY+1
	adc #0
	sbc ADV_AP_Y+1,x
	bne @bse_cr_nx
	lda <TEMP+2
	cmp #23
	bcs @bse_cr_nx
	sty <_zp_sa		; crystal grabbed slot
	lda <TEMP+7
	ora #$04
	sta <TEMP+7
@bse_cr_nx:
	iny
	iny
	cpy #6
	bcc @bse_cr_lp

	; 4. Checkpoints (chk1, chk2, chk3) — instant frame-1 trigger
@bse_chk:
	lda _p_alive
	bne @bse_c_go
	jmp @bse_done
@bse_c_go:
	; Precompute pr = ADV_PX + 12 in (TEMP+2, TEMP+3)
	lda ADV_PX
	clc
	adc #12
	sta <TEMP+2
	lda ADV_PX+1
	adc #0
	sta <TEMP+3
	; TEMP+4 = tall flag
	lda #0
	ldx ADV_ROWS
	cpx #27
	bcc @bse_ct
	lda #1
@bse_ct:
	sta <TEMP+4

	; chk1
	lda ADV_CHK_HIT
	and #$01
	bne @bse_c2
	lda ADV_CHK_X
	ora ADV_CHK_X+1
	beq @bse_c2
	lda ADV_CHK_X
	sta <_zp_sx
	lda ADV_CHK_X+1
	sta <_zp_sy
	lda ADV_CHK_Y
	sta <_zp_px
	lda ADV_CHK_Y+1
	sta <_zp_py
	jsr @bse_chk_box
	bcc @bse_c2
	lda <TEMP+7
	ora #$08
	sta <TEMP+7

@bse_c2:
	lda ADV_CHK_HIT
	and #$02
	bne @bse_c3
	lda ADV_CHK2_X
	ora ADV_CHK2_X+1
	beq @bse_c3
	lda ADV_CHK2_X
	sta <_zp_sx
	lda ADV_CHK2_X+1
	sta <_zp_sy
	lda ADV_CHK2_Y
	sta <_zp_px
	lda ADV_CHK2_Y+1
	sta <_zp_py
	jsr @bse_chk_box
	bcc @bse_c3
	lda <TEMP+7
	ora #$10
	sta <TEMP+7

@bse_c3:
	lda _adv_chk3_hit
	bne @bse_done
	lda _adv_chk3_x
	ora _adv_chk3_x+1
	beq @bse_done
	lda _adv_chk3_x
	sta <_zp_sx
	lda _adv_chk3_x+1
	sta <_zp_sy
	lda _adv_chk3_y
	sta <_zp_px
	lda _adv_chk3_y+1
	sta <_zp_py
	jsr @bse_chk_box
	bcc @bse_done
	lda <TEMP+7
	ora #$20
	sta <TEMP+7
@bse_done:
	lda <TEMP+7
	ldx #0
	rts

; Helper: C=1 iff player triggers checkpoint at (_zp_sx,_zp_sy)=fx, (_zp_px,_zp_py)=fy
@bse_chk_box:
	; Common check: pr >= fx
	lda <TEMP+2
	cmp <_zp_sx
	lda <TEMP+3
	sbc <_zp_sy
	bcc @bcb_no
	lda <TEMP+4
	beq @bcb_yes		; flat stage: pr >= fx is sufficient!
	; Tall: px <= fx + 16  <=>  !(fx + 16 < px)
	lda <_zp_sx
	clc
	adc #16
	sta <TEMP+5
	lda <_zp_sy
	adc #0
	sta <TEMP+6
	lda <TEMP+5
	cmp ADV_PX
	lda <TEMP+6
	sbc ADV_PX+1
	bcc @bcb_no
	; py + 14 >= fy - 8  <=>  py + 22 >= fy
	lda ADV_PY
	clc
	adc #22
	sta <TEMP+5
	lda ADV_PY+1
	adc #0
	sta <TEMP+6
	lda <TEMP+5
	cmp <_zp_px
	lda <TEMP+6
	sbc <_zp_py
	bcc @bcb_no
	; py <= fy + 16  <=>  !(fy + 16 < py)
	lda <_zp_px
	clc
	adc #16
	sta <TEMP+5
	lda <_zp_py
	adc #0
	sta <TEMP+6
	lda <TEMP+5
	cmp ADV_PY
	lda <TEMP+6
	sbc ADV_PY+1
	bcc @bcb_no
@bcb_yes:
	sec
	rts
@bcb_no:
	clc
	rts

; void __fastcall__ fast_b13_oam(void);
; Draws vertical saws (0..3), extra hazards (4..7), Dash Crystals, and 3rd Checkpoint.
_fast_b13_oam:
	lda _adv_b13_mask
	beq @bo_ret
	lda ADV_BOSS_LOCK
	beq @bo_go
@bo_ret:
	rts
@bo_go:
	; TEMP+4 = tall (0 if rows<=26, 1 if rows>26)
	lda #0
	ldx ADV_ROWS
	cpx #27
	bcc @bo_st_t
	lda #1
@bo_st_t:
	sta <TEMP+4

	; 1. Main hazards in slots 0..3 (HZ_SAW=1, HZ_FIREBAR=2, HZ_VSAW=3; B13_VSAW = $02)
	lda _adv_b13_mask
	and #$02
	bne @bo_vs_go
	jmp @bo_ex_hz
@bo_vs_go:
	ldy #0
@bo_vs_lp:
	lda ADV_AH_ACTIVE,y
	beq @bo_vs_skip
	cmp #4			; HZ_PLAT / HZ_VPLAT drawn in BANK13 C
	bcc @bo_vs_has
@bo_vs_skip:
	jmp @bo_vs_nx
@bo_vs_has:
	sta <TEMP+5		; kind (1=saw, 2=firebar, 3=vsaw)
	tya
	asl a
	tax
	lda <TEMP+5
	cmp #2			; HZ_FIREBAR
	beq @bo_vs_fb
	; HZ_SAW (1) or HZ_VSAW (3)
	lda _ah_wait,y
	bne @bo_vs_jnx
	lda ADV_AH_X,x
	sec
	sbc ADV_CAM_X
	sta <_zp_sx
	lda ADV_AH_X+1,x
	sbc ADV_CAM_X+1
	bne @bo_vs_jnx
	lda <_zp_sx
	cmp #248
	bcs @bo_vs_jnx
	lda <TEMP+4
	beq @bo_vs_fy
	lda ADV_AH_Y,x
	sec
	sbc ADV_CAM_Y
	sta <_zp_sy
	lda ADV_AH_Y+1,x
	sbc ADV_CAM_Y+1
	bne @bo_vs_jnx
	jmp @bo_vs_yc
@bo_vs_jnx:
	jmp @bo_vs_nx
@bo_vs_fy:
	lda ADV_AH_Y+1,x
	bne @bo_vs_jnx
	lda ADV_AH_Y,x
	sta <_zp_sy
@bo_vs_yc:
	lda <_zp_sy
	cmp #224
	bcs @bo_vs_jnx
	lda _frame_cnt
	and #$04
	beq @bo_vs_t2
	lda #$38		; SPR_SHURIKEN1
	bne @bo_vs_t0
@bo_vs_t2:
	lda #$39		; SPR_SHURIKEN2
@bo_vs_t0:
	sta <_zp_st
	lda <TEMP+5
	cmp #3
	beq @bo_vs_p3
	lda #0
	beq @bo_vs_sp
@bo_vs_p3:
	lda #3
@bo_vs_sp:
	sta <_zp_sa
	jsr b13_draw_saw16
	jmp @bo_vs_nx
@bo_vs_fb:
	; Main Firebar (slots 0..3): cull (ah_minx + 32 - cam_x) < 312
	lda ADV_AH_MINX,x
	clc
	adc #32
	sec
	sbc ADV_CAM_X
	sta <TEMP+2
	lda ADV_AH_MINX+1,x
	adc #0
	sbc ADV_CAM_X+1
	cmp #2
	bcs @bo_vs_jnx
	cmp #1
	bne @bo_mfb_ok
	lda <TEMP+2
	cmp #56
	bcs @bo_vs_jnx
@bo_mfb_ok:
	lda _fb_tick,y
	lsr a
	lsr a
	lsr a
	clc
	adc ADV_AH_MAXX,x
	and #$1F
	sta <TEMP+3		; ph
	sty <TEMP+5		; save i
	tay
	lda _fb_off,y
	sta <TEMP+2
	lda #0
	ldy <TEMP+2
	bpl @bo_mfb_px
	lda #$FF
@bo_mfb_px:
	sta <PTR+1
	lda ADV_AH_MINX,x
	clc
	adc <TEMP+2
	sta <PTR
	lda ADV_AH_MINX+1,x
	adc <PTR+1
	sta <PTR+1
	lda <PTR
	sec
	sbc #4
	sta <PTR
	bcs @bo_mfb_c1
	dec <PTR+1
@bo_mfb_c1:
	lda <PTR
	sec
	sbc ADV_CAM_X
	sta <_zp_sx
	lda <PTR+1
	sbc ADV_CAM_X+1
	bne @bo_mfb_skip
	lda <_zp_sx
	cmp #244
	bcs @bo_mfb_skip
	lda <TEMP+3
	clc
	adc #8
	and #$1F
	tay
	lda _fb_off,y
	sta <TEMP+2
	lda #0
	ldy <TEMP+2
	bpl @bo_mfb_py
	lda #$FF
@bo_mfb_py:
	sta <PTR+1
	lda ADV_AH_Y,x
	clc
	adc <TEMP+2
	sta <PTR
	lda ADV_AH_Y+1,x
	adc <PTR+1
	sta <PTR+1
	lda <PTR
	sec
	sbc #4
	sta <PTR
	bcs @bo_mfb_c2
	dec <PTR+1
@bo_mfb_c2:
	lda <TEMP+4
	beq @bo_mfb_fy
	lda <PTR
	sec
	sbc ADV_CAM_Y
	sta <_zp_sy
	lda <PTR+1
	sbc ADV_CAM_Y+1
	bne @bo_mfb_skip
	jmp @bo_mfb_yc
@bo_mfb_fy:
	lda <PTR+1
	bne @bo_mfb_skip
	lda <PTR
	sta <_zp_sy
@bo_mfb_yc:
	lda <_zp_sy
	cmp #232
	bcs @bo_mfb_skip
	lda #$58		; SPR_FIREBALL
	sta <_zp_st
	lda #0
	sta <_zp_sa
	jsr _fast_spr
@bo_mfb_skip:
	ldy <TEMP+5
@bo_vs_nx:
	iny
	cpy #4
	bcs @bo_ex_hz
	jmp @bo_vs_lp

	; 2. Extra hazards in slots 4..7 (B13_EX_HZ = $04)
@bo_ex_hz:
	lda _adv_b13_mask
	and #$04
	bne @bo_ex_go
	jmp @bo_crys
@bo_ex_go:
	ldy #0
@bo_ex_lp:
	lda _ah2_active,y
	beq @bo_ex_skip
	cmp #4			; HZ_PLAT / HZ_VPLAT drawn in BANK13 C
	bcc @bo_ex_has
@bo_ex_skip:
	jmp @bo_ex_nx
@bo_ex_has:
	sta <TEMP+5		; kind
	tya
	asl a
	tax			; x = i*2
	lda <TEMP+5
	cmp #2			; HZ_FIREBAR
	beq @bo_ex_fb
	; HZ_SAW (1) or HZ_VSAW (3)
	lda _ah_wait+4,y
	bne @bo_ex_jnx
	lda _ah2_x,x
	sec
	sbc ADV_CAM_X
	sta <_zp_sx
	lda _ah2_x+1,x
	sbc ADV_CAM_X+1
	bne @bo_ex_jnx
	lda <_zp_sx
	cmp #248
	bcs @bo_ex_jnx
	lda <TEMP+4
	beq @bo_ex_fy
	lda _ah2_y,x
	sec
	sbc ADV_CAM_Y
	sta <_zp_sy
	lda _ah2_y+1,x
	sbc ADV_CAM_Y+1
	bne @bo_ex_jnx
	jmp @bo_ex_yc
@bo_ex_jnx:
	jmp @bo_ex_nx
@bo_ex_fy:
	lda _ah2_y+1,x
	bne @bo_ex_jnx
	lda _ah2_y,x
	sta <_zp_sy
@bo_ex_yc:
	lda <_zp_sy
	cmp #224
	bcs @bo_ex_jnx
	lda _frame_cnt
	and #$04
	beq @bo_ex_t2
	lda #$38
	bne @bo_ex_t0
@bo_ex_t2:
	lda #$39
@bo_ex_t0:
	sta <_zp_st
	lda <TEMP+5
	cmp #3
	beq @bo_ex_p3
	lda #0
	beq @bo_ex_sp
@bo_ex_p3:
	lda #3
@bo_ex_sp:
	sta <_zp_sa
	jsr b13_draw_saw16
	jmp @bo_ex_nx
@bo_ex_fb:
	; Firebar: cull (hmin + 32 - cam_x) < 312
	lda _ah2_minx,x
	clc
	adc #32
	sec
	sbc ADV_CAM_X
	sta <TEMP+2
	lda _ah2_minx+1,x
	adc #0
	sbc ADV_CAM_X+1
	cmp #2
	bcs @bo_ex_jnx
	cmp #1
	bne @bo_fb_ok
	lda <TEMP+2
	cmp #56			; 312 - 256
	bcs @bo_ex_jnx
@bo_fb_ok:
	; ph = (ah2_maxx[i] + (fb_tick2[i] >> 3)) & 31
	lda _fb_tick2,y
	lsr a
	lsr a
	lsr a
	clc
	adc _ah2_maxx,x
	and #$1F
	sta <TEMP+3		; ph
	; bx = ah2_minx + (signed)fb_off[ph] - 4 -> clip vs cam_x
	sty <TEMP+5		; save i
	tay
	lda _fb_off,y
	sta <TEMP+2
	lda #0
	ldy <TEMP+2
	bpl @bo_fb_px
	lda #$FF
@bo_fb_px:
	sta <PTR+1		; sign_ext(fb_off[ph])
	lda _ah2_minx,x
	clc
	adc <TEMP+2
	sta <PTR
	lda _ah2_minx+1,x
	adc <PTR+1
	sta <PTR+1
	lda <PTR
	sec
	sbc #4
	sta <PTR
	bcs @bo_fb_c1
	dec <PTR+1
@bo_fb_c1:
	lda <PTR
	sec
	sbc ADV_CAM_X
	sta <_zp_sx
	lda <PTR+1
	sbc ADV_CAM_X+1
	bne @bo_fb_skip
	lda <_zp_sx
	cmp #248
	bcs @bo_fb_skip
	; by = ah2_y + (signed)fb_off[(ph+8)&31] - 4 -> clip
	lda <TEMP+3
	clc
	adc #8
	and #$1F
	tay
	lda _fb_off,y
	sta <TEMP+2
	lda #0
	ldy <TEMP+2
	bpl @bo_fb_py
	lda #$FF
@bo_fb_py:
	sta <PTR+1
	lda _ah2_y,x
	clc
	adc <TEMP+2
	sta <PTR
	lda _ah2_y+1,x
	adc <PTR+1
	sta <PTR+1
	lda <PTR
	sec
	sbc #4
	sta <PTR
	bcs @bo_fb_c2
	dec <PTR+1
@bo_fb_c2:
	lda <TEMP+4
	beq @bo_fb_fy
	lda <PTR
	sec
	sbc ADV_CAM_Y
	sta <_zp_sy
	lda <PTR+1
	sbc ADV_CAM_Y+1
	bne @bo_fb_skip
	jmp @bo_fb_yc
@bo_fb_fy:
	lda <PTR+1
	bne @bo_fb_skip
	lda <PTR
	sta <_zp_sy
@bo_fb_yc:
	lda <_zp_sy
	cmp #224
	bcs @bo_fb_skip
	lda #$58		; SPR_FIREBALL
	sta <_zp_st
	lda _frame_cnt
	and #$04
	beq @bo_fb_a3
	lda #0
	beq @bo_fb_a0
@bo_fb_a3:
	lda #3
@bo_fb_a0:
	sta <_zp_sa
	jsr _fast_spr
@bo_fb_skip:
	ldy <TEMP+5		; restore i
@bo_ex_nx:
	iny
	cpy #8
	bcs @bo_crys
	jmp @bo_ex_lp

	; 3. Dash Crystals (PUP_CRYSTAL = 10, B13_CRYS = $08)
@bo_crys:
	lda _adv_b13_mask
	and #$08
	bne @bo_cr_go
	jmp @bo_chk3
@bo_cr_go:
	ldy #0
@bo_cr_lp:
	lda ADV_AP_TYPE,y
	cmp #10			; PUP_CRYSTAL
	beq @bo_cr_has
@bo_cr_jnx:
	jmp @bo_cr_nx
@bo_cr_has:
	tya
	asl a
	tax
	lda ADV_AP_X,x
	sec
	sbc ADV_CAM_X
	sta <_zp_sx
	lda ADV_AP_X+1,x
	sbc ADV_CAM_X+1
	bne @bo_cr_nx
	lda <_zp_sx
	cmp #248
	bcs @bo_cr_nx
	lda <TEMP+4
	beq @bo_cr_fy
	lda ADV_AP_Y,x
	sec
	sbc ADV_CAM_Y
	sta <_zp_sy
	lda ADV_AP_Y+1,x
	sbc ADV_CAM_Y+1
	bne @bo_cr_nx
	jmp @bo_cr_yc
@bo_cr_fy:
	lda ADV_AP_Y+1,x
	bne @bo_cr_nx
	lda ADV_AP_Y,x
	sta <_zp_sy
@bo_cr_yc:
	lda <_zp_sy
	cmp #224
	bcs @bo_cr_nx
	lda _crys_tmr,y
	bne @bo_cr_cd
	lda _frame_cnt
	and #$08
	beq @bo_cr_nb
	inc <_zp_sy
@bo_cr_nb:
	lda #$45		; Spirit Magatama Dash Refresh Crystal (pt1_adv_enemies)
	sta <_zp_st
	lda _frame_cnt
	and #$04
	beq @bo_cr_p1
	lda #3
	bne @bo_cr_p0
@bo_cr_p1:
	lda #1
@bo_cr_p0:
	sta <_zp_sa
	jsr _fast_spr
	jmp @bo_cr_nx
@bo_cr_cd:
	lda _frame_cnt
	and #$04
	bne @bo_cr_nx
	inc <_zp_sx
	inc <_zp_sx
	inc <_zp_sy
	inc <_zp_sy
	lda #$28		; SPR_AIM_DOT
	sta <_zp_st
	lda #1
	sta <_zp_sa
	jsr _fast_spr
@bo_cr_nx:
	iny
	cpy #6			; MAX_ADV_PUPS
	bcs @bo_chk3
	jmp @bo_cr_lp

	; 4. 3rd Checkpoint Flagpole (B13_CHK3 = $10; skipped on custom CHR stages which use BG Torii!)
@bo_chk3:
	lda _adv_custom_chr
	bne @bo_c3_done
	lda _adv_b13_mask
	and #$10
	beq @bo_c3_done
	lda _adv_chk3_x
	sec
	sbc ADV_CAM_X
	sta <_zp_sx
	lda _adv_chk3_x+1
	sbc ADV_CAM_X+1
	bne @bo_c3_done
	lda <_zp_sx
	cmp #248
	bcs @bo_c3_done
	lda <TEMP+4
	beq @bo_c3_fy
	lda _adv_chk3_y
	sec
	sbc ADV_CAM_Y
	sta <TEMP+2
	lda _adv_chk3_y+1
	sbc ADV_CAM_Y+1
	bne @bo_c3_done
	jmp @bo_c3_yc
@bo_c3_done:
	jmp @bo_plats
@bo_c3_fy:
	lda _adv_chk3_y+1
	bne @bo_c3_done
	lda _adv_chk3_y
	sta <TEMP+2
@bo_c3_yc:
	lda <TEMP+2
	cmp #12
	bcc @bo_c3_done
	cmp #224
	bcs @bo_c3_done
	; 4 sprites: top (sy-10), pole (sy-2), pole (sy+6), flag (sx+5, sy-9 or sy+5)
	sec
	sbc #10
	sta <_zp_sy
	lda #$59		; SPR_FLAG_TOP
	sta <_zp_st
	lda #3
	sta <_zp_sa
	jsr _fast_spr
	lda <TEMP+2
	sec
	sbc #2
	sta <_zp_sy
	lda #$5A		; SPR_FLAG_POLE
	sta <_zp_st
	jsr _fast_spr
	lda <TEMP+2
	clc
	adc #6
	sta <_zp_sy
	jsr _fast_spr
	lda <_zp_sx
	clc
	adc #5
	sta <_zp_sx
	lda _adv_chk3_hit
	bne @bo_c3_hit
	lda <TEMP+2
	clc
	adc #5
	sta <_zp_sy
	lda #$5B		; SPR_FLAG_0
	sta <_zp_st
	lda #1
	sta <_zp_sa
	jsr _fast_spr
	jmp @bo_plats
@bo_c3_hit:
	lda <TEMP+2
	sec
	sbc #9
	sta <_zp_sy
	lda _frame_cnt
	and #$08
	beq @bo_c3_f0
	lda #$5C		; SPR_FLAG_1
	bne @bo_c3_fa
@bo_c3_f0:
	lda #$5B		; SPR_FLAG_0
@bo_c3_fa:
	sta <_zp_st
	lda #0
	sta <_zp_sa
	jsr _fast_spr

	; 5. Moving Track Platforms (B13_PLAT = $40; HZ_PLAT=4 pal2, HZ_VPLAT=5 pal3)
@bo_plats:
	lda _adv_b13_mask
	and #$40
	beq @bo_icicles
	ldy #0
@bo_p1_lp:
	lda ADV_AH_ACTIVE,y
	cmp #4
	bcc @bo_p1_nx
	cmp #6
	bcs @bo_p1_nx
	cmp #5
	beq @bo_p1_p3
	lda #2
	bne @bo_p1_go
@bo_p1_p3:
	lda #3
@bo_p1_go:
	sta <TEMP+6		; pal
	tya
	asl a
	tax
	lda ADV_AH_X,x
	sta <TEMP+2
	lda ADV_AH_X+1,x
	sta <TEMP+3
	lda ADV_AH_Y,x
	sta <_zp_px
	lda ADV_AH_Y+1,x
	sta <_zp_py
	jsr b13_draw_plat3
@bo_p1_nx:
	iny
	cpy #4
	bcc @bo_p1_lp
	ldy #0
@bo_p2_lp:
	lda _ah2_active,y
	cmp #4
	bcc @bo_p2_nx
	cmp #6
	bcs @bo_p2_nx
	cmp #5
	beq @bo_p2_p3
	lda #2
	bne @bo_p2_go
@bo_p2_p3:
	lda #3
@bo_p2_go:
	sta <TEMP+6		; pal
	tya
	asl a
	tax
	lda _ah2_x,x
	sta <TEMP+2
	lda _ah2_x+1,x
	sta <TEMP+3
	lda _ah2_y,x
	sta <_zp_px
	lda _ah2_y+1,x
	sta <_zp_py
	jsr b13_draw_plat3
@bo_p2_nx:
	iny
	cpy #8
	bcc @bo_p2_lp

	; 6. Falling Icicles / Stalactites (B13_ICICLE = $80, states 1 & 2)
@bo_icicles:
	lda _adv_b13_mask
	and #$80
	beq @bo_ic_end
	lda _ic_cnt
	beq @bo_ic_end
	ldy #0
@bo_ic_lp:
	lda _ic_st,y
	and #$C0
	beq @bo_ic_jnx
	cmp #$C0
	beq @bo_ic_jnx
	; wx = (ic_c[y] << 3) + ((st==1 && (ic_st & 2)) ? 1 : 0)
	lda #0
	sta <TEMP+3
	lda _ic_c,y
	asl a
	rol <TEMP+3
	asl a
	rol <TEMP+3
	asl a
	rol <TEMP+3
	sta <TEMP+2
	lda _ic_st,y
	and #$C2
	cmp #$42
	bne @bo_ic_nx1
	inc <TEMP+2
	bne @bo_ic_nx1
	inc <TEMP+3
@bo_ic_nx1:
	lda <TEMP+2
	sec
	sbc ADV_CAM_X
	sta <_zp_sx
	lda <TEMP+3
	sbc ADV_CAM_X+1
	bne @bo_ic_jnx
	lda <_zp_sx
	cmp #248
	bcc @bo_ic_xok
@bo_ic_jnx:
	jmp @bo_ic_nx
@bo_ic_end:
	rts
@bo_ic_xok:
	; wy = 24 + (ic_r[y] << 3) + ic_dy[y]
	lda #0
	sta <TEMP+3
	lda _ic_r,y
	asl a
	rol <TEMP+3
	asl a
	rol <TEMP+3
	asl a
	rol <TEMP+3
	clc
	adc #24
	bcc @bo_ic_c1
	inc <TEMP+3
@bo_ic_c1:
	clc
	adc _ic_dy,y
	sta <TEMP+2
	bcc @bo_ic_c2
	inc <TEMP+3
@bo_ic_c2:
	lda <TEMP+4
	beq @bo_ic_fy
	lda <TEMP+2
	sec
	sbc ADV_CAM_Y
	sta <_zp_sy
	lda <TEMP+3
	sbc ADV_CAM_Y+1
	bne @bo_ic_nx
	jmp @bo_ic_yc
@bo_ic_fy:
	lda <TEMP+3
	bne @bo_ic_nx
	lda <TEMP+2
	sta <_zp_sy
@bo_ic_yc:
	lda <_zp_sy
	cmp #224
	bcs @bo_ic_nx
	lda #$44		; SPR_GHOST = falling icicle/stalactite
	sta <_zp_st
	lda #3
	sta <_zp_sa
	jsr _fast_spr
@bo_ic_nx:
	iny
	cpy _ic_cnt
	bcs @bo_done
	jmp @bo_ic_lp
@bo_done:
	rts

; Helper: Draw 3-piece wheeled moving girder lift at wx=(TEMP+2,3), wy=(_zp_px,_zp_py), pal=TEMP+6.
; Preserves Y and TEMP+4.
b13_draw_plat3:
	lda <_spr_idx
	cmp #244
	bcs @bdp_jret
	; Fast offscreen X cull: require (wx + 24 - cam_x) < 272 (hi==0 || (hi==1 && lo<16))
	lda <TEMP+2
	clc
	adc #24
	sta <_zp_sx
	lda <TEMP+3
	adc #0
	sta <_zp_st
	lda <_zp_sx
	sec
	sbc ADV_CAM_X
	sta <_zp_sx
	lda <_zp_st
	sbc ADV_CAM_X+1
	beq @bdp_xvis
	cmp #1
	bne @bdp_jret
	lda <_zp_sx
	cmp #16
	bcs @bdp_jret
@bdp_xvis:
	lda <TEMP+4
	beq @bdp_fy
	lda <_zp_px
	sec
	sbc ADV_CAM_Y
	sta <_zp_sy
	lda <_zp_py
	sbc ADV_CAM_Y+1
	bne @bdp_jret
	jmp @bdp_yc
@bdp_fy:
	lda <_zp_py
	bne @bdp_jret
	lda <_zp_px
	sta <_zp_sy
@bdp_yc:
	lda <_zp_sy
	cmp #224
	bcc @bdp_yok
@bdp_jret:
	rts
@bdp_yok:
	; Tile 0: left cap ($3A) at wx
	lda <TEMP+2
	sec
	sbc ADV_CAM_X
	sta <_zp_sx
	lda <TEMP+3
	sbc ADV_CAM_X+1
	bne @bdp_t1
	lda <_zp_sx
	cmp #248
	bcs @bdp_t1
	lda #$3A
	sta <_zp_st
	lda <TEMP+6
	sta <_zp_sa
	jsr _fast_spr
@bdp_t1:
	; Tile 1: center beam ($42) at wx + 8
	lda <TEMP+2
	clc
	adc #8
	sta <TEMP+2
	bcc @bdp_t1c
	inc <TEMP+3
@bdp_t1c:
	lda <TEMP+2
	sec
	sbc ADV_CAM_X
	sta <_zp_sx
	lda <TEMP+3
	sbc ADV_CAM_X+1
	bne @bdp_t2
	lda <_zp_sx
	cmp #248
	bcs @bdp_t2
	lda #$42
	sta <_zp_st
	lda <TEMP+6
	sta <_zp_sa
	jsr _fast_spr
@bdp_t2:
	; Tile 2: mirrored right cap ($3A | $40) at wx + 16
	lda <TEMP+2
	clc
	adc #8
	sta <TEMP+2
	bcc @bdp_t2c
	inc <TEMP+3
@bdp_t2c:
	lda <TEMP+2
	sec
	sbc ADV_CAM_X
	sta <_zp_sx
	lda <TEMP+3
	sbc ADV_CAM_X+1
	bne @bdp_ret
	lda <_zp_sx
	cmp #248
	bcs @bdp_ret
	lda #$3A
	sta <_zp_st
	lda <TEMP+6
	ora #$40
	sta <_zp_sa
	jmp _fast_spr
@bdp_ret:
	rts

; Helper: Emit 16x16 4-quadrant mirrored spinning buzzsaw centered on (_zp_sx, _zp_sy).
; Tile _zp_st ($38/$39 = TL quadrant), base palette _zp_sa (0=crimson HZ_SAW, 3=gold HZ_VSAW).
; Preserves Y and TEMP+4. Uses TEMP+2 (sx), TEMP+3 (sy), TEMP+6 (pal).
b13_draw_saw16:
	lda <_spr_idx
	cmp #240
	bcs @bds_ret
	lda <_zp_sx
	sta <TEMP+2
	lda <_zp_sy
	sta <TEMP+3
	lda <_zp_sa
	sta <TEMP+6
	; Top half (y = sy - 4, require sy >= 4)
	lda <TEMP+3
	cmp #4
	bcc @bds_bot
	sec
	sbc #4
	sta <_zp_sy
	; TL (x = sx - 4, require sx >= 4)
	lda <TEMP+2
	cmp #4
	bcc @bds_tr
	sec
	sbc #4
	sta <_zp_sx
	lda <TEMP+6
	sta <_zp_sa
	jsr _fast_spr
@bds_tr:
	; TR (x = sx + 4, require sx < 244)
	lda <TEMP+2
	cmp #244
	bcs @bds_bot
	clc
	adc #4
	sta <_zp_sx
	lda <TEMP+6
	ora #$40
	sta <_zp_sa
	jsr _fast_spr
@bds_bot:
	; Bottom half (y = sy + 4, require sy < 224)
	lda <TEMP+3
	cmp #224
	bcs @bds_ret
	clc
	adc #4
	sta <_zp_sy
	; BL (x = sx - 4, require sx >= 4)
	lda <TEMP+2
	cmp #4
	bcc @bds_br
	sec
	sbc #4
	sta <_zp_sx
	lda <TEMP+6
	ora #$80
	sta <_zp_sa
	jsr _fast_spr
@bds_br:
	; BR (x = sx + 4, require sx < 244)
	lda <TEMP+2
	cmp #244
	bcs @bds_ret
	clc
	adc #4
	sta <_zp_sx
	lda <TEMP+6
	ora #$C0
	sta <_zp_sa
	jmp _fast_spr
@bds_ret:
	rts

; unsigned char __fastcall__ fast_b13_find_tile(unsigned char row);
; Scans row A from col zp_sx..ADV_COLS-1 for any tile matching:
;   zp_st == 0 -> standard CHR Celeste scan (CRUMBLE $0D, ICE $0E, SPRING $0F, ICICLE $1F, GATE $8D, GATE_OPEN $8E)
;   zp_st != 0 -> exact tile match (e.g. $8C custom-CHR falling icicle/stalactite)
; Returns matching col (and stores tile byte in zp_sa), or 255 if none.
_fast_b13_find_tile:
	jsr b13_set_row_ptr
	ldy <_zp_sx
	lda <_zp_st
	beq @bft_std
@bft_ex_lp:
	cpy ADV_COLS
	bcs @bft_none
	lda (PTR),y
	cmp <_zp_st
	beq @bft_hit
	iny
	bne @bft_ex_lp
@bft_std:
@bft_st_lp:
	cpy ADV_COLS
	bcs @bft_none
	lda (PTR),y
	beq @bft_st_nx
	cmp #$0D		; TILE_CRUMBLE
	beq @bft_hit
	cmp #$0E		; TILE_ICE
	beq @bft_hit
	cmp #$0F		; TILE_SPRING
	beq @bft_hit
	cmp #$1F		; TILE_ICICLE_DN
	beq @bft_hit
	cmp #$8D		; TILE_GATE
	beq @bft_hit
	cmp #$8E		; TILE_GATE_OPEN
	beq @bft_hit
@bft_st_nx:
	iny
	bne @bft_st_lp
@bft_none:
	lda #255
	ldx #0
	rts
@bft_hit:
	sta <_zp_sa
	tya
	ldx #0
	rts

; ============================================================================
; BANK13: Fast ASM Moving Track Platforms Step + Player Carry (~150 cyc/plat vs ~1,600 C!)
; void __fastcall__ fast_b13_step_plats(void);
; Steps HZ_PLAT (4, horiz) and HZ_VPLAT (5, vert) in slots 0..3 (ADV_AH_*) and 4..7 (_ah2_*).
; ============================================================================
; Helper: player carry check after stepping one platform.
; Inputs: TEMP+2/3=oldx, TEMP+4/5=oldy, _zp_sx/_zp_sy=newx, _zp_px/_zp_py=newy, TEMP+6=dvx (signed).
; Preserves Y.
b13_plat_carry:
	lda _p_alive
	beq @bpc_early
	lda _p_vy
	bmi @bpc_early
	; Check ADV_PX + 12 > oldx && ADV_PX < oldx + 24  <=>  (ADV_PX + 11 - oldx) < 35 (unsigned 16-bit)
	lda ADV_PX
	clc
	adc #11
	sta <TEMP+7
	lda ADV_PX+1
	adc #0
	sta <TEMP+8
	lda <TEMP+7
	sec
	sbc <TEMP+2
	sta <TEMP+7
	lda <TEMP+8
	sbc <TEMP+3
	bne @bpc_early
	lda <TEMP+7
	cmp #35
	bcs @bpc_early
	; Check ADV_PY + 16 >= oldy && ADV_PY + 14 <= oldy + 7  <=>  (ADV_PY + 16 - oldy) < 10
	lda ADV_PY
	clc
	adc #16
	sta <TEMP+7
	lda ADV_PY+1
	adc #0
	sta <TEMP+8
	lda <TEMP+7
	sec
	sbc <TEMP+4
	sta <TEMP+7
	lda <TEMP+8
	sbc <TEMP+5
	bne @bpc_early
	lda <TEMP+7
	cmp #10
	bcc @bpc_ride
@bpc_early:
	rts
@bpc_ride:
	; Riding! ny = newy - 14 -> TEMP+7/8
	lda <_zp_px
	sec
	sbc #14
	sta <TEMP+7
	lda <_zp_py
	sbc #0
	sta <TEMP+8
	; If dvx != 0, compute nx = ADV_PX + sign_ext(dvx) -> TEMP+9/10 and wall-check
	lda <TEMP+6
	beq @bpc_apply_y
	ldx #0
	cmp #0
	bpl @bpc_dvp
	ldx #$FF
@bpc_dvp:
	clc
	adc ADV_PX
	sta <TEMP+9
	txa
	adc ADV_PX+1
	sta <TEMP+10
	; Wall check if ny >= 24
	lda <TEMP+8
	bne @bpc_wc
	lda <TEMP+7
	cmp #24
	bcc @bpc_svx
@bpc_wc:
	; cr = (ny + 6 - 24) >> 3 = (ny - 18) >> 3
	lda <TEMP+7
	sec
	sbc #18
	sta <_zp_tmp
	lda <TEMP+8
	sbc #0
	lsr a
	ror <_zp_tmp
	lsr a
	ror <_zp_tmp
	lsr a
	ror <_zp_tmp
	lda <_zp_tmp
	cmp ADV_ROWS
	bcs @bpc_svx
	jsr b13_set_row_ptr
	; cc = ((dvx > 0) ? (nx + 11) : nx) >> 3
	lda <TEMP+9
	sta <_zp_tmp
	lda <TEMP+10
	ldx <TEMP+6
	bmi @bpc_ccl
	lda <TEMP+9
	clc
	adc #11
	sta <_zp_tmp
	lda <TEMP+10
	adc #0
@bpc_ccl:
	lsr a
	ror <_zp_tmp
	lsr a
	ror <_zp_tmp
	lsr a
	ror <_zp_tmp
	lda <_zp_tmp
	cmp ADV_COLS
	bcs @bpc_svx
	sty <_zp_i		; save loop slot Y
	tay
	lda (PTR),y
	jsr _adv_tile_col_fast
	ldy <_zp_i		; restore loop slot Y
	cmp #4			; COL_SOLID -> wall blocks carry X
	bcs @bpc_apply_y
@bpc_svx:
	lda <TEMP+9
	sta ADV_PX
	lda <TEMP+10
	sta ADV_PX+1
@bpc_apply_y:
	lda <TEMP+7
	sta ADV_PY
	lda <TEMP+8
	sta ADV_PY+1
	lda #0
	sta _p_vy
	lda #1
	sta _p_ground
	sta _p_airjump
	lda #6
	sta _p_coyote
@bpc_ret:
	rts

; Shared 1D mover for moving platforms:
; Inputs: _zp_sx/_zp_sy = cur, _zp_px/_zp_py = minv, TEMP+7/8 = maxv, A = spd (signed, !=0).
; Outputs: _zp_sx/_zp_sy = new, A = new_spd (flipped if bounced), TEMP+6 = signed delta.
b13_plat_move1d:
	sta <_zp_i		; spd
	bpl @bpm_pos
	; Negative: u = -spd; if cur <= minv + u -> new = minv, flip
	eor #$FF
	clc
	adc #1
	sta <TEMP+9		; u
	lda <_zp_px
	clc
	adc <TEMP+9
	sta <_zp_subx
	lda <_zp_py
	adc #0
	sta <_zp_suby
	; if (minv + u) >= cur -> clamp
	lda <_zp_subx
	cmp <_zp_sx
	lda <_zp_suby
	sbc <_zp_sy
	bcc @bpm_sub
	; delta = minv - cur (small negative or 0)
	lda <_zp_px
	sec
	sbc <_zp_sx
	sta <TEMP+6
	lda <_zp_px
	sta <_zp_sx
	lda <_zp_py
	sta <_zp_sy
	lda #0
	sec
	sbc <_zp_i
	rts
@bpm_sub:
	lda <_zp_sx
	sec
	sbc <TEMP+9
	sta <_zp_sx
	bcs @bpm_subok
	dec <_zp_sy
@bpm_subok:
	lda <_zp_i
	sta <TEMP+6
	rts
@bpm_pos:
	clc
	adc <_zp_sx
	sta <_zp_subx
	lda <_zp_sy
	adc #0
	sta <_zp_suby
	; if new >= maxv -> clamp
	lda <_zp_subx
	cmp <TEMP+7
	lda <_zp_suby
	sbc <TEMP+8
	bcc @bpm_addok
	lda <TEMP+7
	sec
	sbc <_zp_sx
	sta <TEMP+6
	lda <TEMP+7
	sta <_zp_sx
	lda <TEMP+8
	sta <_zp_sy
	lda #0
	sec
	sbc <_zp_i
	rts
@bpm_addok:
	lda <_zp_subx
	sta <_zp_sx
	lda <_zp_suby
	sta <_zp_sy
	lda <_zp_i
	sta <TEMP+6
	rts

_fast_b13_step_plats:
	ldy #0
@bsp1_lp:
	lda ADV_AH_ACTIVE,y
	cmp #4
	bcc @bsp1_jnx
	cmp #6
	bcs @bsp1_jnx
	sta <_zp_sa		; kind (4 or 5)
	tya
	asl a
	tax
	lda ADV_AH_X,x
	sta <TEMP+2
	lda ADV_AH_X+1,x
	sta <TEMP+3
	lda ADV_AH_Y,x
	sta <TEMP+4
	lda ADV_AH_Y+1,x
	sta <TEMP+5
	lda ADV_AH_MINX,x
	sta <_zp_px
	lda ADV_AH_MINX+1,x
	sta <_zp_py
	lda ADV_AH_MAXX,x
	sta <TEMP+7
	lda ADV_AH_MAXX+1,x
	sta <TEMP+8
	lda ADV_AH_VX,y
	bne @bsp1_sp
	lda #1
@bsp1_sp:
	ldx <_zp_sa
	cpx #4
	bne @bsp1_v
	; Horizontal HZ_PLAT
	pha
	lda <TEMP+2
	sta <_zp_sx
	lda <TEMP+3
	sta <_zp_sy
	pla
	jsr b13_plat_move1d
	sta ADV_AH_VX,y
	tya
	asl a
	tax
	lda <_zp_sx
	sta ADV_AH_X,x
	lda <_zp_sy
	sta ADV_AH_X+1,x
	lda <TEMP+4
	sta <_zp_px
	lda <TEMP+5
	sta <_zp_py
	jsr b13_plat_carry
@bsp1_jnx:
	jmp @bsp1_nx
@bsp1_v:
	; Vertical HZ_VPLAT
	pha
	lda <TEMP+4
	sta <_zp_sx
	lda <TEMP+5
	sta <_zp_sy
	pla
	jsr b13_plat_move1d
	sta ADV_AH_VX,y
	tya
	asl a
	tax
	lda <_zp_sx
	sta ADV_AH_Y,x
	sta <_zp_px
	lda <_zp_sy
	sta ADV_AH_Y+1,x
	sta <_zp_py
	lda <TEMP+2
	sta <_zp_sx
	lda <TEMP+3
	sta <_zp_sy
	lda #0
	sta <TEMP+6		; dvx = 0
	jsr b13_plat_carry
@bsp1_nx:
	iny
	cpy #4
	bcs @bsp2_init
	jmp @bsp1_lp

@bsp2_init:
	ldy #0
@bsp2_lp:
	lda _ah2_active,y
	cmp #4
	bcc @bsp2_jnx
	cmp #6
	bcs @bsp2_jnx
	sta <_zp_sa
	tya
	asl a
	tax
	lda _ah2_x,x
	sta <TEMP+2
	lda _ah2_x+1,x
	sta <TEMP+3
	lda _ah2_y,x
	sta <TEMP+4
	lda _ah2_y+1,x
	sta <TEMP+5
	lda _ah2_minx,x
	sta <_zp_px
	lda _ah2_minx+1,x
	sta <_zp_py
	lda _ah2_maxx,x
	sta <TEMP+7
	lda _ah2_maxx+1,x
	sta <TEMP+8
	lda _ah2_vx,y
	bne @bsp2_sp
	lda #1
@bsp2_sp:
	ldx <_zp_sa
	cpx #4
	bne @bsp2_v
	pha
	lda <TEMP+2
	sta <_zp_sx
	lda <TEMP+3
	sta <_zp_sy
	pla
	jsr b13_plat_move1d
	sta _ah2_vx,y
	tya
	asl a
	tax
	lda <_zp_sx
	sta _ah2_x,x
	lda <_zp_sy
	sta _ah2_x+1,x
	lda <TEMP+4
	sta <_zp_px
	lda <TEMP+5
	sta <_zp_py
	jsr b13_plat_carry
@bsp2_jnx:
	jmp @bsp2_nx
@bsp2_v:
	pha
	lda <TEMP+4
	sta <_zp_sx
	lda <TEMP+5
	sta <_zp_sy
	pla
	jsr b13_plat_move1d
	sta _ah2_vx,y
	tya
	asl a
	tax
	lda <_zp_sx
	sta _ah2_y,x
	sta <_zp_px
	lda <_zp_sy
	sta _ah2_y+1,x
	sta <_zp_py
	lda <TEMP+2
	sta <_zp_sx
	lda <TEMP+3
	sta <_zp_sy
	lda #0
	sta <TEMP+6
	jsr b13_plat_carry
@bsp2_nx:
	iny
	cpy #8
	bcs @bsp_done
	jmp @bsp2_lp
@bsp_done:
	rts

; ============================================================================
; BANK13: Fast ASM Falling Icicles / Stalactites Step (~280 cyc vs ~2,500 C!)
; unsigned char __fastcall__ fast_b13_step_icicles(void);
; Returns ev_mask: bits 0..4 = slot i changed state (check ic_st[i]>>6: 2=detach, 3=shatter, 0=respawn),
;                  bit 7 = player hit by falling icicle.
; ============================================================================
b13_bit_tbl: .byte $01, $02, $04, $08, $10

_fast_b13_step_icicles:
	lda #0
	sta <TEMP+9		; ev_mask
	lda _ic_cnt
	bne @bsi_go
	ldx #0
	rts
@bsi_go:
	; Precompute 8-bit plr_col = (ADV_PX >> 3) into TEMP+0 for fast idle-icicle culling
	lda ADV_PX
	sta <TEMP+0
	lda ADV_PX+1
	lsr a
	ror <TEMP+0
	lsr a
	ror <TEMP+0
	lsr a
	ror <TEMP+0
	ldy #0
@bsi_lp:
	lda _ic_st,y
	and #$C0
	beq @bsi_s0
	cmp #$40
	beq @bsi_s1
	cmp #$80
	bne @bsi_s3
	jmp @bsi_s2
@bsi_s3:
	; State 3: Respawn countdown (every 4th frame)
	lda _frame_cnt
	and #$03
	bne @bsi_jnx
	lda _ic_st,y
	and #$3F
	cmp #1
	beq @bsi_resp
	sec
	sbc #1
	ora #$C0
	sta _ic_st,y
@bsi_jnx:
	jmp @bsi_nx
@bsi_resp:
	lda #0
	sta _ic_st,y
	lda <TEMP+9
	ora b13_bit_tbl,y
	sta <TEMP+9
	jmp @bsi_nx

@bsi_s1:
	; State 1: Shake countdown -> detach
	lda _ic_st,y
	and #$3F
	cmp #1
	beq @bsi_det
	sec
	sbc #1
	ora #$40
	sta _ic_st,y
	jmp @bsi_nx
@bsi_det:
	lda #$80
	sta _ic_st,y
	lda <TEMP+9
	ora b13_bit_tbl,y
	sta <TEMP+9
	jmp @bsi_nx

@bsi_s0:
	; State 0: Idle -> trigger when player underneath (|px+6 - u1| < 22 && py > u2 && py < u2+116)
	lda _p_alive
	beq @bsi_jnx
	; Fast 8-bit col cull: |ic_c[y] - plr_col| <= 4  <=>  (ic_c[y] + 4 - TEMP+0) < 9
	lda _ic_c,y
	clc
	adc #4
	sec
	sbc <TEMP+0
	cmp #9
	bcs @bsi_jnx
	; u1 = (ic_c[y] << 3) + 4 -> TEMP+2/3
	lda #0
	sta <TEMP+3
	lda _ic_c,y
	asl a
	rol <TEMP+3
	asl a
	rol <TEMP+3
	asl a
	rol <TEMP+3
	ora #4
	sta <TEMP+2
	; Check (ADV_PX + 27 - u1) < 43
	lda ADV_PX
	clc
	adc #27
	sta <TEMP+4
	lda ADV_PX+1
	adc #0
	sta <TEMP+5
	lda <TEMP+4
	sec
	sbc <TEMP+2
	sta <TEMP+4
	lda <TEMP+5
	sbc <TEMP+3
	bne @bsi_jnx
	lda <TEMP+4
	cmp #43
	bcs @bsi_jnx
	; u2 = 24 + (ic_r[y] << 3) -> TEMP+2/3
	lda #0
	sta <TEMP+3
	lda _ic_r,y
	asl a
	rol <TEMP+3
	asl a
	rol <TEMP+3
	asl a
	rol <TEMP+3
	clc
	adc #24
	sta <TEMP+2
	bcc @bsi_s0c
	inc <TEMP+3
@bsi_s0c:
	; Check py > u2 && py < u2 + 116  <=>  (ADV_PY - u2 - 1) < 115
	lda ADV_PY
	sec
	sbc <TEMP+2
	sta <TEMP+4
	lda ADV_PY+1
	sbc <TEMP+3
	sta <TEMP+5
	lda <TEMP+4
	sec
	sbc #1
	sta <TEMP+4
	lda <TEMP+5
	sbc #0
	bne @bsi_s0x
	lda <TEMP+4
	cmp #115
	bcs @bsi_s0x
	lda #$4E		; (1 << 6) | 14
	sta _ic_st,y
	lda #0
	sta _ic_dy,y
@bsi_s0x:
	jmp @bsi_nx

@bsi_s2:
	; State 2: Falling! ic_dy += 3 (clamp 248)
	lda _ic_dy,y
	cmp #248
	bcs @bsi_fmax
	clc
	adc #3
	sta _ic_dy,y
@bsi_fmax:
	; u1 = (ic_c[y] << 3) + 4 -> TEMP+2/3
	lda #0
	sta <TEMP+3
	lda _ic_c,y
	asl a
	rol <TEMP+3
	asl a
	rol <TEMP+3
	asl a
	rol <TEMP+3
	ora #4
	sta <TEMP+2
	; u2 = 24 + (ic_r[y] << 3) + ic_dy[y] -> TEMP+4/5
	lda #0
	sta <TEMP+5
	lda _ic_r,y
	asl a
	rol <TEMP+5
	asl a
	rol <TEMP+5
	asl a
	rol <TEMP+5
	clc
	adc #24
	bcc @bsi_c1
	inc <TEMP+5
@bsi_c1:
	clc
	adc _ic_dy,y
	sta <TEMP+4
	bcc @bsi_c2
	inc <TEMP+5
@bsi_c2:
	; Player hit check: _p_alive && !_p_invuln && (ADV_PX+14-u1) < 17 && (ADV_PY+13-u2) < 21
	lda _p_alive
	beq @bsi_flr
	lda _p_invuln
	bne @bsi_flr
	lda ADV_PX
	clc
	adc #14
	sta <TEMP+6
	lda ADV_PX+1
	adc #0
	sta <TEMP+7
	lda <TEMP+6
	sec
	sbc <TEMP+2
	sta <TEMP+6
	lda <TEMP+7
	sbc <TEMP+3
	bne @bsi_flr
	lda <TEMP+6
	cmp #17
	bcs @bsi_flr
	lda ADV_PY
	clc
	adc #13
	sta <TEMP+6
	lda ADV_PY+1
	adc #0
	sta <TEMP+7
	lda <TEMP+6
	sec
	sbc <TEMP+4
	sta <TEMP+6
	lda <TEMP+7
	sbc <TEMP+5
	bne @bsi_flr
	lda <TEMP+6
	cmp #21
	bcs @bsi_flr
	; Hit player!
	lda #$ED		; (3 << 6) | 45
	sta _ic_st,y
	lda <TEMP+9
	ora #$80
	ora b13_bit_tbl,y
	sta <TEMP+9
	jmp @bsi_nx
@bsi_flr:
	lda _ic_dy,y
	cmp #248
	bcs @bsi_shat
	; fr = ic_r[y] + ((ic_dy[y] + 7) >> 3)
	clc
	adc #7
	lsr a
	lsr a
	lsr a
	clc
	adc _ic_r,y
	cmp ADV_ROWS
	bcs @bsi_shat
	jsr b13_set_row_ptr
	sty <_zp_i
	ldx _ic_c,y
	txa
	tay
	lda (PTR),y
	jsr _adv_tile_col_fast
	ldy <_zp_i
	cmp #4			; COL_SOLID
	bcc @bsi_nx
@bsi_shat:
	lda #$ED		; (3 << 6) | 45
	sta _ic_st,y
	lda <TEMP+9
	ora b13_bit_tbl,y
	sta <TEMP+9
@bsi_nx:
	iny
	cpy _ic_cnt
	bcs @bsi_ret
	jmp @bsi_lp
@bsi_ret:
	lda <TEMP+9
	ldx #0
	rts

; ============================================================================
; BANK13: Fast ASM 16x16 OAM Sonic Springs Step & Renderer
; ============================================================================
; unsigned char __fastcall__ fast_b13_springs_step(unsigned char cd);
; Ticks all spring squash/stretch timers, then if cd==0 checks player overlap
; against all 16x16 springs (1=UP, 2=RIGHT, 3=LEFT).
; On hit: starts 18-frame anim, sets p_vx/p_vy/p_facing/adv_spr_lock/resets,
; stores (c0,r0) in (_zp_sx,_zp_sy), returns dir (1..3). Returns 0 if no hit.
_fast_b13_springs_step:
	pha			; save b13_spr_cd
	ldy _b13_spr_cnt
	beq @ssp_pop_none
@ssp_dec:
	dey
	lda _b13_spr_d,y
	cmp #4
	bcc @ssp_dec_nx
	sbc #4			; C=1 from cmp #4
	sta _b13_spr_d,y
@ssp_dec_nx:
	tya
	bne @ssp_dec
	pla			; restore b13_spr_cd
	bne @ssp_none_j
	lda _p_alive
	bne @ssp_go
@ssp_none_j:
	jmp @ssp_none
@ssp_pop_none:
	pla
	jmp @ssp_none
@ssp_go:
	; Precompute 8-bit plr_col = (ADV_PX >> 3) -> TEMP+0 for 10-cycle distant-spring culling
	lda ADV_PX
	sta <TEMP+0
	lda ADV_PX+1
	lsr a
	ror <TEMP+0
	lsr a
	ror <TEMP+0
	lsr a
	ror <TEMP+0
	; Precompute px_end = ADV_PX + 11 -> TEMP+6/7, py_end = ADV_PY + 13 -> TEMP+8/9
	lda ADV_PX
	clc
	adc #11
	sta <TEMP+6
	lda ADV_PX+1
	adc #0
	sta <TEMP+7
	lda ADV_PY
	clc
	adc #13
	sta <TEMP+8
	lda ADV_PY+1
	adc #0
	sta <TEMP+9
	ldy #0
@ssp_lp:
	; Fast 8-bit col cull: (b13_spr_c[y] + 2 - plr_col) < 5
	lda _b13_spr_c,y
	clc
	adc #2
	sec
	sbc <TEMP+0
	cmp #5
	bcs @ssp_nx_j
	; u1 = b13_spr_c[y] << 3 -> TEMP+2/3
	lda #0
	sta <TEMP+3
	lda _b13_spr_c,y
	asl a
	rol <TEMP+3
	asl a
	rol <TEMP+3
	asl a
	rol <TEMP+3
	sta <TEMP+2
	; (ADV_PX + 11) - u1 < 27?
	lda <TEMP+6
	sec
	sbc <TEMP+2
	tax
	lda <TEMP+7
	sbc <TEMP+3
	bne @ssp_nx_j
	cpx #27
	bcc @ssp_yok
@ssp_nx_j:
	jmp @ssp_nx
@ssp_yok:
	; u2 = 24 + (b13_spr_r[y] << 3) -> TEMP+4/5
	lda #0
	sta <TEMP+5
	lda _b13_spr_r,y
	asl a
	rol <TEMP+5
	asl a
	rol <TEMP+5
	asl a
	rol <TEMP+5
	clc
	adc #24
	sta <TEMP+4
	bcc @ssp_c1
	inc <TEMP+5
@ssp_c1:
	; (ADV_PY + 13) - u2 < 29?
	lda <TEMP+8
	sec
	sbc <TEMP+4
	tax
	lda <TEMP+9
	sbc <TEMP+5
	bne @ssp_nx
	cpx #29
	bcs @ssp_nx
	; Overlap! Dispatch by direction (bits 0..1; bits 2..7 hold anim timer)
	lda _b13_spr_d,y
	and #3
	cmp #1
	bne @ssp_horiz
	; Vertical UP spring: require p_vy[0] >= 0
	lda _p_vy
	bmi @ssp_nx
	lda #<(-76)
	sta _p_vy
	lda #$80		; bypass variable-jump-cut until apex, keep full air steering
	sta _adv_spr_lock
	lda #1
	bne @ssp_hit
@ssp_horiz:
	cmp #2
	bne @ssp_left
	; Horizontal RIGHT spring ('}'): Sonic blast RIGHT!
	lda #74
	sta _p_vx
	lda #0
	sta _p_facing
	lda #2
	bne @ssp_hfin
@ssp_left:
	; Horizontal LEFT spring ('{'): Sonic blast LEFT!
	lda #<(-74)
	sta _p_vx
	lda #1
	sta _p_facing
	lda #3
@ssp_hfin:
	ldx #<(-22)
	stx _p_vy
	ldx #14
	stx _adv_spr_lock
@ssp_hit:
	tax			; save return dir (1..3) in X
	ora #$48		; start 18-frame Sonic contract->sproing->rebound animation (18 << 2)
	sta _b13_spr_d,y
	lda #0
	sta _p_ground
	sta _p_coyote
	sta _p_dash
	sta _p_dash_cd
	lda #1
	sta _p_airjump
	lda _b13_spr_c,y
	sta <_zp_sx
	lda _b13_spr_r,y
	sta <_zp_sy
	txa
	ldx #0
	rts
@ssp_nx:
	iny
	cpy _b13_spr_cnt
	bcs @ssp_none
	jmp @ssp_lp
@ssp_none:
	lda #0
	ldx #0
	rts

; 24-byte OAM tile/attr table for 16x16 Sonic Springs (d=1 UP, d=2 RIGHT, d=3 LEFT)
b13_spr_oam_tbl:
	.byte $3C,$00, $3C,$40, $3E,$00, $3E,$40	; d=1 UP    (R2 $3C/$3E, H-flip right half)
	.byte $BD,$00, $BE,$00, $BD,$80, $BE,$80	; d=2 RIGHT (R4 $BD/$BE, V-flip bottom half)
	.byte $BE,$40, $BD,$40, $BE,$C0, $BD,$C0	; d=3 LEFT  (H-flipped RIGHT)

; void __fastcall__ fast_b13_springs_oam(void);
b13_vtx_tiles_a:
	.byte $EC,$ED,$EE,$EF
	.byte $ED,$EC,$EF,$EE
	.byte $EF,$EE,$ED,$EC
	.byte $EE,$EF,$EC,$ED
b13_vtx_attr_a:
	.byte $01,$41,$C1,$81

; ============================================================================
; BANK13: Fast flat-map Drill Switch + Door arena_map opener (~300 cyc vs ~5600 in C)
;   Inputs: A = sw_cnt, zp_px/zp_py = ptr to sw_c, zp_subx/zp_suby = ptr to sw_r
; ============================================================================
_fast_b13_drill_open:
	sta <TEMP+8             ; sw_cnt
	lda <_zp_px
	sta <TEMP+4
	lda <_zp_py
	sta <TEMP+5             ; sw_c ptr
	lda <_zp_subx
	sta <TEMP+6
	lda <_zp_suby
	sta <TEMP+7             ; sw_r ptr
	ldy #0
@do_lp:
	cpy <TEMP+8
	bcs @do_done
	lda (TEMP+6),y          ; sw_r[y] (bit 7 = switch, 0..6 = row)
	tax
	and #$7F
	clc
	adc #>(_arena_map)
	sta <PTR+1
	lda #0
	sta <PTR
	lda (TEMP+4),y          ; sw_c[y]
	sty <TEMP+9
	tay
	txa
	bpl @do_empty
	lda #$1C                ; TILE_DRILL_SW_ON
	bne @do_st
@do_empty:
	jsr _adv_empty_tile_ay
@do_st:
	sta (PTR),y
	ldy <TEMP+9
	iny
	bne @do_lp
@do_done:
	rts

; ============================================================================
; BANK13: Fast 4-sprite spinning Portal Vortex OAM (~20 cyc offscreen / ~130 cyc onscreen)
;   Handles all visibility & bounds checks directly in ASM (zero C overhead!).
; ============================================================================
ADV_BOSS_X      = $7C00 + 24
ADV_BOSS_Y      = $7C00 + 26
ADV_HAS_PORTAL  = $7C00 + 275

_fast_b13_portal_oam:
	lda ADV_HAS_PORTAL
	beq @po_ret
	lda _adv_custom_chr
	and #2
	beq @po_ret
	lda ADV_BOSS_X
	ora ADV_BOSS_X+1
	beq @po_ret
	lda <_spr_idx
	cmp #237
	bcs @po_ret
	; Check boss_x - cam_x in [0..247] (avoids right-half 8-bit wrap at x>=248)
	lda ADV_BOSS_X
	sec
	sbc ADV_CAM_X
	sta <_zp_sx
	lda ADV_BOSS_X+1
	sbc ADV_CAM_X+1
	bne @po_ret
	lda <_zp_sx
	cmp #248
	bcs @po_ret
	; Check (boss_y - 1) - cam_y in [0..223] (tall stages scroll Y!)
	lda ADV_BOSS_Y
	sec
	sbc #1
	sta <_zp_sy
	lda ADV_BOSS_Y+1
	sbc #0
	sta <TEMP+0
	lda <_zp_sy
	sec
	sbc ADV_CAM_Y
	sta <_zp_sy
	lda <TEMP+0
	sbc ADV_CAM_Y+1
	bne @po_ret
	lda <_zp_sy
	cmp #224
	bcs @po_ret
	bcc @po_vis
@po_ret:
	rts
@po_vis:
	lda _frame_cnt
	lsr a
	lsr a
	lsr a
	and #3
	tax
	lda b13_vtx_attr_a,x
	sta <_zp_sa
	txa
	asl a
	asl a
	tay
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
	lda b13_vtx_tiles_a+0,y
	sta OAM_BUF+1,x
	lda b13_vtx_tiles_a+1,y
	sta OAM_BUF+5,x
	lda b13_vtx_tiles_a+2,y
	sta OAM_BUF+9,x
	lda b13_vtx_tiles_a+3,y
	sta OAM_BUF+13,x
	txa
	clc
	adc #16
	sta <_spr_idx
	rts

_fast_b13_springs_oam:
	lda _b13_spr_cnt
	beq @sso_ret_j
	lda ADV_BOSS_LOCK
	bne @sso_ret_j
	; Precompute 8-bit cam_col = (ADV_CAM_X >> 3) -> TEMP+0 for 10-cycle offscreen spring culling
	lda ADV_CAM_X
	sta <TEMP+0
	lda ADV_CAM_X+1
	lsr a
	ror <TEMP+0
	lsr a
	ror <TEMP+0
	lsr a
	ror <TEMP+0
	ldy #0
@sso_lp:
	lda <_spr_idx
	cmp #237
	bcc @sso_room
@sso_ret_j:
	rts
@sso_room:
	; Fast 8-bit col cull: 0 <= (spr_c - cam_col) < 32
	lda _b13_spr_c,y
	sec
	sbc <TEMP+0
	cmp #32
	bcs @sso_nx_j
	; wx = b13_spr_c[y] << 3 -> TEMP+2/3
	lda #0
	sta <TEMP+3
	lda _b13_spr_c,y
	asl a
	rol <TEMP+3
	asl a
	rol <TEMP+3
	asl a
	rol <TEMP+3
	sec
	sbc ADV_CAM_X
	sta <TEMP+4		; sx
	lda <TEMP+3
	sbc ADV_CAM_X+1
	bne @sso_nx_j
	lda <TEMP+4
	cmp #248
	bcc @sso_xok
@sso_nx_j:
	jmp @sso_nx
@sso_xok:
	; wy = 24 + (b13_spr_r[y] << 3) -> TEMP+2/3
	lda #0
	sta <TEMP+3
	lda _b13_spr_r,y
	asl a
	rol <TEMP+3
	asl a
	rol <TEMP+3
	asl a
	rol <TEMP+3
	clc
	adc #24
	sta <TEMP+2
	bcc @sso_c1
	inc <TEMP+3
@sso_c1:
	lda ADV_ROWS
	cmp #27
	bcc @sso_flat
	lda <TEMP+2
	sec
	sbc ADV_CAM_Y
	sta <TEMP+2
	lda <TEMP+3
	sbc ADV_CAM_Y+1
	bne @sso_nx_j
	lda <TEMP+2
	cmp #224
	bcs @sso_nx_j
@sso_flat:
	ldx <TEMP+2
	dex			; sy = wy - 1 (or dy - 1)
	stx <TEMP+5		; sy
	; Decode dir (bits 0..1) and Sonic squash/stretch anim timer (bits 2..7 = tmr*4)
	lda _b13_spr_d,y
	pha
	and #3
	sta <TEMP+2		; dir (1=UP, 2=RIGHT, 3=LEFT)
	sec
	sbc #1
	asl a
	asl a
	asl a
	sta <TEMP+6		; table offset (0, 8, 16)
	pla
	and #$FC		; tmr << 2 (0..72)
	ldx #0			; coil_off = 0 (no 5th sprite)
	cmp #8			; tmr < 2 -> IDLE
	bcc @ssa_idle
	cmp #24			; tmr 2..5 -> MINI_EXT (-3, coil=2)
	bcc @ssa_mext
	cmp #36			; tmr 6..8 -> REBOUND (+2, coil=0)
	bcc @ssa_reb
	cmp #64			; tmr 9..15 -> EXTEND (-6, coil=1)
	bcc @ssa_ext
	lda #4			; tmr 16..18 -> CONTRACT (+4, coil=0)
	bne @ssa_done
@ssa_ext:
	lda #<(-6)
	ldx #1
	bne @ssa_done
@ssa_reb:
	lda #2
	bne @ssa_done
@ssa_mext:
	lda #<(-3)
	ldx #2
	bne @ssa_done
@ssa_idle:
	lda #0
@ssa_done:
	sta <TEMP+3		; pad_off (signed: 0, +4, -6, +2, -3)
	stx <TEMP+8		; coil_off (0=none, 1=full, 2=mini)
	; Prevent OAM wraparound when extending near screen edges
	cpx #0
	beq @ssa_ok
	lda <TEMP+2
	cmp #1
	bne @ssa_c2
	lda <TEMP+5
	cmp #6
	bcs @ssa_ok
	bcc @ssa_clamp
@ssa_c2:
	cmp #2
	bne @ssa_c3
	lda <TEMP+4
	cmp #234
	bcc @ssa_ok
	bcs @ssa_clamp
@ssa_c3:
	lda <TEMP+4
	cmp #6
	bcs @ssa_ok
@ssa_clamp:
	lda #0
	sta <TEMP+3
	sta <TEMP+8
@ssa_ok:
	sty <TEMP+7		; save loop index y
	ldx <_spr_idx
	ldy <TEMP+6
	; Emit 4 sprites (2x2 = 16x16)
	lda <TEMP+5
	sta OAM_BUF+0,x
	sta OAM_BUF+4,x
	clc
	adc #8
	sta OAM_BUF+8,x
	sta OAM_BUF+12,x
	lda <TEMP+4
	sta OAM_BUF+3,x
	sta OAM_BUF+11,x
	clc
	adc #8
	sta OAM_BUF+7,x
	sta OAM_BUF+15,x
	lda b13_spr_oam_tbl+0,y
	sta OAM_BUF+1,x
	lda b13_spr_oam_tbl+1,y
	sta OAM_BUF+2,x
	lda b13_spr_oam_tbl+2,y
	sta OAM_BUF+5,x
	lda b13_spr_oam_tbl+3,y
	sta OAM_BUF+6,x
	lda b13_spr_oam_tbl+4,y
	sta OAM_BUF+9,x
	lda b13_spr_oam_tbl+5,y
	sta OAM_BUF+10,x
	lda b13_spr_oam_tbl+6,y
	sta OAM_BUF+13,x
	lda b13_spr_oam_tbl+7,y
	sta OAM_BUF+14,x
	; Apply Sonic squash/stretch bumper offset (+ optional 5th centered coil sprite)
	lda <TEMP+3
	bne @sso_anim
	jmp @sso_adv16
@sso_anim:
	lda <TEMP+2
	cmp #1
	bne @sso_ph
	; UP spring: shift top bumper pair (sprites 0 & 1) vertically by pad_off
	lda <TEMP+5
	clc
	adc <TEMP+3
	sta OAM_BUF+0,x
	sta OAM_BUF+4,x
	lda <TEMP+8
	beq @sso_adv16
	cpx #233
	bcs @sso_adv16
	lda <TEMP+5
	clc
	adc <TEMP+8
	sta OAM_BUF+16,x
	lda <TEMP+4
	clc
	adc #4
	sta OAM_BUF+19,x
	jmp @sso_coil_fin
@sso_ph:
	cmp #2
	bne @sso_pl
	; RIGHT spring: shift right bumper pair (sprites 1 & 3) by -pad_off
	lda <TEMP+4
	clc
	adc #8
	sec
	sbc <TEMP+3
	sta OAM_BUF+7,x
	sta OAM_BUF+15,x
	lda <TEMP+8
	beq @sso_adv16
	cpx #233
	bcs @sso_adv16
	lda <TEMP+4
	clc
	adc #8
	sec
	sbc <TEMP+8
	sta OAM_BUF+19,x
	jmp @sso_hcoil_y
@sso_pl:
	; LEFT spring: shift left bumper pair (sprites 0 & 2) by +pad_off
	lda <TEMP+4
	clc
	adc <TEMP+3
	sta OAM_BUF+3,x
	sta OAM_BUF+11,x
	lda <TEMP+8
	beq @sso_adv16
	cpx #233
	bcs @sso_adv16
	lda <TEMP+4
	clc
	adc <TEMP+8
	sta OAM_BUF+19,x
@sso_hcoil_y:
	lda <TEMP+5
	clc
	adc #4
	sta OAM_BUF+16,x
@sso_coil_fin:
	lda #$40		; SPR_SPRING_COIL (90-deg symmetric criss-cross stem)
	sta OAM_BUF+17,x
	lda #$00		; SPR_PAL 0
	sta OAM_BUF+18,x
	txa
	clc
	adc #20
	sta <_spr_idx
	jmp @sso_done
@sso_adv16:
	txa
	clc
	adc #16
	sta <_spr_idx
@sso_done:
	ldy <TEMP+7
@sso_nx:
	iny
	cpy _b13_spr_cnt
	bcs @sso_ret
	jmp @sso_lp
@sso_ret:
	rts

; ============================================================================
; BANK14: Fast ASM Ice / Hell / Paradise Geyser Renderer & Hitbox
; void adv_geysers_b14(void);
; Replaces ~8,850-cycle C version with ~400-cycle 6502 ASM (20x faster!).
; ============================================================================
.segment "BANK14"

G_IDX   = TEMP+0
G_PAL   = TEMP+1
G_TALL  = TEMP+2
G_PH    = TEMP+3
G_HT    = TEMP+4
G_SX    = TEMP+5
G_SY    = TEMP+6
G_SH    = TEMP+7
G_TL    = TEMP+8
G_K     = TEMP+9
G_CANH  = TEMP+10
G_XL    = _zp_px
G_XH    = _zp_py
G_YL    = _zp_vx
G_YH    = _zp_vy
G_FC4   = _zp_tmp
G_PALH  = _zp_sa

b14_init_globals:
	lda #0
	ldx ADV_ROWS
	cpx #27
	bcc @ig_nt
	lda #1
@ig_nt:
	sta <G_TALL
	lda _frame_cnt
	lsr a
	lsr a
	and #1
	sta <G_FC4
	lda #0
	ldx _game_state
	cpx #4			; STATE_PLAY
	bne @ig_ch
	ldx _p_alive
	beq @ig_ch
	ldx _p_invuln
	bne @ig_ch
	lda #1
@ig_ch:
	sta <G_CANH
	rts

; Emit 2 horizontally mirrored OAM sprites at (G_SX, A) and (G_SX+8, A) with tile Y.
; Input: A = sy, Y = tile, X = spr_idx. Updates X. Clobbers A, _zp_sy.
b14_oam_pair:
	cmp #232
	bcs @bop_ret
	cpx #248
	bcs @bop_ret
	sta <_zp_sy
	sta OAM_BUF,x
	tya
	sta OAM_BUF+1,x
	lda <G_PAL
	sta OAM_BUF+2,x
	lda <G_SX
	sta OAM_BUF+3,x
	inx
	inx
	inx
	inx
	cpx #248
	bcs @bop_ret
	lda <_zp_sy
	sta OAM_BUF,x
	tya
	sta OAM_BUF+1,x
	lda <G_PALH
	sta OAM_BUF+2,x
	lda <G_SX
	clc
	adc #8
	sta OAM_BUF+3,x
	inx
	inx
	inx
	inx
@bop_ret:
	rts

	.import _adv_yuki_danmaku_b14
	.export _fast_yuki_emit_b14

; Fast BANK14 Yuki-Onna downward-only 9-way bullet emitter into $7A00..$7AEF (0 BSS, 8.8 fixed point!)
; Inputs: zp_px=ox, zp_py=oy, zp_sx=idx9 (0..8: W,WSW,SW,SSW,S,SSE,SE,ESE,E -> ZERO upward shots!),
;         zp_sy=spd (0=slow ~0.95 px/f, 1=med ~1.35 px/f), zp_sa=pal_bit (0|$80)
; Pre-split 8.8 velocities for 30Hz split-step (2x per tick = ~0.95 & ~1.35 px/frame!)
; idx 0..8 = W, WSW, SW, SSW, S, SSE, SE, ESE, E (ZERO upward shots!)
yuki_vxl_b14:
	; Slow (~0.95 px/f = 1.90 px/tick): -1.88, -1.75, -1.34, -0.72, 0, +0.72, +1.34, +1.75, +1.88
	.byte $20, $40, $A8, $48, $00, $B8, $58, $C0, $E0
	; Med  (~1.35 px/f = 2.70 px/tick): -2.68, -2.50, -1.90, -1.04, 0, +1.04, +1.90, +2.50, +2.68
	.byte $50, $80, $18, $F6, $00, $0A, $E8, $80, $B0
yuki_vxh_b14:
	.byte $FE, $FE, $FE, $FF, $00, $00, $01, $01, $01
	.byte $FD, $FD, $FE, $FE, $00, $01, $01, $02, $02
yuki_vyl_b14:
	; Slow vy >= +0.36/tick: +0.36, +0.72, +1.34, +1.75, +1.90, +1.75, +1.34, +0.72, +0.36
	.byte $5C, $B8, $58, $C0, $E6, $C0, $58, $B8, $5C
	; Med  vy >= +0.50/tick: +0.50, +1.04, +1.90, +2.50, +2.70, +2.50, +1.90, +1.04, +0.50
	.byte $80, $0A, $E6, $80, $B3, $80, $E6, $0A, $80
yuki_vyh_b14:
	.byte $00, $00, $01, $01, $01, $01, $01, $00, $00
	.byte $00, $01, $01, $02, $02, $02, $01, $01, $00
yuki_cvx_b14:
	.byte $FF, 1        ; sy=3 drift -1, sy=4 drift +1

; High-visibility shmup bullet emitter (BANK14, 0 BSS):
; Linear mode (zp_sy = 0 slow or 1 med): zp_sx = idx9 (0..8 = W..S..E, ZERO upward shots!)
; Cosine-wave mode (zp_sy >= 2):         zp_sx = initial phase (0..15), zp_sy = 2(drift 0), 3(drift -1), 4(drift +1)
; zp_sa = 0 -> Crimson Orb ($FA, Pal 0); zp_sa = $80 -> Gold Star-Diamond ($FB, Pal 3)
_fast_yuki_emit_b14:
	ldy #YUKI_MAX
	ldx ADV_EN_TMR+2
@ye_find:
	cpx #YUKI_MAX
	bcc @ye_ok
	ldx #0
@ye_ok:
	lda YUKI_DIR,x
	beq @ye_got
	inx
	dey
	bne @ye_find
	rts
@ye_got:
	txa
	clc
	adc #1
	cmp #YUKI_MAX
	bcc @ye_cur
	lda #0
@ye_cur:
	sta ADV_EN_TMR+2
	lda <_zp_px
	sta YUKI_X,x
	lda <_zp_py
	sta YUKI_Y,x
	lda #0
	sta YUKI_FX,x
	sta YUKI_FY,x
	lda #115            ; 115 ticks @ 30Hz = 3.8s lifetime
	sta YUKI_TMR,x
	; High-contrast black-outlined shmup orb ($FA Pal 0 Crimson) or star-diamond ($FB Pal 3 Gold)!
	bit <_zp_sa
	bmi @ye_gold
	lda #$FA
	sta YUKI_TILE,x
	lda #$00            ; Pal 0: Black outline + Vivid Crimson + White core!
	beq @ye_attr
@ye_gold:
	lda #$FB
	sta YUKI_TILE,x
	lda #$03            ; Pal 3: Black outline + Blazing Gold + Pure White core!
@ye_attr:
	sta YUKI_ATTR,x
	lda <_zp_sy
	cmp #2
	bcs @ye_cos
	; Linear mode: DIR = 1, load 8.8 velocity from table
	lda #1
	sta YUKI_DIR,x
	lda <_zp_sx
	ldy <_zp_sy
	beq @ye_idx
	clc
	adc #9
@ye_idx:
	tay
	lda yuki_vxl_b14,y
	sta YUKI_VXL,x
	lda yuki_vxh_b14,y
	sta YUKI_VXH,x
	lda yuki_vyl_b14,y
	sta YUKI_VYL,x
	lda yuki_vyh_b14,y
	sta YUKI_VYH,x
	rts
@ye_cos:
	lda #$80
	sta YUKI_DIR,x
	lda <_zp_sx
	and #$0F
	sta YUKI_VXL,x
	lda #0
	sta YUKI_VYL,x
	ldy <_zp_sy
	cpy #2
	bne @ye_curtain
	; sy=2 (Double-Helix Cosine Cannon): exact 2D player-aimed (zp_vx, zp_vy)!
	lda <_zp_vy
	sta YUKI_VYH,x
	lda <_zp_vx
	sta YUKI_VXH,x
	rts
@ye_curtain:
	; sy=3/4 (Cosine Wave Curtain): graceful wave biased toward player
	lda #$02
	sta YUKI_VYH,x
	lda <_zp_vx
	cmp #$80
	ror a               ; aim_vx / 2
	clc
	adc yuki_cvx_b14-3,y
	sta YUKI_VXH,x
	rts

kt_pk_st: .byte KT_ST_WINDUP, KT_ST_WIND_TOSS, KT_ST_JUMP_WALL, KT_ST_SPIN_DASH, KT_ST_WINDUP, KT_ST_WIND_TOSS, KT_ST_LOW_SWEEP, KT_ST_SLIDE
kt_pk_po: .byte 6,            11,              3,               9,               6,            11,              8,               17
kt_pk_tm: .byte 26,           20,              34,              46,              26,           20,              26,              28
kt_pk_sp: .byte 0,            0,               0,               2,               0,            0,               2,               2
kt_pk_fx: .byte 15,           0,               1,               15,              15,           0,               3,               1

kt_whirl_prep:
	lda _kt_x,x
	clc
	adc #8
	sta <TEMP+6
	lda <_zp_tmp
	sec
	sbc #20
	sta <TEMP+7
	rts

kt_sfx:
	jsr _bank_sfx
	ldx <_zp_i
	rts

kt_face_x:
	lda _kt_x,x
	clc
	adc #16
	cmp <_zp_subx
	lda #0
	bcc @r
	lda #1
@r:
	sta <TEMP+5
	lda _kt_flg,x
	and #($FF - KT_F_DIR)
	ora <TEMP+5
	sta _kt_flg,x
	rts

kt_set_vx_x:
	ldy <TEMP+5
	beq @pos
	eor #$FF
	clc
	adc #1
@pos:
	sta _kt_vx,x
	rts

kt_move_x:
	lda _kt_vx,x
	bpl @pos
	clc
	adc _kt_x,x
	bcs @chk_lo
	lda #12
@chk_lo:
	cmp #12
	bcs @st
	lda #12
	jmp @st
@pos:
	clc
	adc _kt_x,x
	bcs @hi
	cmp #213
	bcc @st
@hi:
	lda #212
@st:
	sta _kt_x,x
	rts

kt_grav_x:
	sta <TEMP+6		; min vy (e.g. -6 = $FA)
	lda _frame_cnt
	and #1
	bne @mv
	lda _kt_vy,x
	cmp <TEMP+6
	beq @mv
	dec _kt_vy,x
@mv:
	lda _kt_h,x
	clc
	adc _kt_vy,x
	sta <TEMP+6		; raw new h (C=1 if overflow)
	rts

; Spawn wind blade/whirlwind in ADV_EN_*[0..5]
; A = type (1=blade, 2=whirl), TEMP+6 = sx, TEMP+7 = sy, _zp_sa = vx
kt_spawn_proj:
	sta <_zp_st
	stx <_zp_sy
	ldx #0
@flp:
	lda ADV_EN_TYPE,x
	beq @found
	inx
	cpx #6
	bne @flp
	ldx <_zp_sy
	rts
@found:
	lda <_zp_st
	sta ADV_EN_TYPE,x
	txa
	asl a
	tay
	lda <TEMP+6
	asl a
	asl a
	asl a
	asl a
	sta ADV_EN_X,y
	lda <TEMP+6
	lsr a
	lsr a
	lsr a
	lsr a
	sta ADV_EN_X+1,y
	lda <TEMP+7
	asl a
	asl a
	asl a
	asl a
	sta ADV_EN_Y,y
	lda <TEMP+7
	lsr a
	lsr a
	lsr a
	lsr a
	sta ADV_EN_Y+1,y
	lda <_zp_sa
	sta ADV_EN_VX,x
	lda #0
	sta ADV_EN_VY,x
	sta ADV_EN_HP,x
	lda #85
	sta ADV_EN_TMR,x
	ldx <_zp_sy
	rts

; Damage twin X: A = dmg, Y = knock vx
kt_damage_x:
	sta <TEMP+6
	tya
	sta <_zp_sa
	lda _kt_hp,x
	bne @alive
	rts
@alive:
	sec
	sbc <TEMP+6
	bcs @keep
	lda #0
@keep:
	sta _kt_hp,x
	lda _kt_hp
	clc
	adc _kt_hp+1
	sta ADV_BOSS_HP
	lda _hud_dirty
	ora #2
	sta _hud_dirty
	lda #6
	sta _shake_tmr
	lda _kt_hp,x
	beq @tr_0
	jmp @hurt
@tr_0:
	; Twin defeated!
	lda #0
	sta _kt_h,x
	sta _kt_vx,x
	sta _kt_vy,x
	sta _kt_inv,x
	lda #KT_ST_DEFEATED
	sta _kt_st,x
	lda #22			; KT_DEFEATED
	sta _kt_pose,x
	sta _kt_tmr,x
	lda _kt_x,x
	clc
	adc #16
	sta _puff_x+1,x
	lda <_zp_tmp
	sec
	sbc #16
	sta _puff_y+1,x
	lda #0
	sta _puff_pal+1,x
	lda #(128 | 48)
	sta _puff_tmr+1,x
	lda ADV_BOSS_HP
	bne @enrage
	; Both defeated -> restore R5=107 for victory puff F5 and clear!
	lda #5
	sta $8000
	lda #107
	sta $8001
	lda #0
	sta ADV_BOSS_ACTIVE
	lda #1
	sta $7C00 + 15		; adv.clear = 1
	ldy #5
@clr_p:
	sta ADV_EN_TYPE,y
	dey
	bpl @clr_p
	lda #10			; SFX_WIN
	jmp _bank_sfx
@enrage:
	; Survivor enters ENRAGED mode!
	txa
	eor #1
	tay
	lda _kt_flg,y
	ora #KT_F_ENRAGE
	sta _kt_flg,y
	lda #0
	sta _kt_vx,y
	sta _kt_vy,y
	sta _kt_h,y
	lda #KT_ST_TAUNT
	sta _kt_st,y
	lda #13			; KT_TAUNT
	sta _kt_pose,y
	lda #24
	sta _kt_tmr,y
	lda #15			; SFX_OVERTIME
	jmp _bank_sfx
@hurt:
	lda #20
	sta _kt_inv,x
	lda <_zp_sa
	sta _kt_vx,x
	lda #KT_ST_HURT
	sta _kt_st,x
	lda #18			; KT_HURT
	sta _kt_pose,x
	lda #12
	sta _kt_tmr,x
	lda #18			; SFX_BREAK
	jmp _bank_sfx

_fast_kt_step_b11:
	; kfl = boss_floor_y - cam_y
	lda KT_FLOOR_Y
	sec
	sbc ADV_CAM_Y
	sta <_zp_tmp
	; kpx = p_px[0] + 6, kpy = adv.py - cam_y
	lda _p_px
	clc
	adc #6
	sta <_zp_subx
	lda ADV_PY
	sec
	sbc ADV_CAM_Y
	sta <_zp_suby

	; One-time twin init (uses adv.en_type[6] == $CC sentinel — safe from projectiles 0..5!)
	lda ADV_EN_TYPE+6
	cmp #$CC
	beq @inited
	ldy #19
	lda #0
@zlp:
	sta _kt_x,y
	dey
	bpl @zlp
	lda #$CC
	sta ADV_EN_TYPE+6
	lda #5
	sta _kt_hp
	sta _kt_hp+1
	lda #184
	sta _kt_x
	lda #(KT_F_DIR | KT_F_FLANK)
	sta _kt_flg
	lda #KT_ST_TAUNT
	sta _kt_st
	lda #13
	sta _kt_pose
	lda #48
	sta _kt_tmr
	lda #136
	sta _kt_x+1
	lda #$FC		; -4
	sta _kt_vx+1
	lda #8
	sta _kt_vy+1
	lda #KT_F_DIR
	sta _kt_flg+1
	lda #KT_ST_JUMP_WALL
	sta _kt_st+1
	lda #3
	sta _kt_pose+1
	lda #34
	sta _kt_tmr+1
	lda #10
	sta ADV_BOSS_HP
	sta ADV_BOSS_MAX_HP
	lda #0
	sta KT_BOSS_DROP
	lda _hud_dirty
	ora #2
	sta _hud_dirty
@inited:

	; Dynamic sandwich flanks when both twins are alive
	lda _kt_hp
	beq @no_flk
	lda _kt_hp+1
	beq @no_flk
	lda _kt_x
	cmp _kt_x+1
	beq @flk_l
	bcc @flk_l
	lda _kt_flg
	ora #KT_F_FLANK
	sta _kt_flg
	lda _kt_flg+1
	and #($FF - KT_F_FLANK)
	sta _kt_flg+1
	jmp @no_flk
@flk_l:
	lda _kt_flg
	and #($FF - KT_F_FLANK)
	sta _kt_flg
	lda _kt_flg+1
	ora #KT_F_FLANK
	sta _kt_flg+1
@no_flk:

	; Loop over both twins (w = 0..1)
	lda #0
	sta <_zp_i
@wlp:
	ldx <_zp_i
	lda _kt_hp,x
	bne @walive
	lda #0
	sta _kt_h,x
	lda #22			; KT_DEFEATED
	sta _kt_pose,x
	jmp @wnext
@walive:
	lda _kt_inv,x
	beq @noinv
	dec _kt_inv,x
@noinv:
	lda _kt_st,x
	sta <TEMP+0
	lda _kt_flg,x
	sta <TEMP+1
	and #KT_F_ENRAGE
	lsr a
	lsr a
	sta <TEMP+4		; enr (0/1)
	lda _kt_x,x
	sta <TEMP+2
	lda _kt_tmr,x
	sta <TEMP+3
	lda <TEMP+2
	clc
	adc #16
	cmp <_zp_subx
	lda #0
	bcc @wdlr
	lda #1
@wdlr:
	sta <TEMP+5		; dl (1 if player left of twin)

	lda <TEMP+0
	beq @tr_1
	jmp @n_flk
@tr_1:
	; --- KT_ST_FLANK (0) ---
	lda #68
	ldy <TEMP+4
	beq @fgap
	lda #40
@fgap:
	sta <TEMP+6
	lda <TEMP+1
	and #KT_F_FLANK
	beq @ftgt_l
	lda <_zp_subx
	clc
	adc <TEMP+6
	bcs @fmax
	cmp #204
	bcc @fgot
@fmax:
	lda #204
	jmp @fgot
@ftgt_l:
	lda <_zp_subx
	sec
	sbc <TEMP+6
	bcc @fmin
	cmp #12
	bcs @fgot
@fmin:
	lda #12
@fgot:
	sta <_zp_sx		; tx
	lda <TEMP+4
	asl a
	adc #1
	sta <_zp_sy		; spd (1 duo, 3 enraged)
	lda <TEMP+2
	clc
	adc #16
	clc
	adc <_zp_sy
	bcs @f_runl
	cmp <_zp_sx
	bcs @f_chk_l
	; move right
	lda <TEMP+2
	clc
	adc <_zp_sy
	sta _kt_x,x
	lda <TEMP+1
	and #($FF - KT_F_DIR)
	sta _kt_flg,x
	jmp @f_runp
@f_chk_l:
	lda <TEMP+2
	clc
	adc #16
	sec
	sbc <_zp_sy
	bcc @f_idle
	cmp <_zp_sx
	bcc @f_idle
	beq @f_idle
@f_runl:
	lda <TEMP+2
	sec
	sbc <_zp_sy
	sta _kt_x,x
	lda <TEMP+1
	ora #KT_F_DIR
	sta _kt_flg,x
@f_runp:
	lda _frame_cnt
	and #4
	beq @r2
	lda #1
	jmp @rset
@r2:
	lda #2
@rset:
	sta _kt_pose,x
	jmp @f_end
@f_idle:
	jsr kt_face_x
	lda #0
	sta _kt_pose,x
@f_end:
	lda #0
	sta _kt_h,x
	lda <TEMP+3
	beq @do_pick
	dec _kt_tmr,x
	jmp @hit_plr
@do_pick:
	; Same-side sandwich check!
	jsr kt_face_x
	lda <TEMP+2
	clc
	adc #16
	cmp <_zp_subx
	lda #0
	rol a
	sta <_zp_sx		; side_self
	txa
	eor #1
	tay
	lda _kt_hp,y
	beq @pk_norm
	lda _kt_x,y
	clc
	adc #16
	cmp <_zp_subx
	lda #0
	rol a
	cmp <_zp_sx
	bne @pk_norm
	lda _frame_cnt
	eor <_zp_i
	and #1
	beq @pk_sd
	lda #7			; SLIDE cross-up!
	jmp @pk_go
@pk_sd:
	lda #3			; SPIN_DASH cross-up!
	jmp @pk_go
@pk_norm:
	lda _frame_cnt
	clc
	adc <_zp_i
	adc KT_BOSS_DROP
	inc KT_BOSS_DROP
	and #7
@pk_go:
	tay
	lda kt_pk_st,y
	sta _kt_st,x
	lda kt_pk_po,y
	sta _kt_pose,x
	lda kt_pk_tm,y
	ldx <TEMP+4
	beq @pk_tm
	cpy #1
	beq @pk_tm
	cpy #5
	beq @pk_tm
	sec
	sbc #12
@pk_tm:
	ldx <_zp_i
	sta _kt_tmr,x
	lda kt_pk_sp,y
	beq @pk_nosp
	ldy <TEMP+4
	beq @pk_spd
	clc
	adc #2
@pk_spd:
	jsr kt_set_vx_x
	jmp @pk_fx
@pk_nosp:
	cpy #2
	bne @pk_zvx
	lda #8
	sta _kt_vy,x
	lda _kt_x,x
	cmp #112
	lda #4
	bcs @pk_jw
	lda #$FC		; -4
@pk_jw:
	sta _kt_vx,x
	jmp @pk_fx
@pk_zvx:
	lda #0
	sta _kt_vx,x
@pk_fx:
	lda kt_pk_fx,y
	beq @pk_done
	jsr kt_sfx
@pk_done:
	jmp @hit_plr

@n_flk:
	cmp #KT_ST_WINDUP
	bne @n_wu
	jsr kt_face_x
	lda <TEMP+3
	beq @wu_go
	dec _kt_tmr,x
	jmp @hit_plr
@wu_go:
	lda <TEMP+4
	asl a
	adc #2
	jsr kt_set_vx_x
	lda #KT_ST_SLASH
	sta _kt_st,x
	lda #7			; KT_SLASH
	sta _kt_pose,x
	lda #16
	sta _kt_tmr,x
	lda #3
	jsr kt_sfx
	jmp @hit_plr

@n_wu:
	cmp #KT_ST_SLASH
	beq @do_dash
	cmp #KT_ST_LOW_SWEEP
	beq @do_dash
	cmp #KT_ST_SLIDE
	bne @n_dash
@do_dash:
	jsr kt_move_x
	lda <TEMP+3
	beq @d_end
	dec _kt_tmr,x
	jmp @hit_plr
@d_end:
	lda <TEMP+0
	cmp #KT_ST_SLASH
	bne @d_ret
	lda <TEMP+4
	beq @d_ret
	; Enraged chains SLASH -> LOW_SWEEP!
	lda #4
	jsr kt_set_vx_x
	lda #KT_ST_LOW_SWEEP
	sta _kt_st,x
	lda #8
	sta _kt_pose,x
	lda #18
	sta _kt_tmr,x
	lda #3
	jsr kt_sfx
	jmp @hit_plr
@d_ret:
	jmp @rest_x

@n_dash:
	cmp #KT_ST_WIND_TOSS
	bne @n_wt
	jsr kt_face_x
	lda <TEMP+3
	cmp #12
	beq @wt_fire
	ldy <TEMP+4
	beq @wt_tick
	cmp #4
	bne @wt_tick
@wt_fire:
	lda <TEMP+2
	ldy <TEMP+5
	beq @wt_fr
	clc
	adc #2
	jmp @wt_fx
@wt_fr:
	clc
	adc #24
@wt_fx:
	sta <TEMP+6
	lda <_zp_tmp
	sec
	sbc #22
	sec
	sbc _kt_h,x
	sta <TEMP+7
	lda #32
	ldy <TEMP+4
	beq @wt_vsp
	lda #48
@wt_vsp:
	ldy <TEMP+5
	beq @wt_vo
	eor #$FF
	clc
	adc #1
@wt_vo:
	sta <_zp_sa
	lda #1
	jsr kt_spawn_proj
	lda #3
	jsr kt_sfx
@wt_tick:
	lda <TEMP+3
	beq @wt_end
	dec _kt_tmr,x
	jmp @hit_plr
@wt_end:
	jmp @rest_x

@n_wt:
	cmp #KT_ST_SPIN_DASH
	bne @n_sd
	lda _frame_cnt
	and #2
	beq @sd2
	lda #9
	jmp @sdp
@sd2:
	lda #23
@sdp:
	sta _kt_pose,x
	jsr kt_move_x
	lda _kt_x,x
	cmp #13
	bcc @sd_wall
	cmp #212
	bcs @sd_wall
	lda <TEMP+3
	beq @sd_end
	dec _kt_tmr,x
	jmp @hit_plr
@sd_wall:
	lda #0
	sta _kt_vx,x
	lda #6
	sta _shake_tmr
	lda #KT_ST_DIZZY
	sta _kt_st,x
	lda #19			; KT_DIZZY
	sta _kt_pose,x
	lda #48
	ldy <TEMP+4
	beq @sd_dt
	lda #12
@sd_dt:
	sta _kt_tmr,x
	; Enraged wall-slam blasts a rebound whirlwind back across the floor!
	lda <TEMP+4
	beq @sd_nowh
	jsr kt_whirl_prep
	lda #46
	ldy _kt_x,x
	cpy #112
	bcc @sd_wv
	lda #($100 - 46)
@sd_wv:
	sta <_zp_sa
	lda #2
	jsr kt_spawn_proj
@sd_nowh:
	lda #19			; SFX_CLANG
	jsr kt_sfx
	jmp @hit_plr
@sd_end:
	jmp @rest_x

@n_sd:
	cmp #KT_ST_JUMP_WALL
	bne @n_jw
	lda #$FA		; -6
	jsr kt_grav_x
	jsr kt_move_x
	lda _kt_vy,x
	bmi @jw_f
	lda #3			; KT_JUMP
	jmp @jwp
@jw_f:
	lda #4			; KT_FALL
@jwp:
	sta _kt_pose,x
	lda _kt_x,x
	cmp #13
	bcc @jw_wl
	cmp #212
	bcs @jw_wr
	lda <TEMP+6
	bpl @jw_air
	lda #0
	sta _kt_h,x
	lda #KT_ST_LAND
	sta _kt_st,x
	lda #5
	sta _kt_pose,x
	lda #9
	sta _kt_tmr,x
	jmp @hit_plr
@jw_air:
	sta _kt_h,x
	jmp @hit_plr
@jw_wl:
	lda <TEMP+1
	and #($FF - KT_F_DIR)
	sta _kt_flg,x
	jmp @jw_cl
@jw_wr:
	lda <TEMP+1
	ora #KT_F_DIR
	sta _kt_flg,x
@jw_cl:
	lda #0
	sta _kt_vx,x
	sta _kt_vy,x
	lda #KT_ST_WALL_CLING
	sta _kt_st,x
	lda #14			; KT_WALL_CLING
	sta _kt_pose,x
	lda #32
	ldy <TEMP+4
	beq @jw_ct
	lda #10
@jw_ct:
	sta _kt_tmr,x
	jmp @hit_plr

@n_jw:
	cmp #KT_ST_WALL_CLING
	bne @n_wc
	lda <TEMP+3
	beq @wc_go
	dec _kt_tmr,x
	jmp @hit_plr
@wc_go:
	lda #KT_ST_WALL_KICK
	sta _kt_st,x
	lda #15			; KT_WALL_KICK
	sta _kt_pose,x
	lda #14
	sta _kt_tmr,x
	lda #1
	jsr kt_sfx
	jmp @hit_plr

@n_wc:
	cmp #KT_ST_WALL_KICK
	bne @n_wk
	lda <TEMP+3
	beq @wk_go
	dec _kt_tmr,x
	jmp @hit_plr
@wk_go:
	lda _kt_x,x
	cmp #112
	lda #0
	bcc @wk_d
	lda #1
@wk_d:
	sta <TEMP+5
	lda <TEMP+4
	asl a
	adc #2
	jsr kt_set_vx_x
	lda #$FD		; -3
	sta _kt_vy,x
	lda <TEMP+1
	and #($FF - KT_F_DIR)
	ora <TEMP+5
	sta _kt_flg,x
	lda #KT_ST_AIR_DIVE
	sta _kt_st,x
	lda #10			; KT_AIR_DIVE
	sta _kt_pose,x
	lda #40
	sta _kt_tmr,x
	lda #3
	jsr kt_sfx
	jmp @hit_plr

@n_wk:
	cmp #KT_ST_AIR_DIVE
	bne @n_ad
	jsr kt_move_x
	lda _kt_h,x
	clc
	adc _kt_vy,x
	bmi @ad_lnd
	beq @ad_lnd
	sta _kt_h,x
	jmp @hit_plr
@ad_lnd:
	lda #0
	sta _kt_h,x
	lda #4
	sta _shake_tmr
	lda <TEMP+4
	beq @ad_nl
	; Enraged emits twin left+right floor shockwave whirlwinds on dive landing!
	jsr kt_whirl_prep
	lda #($100 - 46)
	sta <_zp_sa
	lda #2
	jsr kt_spawn_proj
	lda #46
	sta <_zp_sa
	lda #2
	jsr kt_spawn_proj
@ad_nl:
	lda #KT_ST_LAND
	sta _kt_st,x
	lda #5
	sta _kt_pose,x
	lda #9
	sta _kt_tmr,x
	jmp @hit_plr

@n_ad:
	; LAND, DODGE, GUARD, TAUNT, HURT, DIZZY
	cmp #KT_ST_DODGE
	beq @m_dh
	cmp #KT_ST_HURT
	bne @m_g
@m_dh:
	jsr kt_move_x
@m_g:
	lda <TEMP+0
	cmp #KT_ST_DODGE
	bne @m_drop
	lda #$FB		; -5
	jsr kt_grav_x
	lda <TEMP+6
	bpl @m_sh
	lda #0
@m_sh:
	sta _kt_h,x
	jmp @m_tm
@m_drop:
	lda _kt_h,x
	cmp #4
	bcc @m_z
	sec
	sbc #3
	sta _kt_h,x
	jmp @m_tm
@m_z:
	lda #0
	sta _kt_h,x
@m_tm:
	lda <TEMP+3
	beq @m_end
	dec _kt_tmr,x
	jmp @hit_plr
@m_end:
@rest_x:
	lda #KT_ST_FLANK
	sta _kt_st,x
	lda #0
	sta _kt_pose,x
	lda #56
	ldy <TEMP+4
	beq @m_et
	lda #14
@m_et:
	sta _kt_tmr,x

	; --- Player stomp / contact vs this living twin ---
@hit_plr:
	ldx <_zp_i
	lda _p_alive
	bne @tr_2
	jmp @wnext
@tr_2:
	lda ADV_BOSS_HP
	bne @tr_3
	jmp @wnext
@tr_3:
	lda _kt_x,x
	sta <TEMP+2
	lda <_zp_tmp
	sec
	sbc #32
	sec
	sbc _kt_h,x
	sta <TEMP+6		; sy
	; Overlap: p_px+12 >= sx+4 && p_px <= sx+28 && kpy+14 >= sy+4 && kpy <= sy+30
	lda _p_px
	clc
	adc #8
	cmp <TEMP+2
	bcc @wnext
	lda <TEMP+2
	clc
	adc #28
	cmp _p_px
	bcc @wnext
	lda <_zp_suby
	clc
	adc #10
	cmp <TEMP+6
	bcc @wnext
	lda <TEMP+6
	clc
	adc #30
	cmp <_zp_suby
	bcc @wnext
	; Check stomp
	lda _p_vy
	bmi @chk_dmg
	cmp #9
	bcc @chk_dmg
	lda <_zp_suby
	clc
	adc #14
	sta <_zp_sx
	lda <TEMP+6
	clc
	adc #16
	cmp <_zp_sx
	bcc @chk_dmg
	lda _kt_inv,x
	bne @chk_dmg
	lda _kt_st,x
	cmp #KT_ST_SPIN_DASH
	beq @chk_dmg
	lda #($100 - 48)
	sta _p_vy
	ldy #$FE		; -2
	lda <TEMP+2
	clc
	adc #12
	cmp _p_px
	bcc @st_go
	ldy #2
@st_go:
	lda #1
	jsr kt_damage_x
	jmp @wnext
@chk_dmg:
	lda _kt_st,x
	cmp #KT_ST_DIZZY
	beq @wnext
	cmp #KT_ST_HURT
	beq @wnext
	lda #0
	jsr _bank_hurt_player
	ldx <_zp_i
@wnext:
	inc <_zp_i
	lda <_zp_i
	cmp #2
	bcs @arrows
	jmp @wlp

	; --- Independent player arrow hits vs BOTH living twins ---
@arrows:
	lda #0
	sta <TEMP+7
@alp:
	ldy <TEMP+7
	lda _a_state,y
	cmp #1			; ARROW_FLYING
	beq @tr_4
	jmp @anxt
@tr_4:
	lda _a_owner,y
	beq @tr_5
	jmp @anxt
@tr_5:
	tya
	asl a
	tay
	lda _adv_ax,y
	sec
	sbc KT_BOSS_CAM_X
	sta <_zp_sx		; ax
	lda _adv_ax+1,y
	sbc KT_BOSS_CAM_X+1
	beq @tr_6
	jmp @anxt
@tr_6:
	lda _adv_ay,y
	sec
	sbc ADV_CAM_Y
	sta <_zp_sy		; ay
	lda _adv_ay+1,y
	sbc ADV_CAM_Y+1
	beq @tr_7
	jmp @anxt
@tr_7:

	ldx #0
@awlp:
	stx <_zp_i
	lda _kt_hp,x
	bne @tr_8
	jmp @awnxt
@tr_8:
	lda _kt_x,x
	sta <TEMP+2
	lda <_zp_tmp
	sec
	sbc #32
	sec
	sbc _kt_h,x
	sta <TEMP+6		; sy
	; Overlap: ax+6 >= sx+2 && ax <= sx+30 && ay+6 >= sy+2 && ay <= sy+30
	lda <_zp_sx
	clc
	adc #4
	cmp <TEMP+2
	bcs @tr_9
	jmp @awnxt
@tr_9:
	lda <TEMP+2
	clc
	adc #30
	cmp <_zp_sx
	bcc @awnxt
	lda <_zp_sy
	clc
	adc #4
	cmp <TEMP+6
	bcc @awnxt
	lda <TEMP+6
	clc
	adc #30
	cmp <_zp_sy
	bcc @awnxt
	; Hit! Check SPIN_DASH / GUARD deflect
	ldy <TEMP+7
	lda _kt_st,x
	cmp #KT_ST_SPIN_DASH
	beq @defl
	cmp #KT_ST_GUARD
	bne @take
@defl:
	lda _a_vx,y
	eor #$FF
	clc
	adc #1
	sta _a_vx,y
	lda #($100 - 36)
	sta _a_vy,y
	lda #20
	sta _a_age,y
	lda #19
	jsr kt_sfx
	jmp @anxt
@take:
	lda _kt_inv,x
	bne @anxt
	ldx #$FE		; -2
	lda _a_vx,y
	bmi @tkv
	ldx #2
@tkv:
	stx <_zp_sa
	lda #1
	ldx _a_kind,y
	cpx #2			; ARR_BOMB
	bne @tdmg
	lda #2
@tdmg:
	sta <_zp_st
	lda #2			; ARROW_STUCK
	sta _a_state,y
	lda #0
	sta _a_vx,y
	sta _a_vy,y
	sta _a_age,y
	sta _a_kind,y
	ldx <_zp_i
	ldy <_zp_sa
	lda <_zp_st
	jsr kt_damage_x
	jmp @anxt
@awnxt:
	inx
	cpx #2
	beq @tr_10
	jmp @awlp
@tr_10:
@anxt:
	inc <TEMP+7
	lda <TEMP+7
	cmp #8
	bcs @tr_11
	jmp @alp
@tr_11:

	; Mirror primary living twin into adv.boss_*
	ldx #0
	lda _kt_hp
	bne @mir
	ldx #1
@mir:
	lda _kt_x,x
	clc
	adc KT_BOSS_CAM_X
	sta ADV_BOSS_X
	lda #0
	adc KT_BOSS_CAM_X+1
	sta ADV_BOSS_X+1
	lda KT_FLOOR_Y
	sec
	sbc #32
	sta ADV_BOSS_Y
	lda KT_FLOOR_Y+1
	sbc #0
	sta ADV_BOSS_Y+1
	lda ADV_BOSS_Y
	sec
	sbc _kt_h,x
	sta ADV_BOSS_Y
	lda ADV_BOSS_Y+1
	sbc #0
	sta ADV_BOSS_Y+1
	lda _kt_inv,x
	sta KT_BOSS_INV
	lda _kt_flg,x
	and #1
	sta KT_BOSS_DIR
	lda _kt_st,x
	sta KT_BOSS_PHASE
	lda _kt_tmr,x
	sta KT_BOSS_TMR
	rts


_adv_geysers_b14:
	lda <_zp_sa
	cmp #$3C
	bne @g_not_oni
	jmp _adv_step_oni_b14
@g_not_oni:
	cmp #$5A
	bne @g_not_yk
	jmp _adv_yuki_danmaku_b14
@g_not_yk:
	cmp #$77
	bne @g_norm
	jmp _fast_kt_step_b11
@g_norm:
	jsr b14_init_globals
	lda ADV_STAGE
	cmp #9
	bcc @pal_lt9
	lda #3			; Paradise: Pal 3 (Imperial Gold / Pure White Light)
	bne @pal_set
@pal_lt9:
	cmp #6
	bcc @pal_lt6
	lda #0			; Hell: Pal 0 (Crimson / Gold)
	beq @pal_set
@pal_lt6:
	lda #1			; Ice: Pal 1 (Cyan / White)
@pal_set:
	sta <G_PAL
	ora #$40		; OAM_FLIP_H
	sta <G_PALH
	lda #0
	sta <G_IDX

@g_loop:
	ldy <G_IDX
	cpy #4
	bcs @g_ah2
	lda ADV_AH_ACTIVE,y
	cmp #6			; HZ_GEYSER
	beq @g_ah1_ok
	jmp @g_next
@g_ah1_ok:
	lda _frame_cnt
	clc
	adc ADV_AH_VX,y
	and #$7F
	sta <G_PH
	tya
	asl a
	tay
	lda ADV_AH_X,y
	sta <G_XL
	lda ADV_AH_X+1,y
	sta <G_XH
	lda ADV_AH_Y,y
	sta <G_YL
	lda ADV_AH_Y+1,y
	sta <G_YH
	lda ADV_AH_MINX,y
	jmp @g_have_slot

@g_ah2:
	tya
	sec
	sbc #4
	tay
	lda _ah2_active,y
	cmp #6			; HZ_GEYSER
	bne @g_next_j
	lda _frame_cnt
	clc
	adc _ah2_vx,y
	and #$7F
	sta <G_PH
	tya
	asl a
	tay
	lda _ah2_x,y
	sta <G_XL
	lda _ah2_x+1,y
	sta <G_XH
	lda _ah2_y,y
	sta <G_YL
	lda _ah2_y+1,y
	sta <G_YH
	lda _ah2_minx,y

@g_have_slot:
	cmp #3
	bcc @ht_def
	cmp #7
	bcc @ht_ok
@ht_def:
	lda #5
@ht_ok:
	sta <G_HT

	; X screen clip: 0 <= x - cam_x < 240
	lda <G_XL
	sec
	sbc ADV_CAM_X
	sta <G_SX
	lda <G_XH
	sbc ADV_CAM_X+1
	bcc @g_next_j
	bne @g_next_j
	lda <G_SX
	cmp #240
	bcs @g_next_j

	; Y screen clip: 16 <= (tall ? y - cam_y : y) < 232
	lda <G_TALL
	beq @y_flat
	lda <G_YL
	sec
	sbc ADV_CAM_Y
	sta <G_SY
	lda <G_YH
	sbc ADV_CAM_Y+1
	bne @g_next_j
	beq @y_chk
@y_flat:
	lda <G_YH
	bne @g_next_j
	lda <G_YL
	sta <G_SY
@y_chk:
	lda <G_SY
	cmp #16
	bcc @g_next_j
	cmp #232
	bcc @g_on_scr
@g_next_j:
	jmp @g_next

@g_on_scr:
	; Eruption SFX on ph == 56 during STATE_PLAY
	lda <G_PH
	cmp #56
	bne @no_sfx
	lda _game_state
	cmp #4
	bne @no_sfx
	lda <G_IDX
	pha
	lda <G_PAL
	pha
	lda <G_HT
	pha
	lda <G_SX
	pha
	lda <G_SY
	pha
	lda <G_XL
	pha
	lda <G_XH
	pha
	lda <G_YL
	pha
	lda <G_YH
	pha
	lda #22			; SFX_GEYSER
	jsr _bank_sfx
	pla
	sta <G_YH
	pla
	sta <G_YL
	pla
	sta <G_XH
	pla
	sta <G_XL
	pla
	sta <G_SY
	pla
	sta <G_SX
	pla
	sta <G_HT
	pla
	sta <G_PAL
	ora #$40
	sta <G_PALH
	pla
	sta <G_IDX
	lda #56
	sta <G_PH
	jsr b14_init_globals
@no_sfx:
	ldx <_spr_idx
	; Vent pair at (sx, sy - 1)
	lda <G_SY
	sec
	sbc #1
	ldy #$42		; SPR_GEYSER_VENT
	jsr b14_oam_pair

	; Dormant check: ph < 44 || ph >= 122
	lda <G_PH
	cmp #44
	bcc @g_store_next_j
	cmp #122
	bcs @g_store_next_j

	; Warning burst: 44 <= ph < 56
	cmp #56
	bcs @not_burst
	lda <G_SY
	sec
	sbc #9
	sec
	sbc <G_FC4
	ldy #$43		; SPR_GEYSER_BURST
	jsr b14_oam_pair
@g_store_next_j:
	jmp @g_store_next

@not_burst:
	; Tapering splash: 114 <= ph < 122
	cmp #114
	bcc @erupt
	lda <G_SY
	sec
	sbc #9
	ldy #$44		; SPR_GEYSER_SPLASH
	jsr b14_oam_pair
	jmp @g_store_next

@erupt:
	; Compute shaft segment count G_SH and hitbox height G_K
	cmp #66
	bcc @er_short
	cmp #104
	bcs @er_short
	lda <G_HT
	sec
	sbc #2
	sta <G_SH
	lda <G_HT
	asl a
	asl a
	asl a
	sta <G_K
	jmp @er_hit
@er_short:
	lda <G_HT
	cmp #5
	bcc @er_ht4
	lda #2
	sta <G_SH
	lda #28
	sta <G_K
	bne @er_hit
@er_ht4:
	lda #1
	sta <G_SH
	lda #22
	sta <G_K

@er_hit:
	; Lethal plume hitbox (if STATE_PLAY && p_alive[0] && !p_invuln[0])
	lda <G_CANH
	bne @er_hit_go
	jmp @no_hit
@er_hit_go:
	; X: 0 <= (ADV_PX + 7) - G_X < 19
	lda ADV_PX
	clc
	adc #7
	sta <_zp_sx
	lda ADV_PX+1
	adc #0
	sta <_zp_sy
	lda <_zp_sx
	sec
	sbc <G_XL
	sta <_zp_sx
	lda <_zp_sy
	sbc <G_XH
	bcc @no_hit
	bne @no_hit
	lda <_zp_sx
	cmp #19
	bcs @no_hit
	; Y: 0 <= G_Y - (ADV_PY + 2) < G_K + 11
	lda ADV_PY
	clc
	adc #2
	sta <_zp_sx
	lda ADV_PY+1
	adc #0
	sta <_zp_sy
	lda <G_YL
	sec
	sbc <_zp_sx
	sta <_zp_sx
	lda <G_YH
	sbc <_zp_sy
	bcc @no_hit
	bne @no_hit
	lda <G_K
	clc
	adc #11
	sta <_zp_sy
	lda <_zp_sx
	cmp <_zp_sy
	bcs @no_hit
	; Player hit by geyser!
	stx <_spr_idx
	lda <G_IDX
	pha
	lda <G_PAL
	pha
	lda <G_PH
	pha
	lda <G_SX
	pha
	lda <G_SY
	pha
	lda <G_SH
	pha
	lda #0
	jsr _bank_hurt_player
	pla
	sta <G_SH
	pla
	sta <G_SY
	pla
	sta <G_SX
	pla
	sta <G_PH
	pla
	sta <G_PAL
	ora #$40
	sta <G_PALH
	pla
	sta <G_IDX
	jsr b14_init_globals
	ldx <_spr_idx

@no_hit:
	; Shaft tile: (ph >= 80 && ph < 104) ? $3A : $B5
	lda <G_PH
	cmp #80
	bcc @tl_sh0
	cmp #104
	bcs @tl_sh0
	lda #$3A		; SPR_GEYSER_SHAFT1
	bne @tl_set
@tl_sh0:
	lda #$B5		; SPR_GEYSER_SHAFT0
@tl_set:
	sta <G_TL

	; Shaft loop: k = 0 .. G_SH - 1, _zp_sy = 9 + (k << 3)
	lda #0
	sta <G_K
	lda #9
	sta <_zp_sy
@sh_loop:
	lda <G_K
	cmp <G_SH
	bcs @sh_done
	lda <G_SY
	sec
	sbc <_zp_sy
	bcc @sh_skip		; sy < off
	beq @sh_skip		; sy == off (need sy > off)
	cpx #248
	bcs @sh_skip
	sta OAM_BUF,x
	lda <G_TL
	sta OAM_BUF+1,x
	cmp #$3A		; SPR_GEYSER_SHAFT1?
	bne @sh_norm_pal
	lda <G_K
	eor <G_FC4
	and #1
	beq @sh_norm_pal
	lda <G_PALH
	bne @sh_wr_at
@sh_norm_pal:
	lda <G_PAL
@sh_wr_at:
	sta OAM_BUF+2,x
	lda <G_SX
	clc
	adc #4
	sta OAM_BUF+3,x
	inx
	inx
	inx
	inx
@sh_skip:
	lda <_zp_sy
	clc
	adc #8
	sta <_zp_sy
	inc <G_K
	bne @sh_loop

@sh_done:
	; Cap sprites: if (sy > 17 + (sh << 3)), where _zp_sy == 9 + (sh << 3)
	lda <_zp_sy
	clc
	adc #8
	cmp <G_SY
	bcs @g_store_next
	lda <G_SY
	sec
	sbc <_zp_sy
	sta <G_K
	ldy #$41		; SPR_GEYSER_CAP_B
	jsr b14_oam_pair
	lda <G_K
	sec
	sbc #8
	ldy #$45		; SPR_GEYSER_CAP_T
	jsr b14_oam_pair

@g_store_next:
	stx <_spr_idx
@g_next:
	inc <G_IDX
	lda <G_IDX
	cmp #12			; MAX_ADV_HAZARDS_ALL
	bcs @g_done
	jmp @g_loop
@g_done:
	rts

; void adv_draw_hud_b1(void);
; BANK14: fast OAM emitter for tall-stage sprite HUD (3 hearts, 3 ammo, 2 stage
; digits on y=8, boss hearts on y=17/25, and equipped special arrow text + count).
ADV_HP          = $7C00 + 12
ADV_STAGE       = $7C00 + 14
ADV_BOSS_LOCK   = $7C00 + 16
ADV_BOSS_ACTIVE = $7C00 + 17
ADV_BOSS_TYPE   = $7C00 + 18
ADV_BOSS_HP     = $7C00 + 19
ADV_BOSS_MAX_HP = $7C00 + 20

hud_arr_r4:       .byte 179, 179, 179, 182, 182
hud_arr_lbl:      .byte $8C, $92, $98, $80, $86
hud_arr_ico:      .byte $37, $3B, $3E, $3F, $40
hud_arr_ico_trav: .byte $CC, $D3, $D7, $DB, $1B
hud_arr_pal:      .byte 0, 3, 1, 3, 2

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

	; Stage number (adv.stage + 1) as two gold digits at x=232,240 y=8 (8 sprites/line on y=8)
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
	lda #8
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
	beq @hud_arr
	lda ADV_BOSS_ACTIVE
	beq @hud_arr
	lda ADV_BOSS_HP
	beq @hud_arr
	lda ADV_BOSS_MAX_HP
	cmp #12
	bcc @bm_ok
	lda #12
@bm_ok:
	beq @hud_arr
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

@hud_arr:
	; Equipped special arrow text + remaining count (1..10)
	lda _p_arrtype
	beq @hud_bail
	cmp #6
	bcs @hud_bail
	sta <_zp_i          ; kind (1..5)
	lda _p_spec_cnt
	beq @hud_bail
	lda ADV_BOSS_LOCK
	bne @arr_icon_boss
	lda _pup_msg_tmr
	bne @arr_icon_trav
	beq @arr_text
@hud_bail:
	stx <_spr_idx
	rts
@arr_text:

	; Traversal & no pickup popup: 6-tile text label (x=8..48 y=17) + 2 count digits (x=60,68 y=17)
	ldy <_zp_i
	lda hud_arr_r4-1,y
	ldy #4
	sty $8000
	sta $8001
	ldy <_zp_i
	lda hud_arr_lbl-1,y
	sta <_zp_st
	lda hud_arr_pal-1,y
	sta <_zp_sa
	lda #8
	sta <_zp_sx
	ldy #6
@arr_lbl_lp:
	lda #17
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
	bne @arr_lbl_lp
	lda #17
	sta <_zp_sy
	lda #60
	sta <_zp_sx
	jmp @arr_digits

@arr_icon_boss:
	lda #25             ; y=25 keeps clear of 8 boss hearts on y=17
	sta <_zp_sy
	ldy <_zp_i
	lda hud_arr_ico-1,y
	jmp @arr_icon_emit
@arr_icon_trav:
	lda #17
	sta <_zp_sy
	ldy <_zp_i
	lda hud_arr_ico_trav-1,y
@arr_icon_emit:
	sta OAM_BUF+1,x
	lda <_zp_sy
	sta OAM_BUF+0,x
	lda hud_arr_pal-1,y
	sta OAM_BUF+2,x
	lda #8
	sta OAM_BUF+3,x
	inx
	inx
	inx
	inx
	; Tamamo (boss_type=3) overwrites $E0..$EF with whip tiles; skip digits during her fight
	lda ADV_BOSS_LOCK
	beq @arr_ico_dig
	lda ADV_BOSS_TYPE
	cmp #3
	beq @hud_done
@arr_ico_dig:
	lda #18
	sta <_zp_sx

@arr_digits:
	lda _p_spec_cnt
	ldy #$E0            ; SPR_DIGIT_BASE ('0')
	cmp #10
	bcc @ad_lt10
	sec
	sbc #10
	iny                 ; '1'
@ad_lt10:
	clc
	adc #$E0
	sta <_zp_st
	lda <_zp_sy
	sta OAM_BUF+0,x
	sta OAM_BUF+4,x
	tya
	sta OAM_BUF+1,x
	lda <_zp_st
	sta OAM_BUF+5,x
	lda #3
	sta OAM_BUF+2,x
	sta OAM_BUF+6,x
	lda <_zp_sx
	sta OAM_BUF+3,x
	clc
	adc #8
	sta OAM_BUF+7,x
	txa
	clc
	adc #8
	tax

@hud_done:
	stx <_spr_idx
	rts

; ============================================================================
; BANK14: Pure 6502 ASM Iron Oni miniboss stepper (~150 cycles vs ~2650 in C!)
; unsigned char __fastcall__ fast_step_oni_b14(unsigned char start_slot);
; Returns A = event mask (0=done, 1=slam, 2=smash, 4=jump_sfx, 8=hurt) and _zp_i = slot.
; ============================================================================
b14_oni_step_x:
	lda <TEMP+8
	bpl @osx_r
	; vx < 0: if en_x >= en_minx + 2, en_x -= 2, else en_x = en_minx
	lda ADV_EN_MINX,x
	clc
	adc #2
	sta <TEMP+0
	lda ADV_EN_MINX+1,x
	adc #0
	sta <TEMP+1
	lda ADV_EN_X,x
	cmp <TEMP+0
	lda ADV_EN_X+1,x
	sbc <TEMP+1
	bcc @osx_clmp_l
	lda ADV_EN_X,x
	sec
	sbc #2
	sta ADV_EN_X,x
	bcs @osx_ret
	dec ADV_EN_X+1,x
@osx_ret:
	rts
@osx_clmp_l:
	lda ADV_EN_MINX,x
	sta ADV_EN_X,x
	lda ADV_EN_MINX+1,x
	sta ADV_EN_X+1,x
	rts
@osx_r:
	; vx >= 0: if en_x + 2 <= en_maxx (i.e. !(en_maxx < en_x + 2)), en_x += 2, else en_x = en_maxx
	lda ADV_EN_X,x
	clc
	adc #2
	sta <TEMP+0
	lda ADV_EN_X+1,x
	adc #0
	sta <TEMP+1
	lda ADV_EN_MAXX,x
	cmp <TEMP+0
	lda ADV_EN_MAXX+1,x
	sbc <TEMP+1
	bcc @osx_clmp_r
	lda <TEMP+0
	sta ADV_EN_X,x
	lda <TEMP+1
	sta ADV_EN_X+1,x
	rts
@osx_clmp_r:
	lda ADV_EN_MAXX,x
	sta ADV_EN_X,x
	lda ADV_EN_MAXX+1,x
	sta ADV_EN_X+1,x
	rts

_fast_step_oni_b14:
	tay
@oni_lp:
	cpy #10
	bcc @oni_chk_t
	lda #0
	ldx #0
	rts
@oni_chk_t:
	lda ADV_EN_TYPE,y
	cmp #7			; EN_ONI
	bne @oni_jnx
	tya
	asl a
	tax
	; (en_x + 32 - cam_x) < 312 ($0138)
	lda ADV_EN_X,x
	clc
	adc #32
	sec
	sbc ADV_CAM_X
	sta <TEMP+0
	lda ADV_EN_X+1,x
	adc #0
	sbc ADV_CAM_X+1
	cmp #2
	bcs @oni_jnx
	cmp #1
	bne @oni_ycull
	lda <TEMP+0
	cmp #$38
	bcs @oni_jnx
@oni_ycull:
	lda ADV_ROWS
	cmp #27
	bcc @oni_in
	; (en_y + 32 - cam_y) < 288 ($0120)
	lda ADV_EN_Y,x
	clc
	adc #32
	sec
	sbc ADV_CAM_Y
	sta <TEMP+0
	lda ADV_EN_Y+1,x
	adc #0
	sbc ADV_CAM_Y+1
	cmp #2
	bcs @oni_jnx
	cmp #1
	bne @oni_in
	lda <TEMP+0
	cmp #$20
	bcc @oni_in
@oni_jnx:
	jmp @oni_next
@oni_in:
	lda #0
	sta <TEMP+7		; ev = 0
	lda ADV_EN_TMR,y
	cmp #3
	bcc @oni_tz
	sec
	sbc #2
	bcs @oni_ts
@oni_tz:
	lda #0
@oni_ts:
	sta ADV_EN_TMR,y
	lda ADV_EN_VX,y
	sta <TEMP+8		; vx
	lda ADV_EN_VY,y
	sta <TEMP+9		; vy
	bpl @oni_pos_vy
	; Mid-air Jump-Slam: en_y += (vy + 8)
	clc
	adc #8
	sta <TEMP+0
	lda #0
	bit <TEMP+0
	bpl @oni_dyp
	lda #$FF
@oni_dyp:
	sta <TEMP+1
	lda ADV_EN_Y,x
	clc
	adc <TEMP+0
	sta ADV_EN_Y,x
	lda ADV_EN_Y+1,x
	adc <TEMP+1
	sta ADV_EN_Y+1,x
	jsr b14_oni_step_x
	inc <TEMP+9
	lda <TEMP+9
	bne @oni_sv_vy
	lda #68
	sta ADV_EN_VY,y
	lda #1
	sta <TEMP+7
	jmp @oni_hurt_chk
@oni_sv_vy:
	sta ADV_EN_VY,y
	jmp @oni_hurt_chk

@oni_pos_vy:
	cmp #57
	bcc @oni_chk41
	beq @oni_57
	sec
	sbc #1
	bne @oni_sv_vy
@oni_57:
	lda #28
	bne @oni_sv_vy

@oni_chk41:
	cmp #41
	bcc @oni_walk
	beq @oni_41
	sec
	sbc #1
	bne @oni_sv_vy
@oni_41:
	lda #68
	sta ADV_EN_VY,y
	lda #2
	sta <TEMP+7
	jmp @oni_hurt_chk

@oni_walk:
	lda <TEMP+8
	cmp #2
	beq @oni_sa2
	cmp #$FE
	beq @oni_sa2
	lda #1
	bne @oni_saok
@oni_sa2:
	lda #2
@oni_saok:
	sta <TEMP+6		; sa (1 or 2)
	; (ADV_PX + 6) < (en_x + 16) <=> ADV_PX < en_x + 10
	lda ADV_EN_X,x
	clc
	adc #10
	sta <TEMP+0
	lda ADV_EN_X+1,x
	adc #0
	sta <TEMP+1
	lda ADV_PX
	cmp <TEMP+0
	lda ADV_PX+1
	sbc <TEMP+1
	bcs @oni_vxp
	lda #0
	sec
	sbc <TEMP+6
	jmp @oni_vxs
@oni_vxp:
	lda <TEMP+6
@oni_vxs:
	sta <TEMP+8
	sta ADV_EN_VX,y
	; !ABS_DIFF16_LT(px+6, en_x+16, 40) <=> (px + 29 - en_x) >= 79
	lda ADV_PX
	clc
	adc #29
	sec
	sbc ADV_EN_X,x
	sta <TEMP+0
	lda ADV_PX+1
	adc #0
	sbc ADV_EN_X+1,x
	bne @oni_do_mv
	lda <TEMP+0
	cmp #79
	bcc @oni_after_mv
@oni_do_mv:
	jsr b14_oni_step_x
@oni_after_mv:
	lda <TEMP+9
	cmp #2
	bcc @oni_try_atk
	sec
	sbc #1
	sta ADV_EN_VY,y
	jmp @oni_hurt_chk
@oni_try_atk:
	; ABS_DIFF16_LT(px+6, en_x+16, 176) <=> (px + 165 - en_x) < $015F
	lda ADV_PX
	clc
	adc #165
	sec
	sbc ADV_EN_X,x
	sta <TEMP+0
	lda ADV_PX+1
	adc #0
	sbc ADV_EN_X+1,x
	cmp #2
	bcs @oni_idle16
	cmp #1
	bne @oni_ay_chk
	lda <TEMP+0
	cmp #$5F
	bcs @oni_idle16
@oni_ay_chk:
	; ABS_DIFF16_LT(py+8, en_y+16, 80) <=> (py + 71 - en_y) < $009F
	lda ADV_PY
	clc
	adc #71
	sec
	sbc ADV_EN_Y,x
	sta <TEMP+0
	lda ADV_PY+1
	adc #0
	sbc ADV_EN_Y+1,x
	bne @oni_idle16
	lda <TEMP+0
	cmp #$9F
	bcs @oni_idle16
	lda <TEMP+6
	cmp #1
	bne @oni_jump_start
	lda #2
	bit <TEMP+8
	bpl @oni_c_vx
	lda #$FE
@oni_c_vx:
	sta ADV_EN_VX,y
	lda #52
	sta ADV_EN_VY,y
	jmp @oni_hurt_chk
@oni_jump_start:
	lda #1
	bit <TEMP+8
	bpl @oni_j_vx
	lda #$FF
@oni_j_vx:
	sta ADV_EN_VX,y
	lda #$F1		; -15
	sta ADV_EN_VY,y
	lda #4
	sta <TEMP+7
	jmp @oni_hurt_chk
@oni_idle16:
	lda #16
	sta ADV_EN_VY,y

@oni_hurt_chk:
	lda _p_alive
	beq @oni_ev_out
	; (ADV_PX + 7 - en_x) < 35 && (ADV_PY + 12 - en_y) < 44
	lda ADV_PX
	clc
	adc #7
	sec
	sbc ADV_EN_X,x
	sta <TEMP+0
	lda ADV_PX+1
	adc #0
	sbc ADV_EN_X+1,x
	bne @oni_ev_out
	lda <TEMP+0
	cmp #35
	bcs @oni_ev_out
	lda ADV_PY
	clc
	adc #12
	sec
	sbc ADV_EN_Y,x
	sta <TEMP+0
	lda ADV_PY+1
	adc #0
	sbc ADV_EN_Y+1,x
	bne @oni_ev_out
	lda <TEMP+0
	cmp #44
	bcs @oni_ev_out
	lda <TEMP+7
	ora #8
	sta <TEMP+7
@oni_ev_out:
	lda <TEMP+7
	beq @oni_next
	sty <_zp_i
	ldx #0
	rts
@oni_next:
	iny
	jmp @oni_lp

; ============================================================================
; BANK9: Fast Adventure 8x16 pickups OAM emitter (top at sy-8, bottom at sy)
; ============================================================================
.segment "BANK9"
b9_astr: .byte "NORMALBOMB  BOLT  PRISM DRILL BRAMB "
b9_aoff: .byte 0, 6, 12, 18, 24, 30
b9_alen: .byte 6, 4, 4, 5, 5, 5

; Emit 3 threshold tiles (A = value, Y = full tile, TEMP+5 = empty tile) at _vram_buf,x
b9_hud_3tiles:
	sta <TEMP+6
	lda #0
	sta <TEMP+7
@h3_lp:
	lda <TEMP+7
	cmp <TEMP+6
	bcc @h3_f
	lda <TEMP+5
	bcs @h3_w
@h3_f:
	tya
@h3_w:
	sta _vram_buf,x
	inx
	inc <TEMP+7
	lda <TEMP+7
	cmp #3
	bcc @h3_lp
	rts

; Emit arrow HUD text (A = width 8/12, X = vpos in/out)
b9_hud_arr_txt:
	sta <TEMP+1             ; width
	lda _p_arrtype
	cmp #6
	bcc @hat_k
	lda #0
@hat_k:
	sta <TEMP+2             ; kind
	; held = count of non-empty special slots 0..2
	lda #0
	sta <TEMP+3
	ldy #2
@hat_hlp:
	lda _adv_arr_type,y
	beq @hat_hnx
	lda _adv_arr_cnt,y
	beq @hat_hnx
	inc <TEMP+3
@hat_hnx:
	dey
	bpl @hat_hlp
	; Copy label bytes
	ldy <TEMP+2
	lda b9_alen,y
	sta <TEMP+4             ; col = n
	sta <TEMP+5             ; copy countdown
	lda b9_aoff,y
	tay
@hat_clp:
	lda b9_astr,y
	sta _vram_buf,x
	inx
	iny
	dec <TEMP+5
	bne @hat_clp
	; If kind != ARR_NORMAL, append ":NN"
	lda <TEMP+2
	beq @hat_slot
	lda #':'
	sta _vram_buf,x
	inx
	lda _p_spec_cnt
	cmp #10
	bcc @hat_lt10
	sec
	sbc #10
	pha
	lda #'1'
	sta _vram_buf,x
	inx
	pla
	clc
	adc #'0'
	sta _vram_buf,x
	inx
	bne @hat_c3
@hat_lt10:
	clc
	adc #'0'
	pha
	lda #'0'
	sta _vram_buf,x
	inx
	pla
	sta _vram_buf,x
	inx
@hat_c3:
	lda <TEMP+4
	clc
	adc #3
	sta <TEMP+4
@hat_slot:
	lda <TEMP+1
	cmp #12
	bne @hat_pad
	lda <TEMP+3
	beq @hat_pad
@hat_sp9:
	lda <TEMP+4
	cmp #9
	bcs @hat_wrsl
	lda #' '
	sta _vram_buf,x
	inx
	inc <TEMP+4
	bne @hat_sp9
@hat_wrsl:
	lda _adv_arr_sel
	clc
	adc #'1'
	sta _vram_buf,x
	lda #'-'
	sta _vram_buf+1,x
	lda <TEMP+3
	clc
	adc #'1'
	sta _vram_buf+2,x
	inx
	inx
	inx
	lda #12
	sta <TEMP+4
@hat_pad:
	lda <TEMP+4
	cmp <TEMP+1
	bcs @hat_ret
	lda #' '
	sta _vram_buf,x
	inx
	inc <TEMP+4
	bne @hat_pad
@hat_ret:
	rts

; ============================================================================
; BANK9: Fast Adventure flat HUD text renderer (~260 cycles vs ~1800 in C)
;   In/Out: zp_tmp = vpos in _vram_buf
; ============================================================================
_fast_adv_hud_b9:
	lda #$60                ; flat HUD: $2000 | NT_UPD_HORZ
	ldy ADV_ROWS
	cpy #27
	bcc @fh_ntok
	lda #$68                ; tall HUD: $2800 | NT_UPD_HORZ (Nametable C!)
@fh_ntok:
	sta <TEMP+8
@fh_go:
	ldx <_zp_tmp
	lda _adv_custom_chr
	and #2
	sta <TEMP+0             ; dark (0 or 2)
	lda <TEMP+8
	sta _vram_buf,x
	lda <TEMP+0
	bne @fh_d1
	lda #$22
	ldy #7                  ; 1 + ADV_MAX_HP + MAX_AMMO
	bne @fh_h1
@fh_d1:
	lda #$26
	ldy #3                  ; ADV_MAX_HP
@fh_h1:
	sta _vram_buf+1,x
	tya
	sta _vram_buf+2,x
	inx
	inx
	inx
	; 3 hearts
	lda #$0A                ; TILE_HEART_NONE
	sta <TEMP+5
	ldy #$09                ; TILE_HEART_FULL
	lda ADV_HP
	jsr b9_hud_3tiles
	lda <TEMP+0
	beq @fh_light
	; Dark custom-CHR HUD: row 2 ammo + space + 12-char arrow text
	lda <TEMP+8
	sta _vram_buf,x
	lda #$48
	sta _vram_buf+1,x
	lda #16                 ; MAX_AMMO + 1 + 12
	sta _vram_buf+2,x
	inx
	inx
	inx
	lda #$05                ; TILE_AMMO_NONE
	sta <TEMP+5
	ldy #$04                ; TILE_AMMO_FULL
	lda _p_ammo
	jsr b9_hud_3tiles
	lda #' '
	sta _vram_buf,x
	inx
	lda #12
	jsr b9_hud_arr_txt
	jmp @fh_boss
@fh_light:
	lda #0                  ; TILE_EMPTY
	sta _vram_buf,x
	inx
	lda #$05                ; TILE_AMMO_NONE
	sta <TEMP+5
	ldy #$04                ; TILE_AMMO_FULL
	lda _p_ammo
	jsr b9_hud_3tiles
	lda <TEMP+8
	sta _vram_buf,x
	lda ADV_BOSS_LOCK
	beq @fh_lnb
	lda #$2A
	sta _vram_buf+1,x
	lda #8
	sta _vram_buf+2,x
	inx
	inx
	inx
	lda #8
	bne @fh_ltx
@fh_lnb:
	lda #$32
	sta _vram_buf+1,x
	lda #12
	sta _vram_buf+2,x
	inx
	inx
	inx
	lda #12
@fh_ltx:
	jsr b9_hud_arr_txt
@fh_boss:
	lda ADV_BOSS_LOCK
	beq @fh_done
	lda <TEMP+8
	sta _vram_buf,x
	lda <TEMP+0
	bne @fh_bd
	lda #$34
	bne @fh_ba
@fh_bd:
	lda #$36
@fh_ba:
	sta _vram_buf+1,x
	lda ADV_BOSS_HP
	sta <TEMP+2             ; displayed boss hp pips
	lda ADV_BOSS_MAX_HP
	cmp #9
	bcc @fh_braw
	clc
	adc #1
	lsr a
	sta <TEMP+1             ; >8 HP -> halve pips (5..7) so row 1 cols 24..31 never wrap
	lda <TEMP+2
	beq @fh_bgo
	clc
	adc #1
	lsr a
	sta <TEMP+2
	jmp @fh_bgo
@fh_braw:
	sta <TEMP+1
@fh_bgo:
	lda <TEMP+1
	clc
	adc #2
	sta _vram_buf+2,x
	lda #'B'
	sta _vram_buf+3,x
	lda #':'
	sta _vram_buf+4,x
	txa
	clc
	adc #5
	tax
	ldy #0
@fh_blp:
	cpy <TEMP+1
	bcs @fh_done
	cpy <TEMP+2
	bcc @fh_bf
	lda #$0A
	bcs @fh_bw
@fh_bf:
	lda #$09
@fh_bw:
	sta _vram_buf,x
	inx
	iny
	bne @fh_blp
@fh_done:
	stx <_zp_tmp
	rts

_adv_pup_top_b9:
	.byte $00, $18, $1A, $CC, $D3, $D7, $DB, $1B, $41, $3B
_adv_pup_bot_b9:
	.byte $00, $19, $37, $C9, $C9, $C9, $C9, $C9, $19, $3F
_adv_pup_pals_b9:
	.byte $00, $01, $00, $00, $03, $01, $03, $02, $01, $00

_fast_adv_pup_oam_b9:
	lda _frame_cnt
	and #$08
	beq @ap_bob0
	lda #1
@ap_bob0:
	sta <TEMP+0		; d_d (0 or 1; also toggles Bomb fuse $CC/$CD)
	ldy #0
@ap_lp:
	lda ADV_AP_TYPE,y
	beq @ap_jnx
	cmp #10
	bcc @ap_has
@ap_jnx:
	jmp @ap_next
@ap_has:
	sta <TEMP+1		; pt (1..9)
	tya
	asl a
	tax			; x = i * 2
	lda ADV_AP_X,x
	sec
	sbc ADV_CAM_X
	sta <TEMP+2		; dx_lo
	lda ADV_AP_X+1,x
	sbc ADV_CAM_X+1
	bne @ap_jnx
	lda <TEMP+2
	cmp #248
	bcs @ap_jnx
	lda ADV_ROWS
	cmp #27
	bcc @ap_flaty
	lda ADV_AP_Y,x
	sec
	sbc ADV_CAM_Y
	sta <TEMP+3
	lda ADV_AP_Y+1,x
	sbc ADV_CAM_Y+1
	bne @ap_jnx
	lda <TEMP+3
	cmp #224
	bcs @ap_jnx
	jmp @ap_yok
@ap_flaty:
	lda ADV_AP_Y,x
@ap_yok:
	sec
	sbc <TEMP+0		; sy_bot = y - d_d
	sta <TEMP+3
	ldx <_spr_idx
	cpx #248
	bcs @ap_ret
	sty <TEMP+4
	ldy <TEMP+1		; Y = pt (1..9)
	; Bottom 8x8 sprite at (dx_lo, sy_bot)
	lda <TEMP+3
	sta OAM_BUF+0,x
	lda _adv_pup_bot_b9,y
	sta OAM_BUF+1,x
	lda _adv_pup_pals_b9,y
	sta OAM_BUF+2,x
	lda <TEMP+2
	sta OAM_BUF+3,x
	inx
	inx
	inx
	inx
	; Top 8x8 sprite at (dx_lo, sy_bot - 8) when sy_bot >= 8
	lda <TEMP+3
	cmp #8
	bcc @ap_notop
	sec
	sbc #8
	sta OAM_BUF+0,x
	lda _adv_pup_top_b9,y
	cpy #3			; PUP_BOMB sizzling fuse flicker ($CC/$CD)
	bne @ap_tstore
	ora <TEMP+0
@ap_tstore:
	sta OAM_BUF+1,x
	lda _adv_pup_pals_b9,y
	sta OAM_BUF+2,x
	lda <TEMP+2
	sta OAM_BUF+3,x
	inx
	inx
	inx
	inx
@ap_notop:
	ldy <TEMP+4
	stx <_spr_idx
@ap_next:
	iny
	cpy #6
	bcs @ap_ret
	jmp @ap_lp
@ap_ret:
	rts

; Fast 6502 ASM 32x32 Blue Ice Oni Miniboss (EN_ONI = 7) OAM emitter in BANK9 (~360 cyc/Oni vs ~8000 in C).
; Pose 0 = Walk 1 / Club Raised (0x60..0x6E, blank $FF); Pose 1 = Walk 2 / Club Slam (0x6F, 0xE0..0xEA, 0xC0..0xC2).
oni_lut_asm_b9:
	.byte $60,$61,$62,$63,$64,$65,$66,$67,$68,$69,$6A,$6B,$FF,$6C,$6D,$6E
	.byte $6F,$E0,$E1,$FF,$E2,$E3,$E4,$E5,$E6,$E7,$E8,$E9,$EA,$C0,$C1,$C2

_fast_adv_oni_oam_b9:
	ldy #0
@oni_lp:
	lda ADV_EN_TYPE,y
	cmp #7
	beq @oni_found
	cmp #6
	bne @oni_chk_sp
	jmp @oni_skel
@oni_chk_sp:
	cmp #8
	bne @oni_jnx
	jmp @oni_spider
@oni_jnx:
	jmp @oni_next
@oni_found:
	sty <TEMP+0		; enemy slot k (0..9)
	tya
	asl a
	tax			; word offset k*2
	; dx = en_x[k] + 32 - cam_x (valid if 0..287)
	lda ADV_EN_X,x
	clc
	adc #32
	sta <TEMP+1
	lda ADV_EN_X+1,x
	adc #0
	sta <TEMP+2
	lda <TEMP+1
	sec
	sbc ADV_CAM_X
	sta <TEMP+1
	lda <TEMP+2
	sbc ADV_CAM_X+1
	sta <TEMP+2
	beq @oni_xok
	cmp #1
	bne @oni_jnx
	lda <TEMP+1
	cmp #32
	bcs @oni_jnx
@oni_xok:
	; dy = en_y[k] + 32 - cam_y (valid if 0..271)
	lda ADV_EN_Y,x
	clc
	adc #32
	sta <TEMP+3
	lda ADV_EN_Y+1,x
	adc #0
	sta <TEMP+4
	lda <TEMP+3
	sec
	sbc ADV_CAM_Y
	sta <TEMP+3
	lda <TEMP+4
	sbc ADV_CAM_Y+1
	sta <TEMP+4
	beq @oni_yok
	cmp #1
	bne @oni_jnx
	lda <TEMP+3
	cmp #16
	bcs @oni_jnx
@oni_yok:
	; attr = pal (3 if hit-flash & frame_cnt&2 else 1) | ($40 if en_vx < 0)
	lda #1
	ldx ADV_EN_TMR,y
	beq @oni_nofl
	lda _frame_cnt
	and #2
	beq @oni_p1
	lda #3
	.byte $2c
@oni_p1:
	lda #1
@oni_nofl:
	ldx ADV_EN_VX,y
	bpl @oni_nof
	ora #$40
@oni_nof:
	sta <TEMP+5		; attr (bit 6 = H-flip)
	; Pose select from en_vy state:
	;   41..56 = Club Windup (Pose 0: club raised high)
	;   57..74 or <0 = Club Slam / Jump-Slam (Pose 1: club swung forward)
	;   else = Stalking walk cycle (frame_cnt & 8)
	lda ADV_EN_VY,y
	bmi @oni_pose1
	cmp #41
	bcc @oni_walk
	cmp #57
	bcc @oni_pose0
@oni_pose1:
	lda #16
	bne @oni_pstore
@oni_walk:
	lda _frame_cnt
	and #$08
	asl a			; 0 or 16
	jmp @oni_pstore
@oni_pose0:
	lda #0
@oni_pstore:
	sta <TEMP+8		; lut index (0 or 16)
	lda #0
	sta <TEMP+7		; row_px (0, 8, 16, 24)
	ldx <_spr_idx
@oni_row:
	; ty = dy + row_px; visible iff 55 <= ty < 264 (screen Y 23..231, clips behind HUD)
	lda <TEMP+3
	clc
	adc <TEMP+7
	sta <_zp_sy
	lda <TEMP+4
	adc #0
	bne @oni_ty_hi
	lda <_zp_sy
	cmp #55
	bcc @oni_row_skip
	bcs @oni_ty_ok
@oni_ty_hi:
	cmp #1
	bne @oni_row_skip
	lda <_zp_sy
	cmp #8
	bcs @oni_row_skip
@oni_ty_ok:
	lda <_zp_sy
	sec
	sbc #32
	sta <_zp_sy
	lda #0
	sta <TEMP+9		; col (0..3)
@oni_col:
	ldy <TEMP+8
	lda oni_lut_asm_b9,y
	inc <TEMP+8
	cmp #$FF
	beq @oni_col_nx
	cpx #248
	bcs @oni_done_spr
	sta <_zp_st
	; col_off = (flip ? (3 - col) : col) << 3
	bit <TEMP+5
	bvc @oni_c_nf
	lda #3
	sec
	sbc <TEMP+9
	jmp @oni_c_sh
@oni_c_nf:
	lda <TEMP+9
@oni_c_sh:
	asl a
	asl a
	asl a
	; tx = dx + col_off; visible iff 32 <= tx < 280 (screen X 0..247)
	clc
	adc <TEMP+1
	sta <_zp_sx
	lda <TEMP+2
	adc #0
	bne @oni_tx_hi
	lda <_zp_sx
	cmp #32
	bcc @oni_col_nx
	bcs @oni_tx_ok
@oni_tx_hi:
	cmp #1
	bne @oni_col_nx
	lda <_zp_sx
	cmp #24
	bcs @oni_col_nx
@oni_tx_ok:
	lda <_zp_sx
	sec
	sbc #32
	sta OAM_BUF+3,x
	lda <_zp_sy
	sta OAM_BUF+0,x
	lda <_zp_st
	sta OAM_BUF+1,x
	lda <TEMP+5
	sta OAM_BUF+2,x
	inx
	inx
	inx
	inx
@oni_col_nx:
	inc <TEMP+9
	lda <TEMP+9
	cmp #4
	bcc @oni_col
	bcs @oni_row_nx
@oni_row_skip:
	lda <TEMP+8
	clc
	adc #4
	sta <TEMP+8
@oni_row_nx:
	lda <TEMP+7
	clc
	adc #8
	sta <TEMP+7
	cmp #32
	bcs @oni_done_spr
	jmp @oni_row
@oni_done_spr:
	stx <_spr_idx
	ldy <TEMP+0
@oni_next:
	iny
	cpy #10
	bcs @oni_ret
	jmp @oni_lp
@oni_ret:
	rts
@oni_skel:
	; EN_SKEL (6): R3 Bank 216 ($60/$64/$68/$6C) on Hell stages 6..8,
	;              R5 Bank 251 ($E0/$E4/$C0/$C4) on Ice/other stages (coexists with Wanyudo!)
	sty <TEMP+0
	tya
	asl a
	tax
	lda ADV_EN_X,x
	sec
	sbc ADV_CAM_X
	sta <TEMP+2
	lda ADV_EN_X+1,x
	sbc ADV_CAM_X+1
	bne @sk_jnx0
	lda <TEMP+2
	cmp #248
	bcs @sk_jnx0
	lda ADV_ROWS
	cmp #27
	bcc @sk_flaty
	lda ADV_EN_Y,x
	sec
	sbc ADV_CAM_Y
	sta <TEMP+3
	lda ADV_EN_Y+1,x
	sbc ADV_CAM_Y+1
	bne @sk_jnx0
	lda <TEMP+3
	cmp #224
	bcs @sk_jnx0
	bcc @sk_yok
@sk_jnx0:
	ldy <TEMP+0
	jmp @oni_next
@sk_flaty:
	lda ADV_EN_Y,x
	sta <TEMP+3
@sk_yok:
	lda <TEMP+2
	sec
	sbc #4
	cmp #240
	bcs @sk_jnx0
	sta <_zp_sx
	lda <_spr_idx
	cmp #240
	bcs @sk_jnx0
	lda <TEMP+3
	sec
	sbc #8
	sta <_zp_sy
	; Check if Hell stage (6..8 -> R3 $60..$6C) vs non-Hell (R5 bank 251 $E0/$E4/$C0/$C4)
	lda ADV_STAGE
	cmp #6
	bcc @sk_r5
	cmp #9
	bcs @sk_r5
	lda ADV_EN_TMR,y
	cmp #36
	bcc @sk_h_atk
	cmp #54
	bcc @sk_h_grd
	lda _frame_cnt
	and #$08
	lsr a
	ora #$60
	bne @sk_st
@sk_h_grd:
	lda #$68
	bne @sk_st
@sk_h_atk:
	lda #$6C
	bne @sk_st
@sk_r5:
	lda ADV_EN_TMR,y
	cmp #36
	bcc @sk_r5_atk
	cmp #54
	bcc @sk_r5_grd
	lda _frame_cnt
	and #$08
	lsr a
	ora #$E0
	bne @sk_st
@sk_r5_grd:
	lda #$F4
	bne @sk_st
@sk_r5_atk:
	lda #$E8
@sk_st:
	sta <_zp_st
	lda ADV_EN_VX,y
	bmi @sk_fl
	lda #$43
	.byte $2c
@sk_fl:
	lda #$03
	sta <_zp_sa
	jsr _fast_archer_oam
	ldy <TEMP+0
	jmp @oni_next

@oni_spider:
	; EN_SPIDER (8): R5_ADV_SPIDER (217) Pal 0
	;   st=1/2 (WALL_L/WALL_R): $F4..$F7 (H-flip for WALL_R, V-flip when vy > 0)
	;   st=4/5 (AIR/SPIT):      $E8, $E9, $EA, $F8 (H-flip when vx > 0)
	;   st=0/3 (FLOOR):         $E0..$E3 / $E4..$E7 alternating (H-flip when vx > 0)
	sty <TEMP+0
	tya
	asl a
	tax
	lda ADV_EN_X,x
	sec
	sbc ADV_CAM_X
	sta <TEMP+2
	lda ADV_EN_X+1,x
	sbc ADV_CAM_X+1
	bne @sp_jnx
	lda <TEMP+2
	cmp #248
	bcs @sp_jnx
	lda ADV_ROWS
	cmp #27
	bcc @sp_flaty
	lda ADV_EN_Y,x
	sec
	sbc ADV_CAM_Y
	sta <TEMP+3
	lda ADV_EN_Y+1,x
	sbc ADV_CAM_Y+1
	bne @sp_jnx
	lda <TEMP+3
	cmp #224
	bcs @sp_jnx
	bcc @sp_yok
@sp_jnx:
	ldy <TEMP+0
	jmp @oni_next
@sp_flaty:
	lda ADV_EN_Y,x
	sta <TEMP+3
@sp_yok:
	lda <TEMP+2
	sec
	sbc #4
	cmp #240
	bcs @sp_jnx
	sta <_zp_sx
	lda <_spr_idx
	cmp #240
	bcs @sp_jnx
	lda <TEMP+3
	sec
	sbc #8
	sta <_zp_sy
	lda ADV_EN_MINX,x	; st (0..5)
	cmp #1
	beq @sp_wl
	cmp #2
	beq @sp_wr
	cmp #4
	beq @sp_air
	cmp #5
	bne @sp_flr
	lda ADV_EN_MAXX,x	; prev_st during SPIT_WINDUP
	cmp #1
	beq @sp_wl_f
	cmp #2
	beq @sp_wr_f
	bne @sp_air_f
@sp_flr:
	; FLOOR (0/3): walk1 ($E0) / walk2 ($E4), H-flip if vx > 0
	lda _frame_cnt
	and #$08
	lsr a
	ora #$E0
	sta <_zp_st
	lda ADV_EN_VX,y
	bmi @sp_flp0
	lda #$40
	.byte $2c
@sp_flp0:
	lda #$00
	sta <_zp_sa
	jsr _fast_archer_oam
	ldy <TEMP+0
	jmp @oni_next
@sp_wl_f:
	lda _frame_cnt
	and #$04
	beq @sp_wl
	lda #$03		; Pal 3 telegraph flash on LEFT wall
	bne @sp_wsa
@sp_wr_f:
	lda _frame_cnt
	and #$04
	beq @sp_wr
	lda #$43		; Pal 3 telegraph flash on RIGHT wall
	bne @sp_wsa
@sp_wl:
	lda #$00		; Pal 0, feet on LEFT wall
	.byte $2c
@sp_wr:
	lda #$40		; Pal 0, H-flip for RIGHT wall
@sp_wsa:
	sta <_zp_sa
	lda ADV_EN_VY,y
	bmi @sp_wnv
	lda <_zp_sa
	ora #$80		; V-flip when crawling down
	sta <_zp_sa
@sp_wnv:
	lda #$F4
	sta <TEMP+4
	lda #$F5
	sta <TEMP+5
	lda #$F6
	sta <TEMP+6
	lda #$F7
	sta <TEMP+7
	jmp @sp_emit4
@sp_air_f:
	lda _frame_cnt
	and #$04
	beq @sp_air
	lda #$03
	.byte $2c
@sp_air:
	lda #$00
	ldx ADV_EN_VX,y
	bmi @sp_asa
	ora #$40
@sp_asa:
	sta <_zp_sa
	lda #$E8
	sta <TEMP+4
	lda #$E9
	sta <TEMP+5
	lda #$EA
	sta <TEMP+6
	lda #$F8
	sta <TEMP+7
@sp_emit4:
	; Emit 16x16 sprite with arbitrary tiles TEMP+4..7 and H ($40) + V ($80) flip!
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
	; Swap left/right columns if H-flip ($40)
	and #$40
	beq @sp_nh
	lda <TEMP+4
	ldy <TEMP+5
	sta <TEMP+5
	sty <TEMP+4
	lda <TEMP+6
	ldy <TEMP+7
	sta <TEMP+7
	sty <TEMP+6
@sp_nh:
	; Swap top/bottom rows if V-flip ($80)
	lda <_zp_sa
	and #$80
	beq @sp_nv
	lda <TEMP+4
	ldy <TEMP+6
	sta <TEMP+6
	sty <TEMP+4
	lda <TEMP+5
	ldy <TEMP+7
	sta <TEMP+7
	sty <TEMP+5
@sp_nv:
	lda <TEMP+4
	sta OAM_BUF+1,x
	lda <TEMP+5
	sta OAM_BUF+5,x
	lda <TEMP+6
	sta OAM_BUF+9,x
	lda <TEMP+7
	sta OAM_BUF+13,x
	txa
	clc
	adc #16
	sta <_spr_idx
	ldy <TEMP+0
	jmp @oni_next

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
