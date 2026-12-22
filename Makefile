CC      = cl65
# Flags shared by every object; --create-dep lets each object record its own
# header dependencies ($@ is the object, so the .d sits next to it).
BASE    = -C nes.cfg -t nes -O -I . --create-dep $@.d
# Static locals (cc65 -Cl). Not used for the fixed-bank objects (see below):
# RAM is tight and the unpacker/trampolines only have tiny locals.
CLOCAL  = $(BASE) -Cl
OUT     = build/Bowkai.nes
DIST    = dist/Bowkai.nes
CHR     = assets/tiles.chr

OBJ = src/main.o src/bank_x.o src/screens.o src/arenas.o src/sfx.o src/bot.o src/adventure.o src/adv_load.o src/bank2.o src/firebar.o src/adv_rle.o src/adv_rle_hi_b9.o src/adv_arrows_b9.o src/adv_unpack.o src/adv_decode.o src/adv_tall_b5.o src/adv_actors_b5.o src/adv_zone0_b6.o src/adv_zone0_hi_b6.o src/music_b7.o src/music_b8.o src/music_b9.o src/adv_bg_b10.o src/adv_bosses_b11.o src/adv_stamps_b12.o src/adv_celeste_b13.o src/adv_horizons_b14.o src/adv_stream_b4.o crt0.o

all: $(OUT)

