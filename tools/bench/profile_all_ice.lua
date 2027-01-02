-- 6-stage Ice benchmark: CPU work cycles, VBlank overruns, and diagonal scroll-clamp stalls.
-- Run from repo root:
--   HOME=/tmp/fceux-home QT_QPA_PLATFORM=xcb SDL_AUDIODRIVER=dummy LIBGL_ALWAYS_SOFTWARE=1 \
--     xvfb-run -a fceux --sound 0 --loadlua tools/bench/profile_all_ice.lua build/Bowkai.nes
-- Writes build/profile_all_ice.log.

emu.speedmode("maximum")
local SCRIPT_DIR = debug.getinfo(1, "S").source:match("^@?(.*[/\\])") or "./"
local REPO_ROOT = SCRIPT_DIR .. "../../"
local LOG = assert(io.open(REPO_ROOT .. "build/profile_all_ice.log", "w"))
local function log(s) LOG:write(s .. "\n"); LOG:flush() end

local SYM = {}
for line in io.lines(REPO_ROOT .. "build/labels.txt") do
  local a, n = line:match("^al%s+(%x+)%s+%.(.+)$")
  if a and n then SYM[n] = tonumber(a, 16) end
end

local GAME_STATE     = assert(SYM["_game_state"])
local ADV_STAGE_OPT  = assert(SYM["_adv_stage_opt"])
local P_INVULN       = assert(SYM["_p_invuln"])
local ADV_SEEN_PUPS  = assert(SYM["_adv_seen_pups"])
local ADV_VRAM_SEQ   = assert(SYM["_adv_vram_seq"])
local ADV_VRAM_ACK   = assert(SYM["_adv_vram_ack"])
local ADV_ZONE       = assert(SYM["_adv_zone_cur"])
local MMC1_BANK      = assert(SYM["_mmc1_bank"])
local PPU_WAIT_ENTRY = assert(SYM["_ppu_wait_nmi"])
local PPU_WAIT_RET   = PPU_WAIT_ENTRY + 10
local MMC1_SET_BANK  = assert(SYM["_mmc1_set_bank"])
local FRAME_CNT1     = memory.readbyte(PPU_WAIT_ENTRY + 5)

local ADV_PX    = 0x7C00
local ADV_PY    = 0x7C02
local ADV_CAM_X = 0x7C04
local ADV_CAM_Y = 0x7C06
local ADV_HP    = 0x7C0C
local ADV_CLEAR = 0x7C0F
local ADV_LCC   = 0x7C1F
local ADV_LCR   = 0x7C20
local ADV_LOCK  = 0x7C23
local ADV_COLS  = 0x7CFD
local ADV_ROWS  = 0x7CFE

local function rd16(a) return memory.readbyte(a) + memory.readbyte(a+1)*256 end
local function wr16(a, v) memory.writebyte(a, v % 256); memory.writebyte(a+1, math.floor(v/256) % 256) end
local function step(n, pad) for _=1,n do if pad then joypad.set(1, pad) end emu.frameadvance() end end

local prof_active = false
local frame_start_cyc = 0
local frame_start_fc1 = 0
local last_ts = 0
local cur_bucket = "other"
local cur_frame_banks = {}
local stats = nil

local function reset_stats()
  stats = {
    frames = 0,
    overruns = 0,
    lag_fceux = 0,
    vram_stall = 0,
    scroll_clamp_x = 0,
    scroll_clamp_y = 0,
    diag_both_pend = 0,
    work_list = {},
    full_list = {},
    bank_tot = {},
    worst_frames = {},
  }
end

local function flush_bucket(now)
  if not prof_active then return end
  local dt = now - last_ts
  if dt > 0 then
    cur_frame_banks[cur_bucket] = (cur_frame_banks[cur_bucket] or 0) + dt
  end
  last_ts = now
end

local prev_wait_ret_cyc = 0

memory.registerexec(PPU_WAIT_RET, function()
  local now = debugger.getcyclescount()
  if prof_active and prev_wait_ret_cyc > 0 then
    table.insert(stats.full_list, now - prev_wait_ret_cyc)
  end
  prev_wait_ret_cyc = now
  frame_start_cyc = now
  frame_start_fc1 = memory.readbyte(FRAME_CNT1)
  cur_frame_banks = {}
  cur_bucket = "b" .. tostring(memory.readbyte(MMC1_BANK))
  last_ts = now
end)

memory.registerexec(MMC1_SET_BANK, function()
  if not prof_active or frame_start_cyc == 0 then return end
  local now = debugger.getcyclescount()
  flush_bucket(now)
  cur_bucket = "b" .. tostring(memory.getregister("a"))
end)

