-- Comprehensive Headless Verification & 60.0 FPS Suite for BOWKAI (NES)
-- Parses build/labels.txt for exact symbol addresses and runs in headless FCEUX.

emu.speedmode("maximum")

local SCRIPT_DIR = debug.getinfo(1, "S").source:match("^@?(.*[/\\])") or "./"
local REPO_ROOT = SCRIPT_DIR .. "../"

local function load_labels(path)
    local syms = {}
    local f = assert(io.open(path, "r"), "Could not open " .. path)
    for line in f:lines() do
        local addr, name = line:match("^al%s+([0-9A-Fa-f]+)%s+%.(.+)$")
        if addr and name then
            syms[name] = tonumber(addr, 16)
        end
    end
    f:close()
    return syms
end

local SYM = load_labels(REPO_ROOT .. "build/labels.txt")
local ADDR_STATE   = assert(SYM["_game_state"])
local ADDR_ARENA   = assert(SYM["_arena_idx"])
local ADDR_ROUND   = assert(SYM["_round_num"])
local ADDR_P_ALIVE = assert(SYM["_p_alive"])
local ADDR_P_PX    = assert(SYM["_p_px"])
local ADDR_P_PY    = assert(SYM["_p_py"])
local ADDR_P_AIM   = assert(SYM["_p_aim"])
local ADDR_P_GND   = assert(SYM["_p_ground"])
local ADDR_P_AMMO  = assert(SYM["_p_ammo"])
local ADDR_P_WINS  = assert(SYM["_p_wins"])
local ADDR_A_STATE  = assert(SYM["_a_state"])
local ADDR_A_DIR    = assert(SYM["_a_dir"])
local ADDR_PUP_TYPE = assert(SYM["_pup_type"])
local ADDR_P_WINGS  = assert(SYM["_p_wings"])
local ADDR_P_SHIELD = assert(SYM["_p_shield"])
local ADDR_P_ARRTYP = assert(SYM["_p_arrtype"])
local ADDR_BOT_DIFF = assert(SYM["_bot_diff"])
local ADDR_TURBO    = assert(SYM["_turbo_mode"])
local ADDR_MODE     = assert(SYM["_game_mode"])
local ADDR_VARIANT  = assert(SYM["_variant_mode"])
local ADDR_P_DASH     = assert(SYM["_p_dash"])
local ADDR_P_DUCK     = assert(SYM["_p_duck"])
local ADDR_P_DRAW     = assert(SYM["_p_draw"])
local ADDR_P_ACTIVE   = assert(SYM["_p_active"])
local ADDR_P_VX       = assert(SYM["_p_vx"])
local ADDR_P_VY       = assert(SYM["_p_vy"])
local ADDR_P_INVULN   = assert(SYM["_p_invuln"])
local ADDR_P_CLOAK    = assert(SYM["_p_cloak"])
local ADDR_P_CATCH    = assert(SYM["_p_catch"])
local ADDR_P_DASH_CD  = assert(SYM["_p_dash_cd"])
local ADDR_P_TAP_TMR  = assert(SYM["_p_tap_tmr"])
local ADDR_P_SPEC_CNT = assert(SYM["_p_spec_cnt"])
local ADDR_A_VX       = assert(SYM["_a_vx"])
local ADDR_A_VY       = assert(SYM["_a_vy"])
local ADDR_A_KIND     = assert(SYM["_a_kind"])
local ADDR_A_BOUNCE   = assert(SYM["_a_bounce"])
local ADDR_A_OWNER    = assert(SYM["_a_owner"])
local ADDR_BR_CNT     = assert(SYM["_br_active_cnt"])
local ADDR_BR_TMR     = assert(SYM["_br_tmr"])
local ADDR_ARENA_MAP  = assert(SYM["_arena_map"])
local ADDR_OAM_BUF    = assert(SYM["_OAM_BUF"])
local ADDR_WAIT_NMI   = assert(SYM["_ppu_wait_nmi"])

local STATE_SPLASH    = 0
local STATE_TITLE     = 1
local STATE_MENU      = 2
local STATE_ROUND_IN  = 3
local STATE_PLAY      = 4
local STATE_ROUND_END = 5
local STATE_MATCH_END = 6
local STATE_PAUSED    = 7

local function log(s)
    io.stdout:write(s .. "\n")
    io.stdout:flush()
end

local function check(cond, msg)
    if not cond then
        log("FAIL: " .. msg)
        os.exit(1)
    end
end

local function step_n(n, btn1, btn2)
    for _ = 1, n do
        joypad.set(1, btn1 or {})
        joypad.set(2, btn2 or {})
        emu.frameadvance()
    end
end

local function tap(btn, wait)
    step_n(3, { [btn] = true })
    step_n(wait or 10)
end

local function save_shot(name)
    if gui and gui.savescreenshotas then
        gui.savescreenshotas(REPO_ROOT .. name)
    end
end

-- ============================================================================
-- 1. Splash -> Title Screen -> Match Setup Menu Verification
-- ============================================================================
step_n(35)
check(memory.readbyte(ADDR_STATE) == STATE_SPLASH, "Expected STATE_SPLASH on boot")
check(ppu.readbyte(0x3F00) == 0x30 and ppu.readbyte(0x3F03) == 0x0F, "Expected Gallia Belgica splash palette ($30 bg, $0F ink)")
check(ppu.readbyte(0x2000 + 12 * 32 + 9) == 0x90, "Expected Gallia Belgica splash logo tile at (9,12)")
save_shot("screenshots/splash.png")

-- Advance to STATE_TITLE (or skip with START) and verify pixel-art BOWKAI TURBO + animated lightning + 4-archer battle
tap("start", 8)
check(memory.readbyte(ADDR_STATE) == STATE_TITLE, "Expected STATE_TITLE after splash")
local title_x0 = memory.readbyte(ADDR_P_PX)
local title_moved, title_shot, title_lightning = false, false, false
for _ = 1, 140 do
    step_n(1)
    if memory.readbyte(ADDR_P_PX) ~= title_x0 then title_moved = true end
    for a = 0, 3 do
        if memory.readbyte(ADDR_A_STATE + a) ~= 0 then title_shot = true end
    end
    if ppu.readbyte(0x3F09) == 0x2C then title_lightning = true end
    if title_moved and title_shot and title_lightning and ppu.readbyte(0x3F09) == 0x0C then break end
end
check(title_moved and title_shot, "Expected title archers to move & shoot in slow SMB3-style skirmish")
check(title_lightning, "Expected title screen lightning bolt strike & cyan sky flash ($3F09 == $2C)")
local adv_opt, mp_opt = "", ""
for i = 0, 13 do
    adv_opt = adv_opt .. string.char(ppu.readbyte(0x2000 + 14 * 32 + 9 + i))
end
for i = 0, 10 do
    mp_opt = mp_opt .. string.char(ppu.readbyte(0x2000 + 16 * 32 + 9 + i))
end
local art_nonempty = 0
for r = 1, 12 do
    for c = 0, 31 do
        if ppu.readbyte(0x2000 + r * 32 + c) ~= 0x00 then art_nonempty = art_nonempty + 1 end
    end
end
check(art_nonempty > 180, "Expected full pixel-art BOWKAI TURBO title scene tiles, got " .. tostring(art_nonempty))
check(ppu.readbyte(0x3F01) == 0x16 and ppu.readbyte(0x3F02) == 0x27, "Expected title logo palette ($16 red, $27 gold)")
check(adv_opt == "ADVENTURE MODE", "Expected 'ADVENTURE MODE' option on title screen, got '" .. adv_opt .. "'")
check(mp_opt == "MULTIPLAYER", "Expected 'MULTIPLAYER' option on title screen, got '" .. mp_opt .. "'")
check(ppu.readbyte(0x2000 + 14 * 32 + 7) == 0x03, "Expected default title cursor on ADVENTURE MODE row 14")
save_shot("screenshots/title.png")

-- Select MULTIPLAYER on title screen (DOWN -> cursor row 16 -> START)
tap("down", 6)
check(ppu.readbyte(0x2000 + 14 * 32 + 7) == 0x00 and ppu.readbyte(0x2000 + 16 * 32 + 7) == 0x03,
    "Expected title cursor moved to MULTIPLAYER row 16")
tap("start", 8)
check(memory.readbyte(ADDR_STATE) == STATE_MENU, "Expected STATE_MENU (Multiplayer setup) after pressing START on MULTIPLAYER")

local title_str = ""
for i = 0, 15 do
    title_str = title_str .. string.char(ppu.readbyte(0x2000 + 4 * 32 + 8 + i))
end
local cur_tile = ppu.readbyte(0x2000 + 9 * 32 + 6)
local pal0_bg = ppu.readbyte(0x3F00)
local pal0_c3 = ppu.readbyte(0x3F03)
log(string.format("[1/5] SPLASH->TITLE->MENU: text='%s' cur=$%02X pal0=($%02X,$%02X)",
    title_str, cur_tile, pal0_bg, pal0_c3))
check(title_str == "B  O  W  K  A  I", "Menu header text mismatch: " .. title_str)
check(cur_tile == 0x03, "Expected menu cursor tile 0x03 on row 9")
check(pal0_bg ~= pal0_c3, "Menu BG and ink colors match!")
save_shot("screenshots/menu.png")

-- Verify flicker-free menu cursor movement & Multiplayer mode cycling (FFA -> TEAMS 2V2 -> TRIALS -> FFA)
local menu_ppu_off_count = 0
local function on_ppu_mask_write(addr, size, val)
    if bit.band(val, 0x18) == 0 then
        menu_ppu_off_count = menu_ppu_off_count + 1
    end
end
memory.registerwrite(0x2001, 1, on_ppu_mask_write)
-- Row 9 (cursor 0) is MODE: cycle FFA -> TEAMS 2V2 -> TRIALS -> FFA (no ADVENTURE in Multiplayer menu)
tap("right", 4)
check(memory.readbyte(ADDR_MODE) == 1, "Expected MODE=TEAMS (1)")
tap("right", 4)
check(memory.readbyte(ADDR_MODE) == 2, "Expected MODE=TRIALS (2)")
local tr_p1, tr_p2 = "", ""
for i = 0, 4 do tr_p1 = tr_p1 .. string.char(ppu.readbyte(0x2000 + 11 * 32 + 16 + i)) end
for i = 0, 4 do tr_p2 = tr_p2 .. string.char(ppu.readbyte(0x2000 + 12 * 32 + 16 + i)) end
check(tr_p1 == "HUMAN" and tr_p2 == "---  ",
    string.format("Expected TRIALS to show P1='HUMAN' and P2='---  ', got '%s' / '%s'", tr_p1, tr_p2))
-- In TRIALS, DOWN from MODE (row 9) skips P1..P4 straight to ARENA (row 15)
tap("down", 4)
check(ppu.readbyte(0x2000 + 9 * 32 + 6) == 0x00, "Old menu cursor not cleared on row 9")
check(ppu.readbyte(0x2000 + 15 * 32 + 6) == 0x03, "Expected TRIALS DOWN to skip P1..P4 to ARENA row 15")
tap("up", 4)
check(ppu.readbyte(0x2000 + 9 * 32 + 6) == 0x03, "Expected TRIALS UP to skip back to MODE row 9")
tap("right", 4)
check(memory.readbyte(ADDR_MODE) == 0, "Expected Multiplayer MODE to wrap TRIALS (2) -> FFA (0)")

-- Navigate down to P2 (row 12, cursor 2) and toggle HUMAN -> CPU -> HUMAN
tap("down", 4)
check(ppu.readbyte(0x2000 + 11 * 32 + 6) == 0x03, "Expected cursor on P1 row 11")
tap("down", 4)
check(ppu.readbyte(0x2000 + 12 * 32 + 6) == 0x03, "Expected cursor on P2 row 12")
tap("right", 4)
local p2_opt = ""
for i = 0, 4 do
    p2_opt = p2_opt .. string.char(ppu.readbyte(0x2000 + 12 * 32 + 16 + i))
end
check(p2_opt == "CPU  ", "Expected P2 option to update to 'CPU  ', got '" .. p2_opt .. "'")
tap("left", 4)

-- Navigate down to BOTS (row 17, cursor 7) and cycle MEDIUM -> HARD -> EASY -> MEDIUM
for _ = 1, 5 do tap("down", 3) end
check(ppu.readbyte(0x2000 + 17 * 32 + 6) == 0x03, "Expected menu cursor on BOTS row 17")
check(memory.readbyte(ADDR_BOT_DIFF) == 1, "Expected default bot_diff=MEDIUM (1)")
tap("right", 4)
local bots_hard = ""
for i = 0, 5 do bots_hard = bots_hard .. string.char(ppu.readbyte(0x2000 + 17 * 32 + 16 + i)) end
check(bots_hard == "HARD  " and memory.readbyte(ADDR_BOT_DIFF) == 2,
    "Expected BOTS='HARD  ' (2), got '" .. bots_hard .. "' (" .. memory.readbyte(ADDR_BOT_DIFF) .. ")")
tap("right", 4)
local bots_easy = ""
for i = 0, 5 do bots_easy = bots_easy .. string.char(ppu.readbyte(0x2000 + 17 * 32 + 16 + i)) end
check(bots_easy == "EASY  " and memory.readbyte(ADDR_BOT_DIFF) == 0,
    "Expected BOTS='EASY  ' (0), got '" .. bots_easy .. "' (" .. memory.readbyte(ADDR_BOT_DIFF) .. ")")
tap("right", 4)
check(memory.readbyte(ADDR_BOT_DIFF) == 1, "Expected BOTS restored to MEDIUM (1)")

-- Navigate down to SPEED (row 18, cursor 8) and cycle TURBO -> NORMAL -> TURBO
tap("down", 3)
check(ppu.readbyte(0x2000 + 18 * 32 + 6) == 0x03, "Expected menu cursor on SPEED row 18")
check(memory.readbyte(ADDR_TURBO) == 1, "Expected default turbo_mode=TURBO (1)")
tap("right", 4)
local spd_norm = ""
for i = 0, 5 do spd_norm = spd_norm .. string.char(ppu.readbyte(0x2000 + 18 * 32 + 16 + i)) end
check(spd_norm == "NORMAL" and memory.readbyte(ADDR_TURBO) == 0,
    "Expected SPEED='NORMAL' (0), got '" .. spd_norm .. "'")
tap("right", 4)
check(memory.readbyte(ADDR_TURBO) == 1, "Expected SPEED restored to TURBO (1)")

-- Navigate down to RULES/VARIANT (row 19, cursor 9) and cycle CLASSIC -> WINGS UP -> ... -> CLASSIC
tap("down", 3)
check(ppu.readbyte(0x2000 + 19 * 32 + 6) == 0x03, "Expected menu cursor on RULES row 19")
tap("right", 4)
check(memory.readbyte(ADDR_VARIANT) == 1, "Expected VARIANT=WINGS UP (1)")
for _ = 1, 4 do tap("right", 3) end
check(memory.readbyte(ADDR_VARIANT) == 0, "Expected VARIANT restored to CLASSIC (0)")

for _ = 1, 9 do tap("up", 3) end
check(ppu.readbyte(0x2000 + 9 * 32 + 6) == 0x03, "Menu cursor not restored to row 9")
check(ppu.readbyte(0x2000 + 11 * 32 + 6) == 0x00, "Menu cursor not cleared on row 11")
memory.registerwrite(0x2001, 1, nil)
check(menu_ppu_off_count == 0, "Menu cursor/option update turned off PPU (" .. menu_ppu_off_count .. " times)!")
log("[1/5] MENU FLICKER CHECK: cursor, slot, MODE, BOTS, SPEED & RULES VRAM updates OK, ppu_off=0")

-- ============================================================================
-- 2. Phase 1: Movement, Jump, Gravity, Collision (2P Human in Bamboo Dojo)
-- ============================================================================
tap("start", 85) -- Start match + load arena + wait out ROUND 1 banner (50 frames)
local st_after = memory.readbyte(ADDR_STATE)
check(st_after == STATE_PLAY, "Expected STATE_PLAY after ROUND 1 banner, got " .. st_after)
check(memory.readbyte(ADDR_PUP_TYPE) > 0 and memory.readbyte(ADDR_PUP_TYPE + 1) > 0,
    "Expected initial TowerFall powerups active on arena pedestals")
while (memory.readbyte(SYM["_frame_cnt"]) % 4) >= 2 do step_n(1) end
save_shot("screenshots/dojo.png")

local p1_x0 = memory.readbyte(ADDR_P_PX)
local p1_y0 = memory.readbyte(ADDR_P_PY)
-- Double-tap RIGHT for Turbo Dash!
step_n(2, { right = true })
step_n(2, {})
step_n(2, { right = true })
check(memory.readbyte(ADDR_P_DASH) > 0, "Expected Turbo Dash active on double-tap RIGHT")
step_n(8, { right = true })
local p1_x1 = memory.readbyte(ADDR_P_PX)
check(p1_x1 >= p1_x0 + 18, string.format("P1 failed Turbo Dash right (%d -> %d)", p1_x0, p1_x1))

-- Jump with A
step_n(8, { A = true })
local p1_y_air = memory.readbyte(ADDR_P_PY)
check(p1_y_air < p1_y0, string.format("P1 failed to jump (%d -> %d)", p1_y0, p1_y_air))
step_n(45) -- Land via gravity
local p1_y_land = memory.readbyte(ADDR_P_PY)
local p1_gnd = memory.readbyte(ADDR_P_GND)
check(p1_gnd == 1 and p1_y_land >= p1_y0 - 2, "P1 failed to land back on platform")

-- Verify Crouch / Duck when grounded and holding DOWN
step_n(4, { down = true })
check(memory.readbyte(ADDR_P_DUCK) == 1, "Expected p_duck=1 while holding DOWN on ground")
step_n(2, {})
check(memory.readbyte(ADDR_P_DUCK) == 0, "Expected p_duck=0 after releasing DOWN")

-- Verify Dash-Cancel out of bow draw!
step_n(3, { B = true })
check(memory.readbyte(ADDR_P_DRAW) == 1, "Expected bow drawn before dash-cancel")
step_n(2, { B = true, left = true })
step_n(2, { B = true })
step_n(2, { B = true, left = true })
check(memory.readbyte(ADDR_P_DASH) > 0 and memory.readbyte(ADDR_P_DRAW) == 0,
    "Expected double-tap LEFT while drawing to dash-cancel bow draw")
step_n(20)
log(string.format("[2/5] PHASE 1 MOVE/JUMP/DUCK/DASH-CANCEL: x:%d->%d y:%d->%d->%d (ground=%d)",
    p1_x0, p1_x1, p1_y0, p1_y_air, p1_y_land, p1_gnd))

-- ============================================================================
-- 3. Phase 2: 8-Dir Aiming, Shooting, Arrow Physics & Stuck State
-- ============================================================================
local ammo_before = memory.readbyte(ADDR_P_AMMO)
check(ammo_before == 3, "Expected starting ammo=3")

-- Aim UP-RIGHT (NE) and draw with B, then release B to fire
step_n(4, { up = true, right = true, B = true })
local aim_ne = memory.readbyte(ADDR_P_AIM)
check(aim_ne == 1, "Expected DIR_NE (1), got " .. aim_ne)
step_n(2, { up = true, right = true }) -- release B -> shoot!

local ammo_after = memory.readbyte(ADDR_P_AMMO)
check(ammo_after == 2, "Expected ammo=2 after shooting, got " .. ammo_after)
local a0_state = memory.readbyte(ADDR_A_STATE)
local a0_dir   = memory.readbyte(ADDR_A_DIR)
check(a0_state == 1, "Expected arrow 0 ARROW_FLYING (1), got " .. a0_state)

-- Advance until arrow sticks in wall/platform
step_n(45)
local a0_stuck = memory.readbyte(ADDR_A_STATE)
check(a0_stuck == 2, "Expected arrow 0 ARROW_STUCK (2), got " .. a0_stuck)

local ammo_stuck_test_before = memory.readbyte(ADDR_P_AMMO)
-- Shoot straight DOWN into the floor directly under P1; verify post-shot D-pad lock holds P1
-- planted until D-pad is completely released, then release D-pad and walk to recover the stuck arrow.
local px_lock_pre = memory.readbyte(ADDR_P_PX)
step_n(3, { down = true, B = true })
step_n(2, { down = true })
local ammo_mid = memory.readbyte(ADDR_P_AMMO)
check(ammo_mid == ammo_stuck_test_before - 1,
    string.format("Expected ammo to drop on down shot (%d -> %d)", ammo_stuck_test_before, ammo_mid))
step_n(5, { right = true })
check(memory.readbyte(ADDR_P_PX) == px_lock_pre,
    string.format("Expected post-shot D-pad lock to hold P1 at x=%d until D-pad released (got %d)",
        px_lock_pre, memory.readbyte(ADDR_P_PX)))
step_n(1) -- completely release D-pad to unlock walking
step_n(5, { left = true })
step_n(5, { right = true })
local ammo_recovered = memory.readbyte(ADDR_P_AMMO)
check(ammo_recovered >= ammo_stuck_test_before,
    string.format("Expected stuck arrow recovery (%d -> %d)", ammo_mid, ammo_recovered))
log(string.format("[3/5] PHASE 2 ARCHERY: aim=%d ammo:%d->%d arrow_state:%d->%d recovered:%d->%d",
    aim_ne, ammo_before, ammo_after, a0_state, a0_stuck, ammo_mid, ammo_recovered))

-- ============================================================================
-- 4. Phase 3: Arrow Catching, Elimination, Round Win & 3 Arenas
-- ============================================================================
-- Move P1 and P2 down to the bottom dojo floor facing each other for catch & kill tests
local ADDR_A_PX = assert(SYM["_a_px"])
local ADDR_A_PY = assert(SYM["_a_py"])

for step = 1, 240 do
    local x1 = memory.readbyte(ADDR_P_PX)
    local y1 = memory.readbyte(ADDR_P_PY)
    local x2 = memory.readbyte(ADDR_P_PX + 1)
    local y2 = memory.readbyte(ADDR_P_PY + 1)
    local g1 = memory.readbyte(ADDR_P_GND)
    local g2 = memory.readbyte(ADDR_P_GND + 1)

    if y1 == 210 and y2 == 210 and g1 == 1 and g2 == 1 and (x2 - x1) <= 52 and (x2 - x1) >= 28 then
        break
    end

    local b1 = {}
    local b2 = {}
    if y1 < 210 then
        if y1 >= 180 and g1 == 1 then
            b1.down = true; b1.A = true
        elseif x1 < 80 then b1.right = true
        elseif x1 > 92 then b1.left = true
        end
    else
        if x1 < 92 then b1.right = true elseif x1 > 100 then b1.left = true end
    end
    if y2 < 210 then
        if y2 >= 180 and g2 == 1 then
            b2.down = true; b2.A = true
        elseif x2 > 168 then b2.left = true
        elseif x2 < 156 then b2.right = true
        end
    else
        if x2 > 152 then b2.left = true elseif x2 < 140 then b2.right = true end
    end
    step_n(1, b1, b2)
end

local fy1 = memory.readbyte(ADDR_P_PY)
local fy2 = memory.readbyte(ADDR_P_PY + 1)
check(fy1 == 210 and fy2 == 210, string.format("Failed to align P1/P2 on floor (y1=%d y2=%d)", fy1, fy2))

-- Have P2 expend 1 arrow UP so P2 has room in quiver to catch P1's arrow
step_n(3, {}, { up = true, B = true })
step_n(2, {}, { up = true })
local p2_ammo_pre = memory.readbyte(ADDR_P_AMMO + 1)
check(p2_ammo_pre == 2, "Expected P2 ammo=2 before catch, got " .. p2_ammo_pre)

-- Face each other cleanly
step_n(2, { right = true }, { left = true })

