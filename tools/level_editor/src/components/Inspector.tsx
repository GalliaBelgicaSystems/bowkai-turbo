import React, { useEffect, useRef } from 'react';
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
  AdvEntityCategory,
  AdvHazard,
  AdvPickup,
  ArenaData,
  BG_THEMES,
  BgThemeId,
  EditorMode,
  LocalValidation,
  MAX_ADV_ENEMIES,
  MAX_ADV_HAZARDS,
  MAX_ADV_PUPS,
  MAX_BG_STAMPS,
  MovingHazard,
  SKY_PRESETS,
  THEME_BY_ID,
  getEffectiveTheme,
  getStampOrElement,
} from '../model/Arena';
import { describeEnemyPattern, isVerticalBat } from '../model/patrolPreview';
import { ArenaListItem } from '../io/api';

interface InspectorProps {
  editorMode: EditorMode;
  arena: ArenaData;
  validation: LocalValidation;
  arenaList: ArenaListItem[];
  onUpdateMeta: (patch: Partial<Pick<ArenaData, 'id' | 'name' | 'theme' | 'sky' | 'auto_scenery' | 'boss_col' | 'boss_floor_row'>>) => void;
  onRemoveBgStamp: (idx: number) => void;
  onCycleBgStampPal: (idx: number) => void;
  onClearBgStamps: () => void;
  onUpdateSpawn: (idx: number, x: number, y: number) => void;
  onUpdatePowerup: (idx: number, x: number, y: number) => void;
  onUpdateHazard: (idx: number, h: MovingHazard) => void;
  onAddHazard: () => void;
  onRemoveHazard: (idx: number) => void;
  onMirrorLeftToRight: () => void;
  onMirrorRightToLeft: () => void;
  onMoveInOrder: (id: string, delta: -1 | 1) => void;
  onDeleteArena: (id: string) => void;
  onResetAdventure: () => void;
  onRemoveAdvEnemy?: (idx: number) => void;
  onRemoveAdvHazard?: (idx: number) => void;
  onRemoveAdvPickup?: (idx: number) => void;
  selectedAdvTarget?: { category: AdvEntityCategory; index: number } | null;
  onSelectAdvTarget?: (target: { category: AdvEntityCategory; index: number } | null) => void;
  onUpdateAdvEnemy?: (idx: number, patch: Partial<AdvEnemy>) => void;
  onUpdateAdvHazard?: (idx: number, patch: Partial<AdvHazard>) => void;
  onUpdateAdvPickup?: (idx: number, patch: Partial<AdvPickup>) => void;
  onOpenAdvEntityPlacement?: () => void;
  onSelectSpawnLayer?: () => void;
  onUpdateCheckpoint?: (slot: 0 | 1, x: number, y: number) => void;
  onSelectCheckpointLayer?: (slot: 0 | 1) => void;
}

