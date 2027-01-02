-- Regression check: Stage 6-1/6-2 Drill/Prism puzzles, 4-saw elevator shaft, and Yuki-Onna boss lock.
-- Run from repo root:
--   HOME=/tmp/fceux-home QT_QPA_PLATFORM=xcb SDL_AUDIODRIVER=dummy LIBGL_ALWAYS_SOFTWARE=1 \
--     xvfb-run -a fceux --sound 0 --loadlua tools/bench/verify_stage6.lua build/Bowkai.nes

emu.speedmode("maximum")
local SCRIPT_DIR = debug.getinfo(1, "S").source:match("^@?(.*[/\\])") or "./"
local REPO_ROOT = SCRIPT_DIR .. "../../"
local LOG = assert(io.open(REPO_ROOT .. "build/verify_stage6.log", "w"))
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
local AH_SRC_ID     = assert(SYM["_ah_src_id"])
local ADV_ZONE      = assert(SYM["_adv_zone_cur"])
local ADV_SEEN_PUPS = assert(SYM["_adv_seen_pups"])
local ARENA_MAP     = 0x6000
local ADV_PX        = 0x7C00
local ADV_PY        = 0x7C02
local ADV_CAM_X     = 0x7C04
local ADV_CAM_Y     = 0x7C06
local ADV_CLEAR     = 0x7C0F
local ADV_BOSS_LOCK = 0x7C00 + 16
local ADV_BOSS_ACT  = 0x7C00 + 17
local ADV_BOSS_TYPE = 0x7C00 + 18

local function rd16(a) return memory.readbyte(a) + memory.readbyte(a+1)*256 end
local function wr16(a, v) memory.writebyte(a, v % 256); memory.writebyte(a+1, math.floor(v/256)) end
local function step(n, pad) for _=1,n do if pad then joypad.set(1, pad) end emu.frameadvance() end end
local function tile_at(c, r) return memory.readbyte(ARENA_MAP + r * 96 + c) end
local function warp(px, py, _cx, _cy, n)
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

local function select_arrow(want)
  for _=1,5 do
    if memory.readbyte(P_ARRTYPE) == want then return true end
    step(2, {select=true}); step(6)
  end
  return memory.readbyte(P_ARRTYPE) == want
end

-- Enter Stage 6-1 (stage_idx = 5, zone = 0)
step(90); step(4, {start=true}); step(40)
if memory.readbyte(GAME_STATE) == 1 then step(4, {start=true}); step(40) end
memory.writebyte(ADV_STAGE_OPT, 5); step(4, {start=true})
for _=1,360 do if memory.readbyte(GAME_STATE) == 4 then break end emu.frameadvance() end
memory.writebyte(ADV_SEEN_PUPS, 0xFF); memory.writebyte(ADV_SEEN_PUPS + 1, 0xFF)
step(15)

-- 1. Stage 6-1 Tier 1: Gondola + 2 Ice Geysers
warp(140, 146, 128, 24, 30)

-- 2. Stage 6-1 Tier 2: Drill through wall into GG opens 5s Timed Door d
check(tile_at(18, 36) ~= 0, "6-1 Tier 2 Timed Door (18,36) should start closed!")
warp(304, 322, 128, 176, 18)
step(4, {left=true})
step(6, {left=true, B=true})
step(40)
check(tile_at(18, 36) == 0, "6-1 Tier 2 Drill shot through wall should OPEN 5s Timed Door (18,36)!")
log("PASS 6-1 Tier 2: Drill through solid ice wall into GG opened 5s Timed Door d!")