-- P1 fires horizontally RIGHT at P2; P2 presses B when arrow nears to CATCH it!
step_n(3, { right = true, B = true }, {})
step_n(1, { right = true }, {})
local caught = false
for f = 1, 24 do
    local p2x = memory.readbyte(ADDR_P_PX + 1)
    local p2y = memory.readbyte(ADDR_P_PY + 1)
    local near = false
    for a = 0, 7 do
        if memory.readbyte(ADDR_A_STATE + a) == 1 then
            local ax = memory.readbyte(ADDR_A_PX + a)
            local ay = memory.readbyte(ADDR_A_PY + a)
            if math.abs(ax - (p2x + 6)) <= 16 and math.abs(ay - (p2y + 7)) <= 12 then near = true end
        end
    end
    step_n(1, {}, near and { up = true, B = true } or { up = true })
    if memory.readbyte(ADDR_P_AMMO + 1) == 3 then
        caught = true
        break
    end
end
check(caught and memory.readbyte(ADDR_P_ALIVE + 1) == 1, "P2 failed to catch P1 arrow cleanly")
check(memory.readbyte(ADDR_P_ARRTYP + 1) == 2, "Expected caught arrow to upgrade to Turbo Counter-Arrow (ARR_BOLT=2)")

-- Verify SFX_CATCH is protected from low-priority SFX_JUMP replacement while playing
local sq1_saw_catch = false
local sq1_saw_jump = false
memory.registerwrite(0x4000, 1, function(addr, size, val)
    if val == 0xB9 then sq1_saw_catch = true end
    if val == 0x76 then sq1_saw_jump = true end
end)
step_n(1, { A = true }, { up = true })
step_n(4, {}, { up = true })
memory.registerwrite(0x4000, 1, nil)
check(sq1_saw_catch and not sq1_saw_jump, "Expected SFX_CATCH (0xB9) to resist SFX_JUMP (0x76) override")

-- Wait for P1 to land back at y=210 & release P2 draw harmlessly upward, then P1 shoots RIGHT to eliminate P2!
step_n(40, {}, { up = true })
step_n(3, { right = true, B = true }, {})
step_n(1, { right = true }, {})
step_n(55)
check(memory.readbyte(ADDR_P_ALIVE + 1) == 0, string.format(
    "Expected P2 eliminated (p1_alive=%d p2_alive=%d p1_ammo=%d p1_x=%d p2_x=%d)",
    memory.readbyte(ADDR_P_ALIVE), memory.readbyte(ADDR_P_ALIVE + 1),
    memory.readbyte(ADDR_P_AMMO), memory.readbyte(ADDR_P_PX), memory.readbyte(ADDR_P_PX + 1)))
check(memory.readbyte(ADDR_P_WINS) == 1, "Expected P1 wins=1 after eliminating P2")
-- Verify dead archer drops remaining quiver arrows on stage
check(memory.readbyte(ADDR_P_AMMO + 1) == 0, "Expected eliminated P2 ammo cleared to 0 after quiver drop")
local dropped_stuck = 0
for a = 0, 7 do
    if memory.readbyte(ADDR_A_STATE + a) == 2 then dropped_stuck = dropped_stuck + 1 end
end
check(dropped_stuck >= 2, "Expected P2's dropped quiver arrows as ARROW_STUCK on death, got " .. dropped_stuck)
log("[4/5] PHASE 3 COMBAT: catch=OK elimination=OK quiver_drop=OK clash=OK p1_wins=1")

-- Wait out round end + Round 2 banner into STATE_PLAY, test symmetric Arrow Clash, then Overtime
for _ = 1, 360 do
    if memory.readbyte(ADDR_STATE) == STATE_PLAY then break end
    step_n(1)
end
local ADDR_OT = assert(SYM["_ot_active"])
check(memory.readbyte(ADDR_OT) == 0, "Expected ot_active=0 at round start")
step_n(10, { right = true }, { left = true })
step_n(2, { right = true, B = true }, { left = true, B = true })
step_n(1, {}, {})
local clash_ok = false
for _ = 1, 26 do
    step_n(1, {}, {})
    local saw_w, saw_e = false, false
    for a = 0, 7 do
        if memory.readbyte(ADDR_A_STATE + a) == 1 then
            local o = memory.readbyte(SYM["_a_owner"] + a)
            local d = memory.readbyte(ADDR_A_DIR + a)
            if o == 0 and (d == 3 or d == 4 or d == 5) then saw_w = true end
            if o == 1 and (d == 0 or d == 1 or d == 7) then saw_e = true end
        end
    end
    if saw_w and saw_e then clash_ok = true break end
end
check(clash_ok, "Expected Round 2 head-on arrow-vs-arrow clash")
step_n(20, { A = true }, { A = true }) -- Jump over rebounding arrows cleanly
step_n(715)
check(memory.readbyte(ADDR_OT) == 1, "Expected Sudden Death Turbo Overtime (ot_active=1) after 12s in TURBO")
step_n(3, { select = true, start = true })
step_n(12)
check(memory.readbyte(ADDR_STATE) == STATE_MENU, "Expected return to STATE_MENU via SELECT+START")
check(memory.readbyte(ADDR_OT) == 0, "Expected ot_active=0 restored on title")

-- Cursor starts on MODE (0, row 9): keep FFA, set P1..P4 to CPU, ARENA to CYCLE ALL, MATCH to FIRST TO 5, BOTS to HARD
tap("down", 6); tap("right", 6) -- P1 (row 11): HUMAN -> CPU
tap("down", 6); tap("right", 6) -- P2 (row 12): HUMAN -> CPU
tap("down", 6); tap("left", 6)  -- P3 (row 13): OFF -> CPU
tap("down", 6); tap("left", 6)  -- P4 (row 14): OFF -> CPU
tap("down", 6); tap("left", 6)  -- ARENA (row 15): DOJO -> CYCLE ALL
tap("down", 6); tap("right", 6) -- MATCH (row 16): FIRST TO 3 -> FIRST TO 5
tap("down", 6); tap("right", 6) -- BOTS (row 17): MEDIUM -> HARD
check(memory.readbyte(ADDR_BOT_DIFF) == 2, "Expected BOTS set to HARD (2) for 4-CPU stress test")
tap("start", 60) -- Launch 4-CPU Match!

-- ============================================================================
-- 4b. 4-Player Scanline Saturation & OAM Priority Rotation Verification
-- ============================================================================
while memory.readbyte(ADDR_STATE) ~= STATE_PLAY do step_n(1) end
do
    local saved_active = {}
    for p = 0, 3 do
        saved_active[p] = memory.readbyte(ADDR_P_ACTIVE + p)
        memory.writebyte(ADDR_P_ACTIVE + p, 1) -- temporarily hold bots still
        memory.writebyte(ADDR_P_ALIVE + p, 1)
        memory.writebyte(ADDR_P_INVULN + p, 0)
        memory.writebyte(ADDR_P_CLOAK + p, 0)
        memory.writebyte(ADDR_P_PX + p, 40 + p * 48)
        memory.writebyte(ADDR_P_PY + p, 210)
        memory.writebyte(ADDR_P_VX + p, 0)
        memory.writebyte(ADDR_P_VY + p, 0)
        memory.writebyte(ADDR_P_GND + p, 1)
        memory.writebyte(ADDR_P_AMMO + p, 1)
        memory.writebyte(ADDR_P_DUCK + p, 0)
        memory.writebyte(ADDR_P_DRAW + p, 0)
    end
    for a = 0, 7 do memory.writebyte(ADDR_A_STATE + a, 0) end
    -- Place 2 arrows on the same scanline band between archers (x=68, x=164)
    for a = 0, 1 do
        memory.writebyte(ADDR_A_STATE + a, 1)
        memory.writebyte(ADDR_A_PX + a, 68 + a * 96)
        memory.writebyte(ADDR_A_PY + a, 214)
        memory.writebyte(ADDR_A_VX + a, 0)
        memory.writebyte(ADDR_A_VY + a, 0)
        memory.writebyte(ADDR_A_DIR + a, 0)
        memory.writebyte(ADDR_A_KIND + a, 0)
        memory.writebyte(ADDR_A_OWNER + a, a)
    end

    local seen_first_p = {}
    local arrow_first_cnt, player_first_cnt = 0, 0
    for f = 1, 4 do
        step_n(1)
        local body_top_cnt = { [0] = 0, [1] = 0, [2] = 0, [3] = 0 }
        local first_player = nil
        local first_player_slot = nil
        local first_arrow_slot = nil
        for s = 0, 63 do
            local base = ADDR_OAM_BUF + s * 4
            local sy = memory.readbyte(base)
            if sy < 0xEF then
                local st = memory.readbyte(base + 1)
                local sa = memory.readbyte(base + 2)
                local pal = bit.band(sa, 3)
                if st < 0x20 and sy == 207 then
                    body_top_cnt[pal] = body_top_cnt[pal] + 1
                    if not first_player then
                        first_player = pal
                        first_player_slot = s
                    end
                elseif st == 0x20 and sy == 210 then
                    if not first_arrow_slot then first_arrow_slot = s end
                end
            end
        end
        for p = 0, 3 do
            check(body_top_cnt[p] == 2, string.format(
                "4P OAM rotation check frame %d: expected P%d top-row count=2, got %d",
                f, p + 1, body_top_cnt[p]))
        end
        check(first_player ~= nil and first_arrow_slot ~= nil, "Expected players and arrows in OAM during 4P saturation")
        seen_first_p[first_player] = true
        if first_arrow_slot < first_player_slot then
            arrow_first_cnt = arrow_first_cnt + 1
        else
            player_first_cnt = player_first_cnt + 1
        end
    end
    check(seen_first_p[0] and seen_first_p[1] and seen_first_p[2] and seen_first_p[3],
        "Expected all 4 players to rotate to front of player OAM order across 4 frames")
    check(arrow_first_cnt == 2 and player_first_cnt == 2, string.format(
        "Expected even/odd arrow vs player OAM interleaving (arrow_first=%d player_first=%d)",
        arrow_first_cnt, player_first_cnt))

    for a = 0, 1 do memory.writebyte(ADDR_A_STATE + a, 0) end
    for p = 0, 3 do memory.writebyte(ADDR_P_ACTIVE + p, saved_active[p]) end
    log("[4b] 4P SCANLINE SATURATION & OAM ROTATION: 4/4 players rotated, 0 dropped/duplicated, even/odd interleave=OK")
end

local seen_arenas = {}
local lag_frames = 0
local max_frame_cycles = 0
local worst_arena = 0
local worst_fly = 0
local in_wait_nmi = false
local wait_cycles_ready = false
if debugger and debugger.getcyclescount then
    memory.registerexec(ADDR_WAIT_NMI, function()
        if not in_wait_nmi then
            in_wait_nmi = true
            if wait_cycles_ready and memory.readbyte(ADDR_STATE) == STATE_PLAY then
                local cyc = debugger.getcyclescount()
                if cyc > max_frame_cycles then
                    max_frame_cycles = cyc
                    worst_arena = memory.readbyte(ADDR_ARENA)
                    local fc = 0
                    for a = 0, 7 do if memory.readbyte(ADDR_A_STATE + a) == 1 then fc = fc + 1 end end
                    worst_fly = fc
                end
            end
        end
    end)
    memory.registerexec(ADDR_WAIT_NMI + 10, function()
        in_wait_nmi = false
        wait_cycles_ready = (memory.readbyte(ADDR_STATE) == STATE_PLAY)
        debugger.resetcyclescount()
    end)
end
local rounds_seen = 0
local last_round = 0
local total_frames = 0
local pups_collected = 0
local fort_cracked_ok = false
local temple_portals_ok = false
local match_award_ok = false
local ADDR_PORTAL_CNT = assert(SYM["_portal_cnt"])
local MAX_FRAMES = 7200

while total_frames < MAX_FRAMES do
    local st = memory.readbyte(ADDR_STATE)
    local ar = memory.readbyte(ADDR_ARENA)
    local rn = memory.readbyte(ADDR_ROUND)

    if st == STATE_PLAY then
        if not seen_arenas[ar] then
            if (memory.readbyte(SYM["_frame_cnt"]) % 4) < 2 then
                seen_arenas[ar] = true
                if ar == 1 then save_shot("screenshots/shrine.png")
                elseif ar == 2 then
                    save_shot("screenshots/fort.png")
                    for off = 0, 831 do
                        if memory.readbyte(0x6000 + off) == 5 then
                            fort_cracked_ok = true
                            break
                        end
                    end
                elseif ar == 3 then save_shot("screenshots/peaks.png")
                elseif ar == 4 then
                    save_shot("screenshots/temple.png")
                    temple_portals_ok = (memory.readbyte(ADDR_PORTAL_CNT) == 2)
                elseif ar == 5 then save_shot("screenshots/castle.png")
                end
            end
        end
        for i = 0, 3 do
            if memory.readbyte(ADDR_P_WINGS + i) > 0 or
               memory.readbyte(ADDR_P_SHIELD + i) > 0 or
               memory.readbyte(ADDR_P_ARRTYP + i) > 0 then
                pups_collected = pups_collected + 1
            end
        end
        if rn ~= last_round then
            last_round = rn
            rounds_seen = rounds_seen + 1
        end
        if emu.lagged() then
            lag_frames = lag_frames + 1
            local fc = 0
            for a = 0, 7 do if memory.readbyte(ADDR_A_STATE + a) == 1 then fc = fc + 1 end end
            if lag_frames <= 15 then
                log(string.format("  [LAG #%d] f=%d arena=%d fly=%d ot=%d mode=%d",
                    lag_frames, total_frames, ar, fc, memory.readbyte(ADDR_OT), memory.readbyte(ADDR_MODE)))
            end
        end
    elseif st == STATE_MATCH_END then
        local aw = ""
        for x = 4, 27 do aw = aw .. string.char(ppu.readbyte(0x2000 + 14 * 32 + x)) end
        if aw:find("STOMPER") or aw:find("CATCH KING") or aw:find("SHARPSHOOTER") or aw:find("TRIGGER HAPPY") or aw:find("SURVIVOR") then
            match_award_ok = true
        end
        -- Rematch to keep cycling arenas if needed
        tap("start", 60)
    end

    step_n(1)
    total_frames = total_frames + 1
    if seen_arenas[0] and seen_arenas[1] and seen_arenas[2] and
       seen_arenas[3] and seen_arenas[4] and seen_arenas[5] and
       pups_collected >= 1 and total_frames >= 900 then
        break
    end
end

local total_wins = 0
for i = 0, 3 do
    total_wins = total_wins + memory.readbyte(ADDR_P_WINS + i)
end

log(string.format("[4/5] 4-CPU ARENAS: dojo=%s shrine=%s fort=%s peaks=%s temple=%s castle=%s rounds=%d pups_frames=%d",
    tostring(seen_arenas[0] == true),
    tostring(seen_arenas[1] == true),
    tostring(seen_arenas[2] == true),
    tostring(seen_arenas[3] == true),
    tostring(seen_arenas[4] == true),
    tostring(seen_arenas[5] == true),
    rounds_seen, pups_collected))
log(string.format("[5/5] 60.0 FPS CHECK: frames=%d lag_frames=%d max_cycles=%d (%.1f%% of 29780 NTSC, arena=%d fly=%d)",
    total_frames, lag_frames, max_frame_cycles, (max_frame_cycles / 29780.0) * 100.0, worst_arena, worst_fly))

if debugger and debugger.getcyclescount then
    memory.registerexec(ADDR_WAIT_NMI, nil)
    memory.registerexec(ADDR_WAIT_NMI + 10, nil)
end

check(seen_arenas[0] and seen_arenas[1] and seen_arenas[2] and
      seen_arenas[3] and seen_arenas[4] and seen_arenas[5],
      "Did not cycle through all 6 arenas!")
check(fort_cracked_ok, "Expected COL_CRACKED tiles in Fort arena WRAM map")
check(temple_portals_ok, "Expected 2 linked Warp Portals in Temple arena")
check(pups_collected >= 1, "Expected CPU combat to collect/use TowerFall powerups")
check(rounds_seen >= 6, "Expected at least 6 rounds completed by CPU combat")
check(lag_frames == 0, "Lag frames detected: " .. lag_frames)
check(max_frame_cycles > 0 and max_frame_cycles < 29500,
    "Worst-case frame CPU cycles exceeded NTSC frame budget margin: " .. max_frame_cycles)

-- Continue 4-CPU match until STATE_MATCH_END + Award Banner triggers
for _ = 1, 7200 do
    if match_award_ok then break end
    if memory.readbyte(ADDR_STATE) == STATE_MATCH_END then
        local aw = ""
        for x = 4, 27 do aw = aw .. string.char(ppu.readbyte(0x2000 + 14 * 32 + x)) end
        if aw:find("STOMPER") or aw:find("CATCH KING") or aw:find("SHARPSHOOTER") or aw:find("TRIGGER HAPPY") or aw:find("SURVIVOR") then
            match_award_ok = true
            break
        end
    end
    step_n(1)
end
check(match_award_ok, "Expected TowerFall post-match award text in STATE_MATCH_END")

-- Verify Trials mode launch + 6 live targets via menu
if memory.readbyte(ADDR_STATE) == STATE_MATCH_END then
    tap("select", 12)
else
    step_n(3, { select = true, start = true })
    step_n(12)
end
check(memory.readbyte(ADDR_STATE) == STATE_MENU, "Expected return to menu for Trials check")
for _ = 1, 7 do tap("up", 3) end -- cursor 7 (BOTS) -> cursor 0 (MODE)
tap("right", 3) -- TEAMS
tap("right", 3) -- TRIALS
check(memory.readbyte(ADDR_MODE) == 2, "Expected MODE=TRIALS (2)")
tap("start", 85)
check(memory.readbyte(ADDR_STATE) == STATE_PLAY, "Expected STATE_PLAY in Trials mode")
check(memory.readbyte(SYM["_trials_rem"]) == 6, "Expected trials_rem=6 at start of Trials")

-- ============================================================================
-- 6. Special-Arrow Interaction Suite in ONI FORTRESS (ar=2)
-- ============================================================================
step_n(3, { select = true, start = true })
step_n(12)
check(memory.readbyte(ADDR_STATE) == STATE_MENU, "Expected return to menu for Special Arrow tests")
-- MODE (0): TRIALS (2) -> FFA (0) directly (ADVENTURE is separate on Title screen)
tap("right", 3)
check(memory.readbyte(ADDR_MODE) == 0, "Expected MODE=FFA (0)")
-- Set P1=HUMAN (from CPU), P2=HUMAN (from CPU), P3=OFF, P4=OFF, ARENA=FORT (2)
tap("down", 3); tap("left", 3)  -- P1 (row 11): CPU -> HUMAN
tap("down", 3); tap("left", 3)  -- P2 (row 12): CPU -> HUMAN
tap("down", 3); tap("right", 3) -- P3 (row 13): CPU -> OFF
tap("down", 3); tap("right", 3) -- P4 (row 14): CPU -> OFF
tap("down", 3)                  -- ARENA (row 15): currently CYCLE ALL (6) -> tap right 3 times -> FORT (2)
tap("right", 3); tap("right", 3); tap("right", 3)
check(memory.readbyte(assert(SYM["_arena_opt"])) == 2, "Expected arena_opt=FORT (2), got " .. memory.readbyte(SYM["_arena_opt"]))
tap("start", 85)
check(memory.readbyte(ADDR_STATE) == STATE_PLAY and memory.readbyte(ADDR_ARENA) == 2,
    "Expected STATE_PLAY in ONI FORTRESS (arena 2)")

local function reset_fort_actors()
    for a = 0, 7 do memory.writebyte(ADDR_A_STATE + a, 0) end
    for b = 0, 3 do memory.writebyte(ADDR_BR_TMR + b, 0) end
    memory.writebyte(ADDR_BR_CNT, 0)
    memory.writebyte(ADDR_PUP_TYPE, 0)
    memory.writebyte(ADDR_PUP_TYPE + 1, 0)
    for p = 0, 2 do
        memory.writebyte(ADDR_P_ACTIVE + p, 1)
        memory.writebyte(ADDR_P_ALIVE + p, 1)
        memory.writebyte(ADDR_P_INVULN + p, 0)
        memory.writebyte(ADDR_P_SHIELD + p, 0)
        memory.writebyte(ADDR_P_VX + p, 0)
        memory.writebyte(ADDR_P_VY + p, 0)
        memory.writebyte(ADDR_P_DRAW + p, 0)
        memory.writebyte(ADDR_P_DUCK + p, 0)
        memory.writebyte(ADDR_P_CATCH + p, 0)
        memory.writebyte(ADDR_P_DASH + p, 0)
        memory.writebyte(ADDR_P_DASH_CD + p, 0)
        memory.writebyte(ADDR_P_TAP_TMR + p, 0)
        memory.writebyte(ADDR_P_AMMO + p, 3)
        memory.writebyte(ADDR_P_SPEC_CNT + p, 0)
        memory.writebyte(ADDR_P_ARRTYP + p, 0)
    end
    -- Bystander P3 on safe ledge keeps alive_cnt >= 2 during P2 elimination tests
    memory.writebyte(ADDR_P_PX + 2, 224); memory.writebyte(ADDR_P_PY + 2, 114); memory.writebyte(ADDR_P_GND + 2, 1)
end

-- 6a. ARR_BOLT (2): zero-gravity high-speed horizontal flight past ARROW_GRAV_DELAY (spike-free middle x=80..185)
reset_fort_actors()
memory.writebyte(ADDR_P_PX, 80);  memory.writebyte(ADDR_P_PY, 210); memory.writebyte(ADDR_P_GND, 1)
memory.writebyte(ADDR_P_PX + 1, 216); memory.writebyte(ADDR_P_PY + 1, 114); memory.writebyte(ADDR_P_GND + 1, 1)
memory.writebyte(ADDR_P_ARRTYP, 2); memory.writebyte(ADDR_P_SPEC_CNT, 1)
step_n(2, { right = true, B = true }, {})
step_n(1, { right = true }, {})
step_n(14)
check(memory.readbyte(ADDR_A_STATE) == 1 and memory.readbyte(ADDR_A_KIND) == 2, string.format(
    "Expected flying ARR_BOLT (st=%d kind=%d ax=%d ay=%d ammo=%d draw=%d spec=%d)",
    memory.readbyte(ADDR_A_STATE), memory.readbyte(ADDR_A_KIND),
    memory.readbyte(ADDR_A_PX), memory.readbyte(ADDR_A_PY),
    memory.readbyte(ADDR_P_AMMO), memory.readbyte(ADDR_P_DRAW), memory.readbyte(ADDR_P_SPEC_CNT)))
check(memory.readbyte(ADDR_A_VY) == 0 and memory.readbyte(ADDR_A_PY) == 216,
    string.format("Expected ARR_BOLT zero-gravity flight (vy=%d py=%d)", memory.readbyte(ADDR_A_VY), memory.readbyte(ADDR_A_PY)))

-- 6b. ARR_DRILL (4): drills through row 12 solid wall (x=64..79, y=120..127) and sticks downstream
reset_fort_actors()
memory.writebyte(ADDR_P_PX, 40);  memory.writebyte(ADDR_P_PY, 114); memory.writebyte(ADDR_P_GND, 1)
memory.writebyte(ADDR_P_PX + 1, 216); memory.writebyte(ADDR_P_PY + 1, 114); memory.writebyte(ADDR_P_GND + 1, 1)
memory.writebyte(ADDR_P_ARRTYP, 4); memory.writebyte(ADDR_P_SPEC_CNT, 1)
step_n(2, { right = true, B = true }, {})
step_n(1, { right = true }, {})
local drill_exited = false
local drill_stuck = false
for _ = 1, 30 do
    step_n(1)
    local st = memory.readbyte(ADDR_A_STATE)
    local ax = memory.readbyte(ADDR_A_PX)
    local bn = memory.readbyte(ADDR_A_BOUNCE)
    if st == 1 and ax > 82 and bn == 0 then drill_exited = true end
    if st == 2 and ax >= 88 then drill_stuck = true break end
end
check(drill_exited and drill_stuck,
    string.format("Expected ARR_DRILL to tunnel solid wall and stick downstream (exited=%s stuck=%s)",
        tostring(drill_exited), tostring(drill_stuck)))

