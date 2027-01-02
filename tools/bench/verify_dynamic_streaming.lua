-- Regression check: dynamic entity streaming (respawn alive, keep dead dead, one-shot pickups)
-- and 12-slot active hazard pool (slot 11 / ah2[7] stepping in BANK13 ASM).
-- Run from repo root:
--   HOME=/tmp/fceux-home QT_QPA_PLATFORM=xcb SDL_AUDIODRIVER=dummy LIBGL_ALWAYS_SOFTWARE=1 \
--     xvfb-run -a fceux --sound 0 --loadlua tools/bench/verify_dynamic_streaming.lua build/Bowkai.nes

emu.speedmode("maximum")
local SCRIPT_DIR = debug.getinfo(1, "S").source:match("^@?(.*[/\\])") or "./"
local REPO_ROOT = SCRIPT_DIR .. "../../"
local LOG = assert(io.open(REPO_ROOT .. "build/verify_dynamic_streaming.log", "w"))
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
local ADV_SEEN_PUPS = assert(SYM["_adv_seen_pups"])
local ADV_PX        = 0x7C00
local ADV_PY        = 0x7C02
local ADV_CAM_X     = 0x7C04
local ADV_CAM_Y     = 0x7C06
local ADV_HP        = 0x7C0C
local ADV_EN_TYPE   = 0x7C00 + 36
local ADV_AP_TYPE   = 0x7C00 + 206

local EN_DEAD_BITS  = assert(SYM["_en_dead_bits"])
local PUP_GOT_BITS  = assert(SYM["_pup_got_bits"])
local STR_BANK      = PUP_GOT_BITS + 2
local STR_EN_CNT    = PUP_GOT_BITS + 3
local STR_HZ_CNT    = PUP_GOT_BITS + 4
local STR_PU_CNT    = PUP_GOT_BITS + 5
local AH2_ACTIVE    = assert(SYM["_ah2_active"])
local AH2_X         = assert(SYM["_ah2_x"])
local AH2_Y         = assert(SYM["_ah2_y"])
local AH2_VX        = assert(SYM["_ah2_vx"])
local AH2_MINX      = assert(SYM["_ah2_minx"])
local AH2_MAXX      = assert(SYM["_ah2_maxx"])
local EN_SRC_ID     = assert(SYM["_en_src_id"])
local AH_SRC_ID     = assert(SYM["_ah_src_id"])
local AP_SRC_ID     = assert(SYM["_ap_src_id"])
local ADV_B13_MASK  = assert(SYM["_adv_b13_mask"])

local function rd16(a) return memory.readbyte(a) + memory.readbyte(a+1)*256 end
local function wr16(a, v) memory.writebyte(a, v % 256); memory.writebyte(a+1, math.floor(v/256)) end
local function step(n, pad) for _=1,n do if pad then joypad.set(1, pad) end emu.frameadvance() end end

local function find_en_slot(rom_id)
  for s=0,9 do
    if memory.readbyte(EN_SRC_ID + s) == rom_id and memory.readbyte(ADV_EN_TYPE + s) ~= 0 then
      return s
    end
  end
  return nil
end
local function find_hz_slot(rom_id)
  for s=0,11 do
    if memory.readbyte(AH_SRC_ID + s) == rom_id then return s end
  end
  return nil
end
local function find_pu_slot(rom_id)
  for s=0,5 do
    if memory.readbyte(AP_SRC_ID + s) == rom_id and memory.readbyte(ADV_AP_TYPE + s) ~= 0 then
      return s
    end
  end
  return nil
end

local function warp_to(px, py, cx, cy, frames)
  local n = math.max(frames, 100)
  for _=1,n do
    wr16(ADV_PX, px); wr16(ADV_PY, py)
    wr16(ADV_CAM_X, cx); wr16(ADV_CAM_Y, cy)
    memory.writebyte(P_INVULN, 240)
    emu.frameadvance()
  end
end

-- Enter Stage 5-1 (stage_idx=4, zone=0, ROM tables in BANK14 -> cross-bank streaming)
step(90); step(4, {start=true}); step(40)
if memory.readbyte(GAME_STATE) == 1 then step(4, {start=true}); step(40) end
memory.writebyte(ADV_STAGE_OPT, 4); step(4, {start=true})
for _=1,360 do if memory.readbyte(GAME_STATE) == 4 then break end emu.frameadvance() end
step(10)

log(string.format("5-1 loaded: bank=%d rom_en=%d rom_hz=%d rom_pu=%d cam=(%d,%d)",
  memory.readbyte(STR_BANK), memory.readbyte(STR_EN_CNT),
  memory.readbyte(STR_HZ_CNT), memory.readbyte(STR_PU_CNT),
  rd16(ADV_CAM_X), rd16(ADV_CAM_Y)))
check(memory.readbyte(STR_BANK) == 14, "Expected Stage 5-1 str_bank=14")
check(memory.readbyte(STR_EN_CNT) == 4, "Expected 4 ROM enemies in 5-1")
check(memory.readbyte(STR_HZ_CNT) == 6, "Expected 6 ROM hazards in 5-1")
check(memory.readbyte(STR_PU_CNT) == 3, "Expected 3 ROM pickups in 5-1")

