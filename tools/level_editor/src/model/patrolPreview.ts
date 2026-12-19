import { AdvEnemy, AdvHazard, MovingHazard } from './Arena';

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
export function sampleEnemyPatrol(en: AdvEnemy, elapsedSec: number): PatrolSample {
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

  // Kind 1 (default): Wanyudo / Slime — horizontal patrol 60 px/sec (2px every 2 frames)
  if (!hasRange) {
    return { x: en.x, y: en.y, dir: en.vx > 0 ? 1 : -1, vertical: false };
  }
  const { pos, dir } = pingPong(en.x, lo, hi, en.vx, 60, elapsedSec);
  return {
    x: pos,
    y: en.y,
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

  // Kind 1 (default): Moving Saw — horizontal patrol between [minx, maxx]
  const lo = Math.min(hz.minx, hz.maxx);
  const hi = Math.max(hz.minx, hz.maxx);
  if (hi <= lo) {
    return { x: hz.x, y: hz.y, dir: 0, vertical: false };
  }
  const { pos, dir } = pingPong(hz.x, lo, hi, hz.vx || 1, 78, elapsedSec);
  return { x: pos, y: hz.y, dir, vertical: false };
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
