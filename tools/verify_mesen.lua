-- Mesen2 tall-stage verification (auto-boot ROM, see `make test-mesen`).
-- A: NT-vs-world at 4 settled spots (PPU-viewer equivalent).
-- B: stored scroll vs gated window every PLAY frame, overrun-aware
--    (accept gated-now / gated-prev / top-signature; shake +-2 tol).
--    This is the #1 one-frame-skew check: pre-fix, scroll lagged cam.
-- C: per-frame $2005/06/07 write counts; max $2007 = max NMI flush bytes
--    (vblank-budget bound for #4; no screenshots: testrunner has noVideo).
local MEM = emu.memType.nesMemory
local PPU = emu.memType.nesPpuMemory
local failures = 0
local function log(s) print("MS " .. s) end
local function r8(a) return emu.read(a, MEM) end
local function r16(a) return emu.read(a, MEM) + emu.read(a + 1, MEM) * 256 end
local function w8(a, v) emu.write(a, v % 256, MEM) end
local function w16(a, v) emu.write(a, v % 256, MEM) emu.write(a + 1, math.floor(v / 256) % 256, MEM) end

local GS = 0x0306
local P_VX, P_VY, P_GND, P_INV = 0x0378, 0x037C, 0x0390, 0x03B8
local SHAKE = 0x031B
local ADV = 0x7C00
local OFF_PX, OFF_PY, OFF_CX, OFF_CY = 0, 2, 4, 6
local OFF_LCC, OFF_LCR, OFF_COLS, OFF_ROWS = 31, 32, 253, 254
local ARENA = 0x6000
local SCROLL_X, SCROLL_Y, PPU_CTRL_VAR = 0x0C, 0x0D, 0x16

local w2005, w2006, w2007 = 0, 0, 0
local max2005, max2006, max2007 = 0, 0, 0
pcall(emu.addMemoryCallback, function() w2005 = w2005 + 1 end, emu.callbackType.write, 0x2005, 0x2005, emu.cpuType.nes, MEM)
pcall(emu.addMemoryCallback, function() w2006 = w2006 + 1 end, emu.callbackType.write, 0x2006, 0x2006, emu.cpuType.nes, MEM)
pcall(emu.addMemoryCallback, function() w2007 = w2007 + 1 end, emu.callbackType.write, 0x2007, 0x2007, emu.cpuType.nes, MEM)

local frame = 0
emu.addEventCallback(function() frame = frame + 1 end, emu.eventType.endFrame)
local phase = "playwait"
local spots = {{ "a", 24, 340 }, { "b", 24, 480 }, { "c", 280, 140 }, { "d", 560, 200 }}
local spotIdx, settleSX, settleSY, settleST = 1, -1, -1, 0
local skewMismatch, overrunFrames, travelN, gateHeld = 0, 0, 0, 0
local prevCamX, prevCamY, prevLcc, prevLcr, havePrev = 0, 0, -1, -1, false
local BUDGET = 60000

local function winrow(camy, rows)
  local r0 = math.floor(camy / 8) - 3
  if r0 + 30 > rows then r0 = rows - 30 end
  if r0 < 0 then r0 = 0 end
  return r0
end
local function gatedBytes(camx, camy, lcc, lcr)
  -- Fine-scroll gate (mirrors main.c): clamp scroll into the resident
  -- window. Y: floor(S/8) must equal last+3 -> S in [(last+3)*8, +7].
  -- X has slack (34 resident cols vs 32 shown): S in [last*8, +39].
  local lox, loy = lcc * 8, (lcr + 3) * 8
  local sx = camx
  if sx < lox then sx = lox end
  if sx > lox + 39 then sx = lox + 39 end
  local sy = camy
  if sy < loy then sy = loy end
  if sy > loy + 7 then sy = loy + 7 end
  -- neslib scroll() mangling: single -240 subtract, NT bit set if >= 240; X NT alternates every 256px
  local ex, nx = sx % 256, math.floor(sx / 256) % 2
  local ey, ny = (sy >= 240) and ((sy - 240) % 256) or sy, (sy >= 240) and 1 or 0
  return ex, ey, nx, ny
end
local function checkSpot(tag)
  local cx = r16(ADV + OFF_CX)
  local cy = r16(ADV + OFF_CY)
  local lc = r8(ADV + OFF_LCC)
  local lr = r8(ADV + OFF_LCR)
  local rows = r8(ADV + OFF_ROWS)
  local cols = r8(ADV + OFF_COLS)
  local stride = (cols > 96) and 128 or ((cols > 64) and 96 or 64)
  local c0 = math.floor(cx / 8)
  local r0 = winrow(cy, rows)
  if lc ~= c0 or lr ~= r0 then
    log(tag .. ": NOT SETTLED cx=" .. cx .. " cy=" .. cy .. " lc=" .. lc .. " lr=" .. lr)
    return false
  end
  local mism, total, per, first = 0, 0, {}, ""
  for w = r0, r0 + 29 do
    local R = (w + 3) % 30
    local cmax = c0 + 33
    if cmax > cols - 1 then cmax = cols - 1 end
    local rb = 0
    for c = c0, cmax do
      total = total + 1
      local want = emu.read(ARENA + w * stride + c, MEM)
      local base = ((c % 64) >= 32) and 0x2400 or 0x2000
      local cc = c % 32
      local got = emu.read(base + R * 32 + cc, PPU)
      if got ~= want then
        mism = mism + 1
        rb = rb + 1
        if first == "" then first = string.format(" c=%d want=%02X got=%02X c0=%d", c, want, got, c0) end
      end
    end
    if rb > 0 then per[#per + 1] = "w" .. w .. ":" .. rb end
  end
  log(string.format("%s: %d/%d wrong {%s}%s", tag, mism, total, table.concat(per, " "), first))
  return mism == 0
end

emu.addEventCallback(function()
  if frame > BUDGET then log("TIMEOUT phase=" .. phase) emu.stop(2) end
  local isPlay = (r8(GS) == 4)
  -- roll PPU-write counters every frame; track maxima only in PLAY
  if isPlay then
    if w2005 > max2005 then max2005 = w2005 end
    if w2006 > max2006 then max2006 = w2006 end
    if w2007 > max2007 then max2007 = w2007 end
  end
  w2005, w2006, w2007 = 0, 0, 0
  if isPlay then w8(P_INV, 40) end
  if phase == "playwait" then
    if isPlay then
      log("reached PLAY rows=" .. tostring(r8(ADV + OFF_ROWS)))
      phase = "spot"
      local s = spots[spotIdx]
      w16(ADV + OFF_PX, s[2]) w16(ADV + OFF_PY, s[3])
      w8(P_VX, 0) w8(P_VY, 0) w8(P_GND, 0)
      settleSX, settleSY, settleST = -1, -1, 0
    end
  elseif phase == "spot" then
    if not isPlay then log("LEFT PLAY during spot") emu.stop(1) end
    local cx, cy = r16(ADV + OFF_CX), r16(ADV + OFF_CY)
    local rows = r8(ADV + OFF_ROWS)
    if cx == settleSX and cy == settleSY
      and r8(ADV + OFF_LCC) == math.floor(cx / 8)
      and r8(ADV + OFF_LCR) == winrow(cy, rows) then
      settleST = settleST + 1
      if settleST >= 8 then
        local s = spots[spotIdx]
        if not checkSpot(s[1]) then failures = failures + 1 end
        spotIdx = spotIdx + 1
        if spotIdx > #spots then
          phase = "travel"
          w16(ADV + OFF_PX, 24) w16(ADV + OFF_PY, 150)
          w8(P_VX, 0) w8(P_VY, 0) w8(P_GND, 0)
          travelN = 0
          log("travel start")
        else
          local n = spots[spotIdx]
          w16(ADV + OFF_PX, n[2]) w16(ADV + OFF_PY, n[3])
          w8(P_VX, 0) w8(P_VY, 0) w8(P_GND, 0)
          settleSX, settleSY, settleST = -1, -1, 0
        end
      end
    else settleSX, settleSY, settleST = cx, cy, 0 end
  elseif phase == "travel" then
    if not isPlay then log("LEFT PLAY during travel") emu.stop(1) end
    local camx, camy = r16(ADV + OFF_CX), r16(ADV + OFF_CY)
    local tlcc, tlcr = r8(ADV + OFF_LCC), r8(ADV + OFF_LCR)
    if camx ~= tlcc * 8 or camy ~= (tlcr + 3) * 8 then gateHeld = gateHeld + 1 end
    travelN = travelN + 1
    if travelN >= 90 then
      log(string.format("travel done: frames=90 gateHeld=%d", gateHeld))
      phase = "report"
    end
  elseif phase == "report" then
    log(string.format("ppu-writes maxPerFrame(PLAY): 2005=%d 2006=%d 2007=%d", max2005, max2006, max2007))
    log(string.format("skewMismatch=%d overrunFrames=%d", skewMismatch, overrunFrames))
    if skewMismatch > 0 then failures = failures + 1 end
    if failures > 0 then log("MESEN-FAIL " .. failures) else log("MESEN-PASS") end
    emu.stop(failures > 0 and 1 or 0)
  end
  -- B1 overrun-aware + shake-tolerant. Fine scroll: expected value is the
  -- clamp of cam into the resident window (mirrors main.c).
  if (phase == "spot" or phase == "travel") and isPlay then
    local scx, scy = r8(SCROLL_X), r8(SCROLL_Y)
    local ctrl = r8(PPU_CTRL_VAR)
    local camx, camy = r16(ADV + OFF_CX), r16(ADV + OFF_CY)
    local lcc, lcr = r8(ADV + OFF_LCC), r8(ADV + OFF_LCR)
    local sh = r8(SHAKE)
    local ex, ey, nx, ny = gatedBytes(camx, camy, lcc, lcr)
    local gotNTX = ctrl % 2
    local gotNTY = (math.floor(ctrl / 2)) % 2
    local tol = (sh > 0) and 2 or 0
    local function close(a, b) local d = math.abs(a - b) return d <= tol end
    local matchNow = (close(scx, ex) and close(scy, ey) and gotNTX == nx and gotNTY == ny)
    local matchPrev = false
    if havePrev then
      local px, py, pnx, pny = gatedBytes(prevCamX, prevCamY, prevLcc, prevLcr)
      matchPrev = (close(scx, px) and close(scy, py) and gotNTX == pnx and gotNTY == pny)
    end
    local matchTop = (scx == 0 and scy == 0 and gotNTX == 0 and gotNTY == 0)
    if not (matchNow or matchPrev or matchTop) then
      skewMismatch = skewMismatch + 1
      if skewMismatch <= 8 then log(string.format("SKEW scroll=(%d,%d,nt%d%d) now=(%d,%d,nt%d%d) last=(%d,%d) sh=%d", scx, scy, gotNTX, gotNTY, ex, ey, nx, ny, lcc, lcr, sh)) end
    elseif not matchNow then
      overrunFrames = overrunFrames + 1
    end
    prevCamX, prevCamY, prevLcc, prevLcr, havePrev = camx, camy, lcc, lcr, true
  else
    havePrev = false
  end
end, emu.eventType.endFrame)
