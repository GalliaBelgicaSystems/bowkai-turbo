-- Per-bank, NMI/IRQ, and sub-function cycle micro-profiler for Stage 5-2 and Stage 6-1.
-- Resolves all hook addresses dynamically from build/labels.txt.
-- Run from repo root:
--   HOME=/tmp/fceux-home QT_QPA_PLATFORM=xcb SDL_AUDIODRIVER=dummy LIBGL_ALWAYS_SOFTWARE=1 \
--     xvfb-run -a fceux --sound 0 --loadlua tools/bench/profile_micro.lua build/Bowkai.nes
-- Writes build/profile_micro.log.

emu.speedmode("maximum")
local SCRIPT_DIR = debug.getinfo(1, "S").source:match("^@?(.*[/\\])") or "./"
local REPO_ROOT = SCRIPT_DIR .. "../../"
local LOG = assert(io.open(REPO_ROOT .. "build/profile_micro.log", "w"))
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
local ADV_ZONE       = assert(SYM["_adv_zone_cur"])
local MMC1_BANK      = assert(SYM["_mmc1_bank"])
local PPU_WAIT_ENTRY = assert(SYM["_ppu_wait_nmi"])
local PPU_WAIT_RET   = PPU_WAIT_ENTRY + 10
local MMC1_SET_BANK  = assert(SYM["_mmc1_set_bank"])

local ADV_PX    = 0x7C00
local ADV_PY    = 0x7C02
local ADV_HP    = 0x7C0C
local ADV_CLEAR = 0x7C0F

local function rd16(a) return memory.readbyte(a) + memory.readbyte(a+1)*256 end
local function wr16(a, v) memory.writebyte(a, v % 256); memory.writebyte(a+1, math.floor(v/256) % 256) end
local function step(n, pad) for _=1,n do if pad then joypad.set(1, pad) end emu.frameadvance() end end

-- Find RTI (0x40) of NMI and IRQ
local nmi_start = rd16(0xFFFA)
local irq_start = rd16(0xFFFE)
local nmi_rti, irq_rti = 0, 0
for a = nmi_start, nmi_start + 512 do if memory.readbyte(a) == 0x40 then nmi_rti = a; break end end
for a = irq_start, irq_start + 256 do if memory.readbyte(a) == 0x40 then irq_rti = a; break end end
log(string.format("NMI=$%04X..$%04X  IRQ=$%04X..$%04X", nmi_start, nmi_rti, irq_start, irq_rti))

local active = false
local cur = "idle"
local stack_b = {}
local last_c = 0
local tot = {}
local nframes = 0

local function switch_to(b)
  if not active then cur = b; return end
  local now = debugger.getcyclescount()
  if last_c > 0 and now > last_c then tot[cur] = (tot[cur] or 0) + (now - last_c) end
  last_c = now
  cur = b
end

memory.registerexec(nmi_start, function()
  if not active then return end
  table.insert(stack_b, cur)
  switch_to("NMI")
end)
memory.registerexec(nmi_rti, function()
  if not active or #stack_b == 0 then return end
  switch_to(table.remove(stack_b))
end)
memory.registerexec(irq_start, function()
  if not active then return end
  table.insert(stack_b, cur)
  switch_to("IRQ")
end)
memory.registerexec(irq_rti, function()
  if not active or #stack_b == 0 then return end
  switch_to(table.remove(stack_b))
end)

memory.registerexec(PPU_WAIT_RET, function()
  if not active then return end
  last_c = debugger.getcyclescount()
  stack_b = {}
  cur = "main_top"
end)
memory.registerexec(PPU_WAIT_ENTRY, function()
  if not active then return end
  switch_to("wait_nmi")
  nframes = nframes + 1
end)
memory.registerexec(MMC1_SET_BANK, function()
  if not active then return end
  switch_to("b" .. tostring(memory.getregister("a")))
end)

local function hook_bank(sym_name, bank_id, bucket)
  local addr = SYM[sym_name]
  if not addr then return end
  memory.registerexec(addr, function()
    if active and memory.readbyte(MMC1_BANK) == bank_id then switch_to(bucket) end
  end)
end

-- Bank 1 sub-phases
hook_bank("_adv_step_b1",            1, "b1_player")
hook_bank("_fast_adv_plr_post_b1",   1, "b1_post_cam_arr")
hook_bank("_fast_adv_sync_screen",   1, "b1_sync_scr")

