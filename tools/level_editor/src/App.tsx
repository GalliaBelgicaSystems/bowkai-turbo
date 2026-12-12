import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import './App.css';
import {
  ARENA_COLS,
  ARENA_ROW_OFF,
  ARENA_ROWS,
  ArenaData,
  BgStampPlacement,
  MAX_BG_STAMPS,
  MovingHazard,
  STAMP_BY_ID,
  TILE_BY_CHAR,
  TILES,
  createBlankArena,
  getEffectiveSkyRgb,
  getEffectiveTheme,
  mirrorChar,
  validateArenaLocal,
} from './model/Arena';
import {
  ArenaListItem,
  compileRomRemote,
  deleteArenaOnServer,
  describeArenaRemote,
  downloadArenaJson,
  fetchArenaData,
  fetchArenaList,
  promptUploadArenaJson,
  reorderArenasOnServer,
  runGameRemote,
  saveArenaToServer,
  validateArenaRemote,
} from './io/api';
import { FilterCombo } from './components/FilterCombo';
import { Toolbar, ToolType } from './components/Toolbar';
import { EditLayer, LayerPanel } from './components/LayerPanel';
import { TilePalette } from './components/TilePalette';
import { ArenaCanvas } from './components/ArenaCanvas';
import { Inspector } from './components/Inspector';
import dojoData from '../../../arenas/dojo.json';

function cloneArena(a: ArenaData): ArenaData {
  return JSON.parse(JSON.stringify(a));
}