-- 6c. ARR_LASER (3) vs COL_CRACKED (12,8): bounces with downward normal (DIR_SE=7) AND breaks cracked block
reset_fort_actors()
local cracked_r8_c12 = ADDR_ARENA_MAP + 8 * 32 + 12
check(memory.readbyte(cracked_r8_c12) == 5, "Expected Fort (12,8) to start as COL_CRACKED (5)")
memory.writebyte(ADDR_P_PX, 88); memory.writebyte(ADDR_P_PY, 96); memory.writebyte(ADDR_P_GND, 0)
memory.writebyte(ADDR_P_PX + 1, 216); memory.writebyte(ADDR_P_PY + 1, 114); memory.writebyte(ADDR_P_GND + 1, 1)
memory.writebyte(ADDR_P_ARRTYP, 3); memory.writebyte(ADDR_P_SPEC_CNT, 1)
for _ = 1, 2 do
    memory.writebyte(ADDR_P_PX, 88); memory.writebyte(ADDR_P_PY, 96)
    memory.writebyte(ADDR_P_VX, 0);  memory.writebyte(ADDR_P_VY, 0)
    step_n(1, { up = true, right = true, B = true }, {})
end
memory.writebyte(ADDR_P_PX, 88); memory.writebyte(ADDR_P_PY, 96)
memory.writebyte(ADDR_P_VX, 0);  memory.writebyte(ADDR_P_VY, 0)
step_n(1, { up = true, right = true }, {})
local laser_bounced_se = false
for _ = 1, 12 do
    memory.writebyte(ADDR_P_PX, 88); memory.writebyte(ADDR_P_PY, 96)
    memory.writebyte(ADDR_P_VX, 0);  memory.writebyte(ADDR_P_VY, 0)
    step_n(1)
    if memory.readbyte(ADDR_A_STATE) == 1 and memory.readbyte(ADDR_A_BOUNCE) < 3 then
        if memory.readbyte(ADDR_A_DIR) == 7 then laser_bounced_se = true end -- DIR_SE=7 (vertical reflection)
        break
    end
end
check(memory.readbyte(cracked_r8_c12) == 0, "Expected ARR_LASER hit to break COL_CRACKED tile (12,8)")
check(laser_bounced_se, "Expected ARR_LASER off horizontal COL_CRACKED ceiling to reflect to DIR_SE (7), got " .. memory.readbyte(ADDR_A_DIR))

-- 6d. ARR_BOMB (1): detonates on COL_CRACKED (13,8), breaks adjacent cracked tile (13,7) above, and splash-kills P2
reset_fort_actors()
local cracked_r7_c13 = ADDR_ARENA_MAP + 7 * 32 + 13
local cracked_r8_c13 = ADDR_ARENA_MAP + 8 * 32 + 13
check(memory.readbyte(cracked_r7_c13) == 5 and memory.readbyte(cracked_r8_c13) == 5,
    "Expected Fort (13,7) & (13,8) to be COL_CRACKED before bomb test")
memory.writebyte(ADDR_P_PX, 74); memory.writebyte(ADDR_P_PY, 85); memory.writebyte(ADDR_P_GND, 0)
memory.writebyte(ADDR_P_PX + 1, 114); memory.writebyte(ADDR_P_PY + 1, 96); memory.writebyte(ADDR_P_GND + 1, 0)
memory.writebyte(ADDR_P_AMMO + 1, 0) -- no quiver drop reusing slot 0 on death
memory.writebyte(ADDR_P_ARRTYP, 1); memory.writebyte(ADDR_P_SPEC_CNT, 1)
for _ = 1, 2 do
    memory.writebyte(ADDR_P_PX, 74); memory.writebyte(ADDR_P_PY, 85); memory.writebyte(ADDR_P_VX, 0); memory.writebyte(ADDR_P_VY, 0)
    memory.writebyte(ADDR_P_PX + 1, 114); memory.writebyte(ADDR_P_PY + 1, 96); memory.writebyte(ADDR_P_VX + 1, 0); memory.writebyte(ADDR_P_VY + 1, 0)
    step_n(1, { right = true, B = true }, {})
end
memory.writebyte(ADDR_P_PX, 74); memory.writebyte(ADDR_P_PY, 85); memory.writebyte(ADDR_P_VX, 0); memory.writebyte(ADDR_P_VY, 0)
memory.writebyte(ADDR_P_PX + 1, 114); memory.writebyte(ADDR_P_PY + 1, 96); memory.writebyte(ADDR_P_VX + 1, 0); memory.writebyte(ADDR_P_VY + 1, 0)
step_n(1, { right = true }, {})
local bomb_detonated = false
for _ = 1, 14 do
    memory.writebyte(ADDR_P_PY, 85); memory.writebyte(ADDR_P_VY, 0)
    memory.writebyte(ADDR_P_PX + 1, 114); memory.writebyte(ADDR_P_PY + 1, 96); memory.writebyte(ADDR_P_VX + 1, 0); memory.writebyte(ADDR_P_VY + 1, 0)
    step_n(1)
    if memory.readbyte(ADDR_A_STATE) == 0 and memory.readbyte(ADDR_P_ALIVE + 1) == 0 then
        bomb_detonated = true
        break
    end
end
check(bomb_detonated, string.format(
    "Expected ARR_BOMB to detonate on cracked wall and splash-kill P2 (ast=%d ax=%d ay=%d p2_alive=%d r8c13=%d r7c13=%d)",
    memory.readbyte(ADDR_A_STATE), memory.readbyte(ADDR_A_PX), memory.readbyte(ADDR_A_PY),
    memory.readbyte(ADDR_P_ALIVE + 1), memory.readbyte(cracked_r8_c13), memory.readbyte(cracked_r7_c13)))
check(memory.readbyte(cracked_r8_c13) == 0 and memory.readbyte(cracked_r7_c13) == 0,
    "Expected ARR_BOMB blast to break both (13,8) and (13,7) above")

-- 6e. ARR_BRAMBLE (5): spawns active bramble hazard on impact & kills P2 on contact (solid middle floor x=96..159)
reset_fort_actors()
memory.writebyte(ADDR_P_PX, 120); memory.writebyte(ADDR_P_PY, 210); memory.writebyte(ADDR_P_GND, 1)
memory.writebyte(ADDR_P_PX + 1, 146); memory.writebyte(ADDR_P_PY + 1, 210); memory.writebyte(ADDR_P_GND + 1, 1)
memory.writebyte(ADDR_P_ARRTYP, 5); memory.writebyte(ADDR_P_SPEC_CNT, 1)
step_n(2, { down = true, B = true }, {})
step_n(1, { down = true }, {})
step_n(6)
check(memory.readbyte(ADDR_BR_CNT) >= 1, string.format(
    "Expected ARR_BRAMBLE impact to spawn active bramble hazard (gst=%d br_cnt=%d br_tmr=%d ast=%d ak=%d ax=%d ay=%d spec=%d ammo=%d)",
    memory.readbyte(ADDR_STATE), memory.readbyte(ADDR_BR_CNT), memory.readbyte(ADDR_BR_TMR),
    memory.readbyte(ADDR_A_STATE), memory.readbyte(ADDR_A_KIND),
    memory.readbyte(ADDR_A_PX), memory.readbyte(ADDR_A_PY),
    memory.readbyte(ADDR_P_SPEC_CNT), memory.readbyte(ADDR_P_AMMO)))
for _ = 1, 20 do
    if memory.readbyte(ADDR_P_ALIVE + 1) == 0 then break end
    step_n(1, {}, { left = true })
end
check(memory.readbyte(ADDR_P_ALIVE + 1) == 0, "Expected P2 walking into spawned bramble hazard to be eliminated")
log("[6] SPECIAL ARROWS: bolt=OK drill=OK laser_vs_cracked=OK bomb_splash=OK bramble_kill=OK")

-- ============================================================================
-- 7. Adventure Mode: Sidescrolling Parkour, 3-HP System, Enemies & End Bosses
-- ============================================================================
-- FCEUX caps the main chunk at 200 locals; the adventure section owns many,
-- so it lives in its own function.
local function test_adventure()
local ADV_BASE      = 0x7C00
-- AdvState offsets: every value below is verified against src/game.h by
-- tools/check_adv_offsets.py (make test runs it first).
local OFF_PX        = 0
local OFF_PY        = 2
local OFF_CAM_X     = 4
local OFF_CAM_Y     = 6
local OFF_HP        = 12
local OFF_STAGE     = 14
local OFF_CLEAR     = 15
local OFF_BOSS_LOCK = 16
local OFF_BOSS_ACTIVE = 17
local OFF_BOSS_TYPE = 18
local OFF_BOSS_HP   = 19
local OFF_BOSS_INV  = 21
local OFF_BOSS_TMR  = 23
local OFF_BOSS_X    = 24
local OFF_BOSS_Y    = 26
local OFF_LAST_CAM_COL = 31
local OFF_EN_TYPE   = 36
local OFF_EN_X      = 46
local OFF_EN_Y      = 66
local OFF_EN_VX     = 86
local OFF_EN_TMR    = 116
local OFF_AH_ACTIVE = 166
local OFF_AH_X      = 170
local OFF_AH_Y      = 178
local OFF_AH_VX     = 186
local OFF_AH_MINX   = 190
local OFF_AH_MAXX   = 198
local OFF_CRACK_CNT = 236
local OFF_CRACK_C   = 237
local OFF_CRACK_R   = 245
local OFF_COLS      = 253
local OFF_ROWS      = 254
local OFF_BOSS_COL  = 255
local OFF_BOSS_CAM  = 256
local OFF_BOSS_GND  = 258
local OFF_BOSS_FLOOR_Y = 260
local OFF_CHK_X     = 264
local OFF_CHK_Y     = 266
local OFF_CHK_HIT   = 268
local OFF_CHK2_X    = 270
local OFF_CHK2_Y    = 272
local OFF_ZONE      = 274
local OFF_HAS_PORTAL = 275
local function read_u16(addr)
    return memory.readbyte(addr) + memory.readbyte(addr + 1) * 256
end
local function write_u16(addr, val)
    memory.writebyte(addr, val % 256)
    memory.writebyte(addr + 1, math.floor(val / 256))
end

step_n(3, { select = true, start = true })
step_n(12)
check(memory.readbyte(ADDR_STATE) == STATE_MENU, "Expected return to Multiplayer setup for Adventure switch")
-- Back to Title (B), select ADVENTURE MODE (UP -> START), verify Adventure setup screen, then launch Stage 1
tap("B", 8)
check(memory.readbyte(ADDR_STATE) == STATE_TITLE, "Expected STATE_TITLE after pressing B in menu")
tap("up", 6)
check(ppu.readbyte(0x2000 + 14 * 32 + 7) == 0x03, "Expected title cursor back on ADVENTURE MODE row 14")
tap("start", 8)
check(memory.readbyte(ADDR_STATE) == STATE_MENU and memory.readbyte(ADDR_MODE) == 3,
    "Expected Adventure Setup menu (MODE=ADVENTURE) after selecting ADVENTURE MODE")
local adv_st = ""
for i = 0, 6 do adv_st = adv_st .. string.char(ppu.readbyte(0x2000 + 11 * 32 + 19 + i)) end
check(adv_st == "STAGE 1", "Expected STAGE row to show 'STAGE 1' in Adventure setup, got '" .. adv_st .. "'")
local adv_br_lbl = ""
for i = 0, 9 do adv_br_lbl = adv_br_lbl .. string.char(ppu.readbyte(0x2000 + 15 * 32 + 8 + i)) end
check(adv_br_lbl == "BOSS RUSH:", "Expected 'BOSS RUSH:' row below GODMODE in Adventure setup, got '" .. adv_br_lbl .. "'")
local adv_br_val = ""
for i = 0, 2 do adv_br_val = adv_br_val .. string.char(ppu.readbyte(0x2000 + 15 * 32 + 19 + i)) end
check(adv_br_val == "NO ", "Expected BOSS RUSH default OFF ('NO '), got '" .. adv_br_val .. "'")
check(memory.readbyte(SYM["_adv_boss_rush"]) == 0, "Expected _adv_boss_rush=0 by default")
save_shot("screenshots/adv_menu.png")
tap("start", 10)
for _ = 1, 360 do
    if memory.readbyte(ADDR_STATE) == STATE_PLAY then break end
    step_n(1)
end
check(memory.readbyte(ADDR_STATE) == STATE_PLAY, string.format(
    "Expected STATE_PLAY in Adventure Stage 1 (state=%d mode=%d st_tmr=%d fcnt=%d)",
    memory.readbyte(ADDR_STATE), memory.readbyte(ADDR_MODE),
    memory.readbyte(SYM["_state_timer"]), memory.readbyte(SYM["_frame_cnt"])))
check(memory.readbyte(ADV_BASE + OFF_HP) == 3, "Expected starting Adventure HP=3")
check(memory.readbyte(ADV_BASE + OFF_STAGE) == 0, "Expected starting Adventure Stage=0 (Stage 1)")
-- Verify Sprite 0 split trigger at OAM[0..3]
check(memory.readbyte(ADDR_OAM_BUF + 0) == 15 and memory.readbyte(ADDR_OAM_BUF + 1) == 0x46 and
      memory.readbyte(ADDR_OAM_BUF + 2) == 0x23 and memory.readbyte(ADDR_OAM_BUF + 3) == 8,
    "Expected Sprite 0 split bar at OAM[0..3] (y=15, tile=0x46, attr=0x23, x=8)")

-- 7a. Verify Wanyudo 16x16 rolling wheel enemy OAM + screenshot, then shoot it on its platform
local ex0 = read_u16(ADV_BASE + OFF_EN_X)
local ey0 = read_u16(ADV_BASE + OFF_EN_Y)
write_u16(ADV_BASE + OFF_PX, ex0 - 28)
write_u16(ADV_BASE + OFF_PY, ey0 - 6)
memory.writebyte(ADDR_P_VX, 0); memory.writebyte(ADDR_P_VY, 0); memory.writebyte(ADDR_P_GND, 1)
-- Let camera scroll onto Wanyudo 0's platform (ex0=304) so it is visible on screen
for _ = 1, 50 do
    write_u16(ADV_BASE + OFF_PX, ex0 - 28)
    write_u16(ADV_BASE + OFF_PY, ey0 - 6)
    memory.writebyte(ADDR_P_GND, 1)
    memory.writebyte(ADDR_P_INVULN, 0)
    step_n(1)
    if read_u16(ADV_BASE + OFF_CAM_X) + 220 >= ex0 then break end
end
local wy_oam = 0
for e = 0, 63 do
    if memory.readbyte(ADDR_OAM_BUF + e * 4) < 240 then
        local t = memory.readbyte(ADDR_OAM_BUF + e * 4 + 1)
        if t >= 0x60 and t <= 0x6F then wy_oam = wy_oam + 1 end
    end
end
check(wy_oam >= 4, string.format("Expected 16x16 Wanyudo enemy OAM tiles (got %d)", wy_oam))
save_shot("screenshots/adventure_wanyudo.png")
write_u16(ADV_BASE + OFF_PX, ex0 - 16)
write_u16(ADV_BASE + OFF_PY, ey0 - 4)
memory.writebyte(ADDR_P_INVULN, 20)
local dbg_lag = 0
step_n(1, { right = true }); if emu.lagged() then dbg_lag = dbg_lag + 1 end
for _ = 1, 2 do step_n(1, { B = true }); if emu.lagged() then dbg_lag = dbg_lag + 1 end end
for _ = 1, 20 do step_n(1, {}); if emu.lagged() then dbg_lag = dbg_lag + 1 end end
check(memory.readbyte(ADV_BASE + OFF_EN_TYPE) == 0, string.format(
    "Expected intro EN_SLIME 0 eliminated by arrow (lag=%d fcnt=%d en0=%d ex=%d ey=%d ast=%d awx=%d apy=%d ammo=%d)",
    dbg_lag, memory.readbyte(SYM["_frame_cnt"]),
    memory.readbyte(ADV_BASE + OFF_EN_TYPE), read_u16(ADV_BASE + OFF_EN_X), read_u16(ADV_BASE + OFF_EN_Y),
    memory.readbyte(ADDR_A_STATE), read_u16(SYM["_adv_ax"]), memory.readbyte(ADDR_A_PY),
    memory.readbyte(ADDR_P_AMMO)))

-- 7a2. Verify wall-slide slow speed + smoke puff + straight-up vs bounce-right wall-jump
-- Locate a 4+ tile tall solid wall column with empty space immediately to its right (c+1)
local ADDR_PT_TMR  = assert(SYM["_pt_tmr"])
local ADDR_PT_TILE = assert(SYM["_pt_tile"])
local rb0 = memory.readbyte(SYM["_adv_rbounds"] + 0)
local rb1 = memory.readbyte(SYM["_adv_rbounds"] + 1)
local rb2 = memory.readbyte(SYM["_adv_rbounds"] + 2)
local custom_chr = memory.readbyte(SYM["_adv_custom_chr"])
local function is_solid_tile(t)
    if custom_chr ~= 0 and t >= 0x60 and t < rb0 then return true end
    return (t >= 0x10 and t <= 0x12) or (t >= 0x16 and t <= 0x1E and t ~= 0x18)
end
local wall_c, wall_r = nil, nil
for c = 0, 200 do
    for r = 2, 18 do
        if is_solid_tile(memory.readbyte(0x6000 + r * 256 + c)) and
           is_solid_tile(memory.readbyte(0x6000 + (r + 1) * 256 + c)) and
           is_solid_tile(memory.readbyte(0x6000 + (r + 2) * 256 + c)) and
           is_solid_tile(memory.readbyte(0x6000 + (r + 3) * 256 + c)) and
           memory.readbyte(0x6000 + r * 256 + c + 1) == 0 and
           memory.readbyte(0x6000 + (r + 1) * 256 + c + 1) == 0 and
           memory.readbyte(0x6000 + (r + 2) * 256 + c + 1) == 0 and
           memory.readbyte(0x6000 + (r + 3) * 256 + c + 1) == 0 then
            wall_c, wall_r = c, r
            break
        end
    end
    if wall_c ~= nil then break end
end
check(wall_c ~= nil, "Expected a 4-tile solid wall column in Stage 1 for wall-slide test")
local wall_px = (wall_c + 1) * 8
local wall_py = 24 + (wall_r + 1) * 8
write_u16(ADV_BASE + OFF_PX, wall_px)
write_u16(ADV_BASE + OFF_PY, wall_py)
memory.writebyte(ADDR_P_GND, 0)
memory.writebyte(ADDR_P_VX, 0)
memory.writebyte(ADDR_P_VY, 24)
memory.writebyte(ADDR_P_INVULN, 40)
local saw_puff = false
for _ = 1, 10 do
    step_n(1, { left = true })
    for pi = 0, 5 do
        if memory.readbyte(ADDR_PT_TMR + pi) > 0 and memory.readbyte(ADDR_PT_TILE + pi) == 0x32 then
            saw_puff = true
        end
    end
end
local slide_vy = memory.readbytesigned(ADDR_P_VY)
check(slide_vy > 0 and slide_vy <= 10, "Expected slow wall-slide vy <= 10, got " .. slide_vy)
check(saw_puff, "Expected smoke puff particle during wall-slide")
-- Jump while holding LEFT -> climbs mostly straight up (keeps hugging wall)
step_n(1, { left = true, A = true })
local up_vy = memory.readbytesigned(ADDR_P_VY)
local up_vx = memory.readbytesigned(ADDR_P_VX)
check(up_vy < -40 and up_vx <= 10, string.format("Expected straight-up wall jump (vy=%d vx=%d)", up_vy, up_vx))
-- Latch back onto wall, then hold RIGHT + jump -> kicks diagonally right
step_n(8, { left = true })
write_u16(ADV_BASE + OFF_PX, wall_px)
write_u16(ADV_BASE + OFF_PY, wall_py); memory.writebyte(ADDR_P_GND, 0); memory.writebyte(ADDR_P_VY, 10)
step_n(2, { left = true })
step_n(1, { right = true, A = true })
local kick_vx = memory.readbytesigned(ADDR_P_VX)
check(kick_vx >= 25, "Expected bounce-right wall-jump vx >= 25, got " .. kick_vx)
-- Restore P1 onto start terrace cleanly for sidescrolling test
local start_py = 186
for r = 4, 24 do
    if is_solid_tile(memory.readbyte(0x6000 + r * 256 + 5)) then
        start_py = 24 + r * 8 - 14
        break
    end
end
write_u16(ADV_BASE + OFF_PX, 40)
write_u16(ADV_BASE + OFF_PY, start_py)
memory.writebyte(ADDR_P_VX, 0); memory.writebyte(ADDR_P_VY, 0)
memory.writebyte(ADDR_P_GND, 1)

-- 7b. Run & jump right to verify sidescrolling camera & nametable streaming
local adv_lag = 0
for _ = 1, 160 do
    local wx = read_u16(ADV_BASE + OFF_PX)
    if wx >= 280 then break end
    local btn = { right = true }
    if (memory.readbyte(SYM["_frame_cnt"]) % 24) < 10 then btn.A = true end
    memory.writebyte(ADDR_P_INVULN, 20)
    step_n(1, btn)
    if emu.lagged() then adv_lag = adv_lag + 1 end
end
local cam1 = read_u16(ADV_BASE + OFF_CAM_X)
local lcol = memory.readbyte(ADV_BASE + OFF_LAST_CAM_COL)
check(cam1 > 100 and lcol > 12, string.format("Expected Adventure sidescrolling (cam_x=%d last_col=%d)", cam1, lcol))
check(adv_lag == 0, "Expected 0 lag frames during Adventure sidescrolling, got " .. adv_lag)
save_shot("screenshots/adventure1.png")

-- 7c. Verify 3-HP damage system: hurt 1 -> hurt 2 -> hurt 3 (death + Stage retry)
-- Locate the first spike/hazard tile (0x14 '^', 0x15 'v', or custom [rb1..rb2-1]) in Stage 1's WRAM arena_map ($6000 + r*256 + c)
local spk_x, spk_y = nil, nil
for r = 1, 25 do
    for c = 2, 160 do
        local t = memory.readbyte(0x6000 + r * 256 + c)
        if t == 0x14 or t == 0x15 or (custom_chr ~= 0 and t >= rb1 and t < rb2) then
            spk_x = c * 8
            spk_y = 24 + r * 8 - 12
            break
        end
    end
    if spk_x ~= nil then break end
end
check(spk_x ~= nil, "Expected at least one spike tile in Stage 1 for 3-HP damage test")
memory.writebyte(ADV_BASE + OFF_HP, 3)
write_u16(ADV_BASE + OFF_PX, spk_x)
write_u16(ADV_BASE + OFF_PY, spk_y)
memory.writebyte(ADDR_P_VX, 0); memory.writebyte(ADDR_P_VY, 0)
memory.writebyte(ADDR_P_GND, 1)
memory.writebyte(ADDR_P_SHIELD, 0)
memory.writebyte(ADDR_P_INVULN, 0)
memory.writebyte(assert(SYM["_p_jbuf"]), 0)
step_n(2)
check(memory.readbyte(ADV_BASE + OFF_HP) == 2 and memory.readbyte(ADDR_P_ALIVE) == 1,
    "Expected 1st spike hurt to reduce HP 3->2 while staying alive, got hp=" .. memory.readbyte(ADV_BASE + OFF_HP))
-- 2nd hit
write_u16(ADV_BASE + OFF_PX, spk_x); write_u16(ADV_BASE + OFF_PY, spk_y)
memory.writebyte(ADDR_P_VX, 0); memory.writebyte(ADDR_P_VY, 0)
memory.writebyte(ADDR_P_GND, 1); memory.writebyte(ADDR_P_INVULN, 0)
step_n(2)
check(memory.readbyte(ADV_BASE + OFF_HP) == 1 and memory.readbyte(ADDR_P_ALIVE) == 1,
    "Expected 2nd spike hurt to reduce HP 2->1 while staying alive, got hp=" .. memory.readbyte(ADV_BASE + OFF_HP))
