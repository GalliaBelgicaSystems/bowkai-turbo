import React, { useEffect, useMemo, useRef, useState } from 'react';
import {
  ADV_ENEMY_CATALOG,
  ADV_ENEMY_LABELS,
  ADV_HAZARD_CATALOG,
  ADV_HAZARD_LABELS,
  ADV_PICKUP_CATALOG,
  ADV_PICKUP_LABELS,
  ARENA_COLS,
  ARENA_ROW_OFF,
  ARENA_ROWS,
  AdvEnemy,
  AdvEntityBrush,
  AdvEntityCategory,
  AdvHazard,
  ArenaData,
  AttrClash,
  BG_STAMPS,
  BgThemeId,
  EditorMode,
  THEME_BY_ID,
  TILE_BY_CHAR,
  TILES,
  getEffectiveSkyRgb,
  getEffectiveTheme,
  getStampOrElement,
  mirrorChar,
} from '../model/Arena';
import {
  drawHorizSpringGuide,
  drawPlatformJumpGuide,
  drawPlatformJumpGuidePx,
  drawUpSpringGuide,
} from '../utils/jumpGuides';
import {
  batBobOffset,
  buildSlimeYProfile,
  buildTerrainSlopeGrid,
  enemyHasPatrolBounds,
  isVerticalBat,
  lookupProfileY,
  sampleEnemyPatrol,
  sampleHazardPatrol,
  sampleMpHazardPatrol,
} from '../model/patrolPreview';
import { BoxSelection, isStampInBox, normalizeBox } from '../model/regionOps';
import { EditLayer } from './LayerPanel';
import { GroundSelection, ToolType } from './Toolbar';

interface ArenaCanvasProps {
  arena: ArenaData;
  editorMode: EditorMode;
  assetRev?: number;
  activeTool: ToolType;
  activeLayer: EditLayer;
  selectedTileChar: string;
  selectedStampId: string;
  selectedStampPal: 0 | 1 | 2 | 3;
  selectedSlot: number;
  symmetryX: boolean;
  zoom: number;
  romView?: boolean;
  showGrid: boolean;
  showAttrGrid: boolean;
  showCollision: boolean;
  showEntities: boolean;
  showBg: boolean;
  animateParallax: boolean;
  clashes: AttrClash[];
  onPaintCell: (x: number, y: number, ch: string) => void;
  onPaintRect: (x0: number, y0: number, x1: number, y1: number, ch: string) => void;
  onFillCell: (x: number, y: number, ch: string) => void;
  onPickTile: (ch: string) => void;
  onPlaceBgStamp: (stampId: string, x: number, y: number, pal: 0 | 1 | 2 | 3) => void;
  onPaintBgRect?: (x0: number, y0: number, x1: number, y1: number, stampId: string, pal: 0 | 1 | 2 | 3) => void;
  onFillBgStamp?: (x: number, y: number, stampId: string, pal: 0 | 1 | 2 | 3) => void;
  onRemoveBgStampAt: (x: number, y: number) => void;
  onEraseCell: (x: number, y: number, layer: EditLayer) => void;
  onMoveSpawn: (slot: number, x: number, y: number) => void;
  onMoveCheckpoint?: (slot: 0 | 1, nesX: number, nesY: number) => void;
  onSelectCheckpoint?: (slot: 0 | 1) => void;
  onMovePowerup: (slot: number, x: number, y: number) => void;
  onMoveHazard: (slot: number, px: number, py: number) => void;
  onEraseEntityAt?: (nesX: number, nesY: number) => boolean;
  selectedAdvEntity?: AdvEntityBrush;
  selectedAdvTarget?: { category: AdvEntityCategory; index: number } | null;
  onSelectAdvTarget?: (target: { category: AdvEntityCategory; index: number } | null) => void;
  onAddAdvEntity?: (brush: AdvEntityBrush, nesX: number, nesY: number) => void;
  onMoveAdvEntity?: (category: AdvEntityCategory, index: number, nesX: number, nesY: number) => void;
  onDragAdvPatrol?: (category: 'enemy' | 'hazard', index: number, patch: Partial<AdvEnemy> | Partial<AdvHazard>) => void;
  onSelectMpEntity?: (layer: 'spawns' | 'powerups' | 'hazards', slot: number) => void;
  onBeginStroke: () => void;
  onHoverChange: (pos: { x: number; y: number } | null) => void;
  onHoverNesPxChange?: (pos: { x: number; y: number } | null) => void;
  groundSelection?: GroundSelection | null;
  onChangeGroundSelection?: (sel: GroundSelection | null) => void;
  boxSelection?: BoxSelection | null;
  onChangeBoxSelection?: (sel: BoxSelection | null) => void;
  onMoveBoxSelection?: (dx: number, dy: number) => void;
}

const PLAYER_COLORS = ['#e04030', '#4878ff', '#28c858', '#f0a820'];
const RANGE_TARGETS: Array<[number, number]> = [
  [128, 42], [216, 84], [180, 140], [176, 166], [72, 140], [224, 214],
];
const RANGE_CRACKED: Array<[number, number]> = [
  [10, 14], [10, 15], [21, 14], [21, 15],
];
const RANGE_PEDESTALS: Array<{ x: number; y: number; label: string; spr: string }> = [
  { x: 44,  y: 212, label: 'Bomb Arrow',    spr: 'spr:pup_bomb' },
  { x: 76,  y: 188, label: 'Bolt Arrow',    spr: 'spr:pup_bolt' },
  { x: 124, y: 212, label: 'Prism Arrow',   spr: 'spr:pup_ricochet' },
  { x: 172, y: 188, label: 'Drill Arrow',   spr: 'spr:pup_drill' },
  { x: 188, y: 212, label: 'Bramble Arrow', spr: 'spr:pup_bramble' },
];
const ADV_ENEMY_COLOR: Record<number, string> = Object.fromEntries(
  ADV_ENEMY_CATALOG.map((e) => [e.kind, e.color])
);
const ADV_PICKUP_COLOR: Record<number, string> = Object.fromEntries(
  ADV_PICKUP_CATALOG.map((p) => [p.kind, p.color])
);
const ADV_HAZARD_COLOR: Record<number, string> = Object.fromEntries(
  ADV_HAZARD_CATALOG.map((h) => [h.kind, h.color])
);

