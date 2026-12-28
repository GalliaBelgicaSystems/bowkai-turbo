import {
  ARENA_COLS,
  ARENA_ROWS,
  AdvEnemy,
  AdvHazard,
  ArenaData,
  MovingHazard,
  getEffectiveTheme,
  getStampOrElement,
  slotToRole,
} from './Arena';

export type CellSlopeRole = 0 | 1 | 2 | 3 | 4; // 0=empty, 1=oneway, 2=solid, 3=slope_l ('/'), 4=slope_r ('\')

export interface TerrainSlopeGrid {
  cols: number;
  rows: number;
  hasSlopes: boolean;
  cells: Uint8Array; // length rows * cols
}

export function buildTerrainSlopeGrid(arena: ArenaData): TerrainSlopeGrid {
  const rows = arena.rows.length || arena.height || ARENA_ROWS;
  const cols = arena.rows[0]?.length || arena.width || ARENA_COLS;
  const cells = new Uint8Array(rows * cols);
  let hasSlopes = false;

  for (let r = 0; r < rows; r++) {
    const rowStr = arena.rows[r] ?? '';
    const off = r * cols;
    for (let c = 0; c < cols; c++) {
      const ch = rowStr[c];
      if (ch === '#' || ch === '%' || ch === '=' || ch === '|' || ch === '*' || ch === 'I' || ch === 'C') {
        cells[off + c] = 2;
      } else if (ch === '-') {
        cells[off + c] = 1;
      }
    }
  }

  const effTheme = getEffectiveTheme(arena);
  for (const st of arena.bg_stamps ?? []) {
    const sdef = getStampOrElement(st.stamp, effTheme);
    if (!sdef || !sdef.isCustomElement) continue;
    if (sdef.cellSlots) {
      for (const [dx, dy, slot] of sdef.cellSlots) {
        const c = st.x + dx;
        const r = st.y + dy;
        if (c < 0 || c >= cols || r < 0 || r >= rows) continue;
        const role =
          sdef.role === 'solid' || slot === 0x19 || slot === 0x1a || slot === 0x1b
            ? 'solid'
            : slotToRole(slot, sdef.roleBounds);
        if (role === 'slope_l') {
          cells[r * cols + c] = 3;
          hasSlopes = true;
        } else if (role === 'slope_r') {
          cells[r * cols + c] = 4;
          hasSlopes = true;
        } else if (role === 'solid' || role === 'breakable') {
          cells[r * cols + c] = 2;
        } else if (role === 'oneway') {
          cells[r * cols + c] = 1;
        }
      }
    } else if (sdef.role !== 'decor') {
      const code: CellSlopeRole =
        sdef.role === 'slope_l'
          ? 3
          : sdef.role === 'slope_r'
          ? 4
          : sdef.role === 'oneway' || sdef.role === 'bridge'
          ? 1
          : sdef.role === 'solid' || sdef.role === 'breakable'
          ? 2
          : 0;
      if (code === 0) continue;
      if (code === 3 || code === 4) hasSlopes = true;
      for (const [dx, dy] of sdef.cells) {
        const c = st.x + dx;
        const r = st.y + dy;
        if (c >= 0 && c < cols && r >= 0 && r < rows) {
          cells[r * cols + c] = code;
        }
      }
    }
  }

  return { cols, rows, hasSlopes, cells };
}