-- 3rd hit -> fatal!
write_u16(ADV_BASE + OFF_PX, spk_x); write_u16(ADV_BASE + OFF_PY, spk_y)
memory.writebyte(ADDR_P_VX, 0); memory.writebyte(ADDR_P_VY, 0)
memory.writebyte(ADDR_P_GND, 1); memory.writebyte(ADDR_P_INVULN, 0)
step_n(2)
check(memory.readbyte(ADV_BASE + OFF_HP) == 0 and memory.readbyte(ADDR_P_ALIVE) == 0,
    "Expected 3rd hurt to eliminate player (hp=0, alive=0)")

-- Wait out trade_tmr (40f) + TRY AGAIN! (55f) + STAGE 1 banner (50f) -> STATE_PLAY
step_n(50)
for _ = 1, 360 do
    if memory.readbyte(ADDR_STATE) == STATE_PLAY then break end
    step_n(1)
end
check(memory.readbyte(ADDR_STATE) == STATE_PLAY and memory.readbyte(ADV_BASE + OFF_HP) == 3,
    string.format("Expected Adventure stage retry with HP restored to 3 (state=%d hp=%d stg=%d cam=%d alive=%d)",
        memory.readbyte(ADDR_STATE), memory.readbyte(ADV_BASE + OFF_HP),
        memory.readbyte(ADV_BASE + OFF_STAGE), read_u16(ADV_BASE + OFF_CAM_X), memory.readbyte(ADDR_P_ALIVE)))

-- 7c2. Verify Mid-Level Checkpoint Flag raises on passing & persists across death retry!
local chk_x = read_u16(ADV_BASE + OFF_CHK_X)
local chk_y = memory.readbyte(ADV_BASE + OFF_CHK_Y)
check(chk_x > 80 and memory.readbyte(ADV_BASE + OFF_CHK_HIT) == 0,
    string.format("Expected Stage 1 checkpoint unhit (x=%d hit=%d)", chk_x, memory.readbyte(ADV_BASE + OFF_CHK_HIT)))
write_u16(ADV_BASE + OFF_PX, chk_x - 24)
write_u16(ADV_BASE + OFF_CAM_X, chk_x - 104)
memory.writebyte(ADV_BASE + OFF_LAST_CAM_COL, math.floor((chk_x - 104) / 8))
write_u16(ADV_BASE + OFF_PY, chk_y); memory.writebyte(ADDR_P_GND, 1); memory.writebyte(ADDR_P_INVULN, 40)
for _ = 1, 30 do
    step_n(1, { right = true })
    if memory.readbyte(ADV_BASE + OFF_CHK_HIT) == 1 then break end
end
step_n(14)
check(memory.readbyte(ADV_BASE + OFF_CHK_HIT) == 1, "Expected Stage 1 checkpoint flag raised on passing")
-- Die after reaching checkpoint -> verify retry respawns AT checkpoint (not x=24) with flag raised!
memory.writebyte(ADV_BASE + OFF_HP, 1)
write_u16(ADV_BASE + OFF_PX, spk_x); write_u16(ADV_BASE + OFF_PY, spk_y); memory.writebyte(ADDR_P_GND, 1); memory.writebyte(ADDR_P_INVULN, 0)
step_n(2)
check(memory.readbyte(ADDR_P_ALIVE) == 0, "Expected fatal hit after checkpoint")
step_n(50)
for _ = 1, 360 do
    if memory.readbyte(ADDR_STATE) == STATE_PLAY then break end
    step_n(1)
end
check(memory.readbyte(ADDR_STATE) == STATE_PLAY and read_u16(ADV_BASE + OFF_PX) == chk_x and memory.readbyte(ADV_BASE + OFF_CHK_HIT) == 1,
    string.format("Expected respawn at checkpoint x=%d hit=1 (got x=%d hit=%d)", chk_x, read_u16(ADV_BASE + OFF_PX), memory.readbyte(ADV_BASE + OFF_CHK_HIT)))
step_n(2)
save_shot("screenshots/adventure_checkpoint.png")

-- 7d. Enter Boss 1 Chamber (Tengu Warden, 6 HP), verify lock & defeat Boss 1 -> Stage 2
write_u16(ADV_BASE + OFF_PX, 1808)
write_u16(ADV_BASE + OFF_PY, 178)
memory.writebyte(ADDR_P_GND, 1)
for _ = 1, 280 do
    memory.writebyte(ADDR_P_INVULN, 20)
    step_n(1, { right = true })
    if memory.readbyte(ADV_BASE + OFF_BOSS_LOCK) == 1 and read_u16(ADV_BASE + OFF_CAM_X) == 1728 then break end
end
check(memory.readbyte(ADV_BASE + OFF_BOSS_LOCK) == 1 and read_u16(ADV_BASE + OFF_CAM_X) == 1728,
    string.format("Expected Boss 1 chamber lock at cam_x=1728 (lock=%d cam=%d)",
        memory.readbyte(ADV_BASE + OFF_BOSS_LOCK), read_u16(ADV_BASE + OFF_CAM_X)))
memory.writebyte(ADDR_P_INVULN, 0)
step_n(2)
save_shot("screenshots/adventure_boss1.png")

-- Verify Pause -> Resume in Adventure Mode draws banner in scrolled viewport, hides gameplay sprites, and keeps Sprite 0 intact
tap("start", 8)
check(memory.readbyte(ADDR_STATE) == STATE_PAUSED, "Expected STATE_PAUSED on START in Adventure Mode")
-- Boss 1 is at cam_x=1728 (tile 216 -> col 24 in NT-A; 24+13=37 -> col 5 in NAMETABLE_B $2400): "PAUSED" starts at col 5, row 13
check(ppu.readbyte(0x2400 + 13 * 32 + 5) == string.byte("P"),
    string.format("Expected 'PAUSED' banner in NAMETABLE_B at cam_x=1728, got $%02X", ppu.readbyte(0x2400 + 13 * 32 + 5)))
check(memory.readbyte(ADDR_OAM_BUF + 1) == 0x46 and memory.readbyte(ADDR_OAM_BUF + 4) == 0xFF,
    string.format("Expected Sprite 0 active and gameplay sprites hidden during pause (oam1=%02X oam4=%02X)",
        memory.readbyte(ADDR_OAM_BUF + 1), memory.readbyte(ADDR_OAM_BUF + 4)))
step_n(6)
tap("start", 12)
check(memory.readbyte(ADDR_STATE) == STATE_PLAY,
    string.format("Expected STATE_PLAY on resume from Adventure pause (state=%d oam=%d,%02X)",
        memory.readbyte(ADDR_STATE), memory.readbyte(ADDR_OAM_BUF), memory.readbyte(ADDR_OAM_BUF + 1)))

-- Verify HUD Palette 3 ($F low nibble in $23C0..$23C7) survived wrapping past col 64!
for ac = 0, 7 do
    local aval = ppu.readbyte(0x23C0 + ac)
    check((aval % 16) == 15, string.format("Expected HUD attr $23C%d low nibble $F after wrap scroll, got $%02X", ac, aval))
end

-- Verify Boss-room ceiling-stuck arrows auto-refund so player never soft-locks ammo
for a = 0, 7 do memory.writebyte(ADDR_A_STATE + a, 0) end
write_u16(ADV_BASE + OFF_BOSS_X, 1900)
write_u16(ADV_BASE + OFF_BOSS_Y, 84)
write_u16(ADV_BASE + OFF_PX, 1756)
write_u16(ADV_BASE + OFF_PY, 178); memory.writebyte(ADDR_P_GND, 1); memory.writebyte(ADDR_P_AMMO, 3)
for _ = 1, 3 do
    memory.writebyte(ADDR_P_INVULN, 20)
    step_n(2, { up = true, B = true })
    step_n(2, { up = true })
end
step_n(24, {})
check(memory.readbyte(ADDR_P_AMMO) == 0, "Expected 0 ammo after shooting 3 ceiling arrows, got " .. memory.readbyte(ADDR_P_AMMO))
for _ = 1, 360 do
    memory.writebyte(ADDR_P_INVULN, 20)
    step_n(1)
    if memory.readbyte(ADDR_P_AMMO) >= 3 then break end
end
check(memory.readbyte(ADDR_P_AMMO) == 3, "Expected stuck ceiling arrows to auto-refund to 3 ammo, got " .. memory.readbyte(ADDR_P_AMMO))

-- Verify adv_fire_arrow stuck-arrow recycle refunds player ammo when pool is full
memory.writebyte(ADDR_P_AMMO, 2)
for a = 0, 7 do
    if a == 0 then
        memory.writebyte(ADDR_A_STATE + a, 2) -- ARROW_STUCK
        memory.writebyte(SYM["_a_owner"] + a, 0)
        memory.writebyte(SYM["_a_age"] + a, 20)
        write_u16(SYM["_adv_ax"] + a * 2, 1760)
        write_u16(SYM["_adv_ay"] + a * 2, 180)
        memory.writebyte(ADDR_A_PY + a, 180)
    else
        memory.writebyte(ADDR_A_STATE + a, 1) -- ARROW_FLYING
        memory.writebyte(SYM["_a_owner"] + a, 4)
        memory.writebyte(SYM["_a_kind"] + a, 2) -- ARR_BOLT: no gravity, deterministic drift
        memory.writebyte(SYM["_a_age"] + a, 0)
        write_u16(SYM["_adv_ax"] + a * 2, 1780)
        write_u16(SYM["_adv_ay"] + a * 2, 150) -- open chamber air: survives without terrain-freeing
        memory.writebyte(ADDR_A_PY + a, 60)
        memory.writebyte(SYM["_a_vx"] + a, 0)
        memory.writebyte(SYM["_a_vy"] + a, 0)
    end
end
memory.writebyte(ADV_BASE + OFF_BOSS_TMR, 0) -- trigger boss shot immediately on next frame
memory.writebyte(ADDR_P_INVULN, 20)
step_n(2)
check(memory.readbyte(ADDR_P_AMMO) == 3,
    "Expected recycling oldest stuck player arrow on full MAX_ARROWS to refund ammo 2->3, got " .. memory.readbyte(ADDR_P_AMMO))
for a = 0, 7 do memory.writebyte(ADDR_A_STATE + a, 0) end
memory.writebyte(ADDR_P_AMMO, 3)

-- Verify no ammo is spent when all MAX_ARROWS slots are busy flying
memory.writebyte(ADDR_P_AMMO, 2)
for a = 0, 7 do
    memory.writebyte(ADDR_A_STATE + a, 1) -- ARROW_FLYING
    memory.writebyte(SYM["_a_owner"] + a, 4)
    memory.writebyte(SYM["_a_kind"] + a, 2) -- ARR_BOLT: no gravity, deterministic drift
    memory.writebyte(SYM["_a_age"] + a, 0)
    write_u16(SYM["_adv_ax"] + a * 2, 1780)
    write_u16(SYM["_adv_ay"] + a * 2, 150) -- open chamber air: survives without terrain-freeing
    memory.writebyte(ADDR_A_PY + a, 60)
    memory.writebyte(SYM["_a_vx"] + a, 0)
    memory.writebyte(SYM["_a_vy"] + a, 0)
end
memory.writebyte(ADDR_P_INVULN, 20)
step_n(2, { up = true, B = true })
step_n(1, { up = true })
check(memory.readbyte(ADDR_P_AMMO) == 2,
    "Expected no ammo lost when all 8 arrow slots are busy flying, got " .. memory.readbyte(ADDR_P_AMMO))
for a = 0, 7 do memory.writebyte(ADDR_A_STATE + a, 0) end
memory.writebyte(ADDR_P_AMMO, 3)

-- Aim and shoot Boss 1 down cleanly
local boss1_cleared = false
for _ = 1, 240 do
    local bx = read_u16(ADV_BASE + OFF_BOSS_X)
    local by = read_u16(ADV_BASE + OFF_BOSS_Y)
    -- Align below boss and fire UP (or straight if level) with 3-ammo refills
    write_u16(ADV_BASE + OFF_PX, bx + 12)
    write_u16(ADV_BASE + OFF_PY, 178); memory.writebyte(ADDR_P_GND, 1); memory.writebyte(ADDR_P_INVULN, 20)
    memory.writebyte(ADDR_P_AMMO, 3)
    memory.writebyte(ADV_BASE + OFF_BOSS_INV, 0)
    step_n(2, { up = true, B = true })
    step_n(1, { up = true })
    step_n(10)
    if memory.readbyte(ADV_BASE + OFF_CLEAR) == 1 then
        boss1_cleared = true
        break
    end
end
check(boss1_cleared, "Expected Boss 1 (Daitengu) defeated (adv.clear=1)")

-- Wait for Stage 1 Clear -> verify clean banner (OAM cleared & NAMETABLE_A arena cleared), then Stage 2 (ONI BAMBOO HILLS)
local saw_stage_clear_banner = false
for _ = 1, 360 do
    if memory.readbyte(ADDR_STATE) == STATE_ROUND_END and not saw_stage_clear_banner then
        saw_stage_clear_banner = true
        step_n(2)
        check(memory.readbyte(ADDR_OAM_BUF) == 0xFF,
            "Expected OAM cleared on STAGE CLEAR banner, got oam0=" .. memory.readbyte(ADDR_OAM_BUF))
        check(ppu.readbyte(0x2000 + 13 * 32 + 10) == string.byte("S") and ppu.readbyte(0x2000 + 4 * 32 + 2) == 0,
            string.format("Expected clean NAMETABLE_A around STAGE CLEAR banner (txt=%02X bg=%02X)",
                ppu.readbyte(0x2000 + 13 * 32 + 10), ppu.readbyte(0x2000 + 4 * 32 + 2)))
    end
    if memory.readbyte(ADDR_STATE) == STATE_PLAY and memory.readbyte(ADV_BASE + OFF_STAGE) == 1 then break end
    step_n(1)
end
check(saw_stage_clear_banner, "Expected STATE_ROUND_END STAGE CLEAR banner after Boss 1 defeat")
check(memory.readbyte(ADDR_STATE) == STATE_PLAY and memory.readbyte(ADV_BASE + OFF_STAGE) == 1 and memory.readbyte(ADV_BASE + OFF_HP) == 3,
    string.format("Expected transition to Adventure Stage 2 (ONI BAMBOO HILLS) with HP=3 (st=%d stg=%d z=%d hp=%d)",
        memory.readbyte(ADDR_STATE), memory.readbyte(ADV_BASE + OFF_STAGE),
        memory.readbyte(ADV_BASE + OFF_ZONE), memory.readbyte(ADV_BASE + OFF_HP)))

-- 7e. Systematic scroll + NMI Sprite-0 split + VRAM integrity sweep for any
-- flat or 128x52 2D-hybrid zone (guards against missed splits on lag frames
-- and nametable wrap/streaming corruption across regenerated levels).
local function check_zone_scroll_integrity(full_sweep)
    if memory.readbyte(ADV_BASE + OFF_BOSS_LOCK) ~= 0 then return end
    local stg = memory.readbyte(ADV_BASE + OFF_STAGE)
    local zn = memory.readbyte(ADV_BASE + OFF_ZONE)
    local cols = memory.readbyte(ADV_BASE + OFF_COLS)
    local rows = memory.readbyte(ADV_BASE + OFF_ROWS)
    local has_p = memory.readbyte(ADV_BASE + OFF_HAS_PORTAL)
    local bcol = memory.readbyte(ADV_BASE + OFF_BOSS_COL)
    local vseq_a = assert(SYM["_adv_vram_seq"])
    local vack_a = assert(SYM["_adv_vram_ack"])
    local max_px = (has_p == 1) and ((cols - 20) * 8) or ((bcol > 8 and (bcol - 6) * 8) or ((cols - 36) * 8))

    if rows <= 26 then
        local w2005, missed, mism = 0, 0, 0
        local first_mism = ""
        memory.registerwrite(0x2005, 1, function() w2005 = w2005 + 1 end)
        local nframes = full_sweep and 440 or 96
        for f = 1, nframes do
            local px = read_u16(ADV_BASE + OFF_PX)
            if px + 4 < max_px then
                write_u16(ADV_BASE + OFF_PX, px + 4)
            end
            write_u16(ADV_BASE + OFF_PY, 110)
            memory.writebyte(ADDR_P_VY, 0)
            memory.writebyte(ADDR_P_GND, 1)
            memory.writebyte(ADDR_P_INVULN, 20)
            local btn = { right = true }
            if (f % 16) == 0 then btn.B = true end
            w2005 = 0
            step_n(1, btn)
            if w2005 < 4 then missed = missed + 1 end
            if stg == 2 and zn == 1 and not _G._tengu_en_saved then
                local tgo = 0
                for e = 0, 63 do
                    if memory.readbyte(ADDR_OAM_BUF + e * 4) < 240 then
                        local t = memory.readbyte(ADDR_OAM_BUF + e * 4 + 1)
                        if t >= 0x70 and t <= 0x7F then tgo = tgo + 1 end
                    end
                end
                if tgo >= 4 then
                    save_shot("screenshots/adventure_tengu_enemy.png")
                    _G._tengu_en_saved = true
                end
            end
            if (f % 32 == 0 or f == nframes) and memory.readbyte(vseq_a) == memory.readbyte(vack_a)
                and memory.readbyte(ADV_BASE + OFF_CRACK_CNT) == 0 then
                local c0 = math.floor(read_u16(ADV_BASE + OFF_CAM_X) / 8)
                for c = c0, math.min(c0 + 31, cols - 1) do
                    local nt = ((c % 64) >= 32) and 0x2400 or 0x2000
                    local nc = c % 32
                    for r = 0, 25 do
                        local want = memory.readbyte(0x6000 + r * 256 + c)
                        local got = ppu.readbyte(nt + (r + 3) * 32 + nc)
                        if got ~= want then
                            mism = mism + 1
                            if first_mism == "" then
                                first_mism = string.format("f=%d c=%d r=%d want=%02X got=%02X", f, c, r, want, got)
                            end
                        end
                    end
                end
            end
            if read_u16(ADV_BASE + OFF_PX) + 4 >= max_px then break end
        end
        memory.registerwrite(0x2005, 1, nil)
        step_n(1) -- release D-pad/B after sweep
        check(missed == 0, string.format("Stage %d zone %d missed %d flat NMI Sprite-0 splits during scroll", stg + 1, zn, missed))
        check(mism == 0, string.format("Stage %d zone %d VRAM mismatch during flat scroll: %d (%s)", stg + 1, zn, mism, first_mism))
        if stg == 2 and zn == 1 then
            check(_G._tengu_en_saved == true, "Expected 16x16 Flying Tengu enemy OAM tiles (0x70..0x7F) on Stage 3")
        end
    elseif rows > 26 and cols > 64 then
        local t_stride = (cols > 96) and 128 or 96
        -- 2D hybrid (128x52 or 96x68): first scroll horizontally with Y fixed (exercises
        -- fast_adv_col_run 128/96-stride without row-streaming overwrite), then
        -- scroll diagonally across NT-A/NT-B wrap and verify full 30x32 window.
        local init_py = read_u16(ADV_BASE + OFF_PY)
        for f = 1, 140 do
            local px = read_u16(ADV_BASE + OFF_PX)
            if px + 3 < max_px then write_u16(ADV_BASE + OFF_PX, px + 3) end
            write_u16(ADV_BASE + OFF_PY, (f <= 48) and init_py or 160)
            memory.writebyte(ADDR_P_VY, 0)
            memory.writebyte(ADDR_P_GND, 1)
            memory.writebyte(ADDR_P_INVULN, 20)
            step_n(1, { right = true })
            if f == 48 then
                for _ = 1, 8 do
                    memory.writebyte(ADDR_P_INVULN, 20)
                    memory.writebyte(ADDR_P_VY, 0)
                    memory.writebyte(ADDR_P_GND, 1)
                    step_n(1)
                end
                -- Drain any 1-frame pending BG anim or crumble queue armed on the last settle frame
                for _ = 1, 8 do
                    if memory.readbyte(SYM["_adv_vram_ack"]) == memory.readbyte(SYM["_adv_vram_seq"])
                       and memory.readbyte(ADV_BASE + OFF_CRACK_CNT) == 0 then break end
                    memory.writebyte(ADDR_P_INVULN, 20)
                    memory.writebyte(ADDR_P_VY, 0)
                    memory.writebyte(ADDR_P_GND, 1)
                    step_n(1)
                end
                local hc0 = math.floor(read_u16(ADV_BASE + OFF_CAM_X) / 8)
                local hcy = read_u16(ADV_BASE + OFF_CAM_Y)
                local hr0 = math.floor(hcy / 8) - 3
                if hr0 + 30 > rows then hr0 = rows - 30 end
                if hr0 < 0 then hr0 = 0 end
                local hmism, hfirst = 0, ""
                for w = hr0, hr0 + 29 do
                    local R = (w + 3) % 30
                    for c = hc0, math.min(hc0 + 31, cols - 1) do
                        local nt = ((c % 64) >= 32) and 0x2400 or 0x2000
                        local want = memory.readbyte(0x6000 + w * t_stride + c)
                        local got = ppu.readbyte(nt + R * 32 + (c % 32))
                        if got ~= want then
                            hmism = hmism + 1
                            if hfirst == "" then
                                hfirst = string.format("w=%d c=%d want=%02X got=%02X", w, c, want, got)
                            end
                        end
                    end
                end
                check(hmism == 0, string.format("Stage %d zone %d %dx%d horiz-only VRAM mismatch: %d (%s)", stg + 1, zn, cols, rows, hmism, hfirst))
            end
            if read_u16(ADV_BASE + OFF_PX) + 3 >= max_px then break end
        end
        for s = 1, 64 do
            memory.writebyte(ADDR_P_INVULN, 20)
            memory.writebyte(ADDR_P_VY, 0)
            memory.writebyte(ADDR_P_GND, 1)
            step_n(1)
            if s >= 16 and memory.readbyte(vack_a) == memory.readbyte(vseq_a)
               and memory.readbyte(ADV_BASE + OFF_CRACK_CNT) == 0 then
                local sc0 = math.floor(read_u16(ADV_BASE + OFF_CAM_X) / 8)
                local sr0 = math.floor(read_u16(ADV_BASE + OFF_CAM_Y) / 8) - 3
                if sr0 + 30 > rows then sr0 = rows - 30 end
                if sr0 < 0 then sr0 = 0 end
                if memory.readbyte(ADV_BASE + OFF_LAST_CAM_COL) == sc0
                   and memory.readbyte(ADV_BASE + OFF_LAST_CAM_COL + 1) == sr0 then
                    break
                end
            end
        end
        local c0 = math.floor(read_u16(ADV_BASE + OFF_CAM_X) / 8)
        local cy = read_u16(ADV_BASE + OFF_CAM_Y)
        local r0 = math.floor(cy / 8) - 3
        if r0 + 30 > rows then r0 = rows - 30 end
        if r0 < 0 then r0 = 0 end
        local mism, first_mism = 0, ""
        for w = r0, r0 + 29 do
            local R = (w + 3) % 30
            for c = c0, math.min(c0 + 31, cols - 1) do
                local nt = ((c % 64) >= 32) and 0x2400 or 0x2000
                local want = memory.readbyte(0x6000 + w * t_stride + c)
                local got = ppu.readbyte(nt + R * 32 + (c % 32))
                if got ~= want then
                    mism = mism + 1
                    if first_mism == "" then
                        first_mism = string.format("w=%d c=%d want=%02X got=%02X", w, c, want, got)
                    end
                end
            end
        end
        check(mism == 0, string.format("Stage %d zone %d %dx%d hybrid VRAM mismatch: %d (%s)", stg + 1, zn, cols, rows, mism, first_mism))
    end
end