export const Inspector: React.FC<InspectorProps> = ({
  editorMode,
  arena,
  validation,
  arenaList,
  onUpdateMeta,
  onRemoveBgStamp,
  onCycleBgStampPal,
  onClearBgStamps,
  onUpdateSpawn,
  onUpdatePowerup,
  onUpdateHazard,
  onAddHazard,
  onRemoveHazard,
  onMirrorLeftToRight,
  onMirrorRightToLeft,
  onMoveInOrder,
  onDeleteArena,
  onResetAdventure,
  onRemoveAdvEnemy,
  onRemoveAdvHazard,
  onRemoveAdvPickup,
  selectedAdvTarget = null,
  onSelectAdvTarget,
  onUpdateAdvEnemy,
  onUpdateAdvHazard,
  onUpdateAdvPickup,
  onOpenAdvEntityPlacement,
  onSelectSpawnLayer,
  onUpdateCheckpoint,
  onSelectCheckpointLayer,
}) => {
  const scrollRef = useRef<HTMLDivElement | null>(null);
  useEffect(() => {
    if (selectedAdvTarget) {
      scrollRef.current?.scrollTo({ top: 0, behavior: 'smooth' });
    }
  }, [selectedAdvTarget?.category, selectedAdvTarget?.index]);

  const isAdv = editorMode === 'adventure';
  const orderIdx = arenaList.findIndex((a) => a.id === arena.id);
  const effectiveTheme = getEffectiveTheme(arena);
  const themeDef = THEME_BY_ID.get(effectiveTheme) ?? BG_THEMES[0];
  const effectiveSky = arena.sky ?? themeDef.defaultSky;
  const bgStamps = arena.bg_stamps ?? [];
  const gridCols = arena.rows[0]?.length || ARENA_COLS;
  const gridRows = arena.rows.length || ARENA_ROWS;
  const advEnemies = arena.adv_enemies ?? [];
  const advHazards = arena.adv_hazards ?? [];
  const advPickups = arena.adv_pickups ?? [];
  const maxStagePx = gridCols * 8 - 12;
  const minStagePy = ARENA_ROW_OFF * 8;
  const maxStagePy = (gridRows + ARENA_ROW_OFF) * 8 - 8;

  const selectedEnemy =
    selectedAdvTarget?.category === 'enemy' ? advEnemies[selectedAdvTarget.index] ?? null : null;
  const selectedHazard =
    selectedAdvTarget?.category === 'hazard' ? advHazards[selectedAdvTarget.index] ?? null : null;
  const selectedPickup =
    selectedAdvTarget?.category === 'pickup' ? advPickups[selectedAdvTarget.index] ?? null : null;

  const applyEnemyPatrolSpan = (idx: number, en: AdvEnemy, halfSpan: number) => {
    if (!onUpdateAdvEnemy) return;
    if (isVerticalBat(en)) {
      const miny = Math.max(minStagePy, Math.round(en.y - halfSpan));
      const maxy = Math.min(maxStagePy, Math.max(miny + 8, Math.round(en.y + halfSpan)));
      onUpdateAdvEnemy(idx, { minx: miny, maxx: maxy });
    } else {
      const minx = Math.max(8, Math.round(en.x - halfSpan));
      const maxx = Math.min(maxStagePx, Math.max(minx + 8, Math.round(en.x + halfSpan)));
      onUpdateAdvEnemy(idx, { minx, maxx });
    }
  };

  const applyHazardPatrolSpan = (idx: number, hz: AdvHazard, halfSpan: number) => {
    if (!onUpdateAdvHazard) return;
    if (hz.kind === 3 || hz.kind === 5) {
      const miny = Math.max(minStagePy, Math.round(hz.y - halfSpan));
      const maxy = Math.min(maxStagePy, Math.max(miny + 8, Math.round(hz.y + halfSpan)));
      onUpdateAdvHazard(idx, { minx: miny, maxx: maxy });
    } else {
      const minx = Math.max(8, Math.round(hz.x - halfSpan));
      const maxx = Math.min(maxStagePx, Math.max(minx + 8, Math.round(hz.x + halfSpan)));
      onUpdateAdvHazard(idx, { minx, maxx });
    }
  };

  return (
    <div className="panel inspector-panel">
      <div className="panel-header">
        <h3>Inspector</h3>
        <span className={`status-pill ${validation.ok ? (validation.warnings.length ? 'warn' : 'ok') : 'err'}`}>
          {validation.ok ? (validation.warnings.length ? `${validation.warnings.length} Warn` : 'NES Valid') : `${validation.errors.length} Err`}
        </span>
      </div>

      <div className="inspector-scroll" ref={scrollRef}>
        {/* Mode-specific Info Banners */}
        {editorMode === 'trials' && (
          <section className="insp-section mode-banner">
            <h4>🎯 Trials Mode</h4>
            <p className="muted">
              Reuses this arena&apos;s terrain &amp; moving shurikens with <strong>P1 spawn only</strong> and{' '}
              <strong>6 auto-placed targets</strong> (at P2–P4 spawns, PUP1–PUP2 pedestals, and col 16). Edits save to{' '}
              <code>arenas/{arena.id}.json</code>.
            </p>
          </section>
        )}

        {editorMode === 'range' && (
          <section className="insp-section mode-banner">
            <h4>🏹 Shooting Range Mode</h4>
            <p className="muted">
              Uses <strong>Bamboo Dojo</strong> terrain with P1 spawn, <strong>6 fixed targets</strong>,{' '}
              <strong>4 cracked blocks</strong>, and <strong>5 arrow upgrade pedestals</strong> (Bomb, Bolt, Prism,
              Drill, Bramble). Edits save to <code>arenas/dojo.json</code>.
            </p>
          </section>
        )}

        {isAdv ? (
          <>
            {/* Player 1 Start Spawn Editor (Adventure Mode) */}
            {(() => {
              const sp = arena.spawns?.[0] ?? { player: 1, x: 3, y: Math.max(1, (arena.rows?.length ?? ARENA_ROWS) - 5) };
              const gCols = arena.rows?.[0]?.length ?? ARENA_COLS;
              const gRows = arena.rows?.length ?? ARENA_ROWS;
              const snapToFloor = () => {
                const rows = arena.rows ?? [];
                const col = Math.max(1, Math.min(gCols - 2, sp.x));
                const solidChars = new Set(['#', '%', '=', '|', 'C', 'I', '*', '-']);
                // Scan downward from current spawn row (+1) to find nearest solid floor below
                let floorRow = -1;
                for (let r = Math.max(2, sp.y + 1); r < gRows; r++) {
                  if (solidChars.has(rows[r]?.[col] ?? '.') && !solidChars.has(rows[r - 1]?.[col] ?? '.')) {
                    floorRow = r;
                    break;
                  }
                }
                if (floorRow < 0) {
                  for (let r = gRows - 1; r >= 2; r--) {
                    if (solidChars.has(rows[r]?.[col] ?? '.') && !solidChars.has(rows[r - 1]?.[col] ?? '.')) {
                      floorRow = r;
                      break;
                    }
                  }
                }
                if (floorRow >= 2) onUpdateSpawn(0, col, Math.max(0, floorRow - 2));
              };
              return (
                <section className="insp-section">
                  <div className="row-between">
                    <h4>🏹 Player 1 Spawn (Tile X, Y)</h4>
                    {onSelectSpawnLayer && (
                      <button
                        className="btn-mini"
                        onClick={onSelectSpawnLayer}
                        title="Click or drag anywhere on the canvas to place Player 1 Spawn"
                      >
                        📍 Place
                      </button>
                    )}
                  </div>
                  <div className="coord-grid">
                    <div className="coord-row">
                      <span className="player-tag p1">Player 1</span>
                      <input
                        type="number"
                        className="num-input"
                        min={1}
                        max={gCols - 2}
                        value={sp.x}
                        onChange={(e) => onUpdateSpawn(0, Number(e.target.value), sp.y)}
                      />
                      <input
                        type="number"
                        className="num-input"
                        min={0}
                        max={gRows - 2}
                        value={sp.y}
                        onChange={(e) => onUpdateSpawn(0, sp.x, Number(e.target.value))}
                      />
                      <button
                        className="btn-mini"
                        onClick={snapToFloor}
                        title="Snap Player 1 feet flush onto the nearest solid floor below X,Y"
                      >
                        ⬇ Floor
                      </button>
                    </div>
                  </div>
                  <div className="muted" style={{ fontSize: 11, marginTop: 4 }}>
                    Drag Bowkai directly in Select mode, or use the 🏹 Player 1 Spawn layer. Compiles directly into the ROM.
                  </div>
                </section>
              );
            })()}

            {/* Pinned Selected Entity Properties Editor (updates canvas patrol preview in real time) */}
            {selectedAdvTarget && (selectedEnemy || selectedHazard || selectedPickup) && (
              <section className="insp-section selected-entity-card">
                <div className="row-between">
                  <h4>
                    {selectedEnemy
                      ? `👹 Enemy #${selectedAdvTarget.index + 1}`
                      : selectedHazard
                      ? `🔥 Hazard #${selectedAdvTarget.index + 1}`
                      : `✨ Pickup #${selectedAdvTarget.index + 1}`}
                  </h4>
                  <div className="btn-row">
                    {selectedEnemy && onRemoveAdvEnemy && (
                      <button
                        className="btn-mini danger"
                        onClick={() => onRemoveAdvEnemy(selectedAdvTarget.index)}
                        title="Delete enemy (Del)"
                      >
                        🗑️
                      </button>
                    )}
                    {selectedHazard && onRemoveAdvHazard && (
                      <button
                        className="btn-mini danger"
                        onClick={() => onRemoveAdvHazard(selectedAdvTarget.index)}
                        title="Delete hazard (Del)"
                      >
                        🗑️
                      </button>
                    )}
                    {selectedPickup && onRemoveAdvPickup && (
                      <button
                        className="btn-mini danger"
                        onClick={() => onRemoveAdvPickup(selectedAdvTarget.index)}
                        title="Delete pickup (Del)"
                      >
                        🗑️
                      </button>
                    )}
                    <button
                      className="btn-mini"
                      onClick={() => onSelectAdvTarget?.(null)}
                      title="Deselect (Esc)"
                    >
                      ✕
                    </button>
                  </div>
                </div>

                {selectedEnemy && onUpdateAdvEnemy && (() => {
                  const idx = selectedAdvTarget.index;
                  const en = selectedEnemy;
                  const vertBat = isVerticalBat(en);
                  const curSpan = Math.max(0, en.maxx - en.minx);
                  return (
                    <div className="adv-entity-editor pinned">
                      <div className="patrol-pattern-pill">{describeEnemyPattern(en)}</div>
                      <label className="field">
                        <span>Enemy Type</span>
                        <select
                          className="select-input"
                          value={en.kind}
                          onChange={(e) => {
                            const kind = Number(e.target.value);
                            const needsRange = kind !== 3 && en.maxx <= en.minx;
                            const half = kind === 2 || kind === 5 ? 36 : kind === 4 ? 32 : 24;
                            onUpdateAdvEnemy(idx, {
                              kind,
                              label: ADV_ENEMY_LABELS[kind] ?? `Enemy ${kind}`,
                              ...(kind === 3
                                ? { vx: 0, minx: 0, maxx: 0, tmr: en.tmr || 46 }
                                : needsRange
                                ? {
                                    vx: kind === 2 || kind === 5 ? 1 : -1,
                                    minx: Math.max(8, en.x - half),
                                    maxx: Math.min(maxStagePx, en.x + half),
                                  }
                                : {}),
                            });
                          }}
                        >
                          {ADV_ENEMY_CATALOG.map((item) => (
                            <option key={item.kind} value={item.kind}>
                              {item.label} — {item.desc}
                            </option>
                          ))}
                        </select>
                      </label>

                      <div className="haz-fields">
                        <label>
                          X
                          <input
                            type="number"
                            className="num-input"
                            min={0}
                            max={maxStagePx}
                            value={en.x}
                            onChange={(e) => onUpdateAdvEnemy(idx, { x: Number(e.target.value) })}
                          />
                        </label>
                        <label>
                          Y
                          <input
                            type="number"
                            className="num-input"
                            min={minStagePy}
                            max={maxStagePy}
                            value={en.y}
                            onChange={(e) => onUpdateAdvEnemy(idx, { y: Number(e.target.value) })}
                          />
                        </label>
                      </div>

                      {en.kind !== 3 && (
                        <>
                          <div className="field">
                            <span>{en.kind === 2 ? 'Flight Mode / Start Direction' : 'Start Direction (vx)'}</span>
                            <div className="dir-toggle-row">
                              <button
                                className={`btn-mini ${en.vx < 0 ? 'active' : ''}`}
                                onClick={() => {
                                  const patch: Partial<AdvEnemy> = { vx: -1 };
                                  if (vertBat) {
                                    const half = Math.max(24, Math.min(64, Math.round(curSpan / 2) || 36));
                                    patch.minx = Math.max(8, en.x - half);
                                    patch.maxx = Math.min(maxStagePx, en.x + half);
                                  }
                                  onUpdateAdvEnemy(idx, patch);
                                }}
                              >
                                ← Left
                              </button>
                              {en.kind === 2 && (
                                <button
                                  className={`btn-mini ${en.vx === 0 ? 'active' : ''}`}
                                  onClick={() => {
                                    const half = Math.max(20, Math.min(56, Math.round(curSpan / 2) || 32));
                                    const miny = Math.max(minStagePy, en.y - half);
                                    const maxy = Math.min(maxStagePy, Math.max(miny + 16, en.y + half));
                                    onUpdateAdvEnemy(idx, { vx: 0, minx: miny, maxx: maxy });
                                  }}
                                  title="Vertical Guide Bat: patrols vertically between MinY and MaxY"
                                >
                                  ↕ Vertical
                                </button>
                              )}
                              <button
                                className={`btn-mini ${en.vx > 0 ? 'active' : ''}`}
                                onClick={() => {
                                  const patch: Partial<AdvEnemy> = { vx: 1 };
                                  if (vertBat) {
                                    const half = Math.max(24, Math.min(64, Math.round(curSpan / 2) || 36));
                                    patch.minx = Math.max(8, en.x - half);
                                    patch.maxx = Math.min(maxStagePx, en.x + half);
                                  }
                                  onUpdateAdvEnemy(idx, patch);
                                }}
                              >
                                → Right
                              </button>
                            </div>
                          </div>

                          <div className="haz-fields">
                            <label>
                              {vertBat ? 'MinY' : 'MinX'}
                              <input
                                type="number"
                                className="num-input"
                                min={vertBat ? minStagePy : 8}
                                max={vertBat ? maxStagePy : maxStagePx}
                                value={en.minx}
                                onChange={(e) => onUpdateAdvEnemy(idx, { minx: Number(e.target.value) })}
                              />
                            </label>
                            <label>
                              {vertBat ? 'MaxY' : 'MaxX'}
                              <input
                                type="number"
                                className="num-input"
                                min={vertBat ? minStagePy : 8}
                                max={vertBat ? maxStagePy : maxStagePx}
                                value={en.maxx}
                                onChange={(e) => onUpdateAdvEnemy(idx, { maxx: Number(e.target.value) })}
                              />
                            </label>
                          </div>

                          <label className="field">
                            <span>Patrol Span: {curSpan}px</span>
                            <input
                              type="range"
                              min={0}
                              max={vertBat ? 160 : 256}
                              step={4}
                              value={Math.min(vertBat ? 160 : 256, curSpan)}
                              onChange={(e) => {
                                const half = Math.round(Number(e.target.value) / 2);
                                if (half <= 0) {
                                  onUpdateAdvEnemy(idx, { minx: 0, maxx: 0 });
                                } else {
                                  applyEnemyPatrolSpan(idx, en, half);
                                }
                              }}
                            />
                          </label>

                          <div className="patrol-preset-row">
                            <button className="btn-mini" onClick={() => applyEnemyPatrolSpan(idx, en, 24)}>±24</button>
                            <button className="btn-mini" onClick={() => applyEnemyPatrolSpan(idx, en, 48)}>±48</button>
                            <button className="btn-mini" onClick={() => applyEnemyPatrolSpan(idx, en, 80)}>±80</button>
                            <button
                              className="btn-mini"
                              onClick={() => applyEnemyPatrolSpan(idx, en, Math.max(16, Math.round(curSpan / 2)))}
                              title="Center patrol bounds on enemy position"
                            >
                              Center
                            </button>
                          </div>
                          <div className="muted" style={{ fontSize: 10 }}>
                            Tip: Drag the blue MIN / MAX handles directly on the canvas (hold Shift for 1px).
                          </div>
                        </>
                      )}

                      {(en.kind === 3 || en.kind === 5 || en.kind === 6) && (
                        <div className="haz-fields">
                          <label>
                            {en.kind === 3 ? 'Fire Timer' : en.kind === 6 ? 'Guard Phase' : 'Bolt Timer'}
                            <input
                              type="number"
                              className="num-input"
                              min={0}
                              max={255}
                              value={en.tmr}
                              onChange={(e) => onUpdateAdvEnemy(idx, { tmr: Number(e.target.value) })}
                            />
                          </label>
                        </div>
                      )}
                    </div>
                  );
                })()}

                {selectedHazard && onUpdateAdvHazard && (() => {
                  const idx = selectedAdvTarget.index;
                  const hz = selectedHazard;
                  const curSpan = Math.max(0, hz.maxx - hz.minx);
                  return (
                    <div className="adv-entity-editor pinned">
                      <label className="field">
                        <span>Hazard Type</span>
                        <select
                          className="select-input"
                          value={hz.kind}
                          onChange={(e) => {
                            const kind = Number(e.target.value);
                            if (kind === 2) {
                              onUpdateAdvHazard(idx, {
                                kind,
                                label: ADV_HAZARD_LABELS[kind] ?? 'Firebar',
                                minx: hz.kind === 2 ? hz.minx : hz.x,
                                x: 0,
                                maxx: 0,
                                vx: hz.vx || 1,
                              });
                            } else if (kind === 6) {
                              onUpdateAdvHazard(idx, {
                                kind,
                                label: ADV_HAZARD_LABELS[kind] ?? 'Geyser',
                                x: hz.kind === 2 ? hz.minx : hz.x,
                                minx: 5,
                                maxx: 0,
                                vx: 0,
                              });
                            } else if (kind === 5) {
                              const cx = hz.kind === 2 ? hz.minx : hz.x;
                              const miny = Math.max(minStagePy, hz.y - 48);
                              const maxy = Math.min(maxStagePy, Math.max(miny + 8, hz.y + 48));
                              onUpdateAdvHazard(idx, {
                                kind,
                                label: 'V-Plat',
                                x: cx,
                                minx: miny,
                                maxx: maxy,
                                vx: hz.vx && Math.abs(hz.vx) <= 2 ? hz.vx : -1,
                                tmr: 0,
                              });
                            } else if (kind === 4) {
                              const cx = hz.kind === 2 ? hz.minx : hz.x;
                              onUpdateAdvHazard(idx, {
                                kind,
                                label: 'H-Plat',
                                x: cx,
                                minx: Math.max(8, cx - 48),
                                maxx: Math.min(maxStagePx, cx + 48),
                                vx: hz.vx && Math.abs(hz.vx) <= 2 ? hz.vx : 1,
                                tmr: 0,
                              });
                            } else if (kind === 3) {
                              const cx = hz.kind === 2 ? hz.minx : hz.x;
                              const miny = Math.max(minStagePy, hz.y - 32);
                              const maxy = Math.min(maxStagePy, Math.max(miny + 8, hz.y + 32));
                              onUpdateAdvHazard(idx, {
                                kind,
                                label: ADV_HAZARD_LABELS[kind] ?? 'V-Saw',
                                x: cx,
                                minx: miny,
                                maxx: maxy,
                                vx: hz.vx || 1,
                                tmr: hz.tmr ?? 0,
                              });
                            } else {
                              const cx = hz.kind === 2 ? hz.minx : hz.x;
                              onUpdateAdvHazard(idx, {
                                kind,
                                label: ADV_HAZARD_LABELS[kind] ?? 'Moving Saw',
                                x: cx,
                                minx: Math.max(8, cx - 32),
                                maxx: Math.min(maxStagePx, cx + 32),
                                vx: hz.vx || 1,
                                tmr: hz.tmr ?? 0,
                              });
                            }
                          }}
                        >
                          {ADV_HAZARD_CATALOG.map((item) => (
                            <option key={item.kind} value={item.kind}>
                              {item.label} — {item.desc}
                            </option>
                          ))}
                        </select>
                      </label>

                      <div className="haz-fields">
                        <label>
                          {hz.kind === 2 ? 'Pivot X' : 'X'}
                          <input
                            type="number"
                            className="num-input"
                            value={hz.kind === 2 ? hz.minx : hz.x}
                            onChange={(e) =>
                              hz.kind === 2
                                ? onUpdateAdvHazard(idx, { minx: Number(e.target.value) })
                                : onUpdateAdvHazard(idx, { x: Number(e.target.value) })
                            }
                          />
                        </label>
                        <label>
                          Y
                          <input
                            type="number"
                            className="num-input"
                            value={hz.y}
                            onChange={(e) => onUpdateAdvHazard(idx, { y: Number(e.target.value) })}
                          />
                        </label>
                      </div>

                      {hz.kind === 2 && (
                        <div className="field">
                          <span>Rotation Direction</span>
                          <div className="dir-toggle-row">
                            <button
                              className={`btn-mini ${hz.vx >= 0 ? 'active' : ''}`}
                              onClick={() => onUpdateAdvHazard(idx, { vx: 1 })}
                            >
                              ↻ Clockwise
                            </button>
                            <button
                              className={`btn-mini ${hz.vx < 0 ? 'active' : ''}`}
                              onClick={() => onUpdateAdvHazard(idx, { vx: -1 })}
                            >
                              ↺ Counter-CW
                            </button>
                          </div>
                        </div>
                      )}

                      {hz.kind === 6 && (
                        <div className="field">
                          <span>Plume Height: {Math.max(3, Math.min(6, hz.minx || 5))} tiles ({Math.max(3, Math.min(6, hz.minx || 5)) * 8}px)</span>
                          <div className="patrol-preset-row">
                            {[3, 4, 5, 6].map((t) => (
                              <button
                                key={t}
                                className={`btn-mini ${Math.max(3, Math.min(6, hz.minx || 5)) === t ? 'active' : ''}`}
                                onClick={() => onUpdateAdvHazard(idx, { minx: t })}
                              >
                                {t} tiles
                              </button>
                            ))}
                          </div>
                        </div>
                      )}

                      {hz.kind !== 2 && hz.kind !== 6 && (() => {
                        const isVert = hz.kind === 3 || hz.kind === 5;
                        const isSaw = hz.kind === 1 || hz.kind === 3;
                        const isPlat = hz.kind === 4 || hz.kind === 5;
                        const curVx = hz.vx || (hz.kind === 5 ? -1 : 1);
                        const dirSign = curVx < 0 ? -1 : 1;
                        const spd = Math.max(1, Math.min(isPlat ? 3 : 6, Math.abs(curVx)));
                        const tmr = Math.max(0, Math.min(255, Math.round(hz.tmr ?? 0)));
                        const isOneWay = isSaw && tmr >= 1;
                        const waitTicks = isOneWay ? tmr - 1 : 0;
                        const waitSec = waitTicks / 30;
                        return (
                          <>
                            {isPlat && (
                              <>
                                <div className="field">
                                  <span>Initial Direction</span>
                                  <div className="dir-toggle-row">
                                    <button
                                      className={`btn-mini ${dirSign < 0 ? 'active' : ''}`}
                                      onClick={() => onUpdateAdvHazard(idx, { vx: -spd })}
                                    >
                                      {isVert ? '↑ Start Up' : '← Start Left'}
                                    </button>
                                    <button
                                      className={`btn-mini ${dirSign > 0 ? 'active' : ''}`}
                                      onClick={() => onUpdateAdvHazard(idx, { vx: spd })}
                                    >
                                      {isVert ? '↓ Start Down' : '→ Start Right'}
                                    </button>
                                  </div>
                                </div>

                                <div className="field">
                                  <span>Platform Speed: {spd}x ({spd} px/frame)</span>
                                  <div className="patrol-preset-row">
                                    {[1, 2].map((s) => (
                                      <button
                                        key={s}
                                        className={`btn-mini ${spd === s ? 'active' : ''}`}
                                        onClick={() => onUpdateAdvHazard(idx, { vx: dirSign * s })}
                                      >
                                        {s === 1 ? '1x Normal' : '2x Fast'}
                                      </button>
                                    ))}
                                  </div>
                                </div>
                              </>
                            )}
                            {isSaw && (
                              <>
                                <div className="field">
                                  <span>Saw Mode</span>
                                  <div className="dir-toggle-row">
                                    <button
                                      className={`btn-mini ${!isOneWay ? 'active' : ''}`}
                                      onClick={() => onUpdateAdvHazard(idx, { tmr: 0 })}
                                      title="Bounces back and forth between Min and Max"
                                    >
                                      {isVert ? '↕ 2-Way Patrol' : '⇄ 2-Way Patrol'}
                                    </button>
                                    <button
                                      className={`btn-mini ${isOneWay ? 'active' : ''}`}
                                      onClick={() => {
                                        const startCoord = dirSign < 0 ? hz.maxx : hz.minx;
                                        onUpdateAdvHazard(idx, {
                                          tmr: tmr >= 1 ? tmr : 31,
                                          ...(hz.maxx > hz.minx
                                            ? (isVert ? { y: startCoord } : { x: startCoord })
                                            : {}),
                                        });
                                      }}
                                      title="Travels one direction, disappears at end, then respawns at start"
                                    >
                                      {isVert ? (dirSign < 0 ? '↑ 1-Way Loop' : '↓ 1-Way Loop') : (dirSign < 0 ? '← 1-Way Loop' : '→ 1-Way Loop')}
                                    </button>
                                  </div>
                                </div>

                                <div className="field">
                                  <span>Travel Direction</span>
                                  <div className="dir-toggle-row">
                                    <button
                                      className={`btn-mini ${dirSign < 0 ? 'active' : ''}`}
                                      onClick={() =>
                                        onUpdateAdvHazard(idx, {
                                          vx: -spd,
                                          ...(isOneWay && hz.maxx > hz.minx
                                            ? (isVert ? { y: hz.maxx } : { x: hz.maxx })
                                            : {}),
                                        })
                                      }
                                    >
                                      {isVert ? '↑ Bottom → Top' : '← Right → Left'}
                                    </button>
                                    <button
                                      className={`btn-mini ${dirSign > 0 ? 'active' : ''}`}
                                      onClick={() =>
                                        onUpdateAdvHazard(idx, {
                                          vx: spd,
                                          ...(isOneWay && hz.maxx > hz.minx
                                            ? (isVert ? { y: hz.minx } : { x: hz.minx })
                                            : {}),
                                        })
                                      }
                                    >
                                      {isVert ? '↓ Top → Bottom' : '→ Left → Right'}
                                    </button>
                                  </div>
                                </div>

                                <div className="field">
                                  <span>Travel Speed: {spd}x ({spd} px/frame)</span>
                                  <div className="patrol-preset-row">
                                    {[1, 2, 3, 4].map((s) => (
                                      <button
                                        key={s}
                                        className={`btn-mini ${spd === s ? 'active' : ''}`}
                                        onClick={() => onUpdateAdvHazard(idx, { vx: dirSign * s })}
                                      >
                                        {s === 1 ? '1x Slow' : s === 2 ? '2x Med' : s === 3 ? '3x Fast' : '4x Turbo'}
                                      </button>
                                    ))}
                                  </div>
                                </div>

                                {isOneWay && (
                                  <div className="field">
                                    <span>
                                      Respawn Delay: {waitSec.toFixed(1)}s ({waitTicks} ticks)
                                    </span>
                                    <input
                                      type="range"
                                      min={1}
                                      max={181}
                                      step={5}
                                      value={Math.min(181, tmr)}
                                      onChange={(e) => onUpdateAdvHazard(idx, { tmr: Math.max(1, Number(e.target.value)) })}
                                    />
                                    <div className="patrol-preset-row">
                                      {[
                                        { lbl: '0s', v: 1 },
                                        { lbl: '0.5s', v: 16 },
                                        { lbl: '1.0s', v: 31 },
                                        { lbl: '1.5s', v: 46 },
                                        { lbl: '2.0s', v: 61 },
                                        { lbl: '3.0s', v: 91 },
                                      ].map((p) => (
                                        <button
                                          key={p.v}
                                          className={`btn-mini ${tmr === p.v ? 'active' : ''}`}
                                          onClick={() => onUpdateAdvHazard(idx, { tmr: p.v })}
                                        >
                                          {p.lbl}
                                        </button>
                                      ))}
                                    </div>
                                    <div className="muted" style={{ fontSize: 10 }}>
                                      Disappears at the end, waits {waitSec.toFixed(1)}s, then restarts from the {isVert ? (dirSign < 0 ? 'bottom' : 'top') : (dirSign < 0 ? 'right' : 'left')}.
                                    </div>
                                  </div>
                                )}
                              </>
                            )}

                            <div className="haz-fields">
                              <label>
                                {isVert ? 'MinY' : 'MinX'}
                                <input
                                  type="number"
                                  className="num-input"
                                  value={hz.minx}
                                  onChange={(e) => onUpdateAdvHazard(idx, { minx: Number(e.target.value) })}
                                />
                              </label>
                              <label>
                                {isVert ? 'MaxY' : 'MaxX'}
                                <input
                                  type="number"
                                  className="num-input"
                                  value={hz.maxx}
                                  onChange={(e) => onUpdateAdvHazard(idx, { maxx: Number(e.target.value) })}
                                />
                              </label>
                            </div>
                            <div className="patrol-preset-row">
                              <button className="btn-mini" onClick={() => applyHazardPatrolSpan(idx, hz, 24)}>±24</button>
                              <button className="btn-mini" onClick={() => applyHazardPatrolSpan(idx, hz, 48)}>±48</button>
                              <button className="btn-mini" onClick={() => applyHazardPatrolSpan(idx, hz, 80)}>±80</button>
                              <button
                                className="btn-mini"
                                onClick={() => applyHazardPatrolSpan(idx, hz, Math.max(16, Math.round(curSpan / 2)))}
                              >
                                Center
                              </button>
                            </div>
                          </>
                        );
                      })()}
                    </div>
                  );
                })()}

                {selectedPickup && onUpdateAdvPickup && (() => {
                  const idx = selectedAdvTarget.index;
                  const pu = selectedPickup;
                  return (
                    <div className="adv-entity-editor pinned">
                      <label className="field">
                        <span>Item</span>
                        <select
                          className="select-input"
                          value={pu.kind}
                          onChange={(e) => {
                            const kind = Number(e.target.value);
                            onUpdateAdvPickup(idx, {
                              kind,
                              label: ADV_PICKUP_LABELS[kind] ?? `Pickup ${kind}`,
                            });
                          }}
                        >
                          {ADV_PICKUP_CATALOG.map((item) => (
                            <option key={item.kind} value={item.kind}>
                              {item.label}
                            </option>
                          ))}
                        </select>
                      </label>
                      <div className="haz-fields">
                        <label>
                          X
                          <input
                            type="number"
                            className="num-input"
                            value={pu.x}
                            onChange={(e) => onUpdateAdvPickup(idx, { x: Number(e.target.value) })}
                          />
                        </label>
                        <label>
                          Y
                          <input
                            type="number"
                            className="num-input"
                            value={pu.y}
                            onChange={(e) => onUpdateAdvPickup(idx, { y: Number(e.target.value) })}
                          />
                        </label>
                      </div>
                    </div>
                  );
                })()}
              </section>
            )}

            {/* Adventure Stage Metadata */}
            <section className="insp-section">
              <div className="row-between">
                <h4>🗺️ Adventure Stage</h4>
                <span className={`status-pill ${arena.has_override ? 'warn' : 'ok'}`}>
                  {arena.has_override ? 'Override' : 'Generated'}
                </span>
              </div>
              <div className="adv-meta-grid">
                <div>
                  <span className="muted">Stage:</span> <strong>#{(arena.stage_idx ?? 0) + 1}</strong> — {arena.name}
                </div>
                <div>
                  <span className="muted">Zone:</span>{' '}
                  <strong>{arena.has_portal ? 'Zone 0 (Pre-Boss Portal)' : 'Zone 1 (Boss Area)'}</strong>
                </div>
                <div>
                  <span className="muted">Dimensions:</span>{' '}
                  <strong>
                    {gridCols}×{gridRows}
                  </strong>{' '}
                  ({gridRows > 26 ? 'tall' : 'flat'})
                </div>
                {!arena.has_portal && (
                  <div style={{ marginTop: 4, paddingTop: 4, borderTop: '1px solid #2b3240' }}>
                    <div>
                      <span className="muted">Boss:</span> <strong>{arena.boss_name ?? 'Boss'}</strong>
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginTop: 4, flexWrap: 'wrap' }}>
                      <label style={{ display: 'inline-flex', alignItems: 'center', gap: 3, fontSize: 11 }}>
                        <span className="muted">Col</span>
                        <input
                          type="number"
                          min={0}
                          max={Math.max(0, gridCols - 32)}
                          value={arena.boss_col ?? 0}
                          style={{ width: 50, padding: '2px 4px', fontSize: 11 }}
                          onChange={(e) =>
                            onUpdateMeta({
                              boss_col: Math.max(0, Math.min(Math.max(0, gridCols - 32), Number(e.target.value) || 0)),
                            })
                          }
                        />
                      </label>
                      {gridRows > 26 && (
                        <>
                          <label
                            style={{ display: 'inline-flex', alignItems: 'center', gap: 3, fontSize: 11 }}
                            title="Exact floor row of tall boss chamber (0 = auto-detect)"
                          >
                            <span className="muted">Floor Row</span>
                            <input
                              type="number"
                              min={0}
                              max={gridRows - 2}
                              value={arena.boss_floor_row ?? 0}
                              style={{ width: 50, padding: '2px 4px', fontSize: 11 }}
                              onChange={(e) =>
                                onUpdateMeta({
                                  boss_floor_row: Math.max(0, Math.min(gridRows - 2, Number(e.target.value) || 0)),
                                })
                              }
                            />
                          </label>
                          <button
                            className={`btn btn-sm ${(arena.boss_floor_row ?? 0) === 0 ? 'active' : ''}`}
                            style={{ padding: '2px 5px', fontSize: 10 }}
                            onClick={() => onUpdateMeta({ boss_floor_row: 0 })}
                            title="Auto-detect boss floor row"
                          >
                            Auto
                          </button>
                          <button
                            className={`btn btn-sm ${(arena.boss_floor_row ?? 0) === gridRows - 5 ? 'active' : ''}`}
                            style={{ padding: '2px 5px', fontSize: 10 }}
                            onClick={() => onUpdateMeta({ boss_floor_row: gridRows - 5 })}
                            title={`Lock boss floor to bottom-right (row ${gridRows - 5})`}
                          >
                            Bottom ({gridRows - 5})
                          </button>
                        </>
                      )}
                    </div>
                  </div>
                )}
                <div>
                  <span className="muted">Theme:</span> {themeDef.name}
                </div>
              </div>

              {/* Editable Checkpoints / Torii Gates */}
              <div style={{ marginTop: 8, paddingTop: 6, borderTop: '1px solid #2b3240' }}>
                <div className="muted" style={{ fontSize: 11, fontWeight: 700, marginBottom: 4 }}>
                  ⛩️ Checkpoints / Torii Gates (drag on canvas or edit X/Y)
                </div>
                {([0, 1] as const).map((slot) => {
                  const pt = slot === 0 ? arena.checkpoint : arena.checkpoint2;
                  const active = Boolean(pt && pt[0] > 0);
                  const cx = pt ? pt[0] : 0;
                  const cy = pt ? pt[1] : 0;
                  return (
                    <div
                      key={slot}
                      style={{
                        display: 'flex',
                        alignItems: 'center',
                        gap: 4,
                        marginBottom: 4,
                        flexWrap: 'wrap',
                      }}
                    >
                      <span style={{ fontSize: 11, fontWeight: 600, minWidth: 42, color: active ? '#4ade80' : '#8b949e' }}>
                        CHK {slot + 1}
                      </span>
                      {active ? (
                        <>
                          <label style={{ display: 'inline-flex', alignItems: 'center', gap: 2, fontSize: 11 }}>
                            <span className="muted">X</span>
                            <input
                              type="number"
                              step={8}
                              min={16}
                              max={(gridCols - 3) * 8}
                              value={cx}
                              style={{ width: 54, padding: '2px 4px', fontSize: 11 }}
                              onChange={(e) => onUpdateCheckpoint?.(slot, Number(e.target.value) || 16, cy)}
                            />
                          </label>
                          <label style={{ display: 'inline-flex', alignItems: 'center', gap: 2, fontSize: 11 }}>
                            <span className="muted">Y</span>
                            <input
                              type="number"
                              step={8}
                              min={24}
                              max={(gridRows + ARENA_ROW_OFF) * 8 - 16}
                              value={cy}
                              style={{ width: 54, padding: '2px 4px', fontSize: 11 }}
                              onChange={(e) => onUpdateCheckpoint?.(slot, cx, Number(e.target.value) || 24)}
                            />
                          </label>
                          <button
                            className="btn btn-sm"
                            style={{ padding: '2px 6px', fontSize: 11 }}
                            onClick={() => onSelectCheckpointLayer?.(slot)}
                            title={`Click anywhere on canvas to move Checkpoint ${slot + 1} & Torii gate`}
                          >
                            📍
                          </button>
                          <button
                            className="btn btn-sm"
                            style={{ padding: '2px 6px', fontSize: 11, color: '#f85149' }}
                            onClick={() => onUpdateCheckpoint?.(slot, 0, 0)}
                            title={`Remove Checkpoint ${slot + 1}`}
                          >
                            ✕
                          </button>
                        </>
                      ) : (
                        <>
                          <span className="muted" style={{ fontSize: 11 }}>None</span>
                          <button
                            className="btn btn-sm"
                            style={{ padding: '2px 6px', fontSize: 11 }}
                            onClick={() => onSelectCheckpointLayer?.(slot)}
                            title={`Click on canvas to place Checkpoint ${slot + 1} / Torii Gate`}
                          >
                            + Place on Canvas
                          </button>
                        </>
                      )}
                    </div>
                  );
                })}
              </div>
              <div className="muted" style={{ marginTop: 6 }}>
                Paint terrain tiles and click <strong>Save</strong> to write{' '}
                <code>adventure/{arena.id}.json</code>, then <strong>Build ROM</strong> to bake into{' '}
                <code>Bowkai.nes</code>.
              </div>
              <div className="btn-row" style={{ marginTop: 8, flexWrap: 'wrap' }}>
                <button
                  className={`btn btn-sm ${arena.auto_scenery === false ? '' : 'active'}`}
                  onClick={() => onUpdateMeta({ auto_scenery: arena.auto_scenery === false })}
                  title="Toggle ROM procedural auto-scenery & horizon (mountains, forests, villages, props). Turn OFF for pure clean sky — nothing auto-filled."
                >
                  {arena.auto_scenery === false ? '🌲 Auto-Scenery: OFF (Clean Sky)' : '🌲 Auto-Scenery: ON'}
                </button>
                {arena.has_override && (
                  <button
                    className="btn btn-sm btn-warning"
                    onClick={onResetAdventure}
                    title="Delete custom JSON override and restore procedurally generated stage"
                  >
                    ↩️ Reset to Generated
                  </button>
                )}
              </div>
            </section>

            {/* Validation */}
            <section className="insp-section">
              <h4>NES Hardware Checks</h4>
              {validation.errors.length === 0 && validation.warnings.length === 0 ? (
                <div className="check-ok">✓ Zero attribute clashes · Stage grid valid</div>
              ) : (
                <div className="check-list">
                  {validation.errors.map((err, i) => (
                    <div key={`e${i}`} className="check-item err">✕ {err}</div>
                  ))}
                  {validation.warnings.map((w, i) => (
                    <div key={`w${i}`} className="check-item warn">⚠ {w}</div>
                  ))}
                </div>
              )}
            </section>

            {/* Adventure Entities Summary & Inline Editor */}
            <section className="insp-section">
              <div className="row-between">
                <h4>Stage Entities</h4>
                {onOpenAdvEntityPlacement && (
                  <button
                    className="btn-mini"
                    onClick={onOpenAdvEntityPlacement}
                    title="Switch to Enemies & Items layer to place on canvas"
                  >
                    + Add / Place
                  </button>
                )}
              </div>
              <div className="adv-entity-counts">
                <span className="badge">
                  👹 {advEnemies.length}/{MAX_ADV_ENEMIES} Enemies
                </span>
                <span className="badge">
                  🔥 {advHazards.length}/{MAX_ADV_HAZARDS} Hazards
                </span>
                <span className="badge">
                  ✨ {advPickups.length}/{MAX_ADV_PUPS} Pickups
                </span>
              </div>
              {advEnemies.length > 0 && (
                <div className="adv-entity-list">
                  {advEnemies.map((en, i) => {
                    const isSel = selectedAdvTarget?.category === 'enemy' && selectedAdvTarget.index === i;
                    return (
                      <div key={`en${i}`} className={`adv-entity-item ${isSel ? 'selected' : ''}`}>
                        <div
                          className="bg-stamp-row clickable"
                          onClick={() => onSelectAdvTarget?.(isSel ? null : { category: 'enemy', index: i })}
                        >
                          <span>
                            #{i + 1} {en.label || ADV_ENEMY_LABELS[en.kind] || `Enemy ${en.kind}`}
                          </span>
                          <div className="btn-row">
                            <span className="muted">
                              ({en.x}, {en.y})
                            </span>
                            {onRemoveAdvEnemy && (
                              <button
                                className="btn-mini danger"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  onRemoveAdvEnemy(i);
                                }}
                                title="Delete enemy"
                              >
                                ✕
                              </button>
                            )}
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
              {advHazards.length > 0 && (
                <div className="adv-entity-list" style={{ marginTop: 6 }}>
                  {advHazards.map((hz, i) => {
                    const isSel = selectedAdvTarget?.category === 'hazard' && selectedAdvTarget.index === i;
                    return (
                      <div key={`hz${i}`} className={`adv-entity-item ${isSel ? 'selected' : ''}`}>
                        <div
                          className="bg-stamp-row clickable"
                          onClick={() => onSelectAdvTarget?.(isSel ? null : { category: 'hazard', index: i })}
                        >
                          <span>
                            {hz.label || ADV_HAZARD_LABELS[hz.kind] || (hz.kind === 2 ? 'Firebar' : 'Saw')} #{i + 1}
                          </span>
                          <div className="btn-row">
                            <span className="muted">
                              ({hz.kind === 2 ? hz.minx : hz.x}, {hz.y})
                            </span>
                            {onRemoveAdvHazard && (
                              <button
                                className="btn-mini danger"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  onRemoveAdvHazard(i);
                                }}
                                title="Delete hazard"
                              >
                                ✕
                              </button>
                            )}
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
              {advPickups.length > 0 && (
                <div className="adv-entity-list" style={{ marginTop: 6 }}>
                  {advPickups.map((pu, i) => {
                    const isSel = selectedAdvTarget?.category === 'pickup' && selectedAdvTarget.index === i;
                    return (
                      <div key={`pu${i}`} className={`adv-entity-item ${isSel ? 'selected' : ''}`}>
                        <div
                          className="bg-stamp-row clickable"
                          onClick={() => onSelectAdvTarget?.(isSel ? null : { category: 'pickup', index: i })}
                        >
                          <span>{pu.label || ADV_PICKUP_LABELS[pu.kind] || `Pickup ${pu.kind}`}</span>
                          <div className="btn-row">
                            <span className="muted">
                              ({pu.x}, {pu.y})
                            </span>
                            {onRemoveAdvPickup && (
                              <button
                                className="btn-mini danger"
                                onClick={(e) => {
                                  e.stopPropagation();
                                  onRemoveAdvPickup(i);
                                }}
                                title="Delete pickup"
                              >
                                ✕
                              </button>
                            )}
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </section>
          </>
        ) : (
          <>
            {/* Arena Identity & Order */}
            <section className="insp-section">
              <h4>Arena Metadata</h4>
              <label className="field">
                <span>ID (filename &amp; C macro)</span>
                <input
                  className="text-input"
                  value={arena.id}
                  onChange={(e) => onUpdateMeta({ id: e.target.value.toLowerCase().replace(/[^a-z0-9_]/g, '') })}
                  maxLength={24}
                />
              </label>
              <label className="field">
                <span>Display Name (max 12 in menu)</span>
                <input
                  className="text-input"
                  value={arena.name}
                  onChange={(e) => onUpdateMeta({ name: e.target.value.toUpperCase() })}
                  maxLength={16}
                />
              </label>

              {orderIdx >= 0 && editorMode === 'multiplayer' && (
                <div className="row-between" style={{ marginTop: 6 }}>
                  <span className="muted">Slot #{orderIdx + 1} of {arenaList.length}</span>
                  <div className="btn-row">
                    <button className="btn-mini" disabled={orderIdx === 0} onClick={() => onMoveInOrder(arena.id, -1)} title="Move Earlier in Cycle">
                      ⬆️
                    </button>
                    <button className="btn-mini" disabled={orderIdx >= arenaList.length - 1} onClick={() => onMoveInOrder(arena.id, 1)} title="Move Later in Cycle">
                      ⬇️
                    </button>
                    <button
                      className="btn-mini danger"
                      disabled={arenaList.length <= 1}
                      onClick={() => onDeleteArena(arena.id)}
                      title="Delete Arena"
                    >
                      🗑️
                    </button>
                  </div>
                </div>
              )}
            </section>

            {/* Backdrop Theme, Sky Color & Placed Scenic Stamps */}
            <section className="insp-section">
              <div className="row-between">
                <h4>Backdrop &amp; Sky</h4>
                {bgStamps.length > 0 && (
                  <button className="btn-mini danger" onClick={onClearBgStamps} title="Remove all background stamps">
                    Clear ({bgStamps.length})
                  </button>
                )}
              </div>
              <label className="field">
                <span>Biome Theme (CHR0 Bank)</span>
                <select
                  className="select-input"
                  style={{ width: '100%' }}
                  value={effectiveTheme}
                  onChange={(e) => {
                    const nextTheme = e.target.value as BgThemeId;
                    const def = THEME_BY_ID.get(nextTheme);
                    onUpdateMeta({ theme: nextTheme, sky: def?.defaultSky ?? '0x0F' });
                  }}
                >
                  {BG_THEMES.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name}
                    </option>
                  ))}
                </select>
              </label>
              <div className="field" style={{ marginTop: 6 }}>
                <span>Sky Color (NES Color 0)</span>
                <div className="sky-swatch-row">
                  {SKY_PRESETS.map((s) => (
                    <button
                      key={s.id}
                      className={`sky-swatch ${effectiveSky === s.id ? 'active' : ''}`}
                      style={{ background: s.rgb }}
                      onClick={() => onUpdateMeta({ sky: s.id })}
                      title={`${s.name} (${s.id})`}
                    />
                  ))}
                </div>
              </div>
              <div className="muted" style={{ marginTop: 6, fontSize: 11 }}>
                Stamps: {bgStamps.length}/{MAX_BG_STAMPS} (switch to Background layer to paint)
              </div>
              {bgStamps.length > 0 && (
                <div className="bg-stamp-list">
                  {bgStamps.map((st, idx) => {
                    const sdef = getStampOrElement(st.stamp, effectiveTheme);
                    return (
                      <div key={idx} className="bg-stamp-row">
                        <span className="bg-stamp-lbl" title={`${sdef?.name ?? st.stamp} at (${st.x},${st.y})`}>
                          {sdef?.name ?? st.stamp} ({st.x},{st.y})
                        </span>
                        <div className="btn-row">
                          <button
                            className="btn-mini"
                            onClick={() => onCycleBgStampPal(idx)}
                            title="Cycle NES palette P0..P3"
                          >
                            P{st.pal}
                          </button>
                          <button
                            className="btn-mini danger"
                            onClick={() => onRemoveBgStamp(idx)}
                            title="Delete stamp"
                          >
                            ✕
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </section>

            {/* Symmetry Actions */}
            <section className="insp-section">
              <h4>Symmetry Helpers</h4>
              <div className="btn-row">
                <button className="btn btn-sm" onClick={onMirrorLeftToRight}>
                  Mirror L → R
                </button>
                <button className="btn btn-sm" onClick={onMirrorRightToLeft}>
                  Mirror R → L
                </button>
              </div>
            </section>

            {/* Validation & Attribute Clashes */}
            <section className="insp-section">
              <h4>NES Hardware Checks</h4>
              {validation.errors.length === 0 && validation.warnings.length === 0 ? (
                <div className="check-ok">✓ Zero attribute clashes · All spawns safe</div>
              ) : (
                <div className="check-list">
                  {validation.errors.map((err, i) => (
                    <div key={`e${i}`} className="check-item err">✕ {err}</div>
                  ))}
                  {validation.warnings.map((w, i) => (
                    <div key={`w${i}`} className="check-item warn">⚠ {w}</div>
                  ))}
                </div>
              )}
            </section>

            {/* Archer Spawns */}
            <section className="insp-section">
              <h4>Archer Spawns (Tile X, Y)</h4>
              <div className="coord-grid">
                {arena.spawns.map((sp, i) => (
                  <div key={i} className="coord-row">
                    <span className={`player-tag p${i + 1}`}>Player {i + 1}</span>
                    <input
                      type="number"
                      className="num-input"
                      min={0}
                      max={ARENA_COLS - 2}
                      value={sp.x}
                      onChange={(e) => onUpdateSpawn(i, Number(e.target.value), sp.y)}
                    />
                    <input
                      type="number"
                      className="num-input"
                      min={0}
                      max={ARENA_ROWS - 2}
                      value={sp.y}
                      onChange={(e) => onUpdateSpawn(i, sp.x, Number(e.target.value))}
                    />
                  </div>
                ))}
              </div>
            </section>

            {/* Powerup Pedestals */}
            <section className="insp-section">
              <h4>Powerup Pedestals (Tile X, Y)</h4>
              <div className="coord-grid">
                {arena.powerups.map((p, i) => (
                  <div key={i} className="coord-row">
                    <span className="pup-tag">Powerup {i + 1}</span>
                    <input
                      type="number"
                      className="num-input"
                      min={0}
                      max={ARENA_COLS - 1}
                      value={p.x}
                      onChange={(e) => onUpdatePowerup(i, Number(e.target.value), p.y)}
                    />
                    <input
                      type="number"
                      className="num-input"
                      min={0}
                      max={ARENA_ROWS - 1}
                      value={p.y}
                      onChange={(e) => onUpdatePowerup(i, p.x, Number(e.target.value))}
                    />
                  </div>
                ))}
              </div>
            </section>

            {/* Moving Hazards */}
            <section className="insp-section">
              <div className="row-between">
                <h4>Moving Shurikens ({arena.hazards.length}/2)</h4>
                {arena.hazards.length < 2 && (
                  <button className="btn-mini" onClick={onAddHazard}>
                    + Add
                  </button>
                )}
              </div>
              {arena.hazards.length === 0 ? (
                <div className="muted">No patrolling shurikens in this arena.</div>
              ) : (
                arena.hazards.map((h, i) => (
                  <div key={i} className="hazard-card">
                    <div className="row-between">
                      <strong>Shuriken #{i + 1}</strong>
                      <div className="btn-row">
                        <button
                          className="btn-mini"
                          onClick={() =>
                            onUpdateHazard(i, {
                              ...h,
                              vx: h.vx !== 0 ? 0 : 1,
                              vy: h.vx !== 0 ? 1 : 0,
                              min_x: h.vx !== 0 ? h.x : Math.max(16, h.x - 48),
                              max_x: h.vx !== 0 ? h.x : Math.min(232, h.x + 48),
                              min_y: h.vx !== 0 ? Math.max(16, h.y - 40) : h.y,
                              max_y: h.vx !== 0 ? Math.min(184, h.y + 40) : h.y,
                            })
                          }
                        >
                          {h.vx !== 0 ? '↔ Horiz' : '↕ Vert'}
                        </button>
                        <button className="btn-mini danger" onClick={() => onRemoveHazard(i)}>
                          ✕
                        </button>
                      </div>
                    </div>
                    <div className="haz-fields">
                      <label>X <input type="number" className="num-input" min={0} max={248} value={h.x} onChange={(e) => onUpdateHazard(i, { ...h, x: Number(e.target.value) })} /></label>
                      <label>Y <input type="number" className="num-input" min={0} max={200} value={h.y} onChange={(e) => onUpdateHazard(i, { ...h, y: Number(e.target.value) })} /></label>
                      <label>VX <input type="number" className="num-input" min={-3} max={3} value={h.vx} onChange={(e) => onUpdateHazard(i, { ...h, vx: Number(e.target.value) })} /></label>
                      <label>VY <input type="number" className="num-input" min={-3} max={3} value={h.vy} onChange={(e) => onUpdateHazard(i, { ...h, vy: Number(e.target.value) })} /></label>
                      <label>MinX <input type="number" className="num-input" min={0} max={248} value={h.min_x} onChange={(e) => onUpdateHazard(i, { ...h, min_x: Number(e.target.value) })} /></label>
                      <label>MaxX <input type="number" className="num-input" min={0} max={248} value={h.max_x} onChange={(e) => onUpdateHazard(i, { ...h, max_x: Number(e.target.value) })} /></label>
                      <label>MinY <input type="number" className="num-input" min={0} max={200} value={h.min_y} onChange={(e) => onUpdateHazard(i, { ...h, min_y: Number(e.target.value) })} /></label>
                      <label>MaxY <input type="number" className="num-input" min={0} max={200} value={h.max_y} onChange={(e) => onUpdateHazard(i, { ...h, max_y: Number(e.target.value) })} /></label>
                    </div>
                  </div>
                ))
              )}
            </section>
          </>
        )}
      </div>
    </div>
  );
};