local nmi_addr = rd16(0xFFFA)
local irq_addr = rd16(0xFFFE)
log(string.format("FRAME_CNT1=$%02X NMI=$%04X IRQ=$%04X", FRAME_CNT1, nmi_addr, irq_addr))

memory.registerexec(PPU_WAIT_ENTRY, function()
  if not prof_active or frame_start_cyc == 0 then return end
  local now = debugger.getcyclescount()
  flush_bucket(now)
  local work = now - frame_start_cyc
  local fc1_now = memory.readbyte(FRAME_CNT1)
  local overran = (fc1_now ~= frame_start_fc1)
  stats.frames = stats.frames + 1
  if overran then stats.overruns = stats.overruns + 1 end
  table.insert(stats.work_list, work)
  for k, v in pairs(cur_frame_banks) do
    stats.bank_tot[k] = (stats.bank_tot[k] or 0) + v
  end
  if overran then
    local parts = {}
    for k, v in pairs(cur_frame_banks) do
      if v >= 400 then table.insert(parts, string.format("%s=%d", k, v)) end
    end
    table.sort(parts)
    table.insert(stats.worst_frames, {
      w = work,
      s = string.format(
        "f=%d work=%d gs=%d lock=%d cam=(%d,%d) [%s]",
        stats.frames, work, memory.readbyte(GAME_STATE), memory.readbyte(ADV_LOCK), rd16(ADV_CAM_X), rd16(ADV_CAM_Y), table.concat(parts, " ")
      )
    })
    table.sort(stats.worst_frames, function(a, b) return a.w > b.w end)
    if #stats.worst_frames > 10 then table.remove(stats.worst_frames) end
  end
end)

local function boot_stage(stage_idx, zone)
  memory.writebyte(ADV_STAGE_OPT, stage_idx)
  if zone == 1 then
    memory.writebyte(ADV_CLEAR, 2)
    for _=1,480 do
      emu.frameadvance()
      if memory.readbyte(ADV_ZONE) == 1 and memory.readbyte(GAME_STATE) == 4 then break end
    end
  end
  memory.writebyte(ADV_SEEN_PUPS, 0xFF); memory.writebyte(ADV_SEEN_PUPS + 1, 0xFF)
  step(15)
end

-- Initial boot into Stage 4-1
step(90); step(4, {start=true}); step(40)
if memory.readbyte(GAME_STATE) == 1 then step(4, {start=true}); step(40) end
memory.writebyte(ADV_STAGE_OPT, 3); step(4, {start=true})
for _=1,360 do if memory.readbyte(GAME_STATE) == 4 then break end emu.frameadvance() end
memory.writebyte(ADV_SEEN_PUPS, 0xFF); memory.writebyte(ADV_SEEN_PUPS + 1, 0xFF)
step(15)