-- Defeat Boss 2 (Shuten-Doji, 8 HP) -> Stage 3 (MIST TEMPLE), then Boss 3 (Orochi, 8 HP) -> Stage 4 (DEMON SPIRE) -> Boss 4 (Tamamo, 10 HP) -> ADVENTURE CLEAR!
local function enter_zone1_if_portal()
    if memory.readbyte(ADV_BASE + OFF_HAS_PORTAL) ~= 1 then return end
    check_zone_scroll_integrity(false)
    local zc = memory.readbyte(ADV_BASE + OFF_COLS)
    local zr = memory.readbyte(ADV_BASE + OFF_ROWS)
    local stride = (zr > 26) and ((zc > 96) and 128 or ((zc > 64) and 96 or 64)) or 256
    local px_port, py_port = nil, nil
    for r = 1, zr - 1 do
        for c = 1, zc - 1 do
            if memory.readbyte(0x6000 + r * stride + c) == 0x17 then
                px_port = c * 8
                py_port = 24 + r * 8 - 4
                break
            end
        end
        if px_port then break end
    end
    check(px_port ~= nil, "Expected Warp Portal tile ($17) in Zone 0")
    write_u16(ADV_BASE + OFF_PX, px_port)
    write_u16(ADV_BASE + OFF_PY, py_port)
    memory.writebyte(ADDR_P_INVULN, 20)
    for _ = 1, 400 do
        step_n(1)
        if memory.readbyte(ADDR_STATE) == STATE_PLAY and memory.readbyte(ADV_BASE + OFF_ZONE) == 1 then break end
    end
    check(memory.readbyte(ADDR_STATE) == STATE_PLAY and memory.readbyte(ADV_BASE + OFF_ZONE) == 1 and memory.readbyte(ADV_BASE + OFF_HAS_PORTAL) == 0,
        string.format("Expected Zone 0 portal transition -> Area 2 (zone=1) (st=%d stg=%d z=%d hp=%d clr=%d tmr=%d px=%d py=%d)",
            memory.readbyte(ADDR_STATE), memory.readbyte(ADV_BASE + OFF_STAGE),
            memory.readbyte(ADV_BASE + OFF_ZONE), memory.readbyte(ADV_BASE + OFF_HAS_PORTAL),
            memory.readbyte(ADV_BASE + OFF_CLEAR), memory.readbyte(SYM["_state_timer"]),
            read_u16(ADV_BASE + OFF_PX), read_u16(ADV_BASE + OFF_PY)))
end

local function run_boss_defeat(stand_py, expect_type, expect_cols, wait_victory, expect_air, tall)
    enter_zone1_if_portal()
    check_zone_scroll_integrity(false)
    -- Strictly one checkpoint per stage (in Zone 1, ~20s before boss): verify chk1 triggers and chk2 is absent
    if memory.readbyte(ADV_BASE + OFF_STAGE) >= 4 then
        local c1x = read_u16(ADV_BASE + OFF_CHK_X)
        local c1y = read_u16(ADV_BASE + OFF_CHK_Y)
        check(c1x > 0 and read_u16(ADV_BASE + OFF_CHK2_X) == 0,
            string.format("Expected single checkpoint on stage %d (chk1=%d chk2=%d)",
                memory.readbyte(ADV_BASE + OFF_STAGE) + 1, c1x, read_u16(ADV_BASE + OFF_CHK2_X)))
        write_u16(ADV_BASE + OFF_PX, c1x)
        write_u16(ADV_BASE + OFF_PY, c1y)
        memory.writebyte(ADDR_P_INVULN, 20)
        step_n(2)
        check(memory.readbyte(ADV_BASE + OFF_CHK_HIT) % 2 == 1, "Expected single checkpoint trigger bit 0")
    end
    local exp_cam = (expect_cols - 32) * 8
    check(memory.readbyte(ADV_BASE + OFF_COLS) == expect_cols,
        string.format("Expected stage cols=%d, got %d", expect_cols, memory.readbyte(ADV_BASE + OFF_COLS)))
    -- Flat: position camera 33 cols left of boss chamber so normal +4px scroll
    -- streams every chamber column into VRAM. Tall mixed: teleport into the
    -- arena approach shaft (high above the depths) and drop in; the arena
    -- floor height varies per seed so combat tracks the boss instead.
    local tele_px, tele_py, init_cam = exp_cam + 24, stand_py, exp_cam - 272
    if tall then
        local bf_y = read_u16(ADV_BASE + OFF_BOSS_FLOOR_Y)
        tele_px = (expect_cols - 12) * 8
        tele_py = math.max(40, bf_y - 32)
        init_cam = 128
    end
    write_u16(ADV_BASE + OFF_CAM_X, init_cam)
    memory.writebyte(ADV_BASE + OFF_LAST_CAM_COL, math.floor(init_cam / 8))
    write_u16(ADV_BASE + OFF_PX, tele_px)
    write_u16(ADV_BASE + OFF_PY, tele_py)
    memory.writebyte(ADDR_P_GND, 1)
    step_n(1) -- ensure D-pad neutral before walking into boss room
    for _ = 1, 240 do
        memory.writebyte(ADDR_P_INVULN, 20)
        step_n(1, { right = true })
        if memory.readbyte(ADV_BASE + OFF_BOSS_LOCK) == 1 and read_u16(ADV_BASE + OFF_CAM_X) == exp_cam then break end
    end

    check(memory.readbyte(ADV_BASE + OFF_BOSS_LOCK) == 1 and read_u16(ADV_BASE + OFF_CAM_X) == exp_cam and memory.readbyte(ADV_BASE + OFF_BOSS_TYPE) == expect_type,
        string.format("Expected boss active (lock=%d type=%d exp=%d cam=%d/%d)",
            memory.readbyte(ADV_BASE + OFF_BOSS_LOCK), memory.readbyte(ADV_BASE + OFF_BOSS_TYPE), expect_type,
            read_u16(ADV_BASE + OFF_CAM_X), exp_cam))
    memory.writebyte(ADDR_P_INVULN, 0)
    step_n(12)
    save_shot(string.format("screenshots/adventure_boss%d.png", expect_type + 1))
    if expect_type == 8 and not tall then
        save_shot("screenshots/adventure_boss_yukionna_moving.png")
    elseif expect_type == 9 and not tall then
        save_shot("screenshots/adventure_boss_tsuchigumo_dangling.png")
    end
    -- Runtime proof that the loader paired this ID with the matching AI: the
    -- Tengu flyer never reports ground contact and stays in its y=56..152
    -- band; the ground brawler reports contact every frame at its floor.
    if expect_air ~= nil then
        local air, ymin, ymax = 0, 255, 0
        for _ = 1, 24 do
            memory.writebyte(ADDR_P_INVULN, 20)
            step_n(1)
            if memory.readbyte(ADV_BASE + OFF_BOSS_GND) == 0 then air = air + 1 end
            local by = memory.readbyte(ADV_BASE + OFF_BOSS_Y)
            if by < ymin then ymin = by end
            if by > ymax then ymax = by end
        end
        if expect_air then
            check(air == 24 and ymin >= 56 and ymax <= 152, string.format(
                "Boss %d should stay airborne (grounded frames=%d/24 y=%d..%d)",
                expect_type, 24 - air, ymin, ymax))
        else
            check(air == 0 and ymax <= 176, string.format(
                "Boss %d should stay grounded (air frames=%d y=%d..%d)",
                expect_type, air, ymin, ymax))
        end
    end
    if expect_type == 8 then
        -- Yuki-Onna: verify bullet-hell ice shard barrage spawns multiple separate
        -- directional shard sprites in OAM (tiles 0xEB..0xED) during casting phase.
        local max_shards, max_dirs, shard_oam = 0, 0, 0
        local shot_saved = false
        for _ = 1, 90 do
            memory.writebyte(ADDR_P_INVULN, 20)
            step_n(1)
            local cnt, dirs = 0, {}
            for ei = 0, 9 do
                local et = memory.readbyte(ADV_BASE + OFF_EN_TYPE + ei)
                if et ~= 0 then
                    cnt = cnt + 1
                    dirs[et] = true
                end
            end
            local dcnt = 0
            for _ in pairs(dirs) do dcnt = dcnt + 1 end
            if cnt > max_shards then max_shards = cnt end
            if dcnt > max_dirs then max_dirs = dcnt end
            local cur_so = 0
            for e = 0, 63 do
                local t = memory.readbyte(ADDR_OAM_BUF + e * 4 + 1)
                if t >= 0xEB and t <= 0xED then cur_so = cur_so + 1 end
            end
            if cur_so > shard_oam then shard_oam = cur_so end
            if cnt >= 6 and not shot_saved then
                step_n(10)
                if not tall then save_shot("screenshots/adventure_boss_yukionna_shards.png") end
                shot_saved = true
            end
        end
        check(max_shards >= 6 and max_dirs >= 6 and shard_oam >= 6, string.format(
            "Expected Yuki-Onna to fire multi-directional ice shard sprites (shards=%d dirs=%d oam=%d)",
            max_shards, max_dirs, shard_oam))
    elseif expect_type == 9 then
        -- Tsuchigumo: verify 2D crawling across its background spider web,
        -- 3 spider web projectiles (OAM 0xA0), middle stays straight while left/right curve outward.
        local web_oam, saw_three, shot_saved = 0, false, false
        local mid_slot, mid_vx0, mid_vy0, mid_tmr_prev, mid_drift = nil, nil, nil, 255, false
        local side_slot, side_vx0, side_vy0, side_curved = nil, nil, nil, false
        local bcam = read_u16(ADV_BASE + OFF_BOSS_CAM)
        local bx0 = read_u16(ADV_BASE + OFF_BOSS_X)
        local by0 = read_u16(ADV_BASE + OFF_BOSS_Y)
        local bx_min, bx_max, by_min, by_max = bx0, bx0, by0, by0
        for _ = 1, 130 do
            memory.writebyte(ADDR_P_INVULN, 20)
            step_n(1)
            local bx = read_u16(ADV_BASE + OFF_BOSS_X)
            local by = read_u16(ADV_BASE + OFF_BOSS_Y)
            if bx < bx_min then bx_min = bx end
            if bx > bx_max then bx_max = bx end
            if by < by_min then by_min = by end
            if by > by_max then by_max = by end
            local cnt = 0
            local m_i, l_i, r_i = nil, nil, nil
            for ei = 0, 9 do
                local et = memory.readbyte(ADV_BASE + OFF_EN_TYPE + ei)
                if et ~= 0 then
                    cnt = cnt + 1
                    if et == 1 and not m_i then m_i = ei end
                    if et == 2 and not l_i then l_i = ei end
                    if et == 3 and not r_i then r_i = ei end
                end
            end
            if cnt >= 3 and m_i and l_i and r_i then
                saw_three = true
                if not mid_slot then
                    mid_slot, side_slot = m_i, l_i
                    mid_vx0 = memory.readbytesigned(ADV_BASE + OFF_EN_VX + mid_slot)
                    mid_vy0 = memory.readbytesigned(ADV_BASE + OFF_EN_VX + 10 + mid_slot)
                    mid_tmr_prev = memory.readbyte(ADV_BASE + OFF_EN_TMR + mid_slot)
                    side_vx0 = memory.readbytesigned(ADV_BASE + OFF_EN_VX + side_slot)
                    side_vy0 = memory.readbytesigned(ADV_BASE + OFF_EN_VX + 10 + side_slot)
                end
                local wo = 0
                for e = 0, 63 do
                    if memory.readbyte(ADDR_OAM_BUF + e * 4 + 1) == 0xFA then wo = wo + 1 end
                end
                if wo > web_oam then web_oam = wo end
            end
            if mid_slot and memory.readbyte(ADV_BASE + OFF_EN_TYPE + mid_slot) == 1 then
                local mt = memory.readbyte(ADV_BASE + OFF_EN_TMR + mid_slot)
                if mt < mid_tmr_prev then
                    mid_tmr_prev = mt
                    local mvx = memory.readbytesigned(ADV_BASE + OFF_EN_VX + mid_slot)
                    local mvy = memory.readbytesigned(ADV_BASE + OFF_EN_VX + 10 + mid_slot)
                    if mvx ~= mid_vx0 or mvy ~= mid_vy0 then mid_drift = true end
                end
            end
            if side_slot and memory.readbyte(ADV_BASE + OFF_EN_TYPE + side_slot) == 2 then
                local lvx = memory.readbytesigned(ADV_BASE + OFF_EN_VX + side_slot)
                local lvy = memory.readbytesigned(ADV_BASE + OFF_EN_VX + 10 + side_slot)
                if lvx ~= side_vx0 or lvy ~= side_vy0 then side_curved = true end
            end
            if side_curved and not shot_saved then
                step_n(16)
                if not tall then save_shot("screenshots/adventure_boss_tsuchigumo_webs.png") end
                shot_saved = true
            end
        end
        local crawled = (bx_max - bx_min >= 16) and (by_max - by_min >= 8)
            and (bx_min >= bcam + 10) and (bx_max <= bcam + 200)
        check(crawled and saw_three and web_oam >= 3 and (not mid_drift) and side_curved, string.format(
            "Tsuchigumo check failed (dx=%d dy=%d x=%d..%d saw3=%s web_oam=%d mid_drift=%s curved=%s)",
            bx_max - bx_min, by_max - by_min, bx_min - bcam, bx_max - bcam,
            tostring(saw_three), web_oam, tostring(mid_drift), tostring(side_curved)))
    elseif expect_type == 10 then
        -- Oni: verify (1) Club Smash spawns 16x16 ground shockwave alternating all 3 frames (0xEE..0xF9),
        -- and (2) Jump landing ejects 2 diagonal rising projectiles left & right (0xFA, vy < 0, vx < 0 & vx > 0).
        local wave_frames, wave_oam, wave_shot = {}, 0, false
        local saw_rock_l, saw_rock_r, rock_oam, jump_shot = false, false, 0, false
        for _ = 1, 240 do
            memory.writebyte(ADDR_P_INVULN, 20)
            step_n(1)
            for ei = 0, 9 do
                local et = memory.readbyte(ADV_BASE + OFF_EN_TYPE + ei)
                if et == 1 then
                    local wf = memory.readbyte(ADV_BASE + OFF_EN_VX + 20 + ei) -- en_hp = wave frame 0..2
                    wave_frames[wf] = true
                    local wo = 0
                    for e = 0, 63 do
                        local t = memory.readbyte(ADDR_OAM_BUF + e * 4 + 1)
                        if t >= 0xEE and t <= 0xF9 then wo = wo + 1 end
                    end
                    if wo > wave_oam then wave_oam = wo end
                    if wave_frames[2] and not wave_shot then
                        -- Jump above the ground shockwave and capture it clearly separated on the floor
                        step_n(10, { A = true })
                        if not tall then save_shot("screenshots/adventure_boss_oni_wave.png") end
                        wave_shot = true
                    end
                elseif et == 2 then
                    local rvx = memory.readbytesigned(ADV_BASE + OFF_EN_VX + ei)
                    local rvy = memory.readbytesigned(ADV_BASE + OFF_EN_VX + 10 + ei)
                    if rvy < 0 and rvx < 0 then saw_rock_l = true end
                    if rvy < 0 and rvx > 0 then saw_rock_r = true end
                    local ro = 0
                    for e = 0, 63 do
                        if memory.readbyte(ADDR_OAM_BUF + e * 4 + 1) == 0xFA then ro = ro + 1 end
                    end
                    if ro > rock_oam then rock_oam = ro end
                    if saw_rock_l and saw_rock_r and not jump_shot then
                        step_n(8)
                        if not tall then save_shot("screenshots/adventure_boss_oni_jump.png") end
                        jump_shot = true
                    end
                end
            end
            if wave_shot and jump_shot then break end
        end
        local wfcnt = (wave_frames[0] and 1 or 0) + (wave_frames[1] and 1 or 0) + (wave_frames[2] and 1 or 0)
        check(wfcnt == 3 and wave_oam >= 4 and saw_rock_l and saw_rock_r and rock_oam >= 2, string.format(
            "Oni check failed (wave_frames=%d/3 wave_oam=%d rockL=%s rockR=%s rock_oam=%d)",
            wfcnt, wave_oam, tostring(saw_rock_l), tostring(saw_rock_r), rock_oam))
    elseif expect_type == 11 then
        -- Gashadokuro: full-height Kraid-style giant BG skeleton on right side.
        -- Verify (1) roar throws 48x16 spiky femur bone (12 OAM tiles 0xE0..0xEB),
        -- (2) femur impales into left wall (en_type==2, sx==4),
        -- (3) player can land and stand on the stuck femur platform (p_ground==1, py==158),
        -- (4) body below jaw is armored while elevated skull shots damage the boss.
        local bcam = read_u16(ADV_BASE + OFF_BOSS_CAM)
        local saw_fly, femur_oam, saw_stuck, roar_shot = false, 0, false, false
        for _ = 1, 220 do
            memory.writebyte(ADDR_P_INVULN, 20)
            step_n(1)
            local et0 = memory.readbyte(ADV_BASE + OFF_EN_TYPE)
            if et0 == 1 then
                saw_fly = true
                local fo = 0
                for e = 0, 63 do
                    local t = memory.readbyte(ADDR_OAM_BUF + e * 4 + 1)
                    if t >= 0xE0 and t <= 0xEB then fo = fo + 1 end
                end
                if fo > femur_oam then femur_oam = fo end
                if not roar_shot and fo >= 12 then
                    step_n(4)
                    save_shot("screenshots/adventure_boss_gashadokuro_roar.png")
                    roar_shot = true
                end
            elseif et0 == 2 then
                local sx0 = math.floor(read_u16(ADV_BASE + OFF_EN_X) / 16)
                if sx0 == 4 then saw_stuck = true end
                -- Wait for a second femur too so staircase looks awesome in screenshot!
                if memory.readbyte(ADV_BASE + OFF_EN_TYPE + 1) == 2 then break end
            end
        end
        check(saw_fly and femur_oam >= 12 and saw_stuck, string.format(
            "Gashadokuro femur check failed (fly=%s oam=%d stuck=%s)",
            tostring(saw_fly), femur_oam, tostring(saw_stuck)))
        -- Drop player onto stuck Tier-0 femur (top=169 -> player py=155) and verify solid platform landing!
        write_u16(ADV_BASE + OFF_PX, bcam + 28)
        write_u16(ADV_BASE + OFF_PY, 146)
        memory.writebyte(ADDR_P_GND, 0)
        memory.writebyte(ADDR_P_VX, 0)
        memory.writebyte(ADDR_P_VY, 0)
        memory.writebyte(ADDR_P_INVULN, 40)
        local landed = false
        for _ = 1, 20 do
            memory.writebyte(ADDR_P_INVULN, 40)
            step_n(1)
            local py_now = read_u16(ADV_BASE + OFF_PY)
            if memory.readbyte(ADDR_P_GND) == 1 and py_now == 155 then
                landed = true
                break
            end
        end
        check(landed, string.format("Expected player to land on stuck femur at py=155 (py=%d gnd=%d)",
            read_u16(ADV_BASE + OFF_PY), memory.readbyte(ADDR_P_GND)))
        -- Aim up-right toward Gashadokuro's skull with player clearly visible (invuln=0) and capture!
        memory.writebyte(ADDR_P_INVULN, 0)
        step_n(3, { right = true, up = true, B = true })
        save_shot("screenshots/adventure_boss_gashadokuro_femur.png")
        -- Verify ~15s femur lifetime (en_hp==4, ~900 frames total)
        check(memory.readbyte(ADV_BASE + OFF_EN_VX + 20 + 1) >= 3,
            string.format("Expected ~15s stuck femur lifetime (en_hp>=3), got %d",
                memory.readbyte(ADV_BASE + OFF_EN_VX + 20 + 1)))
        -- Verify body/ribcage shots below the head do NOT damage Gashadokuro (HEAD ONLY!)
        local hp_before = memory.readbyte(ADV_BASE + OFF_BOSS_HP)
        write_u16(ADV_BASE + OFF_PX, bcam + 96)
        write_u16(ADV_BASE + OFF_PY, 150)
        memory.writebyte(ADDR_P_GND, 1); memory.writebyte(ADDR_P_INVULN, 40); memory.writebyte(ADDR_P_AMMO, 3)
        step_n(2, { right = true, B = true })
        step_n(1, { right = true })
        step_n(25)
        check(memory.readbyte(ADV_BASE + OFF_BOSS_HP) == hp_before,
            string.format("Expected Gashadokuro body shot to deal 0 dmg (hp %d->%d)",
                hp_before, memory.readbyte(ADV_BASE + OFF_BOSS_HP)))
    elseif expect_type == 12 then
        -- Yamata-no-Orochi: full-screen 26x21 BG dragon; player walks freely in front (0 coil damage),
        -- heads telegraph & attack ONE AT A TIME sequentially (boss_vx 0->1->...) with breathing room.
        local bcam = read_u16(ADV_BASE + OFF_BOSS_CAM)
        local hp0 = memory.readbyte(ADV_BASE + OFF_HP)
        -- Walk across the entire floor directly in front of Orochi coils -> verify 0 contact damage!
        write_u16(ADV_BASE + OFF_PX, bcam + 110)
        write_u16(ADV_BASE + OFF_PY, stand_py)
        memory.writebyte(ADDR_P_GND, 1)
        memory.writebyte(ADDR_P_INVULN, 0)
        for _ = 1, 16 do step_n(1, { right = true }) end
        check(memory.readbyte(ADV_BASE + OFF_HP) == hp0,
            string.format("Expected player to walk freely in front of Orochi with 0 coil dmg (hp %d->%d)",
                hp0, memory.readbyte(ADV_BASE + OFF_HP)))
        -- Observe sequential single-head attacks:
        --   even heads: aura (0x60..0x63) + elemental blast (0x64..0x73)
        --   odd heads:  descending green/crimson neck (0x74..0x77) + open-jaw lunge (0x80..0x89) + bite (0x90..0x98)
        local aura_oam, elem_oam, neck_oam, open_oam, bite_oam = 0, 0, 0, 0, 0
        local shot_saved, lunge_saved, bite_saved, bite_hurt = false, false, false, false
        local heads_seen = {}
        for _ = 1, 260 do
            local by = read_u16(ADV_BASE + OFF_BOSS_Y)
            if by >= 165 and not bite_hurt then
                memory.writebyte(ADDR_P_INVULN, 0)
            else
                memory.writebyte(ADDR_P_INVULN, 40)
            end
            local hp_pre = memory.readbyte(ADV_BASE + OFF_HP)
            step_n(1)
            if by >= 165 and memory.readbyte(ADV_BASE + OFF_HP) < hp_pre then
                bite_hurt = true
                memory.writebyte(ADV_BASE + OFF_HP, hp0)
            end
            local hd = read_u16(ADV_BASE + OFF_BOSS_X)
            heads_seen[hd] = true
            local ao, eo, no, oo, bo = 0, 0, 0, 0, 0
            for e = 0, 63 do
                local oy = memory.readbyte(ADDR_OAM_BUF + e * 4)
                if oy < 240 then
                    local t = memory.readbyte(ADDR_OAM_BUF + e * 4 + 1)
                    if t >= 0x60 and t <= 0x63 then ao = ao + 1 end
                    if t >= 0x64 and t <= 0x73 then eo = eo + 1 end
                    if t >= 0x74 and t <= 0x77 then no = no + 1 end
                    if t >= 0x80 and t <= 0x89 then oo = oo + 1 end
                    if t >= 0x90 and t <= 0x98 then bo = bo + 1 end
                end
            end
            if ao > aura_oam then aura_oam = ao end
            if eo > elem_oam then elem_oam = eo end
            if no > neck_oam then neck_oam = no end
            if oo > open_oam then open_oam = oo end
            if bo > bite_oam then bite_oam = bo end
            if eo >= 4 and not shot_saved then
                memory.writebyte(ADDR_P_INVULN, 0)
                step_n(6)
                save_shot("screenshots/adventure_boss_orochi_attack.png")
                shot_saved = true
            end
            if oo >= 9 and no >= 12 and not lunge_saved then
                memory.writebyte(ADDR_P_INVULN, 0)
                step_n(1)
                save_shot("screenshots/adventure_boss_orochi_lunge.png")
                lunge_saved = true
            end
            if bo >= 9 and no >= 16 and not bite_saved then
                memory.writebyte(ADDR_P_INVULN, 0)
                step_n(2)
                save_shot("screenshots/adventure_boss_orochi_bite.png")
                bite_saved = true
            end
        end
        local hcnt = 0
        for _ in pairs(heads_seen) do hcnt = hcnt + 1 end
        check(aura_oam >= 4 and elem_oam >= 4 and neck_oam >= 12 and open_oam >= 9 and bite_oam >= 9 and bite_hurt and hcnt >= 2, string.format(
            "Yamata-no-Orochi check failed (aura=%d elem=%d neck=%d open=%d bite=%d hurt=%s heads=%d)",
            aura_oam, elem_oam, neck_oam, open_oam, bite_oam, tostring(bite_hurt), hcnt))
    elseif expect_type == 13 then
        -- Nure-onna: verify floor/wall/ceiling hole portals (0xD0..0xD3), hole-to-hole flight
        -- (0x60..0x7F or 0xB0..0xCF), peeking poses (0x80..0xAF), and thrown fireball (0xD4..0xD7).
        local hole_oam, peek_oam, fly_oam, fire_oam = 0, 0, 0, 0
        local fly_saved, fire_saved = false, false
        local min_bx, max_bx, min_by, max_by = 9999, 0, 9999, 0
        for _ = 1, 240 do
            memory.writebyte(ADDR_P_INVULN, 40)
            step_n(1)
            local bx = read_u16(ADV_BASE + OFF_BOSS_X)
            local by = read_u16(ADV_BASE + OFF_BOSS_Y)
            if bx < min_bx then min_bx = bx end
            if bx > max_bx then max_bx = bx end
            if by < min_by then min_by = by end
            if by > max_by then max_by = by end
            local ho, po, fo, fbo = 0, 0, 0, 0
            local bph = memory.readbyte(ADV_BASE + OFF_BOSS_INV + 1)
            for e = 0, 63 do
                local oy = memory.readbyte(ADDR_OAM_BUF + e * 4)
                if oy < 240 then
                    local t = memory.readbyte(ADDR_OAM_BUF + e * 4 + 1)
                    if t >= 0xD0 and t <= 0xD3 then ho = ho + 1 end
                    if t >= 0x80 and t <= 0xA3 then
                        if bph == 2 then fo = fo + 1 else po = po + 1 end
                    end
                    if t >= 0xD4 and t <= 0xD7 then fbo = fbo + 1 end
                end
            end
            if ho > hole_oam then hole_oam = ho end
            if po > peek_oam then peek_oam = po end
            if fo > fly_oam then fly_oam = fo end
            if fbo > fire_oam then fire_oam = fbo end
            if fo >= 12 and ho >= 4 and not fly_saved then
                memory.writebyte(ADDR_P_INVULN, 0)
                step_n(12)
                save_shot("screenshots/adventure_boss_nureonna_fly.png")
                fly_saved = true
            end
            if fbo >= 4 and po >= 12 and not fire_saved then
                memory.writebyte(ADDR_P_INVULN, 0)
                step_n(5)
                save_shot("screenshots/adventure_boss_nureonna_fireball.png")
                fire_saved = true
            end
        end
        check(hole_oam >= 4 and peek_oam >= 12 and fly_oam >= 12 and fire_oam >= 4 and (max_bx - min_bx) >= 80 and (max_by - min_by) >= 60, string.format(
            "Nure-onna check failed (hole=%d peek=%d fly=%d fire=%d dx=%d dy=%d)",
            hole_oam, peek_oam, fly_oam, fire_oam, max_bx - min_bx, max_by - min_by))
    end
    local done = false
    for _ = 1, 360 do
        local bx = read_u16(ADV_BASE + OFF_BOSS_X)
        local by = read_u16(ADV_BASE + OFF_BOSS_Y)
        if expect_type == 11 then
            local bcam = read_u16(ADV_BASE + OFF_BOSS_CAM)
            -- Stand on Mid Femur (Tier 1, py=123) and shoot NE into Gashadokuro's head!
            write_u16(ADV_BASE + OFF_PX, bcam + 32)
            write_u16(ADV_BASE + OFF_PY, 123)
            memory.writebyte(ADDR_P_GND, 1); memory.writebyte(ADDR_P_INVULN, 20)
            memory.writebyte(ADDR_P_AMMO, 3); memory.writebyte(ADDR_P_SPEC_CNT, 0)
            memory.writebyte(ADV_BASE + OFF_BOSS_INV, 0)
            step_n(2, { right = true, up = true, B = true })
            step_n(1, { right = true, up = true })
            step_n(8)
        else
            -- Tall: stand on the arena floor 18px under the boss (the same lane
            -- a flat-stage duelist sits on) so rising arrows meet it.
            local use_py = tall and (by + 18) or (((expect_type == 1 or expect_type == 9) and by < 120) and 122 or stand_py)
            write_u16(ADV_BASE + OFF_PX, bx + 12)
            write_u16(ADV_BASE + OFF_PY, use_py); memory.writebyte(ADDR_P_GND, 1); memory.writebyte(ADDR_P_INVULN, 20)
            memory.writebyte(ADDR_P_AMMO, 3)
            memory.writebyte(ADV_BASE + OFF_BOSS_INV, 0)
            step_n(2, { up = true, B = true })
            step_n(1, { up = true })
            step_n(6)
        end
        if wait_victory then
            if memory.readbyte(ADDR_STATE) == STATE_MATCH_END then done = true; break end
        else
            if memory.readbyte(ADV_BASE + OFF_CLEAR) == 1 then done = true; break end
        end
    end
    return done