-- 1. At spawn (top-left), Saw 0 is active, Tengu 0 & bottom-right pickups are NOT loaded yet
check(find_hz_slot(0) ~= nil, "Saw 0 should be active at spawn")
check(find_en_slot(0) == nil, "Tengu 0 (x=400) should NOT be spawned at top-left start")
check(find_pu_slot(0) == nil, "Heart (520,504) should NOT be spawned at top-left start")
log("PASS 1: Initial window loaded only nearby entities")

-- 2. Move camera to (cx=260, cy=0) -> Tengu 0 (400,80) streams IN
warp_to(340, 80, 260, 0, 12)
local t0_slot = find_en_slot(0)
check(t0_slot ~= nil, "Tengu 0 should stream IN when approaching (400,80)")
log("PASS 2: Tengu 0 streamed IN to active slot " .. t0_slot)

-- 3. Leave Tengu 0 ALIVE and move to bottom-right puzzle room (cx=512, cy=328)
warp_to(500, 504, 512, 328, 12)
check(find_en_slot(0) == nil, "Alive Tengu 0 should DESPAWN after leaving area")
check((memory.readbyte(EN_DEAD_BITS) % 2) == 0, "Alive despawned Tengu 0 must NOT set dead bit!")
check(find_hz_slot(0) == nil, "Tier 1 Saw 0 should DESPAWN when in bottom-right room")
check(find_pu_slot(0) ~= nil and find_pu_slot(1) ~= nil and find_pu_slot(2) ~= nil,
  "Bottom-right Heart, Drill, Prism should stream IN!")
log("PASS 3: Alive Tengu 0 & Saw 0 despawned cleanly; bottom-right pickups streamed IN")

-- 4. Return to (cx=260, cy=0) -> Alive Tengu 0 MUST RESPAWN
warp_to(340, 80, 260, 0, 12)
t0_slot = find_en_slot(0)
check(t0_slot ~= nil, "Alive Tengu 0 MUST respawn on returning to its area!")
log("PASS 4: Alive Tengu 0 respawned on return (slot " .. t0_slot .. ")")

-- 5. KILL Tengu 0 -> en_dead_bits bit 0 flips to 1, and leaving + returning NEVER respawns it
memory.writebyte(ADV_EN_TYPE + t0_slot, 0)
warp_to(340, 80, 260, 0, 36)
check((memory.readbyte(EN_DEAD_BITS) % 2) == 1, "Killed Tengu 0 must set dead bit 0!")
warp_to(500, 504, 512, 328, 10)
warp_to(340, 80, 260, 0, 12)
check(find_en_slot(0) == nil, "Killed Tengu 0 must NEVER respawn after leaving and returning!")
log("PASS 5: Killed Tengu 0 set en_dead_bits and stayed permanently dead on return")

-- 6. Collect one-shot Heart (520,504), leave & return -> Heart stays gone, Drill/Prism reusable
memory.writebyte(ADV_SEEN_PUPS, 0xFF); memory.writebyte(ADV_SEEN_PUPS + 1, 0xFF)
warp_to(500, 498, 512, 328, 8)
memory.writebyte(ADV_HP, 2)
warp_to(520, 498, 512, 328, 12)
warp_to(500, 498, 512, 328, 36)
check((memory.readbyte(PUP_GOT_BITS) % 2) == 1, "Collected Heart must set pup_got_bits bit 0!")
warp_to(32, 96, 0, 0, 10)
warp_to(500, 504, 512, 328, 12)
check(find_pu_slot(0) == nil, "Collected Heart must NOT respawn on return!")
check(find_pu_slot(1) ~= nil and find_pu_slot(2) ~= nil, "Drill & Prism pedestals must still stream IN!")
log("PASS 6: One-shot Heart stayed collected; Drill & Prism pedestals remained reusable")

-- 7. Verify 12-slot active hazard pool (slot 11 = ah2[7] steps in BANK13 ASM)
memory.writebyte(AH2_ACTIVE + 7, 1) -- HZ_SAW
wr16(AH2_X + 14, 560)
wr16(AH2_Y + 14, 480)
memory.writebyte(AH2_VX + 7, 2)
wr16(AH2_MINX + 14, 520)
wr16(AH2_MAXX + 14, 640)
memory.writebyte(ADV_B13_MASK, bit.bor(memory.readbyte(ADV_B13_MASK), 4))
local x0 = rd16(AH2_X + 14)
step(8)
local x1 = rd16(AH2_X + 14)
log(string.format("12-slot test (slot 11 / ah2[7]): x0=%d -> x1=%d", x0, x1))
check(x1 > x0, "Slot 11 (ah2[7]) saw did not step! x0=" .. x0 .. " x1=" .. x1)
log("PASS 7: 12-slot hazard pool (slot 11 / ah2[7]) stepped cleanly in BANK13 ASM!")

log("DYNAMIC_STREAMING_AND_12_HAZARDS_ALL_PASS")
LOG:close()
os.exit(0)