/** Exact mirror of crt0.s @fe_chk_sl_slope for a single Wanyudo step at X=ex from current Y=curY. */
export function stepSlimeSlopeY(ex: number, curY: number, grid: TerrainSlopeGrid): number {
  if (!grid.hasSlopes) return curY;
  const cx = Math.floor(ex) + 4;
  const col = cx >> 3;
  const subx = cx & 7;
  if (col < 0 || col >= grid.cols) return curY;
  const r = Math.floor((curY - 16) / 8);
  if (r < 0 || r >= grid.rows) return curY;

  const cellAt = (row: number): CellSlopeRole =>
    row >= 0 && row < grid.rows ? (grid.cells[row * grid.cols + col] as CellSlopeRole) : 0;

  const tAbove = r > 0 ? cellAt(r - 1) : 0;
  if (tAbove === 3 || tAbove === 4) {
    const off = tAbove === 3 ? 7 - subx : subx;
    return (r - 1) * 8 + 16 + off;
  }
  const tCurr = cellAt(r);
  if (tCurr === 3 || tCurr === 4) {
    const off = tCurr === 3 ? 7 - subx : subx;
    return r * 8 + 16 + off;
  }
  const tBelow = cellAt(r + 1);
  if (tBelow === 3 || tBelow === 4) {
    const off = tBelow === 3 ? 7 - subx : subx;
    return (r + 1) * 8 + 16 + off;
  }

  // Flat ground transitions off slopes
  if (tCurr === 1 || tCurr === 2) {
    if (r === 0 || tAbove !== 2) {
      return r * 8 + 16;
    }
    return curY;
  }
  if ((tBelow === 1 || tBelow === 2) && r + 1 < grid.rows) {
    return (r + 1) * 8 + 16;
  }
  return curY;
}

/**
 * Compute per-pixel Y profile for a Wanyudo patrolling [lo..hi], propagating outward from en.x
 * in 2px steps just like _fast_adv_enemies_b5.
 */
export function buildSlimeYProfile(
  en: AdvEnemy,
  grid?: TerrainSlopeGrid | null
): { lo: number; hi: number; ys: Float32Array } | null {
  if (!grid || !grid.hasSlopes || en.kind !== 1 || en.maxx <= en.minx) return null;
  const lo = Math.floor(Math.min(en.minx, en.maxx));
  const hi = Math.ceil(Math.max(en.minx, en.maxx));
  const len = hi - lo + 1;
  if (len <= 1 || len > 4096) return null;
  const ys = new Float32Array(len);
  const startX = Math.max(lo, Math.min(hi, Math.round(en.x)));
  const startIdx = startX - lo;
  let yCur = stepSlimeSlopeY(startX, en.y, grid);
  ys[startIdx] = yCur;
  // Walk right from startX to hi
  for (let x = startX + 1; x <= hi; x++) {
    yCur = stepSlimeSlopeY(x, yCur, grid);
    ys[x - lo] = yCur;
  }
  // Walk left from startX to lo
  yCur = ys[startIdx];
  for (let x = startX - 1; x >= lo; x--) {
    yCur = stepSlimeSlopeY(x, yCur, grid);
    ys[x - lo] = yCur;
  }
  return { lo, hi, ys };
}

export function lookupProfileY(
  profile: { lo: number; hi: number; ys: Float32Array } | null,
  x: number,
  fallbackY: number
): number {
  if (!profile) return fallbackY;
  const f = Math.max(0, Math.min(profile.ys.length - 1, x - profile.lo));
  const i0 = Math.floor(f);
  const i1 = Math.min(profile.ys.length - 1, i0 + 1);
  const t = f - i0;
  return profile.ys[i0] * (1 - t) + profile.ys[i1] * t;
}

export interface PatrolSample {
  /** Current simulated NES pixel X (top-left for enemies, center for firebar/saw) */
  x: number;
  /** Current simulated NES pixel Y */
  y: number;
  /** Current travel direction: -1 left/up, +1 right/down, 0 stationary */
  dir: number;
  /** Whether movement is vertical (e.g. vertical guide bat) */
  vertical: boolean;
  /** Short live state badge shown next to the animated ghost */
  stateLabel?: string;
  /** True while Shield Skeleton is bracing shield */
  guarding?: boolean;
  /** True during Archer / Ko-Raijin / Geyser active fire/erupt pulse */
  firing?: boolean;
  /** Normalized 0..1 pulse for fire/erupt animations */
  pulse?: number;
  /** For Firebar: current angle in radians */
  angle?: number;
  /** For Geyser: current plume height in NES pixels */
  plumePx?: number;
  /** True while a 1-way saw is hidden during its respawn delay */
  hidden?: boolean;
}