end

check(run_boss_defeat(186, 10, 232, false, false), "Expected Boss 2 (Oni in Oni Bamboo Hills) defeated -> Stage 3")
for _ = 1, 360 do
    if memory.readbyte(ADDR_STATE) == STATE_PLAY and memory.readbyte(ADV_BASE + OFF_STAGE) == 2 then break end
    step_n(1)
end
check(memory.readbyte(ADDR_STATE) == STATE_PLAY and memory.readbyte(ADV_BASE + OFF_STAGE) == 2 and memory.readbyte(ADV_BASE + OFF_HP) == 3,
    "Expected transition to Stage 3 (TSUCHIGUMO SHRINE) with HP=3")

-- Smoke-test sidescrolling on procedural Stage 3 with 0 lag frames.
-- The bot jumps gaps like a player: it taps JUMP when the map column ahead
-- of its feet has no ground (blind periodic hopping kept dying in the first
-- inter-chunk pit, which sits exactly on the camera-scroll threshold).
local stg3_lag = 0
local stg3_jump_cd = 0
local stg3_jump_hold = 0
for f = 1, 150 do
    memory.writebyte(ADDR_P_INVULN, 20)
    local px = read_u16(ADV_BASE + OFF_PX)
    local py = read_u16(ADV_BASE + OFF_PY)
    local btn = { right = true }
    local feet_r = math.floor((py + 14 - 24) / 8)
    local ahead_c = math.floor((px + 14) / 8)
    local gap = true
    for rr = feet_r, math.min(feet_r + 3, 25) do
        if memory.readbyte(0x6000 + rr * 256 + ahead_c) ~= 0 then gap = false; break end
    end
    local wall_ahead = (feet_r > 1) and (memory.readbyte(0x6000 + (feet_r - 1) * 256 + ahead_c) ~= 0)
    if stg3_jump_cd > 0 then stg3_jump_cd = stg3_jump_cd - 1 end
    if stg3_jump_hold > 0 then
        btn.A = true
        stg3_jump_hold = stg3_jump_hold - 1
    elseif (gap or wall_ahead) and memory.readbyte(ADDR_P_GND) == 1 and stg3_jump_cd == 0 then
        btn.A = true
        stg3_jump_hold = 10
        stg3_jump_cd = 16
    end
    step_n(1, btn)
    if emu.lagged() then stg3_lag = stg3_lag + 1 end
end
check(stg3_lag == 0 and read_u16(ADV_BASE + OFF_CAM_X) > 40,
    string.format("Expected 0-lag scroll in procedural Stage 3 (lag=%d cam=%d)", stg3_lag, read_u16(ADV_BASE + OFF_CAM_X)))
save_shot("screenshots/adventure_stage3.png")

-- Offsets guarded at compile-time in src/adventure.c

local function test_vbat()
    local vbat_idx = nil
    for ei = 0, 9 do
        if memory.readbyte(ADV_BASE + OFF_EN_TYPE + ei) == 2 and memory.readbytesigned(ADV_BASE + OFF_EN_VX + ei) == 0 then
            vbat_idx = ei
            break
        end
    end
    check(vbat_idx ~= nil, "Expected at least one vertical-guide bat (en_vx=0) in Stage 3")
    local vbat_x = read_u16(ADV_BASE + OFF_EN_X + vbat_idx * 2)
    -- Slew camera forward near vertical-guide bat so it is onscreen (< 260px from cam_x) before sampling
    for _ = 1, 300 do
        write_u16(ADV_BASE + OFF_PX, math.max(24, vbat_x - 40))
        write_u16(ADV_BASE + OFF_PY, 186); memory.writebyte(ADDR_P_GND, 1); memory.writebyte(ADDR_P_INVULN, 40)
        step_n(1)
        local cx = read_u16(ADV_BASE + OFF_CAM_X)
        if vbat_x >= cx and (vbat_x + 24 - cx) < 260 then break end
    end
    local bat_y0 = read_u16(ADV_BASE + OFF_EN_Y + vbat_idx * 2)
    write_u16(ADV_BASE + OFF_PX, math.max(24, vbat_x - 40))
    write_u16(ADV_BASE + OFF_PY, 186); memory.writebyte(ADDR_P_GND, 1); memory.writebyte(ADDR_P_INVULN, 40)
    step_n(16)
    local bat_y1 = read_u16(ADV_BASE + OFF_EN_Y + vbat_idx * 2)
    check(bat_y1 ~= bat_y0,
        string.format("Expected vertical-guide bat slot %d in Stage 3 to move vertically (y0=%d -> y1=%d)", vbat_idx, bat_y0, bat_y1))
end

local function test_archer()
    local arch_idx = nil
    for ei = 0, 9 do
        if memory.readbyte(ADV_BASE + OFF_EN_TYPE + ei) == 3 then
            arch_idx = ei
            break
        end
    end
    if arch_idx ~= nil then
        local ax = read_u16(ADV_BASE + OFF_EN_X + arch_idx * 2)
        local ay = read_u16(ADV_BASE + OFF_EN_Y + arch_idx * 2)
        local ac0 = math.floor(ax / 8)
        local ar_perch = math.floor((ay - 24) / 8) + 1
        local sv_map = {}
        local cmin = math.max(1, math.floor((ax - 68) / 8))
        local rmin = math.max(0, math.floor((ay - 24) / 8))
        local rmax = math.min(25, math.floor((ay + 56 - 24) / 8))
        for rr = rmin, rmax do
            for cc = cmin, ac0 do
                if not (cc == ac0 and rr == ar_perch) then
                    local addr = 0x6000 + rr * 256 + cc
                    sv_map[addr] = memory.readbyte(addr)
                    memory.writebyte(addr, 0)
                end
            end
        end
        for a = 0, 7 do memory.writebyte(ADDR_A_STATE + a, 0) end
        -- Slew camera near Archer so Archer is onscreen (< 260px from cam_x), then trigger fire
        for _ = 1, 300 do
            write_u16(ADV_BASE + OFF_PX, ax - 58)
            write_u16(ADV_BASE + OFF_PY, ay + 42); memory.writebyte(ADDR_P_GND, 1); memory.writebyte(ADDR_P_INVULN, 40)
            memory.writebyte(ADV_BASE + OFF_EN_TMR + arch_idx, 10)
            step_n(1)
            local cx = read_u16(ADV_BASE + OFF_CAM_X)
            if ax >= cx and (ax + 24 - cx) < 260 then break end
        end
        memory.writebyte(ADV_BASE + OFF_EN_TMR + arch_idx, 0)
        local bolt_slot = nil
        for _ = 1, 6 do
            step_n(1)
            for a = 0, 7 do
                if memory.readbyte(ADDR_A_STATE + a) == 1 and memory.readbytesigned(SYM["_a_vy"] + a) > 0 then
                    bolt_slot = a
                    break
                end
            end
            if bolt_slot ~= nil then break end
        end
        check(bolt_slot ~= nil, "Expected elevated Archer to fire downward diagonal bolt when player is below")
        -- Verify the downward diagonal bolt clears its own perch (>= 12 frames) and hits P1 on the lower ledge
        memory.writebyte(ADV_BASE + OFF_HP, 3)
        local hp_pre = memory.readbyte(ADV_BASE + OFF_HP)
        memory.writebyte(ADDR_P_INVULN, 0)
        memory.writebyte(ADDR_P_SHIELD, 0)
        local survive_frames = 0
        local hit_player = false
        for _ = 1, 18 do
            step_n(1)
            if memory.readbyte(ADV_BASE + OFF_HP) < hp_pre then
                hit_player = true
                break
            end
            if memory.readbyte(ADDR_A_STATE + bolt_slot) == 1 then
                survive_frames = survive_frames + 1
            else
                break
            end
        end
        check(survive_frames >= 12 and hit_player,
            string.format("Expected Archer diagonal bolt to clear perch (>=12f) and hit P1 below (f=%d hit=%s hp=%d->%d)",
                survive_frames, tostring(hit_player), hp_pre, memory.readbyte(ADV_BASE + OFF_HP)))
        memory.writebyte(ADV_BASE + OFF_HP, hp_pre)
        for a = 0, 7 do memory.writebyte(ADDR_A_STATE + a, 0) end
        for addr, v in pairs(sv_map) do memory.writebyte(addr, v) end
    end
end

-- Enter Stage 3 Zone 1 via Warp Portal before Zone 1 entity/firebar checks
enter_zone1_if_portal()

-- Run vertical-guide bat & elevated Archer checks in left-to-right scroll order
local first_vbat_x, first_arch_x = 99999, 99999
for ei = 0, 9 do
    local et = memory.readbyte(ADV_BASE + OFF_EN_TYPE + ei)
    local ex = read_u16(ADV_BASE + OFF_EN_X + ei * 2)
    if et == 2 and memory.readbytesigned(ADV_BASE + OFF_EN_VX + ei) == 0 and first_vbat_x == 99999 then first_vbat_x = ex end
    if et == 3 and first_arch_x == 99999 then first_arch_x = ex end
end
if first_arch_x < first_vbat_x then
    test_archer(); test_vbat()
else
    test_vbat(); test_archer()
end

-- Verify deferred cracked-tile queue flushes cleanly to PPU nametable at the current onscreen camera
local qc0 = math.floor(read_u16(ADV_BASE + OFF_CAM_X) / 8)
local q_c = qc0 + 12
local q_r = 20
local q_nt = ((q_c % 64) >= 32) and 0x2400 or 0x2000
local q_addr = q_nt + (q_r + 3) * 32 + (q_c % 32)
memory.writebyte(0x6000 + q_r * 256 + q_c, 0)
memory.writebyte(ADV_BASE + OFF_CRACK_C, q_c)
memory.writebyte(ADV_BASE + OFF_CRACK_R, q_r)
memory.writebyte(ADV_BASE + OFF_CRACK_CNT, 1) -- crack_q_cnt = 1
step_n(3)
check(memory.readbyte(ADV_BASE + OFF_CRACK_CNT) == 0 and ppu.readbyte(q_addr) == 0,
    string.format("Expected deferred cracked-tile queue to flush and clear PPU $%04X (cnt=%d val=%02X seq=%d ack=%d)",
        q_addr, memory.readbyte(ADV_BASE + OFF_CRACK_CNT), ppu.readbyte(q_addr),
        memory.readbyte(SYM["_adv_vram_seq"]), memory.readbyte(SYM["_adv_vram_ack"])))

-- Verify normal starting arrows shatter custom-tileset '*' cracked blocks (0x69..0x6C -> COL_CRACKED)
local function test_custom_cracked_normal_arrow()
    local sv_px = read_u16(ADV_BASE + OFF_PX)
    local sv_py = read_u16(ADV_BASE + OFF_PY)
    local sv_camx = read_u16(ADV_BASE + OFF_CAM_X)
    local sv_inv = memory.readbyte(ADDR_P_INVULN)
    local sv_gnd = memory.readbyte(ADDR_P_GND)
    local tc = math.floor(sv_px / 8) + 4
    local tr = 16
    local t_wram = 0x6000 + tr * 256 + tc
    local t_nt = ((tc % 64) >= 32) and 0x2400 or 0x2000
    local t_ppu = t_nt + (tr + 3) * 32 + (tc % 32)
    local saved = memory.readbyte(t_wram)
    -- Clear flight lane (tc-3..tc-1, tr) and place custom cracked block 0x69 at (tc, tr)
    local saved_lane = {}
    for lc = tc - 4, tc - 1 do
        saved_lane[lc] = memory.readbyte(0x6000 + tr * 256 + lc)
        memory.writebyte(0x6000 + tr * 256 + lc, 0)
    end
    memory.writebyte(t_wram, 0x69)
    memory.writebyte(ADDR_P_ARRTYP, 0) -- ARR_NORMAL
    memory.writebyte(ADDR_P_SPEC_CNT, 0)
    memory.writebyte(ADDR_P_AMMO, 3)
    memory.writebyte(SYM["_p_facing"], 0) -- face right
    local h_px, h_py = sv_px, 24 + tr * 8 - 2
    write_u16(ADV_BASE + OFF_PX, h_px); write_u16(ADV_BASE + OFF_PY, h_py)
    write_u16(ADV_BASE + OFF_CAM_X, sv_camx)
    memory.writebyte(ADDR_P_VX, 0); memory.writebyte(ADDR_P_VY, 0)
    memory.writebyte(ADDR_P_INVULN, 20)
    step_n(1) -- ensure PAD_B is unpressed before triggering draw
    for _ = 1, 2 do
        write_u16(ADV_BASE + OFF_PX, h_px); write_u16(ADV_BASE + OFF_PY, h_py)
        write_u16(ADV_BASE + OFF_CAM_X, sv_camx)
        memory.writebyte(ADDR_P_VX, 0); memory.writebyte(ADDR_P_VY, 0)
        memory.writebyte(ADDR_P_INVULN, 20)
        step_n(1, { right = true, B = true })
    end
    write_u16(ADV_BASE + OFF_PX, h_px); write_u16(ADV_BASE + OFF_PY, h_py)
    write_u16(ADV_BASE + OFF_CAM_X, sv_camx)
    step_n(1, { right = true }) -- release B to fire normal arrow into 0x69
    for _ = 1, 12 do
        write_u16(ADV_BASE + OFF_PX, h_px); write_u16(ADV_BASE + OFF_PY, h_py)
        write_u16(ADV_BASE + OFF_CAM_X, sv_camx)
        memory.writebyte(ADDR_P_VX, 0); memory.writebyte(ADDR_P_VY, 0)
        memory.writebyte(ADDR_P_INVULN, 20)
        step_n(1)
        if memory.readbyte(t_wram) == 0 and ppu.readbyte(t_ppu) == 0 then break end
    end
    check(memory.readbyte(t_wram) == 0 and ppu.readbyte(t_ppu) == 0,
        string.format("Expected normal arrow to shatter custom-CHR 0x69 cracked tile (wram=%02X ppu=%02X)",
            memory.readbyte(t_wram), ppu.readbyte(t_ppu)))
    memory.writebyte(t_wram, saved)
    for lc = tc - 4, tc - 1 do
        memory.writebyte(0x6000 + tr * 256 + lc, saved_lane[lc])
    end
    for a = 0, 7 do memory.writebyte(ADDR_A_STATE + a, 0) end
    memory.writebyte(ADDR_P_AMMO, 3)
    write_u16(ADV_BASE + OFF_PX, sv_px)
    write_u16(ADV_BASE + OFF_PY, sv_py)
    write_u16(ADV_BASE + OFF_CAM_X, sv_camx)
    memory.writebyte(ADDR_P_VX, 0)
    memory.writebyte(ADDR_P_VY, 0)
    memory.writebyte(ADDR_P_GND, sv_gnd)
    memory.writebyte(ADDR_P_INVULN, sv_inv)
end
test_custom_cracked_normal_arrow()

-- 7e. Firebar golden vectors: tick/phase, tip sprite, hit/no-hit vs the baked table.
-- Pokes hazard slot 0 as a kind-2 firebar and checks the ROM step, sprite draw,
-- and validator model agree. Hazard slots only step while boss_lock == 0, so
-- this runs mid-stage (boss not yet triggered); that is the only state where
-- firebars are active by design.
-- Wrapped in a function: FCEUX Lua caps the main chunk at 200 locals.
local function test_firebar()
local ADDR_FB_TICK  = assert(SYM["_fb_tick"])
local ADDR_FB_OFF   = assert(SYM["_fb_off"])
local ADDR_P_SUBX   = assert(SYM["_p_subx"])
local ADDR_P_SUBY   = assert(SYM["_p_suby"])
local SPR_FIREBALL_TILE = 0x58
-- Hand copy of tools/adv_gen/validator.py _FIREBAR_OFF; pinned against the
-- ROM table below, and tools/check_adv_offsets.py pins this copy to Python.
local FB_OFF = {23,23,21,19,16,13,9,4,0,-5,-10,-14,-17,-20,-22,-24,-24,-24,-22,-20,-17,-14,-10,-5,0,4,9,13,16,19,21,23}
for i = 0, 31 do
    check(memory.readbytesigned(ADDR_FB_OFF + i) == FB_OFF[i + 1],
        string.format("Firebar LUT mismatch at step %d: ROM=%d model=%d", i, memory.readbytesigned(ADDR_FB_OFF + i), FB_OFF[i + 1]))
end
check(memory.readbyte(ADV_BASE + OFF_BOSS_LOCK) == 0, "Firebar test needs boss_lock == 0 (mid-stage)")

local sv_px = read_u16(ADV_BASE + OFF_PX)
local sv_py = read_u16(ADV_BASE + OFF_PY)
local sv_gnd = memory.readbyte(ADDR_P_GND)
local sv_hp = memory.readbyte(ADV_BASE + OFF_HP)
local sv_inv = memory.readbyte(ADDR_P_INVULN)
local sv_sh = memory.readbyte(ADDR_P_SHIELD)
local sv_vy = memory.readbytesigned(ADDR_P_VY)
local sv_sux = memory.readbyte(ADDR_P_SUBX)
local sv_suy = memory.readbyte(ADDR_P_SUBY)
local OFF_AP_TYPE = 206
local sv_en, sv_ar, sv_ah, sv_ap = {}, {}, {}, {}
for i = 0, 9 do sv_en[i] = memory.readbyte(ADV_BASE + OFF_EN_TYPE + i); memory.writebyte(ADV_BASE + OFF_EN_TYPE + i, 0) end
for i = 0, 7 do sv_ar[i] = memory.readbyte(ADDR_A_STATE + i); memory.writebyte(ADDR_A_STATE + i, 0) end
for i = 0, 3 do sv_ah[i] = memory.readbyte(ADV_BASE + OFF_AH_ACTIVE + i); memory.writebyte(ADV_BASE + OFF_AH_ACTIVE + i, 0) end
for i = 0, 5 do sv_ap[i] = memory.readbyte(ADV_BASE + OFF_AP_TYPE + i); memory.writebyte(ADV_BASE + OFF_AP_TYPE + i, 0) end
local sv_hx = read_u16(ADV_BASE + OFF_AH_X)
local sv_hy = memory.readbyte(ADV_BASE + OFF_AH_Y)
local sv_hvx = memory.readbytesigned(ADV_BASE + OFF_AH_VX)
local sv_hminx = read_u16(ADV_BASE + OFF_AH_MINX)
local sv_hmaxx = read_u16(ADV_BASE + OFF_AH_MAXX)
local sv_tick = memory.readbyte(ADDR_FB_TICK)
memory.writebyte(ADDR_P_SHIELD, 0)