-- Bank 2 sub-phases
hook_bank("_adv_render_sprites_b2",  2, "b2_plr_torii")
hook_bank("_fast_adv_arr_oam_b2",    2, "b2_arr_pt_oam")
hook_bank("_fast_adv_en_oam_b2",     2, "b2_en_oam_plus_clip")
hook_bank("_fast_oam_hide_b2",       2, "b2_oam_hide")

-- Bank 5 sub-phases
hook_bank("_tall_stream_b5",         5, "b5_tall_stream")
hook_bank("_tall_store_scroll_b5",   5, "b5_tall_scroll")
hook_bank("_adv_step_enemies_boss_b5", 5, "b5_actors_top")
hook_bank("_fast_adv_enemies_b5",    5, "b5_enemies_saws")

-- Bank 13 sub-phases
hook_bank("_fast_b13_springs_step",  13, "b13_springs_step")
hook_bank("_fast_b13_step_plats",    13, "b13_plats")
hook_bank("_fast_b13_step_icicles",  13, "b13_icicles")
hook_bank("_fast_b13_step_ent",      13, "b13_step_ent_exhz")

-- Dispatchers
if SYM["_adv_b13_dispatch"] then
  memory.registerexec(SYM["_adv_b13_dispatch"], function()
    if active and memory.readbyte(MMC1_BANK) == 13 then
      local fn = memory.getregister("a")
      switch_to(fn == 3 and "b13_oam" or ("b13_step_fn" .. tostring(fn)))
    end
  end)
end
if SYM["_adv_b11_dispatch"] then
  memory.registerexec(SYM["_adv_b11_dispatch"], function()
    if active and memory.readbyte(MMC1_BANK) == 11 then
      switch_to("b11_fn" .. tostring(memory.getregister("a")))
    end
  end)
end

-- Boot into Stage 5-2
step(90); step(4, {start=true}); step(40)
if memory.readbyte(GAME_STATE) == 1 then step(4, {start=true}); step(40) end
memory.writebyte(ADV_STAGE_OPT, 4); step(4, {start=true})
for _=1,360 do if memory.readbyte(GAME_STATE) == 4 then break end emu.frameadvance() end
memory.writebyte(ADV_CLEAR, 2)
for _=1,480 do
  emu.frameadvance()
  if memory.readbyte(ADV_ZONE) == 1 and memory.readbyte(GAME_STATE) == 4 then break end
end
memory.writebyte(ADV_SEEN_PUPS, 0xFF); memory.writebyte(ADV_SEEN_PUPS + 1, 0xFF); step(15)

local function run_sub(label, px, py)
  tot = {}; nframes = 0; last_c = 0; cur = "wait_nmi"
  wr16(ADV_PX, px); wr16(ADV_PY, py)
  step(10)
  last_c = debugger.getcyclescount()
  active = true
  for f=1,240 do
    memory.writebyte(ADV_HP, 5)
    memory.writebyte(P_INVULN, 240)
    local pad = {right = true}
    if (f % 38) < 12 then pad.A = true end
    if (f % 26) >= 1 and (f % 26) <= 5 then pad.B = true end
    joypad.set(1, pad)
    emu.frameadvance()
  end
  active = false
  log("==== " .. label .. " (" .. tostring(nframes) .. " frames) ====")
  local list = {}
  local sum_work = 0
  for k, v in pairs(tot) do
    local avg = math.floor(v / math.max(1, nframes))
    table.insert(list, { k = k, avg = avg })
    if k ~= "wait_nmi" and k ~= "NMI" then sum_work = sum_work + avg end
  end
  table.sort(list, function(a, b) return a.avg > b.avg end)
  log("  Total work avg (incl IRQ, excl NMI/wait): " .. tostring(sum_work))
  for _, it in ipairs(list) do
    log(string.format("  %-22s %6d cyc/frame", it.k, it.avg))
  end
end

run_sub("Stage 5-2 (Z1)", 32, 490)

step(2, {select=true, start=true}); step(30)
memory.writebyte(ADV_STAGE_OPT, 5); step(4, {start=true})
for _=1,360 do if memory.readbyte(GAME_STATE) == 4 then break end emu.frameadvance() end
memory.writebyte(ADV_SEEN_PUPS, 0xFF); memory.writebyte(ADV_SEEN_PUPS + 1, 0xFF); step(15)

run_sub("Stage 6-1 (Z0)", 40, 490)

LOG:close()
os.exit(0)
