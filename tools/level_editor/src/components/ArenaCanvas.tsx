import React, { useEffect, useRef, useState } from 'react';
import {
  ARENA_COLS,
  ARENA_ROW_OFF,
  ARENA_ROWS,
  ArenaData,
  AttrClash,
  TILE_BY_CHAR,
  TILES,
  mirrorChar,
} from '../model/Arena';
import { EditLayer } from './LayerPanel';
import { ToolType } from './Toolbar';

interface ArenaCanvasProps {
  arena: ArenaData;
  activeTool: ToolType;
  activeLayer: EditLayer;
  selectedTileChar: string;
  selectedSlot: number;
  symmetryX: boolean;
  zoom: number;
  showGrid: boolean;
  showAttrGrid: boolean;
  showCollision: boolean;
  showEntities: boolean;
  clashes: AttrClash[];
  onPaintCell: (x: number, y: number, ch: string) => void;
  onPaintRect: (x0: number, y0: number, x1: number, y1: number, ch: string) => void;
  onFillCell: (x: number, y: number, ch: string) => void;
  onPickTile: (ch: string) => void;
  onMoveSpawn: (slot: number, x: number, y: number) => void;
  onMovePowerup: (slot: number, x: number, y: number) => void;
  onMoveHazard: (slot: number, px: number, py: number) => void;
  onBeginStroke: () => void;
  onHoverChange: (pos: { x: number; y: number } | null) => void;
}

const TOTAL_NES_ROWS = 30;
const PLAYER_COLORS = ['#e04030', '#4878ff', '#28c858', '#f0a820'];