local fbcx = read_u16(ADV_BASE + OFF_CAM_X) + 120
-- High enough that even the top edge probes (tip-17) stay at/below y=24:
-- the engine clamps py up to ARENA_Y_TOP, which would silently move the
-- player into the box and fake a hit.
local fbcy = 80
memory.writebyte(ADV_BASE + OFF_AH_ACTIVE, 2)
write_u16(ADV_BASE + OFF_AH_MINX, fbcx)
memory.writebyte(ADV_BASE + OFF_AH_Y, fbcy)
-- Clear the probe airspace in the collision map ($6000 + row*256 + col) so no
-- platform can push the player out of the exact probe position mid-step.
-- Physics reads this map; VRAM keeps its tiles, so this is invisible.
-- Rows 0..11 cover every probe box (py 43..120); restore afterwards.
local map_c0 = math.floor((fbcx - 48) / 8)
local map_c1 = math.floor((fbcx + 72) / 8)
local sv_map = {}
for r = 0, 11 do
    for c = map_c0, map_c1 do
        local a = 0x6000 + r * 256 + c
        sv_map[a] = memory.readbyte(a)
        memory.writebyte(a, 0)
    end
end

local function fb_tip(tick, phase0)
    local ph = (phase0 + math.floor(tick / 8)) % 32
    return fbcx + FB_OFF[ph + 1], fbcy + FB_OFF[((ph + 8) % 32) + 1], ph
end
local function fb_sprite_at(sx, sy)
    -- Exact OAM-byte match: fast_spr stores zp_sy/zp_sx verbatim, so any
    -- future Y-1 convention change in fast_spr must update this golden test.
    for e = 0, 63 do
        local b = ADDR_OAM_BUF + e * 4
        if memory.readbyte(b + 1) == SPR_FIREBALL_TILE and memory.readbyte(b + 3) == (sx % 256) and memory.readbyte(b) == (sy % 256) then
            return true
        end
    end
    return false
end
-- Probes take tip-relative offsets and re-read the tick every time: the arm
-- keeps turning between probes, so a stale tip would drift out from under us.
local function fb_probe(vx, dx, dy, expect_hit, what)
    -- Collision uses the post-step tick (increment-then-use), so predict from
    -- tick + vx, not the currently stored tick. phase0 is stored directly in
    -- ah_maxx, so probes work for non-zero start phases too.
    local tick = memory.readbyte(ADDR_FB_TICK) + vx
    local ph0 = read_u16(ADV_BASE + OFF_AH_MAXX)
    local tipx, tipy = fb_tip(tick, ph0)
    write_u16(ADV_BASE + OFF_PX, tipx + dx)
    write_u16(ADV_BASE + OFF_PY, tipy + dy)
    memory.writebyte(ADDR_P_GND, 1)
    memory.writebyte(ADDR_P_VX, 0)
    memory.writebyte(ADDR_P_VY, 0)
    memory.writebyte(ADDR_P_SHIELD, 0)
    -- Residual subpixels (e.g. hurt knockback) plus one frame of gravity can
    -- carry across a pixel boundary and shift the probe by 1px: zero them.
    memory.writebyte(ADDR_P_SUBX, 0)
    memory.writebyte(ADDR_P_SUBY, 0)
    memory.writebyte(ADV_BASE + OFF_HP, 3)
    memory.writebyte(ADDR_P_INVULN, 0)
    step_n(1)
    local hp = memory.readbyte(ADV_BASE + OFF_HP)
    check((hp == 2) == expect_hit,
        string.format("Firebar %s: tip-off (%d,%d) tick=%d expected %s, hp=%d alive=%d px=%d/%d py=%d/%d sh=%d",
            what, dx, dy, tick, expect_hit and "HIT" or "MISS", hp,
            memory.readbyte(ADDR_P_ALIVE), read_u16(ADV_BASE + OFF_PX), tipx + dx,
            read_u16(ADV_BASE + OFF_PY), tipy + dy, memory.readbyte(ADDR_P_SHIELD)))
    -- The probe position must survive the frame verbatim (no clamp, no push,
    -- no gravity step); otherwise the hit verdict proves nothing.
    check(read_u16(ADV_BASE + OFF_PY) == tipy + dy,
        string.format("Firebar %s: player moved during probe (py=%d want %d)", what, read_u16(ADV_BASE + OFF_PY), tipy + dy))
end

for _, vx in ipairs({1, 2, 4}) do
    memory.writebyte(ADV_BASE + OFF_AH_VX, vx)
    write_u16(ADV_BASE + OFF_AH_MAXX, 0) -- phase0 = 0
    memory.writebyte(ADDR_FB_TICK, 0)
    step_n(1)
    -- Increment-then-use: the first step leaves tick == vx, still phase 0
    -- (vx >> 3 == 0), so the Lua model and the ROM agree with no skew.
    check(memory.readbyte(ADDR_FB_TICK) == vx,
        string.format("Firebar vx=%d: expected tick=%d after 1 step, got %d", vx, vx, memory.readbyte(ADDR_FB_TICK)))
    local tipx, tipy, ph = fb_tip(vx, 0)
    check(ph == 0, string.format("Firebar vx=%d: expected phase 0 after 1 step", vx))
    local camx = read_u16(ADV_BASE + OFF_CAM_X)
    check(fb_sprite_at(tipx - camx - 4, tipy - 4),
        string.format("Firebar vx=%d: tip sprite missing at screen (%d,%d)", vx, tipx - camx - 4, tipy - 4))
    -- Centre hit, then the four box edges (px in [tip-16, tip+4],
    -- py in [tip-16, tip+2]), then one pixel past each edge must miss.
    -- A centre-only test would not have caught the old (+4,+4) offset.
    fb_probe(vx, -6, -7, true, string.format("vx=%d centre", vx))
    fb_probe(vx, -16, -7, true, string.format("vx=%d left edge", vx))
    fb_probe(vx, 4, -7, true, string.format("vx=%d right edge", vx))
    fb_probe(vx, -6, -16, true, string.format("vx=%d top edge", vx))
    fb_probe(vx, -6, 2, true, string.format("vx=%d bottom edge", vx))
    fb_probe(vx, -17, -7, false, string.format("vx=%d past left", vx))
    fb_probe(vx, 5, -7, false, string.format("vx=%d past right", vx))
    fb_probe(vx, -6, -17, false, string.format("vx=%d past top", vx))
    fb_probe(vx, -6, 3, false, string.format("vx=%d past bottom", vx))
end
-- Asymmetric phase (tick 32 + 1 step of vx=1 -> phase 4): off[4]=16 and
-- off[12]=-17 pin the table indexing and the y-sign extension. Phase 0 has
-- off[8]==off[24]==0 and would hide a y-sign or axis-swap bug.
memory.writebyte(ADV_BASE + OFF_AH_VX, 1)
write_u16(ADV_BASE + OFF_AH_MAXX, 0)
memory.writebyte(ADDR_FB_TICK, 32)
step_n(1)
check(memory.readbyte(ADDR_FB_TICK) == 33, "Firebar: expected tick=33 after stepping from 32")
local atipx, atipy, aph = fb_tip(33, 0)
check(aph == 4 and atipx == fbcx + 16 and atipy == fbcy - 17,
    string.format("Firebar: expected phase-4 tip (%d,%d), model gave (%d,%d) ph=%d", fbcx + 16, fbcy - 17, atipx, atipy, aph))
local acamx = read_u16(ADV_BASE + OFF_CAM_X)
check(fb_sprite_at(atipx - acamx - 4, atipy - 4), "Firebar: phase-4 tip sprite missing")
fb_probe(1, -6, -7, true, "phase 4 centre")

-- Negative-x arm: phase 16 gives off[16]=-24 with off[24]=0, so the tip sits
-- left of the pivot with no vertical offset. Every earlier probe used phases
-- with a non-negative x offset, which cannot catch a sign-extension bug.
memory.writebyte(ADV_BASE + OFF_AH_VX, 1)
write_u16(ADV_BASE + OFF_AH_MAXX, 0)
memory.writebyte(ADDR_FB_TICK, 127)
step_n(1)
local ntipx, ntipy, nph = fb_tip(128, 0)
check(nph == 16 and ntipx == fbcx - 24 and ntipy == fbcy,
    string.format("Firebar: expected phase-16 tip (%d,%d), model gave (%d,%d) ph=%d", fbcx - 24, fbcy, ntipx, ntipy, nph))
check(fb_sprite_at(ntipx - read_u16(ADV_BASE + OFF_CAM_X) - 4, ntipy - 4), "Firebar: phase-16 tip sprite missing")
fb_probe(1, -6, -7, true, "phase 16 centre")
fb_probe(1, -16, -7, true, "phase 16 left edge")

-- 8-bit tick wrap at vx=4: 252 + 4 overflows uchar to 0. Phases 31 and 0 are
-- adjacent and share off[] = 23, so the arm must stay continuous, not glitch.
memory.writebyte(ADV_BASE + OFF_AH_VX, 4)
write_u16(ADV_BASE + OFF_AH_MAXX, 0)
memory.writebyte(ADDR_FB_TICK, 252)
-- Pre-wrap state: tick 252 >> 3 = 31, adjacent to phase 0 and sharing its
-- off[] value (23), which is what makes the wrap continuous instead of a jump.
local pretipx, pretipy, preph = fb_tip(252, 0)
check(preph == 31 and pretipx == fbcx + 23 and pretipy == fbcy + 4,
    string.format("Firebar pre-wrap: expected phase-31 tip (%d,%d), model gave (%d,%d) ph=%d", fbcx + 23, fbcy + 4, pretipx, pretipy, preph))
step_n(1)
check(memory.readbyte(ADDR_FB_TICK) == 0,
    string.format("Firebar wrap: tick 252 + vx 4 should wrap to 0, got %d", memory.readbyte(ADDR_FB_TICK)))
local wtipx, wtipy, wph = fb_tip(0, 0)
check(wph == 0 and wtipx == fbcx + FB_OFF[1] and wtipy == fbcy + FB_OFF[9],
    string.format("Firebar wrap: expected phase-0 tip (%d,%d), model gave (%d,%d) ph=%d", fbcx + FB_OFF[1], fbcy + FB_OFF[9], wtipx, wtipy, wph))
check(fb_sprite_at(wtipx - read_u16(ADV_BASE + OFF_CAM_X) - 4, wtipy - 4), "Firebar wrap: tip sprite missing after tick wrap")
fb_probe(4, -6, -7, true, "post-wrap centre")

-- Non-zero start phase (stored directly in ah_maxx): phase 24 plus 8 steps
-- wraps the phase index through & 31 back to 0 -> tip right of the pivot.
memory.writebyte(ADV_BASE + OFF_AH_VX, 1)
write_u16(ADV_BASE + OFF_AH_MAXX, 24)
memory.writebyte(ADDR_FB_TICK, 64)
step_n(1)
local ptipx, ptipy, pph = fb_tip(65, 24)
check(pph == 0 and ptipx == fbcx + 23 and ptipy == fbcy,
    string.format("Firebar phase0=24: expected tip (%d,%d), model gave (%d,%d) ph=%d", fbcx + 23, fbcy, ptipx, ptipy, pph))
check(fb_sprite_at(ptipx - read_u16(ADV_BASE + OFF_CAM_X) - 4, ptipy - 4), "Firebar phase0=24: tip sprite missing")
fb_probe(1, -6, -7, true, "phase0=24 centre")
log("[7e] FIREBAR: LUT OK, tick/phase OK, tip sprite OK, edges+phase4+phase16 OK, wrap OK, phase0 OK (vx 1/2/4)")

for i = 0, 9 do memory.writebyte(ADV_BASE + OFF_EN_TYPE + i, sv_en[i]) end
for i = 0, 7 do memory.writebyte(ADDR_A_STATE + i, sv_ar[i]) end
for i = 0, 3 do memory.writebyte(ADV_BASE + OFF_AH_ACTIVE + i, sv_ah[i]) end
for i = 0, 5 do memory.writebyte(ADV_BASE + OFF_AP_TYPE + i, sv_ap[i]) end
write_u16(ADV_BASE + OFF_AH_X, sv_hx)
memory.writebyte(ADV_BASE + OFF_AH_Y, sv_hy)
memory.writebyte(ADV_BASE + OFF_AH_VX, sv_hvx % 256)
write_u16(ADV_BASE + OFF_AH_MINX, sv_hminx)
write_u16(ADV_BASE + OFF_AH_MAXX, sv_hmaxx)
memory.writebyte(ADDR_FB_TICK, sv_tick)
for a, v in pairs(sv_map) do memory.writebyte(a, v) end
write_u16(ADV_BASE + OFF_PX, sv_px)
write_u16(ADV_BASE + OFF_PY, sv_py)
memory.writebyte(ADDR_P_GND, sv_gnd)
memory.writebyte(ADDR_P_VY, sv_vy % 256)
memory.writebyte(ADDR_P_SUBX, sv_sux)
memory.writebyte(ADDR_P_SUBY, sv_suy)
memory.writebyte(ADV_BASE + OFF_HP, sv_hp)
memory.writebyte(ADDR_P_INVULN, sv_inv)
memory.writebyte(ADDR_P_SHIELD, sv_sh)
end
test_firebar()

-- 7f. Defeat Boss 3 (Yuki-Onna, 8 HP) -> Stage 4 (DEMON SPIRE, 184 cols) ->
-- Boss 4 (Tamamo, 10 HP) -> Stage 5 (ASHEN MARKET, Nobunaga) ->
-- Boss 6 (Kenshin, 8 HP) -> Stage 7 (TIGER LAIR, Shingen) ->
-- Boss 7 (Shingen, 10 HP) -> Stage 8 (CRIMSON KEEP, Yukimura) ->
-- Boss 8 (Yukimura, 12 HP) -> Stage 9 (IRON PAGODA, Shingen rematch) ->
-- Boss 9 (Shingen, 12 HP) -> Stage 10 (EMBER DUNES, Nobunaga rematch) ->
-- Boss 10 (Nobunaga, 12 HP) -> Stage 11 (WINTER PALACE, Yuki-Onna finale) ->
-- Boss 11 (Yuki-Onna, 12 HP) -> ADVENTURE CLEAR! (11-stage campaign)
check(run_boss_defeat(186, 9, 232, false, true), "Expected Boss 3 (Tsuchigumo in Tsuchigumo Shrine) defeated -> Stage 4")
for _ = 1, 420 do
    if memory.readbyte(ADDR_STATE) == STATE_PLAY and memory.readbyte(ADV_BASE + OFF_STAGE) == 3 then break end
    step_n(1)
end
check(memory.readbyte(ADDR_STATE) == STATE_PLAY and memory.readbyte(ADV_BASE + OFF_STAGE) == 3 and memory.readbyte(ADV_BASE + OFF_HP) == 3,
    string.format("Expected transition to procedural Stage 4 (DEMON SPIRE) with HP=3 (st=%d stg=%d hp=%d)",
        memory.readbyte(ADDR_STATE), memory.readbyte(ADV_BASE + OFF_STAGE), memory.readbyte(ADV_BASE + OFF_HP)))

check(run_boss_defeat(186, 3, 128, false, nil, true), "Expected Boss 4 (Tamamo) defeated -> Stage 5 (FROST TEMPLE)")
for _ = 1, 360 do
    if memory.readbyte(ADDR_STATE) == STATE_PLAY and memory.readbyte(ADV_BASE + OFF_STAGE) == 4 then break end
    step_n(1)
end
check(memory.readbyte(ADV_BASE + OFF_STAGE) == 4 and memory.readbyte(ADV_BASE + OFF_HP) == 3,
    "Expected transition to Stage 5 (FROST TEMPLE) with HP=3")

check(run_boss_defeat(186, 16, 96, false, nil, true), "Expected Boss 5 (Kamaitachi in Frost Temple) defeated -> Stage 6 (SKY SHRINE)")
for _ = 1, 360 do
    if memory.readbyte(ADDR_STATE) == STATE_PLAY and memory.readbyte(ADV_BASE + OFF_STAGE) == 5 then break end
    step_n(1)
end
check(memory.readbyte(ADV_BASE + OFF_STAGE) == 5 and memory.readbyte(ADV_BASE + OFF_HP) == 3,
    "Expected transition to Stage 6 (SKY SHRINE) with HP=3")

check(run_boss_defeat(186, 8, 96, false, nil, true), "Expected Boss 6 (Yuki-Onna) defeated -> Stage 7 (TIGER LAIR)")
for _ = 1, 360 do
    if memory.readbyte(ADDR_STATE) == STATE_PLAY and memory.readbyte(ADV_BASE + OFF_STAGE) == 6 then break end
    step_n(1)
end
check(memory.readbyte(ADV_BASE + OFF_STAGE) == 6 and memory.readbyte(ADV_BASE + OFF_HP) == 3,
    "Expected transition to Stage 7 (TIGER LAIR) with HP=3")

check(run_boss_defeat(186, 11, 252, false), "Expected Boss 7 (Gashadokuro) defeated -> Stage 8 (CRIMSON KEEP)")
for _ = 1, 360 do
    if memory.readbyte(ADDR_STATE) == STATE_PLAY and memory.readbyte(ADV_BASE + OFF_STAGE) == 7 then break end
    step_n(1)
end
check(memory.readbyte(ADV_BASE + OFF_STAGE) == 7 and memory.readbyte(ADV_BASE + OFF_HP) == 3,
    "Expected transition to Stage 8 (CRIMSON KEEP) with HP=3")

-- 7d2. Worst-case flat frame budget: boss active, a full 10-bat roster
-- shooting bolts, the player mag-dumping arrows, firebars turning. This is
-- a regression envelope, NOT a zero-lag gate: busy boss fights already
-- overrun ~15% of frames on the current ROM (worst ~127% of NTSC), because
-- every flat collision query from BANK5 actors pays two MMC1 switches in
-- bank_adv_col (unavoidable: the BANK1 asm fast path cannot execute while
-- a BANK5 caller is mapped). If this trips, someone made fights heavier.
do
    enter_zone1_if_portal()
    -- Full 252-col scroll + split + VRAM sweep across Stage 8 Zone 2 (regression
    -- check for mid-screen background flicker on busy flat overrun frames).
    check_zone_scroll_integrity(true)
    local wc_cols, wc_py = 252, 186
    local wc_cam = (wc_cols - 32) * 8
    write_u16(ADV_BASE + OFF_CAM_X, wc_cam - 272)
    memory.writebyte(ADV_BASE + OFF_LAST_CAM_COL, math.floor((wc_cam - 272) / 8))
    write_u16(ADV_BASE + OFF_PX, wc_cam + 24)
    write_u16(ADV_BASE + OFF_PY, wc_py)
    memory.writebyte(ADDR_P_GND, 1)
    step_n(1) -- ensure D-pad neutral before walking into boss room
    for _ = 1, 240 do
        memory.writebyte(ADDR_P_INVULN, 20)
        step_n(1, { right = true })
        if memory.readbyte(ADV_BASE + OFF_BOSS_LOCK) == 1 and read_u16(ADV_BASE + OFF_CAM_X) == wc_cam then break end
    end
    check(memory.readbyte(ADV_BASE + OFF_BOSS_LOCK) == 1, "Expected boss lock for worst-case probe")
    local wc_cyc, wc_lag, wc_warm, wc_w2005, wc_miss = 0, 0, false, 0, 0
    memory.registerwrite(0x2005, 1, function() wc_w2005 = wc_w2005 + 1 end)
    local wc_meter = debugger and debugger.getcyclescount
    if wc_meter then
        memory.registerexec(ADDR_WAIT_NMI, function()
            if wc_warm then
                local c = debugger.getcyclescount()
                if c > wc_cyc then wc_cyc = c end
            end
        end)
        -- First firing only arms the counter (primes resetcyclescount).
        memory.registerexec(ADDR_WAIT_NMI + 10, function() debugger.resetcyclescount() wc_warm = true end)
    end
    -- Three escalating 40-frame phases to isolate the hot spot.
    local phases = { { bats = false, glue = false }, { bats = true, glue = false }, { bats = true, glue = true } }
    for pi, ph in ipairs(phases) do
        local ph_lag, ph_first = 0, -1
        for f = 1, 40 do
            if ph.glue then
                write_u16(ADV_BASE + OFF_PX, read_u16(ADV_BASE + OFF_BOSS_X) + 12)
            else
                write_u16(ADV_BASE + OFF_PX, wc_cam + 100)
            end
            write_u16(ADV_BASE + OFF_PY, wc_py)
            memory.writebyte(ADDR_P_GND, 1)
            memory.writebyte(ADDR_P_INVULN, 40)
            memory.writebyte(ADDR_P_AMMO, 3)
            memory.writebyte(ADV_BASE + OFF_BOSS_HP, 12)
            if ph.bats then
                for i = 0, 9 do
                    memory.writebyte(ADV_BASE + OFF_EN_TYPE + i, 2)
                    write_u16(ADV_BASE + OFF_EN_X + 2 * i, wc_cam + 40 + i * 16)
                    write_u16(ADV_BASE + OFF_EN_Y + 2 * i, 150)
                end
            end
            -- Bow fires on release: hold 2 frames, release 7 (one arrow per
            -- 9 frames, the same sustained rate as the boss-defeat scripts).
            -- Faster than any human mash; slower would under-load the test.
            local hold_b = (f % 9) < 2
            wc_w2005 = 0
            if hold_b then step_n(1, { up = true, B = true }) else step_n(1, { up = true }) end
            if wc_w2005 < 4 then wc_miss = wc_miss + 1 end
            if emu.lagged() then
                ph_lag = ph_lag + 1
                if ph_first < 0 then ph_first = f end
            end
            check(memory.readbyte(ADDR_STATE) == STATE_PLAY, "Expected STATE_PLAY during worst-case probe")
        end
        -- Drain the cycle counter sampled across the phase (warm already).
        log(string.format("[7+] WORST-CASE FLAT phase %d (bats=%s glue=%s): lag=%d first_lag_frame=%d",
            pi, tostring(ph.bats), tostring(ph.glue), ph_lag, ph_first))
        wc_lag = wc_lag + ph_lag
    end
    memory.registerwrite(0x2005, 1, nil)
    if wc_meter then memory.registerexec(ADDR_WAIT_NMI, nil) memory.registerexec(ADDR_WAIT_NMI + 10, nil) end
    log(string.format("[7+] WORST-CASE FLAT: lag=%d missed_splits=%d max_cycles=%d (%.1f%% of NTSC)",
        wc_lag, wc_miss, wc_cyc, (wc_cyc / 29780.0) * 100.0))
    check(wc_miss == 0, "Expected 0 missed NMI Sprite-0 splits during worst-case flat overruns, got " .. wc_miss)
    check(wc_lag <= 25, "Worst-case flat envelope exceeded (lag): " .. wc_lag)
    check(wc_cyc <= 40000, "Worst-case flat envelope exceeded (cycles): " .. wc_cyc)
end

check(run_boss_defeat(186, 12, 252, false), "Expected Boss 8 (Yamata-no-Orochi) defeated -> Stage 9 (IRON PAGODA)")
for _ = 1, 360 do
    if memory.readbyte(ADDR_STATE) == STATE_PLAY and memory.readbyte(ADV_BASE + OFF_STAGE) == 8 then break end
    step_n(1)
end
check(memory.readbyte(ADV_BASE + OFF_STAGE) == 8 and memory.readbyte(ADV_BASE + OFF_HP) == 3,
    "Expected transition to Stage 9 (IRON PAGODA) with HP=3")

check(run_boss_defeat(186, 13, 96, false, nil, true), "Expected Boss 9 (Nure-onna) defeated -> Stage 10 (EMBER DUNES)")
for _ = 1, 360 do
    if memory.readbyte(ADDR_STATE) == STATE_PLAY and memory.readbyte(ADV_BASE + OFF_STAGE) == 9 then break end
    step_n(1)
end
check(memory.readbyte(ADV_BASE + OFF_STAGE) == 9 and memory.readbyte(ADV_BASE + OFF_HP) == 3,
    "Expected transition to Stage 10 (EMBER DUNES) with HP=3")

check(run_boss_defeat(186, 15, 96, false, nil, true), "Expected Boss 10 (Ushi-oni) defeated -> Stage 11 (WINTER PALACE)")
for _ = 1, 360 do
    if memory.readbyte(ADDR_STATE) == STATE_PLAY and memory.readbyte(ADV_BASE + OFF_STAGE) == 10 then break end
    step_n(1)
end
check(memory.readbyte(ADV_BASE + OFF_STAGE) == 10 and memory.readbyte(ADV_BASE + OFF_HP) == 3,
    "Expected transition to Stage 11 (WINTER PALACE) with HP=3")

