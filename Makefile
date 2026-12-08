CC      = cl65
CFLAGS  = -C nes.cfg -t nes -O -Cl -I .
B0FLAGS = $(CFLAGS) --code-name BANK0 --rodata-name RODATA0
B1FLAGS = $(CFLAGS) --code-name BANK1 --rodata-name RODATA1
B2FLAGS = $(CFLAGS) --code-name BANK2 --rodata-name RODATA2
B3FLAGS = $(CFLAGS) --code-name BANK3 --rodata-name RODATA3
B4FLAGS = $(CFLAGS) --code-name BANK4 --rodata-name RODATA4
B5FLAGS = $(CFLAGS) --code-name BANK5 --rodata-name RODATA5
B6FLAGS = $(CFLAGS) --code-name BANK6 --rodata-name RODATA6
OUT     = build/Bowkai.nes
DIST    = dist/Bowkai.nes
CHR     = assets/tiles.chr

OBJ = src/main.o src/bank_x.o src/screens.o src/arenas.o src/sfx.o src/bot.o src/adventure.o src/adv_load.o src/bank2.o src/firebar.o src/adv_rle.o src/adv_unpack.o src/adv_decode.o src/adv_tall_b5.o src/adv_actors_b5.o crt0.o

all: $(OUT)

assets: tools/generate_chr.py assets/kenney/tilemap_packed.png assets/gallia_belgica_systems.png assets/sengoku_bosses/*.png
	python3 tools/generate_chr.py

arenas: arenas/registry.json arenas/*.json tools/arena_compiler/*.py
	python3 tools/arena_compiler/compile.py

src/arenas_defs.h src/arenas_content.h: arenas/registry.json arenas/*.json tools/arena_compiler/*.py
	python3 tools/arena_compiler/compile.py

src/main.o: src/main.c src/game.h src/arenas_defs.h src/sfx.h neslib.h
	$(CC) -c $(CFLAGS) src/main.c -o $@

# NOTE: no banked segment flags here on purpose: firebar.o must land in fixed
# PRG3 (CODE/RODATA) so both bank 1 and bank 2 can read the arm table without
# a bank switch. It holds one const table and no code, so plain C-stack
# locals would be fine anyway.
src/firebar.o: src/firebar.c src/game.h neslib.h
	$(CC) -c -C nes.cfg -t nes -O -I . src/firebar.c -o $@

# Fixed bank on purpose (like firebar.o): the bank switch/restore must execute
# from a page that is safe across the switch.
src/bank_x.o: src/bank_x.c src/game.h neslib.h
	$(CC) -c -C nes.cfg -t nes -O -I . src/bank_x.c -o $@

src/screens.o: src/screens.c src/game.h src/arenas_defs.h src/splash_logo_map.h neslib.h
	$(CC) -c $(B0FLAGS) src/screens.c -o $@

# Arenas live in BANK3 (16K of arena maps + labels) so PRG0 keeps room for the
# screens; their string getters copy out because the data is bank-local.
src/arenas.o: src/arenas.c src/game.h src/arenas_defs.h src/arenas_content.h neslib.h
	$(CC) -c $(B3FLAGS) src/arenas.c -o $@

src/sfx.o: src/sfx.c src/sfx.h
	$(CC) -c $(B0FLAGS) src/sfx.c -o $@

src/bot.o: src/bot.c src/game.h src/arenas_defs.h neslib.h
	$(CC) -c $(B6FLAGS) src/bot.c -o $@

src/adventure.o: src/adventure.c src/game.h src/sfx.h neslib.h
	$(CC) -c $(B1FLAGS) --bss-name ADV_BSS src/adventure.c -o $@

src/adv_load.o: src/adv_load.c src/adventure_levels.h src/game.h neslib.h
	$(CC) -c $(B2FLAGS) --bss-name ADV_BSS src/adv_load.c -o $@

src/bank2.o: src/bank2.c src/game.h src/arenas_defs.h src/sfx.h neslib.h
	$(CC) -c $(B2FLAGS) --bss-name ADV_BSS src/bank2.c -o $@

src/adv_rle.o: src/adv_rle.c src/game.h
	$(CC) -c $(B4FLAGS) src/adv_rle.c -o $@

# No -Cl here: static locals would bloat BSS (RAM is 7B over); the unpacker
# calls only two tiny static helpers, so its auto locals live on the shared
# C stack instead.
src/adv_unpack.o: src/adv_unpack.c src/game.h neslib.h
	$(CC) -c -C nes.cfg -t nes -O -I . --code-name BANK4 --rodata-name RODATA4 src/adv_unpack.c -o $@

src/adv_decode.o: src/adv_decode.c src/game.h neslib.h
	$(CC) -c $(CFLAGS) src/adv_decode.c -o $@

# --bss-name ADV_BSS: tall statics (e.g. tall_stream_col's seen[]) live in
# WRAM, not main RAM (which is already ~7B over).
src/adv_tall_b5.o: src/adv_tall_b5.c src/game.h neslib.h
	$(CC) -c $(B5FLAGS) --bss-name ADV_BSS src/adv_tall_b5.c -o $@

src/adv_actors_b5.o: src/adv_actors_b5.c src/game.h src/sfx.h neslib.h
	$(CC) -c $(B5FLAGS) --bss-name ADV_BSS src/adv_actors_b5.c -o $@

crt0.o: crt0.s $(CHR) neslib.sinc
	$(CC) -c $(CFLAGS) crt0.s -o $@

$(OUT): $(OBJ) nes.cfg
	mkdir -p build
	$(CC) -o $(OUT) $(CFLAGS) -m build/Bowkai.map -Ln build/labels.txt $(OBJ)

dist: $(OUT)
	mkdir -p dist
	cp $(OUT) $(DIST)

test: $(OUT)
	python3 tools/check_adv_offsets.py
	QT_QPA_PLATFORM=xcb SDL_AUDIODRIVER=dummy LIBGL_ALWAYS_SOFTWARE=1 xvfb-run -a fceux --sound 0 --loadlua tools/verify_rom.lua $(OUT) 2>&1 | tee build/test.log; \
	grep -q "ALL 7 BOWKAI VERIFICATION CHECKS PASSED" build/test.log

clean:
	rm -f $(OBJ) $(OUT) build/*.map build/labels.txt

editor:
	python3 tools/arena_compiler/export_editor_assets.py
	cd tools/level_editor && npm run dev

.PHONY: all assets arenas dist test clean editor