export function isVerticalBat(en: AdvEnemy): boolean {
  return en.kind === 2 && en.vx === 0;
}

export function enemyHasPatrolBounds(en: AdvEnemy): boolean {
  if (en.kind === 3) return false; // Skeleton Archer is stationary
  return en.maxx > en.minx;
}

export function describeEnemyPattern(en: AdvEnemy): string {
  if (en.kind === 3) return '🎯 Stationary Archer';
  if (isVerticalBat(en)) {
    const span = Math.max(0, en.maxx - en.minx);
    return span > 0 ? `↕ Vertical Bat · ${span}px` : '↕ Vertical Bat (set MinY/MaxY)';
  }
  const span = Math.max(0, en.maxx - en.minx);
  if (span <= 0) return 'Stationary (no patrol range)';
  if (en.kind === 2) return `〰 Flying Bat · ${span}px wave`;
  if (en.kind === 4) return `💨 Sprint Ninja · ${span}px`;
  if (en.kind === 5) return `⚡ Ko-Raijin Hover · ${span}px`;
  if (en.kind === 6) return `🛡️ March & Guard · ${span}px`;
  if (en.kind === 7) return `👹 Oni Guard (3 HP) · ${span}px`;
  if (en.kind === 8) return `🕷️ Wall Spider · Wall-crawl & Web`;
  return `↔ Ground Patrol · ${span}px`;
}

/**
 * Simulate ping-pong bounce on [lo, hi] starting at `start` moving in `initDir` (+1 or -1)
 * at `speedPxPerSec` pixels/second.
 */
function pingPong(
  start: number,
  lo: number,
  hi: number,
  initDir: number,
  speedPxPerSec: number,
  elapsedSec: number
): { pos: number; dir: number } {
  const span = hi - lo;
  if (span <= 0 || speedPxPerSec <= 0) {
    return { pos: start, dir: 0 };
  }
  const clampedStart = Math.max(lo, Math.min(hi, start));
  const dir0 = initDir > 0 ? 1 : -1;
  // Unfolded position on [0, 2*span): [0..span] moving +1, [span..2*span) moving -1
  const u0 = dir0 > 0 ? clampedStart - lo : 2 * span - (clampedStart - lo);
  const period = 2 * span;
  const u = ((u0 + elapsedSec * speedPxPerSec) % period + period) % period;
  if (u <= span) {
    return { pos: lo + u, dir: 1 };
  }
  return { pos: lo + (period - u), dir: -1 };
}

/**
 * Exact ROM-faithful bat vertical bob offset (crt0.s: every 4 frames +/-2px, flipping every 32 frames -> 16px triangle wave).
 */
export function batBobOffset(elapsedSec: number): number {
  const frame = elapsedSec * 60;
  const phase = ((frame % 64) + 64) % 64;
  // 0..32 moves up (-8..-8? starts 0 -> -16 or centered -8..+8); center around y for clean visual match
  if (phase < 32) {
    return 8 - (phase / 32) * 16;
  }
  return -8 + ((phase - 32) / 32) * 16;
}

/**
 * Sample an Adventure enemy's real-time position & state at `elapsedSec` seconds.
 */
