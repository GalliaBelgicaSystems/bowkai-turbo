import { ARENA_ROW_OFF } from '../model/Arena';

// Exact NES ROM physics (src/game.h & src/adventure.c & crt0.s _fast_b13_springs_step):
//   GRAVITY = 3 (4.4 fixed point), JUMP_VY = -58, UP SPRING = -76 (adv_spr_lock=0x80),
//   HORIZ SPRING = vx ±74, vy -22, adv_spr_lock = 14 frames.
export const JUMP_APEX_PX = 34;       // 4.25 tiles (20 frames)
export const WINGS_APEX_PX = 68;      // 8.50 tiles (double jump)
export const SPRING_UP_APEX_PX = 58;  // 7.25 tiles (26 frames)
export const SPRING_UP_WINGS_PX = 92; // 11.50 tiles (spring + wings air jump)

function drawBadge(
  ctx: CanvasRenderingContext2D,
  text: string,
  cx: number,
  y: number,
  color: string,
  canvasWidthPx: number
) {
  ctx.font = 'bold 10px ui-monospace, monospace';
  const tw = ctx.measureText(text).width + 8;
  const x = Math.max(2, Math.min(canvasWidthPx - tw - 2, cx - tw / 2));
  const by = Math.max(2, y);
  ctx.fillStyle = 'rgba(10, 14, 22, 0.88)';
  ctx.fillRect(x, by, tw, 14);
  ctx.strokeStyle = color;
  ctx.lineWidth = 1;
  ctx.strokeRect(x + 0.5, by + 0.5, tw - 1, 13);
  ctx.fillStyle = color;
  ctx.fillText(text, x + 4, by + 10.5);
}

/**
 * Draw pixel-accurate NES Jump Height Above (4.25t normal + 8.5t Wings) and
 * Reachable-From-Below band (4.25t below top surface) for a platform span.
 */
export function drawPlatformJumpGuidePx(
  ctx: CanvasRenderingContext2D,
  xPx: number,
  wPx: number,
  topYPx: number,
  zoom: number,
  canvasWidthPx: number
) {
  const jumpH = JUMP_APEX_PX * zoom;
  const wingsH = WINGS_APEX_PX * zoom;
  const bandW = Math.max(wPx, 16 * zoom);
  const bx = xPx + (wPx - bandW) / 2;
  const cx = xPx + wPx / 2;

  ctx.save();

  // 1) Reachable-from-below band (emerald): any floor inside this 34px zone can jump UP onto this platform
  const belowBot = topYPx + jumpH;
  ctx.fillStyle = 'rgba(52, 211, 153, 0.14)';
  ctx.fillRect(bx, topYPx, bandW, jumpH);
  ctx.strokeStyle = 'rgba(52, 211, 153, 0.85)';
  ctx.lineWidth = 1.5;
  ctx.setLineDash([4, 3]);
  ctx.beginPath();
  ctx.moveTo(bx, belowBot);
  ctx.lineTo(bx + bandW, belowBot);
  ctx.stroke();

  // 2) Normal jump apex above platform (sky blue): feet reach 34px (4.25 tiles) above top surface
  const apexY = topYPx - jumpH;
  ctx.fillStyle = 'rgba(56, 189, 248, 0.16)';
  ctx.fillRect(bx, apexY, bandW, jumpH);
  ctx.strokeStyle = '#38bdf8';
  ctx.lineWidth = 1.75;
  ctx.setLineDash([5, 3]);
  ctx.beginPath();
  ctx.moveTo(bx, apexY);
  ctx.lineTo(bx + bandW, apexY);
  ctx.stroke();

  // Vertical side ticks connecting platform top to apex
  ctx.strokeStyle = 'rgba(56, 189, 248, 0.45)';
  ctx.lineWidth = 1;
  ctx.setLineDash([2, 3]);
  ctx.beginPath();
  ctx.moveTo(bx + 0.5, apexY);
  ctx.lineTo(bx + 0.5, topYPx);
  ctx.moveTo(bx + bandW - 0.5, apexY);
  ctx.lineTo(bx + bandW - 0.5, topYPx);
  ctx.stroke();

  // 3) Subtle Wings double-jump apex line (68px = 8.5 tiles)
  const wingsY = topYPx - wingsH;
  if (wingsY > 4) {
    ctx.strokeStyle = 'rgba(167, 139, 250, 0.72)';
    ctx.lineWidth = 1.25;
    ctx.setLineDash([3, 4]);
    ctx.beginPath();
    ctx.moveTo(bx, wingsY);
    ctx.lineTo(bx + bandW, wingsY);
    ctx.stroke();
    ctx.setLineDash([]);
    drawBadge(ctx, 'Wings 8.5t', cx, wingsY - 15, '#c4b5fd', canvasWidthPx);
  }

  ctx.setLineDash([]);
  drawBadge(ctx, '↑ Jump 4.25t', cx, apexY - 15, '#7dd3fc', canvasWidthPx);
  drawBadge(ctx, '▲ Jump up 4.25t', cx, belowBot + 2, '#6ee7b7', canvasWidthPx);

  ctx.restore();
}

