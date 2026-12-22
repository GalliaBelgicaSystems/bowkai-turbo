import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import './App.css';
import {
  ARENA_COLS,
  ARENA_ROW_OFF,
  ARENA_ROWS,
  AdvEnemy,
  AdvEntityBrush,
  AdvEntityCategory,
  AdvHazard,
  AdvPickup,
  ArenaData,
  BgStampPlacement,
  EDITOR_MODES,
  EditorMode,
  MAX_ADV_ENEMIES,
  MAX_ADV_HAZARDS,
  MAX_ADV_PUPS,
  MAX_BG_STAMPS,
  MovingHazard,
  THEME_BY_ID,
  TILE_BY_CHAR,
  TILES,
  createAdvEnemy,
  createAdvHazard,
  createAdvPickup,
  createBlankArena,
  getEffectiveSkyRgb,
  getEffectiveTheme,
  getStampOrElement,
  mirrorChar,
  roleToCollisionChar,
  slotToRole,
  syncBgThemes,
  validateArenaLocal,
} from './model/Arena';
import {
  BoxSelection,
  ClipboardRegion,
  copyBoxSelection,
  eraseBoxSelection,
  fillBgStampInArena,
  moveBoxSelection,
  paintBgRectInArena,
  pasteClipboardAt,
} from './model/regionOps';
import {
  AdventureLevelListItem,
  ArenaListItem,
  RepoAssetItem,
  compileRomRemote,
  deleteArenaOnServer,
  describeArenaRemote,
  downloadArenaJson,
  fetchAdventureLevel,
  fetchAdventureList,
  fetchArenaData,
  fetchArenaList,
  fetchRepoAssets,
  fetchTilesets,
  promptUploadArenaJson,
  reorderArenasOnServer,
  resetAdventureLevel,
  runGameRemote,
  saveAdventureLevel,
  saveArenaToServer,
  validateArenaRemote,
} from './io/api';
import { FilterCombo } from './components/FilterCombo';
import { GroundSelection, Toolbar, ToolType } from './components/Toolbar';
import { EditLayer, LayerPanel } from './components/LayerPanel';
import { TilePalette } from './components/TilePalette';
import { ArenaCanvas } from './components/ArenaCanvas';
import { Inspector } from './components/Inspector';
import { TileEditor } from './components/TileEditor';
import { TilesetCreatorWizard } from './components/TilesetCreatorWizard';
import { TilesetGallery } from './components/TilesetGallery';
import dojoData from '../../../arenas/dojo.json';

function cloneArena(a: ArenaData): ArenaData {
  return JSON.parse(JSON.stringify(a));
}