export function sampleEnemyPatrol(
  en: AdvEnemy,
  elapsedSec: number,
  slimeProfile?: { lo: number; hi: number; ys: Float32Array } | null
): PatrolSample {
  const lo = Math.min(en.minx, en.maxx);
  const hi = Math.max(en.minx, en.maxx);
  const hasRange = hi > lo;

  // Kind 3: Skeleton Archer — stationary shooter
  if (en.kind === 3) {
    const cycleSec = 1.5;
    const t = ((elapsedSec + (en.tmr || 0) / 60) % cycleSec) / cycleSec;
    const firing = t > 0.78;
    return {
      x: en.x,
      y: en.y,
      dir: en.vx < 0 ? -1 : 1,
      vertical: false,
      firing,
      pulse: t,
      stateLabel: firing ? 'FIRE' : 'AIM',
    };
  }

  // Kind 2 with vx === 0: Vertical Guide Bat (crt0.s @fe_vbat: 0.5 px/frame = 30 px/sec between Y=minx..maxx)
  if (isVerticalBat(en)) {
    if (!hasRange) {
      return { x: en.x, y: en.y, dir: 0, vertical: true, stateLabel: 'SET RANGE' };
    }
    const { pos, dir } = pingPong(en.y, lo, hi, 1, 30, elapsedSec);
    return {
      x: en.x,
      y: pos,
      dir,
      vertical: true,
      stateLabel: dir > 0 ? 'DOWN' : 'UP',
    };
  }

  // Kind 2 with vx !== 0: Horizontal Flying Bat (60 px/sec + 16px triangle bob)
  if (en.kind === 2) {
    const bob = batBobOffset(elapsedSec);
    if (!hasRange) {
      return { x: en.x, y: en.y + bob, dir: en.vx > 0 ? 1 : -1, vertical: false };
    }
    const { pos, dir } = pingPong(en.x, lo, hi, en.vx, 60, elapsedSec);
    return {
      x: pos,
      y: en.y + bob,
      dir,
      vertical: false,
    };
  }

  // Kind 4: Running Ninja — fast horizontal runner with nimble hop arcs
  if (en.kind === 4) {
    if (!hasRange) {
      return { x: en.x, y: en.y, dir: en.vx > 0 ? 1 : -1, vertical: false };
    }
    const { pos, dir } = pingPong(en.x, lo, hi, en.vx, 84, elapsedSec);
    const hopPhase = (elapsedSec * 1.65) % 1;
    const hopY = hopPhase < 0.38 ? -Math.sin((hopPhase / 0.38) * Math.PI) * 14 : 0;
    return {
      x: pos,
      y: en.y + hopY,
      dir,
      vertical: false,
      stateLabel: hopY < -2 ? 'JUMP' : 'RUN',
    };
  }

  // Kind 5: Ko-Raijin — hover-swoop within horizontal leash [minx, maxx] + vertical bob + 8-way bolt
  if (en.kind === 5) {
    const bob = Math.sin(elapsedSec * 3.8) * 10;
    const boltCycle = (elapsedSec * 0.65) % 1;
    const firing = boltCycle > 0.78;
    if (!hasRange) {
      return {
        x: en.x,
        y: en.y + bob,
        dir: en.vx > 0 ? 1 : -1,
        vertical: false,
        firing,
        pulse: boltCycle,
        stateLabel: firing ? '8-WAY BOLT' : 'HOVER',
      };
    }
    const { pos, dir } = pingPong(en.x, lo, hi, en.vx, 52, elapsedSec);
    return {
      x: pos,
      y: en.y + bob,
      dir,
      vertical: false,
      firing,
      pulse: boltCycle,
      stateLabel: firing ? 'BOLT' : undefined,
    };
  }

  // Kind 6: Shield Skeleton — alternates 64f march (30 px/sec) and 56f shield guard (crt0.s @fe_is_skel)
  if (en.kind === 6) {
    const cycleSec = 2.0; // 120 frames at 60fps
    const marchFrac = 64 / 120;
    const fullCycles = Math.floor(elapsedSec / cycleSec);
    const rem = elapsedSec - fullCycles * cycleSec;
    const guarding = rem >= marchFrac * cycleSec;
    const effectiveMarchSec = fullCycles * (marchFrac * cycleSec) + Math.min(rem, marchFrac * cycleSec);
    if (!hasRange) {
      return {
        x: en.x,
        y: en.y,
        dir: en.vx > 0 ? 1 : -1,
        vertical: false,
        guarding,
        stateLabel: guarding ? 'GUARD' : 'MARCH',
      };
    }
    const { pos, dir } = pingPong(en.x, lo, hi, en.vx, 30, effectiveMarchSec);
    return {
      x: pos,
      y: en.y,
      dir,
      vertical: false,
      guarding,
      stateLabel: guarding ? 'GUARD' : 'MARCH',
    };
  }

  // Kind 7: Blue Ice Oni (32x32 miniboss) — heavy patrol 30 px/sec (charges 60 px/sec on aggro)
  if (en.kind === 7) {
    if (!hasRange) {
      return { x: en.x, y: en.y, dir: en.vx > 0 ? 1 : -1, vertical: false, stateLabel: '3 HP' };
    }
    const { pos, dir } = pingPong(en.x, lo, hi, en.vx, 30, elapsedSec);
    return { x: pos, y: en.y, dir, vertical: false, stateLabel: '3 HP' };
  }

  // Kind 1 (default): Wanyudo / Slime — horizontal patrol 60 px/sec (2px every 2 frames) + 45-deg slope following
  if (!hasRange) {
    return { x: en.x, y: en.y, dir: en.vx > 0 ? 1 : -1, vertical: false };
  }
  const { pos, dir } = pingPong(en.x, lo, hi, en.vx, 60, elapsedSec);
  return {
    x: pos,
    y: lookupProfileY(slimeProfile ?? null, pos, en.y),
    dir,
    vertical: false,
  };
}