export function drawPlatformJumpGuide(
  ctx: CanvasRenderingContext2D,
  leftCol: number,
  widthCols: number,
  topRow: number,
  cellPx: number,
  zoom: number,
  canvasWidthPx: number
) {
  drawPlatformJumpGuidePx(
    ctx,
    leftCol * cellPx,
    widthCols * cellPx,
    (topRow + ARENA_ROW_OFF) * cellPx,
    zoom,
    canvasWidthPx
  );
}

/**
 * Draw pixel-accurate Vertical UP Spring ('S') launch guide (58px = 7.25 tiles, +Wings 92px = 11.5 tiles).
 * Anchor (c0, r0) is the top-left of the 2x2 spring tile.
 */
export function drawUpSpringGuide(
  ctx: CanvasRenderingContext2D,
  c0: number,
  r0: number,
  cellPx: number,
  zoom: number,
  canvasWidthPx: number
) {
  const xPx = c0 * cellPx;
  const wPx = cellPx * 2;
  const cx = xPx + wPx / 2;
  const topYPx = (r0 + ARENA_ROW_OFF) * cellPx;
  const launchH = SPRING_UP_APEX_PX * zoom;
  const wingsH = SPRING_UP_WINGS_PX * zoom;
  const apexY = topYPx - launchH;
  const wingsY = topYPx - wingsH;

  ctx.save();

  // Glowing gold vertical launch column
  const grad = ctx.createLinearGradient(0, topYPx, 0, apexY);
  grad.addColorStop(0, 'rgba(250, 204, 21, 0.30)');
  grad.addColorStop(1, 'rgba(250, 204, 21, 0.08)');
  ctx.fillStyle = grad;
  ctx.fillRect(xPx, apexY, wPx, launchH);

  // Side rails
  ctx.strokeStyle = 'rgba(250, 204, 21, 0.55)';
  ctx.lineWidth = 1;
  ctx.setLineDash([3, 3]);
  ctx.beginPath();
  ctx.moveTo(xPx + 0.5, topYPx);
  ctx.lineTo(xPx + 0.5, apexY);
  ctx.moveTo(xPx + wPx - 0.5, topYPx);
  ctx.lineTo(xPx + wPx - 0.5, apexY);
  ctx.stroke();

  // Upward chevrons inside beam
  ctx.setLineDash([]);
  ctx.strokeStyle = 'rgba(253, 224, 71, 0.78)';
  ctx.lineWidth = 1.5;
  const step = Math.max(12, Math.round(14 * zoom));
  for (let y = topYPx - step * 0.6; y > apexY + 6; y -= step) {
    ctx.beginPath();
    ctx.moveTo(cx - 5, y + 4);
    ctx.lineTo(cx, y - 1);
    ctx.lineTo(cx + 5, y + 4);
    ctx.stroke();
  }

  // Primary spring apex line (extended slightly wider for easy alignment with nearby ledges!)
  const tickPad = cellPx * 1.5;
  ctx.strokeStyle = '#facc15';
  ctx.lineWidth = 2;
  ctx.setLineDash([5, 3]);
  ctx.beginPath();
  ctx.moveTo(xPx - tickPad, apexY);
  ctx.lineTo(xPx + wPx + tickPad, apexY);
  ctx.stroke();

  // Wings double-jump apex line at top of spring arc
  if (wingsY > 4) {
    ctx.strokeStyle = 'rgba(196, 181, 253, 0.75)';
    ctx.lineWidth = 1.25;
    ctx.setLineDash([3, 4]);
    ctx.beginPath();
    ctx.moveTo(xPx - tickPad * 0.6, wingsY);
    ctx.lineTo(xPx + wPx + tickPad * 0.6, wingsY);
    ctx.stroke();
    ctx.setLineDash([]);
    drawBadge(ctx, '+Wings 11.5t', cx, wingsY - 15, '#c4b5fd', canvasWidthPx);
  }

  ctx.setLineDash([]);
  drawBadge(ctx, '↑ Spring 7.25t (58px)', cx, apexY - 15, '#fde047', canvasWidthPx);

  ctx.restore();
}