assets: tools/generate_chr.py assets/kenney/tilemap_packed.png assets/gallia_belgica_systems.png assets/hero_sprites.png assets/sengoku_bosses/*.png assets/reference/puff-smoke.png assets/reference/teleportation.png assets/reference/background-*.png assets/reference/special-arrows.png assets/reference/different-heroes.png assets/reference/title-screen.jpeg assets/reference/lightning-bolts.png
	python3 tools/generate_chr.py

arenas: arenas/registry.json arenas/*.json tools/arena_compiler/*.py
	python3 tools/arena_compiler/compile.py

# Same one-recipe pattern as the LUT below: the content header rides along
# with the defs header so parallel make never runs the recipe twice.
src/arenas_defs.h: arenas/registry.json arenas/*.json tools/arena_compiler/*.py
	python3 tools/arena_compiler/compile.py

src/arenas_content.h: src/arenas_defs.h
	@test -f $@ || python3 tools/arena_compiler/compile.py

# One collision-class table for asm + C (crt0, bank_x, adv_tall_b5, adv_load).
# NOTE: not a grouped (&:) target on purpose -- stock macOS make is 3.81 and
# would run the recipe twice. The script writes both files in one run, so the
# .inc rides along with the header (rebuilt together, never half-written).
src/adv_col_lut.h: tools/gen_col_lut.py
	python3 tools/gen_col_lut.py

src/adv_col_lut.inc: src/adv_col_lut.h
	@test -f $@ || python3 tools/gen_col_lut.py

music: tools/compile_music.py music/*.rdaw
	python3 tools/compile_music.py

src/music_defs.h: tools/compile_music.py music/*.rdaw
	python3 tools/compile_music.py

src/music_b7.c src/music_b8.c src/music_b9.c: src/music_defs.h
	@test -f $@ || python3 tools/compile_music.py

# First build has no .d files yet, so spell the generated-header ordering
# explicitly instead of relying on --create-dep side effects.
$(OBJ): | src/adv_col_lut.h src/music_defs.h

# --- Per-object flags -------------------------------------------------------
# Fixed bank (PRG3) on purpose: the bank switch/restore must execute from a
# page that is safe across the switch, and firebar's arm table is read from
# both BANK1 and BANK2 without a bank switch. Neither uses static locals.
src/bank_x.o:           CFLAGS = $(CLOCAL)
src/firebar.o:          CFLAGS = $(BASE)
src/adv_decode.o:       CFLAGS = $(CLOCAL)
src/adv_unpack.o:       CFLAGS = $(BASE) --code-name BANK4 --rodata-name RODATA4

src/main.o:             CFLAGS = $(CLOCAL)
src/screens.o:          CFLAGS = $(CLOCAL) --code-name BANK0 --rodata-name RODATA0
src/sfx.o:              CFLAGS = $(CLOCAL) --code-name BANK0 --rodata-name RODATA0
src/arenas.o:           CFLAGS = $(CLOCAL) --code-name BANK3 --rodata-name RODATA3
src/bot.o:              CFLAGS = $(CLOCAL) --code-name BANK6 --rodata-name RODATA6
src/adventure.o:        CFLAGS = $(CLOCAL) --code-name BANK1 --rodata-name RODATA1 --bss-name ADV_BSS
src/adv_load.o:         CFLAGS = $(BASE) --code-name BANK2 --rodata-name RODATA2 --bss-name ADV_BSS
src/bank2.o:            CFLAGS = $(CLOCAL) --code-name BANK2 --rodata-name RODATA2 --bss-name ADV_BSS
src/adv_rle.o:          CFLAGS = $(CLOCAL) --code-name BANK4 --rodata-name RODATA4
src/adv_rle_hi_b9.o:    CFLAGS = $(BASE) --code-name BANK9 --rodata-name RODATA9
src/adv_arrows_b9.o:    CFLAGS = $(BASE) --code-name BANK9 --rodata-name RODATA9 --bss-name ADV_BSS
src/adv_zone0_b6.o:     CFLAGS = $(BASE) --code-name BANK14 --rodata-name RODATA14
src/adv_zone0_hi_b6.o:  CFLAGS = $(BASE) --code-name BANK6 --rodata-name RODATA6
src/adv_tall_b5.o:      CFLAGS = $(BASE) --code-name BANK5 --rodata-name RODATA5 --bss-name ADV_BSS
src/adv_actors_b5.o:    CFLAGS = $(BASE) --code-name BANK5 --rodata-name RODATA5 --bss-name ADV_BSS
src/music_b7.o:         CFLAGS = $(BASE) --code-name BANK7 --rodata-name RODATA7
src/music_b8.o:         CFLAGS = $(BASE) --code-name BANK8 --rodata-name RODATA8
src/music_b9.o:         CFLAGS = $(BASE) --code-name BANK9 --rodata-name RODATA9
src/adv_bg_b10.o:       CFLAGS = $(BASE) --code-name BANK10 --rodata-name RODATA10 --bss-name ADV_BSS
src/adv_bosses_b11.o:   CFLAGS = $(BASE) --code-name BANK11 --rodata-name RODATA11 --bss-name ADV_BSS
src/adv_stamps_b12.o:   CFLAGS = $(CLOCAL) --code-name BANK12 --rodata-name RODATA12
src/adv_celeste_b13.o:  CFLAGS = $(BASE) --code-name BANK13 --rodata-name RODATA13 --bss-name ADV_BSS
src/adv_horizons_b14.o: CFLAGS = $(CLOCAL) --code-name BANK14 --rodata-name RODATA14
src/adv_stream_b4.o:    CFLAGS = $(BASE) --code-name BANK4 --rodata-name RODATA4

%.o: %.c
	$(CC) -c $(CFLAGS) $< -o $@

crt0.o: crt0.s $(CHR) neslib.sinc src/adv_col_lut.inc
	$(CC) -c $(BASE) crt0.s -o $@

$(OUT): $(OBJ) nes.cfg
	mkdir -p build
	# No --create-dep here: that flag belongs to compiles ($@ is the .o next to
	# its .d). On the link it would emit a junk Bowkai.nes.d into build/.
	$(CC) -o $(OUT) -C nes.cfg -t nes -O -I . -m build/Bowkai.map -Ln build/labels.txt $(OBJ)

dist: $(OUT)
	mkdir -p dist
	cp $(OUT) $(DIST)

test: $(OUT)
	python3 tools/check_adv_offsets.py
	python3 tools/check_gen_determinism.py
	QT_QPA_PLATFORM=xcb SDL_AUDIODRIVER=dummy LIBGL_ALWAYS_SOFTWARE=1 xvfb-run -a fceux --sound 0 --loadlua tools/verify_rom.lua $(OUT) 2>&1 | tee build/test.log; \
	grep -q "ALL 8 BOWKAI VERIFICATION CHECKS PASSED" build/test.log

# Mesen headless tall-stage check (independent PPU + scroll-vs-gated +
# NMI flush volume). Stock Mesen testrunner has no controllers, so this
# links a throwaway auto-boot ROM (stage 8 + godmode, MESEN_BOOT_TEST)
# that needs no input. Normal build artifacts are untouched: only
# build/mesen_main.o and build/Bowkai-mesen.nes are added (both ignored).
MESEN_ROM = build/Bowkai-mesen.nes
MESEN_MAIN_OBJ = build/mesen_main.o
# NOTE: cl65 -c with an -o name that differs from the input basename
# silently skips assembling (writes only the .s), so build the test object
# with explicit cc65+ca65 steps instead.
$(MESEN_MAIN_OBJ): src/main.c | src/adv_col_lut.h
	cc65 -t nes -O -I . -Cl -DMESEN_BOOT_TEST src/main.c -o build/mesen_main.s
	ca65 -t nes build/mesen_main.s -o $@
# NOTE 2: keep the link order identical to $(OUT) (swap main.o in place);
# BSS/ADV_BSS layout must match build/labels.txt, which the Mesen Lua
# suite hardcodes (WRAM addresses are layout-dependent).
$(MESEN_ROM): $(OUT) $(MESEN_MAIN_OBJ)
	$(CC) -o $(MESEN_ROM) -C nes.cfg -t nes -O -I . -m build/Bowkai-mesen.map $(subst src/main.o,$(MESEN_MAIN_OBJ),$(OBJ))
test-mesen: $(MESEN_ROM)
	QT_QPA_PLATFORM=xcb SDL_AUDIODRIVER=dummy LIBGL_ALWAYS_SOFTWARE=1 xvfb-run -a Mesen --testrunner --enablestdout --timeout=280 tools/verify_mesen.lua $(MESEN_ROM) 2>&1 | tee build/mesen-test.log; \
	grep -q "MESEN-PASS" build/mesen-test.log

clean:
	rm -f $(OBJ) $(OBJ:.o=.o.d) $(OUT) build/*.map build/labels.txt

editor:
	python3 tools/arena_compiler/export_editor_assets.py
	cd tools/level_editor && npm install --no-audit --no-fund && npm run dev

-include $(OBJ:.o=.o.d)

size: $(OUT)
	python3 tools/bank_sizes.py

.PHONY: all assets arenas music dist test test-mesen size clean editor