/**
 * Sample an Adventure hazard's real-time motion at `elapsedSec`.
 */
export function sampleHazardPatrol(hz: AdvHazard, elapsedSec: number): PatrolSample {
  // Kind 2: Firebar — rotates around pivot (minx, y) with radius 24px
  if (hz.kind === 2) {
    const dir = hz.vx < 0 ? -1 : 1;
    const angle = elapsedSec * 2.4 * dir;
    return {
      x: hz.minx,
      y: hz.y,
      dir,
      vertical: false,
      angle,
      stateLabel: dir > 0 ? 'CW' : 'CCW',
    };
  }

  // Kind 6: Geyser — cycles Dormant -> Telegraph -> Erupt -> Retract
  if (hz.kind === 6) {
    const maxPlume = Math.max(3, Math.min(6, hz.minx || 5)) * 8;
    const cycle = (elapsedSec * 0.42) % 1; // ~2.4s full cycle
    let plumePx = 0;
    let stateLabel = 'DORMANT';
    let firing = false;
    if (cycle < 0.30) {
      plumePx = 0;
      stateLabel = 'REST';
    } else if (cycle < 0.48) {
      plumePx = 6;
      stateLabel = 'RUMBLE';
    } else if (cycle < 0.58) {
      plumePx = ((cycle - 0.48) / 0.10) * maxPlume;
      stateLabel = 'ERUPT';
      firing = true;
    } else if (cycle < 0.85) {
      plumePx = maxPlume;
      stateLabel = 'ERUPT';
      firing = true;
    } else {
      plumePx = ((1.0 - cycle) / 0.15) * maxPlume;
      stateLabel = 'RECEDE';
    }
    return {
      x: hz.x,
      y: hz.y,
      dir: 0,
      vertical: true,
      plumePx,
      firing,
      pulse: cycle,
      stateLabel,
    };
  }

  // Kind 4 (H-Plat) or Kind 5 (V-Plat):
  // ROM moves |vx| px every frame (60Hz) and bounces 2-way between [minx, maxx].
  if (hz.kind === 4 || hz.kind === 5) {
    const isVertPlat = hz.kind === 5;
    const lo = Math.min(hz.minx, hz.maxx);
    const hi = Math.max(hz.minx, hz.maxx);
    if (hi <= lo) {
      return { x: hz.x, y: hz.y, dir: 0, vertical: isVertPlat };
    }
    const sv = hz.vx || (isVertPlat ? -1 : 1);
    const spdMag = Math.max(1, Math.min(4, Math.abs(sv)));
    const dir0 = sv > 0 ? 1 : -1;
    const speedPxPerSec = spdMag * 60;
    const { pos, dir } = pingPong(isVertPlat ? hz.y : hz.x, lo, hi, dir0, speedPxPerSec, elapsedSec);
    return {
      x: isVertPlat ? hz.x : pos,
      y: isVertPlat ? pos : hz.y,
      dir,
      vertical: isVertPlat,
      stateLabel: `${isVertPlat ? '↕ ELEV' : '↔ PLAT'} ${spdMag}x`,
    };
  }

  // Kind 1 (Horizontal Saw) or Kind 3 (Vertical Saw):
  // ROM speed = |vx| * 2 px per 30Hz tick = |vx| * 60 px/sec.
  // tmr == 0: 2-way bounce patrol; tmr >= 1: 1-way loop (travel -> hide for (tmr-1)/30s -> respawn at start).
  const isVert = hz.kind === 3;
  const lo = Math.min(hz.minx, hz.maxx);
  const hi = Math.max(hz.minx, hz.maxx);
  if (hi <= lo) {
    return { x: hz.x, y: hz.y, dir: 0, vertical: isVert };
  }
  const sv = hz.vx || 1;
  const spdMag = Math.max(1, Math.min(8, Math.abs(sv)));
  const dir0 = sv > 0 ? 1 : -1;
  const speedPxPerSec = spdMag * 60;
  const tmr = Math.max(0, Math.min(255, Math.round(hz.tmr ?? 0)));
  const span = hi - lo;

  if (tmr >= 1) {
    const startPos = Math.max(lo, Math.min(hi, isVert ? hz.y : hz.x));
    const initDist = dir0 > 0 ? Math.max(0, hi - startPos) : Math.max(0, startPos - lo);
    const firstTravelSec = initDist / speedPxPerSec;
    const fullTravelSec = span / speedPxPerSec;
    const waitSec = (tmr - 1) / 30;
    const cycleSec = Math.max(0.01, fullTravelSec + waitSec);
    let pos: number;
    let hidden = false;
    if (elapsedSec < firstTravelSec) {
      pos = startPos + dir0 * elapsedSec * speedPxPerSec;
    } else {
      const tAfter = (elapsedSec - firstTravelSec) % cycleSec;
      if (tAfter < waitSec) {
        pos = dir0 > 0 ? lo : hi;
        hidden = true;
      } else {
        const tRun = tAfter - waitSec;
        pos = dir0 > 0 ? lo + tRun * speedPxPerSec : hi - tRun * speedPxPerSec;
      }
    }
    const dirArrow = isVert ? (dir0 > 0 ? '↓' : '↑') : (dir0 > 0 ? '→' : '←');
    return {
      x: isVert ? hz.x : pos,
      y: isVert ? pos : hz.y,
      dir: dir0,
      vertical: isVert,
      hidden,
      stateLabel: hidden
        ? `RESPAWN ${waitSec.toFixed(1)}s`
        : `1-WAY ${dirArrow} ${spdMag}x`,
    };
  }

  const { pos, dir } = pingPong(isVert ? hz.y : hz.x, lo, hi, dir0, speedPxPerSec, elapsedSec);
  return {
    x: isVert ? hz.x : pos,
    y: isVert ? pos : hz.y,
    dir,
    vertical: isVert,
    stateLabel: `${isVert ? '↕' : '↔'} ${spdMag}x`,
  };
}

/**
 * Sample a Multiplayer / Trials Moving Shuriken position at `elapsedSec`.
 */
export function sampleMpHazardPatrol(h: MovingHazard, elapsedSec: number): { x: number; y: number } {
  const horiz = Math.abs(h.vx) >= Math.abs(h.vy) && h.max_x > h.min_x;
  const vert = h.max_y > h.min_y;
  let x = h.x;
  let y = h.y;
  if (horiz || h.vx !== 0) {
    const speedX = Math.max(1, Math.abs(h.vx)) * 60;
    x = pingPong(h.x, Math.min(h.min_x, h.max_x), Math.max(h.min_x, h.max_x), h.vx || 1, speedX, elapsedSec).pos;
  }
  if (vert && h.vy !== 0) {
    const speedY = Math.max(1, Math.abs(h.vy)) * 60;
    y = pingPong(h.y, Math.min(h.min_y, h.max_y), Math.max(h.min_y, h.max_y), h.vy || 1, speedY, elapsedSec).pos;
  }
  return { x, y };
}
