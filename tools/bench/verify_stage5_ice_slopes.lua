-- Regression check: Stage 5-1 slippery 45-degree ice-top slopes and 4-block Drill Gate.
-- Run from repo root:
--   HOME=/tmp/fceux-home QT_QPA_PLATFORM=xcb SDL_AUDIODRIVER=dummy LIBGL_ALWAYS_SOFTWARE=1 \
--     xvfb-run -a fceux --sound 0 --loadlua tools/bench/verify_stage5_ice_slopes.lua build/Bowkai.nes

emu.speedmode("maximum")
local SCRIPT_DIR = debug.getinfo(1, "S").source:match("^@?(.*[/\\])") or "./"
local REPO_ROOT = SCRIPT_DIR .. "../../"
local LOG = assert(io.open(REPO_ROOT .. "build/verify_stage5_ice_slopes.log", "w"))
local function log(s) LOG:write(s .. "\n"); LOG:flush() end
local function fail(msg) log("FAIL: " .. msg); LOG:close(); os.exit(1) end
local function check(cond, msg) if not cond then fail(msg) end end

local SYM = {}
for line in io.lines(REPO_ROOT .. "build/labels.txt") do
  local a, n = line:match("^al%s+(%x+)%s+%.(.+)$")
  if a and n then SYM[n] = tonumber(a, 16) end
end

local GAME_STATE    = assert(SYM["_game_state"])
local ADV_STAGE_OPT = assert(SYM["_adv_stage_opt"])
local P_INVULN      = assert(SYM["_p_invuln"])
local P_ARRTYPE     = assert(SYM["_p_arrtype"])
local P_SPEC_CNT    = assert(SYM["_p_spec_cnt"])
local ADV_SEEN_PUPS = assert(SYM["_adv_seen_pups"])
local ARENA_MAP     = 0x6000
local ADV_PX        = 0x7C00
local ADV_PY        = 0x7C02
local ADV_CAM_X     = 0x7C04
local ADV_CAM_Y     = 0x7C06

local function rd16(a) return memory.readbyte(a) + memory.readbyte(a+1)*256 end
local function wr16(a, v) memory.writebyte(a, v % 256); memory.writebyte(a+1, math.floor(v/256)) end
local function step(n, pad) for _=1,n do if pad then joypad.set(1, pad) end emu.frameadvance() end end
local function tile_at(c, r) return memory.readbyte(ARENA_MAP + r * 96 + c) end
local function warp(px, py, n)
  local stable, lx, ly = 0, -1, -1
  for f=1,220 do
    wr16(ADV_PX, px); wr16(ADV_PY, py)
    memory.writebyte(P_INVULN, 240)
    emu.frameadvance()
    local cx, cy = rd16(ADV_CAM_X), rd16(ADV_CAM_Y)
    if cx == lx and cy == ly then stable = stable + 1 else stable = 0 end
    lx, ly = cx, cy
    if f >= n and stable >= 6 then break end
  end
end

-- Enter Stage 5-1 (stage_idx = 4, zone = 0)
step(90); step(4, {start=true}); step(40)
if memory.readbyte(GAME_STATE) == 1 then step(4, {start=true}); step(40) end
memory.writebyte(ADV_STAGE_OPT, 4); step(4, {start=true})
for _=1,360 do if memory.readbyte(GAME_STATE) == 4 then break end emu.frameadvance() end
memory.writebyte(ADV_SEEN_PUPS, 0xFF); memory.writebyte(ADV_SEEN_PUPS + 1, 0xFF)
step(15)

-- 1. Verify slippery ice-top 45-deg slopes are in arena_map (0xBF '\' and 0xBE '/')
check(tile_at(4, 37) == 0xBF, "Expected 0xBF (ice_downward_slope) at (4,37), got " .. string.format("0x%02X", tile_at(4, 37)))
check(tile_at(8, 46) == 0xBE, "Expected 0xBE (ice_upward_slope) at (8,46), got " .. string.format("0x%02X", tile_at(8, 46)))
log("PASS 1: Ice-top slope tiles 0xBF ('\\') and 0xBE ('/') present in Stage 5-1 arena_map!")

-- 2. Hands-off downhill auto-slide on 0xBF ('\')
warp(32, 444, 24)
local x0, y0 = rd16(ADV_PX), rd16(ADV_PY)
for _=1,40 do memory.writebyte(P_INVULN, 240); emu.frameadvance() end
local x1, y1 = rd16(ADV_PX), rd16(ADV_PY)
log(string.format("Slide 3 ('\\' 0xBF) hands-off: (%d,%d) -> (%d,%d)", x0, y0, x1, y1))
check(x1 > x0 + 16 and y1 > y0 + 16, "Bowkai must auto-slide down-right on slippery 0xBF slope!")
log("PASS 2: Hands-off downhill auto-slide on 0xBF ('\\') verified!")

-- 3. Hands-off downhill auto-slide on 0xBE ('/')
warp(80, 348, 24)
x0, y0 = rd16(ADV_PX), rd16(ADV_PY)
for _=1,45 do memory.writebyte(P_INVULN, 240); emu.frameadvance() end
x1, y1 = rd16(ADV_PX), rd16(ADV_PY)
log(string.format("Slide 2 ('/' 0xBE) hands-off: (%d,%d) -> (%d,%d)", x0, y0, x1, y1))
check(x1 < x0 - 14 and y1 > y0 + 14, "Bowkai must auto-slide down-left on slippery 0xBE slope!")
log("PASS 3: Hands-off downhill auto-slide on 0xBE ('/') verified!")

-- 4. Verify 4-block-high Drill Timed Door 'd' at (78, 51..54)
for r=51,54 do
  check(tile_at(78, r) ~= 0, string.format("5-1 Drill Gate (78,%d) must start CLOSED!", r))
end
log("PASS 4: All 4 tiles of Drill Gate (78, 51..54) start closed!")

-- 5. Stand under GG (71..72, 47..48), shoot Drill Arrow UP
warp(568, 496, 36)
if SYM["_p_vx"] then memory.writebyte(SYM["_p_vx"], 0) end
memory.writebyte(P_INVULN, 0)
step(6)
for _=1,14 do
  memory.writebyte(P_ARRTYPE, 4)
  memory.writebyte(P_SPEC_CNT, 10)
  joypad.set(1, {up=true, B=true})
  emu.frameadvance()
end
step(6, {up=true})
step(36)
for r=51,54 do
  check(tile_at(78, r) == 0, string.format("5-1 Drill Gate (78,%d) MUST OPEN when Drill hits GG! (got 0x%02X)", r, tile_at(78, r)))
end
log("PASS 5: Drill Arrow opened ALL 4 tiles of Drill Gate (78, 51..54)!")
log("STAGE5_ICE_SLOPES_AND_4GATE_ALL_PASS")
LOG:close()
os.exit(0)