export const ArenaCanvas: React.FC<ArenaCanvasProps> = ({
  arena,
  editorMode,
  assetRev = 0,
  activeTool,
  activeLayer,
  selectedTileChar,
  selectedStampId,
  selectedStampPal,
  selectedSlot,
  symmetryX,
  zoom,
  romView = true,
  showGrid,
  showAttrGrid,
  showCollision,
  showEntities,
  showBg,
  animateParallax,
  clashes,
  onPaintCell,
  onPaintRect,
  onFillCell,
  onPickTile,
  onPlaceBgStamp,
  onPaintBgRect,
  onFillBgStamp,
  onRemoveBgStampAt,
  onEraseCell,
  onMoveSpawn,
  onMoveCheckpoint,
  onSelectCheckpoint,
  onMovePowerup,
  onMoveHazard,
  onEraseEntityAt,
  selectedAdvEntity = { category: 'enemy', kind: 1 },
  selectedAdvTarget = null,
  onSelectAdvTarget,
  onAddAdvEntity,
  onMoveAdvEntity,
  onDragAdvPatrol,
  onSelectMpEntity,
  onBeginStroke,
  onHoverChange,
  onHoverNesPxChange,
  groundSelection = null,
  onChangeGroundSelection,
  boxSelection = null,
  onChangeBoxSelection,
  onMoveBoxSelection,
}) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const overlayCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const animStartRef = useRef<number>(performance.now());
  const [images, setImages] = useState<Map<string, HTMLImageElement>>(new Map());
  const [romPreviewImg, setRomPreviewImg] = useState<HTMLImageElement | null>(null);
  const romPreviewKeyRef = useRef<string>('');
  const renderedRowsRef = useRef<string[] | null>(null);
  const renderedStampsRef = useRef<ArenaData['bg_stamps'] | null>(null);
  const romObjUrlRef = useRef<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [draggingAdv, setDraggingAdv] = useState<{ category: AdvEntityCategory; index: number } | null>(null);
  const [draggingPatrol, setDraggingPatrol] = useState<{
    category: 'enemy' | 'hazard';
    index: number;
    end: 'min' | 'max';
    vertical: boolean;
  } | null>(null);
  const [draggingMp, setDraggingMp] = useState<{
    category: 'spawns' | 'powerups' | 'hazards';
    index: number;
  } | null>(null);
  const [draggingChk, setDraggingChk] = useState<0 | 1 | null>(null);
  const [hoverSelect, setHoverSelect] = useState<
    | { kind: 'patrol'; category: 'enemy' | 'hazard'; index: number; end: 'min' | 'max'; vertical: boolean }
    | { kind: 'adv'; category: AdvEntityCategory; index: number }
    | { kind: 'mp'; category: 'spawns' | 'powerups' | 'hazards'; index: number }
    | { kind: 'chk'; index: 0 | 1 }
    | null
  >(null);
  const [rectStart, setRectStart] = useState<{ x: number; y: number } | null>(null);
  const [groundDragStart, setGroundDragStart] = useState<number | null>(null);
  const [boxDragStart, setBoxDragStart] = useState<{ x: number; y: number } | null>(null);
  const [boxDidDrag, setBoxDidDrag] = useState(false);
  const [boxMoveAnchor, setBoxMoveAnchor] = useState<{ x: number; y: number } | null>(null);
  const [boxMoveDelta, setBoxMoveDelta] = useState<{ dx: number; dy: number } | null>(null);
  const [lastBgBrushCell, setLastBgBrushCell] = useState<{ x: number; y: number } | null>(null);
  const [hover, setHover] = useState<{ x: number; y: number } | null>(null);
  const [parallaxFrame, setParallaxFrame] = useState<number>(0);

  const gridCols = arena.rows[0]?.length || arena.width || ARENA_COLS;
  const gridRows = arena.rows.length || arena.height || ARENA_ROWS;
  const isAdv = editorMode === 'adventure';
  const totalNesRows = gridRows + ARENA_ROW_OFF + (isAdv ? 0 : 1);

  const cellPx = 8 * zoom;
  const widthPx = gridCols * cellPx;
  const heightPx = totalNesRows * cellPx;

  const slopeGrid = useMemo(
    () => (isAdv ? buildTerrainSlopeGrid(arena) : null),
    [isAdv, arena.rows, arena.bg_stamps, arena.theme]
  );

  const effectiveTheme: BgThemeId = getEffectiveTheme(arena);
  const stampTheme: BgThemeId = effectiveTheme === 'classic' ? 'japan' : effectiveTheme;
  const skyRgb = getEffectiveSkyRgb(arena);

  // Live 3-step NES CHR parallax ticker (matches frame_cnt >> 5 % 3 ≈ 533ms/phase)
  useEffect(() => {
    if (!animateParallax) {
      setParallaxFrame(0);
      return;
    }
    const id = window.setInterval(() => {
      setParallaxFrame((f) => (f + 1) % 3);
    }, 530);
    return () => window.clearInterval(id);
  }, [animateParallax]);

  // Load NES themed tiles, scenic stamps (incl. 3 parallax frames), and sprite PNGs
  useEffect(() => {
    let cancelled = false;
    const map = new Map<string, HTMLImageElement>();
    const urls: Array<[string, string]> = [
      ...TILES.map((t): [string, string] => [`tile:${t.char}`, `/themes/${effectiveTheme}/tiles/${t.id}.png`]),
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
      ['spr:pup_bomb', '/sprites/pup_bomb.png'],
      ['spr:pup_bolt', '/sprites/pup_bolt.png'],
      ['spr:pup_ricochet', '/sprites/pup_ricochet.png'],
      ['spr:pup_drill', '/sprites/pup_drill.png'],
      ['spr:pup_bramble', '/sprites/pup_bramble.png'],
    ];

    for (const s of BG_STAMPS) {
      for (let p = 0; p < 4; p++) {
        if (s.parallax) {
          for (let f = 0; f < 3; f++) {
            urls.push([`stamp:${s.id}:${p}:${f}`, `/themes/${stampTheme}/stamps/${s.id}_p${p}_f${f}.png`]);
          }
        } else {
          urls.push([`stamp:${s.id}:${p}:0`, `/themes/${stampTheme}/stamps/${s.id}_p${p}.png`]);
        }
      }
    }

    const customEls = THEME_BY_ID.get(effectiveTheme)?.elements ?? [];
    for (const el of customEls) {
      for (let p = 0; p < 4; p++) {
        urls.push([`el:${el.id}:${p}:0`, `/themes/${effectiveTheme}/elements/${el.id}_p${p}.png`]);
      }
    }

    const q = assetRev > 0 ? `?v=${assetRev}` : '';
    let remaining = urls.length;
    urls.forEach(([key, src]) => {
      const img = new Image();
      img.onload = () => {
        if (!cancelled) map.set(key, img);
        remaining--;
        if (remaining === 0 && !cancelled) setImages(new Map(map));
      };
      img.onerror = () => {
        remaining--;
        if (remaining === 0 && !cancelled) setImages(new Map(map));
      };
      img.src = src + q;
    });

    return () => {
      cancelled = true;
    };
  }, [effectiveTheme, stampTheme, assetRev]);

  // Fast initial load of pre-prepared ROM-exact level preview PNG (prepared by export_editor_assets.py)
  useEffect(() => {
    if (!romView) return;
    let cancelled = false;
    const prefix = editorMode === 'adventure' ? 'adv' : editorMode === 'range' ? 'range' : 'mp';
    const key = `${prefix}:${arena.id}`;
    if (romPreviewKeyRef.current !== key) {
      setRomPreviewImg(null);
      romPreviewKeyRef.current = key;
    }
    const q = `?v=${assetRev}_${Date.now()}`;
    const img = new Image();
    img.onload = () => {
      if (!cancelled) {
        romPreviewKeyRef.current = key;
        setRomPreviewImg(img);
        renderedRowsRef.current = arena.rows;
        renderedStampsRef.current = arena.bg_stamps ?? null;
      }
    };
    img.src = `/rom_previews/${prefix}_${arena.id}.png${q}`;
    return () => {
      cancelled = true;
    };
    // Only run on level switch / mode switch / CHR asset update; live edits use the debounced POST below
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [arena.id, editorMode, assetRev, romView]);

  // Live debounced ROM-exact render whenever terrain, theme, sky, or stamps are edited
  useEffect(() => {
    if (!romView) return;
    let cancelled = false;
    const controller = new AbortController();
    const prefix = editorMode === 'adventure' ? 'adv' : editorMode === 'range' ? 'range' : 'mp';
    const key = `${prefix}:${arena.id}`;
    const timer = window.setTimeout(async () => {
      try {
        const res = await fetch('/api/rom-preview', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ editorMode, arena }),
          signal: controller.signal,
        });
        if (!res.ok || cancelled) return;
        const blob = await res.blob();
        if (cancelled) return;
        const objUrl = URL.createObjectURL(blob);
        const img = new Image();
        img.onload = () => {
          if (cancelled) {
            URL.revokeObjectURL(objUrl);
            return;
          }
          if (romObjUrlRef.current) URL.revokeObjectURL(romObjUrlRef.current);
          romObjUrlRef.current = objUrl;
          romPreviewKeyRef.current = key;
          renderedRowsRef.current = arena.rows;
          renderedStampsRef.current = arena.bg_stamps ?? null;
          setRomPreviewImg(img);
        };
        img.onerror = () => URL.revokeObjectURL(objUrl);
        img.src = objUrl;
      } catch {
        // Ignore aborted requests or offline fallback
      }
    }, 120);

    return () => {
      cancelled = true;
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [romView, editorMode, arena.id, arena.rows, arena.theme, arena.sky, arena.auto_scenery, arena.bg_stamps, arena.checkpoint, arena.checkpoint2, assetRev]);

  // Main render pass
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    ctx.imageSmoothingEnabled = false;
    ctx.fillStyle = skyRgb;
    ctx.fillRect(0, 0, widthPx, heightPx);

    // 1. HUD Preview (screen rows 0..2)
    ctx.save();
    ctx.fillStyle = '#0a0a0e';
    ctx.fillRect(0, 0, widthPx, 2 * cellPx);
    const divImg = images.get('extra:divider');
    const starImg = images.get('extra:star_full');
    const ammoImg = images.get('extra:ammo_full');
    for (let c = 0; c < gridCols; c++) {
      if (divImg) ctx.drawImage(divImg, c * cellPx, 2 * cellPx, cellPx, cellPx);
    }
    ctx.font = `bold ${Math.max(10, Math.floor(cellPx * 0.65))}px monospace`;
    ctx.textBaseline = 'middle';
    if (isAdv) {
      ctx.fillStyle = '#f0c858';
      ctx.fillText(
        `P1  ♥♥♥  ↑↑↑   ${arena.name}  (${gridCols}×${gridRows})`,
        cellPx * 0.5,
        1.2 * cellPx
      );
    } else if (editorMode === 'trials') {
      ctx.fillStyle = '#f0c858';
      ctx.fillText('P1 ★     TRIALS   TGT:6   T:00', cellPx * 0.5, 1.2 * cellPx);
    } else if (editorMode === 'range') {
      ctx.fillStyle = '#f0c858';
      ctx.fillText('P1 ★    RANGE:NORMAL   TGT:6', cellPx * 0.5, 1.2 * cellPx);
    } else {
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
    }
    ctx.fillStyle = 'rgba(10, 10, 14, 0.35)';
    ctx.fillRect(0, 0, widthPx, ARENA_ROW_OFF * cellPx);
    ctx.restore();

    // 1b & 2. ROM-Exact PPU Render (autotiled metatiles + runtime backdrop + exact 2x2 hardware attrs)
    const expectedKey = `${editorMode === 'adventure' ? 'adv' : editorMode === 'range' ? 'range' : 'mp'}:${arena.id}`;
    const useRomImg =
      romView &&
      romPreviewImg &&
      romPreviewKeyRef.current === expectedKey &&
      romPreviewImg.naturalWidth === gridCols * 8 &&
      romPreviewImg.naturalHeight === gridRows * 8;

    const bgStamps = arena.bg_stamps ?? [];
    if (useRomImg && romPreviewImg) {
      ctx.drawImage(romPreviewImg, 0, ARENA_ROW_OFF * cellPx, gridCols * cellPx, gridRows * cellPx);

      // Instant 0ms local diff overlay for cells just painted while debounced live ROM render runs
      const baseRows = renderedRowsRef.current;
      if (baseRows && baseRows !== arena.rows) {
        for (let r = 0; r < gridRows; r++) {
          const curRow = arena.rows[r] || '';
          const oldRow = baseRows[r] || '';
          if (curRow === oldRow) continue;
          const py = (r + ARENA_ROW_OFF) * cellPx;
          for (let c = 0; c < gridCols; c++) {
            const ch = curRow[c] || '.';
            if (ch === (oldRow[c] || '.')) continue;
            const px = c * cellPx;
            ctx.fillStyle = skyRgb;
            ctx.fillRect(px, py, cellPx, cellPx);
            if (ch !== '.') {
              const img = images.get(`tile:${ch}`);
              if (img) ctx.drawImage(img, px, py, cellPx, cellPx);
            }
          }
        }
      }

      // Instant 0ms local diff overlay for added/removed bg_stamps while debounced ROM render runs
      const baseStamps = renderedStampsRef.current;
      if (baseStamps && baseStamps !== bgStamps) {
        const curSet = new Set(bgStamps.map((s) => `${s.stamp}:${s.x}:${s.y}:${s.pal}`));
        const oldSet = new Set(baseStamps.map((s) => `${s.stamp}:${s.x}:${s.y}:${s.pal}`));
        for (const st of baseStamps) {
          const sig = `${st.stamp}:${st.x}:${st.y}:${st.pal}`;
          if (curSet.has(sig)) continue;
          const sdef = getStampOrElement(st.stamp, effectiveTheme);
          if (!sdef) continue;
          const cells = sdef.cells.length > 0 ? sdef.cells : [[0, 0] as [number, number]];
          for (const [dx, dy] of cells) {
            const cx = st.x + dx;
            const cy = st.y + dy;
            if (cx < 0 || cx >= gridCols || cy < 0 || cy >= gridRows) continue;
            const px = cx * cellPx;
            const py = (cy + ARENA_ROW_OFF) * cellPx;
            ctx.fillStyle = skyRgb;
            ctx.fillRect(px, py, cellPx, cellPx);
            const ch = arena.rows[cy]?.[cx] ?? '.';
            if (ch !== '.') {
              const tImg = images.get(`tile:${ch}`);
              if (tImg) ctx.drawImage(tImg, px, py, cellPx, cellPx);
            }
          }
        }
        for (const st of bgStamps) {
          const sig = `${st.stamp}:${st.x}:${st.y}:${st.pal}`;
          if (oldSet.has(sig)) continue;
          const sdef = getStampOrElement(st.stamp, effectiveTheme);
          if (!sdef) continue;
          const fIdx = sdef.parallax ? parallaxFrame : 0;
          const imgKey = sdef.isCustomElement
            ? `el:${sdef.id}:${st.pal}:0`
            : `stamp:${sdef.id}:${st.pal}:${fIdx}`;
          const img = images.get(imgKey);
          if (!img) continue;
          const cellList: Array<[number, number, number]> =
            sdef.isCustomElement && sdef.cellSlots
              ? sdef.cellSlots
              : sdef.cells.map(([dx, dy]) => [dx, dy, 0]);
          const bLadder = sdef.roleBounds?.[5] ?? 0xc8;
          for (const [dx, dy, slot] of cellList) {
            const isFgCell = sdef.isCustomElement && (sdef.role === 'solid' || (slot >= 0x60 && slot < bLadder));
            const cx = st.x + dx;
            const cy = st.y + dy;
            if (cx < 0 || cx >= gridCols || cy < 0 || cy >= gridRows) continue;
            if (!isFgCell && (arena.rows[cy]?.[cx] ?? '.') !== '.') continue;
            ctx.drawImage(
              img,
              dx * 8,
              dy * 8,
              8,
              8,
              cx * cellPx,
              (cy + ARENA_ROW_OFF) * cellPx,
              cellPx,
              cellPx
            );
          }
        }
      }

      // Show blue outlines when editing Background / Element Stamp layer
      if (showBg && activeLayer === 'background' && bgStamps.length > 0) {
        for (const st of bgStamps) {
          const sdef = getStampOrElement(st.stamp, effectiveTheme);
          if (!sdef) continue;
          ctx.strokeStyle = sdef.isCustomElement ? 'rgba(134, 239, 172, 0.7)' : 'rgba(120, 210, 255, 0.55)';
          ctx.lineWidth = 1;
          ctx.strokeRect(
            st.x * cellPx + 0.5,
            (st.y + ARENA_ROW_OFF) * cellPx + 0.5,
            sdef.w * cellPx - 1,
            sdef.h * cellPx - 1
          );
        }
      }

      // Collision highlight overlay
      if (showCollision) {
        for (let r = 0; r < gridRows; r++) {
          const row = arena.rows[r] || '';
          const py = (r + ARENA_ROW_OFF) * cellPx;
          for (let c = 0; c < gridCols; c++) {
            const ch = row[c] || '.';
            const colType = TILE_BY_CHAR.get(ch)?.col;
            if (!colType || colType === 'COL_EMPTY') continue;
            const px = c * cellPx;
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
    } else {
      // Raw Grid fallback (when ROM View is toggled OFF)
      if (showBg && bgStamps.length > 0) {
        for (const st of bgStamps) {
          const sdef = getStampOrElement(st.stamp, effectiveTheme);
          if (!sdef) continue;
          const fIdx = sdef.parallax ? parallaxFrame : 0;
          const imgKey = sdef.isCustomElement
            ? `el:${sdef.id}:${st.pal}:0`
            : `stamp:${sdef.id}:${st.pal}:${fIdx}`;
          const img = images.get(imgKey);
          if (!img) continue;
          const cellList: Array<[number, number, number]> =
            sdef.isCustomElement && sdef.cellSlots
              ? sdef.cellSlots
              : sdef.cells.map(([dx, dy]) => [dx, dy, 0]);
          const bLadder = sdef.roleBounds?.[5] ?? 0xc8;
          for (const [dx, dy, slot] of cellList) {
            if (sdef.isCustomElement && (sdef.role === 'solid' || (slot >= 0x60 && slot < bLadder))) continue;
            const cx = st.x + dx;
            const cy = st.y + dy;
            if (cx < 0 || cx >= gridCols || cy < 0 || cy >= gridRows) continue;
            if ((arena.rows[cy]?.[cx] ?? '.') !== '.') continue;
            ctx.drawImage(
              img,
              dx * 8,
              dy * 8,
              8,
              8,
              cx * cellPx,
              (cy + ARENA_ROW_OFF) * cellPx,
              cellPx,
              cellPx
            );
          }
          if (activeLayer === 'background' && sdef.role === 'decor') {
            ctx.strokeStyle = sdef.isCustomElement ? 'rgba(134, 239, 172, 0.65)' : 'rgba(120, 210, 255, 0.45)';
            ctx.lineWidth = 1;
            ctx.strokeRect(
              st.x * cellPx + 0.5,
              (st.y + ARENA_ROW_OFF) * cellPx + 0.5,
              sdef.w * cellPx - 1,
              sdef.h * cellPx - 1
            );
          }
        }
      }

      for (let r = 0; r < gridRows; r++) {
        const row = arena.rows[r] || '.'.repeat(gridCols);
        const py = (r + ARENA_ROW_OFF) * cellPx;
        for (let c = 0; c < gridCols; c++) {
          const ch = row[c] || '.';
          const px = c * cellPx;
          if (ch !== '.') {
            const img = images.get(`tile:${ch}`);
            if (img) {
              if (ch === 'S' || ch === '}' || ch === '{') {
                const r0 = r > 0 ? r - 1 : 0;
                const c0 = c + 1 < gridCols ? c : Math.max(0, c - 1);
                ctx.drawImage(img, c0 * cellPx, (r0 + ARENA_ROW_OFF) * cellPx, cellPx * 2, cellPx * 2);
              } else {
                ctx.drawImage(img, px, py, cellPx, cellPx);
              }
            }
          }
        }
      }

      // Foreground custom element cells (solid / oneway / hazard / slope / ladder) render exact WxH artwork over terrain
      if (bgStamps.length > 0) {
        for (const st of bgStamps) {
          const sdef = getStampOrElement(st.stamp, effectiveTheme);
          if (!sdef || !sdef.isCustomElement) continue;
          const img = images.get(`el:${sdef.id}:${st.pal}:0`);
          if (!img) continue;
          const cellList: Array<[number, number, number]> =
            sdef.cellSlots ?? sdef.cells.map(([dx, dy]) => [dx, dy, 0x60]);
          const bLadder = sdef.roleBounds?.[5] ?? 0xc8;
          let drewFg = false;
          for (const [dx, dy, slot] of cellList) {
            if (!(sdef.role === 'solid' || (slot >= 0x60 && slot < bLadder))) continue;
            drewFg = true;
            const cx = st.x + dx;
            const cy = st.y + dy;
            if (cx < 0 || cx >= gridCols || cy < 0 || cy >= gridRows) continue;
            ctx.fillStyle = skyRgb;
            ctx.fillRect(cx * cellPx, (cy + ARENA_ROW_OFF) * cellPx, cellPx, cellPx);
            ctx.drawImage(
              img,
              dx * 8,
              dy * 8,
              8,
              8,
              cx * cellPx,
              (cy + ARENA_ROW_OFF) * cellPx,
              cellPx,
              cellPx
            );
          }
          if (activeLayer === 'background' && (drewFg || sdef.role !== 'decor')) {
            ctx.strokeStyle = 'rgba(134, 239, 172, 0.75)';
            ctx.lineWidth = 1;
            ctx.strokeRect(
              st.x * cellPx + 0.5,
              (st.y + ARENA_ROW_OFF) * cellPx + 0.5,
              sdef.w * cellPx - 1,
              sdef.h * cellPx - 1
            );
          }
        }
      }

      if (showCollision) {
        for (let r = 0; r < gridRows; r++) {
          const row = arena.rows[r] || '.'.repeat(gridCols);
          const py = (r + ARENA_ROW_OFF) * cellPx;
          for (let c = 0; c < gridCols; c++) {
            const ch = row[c] || '.';
            const px = c * cellPx;
            const colType = TILE_BY_CHAR.get(ch)?.col;
            if (ch === 'C') {
              ctx.fillStyle = 'rgba(249, 115, 22, 0.48)';
              ctx.fillRect(px, py, cellPx, cellPx);
            } else if (ch === 'S' || ch === '}' || ch === '{') {
              const r0 = r > 0 ? r - 1 : 0;
              const c0 = c + 1 < gridCols ? c : Math.max(0, c - 1);
              ctx.fillStyle =
                ch === '}' ? 'rgba(34, 197, 94, 0.46)' : ch === '{' ? 'rgba(236, 72, 153, 0.46)' : 'rgba(250, 204, 21, 0.50)';
              ctx.fillRect(c0 * cellPx, (r0 + ARENA_ROW_OFF) * cellPx, cellPx * 2, cellPx * 2);
            } else if (ch === 'I') {
              ctx.fillStyle = 'rgba(56, 189, 248, 0.45)';
              ctx.fillRect(px, py, cellPx, cellPx);
            } else if (colType === 'COL_SOLID') {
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

      // Shooting Range: draw the 4 runtime-stamped destructible cracked blocks
      if (editorMode === 'range') {
        const crImg = images.get('tile:*');
        for (const [cc, cr] of RANGE_CRACKED) {
          if (crImg) ctx.drawImage(crImg, cc * cellPx, (cr + ARENA_ROW_OFF) * cellPx, cellPx, cellPx);
        }
      }
    }

    // 3. Row 29 bottom wrap strip preview (multiplayer / trials / range only)
    if (!isAdv) {
      const botRow = arena.rows[gridRows - 1] || '';
      const stoneImg = images.get('tile:%');
      for (let c = 0; c < gridCols; c++) {
        if (botRow[c] !== '.' && stoneImg) {
          ctx.drawImage(stoneImg, c * cellPx, (gridRows + ARENA_ROW_OFF) * cellPx, cellPx, cellPx);
        }
      }
      ctx.fillStyle = 'rgba(10, 10, 14, 0.45)';
      ctx.fillRect(0, (gridRows + ARENA_ROW_OFF) * cellPx, widthPx, cellPx);

      // 4. Vertical / Horizontal Wrap Indicators
      ctx.fillStyle = 'rgba(88, 166, 255, 0.22)';
      for (let c = 0; c < gridCols; c++) {
        if (arena.rows[0]?.[c] === '.' && arena.rows[gridRows - 1]?.[c] === '.') {
          ctx.fillRect(c * cellPx, ARENA_ROW_OFF * cellPx, cellPx, 3);
          ctx.fillRect(c * cellPx, (ARENA_ROW_OFF + gridRows) * cellPx - 3, cellPx, 3);
        }
      }
      for (let r = 0; r < gridRows; r++) {
        if (arena.rows[r]?.[0] === '.' && arena.rows[r]?.[gridCols - 1] === '.') {
          const y = (r + ARENA_ROW_OFF) * cellPx;
          ctx.fillRect(0, y, 3, cellPx);
          ctx.fillRect(widthPx - 3, y, 3, cellPx);
        }
      }
    }

    // 5. Grid lines (8x8 tile grid + optional 2x2 NES attribute grid + 32-col NES screen markers)
    if (showGrid) {
      ctx.strokeStyle = 'rgba(255, 255, 255, 0.08)';
      ctx.lineWidth = 1;
      for (let c = 0; c <= gridCols; c++) {
        ctx.beginPath();
        ctx.moveTo(c * cellPx + 0.5, ARENA_ROW_OFF * cellPx);
        ctx.lineTo(c * cellPx + 0.5, (ARENA_ROW_OFF + gridRows) * cellPx);
        ctx.stroke();
      }
      for (let r = 0; r <= gridRows; r++) {
        ctx.beginPath();
        ctx.moveTo(0, (r + ARENA_ROW_OFF) * cellPx + 0.5);
        ctx.lineTo(widthPx, (r + ARENA_ROW_OFF) * cellPx + 0.5);
        ctx.stroke();
      }
    }

    if (isAdv) {
      // Subtle NES screen boundaries every 32 cols & every 26 rows
      ctx.save();
      ctx.setLineDash([6, 4]);
      ctx.strokeStyle = 'rgba(88, 166, 255, 0.32)';
      ctx.lineWidth = 1;
      for (let c = 32; c < gridCols; c += 32) {
        ctx.beginPath();
        ctx.moveTo(c * cellPx + 0.5, ARENA_ROW_OFF * cellPx);
        ctx.lineTo(c * cellPx + 0.5, (ARENA_ROW_OFF + gridRows) * cellPx);
        ctx.stroke();
      }
      for (let r = 26; r < gridRows; r += 26) {
        ctx.beginPath();
        ctx.moveTo(0, (r + ARENA_ROW_OFF) * cellPx + 0.5);
        ctx.lineTo(widthPx, (r + ARENA_ROW_OFF) * cellPx + 0.5);
        ctx.stroke();
      }
      ctx.restore();
    }

    if (showAttrGrid) {
      ctx.strokeStyle = 'rgba(227, 179, 65, 0.22)';
      ctx.lineWidth = 1;
      for (let c = 0; c <= gridCols; c += 2) {
        ctx.beginPath();
        ctx.moveTo(c * cellPx + 0.5, ARENA_ROW_OFF * cellPx);
        ctx.lineTo(c * cellPx + 0.5, (ARENA_ROW_OFF + gridRows) * cellPx);
        ctx.stroke();
      }
      for (let sr = ARENA_ROW_OFF; sr <= ARENA_ROW_OFF + gridRows; sr += 2) {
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
    if (symmetryX && !isAdv) {
      ctx.save();
      ctx.setLineDash([4, 4]);
      ctx.strokeStyle = 'rgba(188, 140, 255, 0.65)';
      ctx.lineWidth = 1.5;
      ctx.beginPath();
      ctx.moveTo((gridCols / 2) * cellPx, ARENA_ROW_OFF * cellPx);
      ctx.lineTo((gridCols / 2) * cellPx, (ARENA_ROW_OFF + gridRows) * cellPx);
      ctx.stroke();
      ctx.restore();
    }

    const drawTag = (text: string, x: number, y: number, bg: string, centered = false) => {
      ctx.save();
      ctx.font = 'bold 9px monospace';
      const padX = 3;
      const w = Math.ceil(ctx.measureText(text).width) + padX * 2;
      const h = 11;
      const bx = centered ? Math.round(x - w / 2) : Math.round(x);
      const by = Math.round(y - h);
      ctx.fillStyle = bg;
      ctx.fillRect(bx, by, w, h);
      ctx.fillStyle = '#ffffff';
      ctx.fillText(text, bx + padX, by + 8);
      ctx.restore();
    };

    const drawTarget = (pxX: number, pxY: number, label: string) => {
      const cx = pxX * zoom;
      const cy = pxY * zoom;
      const r = Math.max(5, cellPx * 0.55);
      ctx.save();
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.fillStyle = '#e03030';
      ctx.fill();
      ctx.lineWidth = 1.5;
      ctx.strokeStyle = '#ffffff';
      ctx.stroke();
      ctx.beginPath();
      ctx.arc(cx, cy, r * 0.45, 0, Math.PI * 2);
      ctx.fillStyle = '#ffffff';
      ctx.fill();
      ctx.restore();
      drawTag(label, cx, cy - r - 2, '#b01818', true);
    };

    // 6. Entities overlay: Mode-specific!
    if (showEntities) {
      const visibleSpawns =
        editorMode === 'multiplayer' ? (arena.spawns ?? []) : (arena.spawns ?? []).slice(0, 1);
      visibleSpawns.forEach((sp, i) => {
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
        drawTag(`Player ${i + 1}`, sx, sy - 1, PLAYER_COLORS[i]);
      });

      if (editorMode === 'multiplayer') {
        arena.powerups.forEach((p, i) => {
          const px = p.x * cellPx;
          const py = (p.y + ARENA_ROW_OFF) * cellPx;
          const pupImg = images.get(`spr:pup${i + 1}`);
          if (pupImg) ctx.drawImage(pupImg, px, py, cellPx, cellPx);
          const selected = activeLayer === 'powerups' && selectedSlot === i;
          ctx.strokeStyle = selected ? '#ffffff' : '#58a6ff';
          ctx.lineWidth = selected ? 2 : 1.5;
          ctx.strokeRect(px + 1, py + 1, cellPx - 2, cellPx - 2);
          drawTag(`Powerup ${i + 1}`, px, py - 1, '#1f6feb');
        });
      }

      if (editorMode === 'multiplayer' || editorMode === 'trials') {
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
          if (shImg) ctx.drawImage(shImg, hx, hy, cellPx, cellPx);
          ctx.strokeStyle = activeLayer === 'hazards' && selectedSlot === i ? '#ffffff' : '#f05040';
          ctx.lineWidth = 1.5;
          ctx.strokeRect(hx + 0.5, hy + 0.5, cellPx - 1, cellPx - 1);
          drawTag(`Shuriken ${i + 1}`, hx, hy - 1, '#d35400');
        });
      }

      // Trials overlay: 6 bullseye targets matching src/arenas.c:243-256
      if (editorMode === 'trials') {
        const tPts: Array<[number, number]> = [];
        for (let i = 1; i <= 3; i++) {
          const sp = arena.spawns[i];
          if (sp) tPts.push([sp.x * 8 + 4, sp.y * 8 + ARENA_ROW_OFF * 8 + 4]);
        }
        for (let i = 0; i < 2; i++) {
          const pu = arena.powerups[i];
          if (pu) tPts.push([pu.x * 8 + 4, pu.y * 8 + ARENA_ROW_OFF * 8 + 4]);
        }
        let t6y = ARENA_ROW_OFF * 8 + 100;
        for (let r = 10; r < 22; r++) {
          if ((arena.rows[r]?.[16] ?? '.') === '.') {
            t6y = r * 8 + ARENA_ROW_OFF * 8 + 4;
            break;
          }
        }
        tPts.push([128, t6y]);
        tPts.forEach(([tx, ty], i) => drawTarget(tx, ty, `Target ${i + 1}`));
      }

      // Shooting Range overlay: 6 targets + 5 permanent arrow pedestals
      if (editorMode === 'range') {
        RANGE_TARGETS.forEach(([tx, ty], i) => drawTarget(tx, ty, `Target ${i + 1}`));
        RANGE_PEDESTALS.forEach((ped) => {
          const px = ped.x * zoom;
          const py = ped.y * zoom;
          const img = images.get(ped.spr);
          if (img) ctx.drawImage(img, px, py, cellPx, cellPx);
          ctx.strokeStyle = '#58a6ff';
          ctx.lineWidth = 1.5;
          ctx.strokeRect(px, py, cellPx, cellPx);
          drawTag(ped.label, px + cellPx / 2, py - 1, '#1f6feb', true);
        });
      }

      // Adventure overlay: Boss Arena region, Checkpoints, Enemies, Hazards, Pickups
      if (isAdv) {
        if (!arena.has_portal && (arena.boss_col ?? 0) > 0) {
          const bcol = arena.boss_col ?? 0;
          const bx = bcol * cellPx;
          const bw = (gridCols - bcol) * cellPx;
          // Mirror adv_load.c tall boss floor scan so the Boss Arena box frames the actual chamber (top, mid, or bottom-right!)
          let byRow = 0;
          let bhRows = gridRows;
          if (gridRows > 26) {
            const explicitFlr = arena.boss_floor_row ?? 0;
            let floorRowFound = explicitFlr > 0 ? explicitFlr : -1;
            if (floorRowFound < 0) {
              const bc = Math.min(gridCols - 1, bcol + 2);
              const isSolidCh = (ch: string) => ch === '#' || ch === '%' || ch === '=' || ch === 'B';
              for (let rr = 18; rr < gridRows; rr++) {
                if (isSolidCh((arena.rows[rr] || '')[bc] || '.')) {
                  let ok = true;
                  for (let k = 1; k <= 14; k++) {
                    if (rr - k >= 0 && isSolidCh((arena.rows[rr - k] || '')[bc] || '.')) {
                      ok = false;
                      break;
                    }
                  }
                  if (ok) {
                    floorRowFound = rr;
                    break;
                  }
                }
              }
            }
            if (floorRowFound >= 0) {
              const floorPy = 24 + floorRowFound * 8;
              const maxCamY = (gridRows * 8 - 216) & ~7;
              const camY = Math.max(24, Math.min(maxCamY, (floorPy - 200) & ~7));
              byRow = Math.max(0, Math.floor((camY - 24) / 8));
              bhRows = Math.min(gridRows - byRow, 27);
            }
          }
          const byPx = (byRow + ARENA_ROW_OFF) * cellPx;
          const bhPx = bhRows * cellPx;
          ctx.save();
          ctx.fillStyle = 'rgba(200, 60, 240, 0.12)';
          ctx.fillRect(bx, byPx, bw, bhPx);
          ctx.setLineDash([6, 4]);
          ctx.strokeStyle = '#d2a8ff';
          ctx.lineWidth = 2;
          ctx.strokeRect(bx + 1, byPx + 1, bw - 2, bhPx - 2);
          ctx.fillStyle = '#6e40c9';
          ctx.fillRect(bx + 4, byPx + 4, 155, 16);
          ctx.fillStyle = '#ffffff';
          ctx.font = 'bold 10px monospace';
          ctx.fillText(`👹 BOSS: ${arena.boss_name ?? 'BOSS'}`, bx + 8, byPx + 15);
          ctx.restore();
        }

        // Checkpoints / Torii Gates (draggable in Select mode or Checkpoints layer!)
        const drawChk = (pt: [number, number] | undefined, lbl: string, slot: 0 | 1) => {
          if (!pt || pt[0] <= 0) return;
          const cx = pt[0] * zoom;
          const cy = pt[1] * zoom;
          const isHov = hoverSelect?.kind === 'chk' && hoverSelect.index === slot;
          const isSel = (activeLayer === 'checkpoints' && selectedSlot === slot) || draggingChk === slot;
          ctx.save();
          ctx.strokeStyle = isSel ? '#ffd86b' : isHov ? '#79c0ff' : 'rgba(46, 160, 67, 0.7)';
          ctx.lineWidth = isSel ? 2.5 : isHov ? 2 : 1.25;
          ctx.setLineDash(isSel || isHov ? [] : [3, 2]);
          ctx.strokeRect(cx - cellPx, cy - cellPx * 1.5, cellPx * 3, cellPx * 3.25);
          ctx.setLineDash([]);
          ctx.fillStyle = isSel ? '#ffd86b' : isHov ? '#58a6ff' : '#2ea043';
          ctx.fillRect(cx, cy - cellPx * 1.5, 3, cellPx * 2.5);
          ctx.restore();
          drawTag(`⛩️ ${lbl}`, cx + 3, cy - cellPx * 1.5 - 2, isSel ? '#9a6700' : isHov ? '#1f6feb' : '#2ea043');
        };
        drawChk(arena.checkpoint, 'Checkpoint 1', 0);
        drawChk(arena.checkpoint2, 'Checkpoint 2', 1);

        // Enemies
        (arena.adv_enemies ?? []).forEach((en, idx) => {
          const ex = en.x * zoom;
          const ey = en.y * zoom;
          const fill = ADV_ENEMY_COLOR[en.kind] ?? '#f85149';
          const bg =
            en.kind === 2
              ? '#9c27b0'
              : en.kind === 3
              ? '#c86400'
              : en.kind === 4
              ? '#c62828'
              : en.kind === 5
              ? '#a16207'
              : en.kind === 6
              ? '#475569'
              : en.kind === 7
              ? '#0284c7'
              : en.kind === 8
              ? '#ef4444'
              : '#b83227';
          const isSel = selectedAdvTarget?.category === 'enemy' && selectedAdvTarget.index === idx;
          const isHov = hoverSelect?.kind === 'adv' && hoverSelect.category === 'enemy' && hoverSelect.index === idx;
          const vertBat = isVerticalBat(en);
          ctx.save();
          if (enemyHasPatrolBounds(en) && !isSel) {
            ctx.setLineDash([3, 3]);
            ctx.strokeStyle = isHov ? '#79c0ff' : 'rgba(248, 81, 73, 0.55)';
            ctx.lineWidth = isHov ? 2 : 1.5;
            ctx.beginPath();
            if (vertBat) {
              const cx = ex + cellPx * 0.6;
              ctx.moveTo(cx, en.minx * zoom + cellPx * 0.6);
              ctx.lineTo(cx, en.maxx * zoom + cellPx * 0.6);
            } else if (en.kind === 2) {
              // Subtle wave path for flying horizontal bat
              const x0 = en.minx * zoom + cellPx * 0.6;
              const x1 = en.maxx * zoom + cellPx * 0.6;
              const cy = ey + cellPx * 0.6;
              const steps = Math.max(8, Math.round((en.maxx - en.minx) / 4));
              for (let s = 0; s <= steps; s++) {
                const frac = s / steps;
                const px = x0 + (x1 - x0) * frac;
                const py = cy + Math.sin(frac * Math.PI * 2 * Math.max(1, (en.maxx - en.minx) / 64)) * 6 * zoom;
                if (s === 0) ctx.moveTo(px, py);
                else ctx.lineTo(px, py);
              }
            } else if (en.kind === 1 && slopeGrid?.hasSlopes) {
              const prof = buildSlimeYProfile(en, slopeGrid);
              if (prof) {
                const steps = Math.max(8, Math.round((en.maxx - en.minx) / 2));
                for (let s = 0; s <= steps; s++) {
                  const frac = s / steps;
                  const wx = en.minx + (en.maxx - en.minx) * frac;
                  const wy = lookupProfileY(prof, wx, en.y);
                  const px = wx * zoom + cellPx * 0.6;
                  const py = wy * zoom + cellPx * 0.6;
                  if (s === 0) ctx.moveTo(px, py);
                  else ctx.lineTo(px, py);
                }
              } else {
                ctx.moveTo(en.minx * zoom + cellPx * 0.6, ey + cellPx * 0.6);
                ctx.lineTo(en.maxx * zoom + cellPx * 0.6, ey + cellPx * 0.6);
              }
            } else {
              ctx.moveTo(en.minx * zoom + cellPx * 0.6, ey + cellPx * 0.6);
              ctx.lineTo(en.maxx * zoom + cellPx * 0.6, ey + cellPx * 0.6);
            }
            ctx.stroke();
            // Small end ticks
            ctx.setLineDash([]);
            ctx.beginPath();
            if (vertBat) {
              const cx = ex + cellPx * 0.6;
              ctx.moveTo(cx - 4, en.minx * zoom + cellPx * 0.6);
              ctx.lineTo(cx + 4, en.minx * zoom + cellPx * 0.6);
              ctx.moveTo(cx - 4, en.maxx * zoom + cellPx * 0.6);
              ctx.lineTo(cx + 4, en.maxx * zoom + cellPx * 0.6);
            } else {
              const prof = en.kind === 1 && slopeGrid?.hasSlopes ? buildSlimeYProfile(en, slopeGrid) : null;
              const cy0 = lookupProfileY(prof, en.minx, en.y) * zoom + cellPx * 0.6;
              const cy1 = lookupProfileY(prof, en.maxx, en.y) * zoom + cellPx * 0.6;
              ctx.moveTo(en.minx * zoom + cellPx * 0.6, cy0 - 4);
              ctx.lineTo(en.minx * zoom + cellPx * 0.6, cy0 + 4);
              ctx.moveTo(en.maxx * zoom + cellPx * 0.6, cy1 - 4);
              ctx.lineTo(en.maxx * zoom + cellPx * 0.6, cy1 + 4);
            }
            ctx.stroke();
          }
          const boxW = en.kind === 7 ? cellPx * 4 : cellPx * 1.2;
          const boxH = en.kind === 7 ? cellPx * 4 : cellPx * 1.2;
          ctx.fillStyle = fill;
          ctx.fillRect(ex, ey, boxW, boxH);
          ctx.strokeStyle = isSel ? '#58a6ff' : isHov ? '#a5d6ff' : '#ffffff';
          ctx.lineWidth = isSel ? 2.5 : isHov ? 2 : 1;
          ctx.strokeRect(ex, ey, boxW, boxH);
          ctx.restore();
          const enemyName = en.label || ADV_ENEMY_LABELS[en.kind] || `Enemy ${en.kind}`;
          drawTag(enemyName, ex + boxW * 0.5, ey - 2, isSel ? '#1f6feb' : bg, true);
        });

        // Adventure Hazards (Firebars, Saws & Ice/Hell Geysers)
        (arena.adv_hazards ?? []).forEach((hz, idx) => {
          const hx = (hz.kind === 2 ? hz.minx : hz.x) * zoom;
          const hy = hz.y * zoom;
          const isSel = selectedAdvTarget?.category === 'hazard' && selectedAdvTarget.index === idx;
          ctx.save();
          if (hz.kind === 6) {
            const htPx = Math.max(3, Math.min(6, hz.minx || 5)) * 8 * zoom;
            const isHell = (arena.theme ?? '').includes('hell');
            const isPara = (arena.theme ?? '').includes('paradise') || (arena.theme ?? '').includes('sky');
            ctx.fillStyle = isPara ? 'rgba(255, 224, 96, 0.62)' : (isHell ? 'rgba(220, 48, 24, 0.55)' : 'rgba(40, 140, 248, 0.55)');
            ctx.fillRect(hx + 3 * zoom, hy - htPx, 10 * zoom, htPx);
            ctx.fillStyle = isPara ? '#ffffff' : (isHell ? '#ffd86b' : '#ffffff');
            ctx.fillRect(hx, hy - htPx, 16 * zoom, 10 * zoom);
            ctx.fillStyle = isPara ? '#f59e0b' : (isHell ? '#ff6d00' : '#38bdf8');
            ctx.fillRect(hx, hy, 16 * zoom, 6 * zoom);
            if (isSel) {
              ctx.strokeStyle = '#58a6ff';
              ctx.lineWidth = 2;
              ctx.strokeRect(hx - 1, hy - htPx - 1, 16 * zoom + 2, htPx + 6 * zoom + 2);
            }
            ctx.restore();
            const gLbl = hz.label || (isPara ? 'Light Geyser' : 'Geyser');
            const gCol = isPara ? '#b45309' : (isHell ? '#b91c1c' : '#0369a1');
            drawTag(gLbl, hx + 8 * zoom, hy - htPx - 4, isSel ? '#1f6feb' : gCol, true);
            return;
          }
          if (hz.kind === 4 || hz.kind === 5) {
            const isVertPlat = hz.kind === 5;
            const pw = 24 * zoom;
            const ph = 8 * zoom;
            if (hz.maxx > hz.minx) {
              ctx.setLineDash([4, 3]);
              ctx.strokeStyle = isSel ? '#58a6ff' : isVertPlat ? 'rgba(34, 197, 94, 0.8)' : 'rgba(20, 184, 166, 0.8)';
              ctx.lineWidth = 2;
              ctx.beginPath();
              if (isVertPlat) {
                ctx.moveTo(hx + pw * 0.5, hz.minx * zoom);
                ctx.lineTo(hx + pw * 0.5, hz.maxx * zoom);
              } else {
                ctx.moveTo(hz.minx * zoom, hy + ph * 0.5);
                ctx.lineTo(hz.maxx * zoom + pw, hy + ph * 0.5);
              }
              ctx.stroke();
              ctx.setLineDash([]);
            }
            ctx.fillStyle = isVertPlat ? '#22c55e' : '#14b8a6';
            ctx.fillRect(hx, hy, pw, ph);
            ctx.fillStyle = 'rgba(255, 255, 255, 0.45)';
            ctx.fillRect(hx, hy, pw, Math.max(1.5, 2 * zoom));
            ctx.strokeStyle = isSel ? '#58a6ff' : '#0f172a';
            ctx.lineWidth = isSel ? 2.5 : 1.5;
            ctx.strokeRect(hx, hy, pw, ph);
            ctx.restore();
            const sv = hz.vx || (isVertPlat ? -1 : 1);
            const sp = Math.max(1, Math.abs(sv));
            const arrow = isVertPlat ? (sv < 0 ? '↑' : '↓') : (sv < 0 ? '←' : '→');
            const pLbl = `${hz.label || (isVertPlat ? 'V-Plat' : 'H-Plat')} ${arrow}${sp}x`;
            drawTag(pLbl, hx + pw * 0.5, hy - 4, isSel ? '#1f6feb' : isVertPlat ? '#15803d' : '#0f766e', true);
            return;
          }
          if (hz.kind === 2) {
            ctx.beginPath();
            ctx.arc(hx, hy, 22 * zoom, 0, Math.PI * 2);
            ctx.strokeStyle = isSel ? '#58a6ff' : 'rgba(255, 140, 40, 0.75)';
            ctx.lineWidth = 2;
            ctx.stroke();
          } else if (hz.maxx > hz.minx) {
            const isVert = hz.kind === 3;
            const isOneWay = (hz.tmr ?? 0) >= 1;
            ctx.setLineDash(isOneWay ? [6, 3] : [3, 3]);
            ctx.strokeStyle = isSel ? '#58a6ff' : isOneWay ? 'rgba(244, 63, 94, 0.85)' : 'rgba(255, 140, 40, 0.7)';
            ctx.lineWidth = isOneWay ? 2 : 1.5;
            ctx.beginPath();
            if (isVert) {
              ctx.moveTo(hx, hz.minx * zoom);
              ctx.lineTo(hx, hz.maxx * zoom);
            } else {
              ctx.moveTo(hz.minx * zoom, hy);
              ctx.lineTo(hz.maxx * zoom, hy);
            }
            ctx.stroke();
          }
          ctx.fillStyle = ADV_HAZARD_COLOR[hz.kind] ?? '#ff6d00';
          ctx.fillRect(hx - 4, hy - 4, 8, 8);
          if (isSel) {
            ctx.strokeStyle = '#58a6ff';
            ctx.lineWidth = 2;
            ctx.strokeRect(hx - 5, hy - 5, 10, 10);
          }
          ctx.restore();
          const baseName = hz.label || (hz.kind === 2 ? 'Firebar' : hz.kind === 3 ? 'V-Saw' : 'Saw');
          let hzName = baseName;
          if (hz.kind === 1 || hz.kind === 3) {
            const sv = hz.vx || 1;
            const sp = Math.max(1, Math.abs(sv));
            const arrow = hz.kind === 3 ? (sv < 0 ? '↑' : '↓') : (sv < 0 ? '←' : '→');
            const oneW = (hz.tmr ?? 0) >= 1 ? ` 1W` : '';
            hzName = `${baseName} ${arrow}${sp}x${oneW}`;
          }
          drawTag(hzName, hx, hy - 6, isSel ? '#1f6feb' : (hz.tmr ?? 0) >= 1 ? '#be123c' : '#c85000', true);
        });

        // Adventure Pickups
        (arena.adv_pickups ?? []).forEach((pu, idx) => {
          const px = pu.x * zoom;
          const py = pu.y * zoom;
          const puName = pu.label || ADV_PICKUP_LABELS[pu.kind] || `Pickup ${pu.kind ?? '?'}`;
          const bg = pu.kind === 9 ? '#c81e4b' : '#238636';
          const isSel = selectedAdvTarget?.category === 'pickup' && selectedAdvTarget.index === idx;
          ctx.save();
          ctx.fillStyle = ADV_PICKUP_COLOR[pu.kind] ?? (pu.kind === 9 ? '#ff3366' : '#3fb950');
          ctx.fillRect(px, py, cellPx, cellPx);
          ctx.strokeStyle = isSel ? '#58a6ff' : '#ffffff';
          ctx.lineWidth = isSel ? 2.5 : 1;
          ctx.strokeRect(px, py, cellPx, cellPx);
          ctx.restore();
          drawTag(puName, px + cellPx / 2, py - 2, isSel ? '#1f6feb' : bg, true);
        });
      }
    }

    // 7. Hover & Ghost Stamp / Rect preview cursor (suppressed in Select mode so entities stay crisp)
    if (hover && activeTool !== 'select') {
      if (activeLayer === 'adv_entities' && isAdv && activeTool !== 'eraser') {
        const gx = hover.x * cellPx;
        const gy = (hover.y + ARENA_ROW_OFF) * cellPx;
        const ghostColor =
          selectedAdvEntity.category === 'enemy'
            ? ADV_ENEMY_COLOR[selectedAdvEntity.kind] ?? '#f85149'
            : selectedAdvEntity.category === 'hazard'
            ? ADV_HAZARD_COLOR[selectedAdvEntity.kind] ?? '#ff6d00'
            : ADV_PICKUP_COLOR[selectedAdvEntity.kind] ?? '#3fb950';
        const ghostLabel =
          selectedAdvEntity.category === 'enemy'
            ? ADV_ENEMY_LABELS[selectedAdvEntity.kind] ?? 'Enemy'
            : selectedAdvEntity.category === 'hazard'
            ? ADV_HAZARD_LABELS[selectedAdvEntity.kind] ?? 'Hazard'
            : ADV_PICKUP_LABELS[selectedAdvEntity.kind] ?? 'Pickup';
        ctx.save();
        ctx.globalAlpha = 0.65;
        ctx.fillStyle = ghostColor;
        const isPlatBrush =
          selectedAdvEntity.category === 'hazard' &&
          (selectedAdvEntity.kind === 4 || selectedAdvEntity.kind === 5);
        const gw = isPlatBrush ? cellPx * 3 : selectedAdvEntity.category === 'enemy' ? cellPx * 1.2 : cellPx;
        const gh = selectedAdvEntity.category === 'enemy' ? cellPx * 1.2 : cellPx;
        ctx.fillRect(gx, gy, gw, gh);
        ctx.strokeStyle = '#ffffff';
        ctx.lineWidth = 1.5;
        ctx.setLineDash([3, 2]);
        ctx.strokeRect(gx, gy, gw, gh);
        ctx.restore();
        drawTag(`+ ${ghostLabel}`, gx + gw / 2, gy - 2, 'rgba(20, 26, 36, 0.88)', true);
      } else if (activeLayer === 'background' && activeTool === 'rect' && rectStart) {
        const x0 = Math.min(rectStart.x, hover.x);
        const x1 = Math.max(rectStart.x, hover.x);
        const y0 = Math.min(rectStart.y, hover.y);
        const y1 = Math.max(rectStart.y, hover.y);
        const sdef = getStampOrElement(selectedStampId, effectiveTheme);
        ctx.save();
        if (sdef) {
          const fIdx = sdef.parallax ? parallaxFrame : 0;
          const ghostKey = sdef.isCustomElement
            ? `el:${sdef.id}:${selectedStampPal}:0`
            : `stamp:${sdef.id}:${selectedStampPal}:${fIdx}`;
          const ghostImg = images.get(ghostKey);
          if (ghostImg) {
            ctx.globalAlpha = 0.55;
            const sw = Math.max(1, sdef.w);
            const sh = Math.max(1, sdef.h);
            for (let ay = y0; ay + sh - 1 <= y1; ay += sh) {
              for (let ax = x0; ax + sw - 1 <= x1; ax += sw) {
                ctx.drawImage(
                  ghostImg,
                  ax * cellPx,
                  (ay + ARENA_ROW_OFF) * cellPx,
                  sw * cellPx,
                  sh * cellPx
                );
              }
            }
          }
        }
        ctx.globalAlpha = 1;
        ctx.strokeStyle = '#58a6ff';
        ctx.lineWidth = 2;
        ctx.strokeRect(
          x0 * cellPx + 1,
          (y0 + ARENA_ROW_OFF) * cellPx + 1,
          (x1 - x0 + 1) * cellPx - 2,
          (y1 - y0 + 1) * cellPx - 2
        );
        ctx.restore();
        if (sdef && (sdef.role === 'oneway' || sdef.role === 'bridge')) {
          drawPlatformJumpGuide(ctx, x0, x1 - x0 + 1, y0, cellPx, zoom, widthPx);
        }
      } else if (activeLayer === 'background' && activeTool !== 'eraser') {
        const sdef = getStampOrElement(selectedStampId, effectiveTheme);
        if (sdef) {
          const fIdx = sdef.parallax ? parallaxFrame : 0;
          const ghostKey = sdef.isCustomElement
            ? `el:${sdef.id}:${selectedStampPal}:0`
            : `stamp:${sdef.id}:${selectedStampPal}:${fIdx}`;
          const ghostImg = images.get(ghostKey);
          const drawGhost = (gx: number, gy: number, stroke: string) => {
            ctx.save();
            ctx.globalAlpha = 0.65;
            if (ghostImg) {
              ctx.drawImage(
                ghostImg,
                gx * cellPx,
                (gy + ARENA_ROW_OFF) * cellPx,
                sdef.w * cellPx,
                sdef.h * cellPx
              );
            }
            ctx.globalAlpha = 1;
            ctx.strokeStyle = stroke;
            ctx.lineWidth = 1.5;
            ctx.strokeRect(
              gx * cellPx + 1,
              (gy + ARENA_ROW_OFF) * cellPx + 1,
              sdef.w * cellPx - 2,
              sdef.h * cellPx - 2
            );
            ctx.restore();
          };
          drawGhost(hover.x, hover.y, '#79c0ff');
          if (sdef.role === 'oneway' || sdef.role === 'bridge') {
            drawPlatformJumpGuide(ctx, hover.x, Math.max(1, sdef.w), hover.y, cellPx, zoom, widthPx);
          }
          if (symmetryX && !isAdv) {
            const mx = gridCols - sdef.w - hover.x;
            if (mx !== hover.x && mx >= 0 && mx + sdef.w <= gridCols) {
              drawGhost(mx, hover.y, 'rgba(188, 140, 255, 0.85)');
            }
          }
        }
      } else if (activeLayer === 'terrain' && activeTool === 'rect' && rectStart) {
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
        if (selectedTileChar === '-') {
          drawPlatformJumpGuide(ctx, x0, x1 - x0 + 1, y0, cellPx, zoom, widthPx);
        }
        if (symmetryX && !isAdv) {
          const mx0 = gridCols - 1 - x1;
          const mx1 = gridCols - 1 - x0;
          ctx.strokeStyle = 'rgba(188, 140, 255, 0.85)';
          ctx.strokeRect(
            mx0 * cellPx + 1,
            (y0 + ARENA_ROW_OFF) * cellPx + 1,
            (mx1 - mx0 + 1) * cellPx - 2,
            (y1 - y0 + 1) * cellPx - 2
          );
        }
      } else if (
        activeLayer === 'terrain' &&
        activeTool === 'brush' &&
        (selectedTileChar === 'S' || selectedTileChar === '}' || selectedTileChar === '{')
      ) {
        const r0 = hover.y > 0 ? hover.y - 1 : 0;
        const c0 = hover.x + 1 < gridCols ? hover.x : Math.max(0, hover.x - 1);
        const gx = c0 * cellPx;
        const gy = (r0 + ARENA_ROW_OFF) * cellPx;
        const sprImg = images.get(`tile:${selectedTileChar}`);
        ctx.save();
        if (sprImg) {
          ctx.globalAlpha = 0.72;
          ctx.drawImage(sprImg, gx, gy, cellPx * 2, cellPx * 2);
          ctx.globalAlpha = 1;
        }
        ctx.strokeStyle = '#ffd86b';
        ctx.lineWidth = 1.5;
        ctx.strokeRect(gx + 1, gy + 1, cellPx * 2 - 2, cellPx * 2 - 2);
        ctx.restore();
        if (selectedTileChar === 'S') {
          drawUpSpringGuide(ctx, c0, r0, cellPx, zoom, widthPx);
        } else if (selectedTileChar === '}') {
          drawHorizSpringGuide(ctx, c0, r0, 1, cellPx, zoom, widthPx);
        } else if (selectedTileChar === '{') {
          drawHorizSpringGuide(ctx, c0, r0, -1, cellPx, zoom, widthPx);
        }
      } else if (activeLayer === 'checkpoints' && isAdv) {
        const gx = hover.x * cellPx;
        const gy = (hover.y + ARENA_ROW_OFF) * cellPx;
        ctx.save();
        ctx.fillStyle = 'rgba(46, 160, 67, 0.22)';
        ctx.fillRect(gx - cellPx, gy - cellPx * 2, cellPx * 3, cellPx * 3);
        ctx.strokeStyle = '#4ade80';
        ctx.lineWidth = 2;
        ctx.setLineDash([4, 3]);
        ctx.strokeRect(gx - cellPx + 1, gy - cellPx * 2 + 1, cellPx * 3 - 2, cellPx * 3 - 2);
        ctx.restore();
        drawTag(`⛩️ Place CHK ${selectedSlot + 1}`, gx + cellPx * 0.5, gy - cellPx * 2 - 2, '#2ea043', true);
      } else {
        const hx = hover.x * cellPx;
        const hy = (hover.y + ARENA_ROW_OFF) * cellPx;
        ctx.strokeStyle = activeLayer === 'background' && activeTool === 'eraser' ? '#f85149' : '#ffffff';
        ctx.lineWidth = 1.5;
        const w = activeLayer === 'spawns' ? cellPx * 2 : cellPx;
        const h = activeLayer === 'spawns' ? cellPx * 2 : cellPx;
        ctx.strokeRect(hx + 1, hy + 1, w - 2, h - 2);
        if (activeLayer === 'terrain' && activeTool === 'brush' && selectedTileChar === '-') {
          drawPlatformJumpGuide(ctx, hover.x, 1, hover.y, cellPx, zoom, widthPx);
        }

        if (activeLayer === 'terrain' && symmetryX && !isAdv) {
          const mx = (gridCols - 1 - hover.x) * cellPx;
          ctx.strokeStyle = 'rgba(188, 140, 255, 0.8)';
          ctx.strokeRect(mx + 1, hy + 1, cellPx - 2, cellPx - 2);
        }
      }
    }

    // Marquee Rectangle Selection overlay (for moving / erasing / copying / filling groups!)
    if (boxSelection) {
      const bx0 = Math.max(0, Math.min(gridCols - 1, boxSelection.x0));
      const bx1 = Math.max(0, Math.min(gridCols - 1, boxSelection.x1));
      const by0 = Math.max(0, Math.min(gridRows - 1, boxSelection.y0));
      const by1 = Math.max(0, Math.min(gridRows - 1, boxSelection.y1));
      const sx = bx0 * cellPx;
      const sy = (by0 + ARENA_ROW_OFF) * cellPx;
      const sw = (bx1 - bx0 + 1) * cellPx;
      const sh = (by1 - by0 + 1) * cellPx;
      ctx.save();
      ctx.fillStyle = 'rgba(56, 189, 248, 0.14)';
      ctx.fillRect(sx, sy, sw, sh);
      // Subtle highlight on every stamp/element captured by this box selection
      for (const st of arena.bg_stamps ?? []) {
        const sdef = getStampOrElement(st.stamp, effectiveTheme);
        if (isStampInBox(st, sdef, { x0: bx0, y0: by0, x1: bx1, y1: by1 })) {
          ctx.strokeStyle = 'rgba(125, 211, 252, 0.65)';
          ctx.lineWidth = 1;
          ctx.strokeRect(
            st.x * cellPx + 0.5,
            (st.y + ARENA_ROW_OFF) * cellPx + 0.5,
            (sdef?.w ?? 1) * cellPx - 1,
            (sdef?.h ?? 1) * cellPx - 1
          );
        }
      }
      ctx.strokeStyle = '#38bdf8';
      ctx.lineWidth = 2;
      ctx.setLineDash([6, 3]);
      ctx.strokeRect(sx + 1, sy + 1, sw - 2, sh - 2);
      ctx.setLineDash([]);

      // If currently dragging to move the group, show bright gold destination preview + vector arrow
      if (boxMoveDelta && (boxMoveDelta.dx !== 0 || boxMoveDelta.dy !== 0)) {
        const cdx = Math.max(-bx0, Math.min(gridCols - 1 - bx1, boxMoveDelta.dx));
        const cdy = Math.max(-by0, Math.min(gridRows - 1 - by1, boxMoveDelta.dy));
        const dxPx = (bx0 + cdx) * cellPx;
        const dyPx = (by0 + cdy + ARENA_ROW_OFF) * cellPx;
        ctx.fillStyle = 'rgba(255, 216, 107, 0.22)';
        ctx.fillRect(dxPx, dyPx, sw, sh);
        ctx.strokeStyle = '#ffd86b';
        ctx.lineWidth = 2.5;
        ctx.setLineDash([5, 3]);
        ctx.strokeRect(dxPx + 1, dyPx + 1, sw - 2, sh - 2);
        ctx.setLineDash([]);
        // Arrow from source center to destination center
        ctx.strokeStyle = '#ffd86b';
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.moveTo(sx + sw / 2, sy + sh / 2);
        ctx.lineTo(dxPx + sw / 2, dyPx + sh / 2);
        ctx.stroke();

        const mvLbl = `Move (${cdx >= 0 ? '+' : ''}${cdx}, ${cdy >= 0 ? '+' : ''}${cdy})`;
        ctx.font = 'bold 11px ui-monospace, monospace';
        const mtw = ctx.measureText(mvLbl).width + 10;
        const mlx = Math.max(2, Math.min(widthPx - mtw - 2, dxPx + (sw - mtw) / 2));
        const mly = Math.max(2, dyPx - 20);
        ctx.fillStyle = 'rgba(13, 17, 23, 0.92)';
        ctx.fillRect(mlx, mly, mtw, 17);
        ctx.strokeStyle = '#ffd86b';
        ctx.lineWidth = 1;
        ctx.strokeRect(mlx, mly, mtw, 17);
        ctx.fillStyle = '#ffd86b';
        ctx.fillText(mvLbl, mlx + 5, mly + 12);
      } else {
        const bw = bx1 - bx0 + 1;
        const bh = by1 - by0 + 1;
        const lbl = `▭ ${bw}×${bh} · Drag to Move · Del Erase · Ctrl+C Copy`;
        ctx.font = 'bold 10px ui-monospace, monospace';
        const tw = ctx.measureText(lbl).width + 10;
        const lx = Math.max(2, Math.min(widthPx - tw - 2, sx));
        const ly = sy >= 22 ? sy - 20 : sy + 4;
        ctx.fillStyle = 'rgba(13, 17, 23, 0.9)';
        ctx.fillRect(lx, ly, tw, 17);
        ctx.strokeStyle = '#38bdf8';
        ctx.lineWidth = 1;
        ctx.strokeRect(lx, ly, tw, 17);
        ctx.fillStyle = '#7dd3fc';
        ctx.fillText(lbl, lx + 5, ly + 12);
      }
      ctx.restore();

      // Jump & Spring Height Guides for any springs or 1-way platforms in the selection (tracks live drag destination!)
      const gdx =
        boxMoveDelta && (boxMoveDelta.dx !== 0 || boxMoveDelta.dy !== 0)
          ? Math.max(-bx0, Math.min(gridCols - 1 - bx1, boxMoveDelta.dx))
          : 0;
      const gdy =
        boxMoveDelta && (boxMoveDelta.dx !== 0 || boxMoveDelta.dy !== 0)
          ? Math.max(-by0, Math.min(gridRows - 1 - by1, boxMoveDelta.dy))
          : 0;
      for (let r = by0; r <= by1; r++) {
        const rowStr = arena.rows[r] || '';
        let runStart = -1;
        for (let c = bx0; c <= bx1 + 1; c++) {
          const ch = c <= bx1 ? rowStr[c] || '.' : '.';
          if (ch === '-') {
            if (runStart < 0) runStart = c;
          } else {
            if (runStart >= 0) {
              drawPlatformJumpGuide(ctx, runStart + gdx, c - runStart, r + gdy, cellPx, zoom, widthPx);
              runStart = -1;
            }
            if (ch === 'S' || ch === '}' || ch === '{') {
              const nr = r + gdy;
              const nc = c + gdx;
              const sr0 = nr > 0 ? nr - 1 : 0;
              const sc0 = nc + 1 < gridCols ? nc : Math.max(0, nc - 1);
              if (ch === 'S') drawUpSpringGuide(ctx, sc0, sr0, cellPx, zoom, widthPx);
              else if (ch === '}') drawHorizSpringGuide(ctx, sc0, sr0, 1, cellPx, zoom, widthPx);
              else drawHorizSpringGuide(ctx, sc0, sr0, -1, cellPx, zoom, widthPx);
            }
          }
        }
      }
      for (const st of arena.bg_stamps ?? []) {
        const sdef = getStampOrElement(st.stamp, effectiveTheme);
        if (
          sdef &&
          (sdef.role === 'oneway' || sdef.role === 'bridge') &&
          isStampInBox(st, sdef, { x0: bx0, y0: by0, x1: bx1, y1: by1 })
        ) {
          drawPlatformJumpGuide(ctx, st.x + gdx, Math.max(1, sdef.w), st.y + gdy, cellPx, zoom, widthPx);
        }
      }
    }

    // Select-mode hover & moving-platform jump guides (instant reach preview when hovering a spring or 1-way platform)
    if (activeTool === 'select' && !boxSelection) {
      const activeHazIdx =
        draggingAdv?.category === 'hazard'
          ? draggingAdv.index
          : selectedAdvTarget?.category === 'hazard'
          ? selectedAdvTarget.index
          : -1;
      if (isAdv && activeHazIdx >= 0) {
        const hz = (arena.adv_hazards ?? [])[activeHazIdx];
        if (hz && (hz.kind === 4 || hz.kind === 5)) {
          drawPlatformJumpGuidePx(ctx, hz.x * zoom, 24 * zoom, hz.y * zoom, zoom, widthPx);
        }
      } else if (hover) {
        const hr = hover.y;
        const hc = hover.x;
        const ch = (arena.rows[hr] || '')[hc] || '.';
        let sprHit: { ch: string; r: number; c: number } | null = null;
        for (const [dr, dc] of [
          [0, 0],
          [1, 0],
          [0, -1],
          [1, -1],
        ]) {
          const rr = hr + dr;
          const cc = hc + dc;
          if (rr >= 0 && rr < gridRows && cc >= 0 && cc < gridCols) {
            const c2 = (arena.rows[rr] || '')[cc] || '.';
            if (c2 === 'S' || c2 === '}' || c2 === '{') {
              const r0 = rr > 0 ? rr - 1 : 0;
              const c0 = cc + 1 < gridCols ? cc : Math.max(0, cc - 1);
              if (hr >= r0 && hr <= r0 + 1 && hc >= c0 && hc <= c0 + 1) {
                sprHit = { ch: c2, r: r0, c: c0 };
                break;
              }
            }
          }
        }
        if (sprHit) {
          if (sprHit.ch === 'S') drawUpSpringGuide(ctx, sprHit.c, sprHit.r, cellPx, zoom, widthPx);
          else if (sprHit.ch === '}') drawHorizSpringGuide(ctx, sprHit.c, sprHit.r, 1, cellPx, zoom, widthPx);
          else drawHorizSpringGuide(ctx, sprHit.c, sprHit.r, -1, cellPx, zoom, widthPx);
        } else if (ch === '-') {
          const rowStr = arena.rows[hr] || '';
          let cL = hc;
          let cR = hc;
          while (cL > 0 && rowStr[cL - 1] === '-') cL--;
          while (cR + 1 < gridCols && rowStr[cR + 1] === '-') cR++;
          drawPlatformJumpGuide(ctx, cL, cR - cL + 1, hr, cellPx, zoom, widthPx);
        } else {
          for (const st of arena.bg_stamps ?? []) {
            const sdef = getStampOrElement(st.stamp, effectiveTheme);
            if (
              sdef &&
              (sdef.role === 'oneway' || sdef.role === 'bridge') &&
              hc >= st.x &&
              hc < st.x + Math.max(1, sdef.w) &&
              hr >= st.y &&
              hr < st.y + Math.max(1, sdef.h)
            ) {
              drawPlatformJumpGuide(ctx, st.x, Math.max(1, sdef.w), st.y, cellPx, zoom, widthPx);
              break;
            }
          }
        }
      }
    }

    // Ground Raise/Lower column selection overlay
    if (groundSelection) {
      const c0 = Math.max(0, Math.min(gridCols - 1, groundSelection.c0));
      const c1 = Math.max(0, Math.min(gridCols - 1, groundSelection.c1));
      const sx = c0 * cellPx;
      const sy = ARENA_ROW_OFF * cellPx;
      const sw = (c1 - c0 + 1) * cellPx;
      const sh = gridRows * cellPx;
      ctx.save();
      ctx.fillStyle = 'rgba(64, 216, 160, 0.16)';
      ctx.fillRect(sx, sy, sw, sh);
      ctx.strokeStyle = '#40d8a0';
      ctx.lineWidth = 2;
      ctx.setLineDash([5, 3]);
      ctx.strokeRect(sx + 1, sy + 1, sw - 2, sh - 2);
      ctx.setLineDash([]);
      const count = c1 - c0 + 1;
      const lbl = `⛰️ ${count} col${count === 1 ? '' : 's'} · ↑ Raise / ↓ Lower`;
      ctx.font = `bold ${Math.max(10, Math.min(13, Math.round(cellPx * 0.55)))}px ui-monospace, monospace`;
      const tw = ctx.measureText(lbl).width + 10;
      const lx = Math.max(2, Math.min(widthPx - tw - 2, sx + (sw - tw) / 2));
      const ly = Math.max(2, sy + 4);
      ctx.fillStyle = 'rgba(13, 17, 23, 0.88)';
      ctx.fillRect(lx, ly, tw, 18);
      ctx.strokeStyle = '#40d8a0';
      ctx.lineWidth = 1;
      ctx.strokeRect(lx, ly, tw, 18);
      ctx.fillStyle = '#58f898';
      ctx.fillText(lbl, lx + 5, ly + 13);
      ctx.restore();
    }
  }, [
    arena,
    editorMode,
    gridCols,
    gridRows,
    isAdv,
    images,
    romView,
    romPreviewImg,
    skyRgb,
    zoom,
    showGrid,
    showAttrGrid,
    showCollision,
    showEntities,
    showBg,
    parallaxFrame,
    clashes,
    hover,
    rectStart,
    activeLayer,
    activeTool,
    selectedTileChar,
    selectedStampId,
    selectedStampPal,
    selectedSlot,
    selectedAdvEntity,
    selectedAdvTarget,
    draggingAdv,
    draggingChk,
    hoverSelect,
    slopeGrid,
    groundSelection,
    boxSelection,
    boxMoveDelta,
    symmetryX,
    cellPx,
    widthPx,
    heightPx,
  ]);

  // Reset patrol preview clock only when selecting a different entity (not while tweaking bounds/sliders!)
  useEffect(() => {
    animStartRef.current = performance.now();
  }, [selectedAdvTarget?.category, selectedAdvTarget?.index]);

  // Real-time animated patrol pattern overlay canvas (60fps only when an entity is selected or hovered in Select mode)
  useEffect(() => {
    const overlay = overlayCanvasRef.current;
    if (!overlay) return;
    const ctx = overlay.getContext('2d');
    if (!ctx) return;

    const previewAdvTarget: { category: AdvEntityCategory; index: number } | null =
      isAdv && showEntities
        ? selectedAdvTarget ?? (activeTool === 'select' && hoverSelect?.kind === 'adv' ? { category: hoverSelect.category, index: hoverSelect.index } : null)
        : null;

    const previewMpHazardIdx: number | null =
      !isAdv && showEntities && (editorMode === 'multiplayer' || editorMode === 'trials')
        ? activeTool === 'select' && hoverSelect?.kind === 'mp' && hoverSelect.category === 'hazards'
          ? hoverSelect.index
          : activeLayer === 'hazards' && arena.hazards[selectedSlot]
          ? selectedSlot
          : null
        : null;

    const needsAnim =
      (previewAdvTarget && (previewAdvTarget.category === 'enemy' || previewAdvTarget.category === 'hazard')) ||
      previewMpHazardIdx !== null;

    if (!needsAnim) {
      ctx.clearRect(0, 0, widthPx, heightPx);
      return;
    }

    let rafId = 0;

    const drawChevron = (cx: number, cy: number, angleRad: number, size: number, color: string) => {
      ctx.save();
      ctx.translate(cx, cy);
      ctx.rotate(angleRad);
      ctx.beginPath();
      ctx.moveTo(size, 0);
      ctx.lineTo(-size * 0.65, -size * 0.65);
      ctx.lineTo(-size * 0.25, 0);
      ctx.lineTo(-size * 0.65, size * 0.65);
      ctx.closePath();
      ctx.fillStyle = color;
      ctx.fill();
      ctx.restore();
    };

    const drawHandle = (hx: number, hy: number, label: string, active: boolean, isHovered: boolean) => {
      const r = active || isHovered ? 7 : 5.5;
      ctx.save();
      ctx.beginPath();
      ctx.arc(hx, hy, r + 2, 0, Math.PI * 2);
      ctx.fillStyle = 'rgba(10, 14, 22, 0.8)';
      ctx.fill();
      ctx.beginPath();
      ctx.arc(hx, hy, r, 0, Math.PI * 2);
      ctx.fillStyle = active ? '#ffd86b' : isHovered ? '#79c0ff' : '#38bdf8';
      ctx.fill();
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 1.8;
      ctx.stroke();

      ctx.font = 'bold 9px ui-monospace, monospace';
      const tw = Math.ceil(ctx.measureText(label).width) + 6;
      const bx = Math.max(2, Math.min(widthPx - tw - 2, Math.round(hx - tw / 2)));
      const by = Math.max(2, Math.round(hy + r + 4));
      ctx.fillStyle = 'rgba(13, 17, 23, 0.9)';
      ctx.fillRect(bx, by, tw, 12);
      ctx.strokeStyle = active ? '#ffd86b' : '#38bdf8';
      ctx.lineWidth = 1;
      ctx.strokeRect(bx, by, tw, 12);
      ctx.fillStyle = '#ffffff';
      ctx.fillText(label, bx + 3, by + 9);
      ctx.restore();
    };

    const drawMiniBadge = (text: string, cx: number, cy: number, bg: string) => {
      ctx.save();
      ctx.font = 'bold 9px ui-monospace, monospace';
      const tw = Math.ceil(ctx.measureText(text).width) + 8;
      const bx = Math.max(2, Math.min(widthPx - tw - 2, Math.round(cx - tw / 2)));
      const by = Math.max(2, Math.round(cy - 13));
      ctx.fillStyle = bg;
      ctx.fillRect(bx, by, tw, 12);
      ctx.fillStyle = '#ffffff';
      ctx.fillText(text, bx + 4, by + 9);
      ctx.restore();
    };

    const renderFrame = (now: number) => {
      const elapsedSec = (now - animStartRef.current) / 1000;
      ctx.clearRect(0, 0, widthPx, heightPx);

      if (previewAdvTarget?.category === 'enemy') {
        const en = (arena.adv_enemies ?? [])[previewAdvTarget.index];
        if (en) {
          const isSelected = selectedAdvTarget?.category === 'enemy' && selectedAdvTarget.index === previewAdvTarget.index;
          const color = ADV_ENEMY_COLOR[en.kind] ?? '#f85149';
          const vertBat = isVerticalBat(en);
          const hasRange = enemyHasPatrolBounds(en);
          const halfBox = cellPx * 0.6;
          const slimeProfile = en.kind === 1 ? buildSlimeYProfile(en, slopeGrid) : null;
          const sample = sampleEnemyPatrol(en, elapsedSec, slimeProfile);

          // 1. Draw full patrol trajectory track
          ctx.save();
          if (en.kind === 3) {
            // Skeleton Archer: pulsing aim reticle + directional fire preview
            const cx = en.x * zoom + halfBox;
            const cy = en.y * zoom + halfBox;
            const pulseR = (10 + (sample.pulse ?? 0) * 18) * zoom;
            ctx.strokeStyle = sample.firing ? 'rgba(255, 200, 64, 0.95)' : 'rgba(255, 152, 0, 0.55)';
            ctx.lineWidth = sample.firing ? 2.5 : 1.5;
            ctx.setLineDash([4, 3]);
            ctx.beginPath();
            ctx.arc(cx, cy, 20 * zoom, 0, Math.PI * 2);
            ctx.stroke();
            ctx.setLineDash([]);
            ctx.strokeStyle = 'rgba(255, 210, 90, 0.45)';
            ctx.beginPath();
            ctx.arc(cx, cy, pulseR, 0, Math.PI * 2);
            ctx.stroke();
            // Animated arrow flying left/right in aimed cone
            const boltDist = ((elapsedSec * 110) % 72) * zoom;
            const dir = en.vx > 0 ? 1 : -1;
            const ax = cx + dir * boltDist;
            ctx.strokeStyle = '#ffd86b';
            ctx.lineWidth = 2;
            ctx.beginPath();
            ctx.moveTo(cx, cy);
            ctx.lineTo(cx + dir * 72 * zoom, cy);
            ctx.stroke();
            drawChevron(ax, cy, dir > 0 ? 0 : Math.PI, 6, '#ffffff');
            if (sample.stateLabel) {
              drawMiniBadge(sample.stateLabel, cx, cy - halfBox - 12, sample.firing ? '#d97706' : 'rgba(20,26,36,0.9)');
            }
          } else if (hasRange) {
            const lo = Math.min(en.minx, en.maxx);
            const hi = Math.max(en.minx, en.maxx);

            if (vertBat) {
              const cx = en.x * zoom + halfBox;
              const y0 = lo * zoom + halfBox;
              const y1 = hi * zoom + halfBox;
              // Glow rail
              ctx.strokeStyle = 'rgba(56, 189, 248, 0.35)';
              ctx.lineWidth = 6;
              ctx.beginPath();
              ctx.moveTo(cx, y0);
              ctx.lineTo(cx, y1);
              ctx.stroke();
              // Crisp dashed rail
              ctx.strokeStyle = '#38bdf8';
              ctx.lineWidth = 2;
              ctx.setLineDash([5, 4]);
              ctx.beginPath();
              ctx.moveTo(cx, y0);
              ctx.lineTo(cx, y1);
              ctx.stroke();
              ctx.setLineDash([]);
              // Directional chevrons along rail
              const stepPx = Math.max(24, 24 * zoom);
              for (let py = y0 + stepPx * 0.5; py < y1 - 8; py += stepPx) {
                drawChevron(cx, py, sample.dir >= 0 ? Math.PI / 2 : -Math.PI / 2, 4.5, 'rgba(125, 211, 252, 0.9)');
              }
              if (isSelected) {
                const hovMin = hoverSelect?.kind === 'patrol' && hoverSelect.end === 'min';
                const hovMax = hoverSelect?.kind === 'patrol' && hoverSelect.end === 'max';
                drawHandle(cx, y0, `MIN Y ${lo}`, draggingPatrol?.end === 'min', hovMin);
                drawHandle(cx, y1, `MAX Y ${hi}`, draggingPatrol?.end === 'max', hovMax);
              }
            } else {
              const x0 = lo * zoom + halfBox;
              const x1 = hi * zoom + halfBox;
              const cy = en.y * zoom + halfBox;
              const yAtWorldX = (wx: number) => lookupProfileY(slimeProfile, wx, en.y) * zoom + halfBox;
              const cy0 = yAtWorldX(lo);
              const cy1 = yAtWorldX(hi);

              // Draw horizontal wave/slope/straight path
              ctx.strokeStyle = 'rgba(56, 189, 248, 0.32)';
              ctx.lineWidth = 6;
              ctx.beginPath();
              if (en.kind === 2 || en.kind === 5) {
                // Flying Bat or Ko-Raijin: draw exact wave envelope
                const amp = (en.kind === 2 ? 8 : 10) * zoom;
                const steps = Math.max(16, Math.round((hi - lo) / 3));
                for (let s = 0; s <= steps; s++) {
                  const frac = s / steps;
                  const px = x0 + (x1 - x0) * frac;
                  const tWave = ((hi - lo) * frac) / (en.kind === 2 ? 60 : 52);
                  const dy = en.kind === 2 ? batBobOffset(tWave) * zoom : Math.sin(tWave * 3.8) * amp;
                  if (s === 0) ctx.moveTo(px, cy + dy);
                  else ctx.lineTo(px, cy + dy);
                }
              } else if (slimeProfile) {
                const steps = Math.max(16, Math.round((hi - lo) / 2));
                for (let s = 0; s <= steps; s++) {
                  const wx = lo + ((hi - lo) * s) / steps;
                  const px = wx * zoom + halfBox;
                  const py = yAtWorldX(wx);
                  if (s === 0) ctx.moveTo(px, py);
                  else ctx.lineTo(px, py);
                }
              } else {
                ctx.moveTo(x0, cy);
                ctx.lineTo(x1, cy);
              }
              ctx.stroke();

              // Centerline rail (follows slope when Wanyudo climbs/descends)
              ctx.strokeStyle = '#38bdf8';
              ctx.lineWidth = 2;
              ctx.setLineDash([5, 4]);
              ctx.beginPath();
              if (slimeProfile) {
                const steps = Math.max(16, Math.round((hi - lo) / 2));
                for (let s = 0; s <= steps; s++) {
                  const wx = lo + ((hi - lo) * s) / steps;
                  const px = wx * zoom + halfBox;
                  const py = yAtWorldX(wx);
                  if (s === 0) ctx.moveTo(px, py);
                  else ctx.lineTo(px, py);
                }
              } else {
                ctx.moveTo(x0, cy);
                ctx.lineTo(x1, cy);
              }
              ctx.stroke();
              ctx.setLineDash([]);

              // Vertical end caps
              ctx.strokeStyle = '#7dd3fc';
              ctx.lineWidth = 2;
              ctx.beginPath();
              ctx.moveTo(x0, cy0 - 10);
              ctx.lineTo(x0, cy0 + 10);
              ctx.moveTo(x1, cy1 - 10);
              ctx.lineTo(x1, cy1 + 10);
              ctx.stroke();

              // Directional chevrons showing current travel direction (aligned to slope tangent!)
              const stepPx = Math.max(24, 24 * zoom);
              const travelDir = (sample.dir || (en.vx > 0 ? 1 : -1)) > 0 ? 1 : -1;
              for (let px = x0 + stepPx * 0.5; px < x1 - 8; px += stepPx) {
                const wx = (px - halfBox) / zoom;
                const py = yAtWorldX(wx);
                let chevAngle = travelDir > 0 ? 0 : Math.PI;
                if (slimeProfile) {
                  const dySlope = yAtWorldX(wx + travelDir * 2) - yAtWorldX(wx - travelDir * 2);
                  chevAngle = Math.atan2(dySlope, travelDir * 4 * zoom);
                }
                drawChevron(px, py, chevAngle, 4.5, 'rgba(186, 230, 253, 0.92)');
              }

              // Draggable endpoint handles when selected
              if (isSelected) {
                const hovMin = hoverSelect?.kind === 'patrol' && hoverSelect.end === 'min';
                const hovMax = hoverSelect?.kind === 'patrol' && hoverSelect.end === 'max';
                drawHandle(x0, cy0, `MIN ${lo}`, draggingPatrol?.end === 'min', hovMin);
                drawHandle(x1, cy1, `MAX ${hi}`, draggingPatrol?.end === 'max', hovMax);
              }
            }
          }

          // 2. Ko-Raijin 8-way lightning rays when firing
          if (en.kind === 5) {
            const gx = sample.x * zoom + halfBox;
            const gy = sample.y * zoom + halfBox;
            const rayLen = (sample.firing ? 24 : 12) * zoom;
            ctx.strokeStyle = sample.firing ? 'rgba(250, 204, 21, 0.9)' : 'rgba(250, 204, 21, 0.35)';
            ctx.lineWidth = sample.firing ? 2 : 1;
            for (let a = 0; a < 8; a++) {
              const ang = (a * Math.PI) / 4;
              ctx.beginPath();
              ctx.moveTo(gx, gy);
              ctx.lineTo(gx + Math.cos(ang) * rayLen, gy + Math.sin(ang) * rayLen);
              ctx.stroke();
            }
          }

          // 3. Animated patrol ghost + fading trail (for all moving enemies)
          if (en.kind !== 3 && (hasRange || en.kind === 2 || en.kind === 5)) {
            // Trailing ghost dots (3 prior snapshots)
            for (let k = 3; k >= 1; k--) {
              const prev = sampleEnemyPatrol(en, Math.max(0, elapsedSec - k * 0.065), slimeProfile);
              ctx.fillStyle = color;
              ctx.globalAlpha = 0.14 * (4 - k);
              ctx.fillRect(prev.x * zoom, prev.y * zoom, cellPx * 1.2, cellPx * 1.2);
            }
            ctx.globalAlpha = 1;

            const gx = sample.x * zoom;
            const gy = sample.y * zoom;
            // Bright animated ghost box
            ctx.fillStyle = color;
            ctx.globalAlpha = sample.guarding ? 0.45 : 0.78;
            ctx.fillRect(gx, gy, cellPx * 1.2, cellPx * 1.2);
            ctx.globalAlpha = 1;
            ctx.strokeStyle = sample.guarding ? '#ffd86b' : '#ffffff';
            ctx.lineWidth = 2;
            ctx.strokeRect(gx - 0.5, gy - 0.5, cellPx * 1.2 + 1, cellPx * 1.2 + 1);

            // Shield brace bar on front of Shield Skeleton while guarding
            if (en.kind === 6 && sample.guarding) {
              const sx = sample.dir >= 0 ? gx + cellPx * 1.2 + 2 : gx - 5;
              ctx.fillStyle = '#38bdf8';
              ctx.fillRect(sx, gy, 3, cellPx * 1.2);
            }

            // Direction arrow inside animated ghost
            const ang = sample.vertical
              ? sample.dir >= 0
                ? Math.PI / 2
                : -Math.PI / 2
              : sample.dir >= 0
              ? 0
              : Math.PI;
            if (sample.dir !== 0) {
              drawChevron(gx + halfBox, gy + halfBox, ang, Math.max(4, cellPx * 0.28), '#ffffff');
            }

            if (sample.stateLabel) {
              drawMiniBadge(
                sample.stateLabel,
                gx + halfBox,
                gy - 3,
                sample.guarding ? '#0369a1' : sample.firing ? '#b45309' : 'rgba(13, 17, 23, 0.88)'
              );
            }
          }
          ctx.restore();
        }
      } else if (previewAdvTarget?.category === 'hazard') {
        const hz = (arena.adv_hazards ?? [])[previewAdvTarget.index];
        if (hz) {
          const isSelected = selectedAdvTarget?.category === 'hazard' && selectedAdvTarget.index === previewAdvTarget.index;
          const sample = sampleHazardPatrol(hz, elapsedSec);
          ctx.save();
          if (hz.kind === 2) {
            // Firebar: glowing orbit circle + 4 spinning flame orbs
            const cx = hz.minx * zoom;
            const cy = hz.y * zoom;
            const rMax = 24 * zoom;
            ctx.strokeStyle = 'rgba(255, 160, 48, 0.55)';
            ctx.lineWidth = 2;
            ctx.setLineDash([4, 3]);
            ctx.beginPath();
            ctx.arc(cx, cy, rMax, 0, Math.PI * 2);
            ctx.stroke();
            ctx.setLineDash([]);
            const ang = sample.angle ?? 0;
            ctx.strokeStyle = 'rgba(255, 190, 80, 0.75)';
            ctx.lineWidth = Math.max(2, zoom * 1.2);
            ctx.beginPath();
            ctx.moveTo(cx, cy);
            ctx.lineTo(cx + Math.cos(ang) * rMax, cy + Math.sin(ang) * rMax);
            ctx.stroke();
            for (let k = 0; k < 4; k++) {
              const rk = k * 8 * zoom;
              const ox = cx + Math.cos(ang) * rk;
              const oy = cy + Math.sin(ang) * rk;
              ctx.beginPath();
              ctx.arc(ox, oy, Math.max(3, 3.2 * zoom), 0, Math.PI * 2);
              ctx.fillStyle = k === 0 ? '#ffffff' : k === 3 ? '#ff5722' : '#ffab00';
              ctx.fill();
              ctx.strokeStyle = '#ffffff';
              ctx.lineWidth = 1;
              ctx.stroke();
            }
            if (sample.stateLabel) {
              drawMiniBadge(`SPIN ${sample.stateLabel}`, cx, cy - rMax - 6, '#c2410c');
            }
          } else if (hz.kind === 6) {
            // Geyser: live animated eruption cycle
            const hx = hz.x * zoom;
            const hy = hz.y * zoom;
            const maxHt = Math.max(3, Math.min(6, hz.minx || 5)) * 8 * zoom;
            const curHt = (sample.plumePx ?? 0) * zoom;
            const isHell = (arena.theme ?? '').includes('hell');
            const isPara = (arena.theme ?? '').includes('paradise') || (arena.theme ?? '').includes('sky');
            // Max reach outline
            ctx.strokeStyle = '#38bdf8';
            ctx.lineWidth = 1.5;
            ctx.setLineDash([4, 3]);
            ctx.strokeRect(hx, hy - maxHt, 16 * zoom, maxHt);
            ctx.setLineDash([]);
            if (curHt > 1) {
              ctx.fillStyle = isPara
                ? 'rgba(255, 232, 110, 0.85)'
                : isHell
                ? 'rgba(255, 92, 32, 0.82)'
                : 'rgba(56, 189, 248, 0.82)';
              ctx.fillRect(hx + 2 * zoom, hy - curHt, 12 * zoom, curHt);
              ctx.fillStyle = '#ffffff';
              ctx.fillRect(hx, hy - curHt, 16 * zoom, Math.min(curHt, 6 * zoom));
            }
            if (sample.stateLabel) {
              drawMiniBadge(sample.stateLabel, hx + 8 * zoom, hy - maxHt - 6, sample.firing ? '#0284c7' : 'rgba(13,17,23,0.88)');
            }
          } else if ((hz.kind === 4 || hz.kind === 5) && hz.maxx > hz.minx) {
            // Moving Platform / Elevator (H-Plat or V-Plat): track rail + draggable handles + animated 24x8 platform ghost
            const isVert = hz.kind === 5;
            const lo = Math.min(hz.minx, hz.maxx);
            const hi = Math.max(hz.minx, hz.maxx);
            const pw = 24 * zoom;
            const ph = 8 * zoom;
            const x0 = isVert ? (hz.x + 12) * zoom : lo * zoom;
            const y0 = isVert ? lo * zoom : (hz.y + 4) * zoom;
            const x1 = isVert ? (hz.x + 12) * zoom : hi * zoom;
            const y1 = isVert ? hi * zoom : (hz.y + 4) * zoom;
            ctx.strokeStyle = isVert ? 'rgba(34, 197, 94, 0.35)' : 'rgba(20, 184, 166, 0.35)';
            ctx.lineWidth = 6;
            ctx.beginPath();
            ctx.moveTo(x0, y0);
            ctx.lineTo(x1, y1);
            ctx.stroke();
            ctx.strokeStyle = isVert ? '#22c55e' : '#14b8a6';
            ctx.lineWidth = 2;
            ctx.setLineDash([5, 4]);
            ctx.beginPath();
            ctx.moveTo(x0, y0);
            ctx.lineTo(x1, y1);
            ctx.stroke();
            ctx.setLineDash([]);
            const px = sample.x * zoom;
            const py = sample.y * zoom;
            ctx.fillStyle = isVert ? 'rgba(34, 197, 94, 0.92)' : 'rgba(20, 184, 166, 0.92)';
            ctx.fillRect(px, py, pw, ph);
            ctx.strokeStyle = '#ffffff';
            ctx.lineWidth = 2;
            ctx.strokeRect(px, py, pw, ph);
            if (sample.stateLabel) {
              drawMiniBadge(sample.stateLabel, px + pw * 0.5, py - 8, isVert ? '#15803d' : '#0f766e');
            }
            if (isSelected) {
              const hovMin = hoverSelect?.kind === 'patrol' && hoverSelect.end === 'min';
              const hovMax = hoverSelect?.kind === 'patrol' && hoverSelect.end === 'max';
              drawHandle(x0, y0, `${isVert ? 'MINY' : 'MIN'} ${lo}`, draggingPatrol?.end === 'min', hovMin);
              drawHandle(x1, y1, `${isVert ? 'MAXY' : 'MAX'} ${hi}`, draggingPatrol?.end === 'max', hovMax);
            }
          } else if (hz.maxx > hz.minx) {
            // Moving Saw (Horizontal or Vertical): rail + draggable handles + animated saw ghost (2-way or 1-way loop!)
            const isVert = hz.kind === 3;
            const isOneWay = (hz.tmr ?? 0) >= 1;
            const lo = Math.min(hz.minx, hz.maxx);
            const hi = Math.max(hz.minx, hz.maxx);
            const x0 = (isVert ? hz.x : lo) * zoom;
            const y0 = (isVert ? lo : hz.y) * zoom;
            const x1 = (isVert ? hz.x : hi) * zoom;
            const y1 = (isVert ? hi : hz.y) * zoom;
            ctx.strokeStyle = isOneWay ? 'rgba(244, 63, 94, 0.35)' : 'rgba(255, 145, 0, 0.35)';
            ctx.lineWidth = 6;
            ctx.beginPath();
            ctx.moveTo(x0, y0);
            ctx.lineTo(x1, y1);
            ctx.stroke();
            ctx.strokeStyle = isOneWay ? '#f43f5e' : '#fb923c';
            ctx.lineWidth = 2;
            ctx.setLineDash([5, 4]);
            ctx.beginPath();
            ctx.moveTo(x0, y0);
            ctx.lineTo(x1, y1);
            ctx.stroke();
            ctx.setLineDash([]);
            // Animated saw blade (or subtle dashed respawn marker while hidden during 1-way delay)
            const sx = sample.x * zoom;
            const sy = sample.y * zoom;
            if (sample.hidden) {
              ctx.beginPath();
              ctx.arc(sx, sy, Math.max(5, 5.5 * zoom), 0, Math.PI * 2);
              ctx.setLineDash([2, 2]);
              ctx.strokeStyle = 'rgba(255, 255, 255, 0.65)';
              ctx.lineWidth = 1.5;
              ctx.stroke();
              ctx.setLineDash([]);
            } else {
              ctx.beginPath();
              ctx.arc(sx, sy, Math.max(5, 5.5 * zoom), 0, Math.PI * 2);
              ctx.fillStyle = isOneWay ? '#f43f5e' : '#ff6d00';
              ctx.fill();
              ctx.strokeStyle = '#ffffff';
              ctx.lineWidth = 2;
              ctx.stroke();
            }
            if (sample.stateLabel) {
              drawMiniBadge(
                sample.stateLabel,
                sx,
                sy - Math.max(10, 8 * zoom),
                sample.hidden ? 'rgba(13, 17, 23, 0.88)' : isOneWay ? '#be123c' : '#c2410c'
              );
            }
            if (isSelected) {
              const hovMin = hoverSelect?.kind === 'patrol' && hoverSelect.end === 'min';
              const hovMax = hoverSelect?.kind === 'patrol' && hoverSelect.end === 'max';
              drawHandle(x0, y0, `${isVert ? 'MINY' : 'MIN'} ${lo}`, draggingPatrol?.end === 'min', hovMin);
              drawHandle(x1, y1, `${isVert ? 'MAXY' : 'MAX'} ${hi}`, draggingPatrol?.end === 'max', hovMax);
            }
          }
          ctx.restore();
        }
      } else if (previewMpHazardIdx !== null) {
        const h = arena.hazards[previewMpHazardIdx];
        if (h) {
          const sample = sampleMpHazardPatrol(h, elapsedSec);
          const gx = sample.x * zoom + cellPx / 2;
          const gy = (sample.y + ARENA_ROW_OFF * 8) * zoom + cellPx / 2;
          ctx.save();
          ctx.beginPath();
          ctx.arc(gx, gy, Math.max(5, cellPx * 0.45), 0, Math.PI * 2);
          ctx.fillStyle = 'rgba(240, 184, 64, 0.85)';
          ctx.fill();
          ctx.strokeStyle = '#ffffff';
          ctx.lineWidth = 2;
          ctx.stroke();
          ctx.restore();
        }
      }

      rafId = requestAnimationFrame(renderFrame);
    };

    rafId = requestAnimationFrame(renderFrame);
    return () => cancelAnimationFrame(rafId);
  }, [
    arena,
    editorMode,
    isAdv,
    showEntities,
    selectedAdvTarget,
    activeTool,
    activeLayer,
    selectedSlot,
    hoverSelect,
    draggingPatrol,
    slopeGrid,
    zoom,
    cellPx,
    widthPx,
    heightPx,
  ]);

  const toNesPx = (e: React.MouseEvent<HTMLCanvasElement>): { x: number; y: number } | null => {
    const canvas = canvasRef.current;
    if (!canvas) return null;
    const rect = canvas.getBoundingClientRect();
    const px = ((e.clientX - rect.left) / rect.width) * (gridCols * 8);
    const py = ((e.clientY - rect.top) / rect.height) * (totalNesRows * 8);
    if (px < 0 || px >= gridCols * 8 || py < 0 || py >= totalNesRows * 8) return null;
    return { x: px, y: py };
  };

  const toArenaCell = (e: React.MouseEvent<HTMLCanvasElement>): { x: number; y: number } | null => {
    const canvas = canvasRef.current;
    if (!canvas) return null;
    const rect = canvas.getBoundingClientRect();
    const px = ((e.clientX - rect.left) / rect.width) * widthPx;
    const py = ((e.clientY - rect.top) / rect.height) * heightPx;
    const col = Math.floor(px / cellPx);
    const sr = Math.floor(py / cellPx);
    const ar = sr - ARENA_ROW_OFF;
    if (col < 0 || col >= gridCols || ar < 0 || ar >= gridRows) return null;
    return { x: col, y: ar };
  };

  const applyAtCell = (x: number, y: number, ch: string) => {
    if (ch === '.') {
      onEraseCell(x, y, activeLayer);
      if (symmetryX && !isAdv) {
        const mx = gridCols - 1 - x;
        if (mx !== x) onEraseCell(mx, y, activeLayer);
      }
      return;
    }
    onPaintCell(x, y, ch);
    if (symmetryX && !isAdv) {
      const mx = gridCols - 1 - x;
      if (mx !== x) onPaintCell(mx, y, mirrorChar(ch));
    }
  };

  const hitTestPatrolHandle = (
    nesX: number,
    nesY: number
  ): { category: 'enemy' | 'hazard'; index: number; end: 'min' | 'max'; vertical: boolean } | null => {
    if (!isAdv || !showEntities || !selectedAdvTarget) return null;
    const hitR = Math.max(6, 9 / zoom);
    if (selectedAdvTarget.category === 'enemy') {
      const en = (arena.adv_enemies ?? [])[selectedAdvTarget.index];
      if (!en || !enemyHasPatrolBounds(en)) return null;
      const vert = isVerticalBat(en);
      const half = 4.8;
      const lo = Math.min(en.minx, en.maxx);
      const hi = Math.max(en.minx, en.maxx);
      const prof = !vert && en.kind === 1 ? buildSlimeYProfile(en, slopeGrid) : null;
      const minY = lookupProfileY(prof, lo, en.y);
      const maxY = lookupProfileY(prof, hi, en.y);
      const minPt = vert ? { x: en.x + half, y: lo + half } : { x: lo + half, y: minY + half };
      const maxPt = vert ? { x: en.x + half, y: hi + half } : { x: hi + half, y: maxY + half };
      if (Math.hypot(nesX - minPt.x, nesY - minPt.y) <= hitR) {
        return { category: 'enemy', index: selectedAdvTarget.index, end: 'min', vertical: vert };
      }
      if (Math.hypot(nesX - maxPt.x, nesY - maxPt.y) <= hitR) {
        return { category: 'enemy', index: selectedAdvTarget.index, end: 'max', vertical: vert };
      }
    } else if (selectedAdvTarget.category === 'hazard') {
      const hz = (arena.adv_hazards ?? [])[selectedAdvTarget.index];
      if (!hz || hz.kind === 2 || hz.kind === 6 || hz.maxx <= hz.minx) return null;
      const isVert = hz.kind === 3 || hz.kind === 5;
      const lo = Math.min(hz.minx, hz.maxx);
      const hi = Math.max(hz.minx, hz.maxx);
      const minPt =
        hz.kind === 5
          ? { x: hz.x + 12, y: lo }
          : hz.kind === 4
          ? { x: lo, y: hz.y + 4 }
          : isVert
          ? { x: hz.x, y: lo }
          : { x: lo, y: hz.y };
      const maxPt =
        hz.kind === 5
          ? { x: hz.x + 12, y: hi }
          : hz.kind === 4
          ? { x: hi, y: hz.y + 4 }
          : isVert
          ? { x: hz.x, y: hi }
          : { x: hi, y: hz.y };
      if (Math.hypot(nesX - minPt.x, nesY - minPt.y) <= hitR) {
        return { category: 'hazard', index: selectedAdvTarget.index, end: 'min', vertical: isVert };
      }
      if (Math.hypot(nesX - maxPt.x, nesY - maxPt.y) <= hitR) {
        return { category: 'hazard', index: selectedAdvTarget.index, end: 'max', vertical: isVert };
      }
    }
    return null;
  };

  const hitTestAdvEntity = (
    nesX: number,
    nesY: number
  ): { category: AdvEntityCategory; index: number } | null => {
    const pickups = arena.adv_pickups ?? [];
    for (let i = pickups.length - 1; i >= 0; i--) {
      const pu = pickups[i];
      if (nesX >= pu.x - 3 && nesX <= pu.x + 11 && nesY >= pu.y - 6 && nesY <= pu.y + 11) {
        return { category: 'pickup', index: i };
      }
    }
    const hazards = arena.adv_hazards ?? [];
    for (let i = hazards.length - 1; i >= 0; i--) {
      const hz = hazards[i];
      if (hz.kind === 6) {
        const ht = Math.max(3, Math.min(6, hz.minx || 5)) * 8;
        if (nesX >= hz.x - 2 && nesX <= hz.x + 18 && nesY >= hz.y - ht - 2 && nesY <= hz.y + 8) {
          return { category: 'hazard', index: i };
        }
        continue;
      }
      if (hz.kind === 4 || hz.kind === 5) {
        if (nesX >= hz.x - 2 && nesX <= hz.x + 26 && nesY >= hz.y - 4 && nesY <= hz.y + 12) {
          return { category: 'hazard', index: i };
        }
        continue;
      }
      const hx = hz.kind === 2 ? hz.minx : hz.x;
      if (Math.abs(nesX - hx) <= 9 && Math.abs(nesY - hz.y) <= 9) {
        return { category: 'hazard', index: i };
      }
    }
    const enemies = arena.adv_enemies ?? [];
    for (let i = enemies.length - 1; i >= 0; i--) {
      const en = enemies[i];
      const sz = en.kind === 7 ? 32 : 13;
      if (nesX >= en.x - 3 && nesX <= en.x + sz && nesY >= en.y - 6 && nesY <= en.y + sz) {
        return { category: 'enemy', index: i };
      }
    }
    return null;
  };

  const hitTestCheckpoint = (nesX: number, nesY: number): 0 | 1 | null => {
    if (!isAdv || !showEntities) return null;
    for (const slot of [1, 0] as const) {
      const pt = slot === 0 ? arena.checkpoint : arena.checkpoint2;
      if (!pt || pt[0] <= 0) continue;
      if (nesX >= pt[0] - 10 && nesX <= pt[0] + 22 && nesY >= pt[1] - 20 && nesY <= pt[1] + 18) {
        return slot;
      }
    }
    return null;
  };

  const hitTestMpEntity = (
    nesX: number,
    nesY: number
  ): { category: 'spawns' | 'powerups' | 'hazards'; index: number } | null => {
    if (isAdv || !showEntities) return null;
    if (editorMode === 'multiplayer' || editorMode === 'trials') {
      const hazards = arena.hazards ?? [];
      for (let i = hazards.length - 1; i >= 0; i--) {
        const h = hazards[i];
        const hx = h.x;
        const hy = h.y + ARENA_ROW_OFF * 8;
        if (nesX >= hx - 3 && nesX <= hx + 11 && nesY >= hy - 6 && nesY <= hy + 11) {
          return { category: 'hazards', index: i };
        }
      }
    }
    if (editorMode === 'multiplayer') {
      const powerups = arena.powerups ?? [];
      for (let i = powerups.length - 1; i >= 0; i--) {
        const p = powerups[i];
        const px = p.x * 8;
        const py = (p.y + ARENA_ROW_OFF) * 8;
        if (nesX >= px - 2 && nesX <= px + 10 && nesY >= py - 4 && nesY <= py + 10) {
          return { category: 'powerups', index: i };
        }
      }
    }
    const visibleSpawns = editorMode === 'multiplayer' ? (arena.spawns ?? []) : (arena.spawns ?? []).slice(0, 1);
    for (let i = visibleSpawns.length - 1; i >= 0; i--) {
      const sp = visibleSpawns[i];
      const sx = sp.x * 8;
      const sy = (sp.y + ARENA_ROW_OFF) * 8;
      if (nesX >= sx - 2 && nesX <= sx + 18 && nesY >= sy - 4 && nesY <= sy + 18) {
        return { category: 'spawns', index: i };
      }
    }
    return null;
  };

  const handleMouseDown = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const nesPx = toNesPx(e);

    // Patrol bound handles can be grabbed directly in Select mode OR when on adv_entities layer
    if (
      e.button === 0 &&
      nesPx &&
      showEntities &&
      isAdv &&
      (activeTool === 'select' || activeLayer === 'adv_entities')
    ) {
      const ph = hitTestPatrolHandle(nesPx.x, nesPx.y);
      if (ph) {
        onBeginStroke();
        setDraggingPatrol(ph);
        setDragging(true);
        return;
      }
    }

    // Dedicated Select Tool: click entities to select & inspect, or drag marquee box to move/erase/copy groups
    if (activeTool === 'select') {
      if (e.button !== 0) return;
      const cellSel = toArenaCell(e);
      // 1. If clicking inside an existing marquee selection box, start dragging the whole group!
      if (
        boxSelection &&
        cellSel &&
        cellSel.x >= boxSelection.x0 &&
        cellSel.x <= boxSelection.x1 &&
        cellSel.y >= boxSelection.y0 &&
        cellSel.y <= boxSelection.y1
      ) {
        setBoxMoveAnchor(cellSel);
        setBoxMoveDelta({ dx: 0, dy: 0 });
        setDragging(true);
        return;
      }
      // 2. Otherwise check if clicking an individual entity (enemy / hazard / pickup / MP entity)
      if (nesPx && showEntities) {
        if (isAdv) {
          const hit = hitTestAdvEntity(nesPx.x, nesPx.y);
          if (hit) {
            onChangeBoxSelection?.(null);
            onSelectAdvTarget?.(hit);
            onBeginStroke();
            setDraggingAdv(hit);
            setDragging(true);
            return;
          }
          const spHit = hitTestMpEntity(nesPx.x, nesPx.y);
          if (spHit && spHit.category === 'spawns') {
            onChangeBoxSelection?.(null);
            onSelectAdvTarget?.(null);
            onSelectMpEntity?.('spawns', spHit.index);
            onBeginStroke();
            setDraggingMp(spHit);
            setDragging(true);
            return;
          }
          const chkHit = hitTestCheckpoint(nesPx.x, nesPx.y);
          if (chkHit !== null) {
            onChangeBoxSelection?.(null);
            onSelectAdvTarget?.(null);
            onSelectCheckpoint?.(chkHit);
            onBeginStroke();
            setDraggingChk(chkHit);
            setDragging(true);
            return;
          }
        } else {
          const mpHit = hitTestMpEntity(nesPx.x, nesPx.y);
          if (mpHit) {
            onChangeBoxSelection?.(null);
            onSelectMpEntity?.(mpHit.category, mpHit.index);
            onBeginStroke();
            setDraggingMp(mpHit);
            setDragging(true);
            return;
          }
        }
      }
      // 3. Otherwise start dragging a marquee rectangle selection!
      onSelectAdvTarget?.(null);
      if (cellSel) {
        setBoxDragStart(cellSel);
        setBoxDidDrag(false);
        onChangeBoxSelection?.({ x0: cellSel.x, y0: cellSel.y, x1: cellSel.x, y1: cellSel.y });
        setDragging(true);
      } else {
        onChangeBoxSelection?.(null);
      }
      return;
    }

    if (e.button === 0 && activeTool === 'eraser' && showEntities && nesPx && onEraseEntityAt) {
      if (onEraseEntityAt(nesPx.x, nesPx.y)) {
        return;
      }
    }

    const cell = toArenaCell(e);
    if (!cell) return;

    if (activeTool === 'ground') {
      if (e.button === 2) {
        onChangeGroundSelection?.(null);
        return;
      }
      setGroundDragStart(cell.x);
      onChangeGroundSelection?.({ c0: cell.x, c1: cell.x });
      setDragging(true);
      return;
    }

    if (e.button === 2) {
      if (activeLayer === 'adv_entities' && nesPx && onEraseEntityAt) {
        onEraseEntityAt(nesPx.x, nesPx.y);
      } else if (activeLayer === 'background') {
        onRemoveBgStampAt(cell.x, cell.y);
      } else {
        const picked = arena.rows[cell.y]?.[cell.x] ?? '.';
        onPickTile(picked);
      }
      return;
    }

    if (activeLayer === 'adv_entities' && isAdv) {
      if (nesPx) {
        const hit = hitTestAdvEntity(nesPx.x, nesPx.y);
        if (hit) {
          onSelectAdvTarget?.(hit);
          onBeginStroke();
          setDraggingAdv(hit);
          setDragging(true);
          return;
        }
        const spHit = hitTestMpEntity(nesPx.x, nesPx.y);
        if (spHit && spHit.category === 'spawns') {
          onSelectAdvTarget?.(null);
          onBeginStroke();
          setDraggingMp(spHit);
          setDragging(true);
          return;
        }
        const chkHit = hitTestCheckpoint(nesPx.x, nesPx.y);
        if (chkHit !== null) {
          onSelectAdvTarget?.(null);
          onSelectCheckpoint?.(chkHit);
          onBeginStroke();
          setDraggingChk(chkHit);
          setDragging(true);
          return;
        }
      }
      onAddAdvEntity?.(selectedAdvEntity, cell.x * 8, (cell.y + ARENA_ROW_OFF) * 8);
      return;
    }

    if (activeLayer === 'background') {
      if (activeTool === 'eraser') {
        onBeginStroke();
        applyAtCell(cell.x, cell.y, '.');
        setDragging(true);
      } else if (activeTool === 'fill') {
        onFillBgStamp?.(cell.x, cell.y, selectedStampId, selectedStampPal);
      } else if (activeTool === 'rect') {
        setRectStart(cell);
        setDragging(true);
      } else {
        onPlaceBgStamp(selectedStampId, cell.x, cell.y, selectedStampPal);
        setLastBgBrushCell(cell);
        setDragging(true);
      }
      return;
    }

    if (activeLayer === 'adv_entities' && draggingAdv) {
      onMoveAdvEntity?.(draggingAdv.category, draggingAdv.index, cell.x * 8, (cell.y + ARENA_ROW_OFF) * 8);
      return;
    }
    if (activeLayer === 'spawns') {
      onBeginStroke();
      const minX = isAdv ? 1 : 0;
      onMoveSpawn(selectedSlot, Math.max(minX, Math.min(gridCols - 2, cell.x)), Math.max(0, Math.min(gridRows - 2, cell.y)));
      setDragging(true);
      return;
    }
    if (activeLayer === 'checkpoints' && isAdv) {
      const slot: 0 | 1 = selectedSlot === 1 ? 1 : 0;
      onBeginStroke();
      onMoveCheckpoint?.(slot, cell.x * 8, (cell.y + ARENA_ROW_OFF + 1) * 8 - 14);
      setDraggingChk(slot);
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
      if (symmetryX && !isAdv) {
        const mx = gridCols - 1 - cell.x;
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
    const nesPx = toNesPx(e);
    const cell = toArenaCell(e);
    setHover(cell);
    onHoverChange(cell);
    onHoverNesPxChange?.(nesPx);

    if (!dragging) {
      if (nesPx && showEntities && (activeTool === 'select' || (isAdv && activeLayer === 'adv_entities'))) {
        const ph = hitTestPatrolHandle(nesPx.x, nesPx.y);
        if (ph) {
          setHoverSelect({ kind: 'patrol', ...ph });
        } else if (activeTool === 'select') {
          if (isAdv) {
            const hit = hitTestAdvEntity(nesPx.x, nesPx.y);
            if (hit) {
              setHoverSelect({ kind: 'adv', ...hit });
            } else {
              const chkHit = hitTestCheckpoint(nesPx.x, nesPx.y);
              setHoverSelect(chkHit !== null ? { kind: 'chk', index: chkHit } : null);
            }
          } else {
            const mpHit = hitTestMpEntity(nesPx.x, nesPx.y);
            setHoverSelect(mpHit ? { kind: 'mp', ...mpHit } : null);
          }
        } else {
          setHoverSelect(null);
        }
      } else if (hoverSelect !== null) {
        setHoverSelect(null);
      }
      return;
    }

    // Live drag of patrol MIN / MAX handle
    if (draggingPatrol && nesPx) {
      const snap = e.shiftKey ? 1 : 4;
      const off = draggingPatrol.category === 'enemy' ? 4.8 : 0;
      const rawVal = draggingPatrol.vertical ? nesPx.y - off : nesPx.x - off;
      const maxBound = draggingPatrol.vertical ? totalNesRows * 8 - 8 : gridCols * 8 - 12;
      const minBound = draggingPatrol.vertical ? ARENA_ROW_OFF * 8 : 8;
      const snapped = Math.max(minBound, Math.min(maxBound, Math.round(rawVal / snap) * snap));
      if (draggingPatrol.category === 'enemy') {
        const en = (arena.adv_enemies ?? [])[draggingPatrol.index];
        if (en) {
          if (draggingPatrol.end === 'min') {
            const nextMin = Math.min(snapped, Math.max(minBound, en.maxx - 8));
            onDragAdvPatrol?.('enemy', draggingPatrol.index, { minx: nextMin });
          } else {
            const nextMax = Math.max(snapped, Math.min(maxBound, en.minx + 8));
            onDragAdvPatrol?.('enemy', draggingPatrol.index, { maxx: nextMax });
          }
        }
      } else {
        const hz = (arena.adv_hazards ?? [])[draggingPatrol.index];
        if (hz) {
          if (draggingPatrol.end === 'min') {
            const nextMin = Math.min(snapped, Math.max(minBound, hz.maxx - 8));
            onDragAdvPatrol?.('hazard', draggingPatrol.index, { minx: nextMin });
          } else {
            const nextMax = Math.max(snapped, Math.min(maxBound, hz.minx + 8));
            onDragAdvPatrol?.('hazard', draggingPatrol.index, { maxx: nextMax });
          }
        }
      }
      return;
    }

    if (!cell) return;

    if (activeTool === 'ground' && groundDragStart !== null) {
      onChangeGroundSelection?.({
        c0: Math.min(groundDragStart, cell.x),
        c1: Math.max(groundDragStart, cell.x),
      });
      return;
    }

    if (draggingChk !== null) {
      onMoveCheckpoint?.(draggingChk, cell.x * 8, (cell.y + ARENA_ROW_OFF + 1) * 8 - 14);
      return;
    }
    if (draggingAdv) {
      onMoveAdvEntity?.(draggingAdv.category, draggingAdv.index, cell.x * 8, (cell.y + ARENA_ROW_OFF) * 8);
      return;
    }
    if (draggingMp) {
      if (draggingMp.category === 'spawns') {
        const minX = isAdv ? 1 : 0;
        onMoveSpawn(draggingMp.index, Math.max(minX, Math.min(gridCols - 2, cell.x)), Math.max(0, Math.min(gridRows - 2, cell.y)));
      } else if (draggingMp.category === 'powerups') {
        onMovePowerup(draggingMp.index, cell.x, cell.y);
      } else {
        onMoveHazard(draggingMp.index, cell.x * 8, cell.y * 8);
      }
      return;
    }
    if (activeTool === 'select') {
      if (boxMoveAnchor) {
        setBoxMoveDelta({ dx: cell.x - boxMoveAnchor.x, dy: cell.y - boxMoveAnchor.y });
        return;
      }
      if (boxDragStart) {
        if (cell.x !== boxDragStart.x || cell.y !== boxDragStart.y) setBoxDidDrag(true);
        onChangeBoxSelection?.(normalizeBox(boxDragStart, cell));
        return;
      }
      return;
    }
    if (activeLayer === 'spawns') {
      const minX = isAdv ? 1 : 0;
      onMoveSpawn(selectedSlot, Math.max(minX, Math.min(gridCols - 2, cell.x)), Math.max(0, Math.min(gridRows - 2, cell.y)));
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
    if (activeLayer === 'background' && activeTool === 'eraser') {
      applyAtCell(cell.x, cell.y, '.');
      return;
    }
    if (activeLayer === 'background' && activeTool === 'brush' && lastBgBrushCell) {
      const sdef = getStampOrElement(selectedStampId, getEffectiveTheme(arena));
      const sw = Math.max(1, sdef?.w ?? 1);
      const sh = Math.max(1, sdef?.h ?? 1);
      if (Math.abs(cell.x - lastBgBrushCell.x) >= sw || Math.abs(cell.y - lastBgBrushCell.y) >= sh) {
        onPlaceBgStamp(selectedStampId, cell.x, cell.y, selectedStampPal);
        setLastBgBrushCell(cell);
      }
      return;
    }
    if (activeLayer === 'terrain' && (activeTool === 'brush' || activeTool === 'eraser')) {
      applyAtCell(cell.x, cell.y, activeTool === 'eraser' ? '.' : selectedTileChar);
    }
  };

  const handleMouseUp = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (dragging && activeTool === 'select') {
      if (boxMoveAnchor && boxMoveDelta) {
        if (boxMoveDelta.dx !== 0 || boxMoveDelta.dy !== 0) {
          onMoveBoxSelection?.(boxMoveDelta.dx, boxMoveDelta.dy);
        } else {
          // Single click inside selection without moving: if clicking an entity, select it
          const nesPx = toNesPx(e);
          if (nesPx && showEntities && isAdv) {
            const hit = hitTestAdvEntity(nesPx.x, nesPx.y);
            if (hit) {
              onChangeBoxSelection?.(null);
              onSelectAdvTarget?.(hit);
            }
          }
        }
      } else if (boxDragStart && !boxDidDrag) {
        // Single click on empty space (not dragged) -> clear selection cleanly
        onChangeBoxSelection?.(null);
      }
    }
    if (dragging && activeLayer === 'background' && activeTool === 'rect' && rectStart) {
      const cell = toArenaCell(e) || hover || rectStart;
      onPaintBgRect?.(rectStart.x, rectStart.y, cell.x, cell.y, selectedStampId, selectedStampPal);
    }
    if (dragging && activeLayer === 'terrain' && activeTool === 'rect' && rectStart) {
      const cell = toArenaCell(e) || hover || rectStart;
      const ch = selectedTileChar;
      onBeginStroke();
      onPaintRect(rectStart.x, rectStart.y, cell.x, cell.y, ch);
      if (symmetryX && !isAdv) {
        onPaintRect(gridCols - 1 - cell.x, rectStart.y, gridCols - 1 - rectStart.x, cell.y, mirrorChar(ch));
      }
    }
    setDragging(false);
    setDraggingAdv(null);
    setDraggingPatrol(null);
    setDraggingMp(null);
    setDraggingChk(null);
    setRectStart(null);
    setGroundDragStart(null);
    setBoxDragStart(null);
    setBoxDidDrag(false);
    setBoxMoveAnchor(null);
    setBoxMoveDelta(null);
    setLastBgBrushCell(null);
  };

  const isHoverInsideBox = Boolean(
    boxSelection &&
      hover &&
      hover.x >= boxSelection.x0 &&
      hover.x <= boxSelection.x1 &&
      hover.y >= boxSelection.y0 &&
      hover.y <= boxSelection.y1
  );

  const canvasCursor = (() => {
    if (draggingPatrol) return draggingPatrol.vertical ? 'ns-resize' : 'ew-resize';
    if (draggingAdv || draggingMp || boxMoveAnchor) return 'grabbing';
    if (hoverSelect?.kind === 'patrol') return hoverSelect.vertical ? 'ns-resize' : 'ew-resize';
    if (activeTool === 'select') {
      if (isHoverInsideBox) return 'move';
      return hoverSelect ? 'grab' : 'crosshair';
    }
    if (activeTool === 'eyedropper') return 'copy';
    return 'crosshair';
  })();

  return (
    <div className="canvas-viewport">
      <div className="canvas-frame" style={{ position: 'relative' }}>
        <canvas
          ref={canvasRef}
          width={widthPx}
          height={heightPx}
          style={{ width: widthPx, height: heightPx, cursor: canvasCursor }}
          onContextMenu={(e) => e.preventDefault()}
          onMouseDown={handleMouseDown}
          onMouseMove={handleMouseMove}
          onMouseUp={handleMouseUp}
          onMouseLeave={() => {
            setHover(null);
            setHoverSelect(null);
            onHoverChange(null);
            onHoverNesPxChange?.(null);
            setDragging(false);
            setDraggingAdv(null);
            setDraggingPatrol(null);
            setDraggingMp(null);
            setRectStart(null);
            setGroundDragStart(null);
            setBoxDragStart(null);
            setBoxDidDrag(false);
            setBoxMoveAnchor(null);
            setBoxMoveDelta(null);
            setLastBgBrushCell(null);
          }}
        />
        <canvas
          ref={overlayCanvasRef}
          width={widthPx}
          height={heightPx}
          style={{
            position: 'absolute',
            top: 0,
            left: 0,
            width: widthPx,
            height: heightPx,
            pointerEvents: 'none',
          }}
        />
      </div>
    </div>
  );
};