export const ArenaCanvas: React.FC<ArenaCanvasProps> = ({
  arena,
  activeTool,
  activeLayer,
  selectedTileChar,
  selectedSlot,
  symmetryX,
  zoom,
  showGrid,
  showAttrGrid,
  showCollision,
  showEntities,
  clashes,
  onPaintCell,
  onPaintRect,
  onFillCell,
  onPickTile,
  onMoveSpawn,
  onMovePowerup,
  onMoveHazard,
  onBeginStroke,
  onHoverChange,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [images, setImages] = useState<Map<string, HTMLImageElement>>(new Map());
  const [dragging, setDragging] = useState(false);
  const [rectStart, setRectStart] = useState<{ x: number; y: number } | null>(null);
  const [hover, setHover] = useState<{ x: number; y: number } | null>(null);

  const cellPx = 8 * zoom;
  const widthPx = ARENA_COLS * cellPx;
  const heightPx = TOTAL_NES_ROWS * cellPx;

  // Load NES tile and sprite PNG assets once
  useEffect(() => {
    const map = new Map<string, HTMLImageElement>();
    const urls: Array<[string, string]> = [
      ...TILES.map((t): [string, string] => [`tile:${t.char}`, `/tiles/${t.id}.png`]),
      ['extra:divider', '/tiles/divider.png'],
      ['extra:star_full', '/tiles/star_full.png'],
      ['extra:ammo_full', '/tiles/ammo_full.png'],
      ['spr:p1', '/sprites/p1.png'],
      ['spr:p2', '/sprites/p2.png'],
      ['spr:p3', '/sprites/p3.png'],
      ['spr:p4', '/sprites/p4.png'],
      ['spr:shuriken', '/sprites/shuriken.png'],
      ['spr:pup1', '/sprites/pup_shield.png'],
      ['spr:pup2', '/sprites/pup_wings.png'],
    ];

    let remaining = urls.length;
    urls.forEach(([key, src]) => {
      const img = new Image();
      img.onload = () => {
        map.set(key, img);
        remaining--;
        if (remaining === 0) setImages(new Map(map));
      };
      img.onerror = () => {
        remaining--;
        if (remaining === 0) setImages(new Map(map));
      };
      img.src = src;
    });
  }, []);

  // Main render pass
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    ctx.imageSmoothingEnabled = false;
    ctx.fillStyle = '#0a0a0e';
    ctx.fillRect(0, 0, widthPx, heightPx);

    // 1. HUD Preview (screen rows 0..2)
    ctx.save();
    const divImg = images.get('extra:divider');
    const starImg = images.get('extra:star_full');
    const ammoImg = images.get('extra:ammo_full');
    for (let c = 0; c < ARENA_COLS; c++) {
      if (divImg) ctx.drawImage(divImg, c * cellPx, 2 * cellPx, cellPx, cellPx);
    }
    ctx.font = `bold ${Math.max(10, Math.floor(cellPx * 0.65))}px monospace`;
    ctx.textBaseline = 'middle';
    for (let p = 0; p < 4; p++) {
      const baseCol = p * 8;
      ctx.fillStyle = '#f0c858';
      ctx.fillText(`P${p + 1}`, baseCol * cellPx + 2, 1.5 * cellPx);
      if (starImg) ctx.drawImage(starImg, (baseCol + 2) * cellPx, 1 * cellPx, cellPx, cellPx);
      if (ammoImg) {
        for (let a = 0; a < 3; a++) {
          ctx.drawImage(ammoImg, (baseCol + 4 + a) * cellPx, 1 * cellPx, cellPx, cellPx);
        }
      }
    }
    ctx.fillStyle = 'rgba(10, 10, 14, 0.45)';
    ctx.fillRect(0, 0, widthPx, ARENA_ROW_OFF * cellPx);
    ctx.restore();

    // 2. Arena Grid (rows 3..28 => ar = 0..25)
    for (let r = 0; r < ARENA_ROWS; r++) {
      const row = arena.rows[r] || '.'.repeat(ARENA_COLS);
      const py = (r + ARENA_ROW_OFF) * cellPx;
      for (let c = 0; c < ARENA_COLS; c++) {
        const ch = row[c] || '.';
        const px = c * cellPx;
        const img = images.get(`tile:${ch}`);
        if (img) {
          ctx.drawImage(img, px, py, cellPx, cellPx);
        }
        if (showCollision) {
          const colType = TILE_BY_CHAR.get(ch)?.col;
          if (colType === 'COL_SOLID') {
            ctx.fillStyle = 'rgba(56, 139, 253, 0.35)';
            ctx.fillRect(px, py, cellPx, cellPx);
          } else if (colType === 'COL_CRACKED') {
            ctx.fillStyle = 'rgba(121, 192, 255, 0.42)';
            ctx.fillRect(px, py, cellPx, cellPx);
          } else if (colType === 'COL_PORTAL') {
            ctx.fillStyle = 'rgba(188, 140, 255, 0.45)';
            ctx.fillRect(px, py, cellPx, cellPx);
          } else if (colType === 'COL_ONEWAY') {
            ctx.fillStyle = 'rgba(210, 153, 34, 0.42)';
            ctx.fillRect(px, py, cellPx, cellPx * 0.35);
          } else if (colType === 'COL_SPIKE') {
            ctx.fillStyle = 'rgba(248, 81, 73, 0.45)';
            ctx.fillRect(px, py, cellPx, cellPx);
          }
        }
      }
    }

    // 3. Row 29 bottom wrap strip preview (matches load_arena_b0)
    const botRow = arena.rows[ARENA_ROWS - 1] || '';
    const stoneImg = images.get('tile:%');
    for (let c = 0; c < ARENA_COLS; c++) {
      if (botRow[c] !== '.' && stoneImg) {
        ctx.drawImage(stoneImg, c * cellPx, 29 * cellPx, cellPx, cellPx);
      }
    }
    ctx.fillStyle = 'rgba(10, 10, 14, 0.45)';
    ctx.fillRect(0, 29 * cellPx, widthPx, cellPx);

    // 4. Vertical / Horizontal Wrap Indicators
    ctx.fillStyle = 'rgba(88, 166, 255, 0.22)';
    for (let c = 0; c < ARENA_COLS; c++) {
      if (arena.rows[0]?.[c] === '.' && arena.rows[ARENA_ROWS - 1]?.[c] === '.') {
        ctx.fillRect(c * cellPx, ARENA_ROW_OFF * cellPx, cellPx, 3);
        ctx.fillRect(c * cellPx, (ARENA_ROW_OFF + ARENA_ROWS) * cellPx - 3, cellPx, 3);
      }
    }
    for (let r = 0; r < ARENA_ROWS; r++) {
      if (arena.rows[r]?.[0] === '.' && arena.rows[r]?.[ARENA_COLS - 1] === '.') {
        const y = (r + ARENA_ROW_OFF) * cellPx;
        ctx.fillRect(0, y, 3, cellPx);
        ctx.fillRect(widthPx - 3, y, 3, cellPx);
      }
    }

    // 5. Grid lines (8x8 tile grid + optional 2x2 NES attribute grid)
    if (showGrid) {
      ctx.strokeStyle = 'rgba(255, 255, 255, 0.08)';
      ctx.lineWidth = 1;
      for (let c = 0; c <= ARENA_COLS; c++) {
        ctx.beginPath();
        ctx.moveTo(c * cellPx + 0.5, ARENA_ROW_OFF * cellPx);
        ctx.lineTo(c * cellPx + 0.5, (ARENA_ROW_OFF + ARENA_ROWS) * cellPx);
        ctx.stroke();
      }
      for (let r = 0; r <= ARENA_ROWS; r++) {
        ctx.beginPath();
        ctx.moveTo(0, (r + ARENA_ROW_OFF) * cellPx + 0.5);
        ctx.lineTo(widthPx, (r + ARENA_ROW_OFF) * cellPx + 0.5);
        ctx.stroke();
      }
    }

    if (showAttrGrid) {
      ctx.strokeStyle = 'rgba(227, 179, 65, 0.25)';
      ctx.lineWidth = 1;
      for (let c = 0; c <= ARENA_COLS; c += 2) {
        ctx.beginPath();
        ctx.moveTo(c * cellPx + 0.5, ARENA_ROW_OFF * cellPx);
        ctx.lineTo(c * cellPx + 0.5, (ARENA_ROW_OFF + ARENA_ROWS) * cellPx);
        ctx.stroke();
      }
      for (let sr = ARENA_ROW_OFF; sr <= ARENA_ROW_OFF + ARENA_ROWS; sr += 2) {
        // Screen rows 2..3 share attr row 0, 4..5 share attr row 1, etc.
        const drawY = (sr & ~1) * cellPx + 0.5;
        ctx.beginPath();
        ctx.moveTo(0, drawY);
        ctx.lineTo(widthPx, drawY);
        ctx.stroke();
      }

      // Highlight NES 2x2 attribute-block clashes in red
      clashes.forEach((cl) => {
        const bx = cl.attrBlockX * 2 * cellPx;
        const by = cl.attrBlockY * 2 * cellPx;
        ctx.strokeStyle = '#ff4444';
        ctx.lineWidth = 2;
        ctx.strokeRect(bx + 1, by + 1, cellPx * 2 - 2, cellPx * 2 - 2);
        ctx.fillStyle = 'rgba(255, 68, 68, 0.24)';
        ctx.fillRect(bx, by, cellPx * 2, cellPx * 2);
      });
    }

    // Symmetry center axis line when Symmetry X active
    if (symmetryX) {
      ctx.save();
      ctx.setLineDash([4, 4]);
      ctx.strokeStyle = 'rgba(188, 140, 255, 0.65)';
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo((ARENA_COLS / 2) * cellPx, ARENA_ROW_OFF * cellPx);
      ctx.lineTo((ARENA_COLS / 2) * cellPx, (ARENA_ROW_OFF + ARENA_ROWS) * cellPx);
      ctx.stroke();
      ctx.restore();
    }

    // 6. Entities overlay: Spawns, Powerups, Moving Hazards
    if (showEntities) {
      // Spawns (16x16 sprite at tx*8, (ty+3)*8)
      arena.spawns.forEach((sp, i) => {
        const sx = sp.x * cellPx;
        const sy = (sp.y + ARENA_ROW_OFF) * cellPx;
        const sprImg = images.get(`spr:p${i + 1}`);
        if (sprImg) {
          ctx.drawImage(sprImg, sx, sy, cellPx * 2, cellPx * 2);
        }
        const selected = activeLayer === 'spawns' && selectedSlot === i;
        ctx.strokeStyle = selected ? '#ffffff' : PLAYER_COLORS[i];
        ctx.lineWidth = selected ? 2 : 1;
        ctx.strokeRect(sx + 1, sy + 1, cellPx * 2 - 2, cellPx * 2 - 2);
        ctx.fillStyle = PLAYER_COLORS[i];
        ctx.fillRect(sx, sy - 11, 18, 11);
        ctx.fillStyle = '#ffffff';
        ctx.font = 'bold 9px monospace';
        ctx.fillText(`P${i + 1}`, sx + 3, sy - 2);
      });

      // Powerup pedestals
      arena.powerups.forEach((p, i) => {
        const px = p.x * cellPx;
        const py = (p.y + ARENA_ROW_OFF) * cellPx;
        const pupImg = images.get(`spr:pup${i + 1}`);
        if (pupImg) {
          ctx.drawImage(pupImg, px, py, cellPx, cellPx);
        }
        const selected = activeLayer === 'powerups' && selectedSlot === i;
        ctx.strokeStyle = selected ? '#ffffff' : '#58a6ff';
        ctx.lineWidth = selected ? 2 : 1.5;
        ctx.strokeRect(px + 1, py + 1, cellPx - 2, cellPx - 2);
        ctx.fillStyle = '#1f6feb';
        ctx.fillRect(px, py - 10, 26, 10);
        ctx.fillStyle = '#ffffff';
        ctx.font = 'bold 8px monospace';
        ctx.fillText(`PUP${i + 1}`, px + 2, py - 2);
      });

      // Hazards + patrol tracks
      arena.hazards.forEach((h, i) => {
        const scale = zoom;
        const minPxX = h.min_x * scale;
        const maxPxX = h.max_x * scale;
        const minPxY = (h.min_y + ARENA_ROW_OFF * 8) * scale;
        const maxPxY = (h.max_y + ARENA_ROW_OFF * 8) * scale;
        const hx = h.x * scale;
        const hy = (h.y + ARENA_ROW_OFF * 8) * scale;

        ctx.save();
        ctx.setLineDash([4, 3]);
        ctx.strokeStyle = activeLayer === 'hazards' && selectedSlot === i ? '#ffffff' : '#f0b840';
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(minPxX + cellPx / 2, minPxY + cellPx / 2);
        ctx.lineTo(maxPxX + cellPx / 2, maxPxY + cellPx / 2);
        ctx.stroke();
        ctx.restore();

        const shImg = images.get('spr:shuriken');
        if (shImg) {
          ctx.drawImage(shImg, hx, hy, cellPx, cellPx);
        }
        ctx.strokeStyle = activeLayer === 'hazards' && selectedSlot === i ? '#ffffff' : '#f05040';
        ctx.lineWidth = 1.5;
        ctx.strokeRect(hx + 0.5, hy + 0.5, cellPx - 1, cellPx - 1);
        ctx.fillStyle = '#d35400';
        ctx.fillRect(hx, hy - 10, 16, 10);
        ctx.fillStyle = '#ffffff';
        ctx.font = 'bold 8px monospace';
        ctx.fillText(`H${i + 1}`, hx + 2, hy - 2);
      });
    }

    // 7. Hover & Rect preview cursor
    if (hover) {
      if (activeLayer === 'terrain' && activeTool === 'rect' && rectStart) {
        const x0 = Math.min(rectStart.x, hover.x);
        const x1 = Math.max(rectStart.x, hover.x);
        const y0 = Math.min(rectStart.y, hover.y);
        const y1 = Math.max(rectStart.y, hover.y);
        ctx.strokeStyle = '#58a6ff';
        ctx.lineWidth = 2;
        ctx.strokeRect(
          x0 * cellPx + 1,
          (y0 + ARENA_ROW_OFF) * cellPx + 1,
          (x1 - x0 + 1) * cellPx - 2,
          (y1 - y0 + 1) * cellPx - 2
        );
        if (symmetryX) {
          const mx0 = ARENA_COLS - 1 - x1;
          const mx1 = ARENA_COLS - 1 - x0;
          ctx.strokeStyle = 'rgba(188, 140, 255, 0.85)';
          ctx.strokeRect(
            mx0 * cellPx + 1,
            (y0 + ARENA_ROW_OFF) * cellPx + 1,
            (mx1 - mx0 + 1) * cellPx - 2,
            (y1 - y0 + 1) * cellPx - 2
          );
        }
      } else {
        const hx = hover.x * cellPx;
        const hy = (hover.y + ARENA_ROW_OFF) * cellPx;
        ctx.strokeStyle = '#ffffff';
        ctx.lineWidth = 1.5;
        const w = activeLayer === 'spawns' ? cellPx * 2 : cellPx;
        const h = activeLayer === 'spawns' ? cellPx * 2 : cellPx;
        ctx.strokeRect(hx + 1, hy + 1, w - 2, h - 2);

        if (activeLayer === 'terrain' && symmetryX) {
          const mx = (ARENA_COLS - 1 - hover.x) * cellPx;
          ctx.strokeStyle = 'rgba(188, 140, 255, 0.8)';
          ctx.strokeRect(mx + 1, hy + 1, cellPx - 2, cellPx - 2);
        }
      }
    }
  }, [
    arena,
    images,
    zoom,
    showGrid,
    showAttrGrid,
    showCollision,
    showEntities,
    clashes,
    hover,
    rectStart,
    activeLayer,
    activeTool,
    selectedSlot,
    symmetryX,
    cellPx,
    widthPx,
    heightPx,
  ]);

  const toArenaCell = (e: React.MouseEvent<HTMLCanvasElement>): { x: number; y: number } | null => {
    const canvas = canvasRef.current;
    if (!canvas) return null;
    const rect = canvas.getBoundingClientRect();
    const px = ((e.clientX - rect.left) / rect.width) * widthPx;
    const py = ((e.clientY - rect.top) / rect.height) * heightPx;
    const col = Math.floor(px / cellPx);
    const sr = Math.floor(py / cellPx);
    const ar = sr - ARENA_ROW_OFF;
    if (col < 0 || col >= ARENA_COLS || ar < 0 || ar >= ARENA_ROWS) return null;
    return { x: col, y: ar };
  };

  const applyAtCell = (x: number, y: number, ch: string) => {
    onPaintCell(x, y, ch);
    if (symmetryX) {
      const mx = ARENA_COLS - 1 - x;
      if (mx !== x) onPaintCell(mx, y, mirrorChar(ch));
    }
  };

  const handleMouseDown = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const cell = toArenaCell(e);
    if (!cell) return;

    if (e.button === 2) {
      // Right-click eyedropper
      const picked = arena.rows[cell.y]?.[cell.x] ?? '.';
      onPickTile(picked);
      return;
    }

    if (activeLayer === 'spawns') {
      onBeginStroke();
      onMoveSpawn(selectedSlot, Math.min(ARENA_COLS - 2, cell.x), Math.min(ARENA_ROWS - 2, cell.y));
      setDragging(true);
      return;
    }
    if (activeLayer === 'powerups') {
      onBeginStroke();
      onMovePowerup(selectedSlot, cell.x, cell.y);
      setDragging(true);
      return;
    }
    if (activeLayer === 'hazards') {
      onBeginStroke();
      onMoveHazard(selectedSlot, cell.x * 8, cell.y * 8);
      setDragging(true);
      return;
    }

    // Terrain layer
    if (activeTool === 'eyedropper') {
      onPickTile(arena.rows[cell.y]?.[cell.x] ?? '.');
      return;
    }

    const paintCh = activeTool === 'eraser' ? '.' : selectedTileChar;
    if (activeTool === 'fill') {
      onBeginStroke();
      onFillCell(cell.x, cell.y, paintCh);
      if (symmetryX) {
        const mx = ARENA_COLS - 1 - cell.x;
        if (mx !== cell.x) onFillCell(mx, cell.y, mirrorChar(paintCh));
      }
      return;
    }
    if (activeTool === 'rect') {
      setRectStart(cell);
      setDragging(true);
      return;
    }

    onBeginStroke();
    applyAtCell(cell.x, cell.y, paintCh);
    setDragging(true);
  };

  const handleMouseMove = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const cell = toArenaCell(e);
    setHover(cell);
    onHoverChange(cell);
    if (!dragging || !cell) return;

    if (activeLayer === 'spawns') {
      onMoveSpawn(selectedSlot, Math.min(ARENA_COLS - 2, cell.x), Math.min(ARENA_ROWS - 2, cell.y));
      return;
    }
    if (activeLayer === 'powerups') {
      onMovePowerup(selectedSlot, cell.x, cell.y);
      return;
    }
    if (activeLayer === 'hazards') {
      onMoveHazard(selectedSlot, cell.x * 8, cell.y * 8);
      return;
    }
    if (activeLayer === 'terrain' && (activeTool === 'brush' || activeTool === 'eraser')) {
      applyAtCell(cell.x, cell.y, activeTool === 'eraser' ? '.' : selectedTileChar);
    }
  };

  const handleMouseUp = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (dragging && activeLayer === 'terrain' && activeTool === 'rect' && rectStart) {
      const cell = toArenaCell(e) || hover || rectStart;
      const ch = selectedTileChar;
      onBeginStroke();
      onPaintRect(rectStart.x, rectStart.y, cell.x, cell.y, ch);
      if (symmetryX) {
        onPaintRect(ARENA_COLS - 1 - cell.x, rectStart.y, ARENA_COLS - 1 - rectStart.x, cell.y, mirrorChar(ch));
      }
    }
    setDragging(false);
    setRectStart(null);
  };

  return (
    <div className="canvas-viewport">
      <div className="canvas-frame">
        <canvas
          ref={canvasRef}
          width={widthPx}
          height={heightPx}
          style={{ width: widthPx, height: heightPx, cursor: activeTool === 'eyedropper' ? 'copy' : 'crosshair' }}
          onContextMenu={(e) => e.preventDefault()}
          onMouseDown={handleMouseDown}
          onMouseMove={handleMouseMove}
          onMouseUp={handleMouseUp}
          onMouseLeave={() => {
            setHover(null);
            onHoverChange(null);
            setDragging(false);
            setRectStart(null);
          }}
        />
      </div>
    </div>
  );
};