export const App: React.FC = () => {
  const [arena, setArena] = useState<ArenaData>(() => cloneArena(dojoData as ArenaData));
  const [loadedId, setLoadedId] = useState<string>('dojo');
  const [arenaList, setArenaList] = useState<ArenaListItem[]>([
    { id: 'dojo', name: 'BAMBOO DOJO', index: 0, hazards: 0 },
  ]);
  const [isDirty, setIsDirty] = useState(false);

  const [activeTool, setActiveTool] = useState<ToolType>('brush');
  const [activeLayer, setActiveLayer] = useState<EditLayer>('terrain');
  const [selectedTileChar, setSelectedTileChar] = useState<string>('#');
  const [selectedStampId, setSelectedStampId] = useState<string>('cloud_lg');
  const [selectedStampPal, setSelectedStampPal] = useState<0 | 1 | 2 | 3>(2);
  const [selectedSlot, setSelectedSlot] = useState<number>(0);
  const [symmetryX, setSymmetryX] = useState<boolean>(true);
  const [zoom, setZoom] = useState<number>(3);
  const [showGrid, setShowGrid] = useState<boolean>(true);
  const [showAttrGrid, setShowAttrGrid] = useState<boolean>(true);
  const [showCollision, setShowCollision] = useState<boolean>(false);
  const [showEntities, setShowEntities] = useState<boolean>(true);
  const [showBg, setShowBg] = useState<boolean>(true);
  const [animateParallax, setAnimateParallax] = useState<boolean>(true);
  const [hoverPos, setHoverPos] = useState<{ x: number; y: number } | null>(null);

  const [history, setHistory] = useState<ArenaData[]>([]);
  const [redoStack, setRedoStack] = useState<ArenaData[]>([]);

  const [isCompiling, setIsCompiling] = useState(false);
  const [isRunning, setIsRunning] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string>('Ready');

  // Modals
  const [showNewModal, setShowNewModal] = useState(false);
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

  const handleSave = useCallback(async () => {
    try {
      const res = await saveArenaToServer(arena, loadedId);
      if (res.success) {
        setLoadedId(arena.id);
        setIsDirty(false);
        await refreshList();
        setStatusMsg(`Saved ${res.path}`);
      } else {
        setStatusMsg(`Save failed: ${res.error}`);
      }
    } catch (err: any) {
      setStatusMsg(`Save error: ${err.message}`);
    }
  }, [arena, loadedId, refreshList]);

  const handleCompileRom = async () => {
    setIsCompiling(true);
    setStatusMsg('Saving, compiling arenas, and building Bowkai.nes...');
    try {
      if (isDirty) {
        await saveArenaToServer(arena, loadedId);
        setLoadedId(arena.id);
        setIsDirty(false);
        await refreshList();
      }
      const res = await compileRomRemote();
      if (res.success) {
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
        await saveArenaToServer(arena, loadedId);
        setLoadedId(arena.id);
        setIsDirty(false);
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
    const res = await describeArenaRemote(arena, fmt);
    if (res.success) {
      setModalBody(res.output || '');
    } else {
      setModalBody(`Error: ${res.error}`);
    }
  };

  // Painting mutators
  const paintCell = useCallback((x: number, y: number, ch: string) => {
    setArena((prev) => {
      const row = prev.rows[y];
      if (!row || row[x] === ch) return prev;
      const nextRows = [...prev.rows];
      nextRows[y] = row.slice(0, x) + ch + row.slice(x + 1);
      return { ...prev, rows: nextRows };
    });
    setIsDirty(true);
  }, []);

  const paintRect = useCallback((x0: number, y0: number, x1: number, y1: number, ch: string) => {
    const minX = Math.max(0, Math.min(x0, x1));
    const maxX = Math.min(ARENA_COLS - 1, Math.max(x0, x1));
    const minY = Math.max(0, Math.min(y0, y1));
    const maxY = Math.min(ARENA_ROWS - 1, Math.max(y0, y1));
    setArena((prev) => {
      const nextRows = [...prev.rows];
      for (let r = minY; r <= maxY; r++) {
        const span = ch.repeat(maxX - minX + 1);
        nextRows[r] = nextRows[r].slice(0, minX) + span + nextRows[r].slice(maxX + 1);
      }
      return { ...prev, rows: nextRows };
    });
    setIsDirty(true);
  }, []);

  const fillCell = useCallback((sx: number, sy: number, newCh: string) => {
    setArena((prev) => {
      const target = prev.rows[sy]?.[sx];
      if (!target || target === newCh) return prev;
      const grid = prev.rows.map((r) => r.split(''));
      const queue: Array<[number, number]> = [[sx, sy]];
      while (queue.length > 0) {
        const [x, y] = queue.pop()!;
        if (x < 0 || x >= ARENA_COLS || y < 0 || y >= ARENA_ROWS) continue;
        if (grid[y][x] !== target) continue;
        grid[y][x] = newCh;
        queue.push([x + 1, y], [x - 1, y], [x, y + 1], [x, y - 1]);
      }
      return { ...prev, rows: grid.map((r) => r.join('')) };
    });
    setIsDirty(true);
  }, []);

  const moveSpawn = useCallback((slot: number, x: number, y: number) => {
    setArena((prev) => {
      const spawns = prev.spawns.map((s, i) => (i === slot ? { ...s, x, y } : s));
      return { ...prev, spawns };
    });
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

  const handlePlaceBgStamp = useCallback(
    (stampId: string, x: number, y: number, pal: 0 | 1 | 2 | 3) => {
      const sdef = STAMP_BY_ID.get(stampId);
      if (!sdef) return;
      pushHistoryImmediate((prev) => {
        const nextTheme = prev.theme && prev.theme !== 'classic' ? prev.theme : 'japan';
        const nextSky = prev.sky ?? (nextTheme === 'japan' ? '0x21' : undefined);
        const cur = [...(prev.bg_stamps ?? [])];
        const addOne = (px: number, py: number) => {
          if (cur.length >= MAX_BG_STAMPS) return;
          const dup = cur.findIndex((s) => s.stamp === stampId && s.x === px && s.y === py);
          if (dup >= 0) {
            cur[dup] = { stamp: stampId, x: px, y: py, pal };
          } else {
            cur.push({ stamp: stampId, x: px, y: py, pal });
          }
        };
        addOne(x, y);
        if (symmetryX) {
          const mx = ARENA_COLS - sdef.w - x;
          if (mx !== x && mx >= 0 && mx + sdef.w <= ARENA_COLS) {
            addOne(mx, y);
          }
        }
        return {
          ...prev,
          theme: nextTheme,
          ...(nextSky ? { sky: nextSky } : {}),
          bg_stamps: cur,
        };
      });
      setStatusMsg(`Placed ${sdef.name} at (${x}, ${y})`);
    },
    [pushHistoryImmediate, symmetryX]
  );

  const handleRemoveBgStampAt = useCallback(
    (x: number, y: number) => {
      const cur = arena.bg_stamps ?? [];
      let hitIdx = -1;
      for (let i = cur.length - 1; i >= 0; i--) {
        const st = cur[i];
        const sdef = STAMP_BY_ID.get(st.stamp);
        if (!sdef) continue;
        if (x >= st.x && x < st.x + sdef.w && y >= st.y && y < st.y + sdef.h) {
          hitIdx = i;
          break;
        }
      }
      if (hitIdx < 0) return;
      const hit = cur[hitIdx];
      pushHistoryImmediate((prev) => ({
        ...prev,
        bg_stamps: (prev.bg_stamps ?? []).filter((_, idx) => idx !== hitIdx),
      }));
      setStatusMsg(`Removed ${STAMP_BY_ID.get(hit.stamp)?.name ?? hit.stamp}`);
    },
    [arena.bg_stamps, pushHistoryImmediate]
  );

  // Keyboard shortcuts
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (['INPUT', 'TEXTAREA', 'SELECT'].includes((e.target as HTMLElement)?.tagName)) return;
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
      const k = e.key.toLowerCase();
      if (k === 'b') setActiveTool('brush');
      else if (k === 'e') setActiveTool('eraser');
      else if (k === 'r') setActiveTool('rect');
      else if (k === 'g') setActiveTool('fill');
      else if (k === 'i') setActiveTool('eyedropper');
      else if (k === 's') setSymmetryX((v) => !v);
      else {
        const hk = TILES.find((t) => t.hotkey === e.key);
        if (hk) {
          setSelectedTileChar(hk.char);
          setActiveLayer('terrain');
        }
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [handleUndo, handleRedo, handleSave]);

  const localValidation = useMemo(() => validateArenaLocal(arena), [arena]);
  const comboOptions = useMemo(
    () =>
      arenaList.map((a) => ({
        value: a.id,
        label: `#${a.index + 1} ${a.name}`,
        meta: `${a.id}.json · ${a.hazards} haz`,
      })),
    [arenaList]
  );

  const hoverInfo = hoverPos ? TILE_BY_CHAR.get(arena.rows[hoverPos.y]?.[hoverPos.x] ?? '.') : null;

  return (
    <div className="app-container">
      <header className="app-header">
        <div className="header-title">
          <span className="brand-icon">🏹</span>
          <span>BOWKAI TURBO</span>
          <span className="header-sub">NES Arena Editor</span>
        </div>
        <div className="header-levels">
          <FilterCombo
            value={loadedId}
            options={comboOptions}
            onChange={handleSelectArena}
            className="header-level-combo"
          />
        </div>
      </header>

      <Toolbar
        activeTool={activeTool}
        onSelectTool={(t) => {
          if (activeLayer !== 'background' || (t !== 'brush' && t !== 'eraser')) {
            setActiveLayer('terrain');
          }
          setActiveTool(t);
        }}
        symmetryX={symmetryX}
        onToggleSymmetryX={() => setSymmetryX((v) => !v)}
        canUndo={history.length > 0}
        canRedo={redoStack.length > 0}
        onUndo={handleUndo}
        onRedo={handleRedo}
        zoom={zoom}
        onZoomChange={setZoom}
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
            setLoadedId(uploaded.id);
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
            activeLayer={activeLayer}
            onSelectLayer={setActiveLayer}
            showEntities={showEntities}
            onToggleShowEntities={() => setShowEntities((v) => !v)}
            showBg={showBg}
            onToggleShowBg={() => setShowBg((v) => !v)}
            animateParallax={animateParallax}
            onToggleAnimateParallax={() => setAnimateParallax((v) => !v)}
            bgStampCount={(arena.bg_stamps ?? []).length}
            spawnCount={arena.spawns.length}
            powerupCount={arena.powerups.length}
            hazardCount={arena.hazards.length}
            selectedSlot={selectedSlot}
            onSelectSlot={setSelectedSlot}
          />
          <TilePalette
            activeLayer={activeLayer}
            theme={getEffectiveTheme(arena)}
            skyRgb={getEffectiveSkyRgb(arena)}
            selectedTileChar={selectedTileChar}
            onSelectTile={(ch) => {
              setSelectedTileChar(ch);
              setActiveLayer('terrain');
              if (activeTool === 'eraser' || activeTool === 'eyedropper') setActiveTool('brush');
            }}
            selectedStampId={selectedStampId}
            selectedStampPal={selectedStampPal}
            onSelectStamp={(id, defaultPal) => {
              setSelectedStampId(id);
              setSelectedStampPal(defaultPal);
              setActiveLayer('background');
              setActiveTool('brush');
            }}
            onSelectStampPal={setSelectedStampPal}
          />
        </aside>

        <section className="center-canvas-wrap">
          <ArenaCanvas
            arena={arena}
            activeTool={activeTool}
            activeLayer={activeLayer}
            selectedTileChar={selectedTileChar}
            selectedStampId={selectedStampId}
            selectedStampPal={selectedStampPal}
            selectedSlot={selectedSlot}
            symmetryX={symmetryX}
            zoom={zoom}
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
            onRemoveBgStampAt={handleRemoveBgStampAt}
            onMoveSpawn={moveSpawn}
            onMovePowerup={movePowerup}
            onMoveHazard={moveHazard}
            onBeginStroke={beginStroke}
            onHoverChange={setHoverPos}
          />
        </section>

        <aside className="right-sidebar">
          <Inspector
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
              pushHistoryImmediate((prev) => ({
                ...prev,
                spawns: prev.spawns.map((s, i) => (i === idx ? { ...s, x, y } : s)),
              }))
            }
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
          />
        </aside>
      </main>

      <footer className="status-bar">
        <span>{statusMsg}</span>
        <span>
          {hoverPos
            ? `Tile (${hoverPos.x}, ${hoverPos.y}) · Screen row ${hoverPos.y + ARENA_ROW_OFF} · Px (${hoverPos.x * 8}, ${hoverPos.y * 8}) · Attr (${hoverPos.x >> 1}, ${(hoverPos.y + ARENA_ROW_OFF) >> 1}) · '${arena.rows[hoverPos.y]?.[hoverPos.x]}' (${hoverInfo?.name}, P${hoverInfo?.pal})`
            : 'Hover canvas for tile & NES attribute coordinates'}
        </span>
      </footer>

      {/* New Arena Modal */}
      {showNewModal && (
        <div className="modal-backdrop" onClick={() => setShowNewModal(false)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <h3>Create New Arena</h3>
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