local function run_profile(name, waypoints)
  reset_stats()
  prev_wait_ret_cyc = 0
  frame_start_cyc = 0
  prof_active = true

  for _, wp in ipairs(waypoints) do
    prof_active = false
    for _=1,90 do
      wr16(ADV_PX, wp[1]); wr16(ADV_PY, wp[2])
      memory.writebyte(ADV_HP, 5)
      memory.writebyte(P_INVULN, 240)
      emu.frameadvance()
    end
    prev_wait_ret_cyc = 0
    frame_start_cyc = 0
    prof_active = true
    local dir = wp[3] or "right"
    local nframes = wp[4] or 180
    for f=1,nframes do
      memory.writebyte(ADV_HP, 5) -- pin HP (pit damage bypasses p_invuln)
      memory.writebyte(P_INVULN, 240)
      local pad = {}
      if dir == "right" then pad.right = true elseif dir == "left" then pad.left = true end
      if (f % 38) < 12 then pad.A = true end
      if (f % 26) >= 1 and (f % 26) <= 5 then pad.B = true end -- draw & release arrow
      joypad.set(1, pad)

      emu.frameadvance()
      if emu.lagged() then stats.lag_fceux = stats.lag_fceux + 1 end
      if memory.readbyte(ADV_VRAM_SEQ) ~= memory.readbyte(ADV_VRAM_ACK) then
        stats.vram_stall = stats.vram_stall + 1
      end
      local camx, camy = rd16(ADV_CAM_X), rd16(ADV_CAM_Y)
      local lcc, lcr = memory.readbyte(ADV_LCC), memory.readbyte(ADV_LCR)
      local rows = memory.readbyte(ADV_ROWS)
      local want_c = math.floor(camx / 8)
      local want_r = math.floor(camy / 8) - 3
      if want_r + 30 > rows then want_r = rows - 30 end
      if want_r < 0 then want_r = 0 end
      if want_c ~= lcc and want_r ~= lcr then
        stats.diag_both_pend = stats.diag_both_pend + 1
      end
      local lox = lcc * 8
      local loy = (lcr + 3) * 8
      if camx < lox or camx > lox + 23 then stats.scroll_clamp_x = stats.scroll_clamp_x + 1 end
      if camy < loy or camy > loy + 7 then stats.scroll_clamp_y = stats.scroll_clamp_y + 1 end
    end
  end

  prof_active = false
  table.sort(stats.work_list)
  local n = #stats.work_list
  local sum = 0
  for _, v in ipairs(stats.work_list) do sum = sum + v end
  local avg = n > 0 and math.floor(sum / n) or 0
  local p50 = n > 0 and stats.work_list[math.max(1, math.floor(n * 0.50))] or 0
  local p95 = n > 0 and stats.work_list[math.max(1, math.floor(n * 0.95))] or 0
  local p99 = n > 0 and stats.work_list[math.max(1, math.floor(n * 0.99))] or 0
  local mx  = n > 0 and stats.work_list[n] or 0

  log("================================================================")
  log(string.format("%s (%d frames):", name, stats.frames))
  log(string.format("  CPU work cycles (budget ~27300): avg=%d  p50=%d  p95=%d  p99=%d  MAX=%d", avg, p50, p95, p99, mx))
  log(string.format("  VBlank overruns (true 30fps drops): %d / %d (%.1f%%) | fceux_lag=%d | vram_unacked=%d",
    stats.overruns, stats.frames, (stats.overruns * 100.0) / math.max(1, stats.frames), stats.lag_fceux, stats.vram_stall))
  log(string.format("  Scroll clamp stalls: clamp_Y=%d  clamp_X=%d  diag_both_pending=%d",
    stats.scroll_clamp_y, stats.scroll_clamp_x, stats.diag_both_pend))

  local blist = {}
  for k, v in pairs(stats.bank_tot) do
    table.insert(blist, { k = k, avg = math.floor(v / math.max(1, stats.frames)) })
  end
  table.sort(blist, function(a, b) return a.avg > b.avg end)
  local bstr = {}
  for _, it in ipairs(blist) do
    if it.avg >= 20 then table.insert(bstr, string.format("%s:%d", it.k, it.avg)) end
  end
  log("  Avg cycles by PRG bank: " .. table.concat(bstr, "  "))
  for _, wf in ipairs(stats.worst_frames) do
    log("  WORST: " .. wf.s)
  end
end

-- Stage 4-1 (128x52)
run_profile("Stage 4-1 (Z0)", {
  {32, 380, "right", 200},
  {320, 320, "right", 200},
  {640, 260, "right", 200},
})

boot_stage(3, 1)
run_profile("Stage 4-2 (Z1)", {
  {32, 380, "right", 200},
  {360, 340, "right", 200},
  {680, 260, "right", 200},
})

step(2, {select=true, start=true}); step(30)
memory.writebyte(ADV_STAGE_OPT, 4); step(4, {start=true})
for _=1,360 do if memory.readbyte(GAME_STATE) == 4 then break end emu.frameadvance() end
memory.writebyte(ADV_SEEN_PUPS, 0xFF); memory.writebyte(ADV_SEEN_PUPS + 1, 0xFF); step(15)

run_profile("Stage 5-1 (Z0)", {
  {48, 300, "right", 200},
  {300, 440, "right", 200},
  {560, 440, "left",  200},
})

boot_stage(4, 1)
run_profile("Stage 5-2 (Z1)", {
  {32, 490, "right", 200},
  {400, 470, "right", 200},
  {640, 420, "left",  200},
})

step(2, {select=true, start=true}); step(30)
memory.writebyte(ADV_STAGE_OPT, 5); step(4, {start=true})
for _=1,360 do if memory.readbyte(GAME_STATE) == 4 then break end emu.frameadvance() end
memory.writebyte(ADV_SEEN_PUPS, 0xFF); memory.writebyte(ADV_SEEN_PUPS + 1, 0xFF); step(15)

run_profile("Stage 6-1 (Z0)", {
  {40, 490, "right", 200},
  {360, 380, "right", 200},
  {640, 280, "left",  200},
})

boot_stage(5, 1)
run_profile("Stage 6-2 (Z1)", {
  {40, 490, "right", 200},
  {320, 360, "right", 200},
  {520, 220, "right", 200},
})

LOG:close()
os.exit(0)