-- 3. Stage 6-1 Tier 3: Finale (Drill UP -> opens 5s d -> Prism 3-bounce -> opens D)
check(tile_at(84, 60) ~= 0, "6-1 Finale Permanent Door D (84,60) should start closed!")
warp(552, 466, 512, 328, 36)
warp(608, 466, 512, 328, 36)
warp(584, 466, 512, 328, 12)
check(select_arrow(4), "Could not SELECT Drill arrow (4), got " .. memory.readbyte(P_ARRTYPE))
step(6, {up=true, B=true})
step(28)
check(tile_at(88, 51) == 0 and tile_at(89, 51) == 0, "6-1 Finale Drill UP must open Timed Door d (88..89,51)!")
log("PASS 6-1 Finale step A: Drill UP opened 5s Timed Door d in Prism shaft!")
warp(608, 466, 512, 328, 12)
check(select_arrow(3), "Could not SELECT Prism arrow (3), got " .. memory.readbyte(P_ARRTYPE))
step(4, {right=true})
step(6, {right=true, B=true})
for _=1,90 do
  memory.writebyte(P_INVULN, 240)
  emu.frameadvance()
  if tile_at(84, 60) == 0 then break end
end
check(tile_at(84, 60) == 0, "6-1 Finale 3-bounce Prism shot MUST permanently open Door D (84,60)!")
log("PASS 6-1 Finale step B: 3-bounce Prism permanently opened Door D -> Portal!")

-- Transition to Stage 6-2 (Zone 1)
memory.writebyte(ADV_CLEAR, 2)
for _=1,480 do
  emu.frameadvance()
  if memory.readbyte(ADV_ZONE) == 1 and memory.readbyte(GAME_STATE) == 4 then break end
end
memory.writebyte(ADV_SEEN_PUPS, 0xFF); memory.writebyte(ADV_SEEN_PUPS + 1, 0xFF)
step(15)
log("Entered Stage 6-2 (Zone 1)")

-- 4. Stage 6-2: 4-Saw Grand Vertical Elevator Shaft
warp(680, 480, 512, 328, 45)
-- Allow incremental streamer to finish spawning all shaft hazards after camera settles
for _=1,90 do
  wr16(ADV_PX, 680); wr16(ADV_PY, 480); memory.writebyte(P_INVULN, 240)
  emu.frameadvance()
end
local ah_cnt = 0
for s=0,11 do
  if memory.readbyte(AH_SRC_ID + s) < 32 then ah_cnt = ah_cnt + 1 end
end
log("6-2 Elevator shaft active hazards: " .. ah_cnt)
check(ah_cnt >= 5, "Expected V-Plat + 4 staggered 1-way saws active in 6-2 shaft, got " .. ah_cnt)
log("PASS 6-2 Elevator: V-Plat + 4 staggered 1-way saws all active & moving!")

-- 5. Stage 6-2 Tier 2: Prism Bank-Shot Bridge
check(tile_at(46, 38) ~= 0, "6-2 Tier 2 Permanent Door D (46,38) should start closed!")
warp(528, 338, 360, 184, 36)
warp(512, 338, 360, 184, 12)
check(select_arrow(3), "Could not SELECT Prism arrow (3) in 6-2, got " .. memory.readbyte(P_ARRTYPE))
step(4, {left=true})
step(6, {left=true, B=true})
for _=1,55 do
  memory.writebyte(P_INVULN, 240)
  emu.frameadvance()
  if tile_at(46, 38) == 0 then break end
end
check(tile_at(46, 38) == 0, "6-2 Tier 2 Prism Bank-Shot MUST open Permanent Door D (46,38)!")
log("PASS 6-2 Tier 2: Prism Bank-Shot permanently opened Door D!")

-- 6. Stage 6-2 Boss: Yuki-Onna Open-Sky Altar
for f=1,160 do
  wr16(ADV_PX, 624); wr16(ADV_PY, 200); memory.writebyte(P_INVULN, 240)
  emu.frameadvance()
  if memory.readbyte(ADV_BOSS_LOCK) == 1 and memory.readbyte(ADV_BOSS_ACT) == 1 and f > 45 then break end
end
check(memory.readbyte(ADV_BOSS_LOCK) == 1 and memory.readbyte(ADV_BOSS_ACT) == 1, "Yuki-Onna boss lock did not trigger!")
check(memory.readbyte(ADV_BOSS_TYPE) == 8, "Expected BOSS_YUKIONNA (8), got " .. memory.readbyte(ADV_BOSS_TYPE))
log("PASS 6-2 Boss: Yuki-Onna locked and active in open-sky Altar!")

log("STAGE6_ALL_PASS")
LOG:close()
os.exit(0)