export const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState<'level' | 'tiles' | 'gallery'>('level');
  const [tileEditorTheme, setTileEditorTheme] = useState<string | null>(null);
  const [assetRev, setAssetRev] = useState<number>(0);
  const [editorMode, setEditorMode] = useState<EditorMode>('multiplayer');
  const [arena, setArena] = useState<ArenaData>(() => cloneArena(dojoData as ArenaData));
  const [loadedId, setLoadedId] = useState<string>('dojo');
  const [loadedAdvId, setLoadedAdvId] = useState<string>('stage_1_z1');
  const [arenaList, setArenaList] = useState<ArenaListItem[]>([
    { id: 'dojo', name: 'BAMBOO DOJO', index: 0, hazards: 0 },
  ]);
  const [advList, setAdvList] = useState<AdventureLevelListItem[]>([]);
  const [isDirty, setIsDirty] = useState(false);

  const [activeTool, setActiveTool] = useState<ToolType>('brush');
  const [groundSelection, setGroundSelection] = useState<GroundSelection | null>(null);
  const [boxSelection, setBoxSelection] = useState<BoxSelection | null>(null);
  const [clipboard, setClipboard] = useState<ClipboardRegion | null>(null);
  const [activeLayer, setActiveLayer] = useState<EditLayer>('terrain');

  useEffect(() => {
    setGroundSelection(null);
    setBoxSelection(null);
  }, [editorMode, loadedId, loadedAdvId]);
  const [selectedTileChar, setSelectedTileChar] = useState<string>('#');
  const [selectedStampId, setSelectedStampId] = useState<string>('cloud_lg');
  const [selectedStampPal, setSelectedStampPal] = useState<0 | 1 | 2 | 3>(2);
  const [selectedSlot, setSelectedSlot] = useState<number>(0);
  const [selectedAdvEntity, setSelectedAdvEntity] = useState<AdvEntityBrush>({ category: 'enemy', kind: 1 });
  const [selectedAdvTarget, setSelectedAdvTarget] = useState<{ category: AdvEntityCategory; index: number } | null>(null);
  const [symmetryX, setSymmetryX] = useState<boolean>(true);
  const [zoom, setZoom] = useState<number>(3);
  const [romView, setRomView] = useState<boolean>(true);
  const [showGrid, setShowGrid] = useState<boolean>(true);
  const [showAttrGrid, setShowAttrGrid] = useState<boolean>(true);
  const [showCollision, setShowCollision] = useState<boolean>(false);
  const [showEntities, setShowEntities] = useState<boolean>(true);
  const [showBg, setShowBg] = useState<boolean>(true);
  const [animateParallax, setAnimateParallax] = useState<boolean>(true);
  const [hoverPos, setHoverPos] = useState<{ x: number; y: number } | null>(null);
  const hoverNesPxRef = useRef<{ x: number; y: number } | null>(null);

  const [history, setHistory] = useState<ArenaData[]>([]);
  const [redoStack, setRedoStack] = useState<ArenaData[]>([]);

  const [isCompiling, setIsCompiling] = useState(false);
  const [isRunning, setIsRunning] = useState(false);
  const [autoSaveEnabled, setAutoSaveEnabled] = useState(true);
  const [statusMsg, setStatusMsg] = useState<string>('Ready');
  const isSavingRef = useRef(false);
  const arenaRevRef = useRef(0);
  useEffect(() => {
    arenaRevRef.current += 1;
  }, [arena]);

  // Modals
  const [showNewModal, setShowNewModal] = useState(false);
  const [showTilesetWizard, setShowTilesetWizard] = useState(false);
  const [wizardTarget, setWizardTarget] = useState<{ tilesetId?: string; elementId?: string } | null>(null);
  const openTilesetWizard = useCallback((tilesetId?: string, elementId?: string) => {
    setWizardTarget(tilesetId ? { tilesetId, elementId } : null);
    setShowTilesetWizard(true);
  }, []);
  const [repoAssets, setRepoAssets] = useState<RepoAssetItem[]>([]);
  const [freeChrBanks, setFreeChrBanks] = useState<number[]>(Array.from({ length: 16 }, (_, i) => 48 + i));
  const [newIdInput, setNewIdInput] = useState('dojo_2');
  const [newNameInput, setNewNameInput] = useState('NEW ARENA');

  const [modalTitle, setModalTitle] = useState<string | null>(null);
  const [modalBody, setModalBody] = useState<string>('');
  const [describeFmt, setDescribeFmt] = useState<'markdown' | 'json'>('markdown');
  const [showDescribeModal, setShowDescribeModal] = useState(false);

  const refreshList = useCallback(async () => {
    try {
      const res = await fetchArenaList();
      if (res.arenas.length > 0) setArenaList(res.arenas);
    } catch {
      // Static bundle fallback
    }
    try {
      const advLevels = await fetchAdventureList();
      if (advLevels.length > 0) setAdvList(advLevels);
    } catch {
      // Adventure API unavailable in static bundle
    }
    try {
      const tsRes = await fetchTilesets();
      if (tsRes.themes.length > 0) {
        syncBgThemes(tsRes.themes);
        setAssetRev((v) => v + 1);
      }
      setFreeChrBanks(tsRes.freeBanks);
    } catch {
      // Static fallback
    }
    try {
      const assets = await fetchRepoAssets();
      setRepoAssets(assets);
    } catch {
      // Static fallback
    }
  }, []);

  useEffect(() => {
    refreshList();
  }, [refreshList]);

  const strokeSavedRef = useRef(false);
  const beginStroke = useCallback(() => {
    setHistory((h) => [...h.slice(-49), cloneArena(arena)]);
    setRedoStack([]);
    strokeSavedRef.current = true;
  }, [arena]);

  const pushHistoryImmediate = useCallback(
    (mutator: (prev: ArenaData) => ArenaData) => {
      setHistory((h) => [...h.slice(-49), cloneArena(arena)]);
      setRedoStack([]);
      setArena((prev) => mutator(cloneArena(prev)));
      setIsDirty(true);
    },
    [arena]
  );

  const handleUndo = useCallback(() => {
    if (history.length === 0) return;
    const prev = history[history.length - 1];
    setHistory((h) => h.slice(0, -1));
    setRedoStack((r) => [...r, cloneArena(arena)]);
    setArena(prev);
    setIsDirty(true);
  }, [history, arena]);

  const handleRedo = useCallback(() => {
    if (redoStack.length === 0) return;
    const next = redoStack[redoStack.length - 1];
    setRedoStack((r) => r.slice(0, -1));
    setHistory((h) => [...h, cloneArena(arena)]);
    setArena(next);
    setIsDirty(true);
  }, [redoStack, arena]);

  const handleSelectArena = async (id: string) => {
    try {
      const data = await fetchArenaData(id);
      setArena(data);
      setLoadedId(id);
      setHistory([]);
      setRedoStack([]);
      setIsDirty(false);
      setStatusMsg(`Loaded ${data.name} (${id})`);
    } catch (err: any) {
      setStatusMsg(`Load error: ${err.message}`);
    }
  };

  const handleSelectAdventure = async (id: string) => {
    try {
      const data = await fetchAdventureLevel(id);
      setArena(data);
      setLoadedAdvId(id);
      setHistory([]);
      setRedoStack([]);
      setIsDirty(false);
      const zoneLabel = data.has_portal ? 'Zone 0 Portal' : `Zone 1 Boss (${data.boss_name ?? 'Boss'})`;
      setStatusMsg(`Loaded Adventure Stage ${(data.stage_idx ?? 0) + 1}: ${data.name} — ${zoneLabel}`);
    } catch (err: any) {
      setStatusMsg(`Adventure load error: ${err.message}`);
    }
  };

  const handleSelectLevel = async (id: string) => {
    if (editorMode === 'adventure') {
      await handleSelectAdventure(id);
    } else {
      await handleSelectArena(id);
    }
  };

  const handleModeChange = async (nextMode: EditorMode) => {
    if (nextMode === editorMode) return;
    if (isDirty && !window.confirm('Discard unsaved edits and switch mode?')) return;
    const prevMode = editorMode;
    setEditorMode(nextMode);
    setSelectedAdvTarget(null);
    if (nextMode === 'adventure') {
      setSymmetryX(false);
      setActiveLayer('terrain');
      setZoom(2);
      const targetId = loadedAdvId || advList[0]?.id || 'stage_1_z1';
      await handleSelectAdventure(targetId);
    } else if (nextMode === 'range') {
      if (prevMode === 'adventure') {
        setZoom(3);
        setActiveLayer('terrain');
      }
      await handleSelectArena('dojo');
      setStatusMsg('Loaded Shooting Range (Bamboo Dojo + 6 targets + 5 arrow pedestals)');
    } else {
      if (prevMode === 'adventure') {
        setZoom(3);
        setActiveLayer('terrain');
        await handleSelectArena(loadedId || arenaList[0]?.id || 'dojo');
      } else {
        setStatusMsg(
          nextMode === 'trials'
            ? `Switched to Trials preview for ${arena.name}`
            : `Switched to Multiplayer mode for ${arena.name}`
        );
      }
    }
  };

  const saveCurrentLevel = useCallback(
    async (silent = false): Promise<{ success: boolean; path?: string; error?: string }> => {
      if (isSavingRef.current) return { success: false, error: 'Save already in progress' };
      isSavingRef.current = true;
      const revAtStart = arenaRevRef.current;
      try {
        if (editorMode === 'adventure') {
          const res = await saveAdventureLevel(arena.id, arena);
          if (res.success) {
            if (!arena.has_override) {
              setArena((prev) => (prev.has_override ? prev : { ...prev, has_override: true }));
            }
            if (arenaRevRef.current === revAtStart) setIsDirty(false);
            if (!silent) await refreshList();
          }
          return res;
        }
        const res = await saveArenaToServer(arena, loadedId);
        if (res.success) {
          if (loadedId !== arena.id) setLoadedId(arena.id);
          if (arenaRevRef.current === revAtStart) setIsDirty(false);
          if (!silent) await refreshList();
        }
        return res;
      } finally {
        isSavingRef.current = false;
      }
    },
    [editorMode, arena, loadedId, refreshList]
  );

  // Automatic silent save every 60 seconds whenever there are unsaved changes
  const autoSaveCtxRef = useRef({ isDirty, isCompiling, activeTab, saveCurrentLevel });
  autoSaveCtxRef.current = { isDirty, isCompiling, activeTab, saveCurrentLevel };
  useEffect(() => {
    if (!autoSaveEnabled) return;
    const timer = window.setInterval(async () => {
      const ctx = autoSaveCtxRef.current;
      if (!ctx.isDirty || ctx.isCompiling || ctx.activeTab !== 'level' || isSavingRef.current) return;
      try {
        const res = await ctx.saveCurrentLevel(true);
        if (res.success) {
          const ts = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
          setStatusMsg(`Auto-saved ${res.path} (${ts})`);
        }
      } catch {
        // Ignore transient auto-save errors; level remains marked dirty for next tick
      }
    }, 60_000);
    return () => window.clearInterval(timer);
  }, [autoSaveEnabled]);

  const handleSave = useCallback(async () => {
    try {
      const res = await saveCurrentLevel();
      if (res.success) {
        setStatusMsg(`Saved ${res.path}`);
      } else {
        setStatusMsg(`Save failed: ${res.error}`);
      }
    } catch (err: any) {
      setStatusMsg(`Save error: ${err.message}`);
    }
  }, [saveCurrentLevel]);

  const handleResetAdventure = useCallback(async () => {
    if (editorMode !== 'adventure') return;
    if (!window.confirm(`Reset '${arena.id}' to the procedurally generated Adventure stage and delete custom override?`)) {
      return;
    }
    try {
      const res = await resetAdventureLevel(arena.id);
      if (res.success) {
        await refreshList();
        await handleSelectAdventure(arena.id);
        setStatusMsg(`Reset ${arena.id} to generated stage`);
      } else {
        setStatusMsg(`Reset failed: ${res.error}`);
      }
    } catch (err: any) {
      setStatusMsg(`Reset error: ${err.message}`);
    }
  }, [editorMode, arena.id, refreshList]);

  const handleCompileRom = async () => {
    setIsCompiling(true);
    setStatusMsg('Saving, compiling levels, and building Bowkai.nes...');
    try {
      if (isDirty) {
        await saveCurrentLevel();
      }
      const res = await compileRomRemote();
      if (res.success) {
        setAssetRev((v) => v + 1);
        setStatusMsg('Built build/Bowkai.nes & dist/Bowkai.nes cleanly!');
      } else {
        setModalTitle('ROM Compile Error');
        setModalBody(res.error || 'Unknown error');
        setStatusMsg('ROM compile failed');
      }
    } catch (err: any) {
      setModalTitle('ROM Compile Error');
      setModalBody(err.message);
    } finally {
      setIsCompiling(false);
    }
  };

  const handleRunGame = async () => {
    setIsRunning(true);
    setStatusMsg('Launching emulator...');
    try {
      if (isDirty) {
        await saveCurrentLevel();
      }
      const res = await runGameRemote();
      if (res.success) {
        setStatusMsg(res.message || 'Launched emulator');
      } else {
        setModalTitle('Emulator Launch Error');
        setModalBody(res.error || 'Failed to launch');
      }
    } catch (err: any) {
      setModalTitle('Emulator Launch Error');
      setModalBody(err.message);
    } finally {
      setIsRunning(false);
    }
  };

  const handleValidate = async () => {
    if (editorMode === 'adventure') {
      try {
        const res = await validateArenaRemote(arena, false);
        const gridCols = arena.rows[0]?.length || ARENA_COLS;
        const gridRows = arena.rows.length || ARENA_ROWS;
        const lines = [
          `Status: ${res.ok ? 'ADVENTURE STAGE VALID' : 'INVALID'}`,
          `Grid: ${gridCols}×${gridRows} (${gridRows > 26 ? 'tall' : 'flat'})`,
          `NES 2x2 Palette Clashes (ROM-exact): ${res.stats?.attr_clashes ?? 0} (${(res.stats as any)?.bleeding_cells ?? 0} bleeding tiles)`,
          '',
          ...(res.errors?.length ? ['ERRORS:', ...res.errors.map((e) => `  - ${e}`), ''] : []),
          ...(res.warnings?.length ? ['PALETTE BLEEDS / WARNINGS:', ...res.warnings.map((w) => `  - ${w}`)] : ['✓ Zero NES palette bleeds!']),
        ];
        setModalTitle(`ROM-Exact Stage Validation — ${arena.id}`);
        setModalBody(lines.join('\n'));
        return;
      } catch {
        const v = validateArenaLocal(arena);
        const gridCols = arena.rows[0]?.length || ARENA_COLS;
        const gridRows = arena.rows.length || ARENA_ROWS;
        const lines = [
          `Status: ${v.ok ? 'ADVENTURE STAGE VALID' : 'INVALID'}`,
          `Grid: ${gridCols}×${gridRows} (${gridRows > 26 ? 'tall' : 'flat'})`,
          `NES 2x2 Attribute Clashes: ${v.clashes.length}`,
          '',
          ...(v.errors.length ? ['ERRORS:', ...v.errors.map((e) => `  - ${e}`), ''] : []),
          ...(v.warnings.length ? ['WARNINGS:', ...v.warnings.map((w) => `  - ${w}`)] : []),
        ];
        setModalTitle(`Stage Validation — ${arena.id}`);
        setModalBody(lines.join('\n'));
        return;
      }
    }
    try {
      const res = await validateArenaRemote(arena, false);
      const lines = [
        `Status: ${res.ok ? 'ARENA VALID' : 'INVALID'}`,
        '',
        ...(res.stats
          ? [
              `Solid tiles: ${res.stats.solid_tiles}, Bridges: ${res.stats.oneway_tiles}, Spikes: ${res.stats.spike_tiles}, Deco: ${res.stats.deco_tiles}`,
              `NES 2x2 Attribute Clashes: ${res.stats.attr_clashes}`,
              '',
            ]
          : []),
        ...(res.errors?.length ? ['ERRORS:', ...res.errors.map((e) => `  - ${e}`), ''] : []),
        ...(res.warnings?.length ? ['WARNINGS:', ...res.warnings.map((w) => `  - ${w}`)] : []),
      ];
      setModalTitle(`Compiler Validation — ${arena.id}.json`);
      setModalBody(lines.join('\n'));
    } catch (err: any) {
      setModalTitle('Validation Error');
      setModalBody(err.message);
    }
  };

  const loadDescribe = async (fmt: 'markdown' | 'json') => {
    setDescribeFmt(fmt);
    setShowDescribeModal(true);
    if (editorMode === 'adventure') {
      const v = validateArenaLocal(arena);
      if (fmt === 'json') {
        setModalBody(JSON.stringify({ ...arena, palette_clashes: v.clashes }, null, 2));
      } else {
        const clashLines =
          v.clashes.length > 0
            ? [
                '',
                `## NES 2x2 Palette Clashes (${v.clashes.length})`,
                ...v.clashes.slice(0, 40).map((cl) => {
                  const col0 = cl.attrBlockX * 2;
                  const row0 = cl.attrBlockY * 2 - ARENA_ROW_OFF;
                  const detail = cl.cells.map((c) => `(${c.x},${c.y}) ${c.char} P${c.pal}`).join(', ');
                  return `- Cols ${col0}..${col0 + 1}, rows ${row0}..${row0 + 1} [${cl.palettes.map((p) => `P${p}`).join('+')}]: ${detail}`;
                }),
                ...(v.clashes.length > 40 ? [`- ... (${v.clashes.length - 40} more)`] : []),
              ].join('\n')
            : '\n- **NES 2x2 Palette Clashes:** 0 (CLEAN)';
        setModalBody(
          `# Adventure Stage ${(arena.stage_idx ?? 0) + 1}: ${arena.name} (${arena.id})\n\n` +
            `- Zone: ${arena.has_portal ? 'Zone 0 (Portal)' : `Zone 1 (Boss: ${arena.boss_name ?? 'Boss'})`}\n` +
            `- Theme: ${arena.theme ?? 'default'} (sky ${arena.sky ?? 'default'})\n` +
            `- Grid: ${arena.rows[0]?.length ?? 0}x${arena.rows.length}\n` +
            `- Enemies: ${(arena.adv_enemies ?? []).length}, Hazards: ${(arena.adv_hazards ?? []).length}, Pickups: ${(arena.adv_pickups ?? []).length}` +
            clashLines +
            '\n\n```\n' +
            arena.rows.join('\n') +
            '\n```'
        );
      }
      return;
    }
    const res = await describeArenaRemote(arena, fmt);
    if (res.success) {
      setModalBody(res.output || '');
    } else {
      setModalBody(`Error: ${res.error}`);
    }
  };

  // Remove any foreground custom-element bg_stamps whose cells overlap the painted cell set
  // so painting a new tile on top of an existing element actually replaces/deletes the old one.
  const pruneOverlappingFgStamps = (
    prev: ArenaData,
    paintedCells: Set<string>,
    nextRows: string[]
  ): { bg_stamps?: BgStampPlacement[]; rows: string[] } => {
    const cur = prev.bg_stamps;
    if (!cur || cur.length === 0 || paintedCells.size === 0) return { bg_stamps: cur, rows: nextRows };
    const effTheme = getEffectiveTheme(prev);
    const kept: BgStampPlacement[] = [];
    const removed: BgStampPlacement[] = [];
    for (const st of cur) {
      const sdef = getStampOrElement(st.stamp, effTheme);
      const isFg = Boolean(sdef && sdef.isCustomElement && sdef.role !== 'decor');
      if (!isFg) {
        kept.push(st);
        continue;
      }
      const cells: Array<[number, number]> =
        sdef && sdef.cells.length > 0
          ? sdef.cells.map(([dx, dy]) => [st.x + dx, st.y + dy])
          : [[st.x, st.y]];
      if (cells.some(([cx, cy]) => paintedCells.has(`${cx},${cy}`))) {
        removed.push(st);
      } else {
        kept.push(st);
      }
    }
    if (removed.length === 0) return { bg_stamps: cur, rows: nextRows };
    const grid = nextRows.map((r) => r.split(''));
    const gridCols = grid[0]?.length || ARENA_COLS;
    const gridRows = grid.length;
    for (const st of removed) {
      const sdef = getStampOrElement(st.stamp, effTheme);
      const cellCols = getStampCollisionCells(sdef);
      for (const [dx, dy, ch] of cellCols) {
        const cx = st.x + dx;
        const cy = st.y + dy;
        if (
          !paintedCells.has(`${cx},${cy}`) &&
          cx >= 0 &&
          cx < gridCols &&
          cy >= 0 &&
          cy < gridRows &&
          grid[cy][cx] === ch
        ) {
          grid[cy][cx] = '.';
        }
      }
    }
    return { bg_stamps: kept, rows: grid.map((r) => r.join('')) };
  };

  // Painting mutators
  const paintCell = useCallback((x: number, y: number, ch: string) => {
    setArena((prev) => {
      const row = prev.rows[y];
      if (!row || x < 0 || x >= row.length) return prev;
      const painted = new Set<string>([`${x},${y}`]);
      const nextRows = [...prev.rows];
      nextRows[y] = row.slice(0, x) + ch + row.slice(x + 1);
      const pruned = pruneOverlappingFgStamps(prev, painted, nextRows);
      if (row[x] === ch && pruned.bg_stamps === prev.bg_stamps) return prev;
      return { ...prev, rows: pruned.rows, ...(pruned.bg_stamps !== undefined ? { bg_stamps: pruned.bg_stamps } : {}) };
    });
    setIsDirty(true);
  }, []);

  const paintRect = useCallback((x0: number, y0: number, x1: number, y1: number, ch: string) => {
    setArena((prev) => {
      const gridCols = prev.rows[0]?.length || ARENA_COLS;
      const gridRows = prev.rows.length || ARENA_ROWS;
      const minX = Math.max(0, Math.min(x0, x1));
      const maxX = Math.min(gridCols - 1, Math.max(x0, x1));
      const minY = Math.max(0, Math.min(y0, y1));
      const maxY = Math.min(gridRows - 1, Math.max(y0, y1));
      const nextRows = [...prev.rows];
      const painted = new Set<string>();
      for (let r = minY; r <= maxY; r++) {
        const span = ch.repeat(maxX - minX + 1);
        nextRows[r] = nextRows[r].slice(0, minX) + span + nextRows[r].slice(maxX + 1);
        for (let c = minX; c <= maxX; c++) painted.add(`${c},${r}`);
      }
      const pruned = pruneOverlappingFgStamps(prev, painted, nextRows);
      return { ...prev, rows: pruned.rows, ...(pruned.bg_stamps !== undefined ? { bg_stamps: pruned.bg_stamps } : {}) };
    });
    setIsDirty(true);
  }, []);

  const fillCell = useCallback((sx: number, sy: number, newCh: string) => {
    setArena((prev) => {
      const gridCols = prev.rows[0]?.length || ARENA_COLS;
      const gridRows = prev.rows.length || ARENA_ROWS;
      const target = prev.rows[sy]?.[sx];
      if (!target || target === newCh) return prev;
      const grid = prev.rows.map((r) => r.split(''));
      const painted = new Set<string>();
      const queue: Array<[number, number]> = [[sx, sy]];
      while (queue.length > 0) {
        const [x, y] = queue.pop()!;
        if (x < 0 || x >= gridCols || y < 0 || y >= gridRows) continue;
        if (grid[y][x] !== target) continue;
        grid[y][x] = newCh;
        painted.add(`${x},${y}`);
        queue.push([x + 1, y], [x - 1, y], [x, y + 1], [x, y - 1]);
      }
      const pruned = pruneOverlappingFgStamps(prev, painted, grid.map((r) => r.join('')));
      return { ...prev, rows: pruned.rows, ...(pruned.bg_stamps !== undefined ? { bg_stamps: pruned.bg_stamps } : {}) };
    });
    setIsDirty(true);
  }, []);

  const moveSpawn = useCallback((slot: number, x: number, y: number) => {
    setArena((prev) => {
      const gCols = prev.rows[0]?.length ?? ARENA_COLS;
      const gRows = prev.rows.length || ARENA_ROWS;
      const minX = prev.mode === 'adventure' ? 1 : 0;
      const cx = Math.max(minX, Math.min(gCols - 2, Math.round(x)));
      const cy = Math.max(0, Math.min(gRows - 2, Math.round(y)));
      const spawns =
        slot < prev.spawns.length
          ? prev.spawns.map((s, i) => (i === slot ? { ...s, x: cx, y: cy } : s))
          : [...prev.spawns, { player: slot + 1, x: cx, y: cy }];
      return { ...prev, spawns };
    });
    setIsDirty(true);
  }, []);

  const applyMoveCheckpoint = (prev: ArenaData, slot: 0 | 1, nesX: number, nesY: number): ArenaData => {
    const gCols = prev.rows[0]?.length ?? ARENA_COLS;
    const gRows = prev.rows.length || ARENA_ROWS;
    const oldPt = slot === 0 ? prev.checkpoint : prev.checkpoint2;
    const clearing = nesX <= 0;
    const nx = clearing ? 0 : Math.max(16, Math.min((gCols - 3) * 8, Math.round(nesX)));
    const ny = clearing ? 0 : Math.max(24, Math.min((gRows + ARENA_ROW_OFF) * 8 - 16, Math.round(nesY)));
    const nextPt: [number, number] = [nx, ny];
    let bgStamps = prev.bg_stamps;
    // If a manual Torii / checkpoint stamp sits right on the old checkpoint, shift it in lockstep
    if (!clearing && oldPt && oldPt[0] > 0 && bgStamps && bgStamps.length > 0) {
      const oldCol = Math.floor(oldPt[0] / 8);
      const oldRow = Math.floor((oldPt[1] - 24) / 8);
      const dCol = Math.round((nx - oldPt[0]) / 8);
      const dRow = Math.round((ny - oldPt[1]) / 8);
      if (dCol !== 0 || dRow !== 0) {
        bgStamps = bgStamps.map((st) => {
          if (
            (st.stamp === 'el:big_torii' || st.stamp === 'el:checkpoint_not_active') &&
            Math.abs(st.x - oldCol) <= 4 &&
            Math.abs(st.y - oldRow) <= 4
          ) {
            return {
              ...st,
              x: Math.max(0, Math.min(gCols - 1, st.x + dCol)),
              y: Math.max(0, Math.min(gRows - 1, st.y + dRow)),
            };
          }
          return st;
        });
      }
    }
    return slot === 0
      ? { ...prev, checkpoint: nextPt, bg_stamps: bgStamps }
      : { ...prev, checkpoint2: nextPt, bg_stamps: bgStamps };
  };

  const moveCheckpoint = useCallback((slot: 0 | 1, nesX: number, nesY: number) => {
    setArena((prev) => applyMoveCheckpoint(prev, slot, nesX, nesY));
    setIsDirty(true);
  }, []);

  const movePowerup = useCallback((slot: number, x: number, y: number) => {
    setArena((prev) => {
      const powerups = prev.powerups.map((p, i) => (i === slot ? { x, y } : p));
      return { ...prev, powerups };
    });
    setIsDirty(true);
  }, []);

  const moveHazard = useCallback((slot: number, px: number, py: number) => {
    setArena((prev) => {
      if (!prev.hazards[slot]) return prev;
      const hazards = prev.hazards.map((h, i) => {
        if (i !== slot) return h;
        const dx = px - h.x;
        const dy = py - h.y;
        return {
          ...h,
          x: Math.max(0, Math.min(248, px)),
          y: Math.max(0, Math.min(200, py)),
          min_x: Math.max(0, Math.min(248, h.min_x + dx)),
          max_x: Math.max(0, Math.min(248, h.max_x + dx)),
          min_y: Math.max(0, Math.min(200, h.min_y + dy)),
          max_y: Math.max(0, Math.min(200, h.max_y + dy)),
        };
      });
      return { ...prev, hazards };
    });
    setIsDirty(true);
  }, []);

  const getStampCollisionCells = (sdef: ReturnType<typeof getStampOrElement>): Array<[number, number, string]> => {
    if (!sdef) return [];
    const cellCols: Array<[number, number, string]> = [];
    if (sdef.isCustomElement && sdef.cellSlots) {
      for (const [dx, dy, slot] of sdef.cellSlots) {
        const ch = roleToCollisionChar(slotToRole(slot, sdef.roleBounds));
        if (ch) cellCols.push([dx, dy, ch]);
      }
    } else if (sdef.isCustomElement) {
      const ch = roleToCollisionChar(sdef.role);
      if (ch) for (const [dx, dy] of sdef.cells) cellCols.push([dx, dy, ch]);
    }
    return cellCols;
  };

  const findStampHitIndex = (
    cur: BgStampPlacement[],
    x: number,
    y: number,
    effTheme: string,
    preferForeground: boolean
  ): number => {
    const isHit = (st: BgStampPlacement, exactOnly: boolean): boolean => {
      const sdef = getStampOrElement(st.stamp, effTheme);
      if (!sdef) return st.x === x && st.y === y;
      if (sdef.cells.length > 0 && exactOnly) {
        return sdef.cells.some(([dx, dy]) => st.x + dx === x && st.y + dy === y);
      }
      return x >= st.x && x < st.x + sdef.w && y >= st.y && y < st.y + sdef.h;
    };
    const isFgStamp = (st: BgStampPlacement): boolean => {
      const sdef = getStampOrElement(st.stamp, effTheme);
      return Boolean(sdef && sdef.isCustomElement && sdef.role !== 'decor');
    };
    if (preferForeground) {
      for (let i = cur.length - 1; i >= 0; i--) {
        if (isFgStamp(cur[i]) && isHit(cur[i], true)) return i;
      }
    }
    for (let i = cur.length - 1; i >= 0; i--) {
      if (isHit(cur[i], true)) return i;
    }
    if (!preferForeground) {
      for (let i = cur.length - 1; i >= 0; i--) {
        if (isHit(cur[i], false)) return i;
      }
    }
    return -1;
  };

  const removeStampAtIndex = (prev: ArenaData, hitIdx: number): { next: ArenaData; label: string } => {
    const effTheme = getEffectiveTheme(prev);
    const cur = prev.bg_stamps ?? [];
    const hit = cur[hitIdx];
    const hitDef = getStampOrElement(hit.stamp, effTheme);
    const cellCols = getStampCollisionCells(hitDef);
    const nextStamps = cur.filter((_, idx) => idx !== hitIdx);
    if (cellCols.length === 0) {
      return { next: { ...prev, bg_stamps: nextStamps }, label: hitDef?.name ?? hit.stamp };
    }
    const gridCols = prev.rows[0]?.length || ARENA_COLS;
    const gridRows = prev.rows.length;
    const nextRows = prev.rows.map((r) => r.split(''));
    for (const [dx, dy, ch] of cellCols) {
      const cx = hit.x + dx;
      const cy = hit.y + dy;
      if (cx >= 0 && cx < gridCols && cy >= 0 && cy < gridRows && nextRows[cy][cx] === ch) {
        nextRows[cy][cx] = '.';
      }
    }
    return {
      next: { ...prev, rows: nextRows.map((r) => r.join('')), bg_stamps: nextStamps },
      label: hitDef?.name ?? hit.stamp,
    };
  };

  const handlePlaceBgStamp = useCallback(
    (stampId: string, x: number, y: number, pal: 0 | 1 | 2 | 3) => {
      const effTheme = getEffectiveTheme(arena);
      const sdef = getStampOrElement(stampId, effTheme);
      if (!sdef) return;
      const cellCols = getStampCollisionCells(sdef);
      pushHistoryImmediate((prev) => {
        const gridCols = prev.rows[0]?.length || ARENA_COLS;
        const gridRows = prev.rows.length;
        const nextTheme = prev.theme && prev.theme !== 'classic' ? prev.theme : 'japan';
        const nextSky = prev.sky ?? (nextTheme === 'japan' ? '0x21' : undefined);
        const cur = [...(prev.bg_stamps ?? [])];
        const isAdvStage = editorMode === 'adventure' || prev.mode === 'adventure';
        const newIsFg = Boolean(sdef.isCustomElement && sdef.role !== 'decor');
        const nextRows = prev.rows.map((r) => r.split(''));
        let rowsChanged = false;
        let placedAny = false;
        const addOne = (px: number, py: number) => {
          // Compute cells occupied by the newly placed stamp/element
          const newCells = new Set<string>();
          if (sdef.cells.length > 0) {
            for (const [dx, dy] of sdef.cells) newCells.add(`${px + dx},${py + dy}`);
          } else {
            for (let dy = 0; dy < sdef.h; dy++) {
              for (let dx = 0; dx < sdef.w; dx++) newCells.add(`${px + dx},${py + dy}`);
            }
          }
          // Delete any previously placed stamp that overlaps on the same layer (or exact same origin)
          for (let i = cur.length - 1; i >= 0; i--) {
            const old = cur[i];
            const oldDef = getStampOrElement(old.stamp, effTheme);
            const oldIsFg = Boolean(oldDef && oldDef.isCustomElement && oldDef.role !== 'decor');
            const sameOrigin = old.x === px && old.y === py;
            let overlaps = false;
            if (oldIsFg === newIsFg) {
              if (oldDef && oldDef.cells.length > 0) {
                overlaps = oldDef.cells.some(([dx, dy]) => newCells.has(`${old.x + dx},${old.y + dy}`));
              } else {
                const ow = oldDef?.w ?? 1;
                const oh = oldDef?.h ?? 1;
                for (let dy = 0; dy < oh && !overlaps; dy++) {
                  for (let dx = 0; dx < ow && !overlaps; dx++) {
                    if (newCells.has(`${old.x + dx},${old.y + dy}`)) overlaps = true;
                  }
                }
              }
            }
            if (sameOrigin || overlaps) {
              const oldCols = getStampCollisionCells(oldDef);
              for (const [dx, dy, ch] of oldCols) {
                const cx = old.x + dx;
                const cy = old.y + dy;
                if (cx >= 0 && cx < gridCols && cy >= 0 && cy < gridRows && nextRows[cy][cx] === ch) {
                  nextRows[cy][cx] = '.';
                  rowsChanged = true;
                }
              }
              cur.splice(i, 1);
            }
          }
          if (isAdvStage || cur.length < MAX_BG_STAMPS) {
            cur.push({ stamp: stampId, x: px, y: py, pal });
            placedAny = true;
          } else {
            return;
          }
          if (cellCols.length > 0) {
            for (const [dx, dy, ch] of cellCols) {
              const cx = px + dx;
              const cy = py + dy;
              if (cx >= 0 && cx < gridCols && cy >= 0 && cy < gridRows) {
                nextRows[cy][cx] = ch;
                rowsChanged = true;
              }
            }
          }
        };
        addOne(x, y);
        if (symmetryX && !isAdvStage) {
          const mx = gridCols - sdef.w - x;
          if (mx !== x && mx >= 0 && mx + sdef.w <= gridCols) {
            addOne(mx, y);
          }
        }
        if (!placedAny) return prev;
        return {
          ...prev,
          ...(rowsChanged ? { rows: nextRows.map((r) => r.join('')) } : {}),
          theme: nextTheme,
          ...(nextSky ? { sky: nextSky } : {}),
          bg_stamps: cur,
        };
      });
      if (
        editorMode !== 'adventure' &&
        arena.mode !== 'adventure' &&
        (arena.bg_stamps ?? []).length >= MAX_BG_STAMPS &&
        !(arena.bg_stamps ?? []).some((s) => s.stamp === stampId && s.x === x && s.y === y)
      ) {
        setStatusMsg(`⚠️ Limit reached: max ${MAX_BG_STAMPS} background stamps in Multiplayer/Trials arenas`);
      } else {
        setStatusMsg(`Placed ${sdef.name} (${sdef.w}×${sdef.h}) at (${x}, ${y})`);
      }
    },
    [arena, pushHistoryImmediate, symmetryX, editorMode]
  );

  const handleRemoveBgStampAt = useCallback(
    (x: number, y: number) => {
      let removedName: string | null = null;
      pushHistoryImmediate((prev) => {
        const cur = prev.bg_stamps ?? [];
        const hitIdx = findStampHitIndex(cur, x, y, getEffectiveTheme(prev), false);
        if (hitIdx < 0) return prev;
        const res = removeStampAtIndex(prev, hitIdx);
        removedName = res.label;
        return res.next;
      });
      if (removedName) setStatusMsg(`Removed ${removedName}`);
    },
    [pushHistoryImmediate]
  );

  const handleFillBgStamp = useCallback(
    (x: number, y: number, stampId: string, pal: 0 | 1 | 2 | 3) => {
      const effTheme = getEffectiveTheme(arena);
      const sdef = getStampOrElement(stampId, effTheme);
      if (!sdef) return;
      const isAdvStage = editorMode === 'adventure' || arena.mode === 'adventure';
      let count = 0;
      pushHistoryImmediate((prev) => {
        const res = fillBgStampInArena(prev, x, y, stampId, pal, isAdvStage);
        count = res.placedCount;
        return res.next;
      });
      if (count > 0) {
        setStatusMsg(`Filled ${count} × ${sdef.name} (${sdef.w}×${sdef.h})`);
      } else {
        setStatusMsg(`Nothing to fill at (${x}, ${y}) with ${sdef.name}`);
      }
    },
    [arena, editorMode, pushHistoryImmediate]
  );

  const handlePaintBgRect = useCallback(
    (x0: number, y0: number, x1: number, y1: number, stampId: string, pal: 0 | 1 | 2 | 3) => {
      const effTheme = getEffectiveTheme(arena);
      const sdef = getStampOrElement(stampId, effTheme);
      if (!sdef) return;
      const isAdvStage = editorMode === 'adventure' || arena.mode === 'adventure';
      let count = 0;
      pushHistoryImmediate((prev) => {
        const res = paintBgRectInArena(prev, x0, y0, x1, y1, stampId, pal, isAdvStage);
        count = res.placedCount;
        return res.next;
      });
      if (count > 0) {
        setStatusMsg(`Rect-filled ${count} × ${sdef.name} (${Math.abs(x1 - x0) + 1}×${Math.abs(y1 - y0) + 1})`);
      }
    },
    [arena, editorMode, pushHistoryImmediate]
  );

  const handleEraseBoxSelection = useCallback(() => {
    if (!boxSelection) return;
    const isAdvStage = editorMode === 'adventure' || arena.mode === 'adventure';
    let summary = { tiles: 0, stamps: 0, entities: 0 };
    pushHistoryImmediate((prev) => {
      const res = eraseBoxSelection(prev, boxSelection, isAdvStage);
      summary = { tiles: res.tiles, stamps: res.stamps, entities: res.entities };
      return res.next;
    });
    setSelectedAdvTarget(null);
    setStatusMsg(
      `Erased selection: ${summary.tiles} tile(s), ${summary.stamps} element(s), ${summary.entities} entit${summary.entities === 1 ? 'y' : 'ies'}`
    );
  }, [boxSelection, editorMode, arena.mode, pushHistoryImmediate]);

  const handleMoveBoxSelection = useCallback(
    (dx: number, dy: number) => {
      if (!boxSelection || (dx === 0 && dy === 0)) return;
      const isAdvStage = editorMode === 'adventure' || arena.mode === 'adventure';
      let nextBox: BoxSelection = boxSelection;
      pushHistoryImmediate((prev) => {
        const res = moveBoxSelection(prev, boxSelection, dx, dy, isAdvStage);
        nextBox = res.nextSel;
        return res.next;
      });
      setBoxSelection(nextBox);
      setStatusMsg(`Moved selection by (${dx >= 0 ? '+' : ''}${dx}, ${dy >= 0 ? '+' : ''}${dy}) tiles`);
    },
    [boxSelection, editorMode, arena.mode, pushHistoryImmediate]
  );

  const handleCopyBoxSelection = useCallback(() => {
    if (!boxSelection) return;
    const clip = copyBoxSelection(arena, boxSelection);
    setClipboard(clip);
    const entCnt = clip.advEnemies.length + clip.advHazards.length + clip.advPickups.length;
    setStatusMsg(
      `Copied ${clip.w}×${clip.h} selection (${clip.stamps.length} element(s), ${entCnt} entit${entCnt === 1 ? 'y' : 'ies'}) — Ctrl+V to paste`
    );
  }, [arena, boxSelection]);

  const handlePasteBoxSelection = useCallback(() => {
    if (!clipboard) return;
    const isAdvStage = editorMode === 'adventure' || arena.mode === 'adventure';
    const destX = hoverPos ? hoverPos.x : boxSelection ? Math.min((arena.rows[0]?.length || ARENA_COLS) - clipboard.w, boxSelection.x0 + 2) : 2;
    const destY = hoverPos ? hoverPos.y : boxSelection ? boxSelection.y0 : 2;
    let nextBox: BoxSelection = { x0: destX, y0: destY, x1: destX + clipboard.w - 1, y1: destY + clipboard.h - 1 };
    pushHistoryImmediate((prev) => {
      const res = pasteClipboardAt(prev, clipboard, destX, destY, isAdvStage);
      nextBox = res.nextSel;
      return res.next;
    });
    setBoxSelection(nextBox);
    setActiveTool('select');
    setStatusMsg(`Pasted ${clipboard.w}×${clipboard.h} group at (${nextBox.x0}, ${nextBox.y0}) — drag to reposition`);
  }, [clipboard, editorMode, arena.mode, arena.rows, hoverPos, boxSelection, pushHistoryImmediate]);

  const handleDuplicateBoxSelection = useCallback(() => {
    if (!boxSelection) return;
    const clip = copyBoxSelection(arena, boxSelection);
    setClipboard(clip);
    const isAdvStage = editorMode === 'adventure' || arena.mode === 'adventure';
    const cols = arena.rows[0]?.length || ARENA_COLS;
    const destX = boxSelection.x1 + 1 + clip.w <= cols ? boxSelection.x1 + 1 : Math.min(cols - clip.w, boxSelection.x0 + 2);
    const destY = boxSelection.y0;
    let nextBox: BoxSelection = boxSelection;
    pushHistoryImmediate((prev) => {
      const res = pasteClipboardAt(prev, clip, destX, destY, isAdvStage);
      nextBox = res.nextSel;
      return res.next;
    });
    setBoxSelection(nextBox);
    setStatusMsg(`Duplicated ${clip.w}×${clip.h} group to (${nextBox.x0}, ${nextBox.y0}) — drag to move`);
  }, [arena, boxSelection, editorMode, pushHistoryImmediate]);

  const handleFillBoxSelection = useCallback(() => {
    if (!boxSelection) return;
    if (activeLayer === 'background') {
      handlePaintBgRect(
        boxSelection.x0,
        boxSelection.y0,
        boxSelection.x1,
        boxSelection.y1,
        selectedStampId,
        selectedStampPal
      );
      return;
    }
    beginStroke();
    paintRect(boxSelection.x0, boxSelection.y0, boxSelection.x1, boxSelection.y1, selectedTileChar);
    setStatusMsg(
      `Filled ${boxSelection.x1 - boxSelection.x0 + 1}×${boxSelection.y1 - boxSelection.y0 + 1} selection with '${selectedTileChar}'`
    );
  }, [
    boxSelection,
    activeLayer,
    handlePaintBgRect,
    selectedStampId,
    selectedStampPal,
    beginStroke,
    paintRect,
    selectedTileChar,
  ]);

  const handleEraseCell = useCallback(
    (x: number, y: number, layer: EditLayer) => {
      let erased = false;
      setArena((prev) => {
        const effTheme = getEffectiveTheme(prev);
        const curStamps = prev.bg_stamps ?? [];
        const row = prev.rows[y];
        const hasTerrainChar = Boolean(row && x >= 0 && x < row.length && row[x] !== '.');

        if (layer === 'background') {
          const hitIdx = findStampHitIndex(curStamps, x, y, effTheme, false);
          if (hitIdx >= 0) {
            erased = true;
            return removeStampAtIndex(prev, hitIdx).next;
          }
          if (!hasTerrainChar) return prev;
        } else {
          // Prefer removing any foreground custom element covering (x, y); only remove decor if terrain is already empty
          const fgHitIdx = findStampHitIndex(curStamps, x, y, effTheme, true);
          const fgDef = fgHitIdx >= 0 ? getStampOrElement(curStamps[fgHitIdx].stamp, effTheme) : null;
          if (fgHitIdx >= 0 && fgDef && fgDef.role !== 'decor') {
            erased = true;
            let next = removeStampAtIndex(prev, fgHitIdx).next;
            const r2 = next.rows[y];
            if (r2 && x >= 0 && x < r2.length && r2[x] !== '.') {
              const nr = [...next.rows];
              nr[y] = r2.slice(0, x) + '.' + r2.slice(x + 1);
              next = { ...next, rows: nr };
            }
            return next;
          }
          if (!hasTerrainChar) {
            const bgHitIdx = findStampHitIndex(curStamps, x, y, effTheme, false);
            if (bgHitIdx >= 0) {
              erased = true;
              return removeStampAtIndex(prev, bgHitIdx).next;
            }
            return prev;
          }
        }

        if (!hasTerrainChar || !row) return prev;
        erased = true;
        const nextRows = [...prev.rows];
        nextRows[y] = row.slice(0, x) + '.' + row.slice(x + 1);
        return { ...prev, rows: nextRows };
      });
      if (erased) {
        setIsDirty(true);
      } else if (editorMode === 'adventure' && arena.auto_scenery !== false) {
        setStatusMsg('Empty sky cell — turn off "🌲 Auto-Scenery" in Inspector to disable procedural mountains, forests & background props');
      }
    },
    [editorMode, arena.auto_scenery]
  );

  const handleRemoveAdvEnemy = useCallback(
    (idx: number) => {
      const target = (arena.adv_enemies ?? [])[idx];
      pushHistoryImmediate((prev) => ({
        ...prev,
        adv_enemies: (prev.adv_enemies ?? []).filter((_, i) => i !== idx),
      }));
      setSelectedAdvTarget((cur) => (cur?.category === 'enemy' ? null : cur));
      setStatusMsg(`Deleted Enemy #${idx + 1}${target?.label ? ` (${target.label})` : ''}`);
    },
    [arena.adv_enemies, pushHistoryImmediate]
  );

  const handleRemoveAdvHazard = useCallback(
    (idx: number) => {
      const target = (arena.adv_hazards ?? [])[idx];
      pushHistoryImmediate((prev) => ({
        ...prev,
        adv_hazards: (prev.adv_hazards ?? []).filter((_, i) => i !== idx),
      }));
      setSelectedAdvTarget((cur) => (cur?.category === 'hazard' ? null : cur));
      setStatusMsg(`Deleted Hazard #${idx + 1}${target?.label ? ` (${target.label})` : ''}`);
    },
    [arena.adv_hazards, pushHistoryImmediate]
  );

  const handleRemoveAdvPickup = useCallback(
    (idx: number) => {
      const target = (arena.adv_pickups ?? [])[idx];
      pushHistoryImmediate((prev) => ({
        ...prev,
        adv_pickups: (prev.adv_pickups ?? []).filter((_, i) => i !== idx),
      }));
      setSelectedAdvTarget((cur) => (cur?.category === 'pickup' ? null : cur));
      setStatusMsg(`Deleted Pickup #${idx + 1}${target?.label ? ` (${target.label})` : ''}`);
    },
    [arena.adv_pickups, pushHistoryImmediate]
  );

  const handleAddAdvEntity = useCallback(
    (brush: AdvEntityBrush, nesX: number, nesY: number) => {
      const maxPx = (arena.rows[0]?.length || ARENA_COLS) * 8;
      if (brush.category === 'enemy') {
        const cur = arena.adv_enemies ?? [];
        if (cur.length >= MAX_ADV_ENEMIES) {
          setStatusMsg(`Enemy limit reached (${MAX_ADV_ENEMIES}/${MAX_ADV_ENEMIES}) — delete one first`);
          return;
        }
        const en = createAdvEnemy(brush.kind, nesX, nesY, maxPx);
        pushHistoryImmediate((prev) => ({
          ...prev,
          adv_enemies: [...(prev.adv_enemies ?? []), en],
        }));
        setSelectedAdvTarget({ category: 'enemy', index: cur.length });
        setStatusMsg(`Placed ${en.label} at (${nesX}, ${nesY})`);
        return;
      }
      if (brush.category === 'hazard') {
        const cur = arena.adv_hazards ?? [];
        if (cur.length >= MAX_ADV_HAZARDS) {
          setStatusMsg(`Hazard limit reached (${MAX_ADV_HAZARDS}/${MAX_ADV_HAZARDS}) — delete one first`);
          return;
        }
        const maxPy = ((arena.rows.length || ARENA_ROWS) + ARENA_ROW_OFF) * 8 - 8;
        const hz = createAdvHazard(brush.kind, nesX, nesY, maxPx, maxPy);
        pushHistoryImmediate((prev) => ({
          ...prev,
          adv_hazards: [...(prev.adv_hazards ?? []), hz],
        }));
        setSelectedAdvTarget({ category: 'hazard', index: cur.length });
        setStatusMsg(`Placed ${hz.label} at (${nesX}, ${nesY})`);
        return;
      }
      const cur = arena.adv_pickups ?? [];
      if (cur.length >= MAX_ADV_PUPS) {
        setStatusMsg(`Pickup limit reached (${MAX_ADV_PUPS}/${MAX_ADV_PUPS}) — delete one first`);
        return;
      }
      const pu = createAdvPickup(brush.kind, nesX, nesY);
      pushHistoryImmediate((prev) => ({
        ...prev,
        adv_pickups: [...(prev.adv_pickups ?? []), pu],
      }));
      setSelectedAdvTarget({ category: 'pickup', index: cur.length });
      setStatusMsg(`Placed ${pu.label} at (${nesX}, ${nesY})`);
    },
    [arena.rows, arena.adv_enemies, arena.adv_hazards, arena.adv_pickups, pushHistoryImmediate]
  );

  const handleMoveAdvEntity = useCallback(
    (category: AdvEntityCategory, index: number, nesX: number, nesY: number) => {
      setArena((prev) => {
        const maxPx = (prev.rows[0]?.length || ARENA_COLS) * 8;
        const maxPy = ((prev.rows.length || ARENA_ROWS) + ARENA_ROW_OFF) * 8 - 8;
        if (category === 'enemy') {
          const list = prev.adv_enemies ?? [];
          if (!list[index]) return prev;
          const next = list.map((en, i) => {
            if (i !== index) return en;
            if (en.kind === 2 && en.vx === 0) {
              // Vertical guide bat: minx/maxx store Y patrol bounds
              if (en.maxx > en.minx) {
                const dy = nesY - en.y;
                const span = en.maxx - en.minx;
                const miny = Math.max(ARENA_ROW_OFF * 8, Math.min(maxPy - span, en.minx + dy));
                const maxy = Math.min(maxPy, miny + span);
                return { ...en, x: nesX, y: nesY, minx: miny, maxx: maxy };
              }
              return { ...en, x: nesX, y: nesY };
            }
            if (en.maxx > en.minx) {
              const dx = nesX - en.x;
              const span = en.maxx - en.minx;
              const minx = Math.max(8, Math.min(Math.max(8, maxPx - 16 - span), en.minx + dx));
              const maxx = Math.min(Math.max(minx + 8, maxPx - 16), minx + span);
              return { ...en, x: nesX, y: nesY, minx, maxx };
            }
            return { ...en, x: nesX, y: nesY };
          });
          return { ...prev, adv_enemies: next };
        }
        if (category === 'hazard') {
          const list = prev.adv_hazards ?? [];
          if (!list[index]) return prev;
          const next = list.map((hz, i) => {
            if (i !== index) return hz;
            if (hz.kind === 2) {
              return { ...hz, minx: nesX, y: nesY };
            }
            if (hz.kind === 6) {
              // Geyser: minx stores plume height in tiles (3..6), preserve it!
              return { ...hz, x: nesX, y: nesY };
            }
            if (hz.kind === 3 || hz.kind === 5) {
              const dy = nesY - hz.y;
              const maxPy = (prev.rows.length + ARENA_ROW_OFF) * 8 - 8;
              const defHalf = hz.kind === 5 ? 48 : 32;
              const span = hz.maxx > hz.minx ? hz.maxx - hz.minx : defHalf * 2;
              const miny = Math.max(24, Math.min(Math.max(24, maxPy - span), (hz.maxx > hz.minx ? hz.minx + dy : nesY - defHalf)));
              const maxy = Math.min(maxPy, Math.max(miny + 8, miny + span));
              return { ...hz, x: nesX, y: nesY, minx: miny, maxx: maxy };
            }
            const dx = nesX - hz.x;
            const span = hz.maxx > hz.minx ? hz.maxx - hz.minx : 64;
            const minx = Math.max(8, Math.min(Math.max(8, maxPx - 16 - span), (hz.maxx > hz.minx ? hz.minx + dx : nesX - 32)));
            const maxx = Math.min(Math.max(minx + 8, maxPx - 16), minx + span);
            return { ...hz, x: nesX, y: nesY, minx, maxx };
          });
          return { ...prev, adv_hazards: next };
        }
        const list = prev.adv_pickups ?? [];
        if (!list[index]) return prev;
        const next = list.map((pu, i) => (i === index ? { ...pu, x: nesX, y: nesY } : pu));
        return { ...prev, adv_pickups: next };
      });
      setIsDirty(true);
    },
    []
  );

  const handleDragAdvPatrol = useCallback(
    (category: 'enemy' | 'hazard', index: number, patch: Partial<AdvEnemy> | Partial<AdvHazard>) => {
      setArena((prev) => {
        if (category === 'enemy') {
          const list = prev.adv_enemies ?? [];
          if (!list[index]) return prev;
          return {
            ...prev,
            adv_enemies: list.map((en, i) => (i === index ? { ...en, ...(patch as Partial<AdvEnemy>) } : en)),
          };
        }
        const list = prev.adv_hazards ?? [];
        if (!list[index]) return prev;
        return {
          ...prev,
          adv_hazards: list.map((hz, i) => (i === index ? { ...hz, ...(patch as Partial<AdvHazard>) } : hz)),
        };
      });
      setIsDirty(true);
    },
    []
  );

  const handleUpdateAdvEnemy = useCallback(
    (idx: number, patch: Partial<AdvEnemy>) => {
      pushHistoryImmediate((prev) => ({
        ...prev,
        adv_enemies: (prev.adv_enemies ?? []).map((en, i) => (i === idx ? { ...en, ...patch } : en)),
      }));
    },
    [pushHistoryImmediate]
  );

  const handleUpdateAdvHazard = useCallback(
    (idx: number, patch: Partial<AdvHazard>) => {
      pushHistoryImmediate((prev) => ({
        ...prev,
        adv_hazards: (prev.adv_hazards ?? []).map((hz, i) => (i === idx ? { ...hz, ...patch } : hz)),
      }));
    },
    [pushHistoryImmediate]
  );

  const handleUpdateAdvPickup = useCallback(
    (idx: number, patch: Partial<AdvPickup>) => {
      pushHistoryImmediate((prev) => ({
        ...prev,
        adv_pickups: (prev.adv_pickups ?? []).map((pu, i) => (i === idx ? { ...pu, ...patch } : pu)),
      }));
    },
    [pushHistoryImmediate]
  );

  const handleEraseEntityAt = useCallback(
    (nesX: number, nesY: number): boolean => {
      if (editorMode === 'adventure') {
        const pickups = arena.adv_pickups ?? [];
        for (let i = pickups.length - 1; i >= 0; i--) {
          const pu = pickups[i];
          if (nesX >= pu.x - 3 && nesX <= pu.x + 11 && nesY >= pu.y - 6 && nesY <= pu.y + 11) {
            handleRemoveAdvPickup(i);
            return true;
          }
        }
        const hazards = arena.adv_hazards ?? [];
        for (let i = hazards.length - 1; i >= 0; i--) {
          const hz = hazards[i];
          if (hz.kind === 4 || hz.kind === 5) {
            if (nesX >= hz.x - 2 && nesX <= hz.x + 26 && nesY >= hz.y - 4 && nesY <= hz.y + 12) {
              handleRemoveAdvHazard(i);
              return true;
            }
            continue;
          }
          const hx = hz.kind === 2 ? hz.minx : hz.x;
          const hy = hz.y;
          if (Math.abs(nesX - hx) <= 9 && Math.abs(nesY - hy) <= 9) {
            handleRemoveAdvHazard(i);
            return true;
          }
        }
        const enemies = arena.adv_enemies ?? [];
        for (let i = enemies.length - 1; i >= 0; i--) {
          const en = enemies[i];
          if (nesX >= en.x - 3 && nesX <= en.x + 13 && nesY >= en.y - 6 && nesY <= en.y + 13) {
            handleRemoveAdvEnemy(i);
            return true;
          }
        }
        return false;
      }

      if (editorMode === 'multiplayer' || editorMode === 'trials') {
        const hazards = arena.hazards ?? [];
        for (let i = hazards.length - 1; i >= 0; i--) {
          const h = hazards[i];
          const hx = h.x;
          const hy = h.y + ARENA_ROW_OFF * 8;
          if (nesX >= hx - 3 && nesX <= hx + 11 && nesY >= hy - 6 && nesY <= hy + 11) {
            pushHistoryImmediate((prev) => ({
              ...prev,
              hazards: prev.hazards.filter((_, idx) => idx !== i),
            }));
            setStatusMsg(`Deleted Moving Shuriken #${i + 1}`);
            return true;
          }
        }
      }
      return false;
    },
    [
      editorMode,
      arena.adv_pickups,
      arena.adv_hazards,
      arena.adv_enemies,
      arena.hazards,
      handleRemoveAdvPickup,
      handleRemoveAdvHazard,
      handleRemoveAdvEnemy,
      pushHistoryImmediate,
    ]
  );

  const handleShiftGround = useCallback(
    (dy: number) => {
      if (!groundSelection || dy === 0) return;
      const steps = Math.abs(dy);
      const dir = dy < 0 ? -1 : 1; // -1 = raise (up), +1 = lower (down)
      const isAdvMode = editorMode === 'adventure';

      pushHistoryImmediate((prev) => {
        const gCols = prev.rows[0]?.length || ARENA_COLS;
        const gRows = prev.rows.length || ARENA_ROWS;
        const c0 = Math.max(0, Math.min(gCols - 1, groundSelection.c0));
        const c1 = Math.max(0, Math.min(gCols - 1, groundSelection.c1));

        // Build target column set (plus horizontal mirror if Symmetry X in multiplayer)
        const colSet = new Set<number>();
        for (let x = c0; x <= c1; x++) {
          colSet.add(x);
          if (symmetryX && !isAdvMode) colSet.add(gCols - 1 - x);
        }
        const cols = Array.from(colSet).sort((a, b) => a - b);

        const GROUND_CHARS = new Set(['#', '%', '=', 'I']);
        const RIDER_CHARS = new Set(['S', '^', 'L', 'T', 'M', 'R', 'P', 'B', 'F', 'W', '*']);
        const effTheme = getEffectiveTheme(prev);
        const themeDef = THEME_BY_ID.get(effTheme);

        // Detect whether this selection uses ASCII terrain rows or custom-element bg_stamps for ground
        let hasAsciiInCols = false;
        for (const x of cols) {
          for (let r = 0; r < gRows; r++) {
            if (GROUND_CHARS.has(prev.rows[r]?.[x] ?? '.')) {
              hasAsciiInCols = true;
              break;
            }
          }
          if (hasAsciiInCols) break;
        }
        const isSolidGroundStamp = (st: BgStampPlacement): boolean => {
          const def = getStampOrElement(st.stamp, effTheme);
          return Boolean(def?.role && (def.role === 'solid' || def.role === 'slope_l' || def.role === 'slope_r'));
        };
        const hasStampGroundInCols = (prev.bg_stamps ?? []).some((st) => {
          if (!isSolidGroundStamp(st)) return false;
          const def = getStampOrElement(st.stamp, effTheme);
          const w = def?.w ?? 1;
          for (let dx = 0; dx < w; dx++) {
            if (colSet.has(st.x + dx)) return true;
          }
          return false;
        });
        const useStampGround = !hasAsciiInCols && hasStampGroundInCols;

        const grid = prev.rows.map((r) => r.split(''));
        let stamps: BgStampPlacement[] = (prev.bg_stamps ?? []).map((s) => ({ ...s }));
        let spawns = prev.spawns.map((sp) => ({ ...sp }));
        let advEnemies = (prev.adv_enemies ?? []).map((en) => ({ ...en }));
        let advPickups = (prev.adv_pickups ?? []).map((pu) => ({ ...pu }));

        const fillStampId = themeDef?.elements?.some((e) => e.id === 'earth_speckled')
          ? 'el:earth_speckled'
          : themeDef?.elements?.find((e) => e.role === 'solid' && e.w === 1 && e.h === 1)
            ? `el:${themeDef.elements.find((e) => e.role === 'solid' && e.w === 1 && e.h === 1)!.id}`
            : null;
        const fillStampPal: 0 | 1 | 2 | 3 =
          themeDef?.elements?.find((e) => `el:${e.id}` === fillStampId)?.defaultPal ?? 1;

        for (let s = 0; s < steps; s++) {
          if (!useStampGround) {
            // ASCII terrain mode: extrude new ground tiles from below (dir=-1) or lower ground down (dir=+1)
            for (const x of cols) {
              // Find continuous ground mass touching bottom row (gRows - 1)
              let topGnd = gRows;
              if (GROUND_CHARS.has(grid[gRows - 1][x])) {
                topGnd = gRows - 1;
                while (topGnd > 0 && GROUND_CHARS.has(grid[topGnd - 1][x])) {
                  topGnd--;
                }
              }
              // Include riders stacked immediately on top of topGnd (springs, spikes, torii, etc.)
              let riderTop = topGnd;
              while (riderTop > 0 && RIDER_CHARS.has(grid[riderTop - 1][x])) {
                riderTop--;
              }

              if (dir === -1) {
                // Raise by 1 tile from below
                if (topGnd === gRows) {
                  // Pit column: a fresh '#' ground tile rises from the bottom!
                  grid[gRows - 1][x] = '#';
                } else if (riderTop > 1) {
                  const origTopChar = grid[topGnd][x];
                  for (let r = riderTop; r < gRows; r++) {
                    grid[r - 1][x] = grid[r][x];
                  }
                  // Keep crisp ground cap '#' on surface, '%' fill beneath it and at bottom
                  if (origTopChar === '#' || origTopChar === '%') {
                    grid[topGnd - 1][x] = '#';
                    if (topGnd < gRows) grid[topGnd][x] = '%';
                  }
                  grid[gRows - 1][x] = '%';
                }
              } else {
                // Lower by 1 tile
                if (topGnd < gRows) {
                  for (let r = gRows - 1; r > riderTop; r--) {
                    grid[r][x] = grid[r - 1][x];
                  }
                  grid[riderTop][x] = '.';
                  // Ensure the newly lowered surface stays '#' if it was '%'
                  if (topGnd + 1 < gRows && grid[topGnd + 1][x] === '%') {
                    grid[topGnd + 1][x] = '#';
                  }
                }
              }
            }
          } else {
            // Custom-stamp terrain mode (e.g., Stage 1 Z1)
            const nextStamps: BgStampPlacement[] = [];
            const coveredBottom = new Set<number>();
            for (const st of stamps) {
              if (!isSolidGroundStamp(st)) {
                nextStamps.push(st);
                continue;
              }
              const def = getStampOrElement(st.stamp, effTheme);
              const w = def?.w ?? 1;
              const h = def?.h ?? 1;
              let overlaps = false;
              for (let dx = 0; dx < w; dx++) {
                if (colSet.has(st.x + dx)) {
                  overlaps = true;
                  break;
                }
              }
              if (!overlaps) {
                nextStamps.push(st);
                continue;
              }
              const ny = st.y + dir;
              if (dir === -1) {
                if (ny >= 1) {
                  const moved = { ...st, y: ny };
                  nextStamps.push(moved);
                  if (moved.y + h > gRows - 1) {
                    for (let dx = 0; dx < w; dx++) coveredBottom.add(moved.x + dx);
                  }
                } else {
                  nextStamps.push(st);
                  if (st.y + h > gRows - 1) {
                    for (let dx = 0; dx < w; dx++) coveredBottom.add(st.x + dx);
                  }
                }
              } else {
                if (ny < gRows) {
                  nextStamps.push({ ...st, y: ny });
                }
              }
            }
            // Extrude fresh ground fill tiles from below for any uncovered bottom columns when raising
            if (dir === -1 && fillStampId) {
              for (const x of cols) {
                if (!coveredBottom.has(x)) {
                  nextStamps.push({ stamp: fillStampId, x, y: gRows - 1, pal: fillStampPal });
                }
              }
            }
            stamps = nextStamps;
          }

          // Move foreground landmarks resting on the selected columns (cherry trees, torii, ladders — skip sky clouds & pit water)
          stamps = stamps.map((st) => {
            if (isSolidGroundStamp(st)) return st;
            if (st.stamp.includes('cloud') || st.stamp.includes('water') || st.stamp.includes('btn') || st.stamp.includes('dpad') || st.stamp.includes('tut_') || st.stamp.includes('spider')) {
              return st;
            }
            const def = getStampOrElement(st.stamp, effTheme);
            const w = def?.w ?? 1;
            const h = def?.h ?? 1;
            const cx = st.x + Math.floor(w / 2);
            if (!colSet.has(cx)) return st;
            const ny = Math.max(1, Math.min(gRows - h, st.y + dir));
            return { ...st, y: ny };
          });

          // Ride spawns, adventure enemies, and pickups vertically with the raised/lowered ground
          spawns = spawns.map((sp) =>
            colSet.has(sp.x) ? { ...sp, y: Math.max(1, Math.min(gRows - 2, sp.y + dir)) } : sp
          );
          advEnemies = advEnemies.map((en) => {
            const col = Math.floor(en.x / 8);
            if (!colSet.has(col)) return en;
            const minPy = ARENA_ROW_OFF * 8 + 8;
            const maxPy = (ARENA_ROW_OFF + gRows - 1) * 8;
            return { ...en, y: Math.max(minPy, Math.min(maxPy, en.y + dir * 8)) };
          });
          advPickups = advPickups.map((pu) => {
            const col = Math.floor(pu.x / 8);
            if (!colSet.has(col)) return pu;
            const minPy = ARENA_ROW_OFF * 8 + 8;
            const maxPy = (ARENA_ROW_OFF + gRows - 1) * 8;
            return { ...pu, y: Math.max(minPy, Math.min(maxPy, pu.y + dir * 8)) };
          });
        }

        return {
          ...prev,
          rows: grid.map((r) => r.join('')),
          bg_stamps: stamps,
          spawns,
          adv_enemies: advEnemies,
          adv_pickups: advPickups,
        };
      });

      const count = groundSelection.c1 - groundSelection.c0 + 1;
      setStatusMsg(
        `${dir < 0 ? 'Raised' : 'Lowered'} ${count} ground col${count === 1 ? '' : 's'} (${groundSelection.c0}..${groundSelection.c1}) by ${steps} tile${steps === 1 ? '' : 's'}`
      );
    },
    [groundSelection, editorMode, symmetryX, pushHistoryImmediate]
  );

  // Keyboard shortcuts (Level Editor tab only)
  useEffect(() => {
    if (activeTab !== 'level') return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (['INPUT', 'TEXTAREA', 'SELECT'].includes((e.target as HTMLElement)?.tagName)) return;
      if (e.key === 'Delete' || e.key === 'Backspace') {
        if (boxSelection) {
          e.preventDefault();
          handleEraseBoxSelection();
          return;
        }
        if (editorMode === 'adventure' && selectedAdvTarget) {
          e.preventDefault();
          if (selectedAdvTarget.category === 'enemy') handleRemoveAdvEnemy(selectedAdvTarget.index);
          else if (selectedAdvTarget.category === 'hazard') handleRemoveAdvHazard(selectedAdvTarget.index);
          else handleRemoveAdvPickup(selectedAdvTarget.index);
          return;
        }
        const hp = hoverNesPxRef.current;
        if (showEntities && hp && handleEraseEntityAt(hp.x, hp.y)) {
          e.preventDefault();
          return;
        }
        if (hoverPos && activeTool !== 'select') {
          e.preventDefault();
          beginStroke();
          handleEraseCell(hoverPos.x, hoverPos.y, activeLayer);
          return;
        }
      }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') {
        e.preventDefault();
        if (e.shiftKey) handleRedo();
        else handleUndo();
        return;
      }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'y') {
        e.preventDefault();
        handleRedo();
        return;
      }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
        e.preventDefault();
        handleSave();
        return;
      }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'c' && boxSelection) {
        e.preventDefault();
        handleCopyBoxSelection();
        return;
      }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'v' && clipboard) {
        e.preventDefault();
        handlePasteBoxSelection();
        return;
      }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'd' && boxSelection) {
        e.preventDefault();
        handleDuplicateBoxSelection();
        return;
      }
      if (e.key === 'Escape') {
        if (boxSelection) {
          e.preventDefault();
          setBoxSelection(null);
          return;
        }
        if (groundSelection) {
          e.preventDefault();
          setGroundSelection(null);
          return;
        }
        if (selectedAdvTarget) {
          e.preventDefault();
          setSelectedAdvTarget(null);
          return;
        }
      }
      if (boxSelection && ['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(e.key)) {
        e.preventDefault();
        const step = e.shiftKey ? 4 : 1;
        if (e.key === 'ArrowUp') handleMoveBoxSelection(0, -step);
        else if (e.key === 'ArrowDown') handleMoveBoxSelection(0, step);
        else if (e.key === 'ArrowLeft') handleMoveBoxSelection(-step, 0);
        else if (e.key === 'ArrowRight') handleMoveBoxSelection(step, 0);
        return;
      }
      if (groundSelection && (e.key === 'ArrowUp' || e.key === 'ArrowDown')) {
        e.preventDefault();
        const step = e.shiftKey ? 2 : 1;
        handleShiftGround(e.key === 'ArrowUp' ? -step : step);
        return;
      }
      if (e.ctrlKey || e.metaKey || e.altKey) return;
      const k = e.key.toLowerCase();
      if (k === 'v') {
        setActiveTool('select');
        setShowEntities(true);
        setGroundSelection(null);
      } else if (k === 'b') setActiveTool('brush');
      else if (k === 'e') setActiveTool('eraser');
      else if (k === 'r') {
        const slopeOrder = ['el:upward_slope', 'el:downward_slope', 'el:ceiling_slope_l', 'el:ceiling_slope_r'];
        const sIdx = activeLayer === 'background' ? slopeOrder.indexOf(selectedStampId) : -1;
        if (sIdx >= 0) {
          e.preventDefault();
          const nextId = slopeOrder[(sIdx + 1) % slopeOrder.length];
          const nextDef = getStampOrElement(nextId, getEffectiveTheme(arena));
          if (nextDef) {
            setSelectedStampId(nextId);
            setSelectedStampPal(nextDef.defaultPal);
          }
        } else {
          setActiveTool('rect');
        }
      }
      else if (k === 'g') setActiveTool('fill');
      else if (k === 'i') setActiveTool('eyedropper');
      else if (k === 'h') setActiveTool('ground');
      else if (k === 's') setSymmetryX((v) => !v);
      else {
        const hk = TILES.find((t) => t.hotkey === e.key);
        if (hk) {
          setSelectedTileChar(hk.char);
          setActiveLayer('terrain');
          if (activeTool === 'select') setActiveTool('brush');
        }
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [
    activeTab,
    activeTool,
    activeLayer,
    selectedStampId,
    arena,
    editorMode,
    showEntities,
    hoverPos,
    selectedAdvTarget,
    boxSelection,
    clipboard,
    beginStroke,
    handleEraseCell,
    handleEraseEntityAt,
    handleEraseBoxSelection,
    handleMoveBoxSelection,
    handleCopyBoxSelection,
    handlePasteBoxSelection,
    handleDuplicateBoxSelection,
    handleRemoveAdvEnemy,
    handleRemoveAdvHazard,
    handleRemoveAdvPickup,
    handleUndo,
    handleRedo,
    handleSave,
    groundSelection,
    handleShiftGround,
  ]);

  const localValidation = useMemo(() => validateArenaLocal(arena), [arena]);
  const gridCols = arena.rows[0]?.length || ARENA_COLS;
  const gridRows = arena.rows.length || ARENA_ROWS;

  const comboOptions = useMemo(() => {
    if (editorMode === 'adventure') {
      return advList.map((lvl) => ({
        value: lvl.id,
        label: `STG ${lvl.stage_idx + 1} · ${lvl.zone === 0 ? 'Z0 PORTAL' : 'Z1 BOSS'}: ${lvl.name}`,
        meta: `${lvl.width}×${lvl.height} · ${lvl.layout} · ${lvl.zone === 0 ? 'Portal' : lvl.boss}${lvl.has_override ? ' · ★ edited' : ''}`,
      }));
    }
    if (editorMode === 'trials') {
      return arenaList.map((a) => ({
        value: a.id,
        label: `TRIAL #${a.index + 1}: ${a.name}`,
        meta: `6 targets · P1 only · ${a.hazards} haz`,
      }));
    }
    if (editorMode === 'range') {
      return [
        {
          value: 'dojo',
          label: 'SHOOTING RANGE (BAMBOO DOJO)',
          meta: '6 targets · 4 cracked · 5 arrow pedestals',
        },
      ];
    }
    return arenaList.map((a) => ({
      value: a.id,
      label: `#${a.index + 1} ${a.name}`,
      meta: `${a.id}.json · ${a.hazards} haz`,
    }));
  }, [editorMode, arenaList, advList]);

  const activeLevelId = editorMode === 'adventure' ? loadedAdvId : editorMode === 'range' ? 'dojo' : loadedId;

  const hoverInfo = hoverPos ? TILE_BY_CHAR.get(arena.rows[hoverPos.y]?.[hoverPos.x] ?? '.') : null;

  return (
    <div className="app-container">
      <header className="app-header">
        <div className="header-title">
          <span className="brand-icon">🏹</span>
          <span>BOWKAI TURBO</span>
          <div className="header-tabs">
            <button
              className={`header-tab ${activeTab === 'level' ? 'active' : ''}`}
              onClick={() => setActiveTab('level')}
            >
              🗺️ Level Editor
            </button>
            <button
              className={`header-tab ${activeTab === 'tiles' ? 'active' : ''}`}
              onClick={() => setActiveTab('tiles')}
            >
              🎨 Tile Editor
            </button>
            <button
              className={`header-tab ${activeTab === 'gallery' ? 'active' : ''}`}
              onClick={() => setActiveTab('gallery')}
              title="Browse, preview, edit, or apply your imported custom tilesets & drafts"
            >
              🧩 Tilesets
            </button>
          </div>
        </div>
        {activeTab === 'level' ? (
          <div className="header-levels">
            <select
              className="select-input header-mode-select"
              value={editorMode}
              onChange={(e) => handleModeChange(e.target.value as EditorMode)}
              title="Select Game Mode"
            >
              {EDITOR_MODES.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.label}
                </option>
              ))}
            </select>
            <FilterCombo
              value={activeLevelId}
              options={comboOptions}
              onChange={handleSelectLevel}
              className="header-level-combo"
            />
          </div>
        ) : (
          <div className="header-levels">
            <button
              className="btn btn-compile"
              disabled={isCompiling}
              onClick={handleCompileRom}
              title="Build Bowkai.nes with updated CHR tiles"
            >
              {isCompiling ? '⏳ Building...' : '🔨 Compile ROM'}
            </button>
            <button
              className="btn btn-run"
              disabled={isRunning}
              onClick={handleRunGame}
              title="Launch Bowkai.nes in emulator"
            >
              {isRunning ? '⏳ Launching...' : '▶ Play'}
            </button>
          </div>
        )}
      </header>

      {activeTab === 'gallery' ? (
        <TilesetGallery
          activeThemeId={getEffectiveTheme(arena)}
          assetRev={assetRev}
          onBuildNew={() => openTilesetWizard()}
          onEditTileset={(tid, elId) => openTilesetWizard(tid, elId)}
          onUseInLevel={(tid, defaultSky) => {
            pushHistoryImmediate((prev) => ({
              ...prev,
              theme: tid,
              sky: prev.theme === tid ? prev.sky ?? defaultSky : defaultSky,
            }));
            setActiveLayer('background');
            setActiveTab('level');
            setStatusMsg(`Switched active level to tileset '${tid}'`);
          }}
          onOpenChrEditor={(tid) => {
            setTileEditorTheme(tid);
            setActiveTab('tiles');
          }}
          onThemesChanged={(updatedThemes) => {
            syncBgThemes(updatedThemes);
          }}
        />
      ) : activeTab === 'tiles' ? (
        <TileEditor
          initialTheme={tileEditorTheme ?? getEffectiveTheme(arena)}
          assetRev={assetRev}
          onAssetsUpdated={(msg) => {
            setAssetRev((r) => r + 1);
            setStatusMsg(msg);
          }}
          onNewTileset={() => openTilesetWizard()}
          onEditGroupedTileset={(tid) => openTilesetWizard(tid)}
        />
      ) : (
        <>
          <Toolbar
        activeTool={activeTool}
        onSelectTool={(t) => {
          if (t === 'select') {
            setShowEntities(true);
            setGroundSelection(null);
            setActiveTool('select');
            setStatusMsg('Select tool: click an entity to edit, or drag a rectangle to move / erase / copy / fill groups');
            return;
          }
          if (activeLayer !== 'background' || (t !== 'brush' && t !== 'eraser' && t !== 'rect' && t !== 'fill')) {
            if (activeLayer !== 'adv_entities' || t !== 'brush') {
              setActiveLayer('terrain');
            }
          }
          if (t !== 'ground') setGroundSelection(null);
          setActiveTool(t);
        }}
        groundSelection={groundSelection}
        onShiftGround={handleShiftGround}
        onClearGroundSelection={() => setGroundSelection(null)}
        boxSelection={boxSelection}
        hasClipboard={clipboard !== null}
        onEraseBoxSelection={handleEraseBoxSelection}
        onCopyBoxSelection={handleCopyBoxSelection}
        onPasteBoxSelection={handlePasteBoxSelection}
        onDuplicateBoxSelection={handleDuplicateBoxSelection}
        onFillBoxSelection={handleFillBoxSelection}
        onClearBoxSelection={() => setBoxSelection(null)}
        symmetryX={symmetryX}
        onToggleSymmetryX={() => setSymmetryX((v) => !v)}
        canUndo={history.length > 0}
        canRedo={redoStack.length > 0}
        onUndo={handleUndo}
        onRedo={handleRedo}
        zoom={zoom}
        onZoomChange={setZoom}
        romView={romView}
        onToggleRomView={() => setRomView((v) => !v)}
        showGrid={showGrid}
        onToggleGrid={() => setShowGrid((v) => !v)}
        showAttrGrid={showAttrGrid}
        onToggleAttrGrid={() => setShowAttrGrid((v) => !v)}
        showCollision={showCollision}
        onToggleCollision={() => setShowCollision((v) => !v)}
        onNew={() => {
          setNewIdInput(`arena_${arenaList.length + 1}`);
          setNewNameInput(`ARENA ${arenaList.length + 1}`);
          setShowNewModal(true);
        }}
        onLoadFile={async () => {
          const uploaded = await promptUploadArenaJson();
          if (uploaded && Array.isArray(uploaded.rows)) {
            setArena(uploaded);
            if (uploaded.mode === 'adventure') {
              setEditorMode('adventure');
              setLoadedAdvId(uploaded.id);
            } else {
              setEditorMode('multiplayer');
              setLoadedId(uploaded.id);
            }
            setIsDirty(true);
            setStatusMsg(`Imported ${uploaded.id}.json (unsaved — click Save to persist)`);
          }
        }}
        onSave={handleSave}
        onCompileRom={handleCompileRom}
        onRunGame={handleRunGame}
        onValidate={handleValidate}
        onDescribe={() => loadDescribe('markdown')}
        onDownload={() => downloadArenaJson(arena)}
        isCompiling={isCompiling}
        isRunning={isRunning}
        isDirty={isDirty}
      />

      <main className="studio-main">
        <aside className="left-sidebar">
          <LayerPanel
            editorMode={editorMode}
            gridCols={gridCols}
            gridRows={gridRows}
            activeLayer={activeLayer}
            onSelectLayer={(layer) => {
              setActiveLayer(layer);
              if (layer === 'spawns' || layer === 'checkpoints') {
                setShowEntities(true);
                if (activeTool === 'select' || activeTool === 'eraser' || activeTool === 'eyedropper' || activeTool === 'ground') {
                  setActiveTool('brush');
                  setGroundSelection(null);
                }
              }
            }}
            showEntities={showEntities}
            onToggleShowEntities={() => setShowEntities((v) => !v)}
            showBg={showBg}
            onToggleShowBg={() => setShowBg((v) => !v)}
            animateParallax={animateParallax}
            onToggleAnimateParallax={() => setAnimateParallax((v) => !v)}
            bgStampCount={(arena.bg_stamps ?? []).length}
            advEnemyCount={(arena.adv_enemies ?? []).length}
            advHazardCount={(arena.adv_hazards ?? []).length}
            advPickupCount={(arena.adv_pickups ?? []).length}
            advSpawnCoord={arena.spawns?.[0] ?? null}
            advCheckpointCount={
              (arena.checkpoint && arena.checkpoint[0] > 0 ? 1 : 0) +
              (arena.checkpoint2 && arena.checkpoint2[0] > 0 ? 1 : 0)
            }
            spawnCount={arena.spawns.length}
            powerupCount={arena.powerups.length}
            hazardCount={arena.hazards.length}
            selectedSlot={selectedSlot}
            onSelectSlot={setSelectedSlot}
          />
          <TilePalette
            editorMode={editorMode}
            activeLayer={activeLayer}
            theme={getEffectiveTheme(arena)}
            skyRgb={getEffectiveSkyRgb(arena)}
            assetRev={assetRev}
            selectedTileChar={selectedTileChar}
            onSelectTile={(ch) => {
              setSelectedTileChar(ch);
              setActiveLayer('terrain');
              if (activeTool === 'select' || activeTool === 'eraser' || activeTool === 'eyedropper' || activeTool === 'ground') {
                setActiveTool('brush');
                setGroundSelection(null);
              }
            }}
            onChangeTheme={(nextTheme, defaultSky) => {
              pushHistoryImmediate((prev) => ({ ...prev, theme: nextTheme, sky: defaultSky }));
            }}
            onOpenTileEditor={(th) => {
              setTileEditorTheme(th);
              setActiveTab('tiles');
            }}
            onNewTileset={() => openTilesetWizard()}
            onEditGroupedElement={(tid, elId) => openTilesetWizard(tid, elId)}
            selectedStampId={selectedStampId}
            selectedStampPal={selectedStampPal}
            onSelectStamp={(id, defaultPal) => {
              setSelectedStampId(id);
              setSelectedStampPal(defaultPal);
              setActiveLayer('background');
              if (activeTool !== 'brush' && activeTool !== 'rect' && activeTool !== 'fill') {
                setActiveTool('brush');
                setGroundSelection(null);
              }
            }}
            onSelectStampPal={setSelectedStampPal}
            selectedAdvEntity={selectedAdvEntity}
            onSelectAdvEntity={(brush) => {
              setSelectedAdvEntity(brush);
              setActiveLayer('adv_entities');
              setShowEntities(true);
              if (activeTool === 'select' || activeTool === 'eraser' || activeTool === 'eyedropper' || activeTool === 'ground') {
                setActiveTool('brush');
                setGroundSelection(null);
              }
            }}
            advEnemyCount={(arena.adv_enemies ?? []).length}
            advHazardCount={(arena.adv_hazards ?? []).length}
            advPickupCount={(arena.adv_pickups ?? []).length}
          />
        </aside>

        <section className="center-canvas-wrap">
          <ArenaCanvas
            arena={arena}
            editorMode={editorMode}
            assetRev={assetRev}
            activeTool={activeTool}
            activeLayer={activeLayer}
            selectedTileChar={selectedTileChar}
            selectedStampId={selectedStampId}
            selectedStampPal={selectedStampPal}
            selectedSlot={selectedSlot}
            symmetryX={symmetryX}
            zoom={zoom}
            romView={romView}
            showGrid={showGrid}
            showAttrGrid={showAttrGrid}
            showCollision={showCollision}
            showEntities={showEntities}
            showBg={showBg}
            animateParallax={animateParallax}
            clashes={localValidation.clashes}
            onPaintCell={paintCell}
            onPaintRect={paintRect}
            onFillCell={fillCell}
            onPickTile={(ch) => {
              setSelectedTileChar(ch);
              setActiveLayer('terrain');
              setActiveTool('brush');
              setStatusMsg(`Picked tile '${ch}' (${TILE_BY_CHAR.get(ch)?.name})`);
            }}
            onPlaceBgStamp={handlePlaceBgStamp}
            onPaintBgRect={handlePaintBgRect}
            onFillBgStamp={handleFillBgStamp}
            onRemoveBgStampAt={handleRemoveBgStampAt}
            onEraseCell={handleEraseCell}
            onMoveSpawn={moveSpawn}
            onMoveCheckpoint={moveCheckpoint}
            onSelectCheckpoint={(slot) => {
              setSelectedSlot(slot);
            }}
            onMovePowerup={movePowerup}
            onMoveHazard={moveHazard}
            onEraseEntityAt={handleEraseEntityAt}
            selectedAdvEntity={selectedAdvEntity}
            selectedAdvTarget={selectedAdvTarget}
            onSelectAdvTarget={setSelectedAdvTarget}
            onAddAdvEntity={handleAddAdvEntity}
            onMoveAdvEntity={handleMoveAdvEntity}
            onDragAdvPatrol={handleDragAdvPatrol}
            onSelectMpEntity={(layer, slot) => {
              setActiveLayer(layer);
              setSelectedSlot(slot);
            }}
            onBeginStroke={beginStroke}
            onHoverChange={setHoverPos}
            onHoverNesPxChange={(p) => {
              hoverNesPxRef.current = p;
            }}
            groundSelection={groundSelection}
            onChangeGroundSelection={setGroundSelection}
            boxSelection={boxSelection}
            onChangeBoxSelection={setBoxSelection}
            onMoveBoxSelection={handleMoveBoxSelection}
          />
        </section>

        <aside className="right-sidebar">
          <Inspector
            editorMode={editorMode}
            arena={arena}
            validation={localValidation}
            arenaList={arenaList}
            onUpdateMeta={(patch) => {
              pushHistoryImmediate((prev) => ({ ...prev, ...patch }));
            }}
            onRemoveBgStamp={(idx) =>
              pushHistoryImmediate((prev) => ({
                ...prev,
                bg_stamps: (prev.bg_stamps ?? []).filter((_, i) => i !== idx),
              }))
            }
            onCycleBgStampPal={(idx) =>
              pushHistoryImmediate((prev) => ({
                ...prev,
                bg_stamps: (prev.bg_stamps ?? []).map((s: BgStampPlacement, i: number) =>
                  i === idx ? { ...s, pal: (((s.pal + 1) & 3) as 0 | 1 | 2 | 3) } : s
                ),
              }))
            }
            onClearBgStamps={() =>
              pushHistoryImmediate((prev) => ({ ...prev, bg_stamps: [] }))
            }
            onUpdateSpawn={(idx, x, y) =>
              pushHistoryImmediate((prev) => {
                const gCols = prev.rows[0]?.length ?? ARENA_COLS;
                const gRows = prev.rows.length || ARENA_ROWS;
                const minX = prev.mode === 'adventure' ? 1 : 0;
                const cx = Math.max(minX, Math.min(gCols - 2, Math.round(x)));
                const cy = Math.max(0, Math.min(gRows - 2, Math.round(y)));
                const spawns =
                  idx < prev.spawns.length
                    ? prev.spawns.map((s, i) => (i === idx ? { ...s, x: cx, y: cy } : s))
                    : [...prev.spawns, { player: idx + 1, x: cx, y: cy }];
                return { ...prev, spawns };
              })
            }
            onSelectSpawnLayer={() => {
              setActiveLayer('spawns');
              setSelectedSlot(0);
              setShowEntities(true);
              if (activeTool === 'select' || activeTool === 'eraser' || activeTool === 'eyedropper' || activeTool === 'ground') {
                setActiveTool('brush');
                setGroundSelection(null);
              }
            }}
            onUpdateCheckpoint={(slot, x, y) =>
              pushHistoryImmediate((prev) => applyMoveCheckpoint(prev, slot, x, y))
            }
            onSelectCheckpointLayer={(slot) => {
              setActiveLayer('checkpoints');
              setSelectedSlot(slot);
              setShowEntities(true);
              if (activeTool === 'select' || activeTool === 'eraser' || activeTool === 'eyedropper' || activeTool === 'ground') {
                setActiveTool('brush');
                setGroundSelection(null);
              }
            }}
            onUpdatePowerup={(idx, x, y) =>
              pushHistoryImmediate((prev) => ({
                ...prev,
                powerups: prev.powerups.map((p, i) => (i === idx ? { x, y } : p)),
              }))
            }
            onUpdateHazard={(idx, h) =>
              pushHistoryImmediate((prev) => ({
                ...prev,
                hazards: prev.hazards.map((item, i) => (i === idx ? h : item)),
              }))
            }
            onAddHazard={() =>
              pushHistoryImmediate((prev) => {
                if (prev.hazards.length >= 2) return prev;
                const nh: MovingHazard = {
                  x: 124,
                  y: 96,
                  vx: 1,
                  vy: 0,
                  min_x: 56,
                  max_x: 192,
                  min_y: 96,
                  max_y: 96,
                };
                return { ...prev, hazards: [...prev.hazards, nh] };
              })
            }
            onRemoveHazard={(idx) =>
              pushHistoryImmediate((prev) => ({
                ...prev,
                hazards: prev.hazards.filter((_, i) => i !== idx),
              }))
            }
            onMirrorLeftToRight={() =>
              pushHistoryImmediate((prev) => ({
                ...prev,
                rows: prev.rows.map((r) => {
                  const left = r.slice(0, 16);
                  const right = left
                    .split('')
                    .reverse()
                    .map((c) => mirrorChar(c))
                    .join('');
                  return left + right;
                }),
              }))
            }
            onMirrorRightToLeft={() =>
              pushHistoryImmediate((prev) => ({
                ...prev,
                rows: prev.rows.map((r) => {
                  const right = r.slice(16, 32);
                  const left = right
                    .split('')
                    .reverse()
                    .map((c) => mirrorChar(c))
                    .join('');
                  return left + right;
                }),
              }))
            }
            onMoveInOrder={async (id, delta) => {
              const order = arenaList.map((a) => a.id);
              const idx = order.indexOf(id);
              const target = idx + delta;
              if (idx < 0 || target < 0 || target >= order.length) return;
              [order[idx], order[target]] = [order[target], order[idx]];
              const res = await reorderArenasOnServer(order);
              if (res.success) {
                await refreshList();
                setStatusMsg(`Moved '${id}' to slot #${target + 1}`);
              }
            }}
            onDeleteArena={async (id) => {
              if (!window.confirm(`Delete arena '${id}' from disk and registry?`)) return;
              const res = await deleteArenaOnServer(id);
              if (res.success) {
                await refreshList();
                const fallbackId = res.order?.[0] || 'dojo';
                await handleSelectArena(fallbackId);
                setStatusMsg(`Deleted '${id}'`);
              } else {
                setStatusMsg(`Delete failed: ${res.error}`);
              }
            }}
            onResetAdventure={handleResetAdventure}
            onRemoveAdvEnemy={handleRemoveAdvEnemy}
            onRemoveAdvHazard={handleRemoveAdvHazard}
            onRemoveAdvPickup={handleRemoveAdvPickup}
            selectedAdvTarget={selectedAdvTarget}
            onSelectAdvTarget={setSelectedAdvTarget}
            onUpdateAdvEnemy={handleUpdateAdvEnemy}
            onUpdateAdvHazard={handleUpdateAdvHazard}
            onUpdateAdvPickup={handleUpdateAdvPickup}
            onOpenAdvEntityPlacement={() => {
              setActiveLayer('adv_entities');
              setShowEntities(true);
              if (activeTool === 'eraser' || activeTool === 'eyedropper') setActiveTool('brush');
            }}
          />
        </aside>
      </main>

      <footer className="status-bar">
        <span style={{ display: 'inline-flex', alignItems: 'center', gap: 10 }}>
          <span>{statusMsg}</span>
          <button
            className={`btn-mini ${autoSaveEnabled ? 'active' : ''}`}
            onClick={() => setAutoSaveEnabled((v) => !v)}
            title="Automatically saves unsaved level edits every 60 seconds without interrupting editing"
            style={{ fontSize: 10, padding: '1px 6px' }}
          >
            {autoSaveEnabled ? '⏱️ Auto-save: 60s' : '⏱️ Auto-save: OFF'}
          </button>
        </span>
        <span>
          {hoverPos
            ? `Tile (${hoverPos.x}, ${hoverPos.y}) · Screen row ${hoverPos.y + ARENA_ROW_OFF} · Px (${hoverPos.x * 8}, ${hoverPos.y * 8}) · Attr (${hoverPos.x >> 1}, ${(hoverPos.y + ARENA_ROW_OFF) >> 1}) · '${arena.rows[hoverPos.y]?.[hoverPos.x]}' (${hoverInfo?.name}, P${hoverInfo?.pal})`
            : 'Hover canvas for tile & NES attribute coordinates'}
        </span>
      </footer>
        </>
      )}

      {/* Guided NES Tileset & Grouped Element Builder */}
      {showTilesetWizard && (
        <TilesetCreatorWizard
          initialTilesetId={wizardTarget?.tilesetId ?? null}
          initialElementId={wizardTarget?.elementId ?? null}
          onClose={() => {
            setShowTilesetWizard(false);
            setWizardTarget(null);
          }}
          onThemesChanged={(updatedThemes) => {
            syncBgThemes(updatedThemes);
            setAssetRev((r) => r + 1);
          }}
          onCreated={(newThemeId, updatedThemes) => {
            syncBgThemes(updatedThemes);
            const created = updatedThemes.find((t) => t.id === newThemeId) ?? THEME_BY_ID.get(newThemeId);
            const newSky = created?.defaultSky ?? '0x21';
            setShowTilesetWizard(false);
            setWizardTarget(null);
            setAssetRev((r) => r + 1);
            pushHistoryImmediate((prev) => ({
              ...prev,
              theme: newThemeId,
              sky: prev.theme === newThemeId ? prev.sky ?? newSky : newSky,
            }));
            if (created?.elements && created.elements.length > 0) {
              const firstEl = created.elements[0];
              setSelectedStampId(`el:${firstEl.id}`);
              setSelectedStampPal(firstEl.defaultPal);
              setActiveLayer('background');
              setActiveTool('brush');
            }
            refreshList();
            setStatusMsg(
              `Saved tileset '${created?.name ?? newThemeId}' with ${created?.elements?.length ?? 0} grouped elements — click canvas to stamp!`
            );
          }}
        />
      )}

      {/* New Arena Modal */}
      {showNewModal && (
        <div className="modal-backdrop" onClick={() => setShowNewModal(false)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <h3>Create New Multiplayer Arena</h3>
            <label className="field">
              <span>Arena ID (lowercase, e.g. bamboo_garden)</span>
              <input
                className="text-input"
                value={newIdInput}
                onChange={(e) => setNewIdInput(e.target.value.toLowerCase().replace(/[^a-z0-9_]/g, ''))}
              />
            </label>
            <label className="field" style={{ marginTop: 10 }}>
              <span>Display Name (e.g. JADE GARDEN)</span>
              <input
                className="text-input"
                value={newNameInput}
                onChange={(e) => setNewNameInput(e.target.value.toUpperCase())}
                maxLength={12}
              />
            </label>
            <div className="modal-actions">
              <button className="btn" onClick={() => setShowNewModal(false)}>
                Cancel
              </button>
              <button
                className="btn btn-primary"
                onClick={async () => {
                  const id = newIdInput.trim();
                  if (!/^[a-z][a-z0-9_]{0,23}$/.test(id)) return;
                  const blank = createBlankArena(id, newNameInput.trim() || id.toUpperCase());
                  const res = await saveArenaToServer(blank, null);
                  if (res.success) {
                    setEditorMode('multiplayer');
                    setArena(blank);
                    setLoadedId(id);
                    setIsDirty(false);
                    setHistory([]);
                    setRedoStack([]);
                    await refreshList();
                    setShowNewModal(false);
                    setStatusMsg(`Created arenas/${id}.json`);
                  } else {
                    setStatusMsg(`Failed: ${res.error}`);
                  }
                }}
              >
                Create &amp; Save
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Generic Message / Validation Modal */}
      {modalTitle && (
        <div className="modal-backdrop" onClick={() => setModalTitle(null)}>
          <div className="modal-card wide" onClick={(e) => e.stopPropagation()}>
            <h3>{modalTitle}</h3>
            <pre className="modal-pre">{modalBody}</pre>
            <div className="modal-actions">
              <button className="btn btn-primary" onClick={() => setModalTitle(null)}>
                Close
              </button>
            </div>
          </div>
        </div>
      )}

      {/* LLM Semantic Describe Modal */}
      {showDescribeModal && (
        <div className="modal-backdrop" onClick={() => setShowDescribeModal(false)}>
          <div className="modal-card wide" onClick={(e) => e.stopPropagation()}>
            <div className="row-between">
              <h3>Semantic Arena View ({arena.id})</h3>
              <div className="btn-row">
                <button
                  className={`btn btn-sm ${describeFmt === 'markdown' ? 'active' : ''}`}
                  onClick={() => loadDescribe('markdown')}
                >
                  Markdown
                </button>
                <button
                  className={`btn btn-sm ${describeFmt === 'json' ? 'active' : ''}`}
                  onClick={() => loadDescribe('json')}
                >
                  JSON
                </button>
              </div>
            </div>
            <pre className="modal-pre">{modalBody}</pre>
            <div className="modal-actions">
              <button className="btn btn-primary" onClick={() => setShowDescribeModal(false)}>
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default App;