local adv_victory = run_boss_defeat(186, 14, 96, true, nil, true)
if not adv_victory then
    for _ = 1, 60 do
        if memory.readbyte(ADDR_STATE) == STATE_MATCH_END then adv_victory = true; break end
        step_n(1)
    end
end
check(adv_victory, "Expected ADVENTURE CLEAR! (STATE_MATCH_END) after defeating Stage 11 Boss")
step_n(30)
-- The last campaign boss is a tall mixed stage, so the award banner is drawn
-- camera-relative (put_tall_b0): view row y lands on NT row ((cam_y >> 3) + y)
-- % 30, view col c0+i on NT (c0+i & 32). Pin the exact row and rebuild the
-- view line across the A/B seam, so a misplaced banner fails loudly.
local adv_clr_row = (math.floor(read_u16(ADV_BASE + OFF_CAM_Y) / 8) + 12) % 30
local adv_c0 = math.floor(read_u16(ADV_BASE + OFF_CAM_X) / 8)
local adv_clr_txt = ""
for i = 0, 31 do
    local wcol = adv_c0 + i
    local base = ((wcol % 64) >= 32) and 0x2400 or 0x2000
    adv_clr_txt = adv_clr_txt .. string.char(ppu.readbyte(base + adv_clr_row * 32 + (wcol % 32)))
end
check(adv_clr_txt:find("ADVENTURE CLEAR!"), string.format(
    "Expected 'ADVENTURE CLEAR!' on pinned NT row %d (c0=%d): '%s'",
    adv_clr_row, adv_c0, adv_clr_txt))
log("[7] ADVENTURE MODE: scroll=OK 3hp_hurt=OK enemy_kill=OK boss1=OK stage2=OK boss2=OK clear=OK")
end

test_adventure()

-- ============================================================================
-- 8. Tall+Wide Finale stage (index 11, SKY ASCENT): 128x52 Z0 -> 96x68 Z1
-- ============================================================================
local function test_tall()
local ADV_BASE      = 0x7C00
local function r16(a) return memory.readbyte(a) + memory.readbyte(a + 1) * 256 end
local function write_u16(a, v) memory.writebyte(a, v % 256) memory.writebyte(a + 1, math.floor(v / 256)) end
local OFF_PX        = 0
local OFF_PY        = 2
local OFF_CAM_X     = 4
local OFF_CAM_Y     = 6
local OFF_HP        = 12
local OFF_STAGE     = 14
local OFF_LOCK      = 16
local OFF_EN_TYPE   = 36
local OFF_EN_X      = 46
local OFF_EN_Y      = 66
local OFF_EN_VX     = 86
local OFF_EN_TMR    = 116
local OFF_AH_ACTIVE = 166
local OFF_AH_X      = 170
local OFF_AH_Y      = 178
local OFF_AH_VX     = 186
local OFF_AH_MINX   = 190
local OFF_AH_MAXX   = 198
local OFF_AP_TYPE   = 206
local OFF_AP_X      = 212
local OFF_AP_Y      = 224
local OFF_COLS      = 253
local OFF_ROWS      = 254
local OFF_ZONE      = 274
local OFF_HAS_PORTAL = 275
-- Relaunch from the ADVENTURE CLEAR screen on Stage 12 (Sky Ascent).
check(memory.readbyte(ADDR_STATE) == STATE_MATCH_END, "Expected STATE_MATCH_END before tall test")
memory.writebyte(SYM["_adv_stage_opt"], 11)
tap("start", 10)
for _ = 1, 360 do
    if memory.readbyte(ADDR_STATE) == STATE_PLAY then break end
    step_n(1)
end
check(memory.readbyte(ADDR_STATE) == STATE_PLAY, "Expected STATE_PLAY on Stage 12")
check(memory.readbyte(ADV_BASE + OFF_STAGE) == 11, "Expected Stage index 11")
check(memory.readbyte(ADV_BASE + OFF_ROWS) == 52 and memory.readbyte(ADV_BASE + OFF_COLS) == 128,
    string.format("Expected Stage 12 Zone 0 geometry rows=52 cols=128, got rows=%d cols=%d",
        memory.readbyte(ADV_BASE + OFF_ROWS), memory.readbyte(ADV_BASE + OFF_COLS)))
-- Test double-tap Right Dash on Stage 12!
local ADDR_P_DASH = assert(SYM["_p_dash"])
memory.writebyte(ADDR_P_INVULN, 40)
step_n(1, { right = true })
step_n(1)
step_n(1, { right = true })
local saw_dash = (memory.readbyte(ADDR_P_DASH) > 0)
check(saw_dash, "Expected double-tap Right to trigger Dash")
-- Warp through Zone 0 portal into Zone 1 (96x68 Celeste Summit Finale!)
if memory.readbyte(ADV_BASE + OFF_HAS_PORTAL) == 1 then
    local px_port, py_port = nil, nil
    for r = 1, 51 do
        for c = 1, 127 do
            if memory.readbyte(0x6000 + r * 128 + c) == 0x17 then
                px_port = c * 8
                py_port = 24 + r * 8 - 4
                break
            end
        end
        if px_port then break end
    end
    check(px_port ~= nil, "Expected Warp Portal tile ($17) in Stage 12 Zone 0")
    memory.writebyte(ADDR_P_DASH, 0)
    memory.writebyte(ADDR_P_VX, 0)
    memory.writebyte(ADDR_P_VY, 0)
    memory.writebyte(ADDR_P_GND, 1)
    write_u16(ADV_BASE + OFF_PX, px_port)
    write_u16(ADV_BASE + OFF_PY, py_port)
    memory.writebyte(ADDR_P_INVULN, 20)
    for _ = 1, 420 do
        step_n(1)
        if memory.readbyte(ADDR_STATE) == STATE_PLAY and memory.readbyte(ADV_BASE + OFF_ZONE) == 1 then break end
    end
    check(memory.readbyte(ADDR_STATE) == STATE_PLAY and memory.readbyte(ADV_BASE + OFF_ZONE) == 1,
        string.format("Expected Stage 12 Zone 0 -> Zone 1 transition (st=%d z=%d hp=%d px=%d py=%d)",
            memory.readbyte(ADDR_STATE), memory.readbyte(ADV_BASE + OFF_ZONE),
            memory.readbyte(ADV_BASE + OFF_HP), r16(ADV_BASE + OFF_PX), r16(ADV_BASE + OFF_PY)))
end
check(memory.readbyte(ADV_BASE + OFF_ROWS) == 68 and memory.readbyte(ADV_BASE + OFF_COLS) == 96,
    string.format("Expected Stage 12 Zone 1 geometry rows=68 cols=96, got rows=%d cols=%d",
        memory.readbyte(ADV_BASE + OFF_ROWS), memory.readbyte(ADV_BASE + OFF_COLS)))
local px0 = r16(ADV_BASE + OFF_PX)
for _ = 1, 20 do
    memory.writebyte(ADDR_P_INVULN, 40)
    step_n(1, { right = true })
    check(memory.readbyte(ADDR_STATE) == STATE_PLAY,
        string.format("Expected no reset while scrolling tall stage (state=%d)", memory.readbyte(ADDR_STATE)))
end
check(r16(ADV_BASE + OFF_PX) ~= px0, "Expected horizontal movement on tall stage")
local camy = r16(ADV_BASE + OFF_CAM_Y)
check(camy >= 24 and camy <= 340,
    string.format("Expected tall cam_y in [24,340], got %d", camy))
-- 8b. Tall entities below y=255 on the 96-stride map (rows=68, intro floor py ~345).
write_u16(ADV_BASE + OFF_PX, 24)
write_u16(ADV_BASE + OFF_PY, 340)
memory.writebyte(ADDR_P_VX, 0)
memory.writebyte(ADDR_P_VY, 0)
for _ = 1, 48 do memory.writebyte(ADDR_P_INVULN, 40) step_n(1) end
check(memory.readbyte(ADDR_P_GND) == 1,
    string.format("Expected P_GND=1 standing on 96-stride intro floor (py=%d)", r16(ADV_BASE + OFF_PY)))
local py = r16(ADV_BASE + OFF_PY)
check(py > 255 and py < 430,
    string.format("Expected settled tall py in (255,430), got %d", py))
-- Pickup vector at y>255: Mirror Shield pickup collected + flashing floating label.
memory.writebyte(ADDR_P_SHIELD, 0)
memory.writebyte(ADV_BASE + OFF_AP_TYPE, 1) -- PUP_SHIELD
write_u16(ADV_BASE + OFF_AP_X, 32)
write_u16(ADV_BASE + OFF_AP_Y, py + 4)
write_u16(ADV_BASE + OFF_PX, 32)
write_u16(ADV_BASE + OFF_PY, py)
memory.writebyte(ADDR_P_GND, 1)
for _ = 1, 10 do memory.writebyte(ADDR_P_INVULN, 40) step_n(1) end
check(memory.readbyte(ADV_BASE + OFF_AP_TYPE) == 0,
    string.format("Expected shield pickup collected at y=%d (type=%d)", py + 4, memory.readbyte(ADV_BASE + OFF_AP_TYPE)))
check(memory.readbyte(ADDR_P_SHIELD) == 1, "Expected shield flag set by tall pickup")
local ADDR_PUP_MSG_ID  = assert(SYM["_pup_msg_id"])
local ADDR_PUP_MSG_TMR = assert(SYM["_pup_msg_tmr"])
check(memory.readbyte(ADDR_PUP_MSG_ID) == 1 and memory.readbyte(ADDR_PUP_MSG_TMR) >= 20,
    string.format("Expected pup_msg_id=1 & pup_msg_tmr>=20 (id=%d tmr=%d)",
        memory.readbyte(ADDR_PUP_MSG_ID), memory.readbyte(ADDR_PUP_MSG_TMR)))
local saw_lbl_on, saw_lbl_off = false, false
for _ = 1, 20 do
    memory.writebyte(ADDR_P_INVULN, 40)
    step_n(1)
    local lbl_cnt = 0
    local py_scr = memory.readbyte(ADDR_P_PY)
    for e = 0, 63 do
        local sy = memory.readbyte(ADDR_OAM_BUF + e * 4)
        local t  = memory.readbyte(ADDR_OAM_BUF + e * 4 + 1)
        if sy < 240 and t >= 0x80 and t <= 0x85 and sy < py_scr then
            lbl_cnt = lbl_cnt + 1
        end
    end
    if lbl_cnt == 6 then
        if not saw_lbl_on then
            saw_lbl_on = true
            save_shot("screenshots/adventure_pup_label.png")
        end
    elseif lbl_cnt == 0 then
        saw_lbl_off = true
    end
    if saw_lbl_on and saw_lbl_off then break end
end
check(saw_lbl_on and saw_lbl_off, string.format(
    "Expected flashing MIRROR SHIELD label (6 tiles above hero) to alternate ON and OFF (on=%s off=%s)",
    tostring(saw_lbl_on), tostring(saw_lbl_off)))
-- Stomp vector at y>255: place a slime patrolling [24..48] on intro floor and stomp from above.
memory.writebyte(ADV_BASE + OFF_EN_TYPE, 1)
write_u16(ADV_BASE + OFF_EN_X, 32)
write_u16(ADV_BASE + OFF_EN_Y, py + 7)
memory.writebyte(ADV_BASE + OFF_EN_VX, 1)
write_u16(ADV_BASE + OFF_EN_TMR + 10, 24)
write_u16(ADV_BASE + OFF_EN_TMR + 30, 48)
write_u16(ADV_BASE + OFF_PX, 32)
write_u16(ADV_BASE + OFF_PY, py - 8)
memory.writebyte(ADDR_P_GND, 0)
memory.writebyte(ADDR_P_VX, 0)
memory.writebyte(ADDR_P_VY, 40)
for _ = 1, 6 do memory.writebyte(ADDR_P_INVULN, 40) step_n(1) end
check(memory.readbyte(ADV_BASE + OFF_EN_TYPE) == 0,
    string.format("Expected tall slime stomped at y=%d (type=%d)", py + 7, memory.readbyte(ADV_BASE + OFF_EN_TYPE)))
-- Saw vector at y>255: horizontal saw sweeps intro floor, verify hit drops HP.
memory.writebyte(ADDR_P_SHIELD, 0)
memory.writebyte(ADV_BASE + OFF_HP, 3)
memory.writebyte(ADV_BASE + OFF_AH_ACTIVE, 1)
write_u16(ADV_BASE + OFF_AH_X, 32)
write_u16(ADV_BASE + OFF_AH_Y, py + 6)
memory.writebyte(ADV_BASE + OFF_AH_VX, 1)
write_u16(ADV_BASE + OFF_AH_MINX, 24)
write_u16(ADV_BASE + OFF_AH_MAXX, 48)
write_u16(ADV_BASE + OFF_PX, 26)
write_u16(ADV_BASE + OFF_PY, py)
memory.writebyte(ADDR_P_GND, 1)
memory.writebyte(ADDR_P_VX, 0)
memory.writebyte(ADDR_P_VY, 0)
memory.writebyte(ADDR_P_INVULN, 0)
local saw_hp = memory.readbyte(ADV_BASE + OFF_HP)
for _ = 1, 12 do
    memory.writebyte(ADDR_P_INVULN, 0)
    write_u16(ADV_BASE + OFF_PX, r16(ADV_BASE + OFF_AH_X) - 6)
    write_u16(ADV_BASE + OFF_PY, py)
    step_n(1)
    if memory.readbyte(ADV_BASE + OFF_HP) < saw_hp then break end
end
check(memory.readbyte(ADV_BASE + OFF_HP) == saw_hp - 1,
    string.format("Expected tall saw hit at y=%d (hp %d->%d)", py + 6, saw_hp, memory.readbyte(ADV_BASE + OFF_HP)))
log("[8b] TALL ENTITIES y>255: floor=OK dash=OK pickup=OK stomp=OK saw=OK")
save_shot("screenshots/adventure_stage11.png")
-- Pause/resume round-trips the full 30-row view; allow time for the redraw.
tap("start", 8)
check(memory.readbyte(ADDR_STATE) == STATE_PAUSED, "Expected STATE_PAUSED on tall stage")
tap("start", 12)
for _ = 1, 60 do
    if memory.readbyte(ADDR_STATE) == STATE_PLAY then break end
    step_n(1)
end
check(memory.readbyte(ADDR_STATE) == STATE_PLAY, "Expected STATE_PLAY on resume from tall pause")
for _ = 1, 10 do memory.writebyte(ADDR_P_INVULN, 40) step_n(1, { right = true }) end
check(memory.readbyte(ADDR_STATE) == STATE_PLAY and memory.readbyte(ADV_BASE + OFF_HP) >= 1,
    "Expected clean tall state after resume")
log("[8] TALL STAGE: load=OK scroll=OK pause=OK")
end

test_tall()

local function test_boss_rush()
    local ADV_BASE        = 0x7C00
    local OFF_PX          = 0
    local OFF_PY          = 2
    local OFF_CAM_X       = 4
    local OFF_CAM_Y       = 6
    local OFF_HP          = 12
    local OFF_STAGE       = 14
    local OFF_CLEAR       = 15
    local OFF_BOSS_LOCK   = 16
    local OFF_BOSS_ACTIVE = 17
    local OFF_BOSS_TYPE   = 18
    local OFF_BOSS_HP     = 19
    local OFF_BOSS_X      = 24
    local OFF_BOSS_Y      = 26
    local OFF_BOSS_CAM    = 256
    local OFF_ZONE        = 274
    local function r16(a) return memory.readbyte(a) + memory.readbyte(a + 1) * 256 end
    local function w16(a, v)
        memory.writebyte(a, v % 256)
        memory.writebyte(a + 1, math.floor(v / 256))
    end

    -- Return to Adventure setup menu via SELECT+START
    step_n(3, { select = true, start = true })
    step_n(12)
    check(memory.readbyte(ADDR_STATE) == STATE_MENU and memory.readbyte(ADDR_MODE) == 3,
        "Expected Adventure setup menu before Boss Rush check")

    -- Reset stage_opt to 0 (STAGE 1) cleanly via RAM so menu navigation starts from Stage 1
    memory.writebyte(SYM["_adv_stage_opt"], 0)
    memory.writebyte(SYM["_adv_godmode"], 0)
    memory.writebyte(SYM["_adv_boss_rush"], 0)
    -- Re-enter Adventure setup menu cleanly (B -> START) so VRAM reflects defaults
    tap("B", 8)
    tap("start", 8)
    check(memory.readbyte(ADDR_STATE) == STATE_MENU and memory.readbyte(ADDR_MODE) == 3,
        "Expected fresh Adventure setup menu for Boss Rush toggle check")
    check(ppu.readbyte(0x2000 + 11 * 32 + 6) == 0x03, "Expected cursor on STAGE row 11")

    -- Navigate DOWN to GODMODE (row 13), toggle RIGHT -> YES; DOWN to BOSS RUSH (row 15), toggle RIGHT -> YES
    local ppu_off_cnt = 0
    memory.registerwrite(0x2001, 1, function(addr, size, val)
        if bit.band(val, 0x18) == 0 then ppu_off_cnt = ppu_off_cnt + 1 end
    end)
    tap("down", 6)
    check(ppu.readbyte(0x2000 + 13 * 32 + 6) == 0x03, "Expected cursor on GODMODE row 13")
    tap("right", 6)
    check(memory.readbyte(SYM["_adv_godmode"]) == 1, "Expected _adv_godmode=1 after RIGHT")
    local gm_v = ""
    for i = 0, 2 do gm_v = gm_v .. string.char(ppu.readbyte(0x2000 + 13 * 32 + 19 + i)) end
    check(gm_v == "YES", "Expected GODMODE VRAM to show 'YES', got '" .. gm_v .. "'")

    tap("down", 6)
    check(ppu.readbyte(0x2000 + 15 * 32 + 6) == 0x03, "Expected cursor on BOSS RUSH row 15")
    tap("right", 6)
    check(memory.readbyte(SYM["_adv_boss_rush"]) == 1, "Expected _adv_boss_rush=1 after RIGHT")
    local br_v = ""
    for i = 0, 2 do br_v = br_v .. string.char(ppu.readbyte(0x2000 + 15 * 32 + 19 + i)) end
    check(br_v == "YES", "Expected BOSS RUSH VRAM to show 'YES', got '" .. br_v .. "'")
    memory.registerwrite(0x2001, 1, nil)
    check(ppu_off_cnt == 0, "Adventure menu GODMODE/BOSS RUSH toggle turned off PPU (" .. ppu_off_cnt .. " times)")

    -- Launch Boss Rush!
    tap("start", 8)
    for _ = 1, 180 do
        if memory.readbyte(ADDR_STATE) == STATE_PLAY then break end
        step_n(1)
    end
    check(memory.readbyte(ADDR_STATE) == STATE_PLAY, "Expected STATE_PLAY on Boss Rush Stage 1")
    check(memory.readbyte(ADV_BASE + OFF_STAGE) == 0, "Expected Boss Rush Stage 0")
    check(memory.readbyte(ADV_BASE + OFF_BOSS_LOCK) == 1 and memory.readbyte(ADV_BASE + OFF_BOSS_ACTIVE) == 1,
        "Expected Boss Rush Stage 0 to spawn directly in locked boss chamber")
    check(r16(ADV_BASE + OFF_CAM_X) == r16(ADV_BASE + OFF_BOSS_CAM),
        string.format("Expected cam_x==boss_cam_x on Boss Rush Stage 0 (%d vs %d)",
            r16(ADV_BASE + OFF_CAM_X), r16(ADV_BASE + OFF_BOSS_CAM)))
    -- Verify boss HP bar ('B:') was drawn immediately in static HUD on row 1 col 20
    check(ppu.readbyte(0x2000 + 1 * 32 + 20) == string.byte('B') and ppu.readbyte(0x2000 + 1 * 32 + 21) == string.byte(':'),
        "Expected Boss HP 'B:' HUD immediately on Boss Rush Stage 0")

    -- Verify GODMODE protects player from boss collision damage
    memory.writebyte(ADDR_P_INVULN, 0)
    local bx0 = r16(ADV_BASE + OFF_BOSS_X)
    local by0 = r16(ADV_BASE + OFF_BOSS_Y)
    w16(ADV_BASE + OFF_PX, bx0)
    w16(ADV_BASE + OFF_PY, by0)
    step_n(8)
    check(memory.readbyte(ADV_BASE + OFF_HP) == 3 and memory.readbyte(ADDR_P_ALIVE) == 1,
        string.format("Expected GODMODE to keep player alive at HP=3 on boss contact (hp=%d alive=%d)",
            memory.readbyte(ADV_BASE + OFF_HP), memory.readbyte(ADDR_P_ALIVE)))

    -- Chain through ALL 11 campaign bosses (0..10) -> ADVENTURE CLEAR!
    local expected_types = {
        [0] = 0,  [1] = 10, [2] = 9,  [3] = 3,
        [4] = 16, [5] = 8,  [6] = 11, [7] = 12,
        [8] = 13, [9] = 15, [10] = 14
    }
    for stg = 0, 9 do
        memory.writebyte(ADV_BASE + OFF_BOSS_HP, 0)
        memory.writebyte(ADV_BASE + OFF_CLEAR, 1)
        for _ = 1, 450 do
            if memory.readbyte(ADDR_STATE) == STATE_PLAY and memory.readbyte(ADV_BASE + OFF_STAGE) == stg + 1 then break end
            step_n(1)
        end
        local ns = stg + 1
        check(memory.readbyte(ADDR_STATE) == STATE_PLAY and memory.readbyte(ADV_BASE + OFF_STAGE) == ns,
            string.format("Expected Boss Rush transition to Stage %d (state=%d stg=%d)",
                ns, memory.readbyte(ADDR_STATE), memory.readbyte(ADV_BASE + OFF_STAGE)))
        check(memory.readbyte(ADV_BASE + OFF_ZONE) == 1,
            string.format("Expected Boss Rush Stage %d to skip Zone 0 (zone=%d)", ns, memory.readbyte(ADV_BASE + OFF_ZONE)))
        check(memory.readbyte(ADV_BASE + OFF_BOSS_LOCK) == 1 and memory.readbyte(ADV_BASE + OFF_BOSS_ACTIVE) == 1,
            string.format("Expected Boss Rush Stage %d locked directly in boss chamber", ns))
        check(memory.readbyte(ADV_BASE + OFF_BOSS_TYPE) == expected_types[ns],
            string.format("Expected Boss Rush Stage %d boss_type=%d, got %d",
                ns, expected_types[ns], memory.readbyte(ADV_BASE + OFF_BOSS_TYPE)))
        check(r16(ADV_BASE + OFF_CAM_X) == r16(ADV_BASE + OFF_BOSS_CAM),
            string.format("Expected cam_x==boss_cam_x on Boss Rush Stage %d", ns))
        step_n(20)
        check(memory.readbyte(ADDR_STATE) == STATE_PLAY and memory.readbyte(ADDR_P_ALIVE) == 1 and memory.readbyte(ADV_BASE + OFF_HP) == 3,
            string.format("Expected stable boss combat + godmode on Boss Rush Stage %d", ns))
    end
    -- Defeat 11th boss (Stage 10: Winter Palace Yuki-Onna) -> ADVENTURE CLEAR! (STATE_MATCH_END)
    memory.writebyte(ADV_BASE + OFF_BOSS_HP, 0)
    memory.writebyte(ADV_BASE + OFF_CLEAR, 1)
    local rush_clear = false
    for _ = 1, 120 do
        if memory.readbyte(ADDR_STATE) == STATE_MATCH_END then rush_clear = true; break end
        step_n(1)
    end
    check(rush_clear, "Expected ADVENTURE CLEAR! (STATE_MATCH_END) after defeating all 11 Boss Rush bosses")
    log("[9] BOSS RUSH MODE: menu=OK godmode=OK all_11_bosses=OK clear=OK")
end

test_boss_rush()

log("ALL 8 BOWKAI VERIFICATION CHECKS PASSED!")
os.exit(0)