/**
 * Draw pixel-accurate Horizontal Spring ('}' right / '{' left) parabolic launch trajectory.
 * Exact 4.4 fixed-point simulation: vx = ±74 for 14 lock frames, vy0 = -22, GRAVITY = 3.
 */
export function drawHorizSpringGuide(
  ctx: CanvasRenderingContext2D,
  c0: number,
  r0: number,
  dir: 1 | -1,
  cellPx: number,
  zoom: number,
  canvasWidthPx: number
) {
  const startX = (c0 + (dir > 0 ? 2 : 0)) * cellPx;
  const startY = (r0 + ARENA_ROW_OFF + 1) * cellPx;

  let vx = 74 * dir;
  let vy = -22;
  let sx = 0;
  let sy = 0;
  let x = 0;
  let y = 0;
  const pts: Array<{ x: number; y: number }> = [{ x: startX, y: startY }];
  let lockEndPt = pts[0];

  for (let f = 1; f <= 24; f++) {
    if (f > 14) {
      vx = dir > 0 ? Math.max(26, vx - 3) : Math.min(-26, vx + 3);
    }
    vy = Math.min(54, vy + 3);
    sx += vx;
    x += sx >> 4;
    sx &= 15;
    sy += vy;
    y += sy >> 4;
    sy &= 15;
    const pt = { x: startX + x * zoom, y: startY + y * zoom };
    pts.push(pt);
    if (f === 14) lockEndPt = pt;
  }

  const col = dir > 0 ? '#4ade80' : '#f472b6';
  ctx.save();
  ctx.strokeStyle = col;
  ctx.lineWidth = 2.25;
  ctx.setLineDash([5, 3]);
  ctx.beginPath();
  pts.forEach((p, idx) => {
    if (idx === 0) ctx.moveTo(p.x, p.y);
    else ctx.lineTo(p.x, p.y);
  });
  ctx.stroke();

  // Mark end of 14-frame full-speed horizontal burst (~64px = 8 tiles)
  ctx.setLineDash([]);
  ctx.fillStyle = col;
  ctx.beginPath();
  ctx.arc(lockEndPt.x, lockEndPt.y, 3.5, 0, Math.PI * 2);
  ctx.fill();

  drawBadge(
    ctx,
    dir > 0 ? '→ Spring 8t (64px)' : '← Spring 8t (64px)',
    lockEndPt.x,
    lockEndPt.y - 20,
    col,
    canvasWidthPx
  );
  ctx.restore();
}
