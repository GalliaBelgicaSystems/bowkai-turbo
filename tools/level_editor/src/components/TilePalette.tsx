import React, { useState } from 'react';
import {
  ADV_ENEMY_CATALOG,
  ADV_HAZARD_CATALOG,
  ADV_PICKUP_CATALOG,
  AdvEntityBrush,
  BG_STAMPS,
  BG_THEMES,
  BgThemeId,
  EditorMode,
  MAX_ADV_ENEMIES,
  MAX_ADV_HAZARDS,
  MAX_ADV_PUPS,
  PALETTE_LABELS,
  THEME_BY_ID,
  TILES,
  TileDef,
} from '../model/Arena';
import { EditLayer } from './LayerPanel';

const THEME_TILE_NAMES: Partial<Record<BgThemeId, Record<string, string>>> = {
  japan: {
    '#': 'Grass Top (16×8)',
    '%': 'Dirt Fill (16×16)',
    '=': 'Wood Plank',
    '-': 'Wood Bridge',
    '^': 'Wood Spike',
    'v': 'Ceiling Spike',
    'L': 'Paper Lantern',
  },
  lv2_bamboo: {
    '#': 'Stone Block Top',
    '%': 'Stone Block Fill',
    '=': 'Timber Beam',
    '-': 'Wood Plank Ledge',
    '^': 'Iron Spike',
    'v': 'Ceiling Spike',
    'W': 'Wooden Ladder',
    'L': 'Signpost / Lantern',
  },
  lv3_shrine: {
    '#': 'Shrine Stone Top',
    '%': 'Shrine Stone Fill',
    '=': 'Temple Timber',
    '^': 'Spike Trap',
    'W': 'Shoji Wall',
    'L': 'Stone Lantern',
  },
  ice: {
    '#': 'Snow Stone Top',
    '%': 'Snow Fill',
    'v': 'Ceiling Icicle',
  },
  hell: {
    '#': 'Volcanic Top',
    '%': 'Magma Rock Fill',
    'B': 'Hell Cactus',
    'F': 'Hell Cactus',
  },
  wartorn: {
    '#': 'Ruined Wall Top',
    '%': 'Castle Brick Fill',
  },
  sky: {
    '#': 'Cloud Marble Top',
    '%': 'Cloud Marble Fill',
    '=': 'Golden Beam',
  },
};

interface TilePaletteProps {
  editorMode: EditorMode;
  activeLayer: EditLayer;
  theme: BgThemeId;
  skyRgb: string;
  assetRev?: number;
  selectedTileChar: string;
  onSelectTile: (ch: string) => void;
  onChangeTheme: (theme: BgThemeId, defaultSky: string) => void;
  onOpenTileEditor: (theme: BgThemeId) => void;
  onNewTileset: () => void;
  onEditGroupedElement?: (theme: BgThemeId, elementId?: string) => void;
  selectedStampId: string;
  selectedStampPal: 0 | 1 | 2 | 3;
  onSelectStamp: (stampId: string, defaultPal: 0 | 1 | 2 | 3) => void;
  onSelectStampPal: (pal: 0 | 1 | 2 | 3) => void;
  selectedAdvEntity?: AdvEntityBrush;
  onSelectAdvEntity?: (brush: AdvEntityBrush) => void;
  advEnemyCount?: number;
  advHazardCount?: number;
  advPickupCount?: number;
}

export const TilePalette: React.FC<TilePaletteProps> = ({
  editorMode,
  activeLayer,
  theme,
  skyRgb,
  assetRev = 0,
  selectedTileChar,
  onSelectTile,
  onChangeTheme,
  onOpenTileEditor,
  onNewTileset,
  onEditGroupedElement,
  selectedStampId,
  selectedStampPal,
  onSelectStamp,
  onSelectStampPal,
  selectedAdvEntity = { category: 'enemy', kind: 1 },
  onSelectAdvEntity,
  advEnemyCount = 0,
  advHazardCount = 0,
  advPickupCount = 0,
}) => {
  const [palFilter, setPalFilter] = useState<string>('all');
  const q = assetRev > 0 ? `?v=${assetRev}` : '';
  const themeOverrides = THEME_TILE_NAMES[theme] ?? {};

  if (activeLayer === 'adv_entities') {
    const renderSection = (
      title: string,
      count: number,
      max: number,
      items: typeof ADV_ENEMY_CATALOG
    ) => (
      <div className="adv-palette-group">
        <div className="adv-palette-group-hdr">
          <span>{title}</span>
          <span className={`badge ${count >= max ? 'badge-full' : ''}`}>
            {count}/{max}
          </span>
        </div>
        <div className="adv-entity-palette-list">
          {items.map((item) => {
            const active =
              selectedAdvEntity.category === item.category && selectedAdvEntity.kind === item.kind;
            return (
              <button
                key={`${item.category}:${item.kind}`}
                className={`adv-entity-card ${active ? 'active' : ''}`}
                onClick={() => onSelectAdvEntity?.({ category: item.category, kind: item.kind })}
                title={`Place ${item.label} (${item.desc})`}
              >
                <span className="adv-entity-dot" style={{ background: item.color }} />
                <span className="adv-entity-card-text">
                  <strong>{item.label}</strong>
                  <small>{item.desc}</small>
                </span>
              </button>
            );
          })}
        </div>
      </div>
    );

    return (
      <div className="panel tileset-panel">
        <div className="panel-header">
          <h3>Enemies &amp; Items</h3>
        </div>
        <div className="muted" style={{ fontSize: 11, marginBottom: 8, lineHeight: 1.35 }}>
          Click empty sky/ground to place · Drag existing entity to move · Right-click or Erase (E) to delete
        </div>
        <div className="adv-palette-scroll">
          {renderSection('👹 Enemies', advEnemyCount, MAX_ADV_ENEMIES, ADV_ENEMY_CATALOG)}
          {renderSection('🔥 Hazards & Platforms', advHazardCount, MAX_ADV_HAZARDS, ADV_HAZARD_CATALOG)}
          {renderSection('✨ Pickups', advPickupCount, MAX_ADV_PUPS, ADV_PICKUP_CATALOG)}
        </div>
      </div>
    );
  }

  if (activeLayer === 'background') {
    const previewTheme: BgThemeId = theme === 'classic' ? 'japan' : theme;
    const themeDef = THEME_BY_ID.get(previewTheme);
    const customElements = themeDef?.elements ?? [];
    const skyStamps = BG_STAMPS.filter((s) => s.parallax);
    const landStamps = BG_STAMPS.filter((s) => !s.parallax);

    return (
      <div className="panel tileset-panel">
        <div className="panel-header">
          <h3>{customElements.length > 0 ? 'Elements & Stamps' : 'Scenic Stamps'}</h3>
          <div className="btn-row">
            {themeDef?.custom && onEditGroupedElement && (
              <button
                className="btn-mini"
                style={{ borderColor: '#38bdf8', color: '#7dd3fc' }}
                onClick={() => {
                  const curEl = selectedStampId.startsWith('el:') ? selectedStampId.slice(3) : undefined;
                  onEditGroupedElement(previewTheme, curEl);
                }}
                title="Re-edit this custom tileset's grouped elements (2×2, 3×4, etc.)"
              >
                ✏️ Edit
              </button>
            )}
            <button
              className="btn-mini"
              onClick={onNewTileset}
              title="Create a brand-new custom NES tileset & grouped elements"
            >
              ➕ New
            </button>
            <button
              className="btn-mini"
              onClick={() => onOpenTileEditor(previewTheme)}
              title="Open this tileset's raw 8×8 CHR bank in the NES Tile Editor"
            >
              🎨 CHR
            </button>
          </div>
        </div>

        <div style={{ display: 'flex', gap: 6, marginBottom: 8 }}>
          <select
            className="select-input"
            style={{ flex: 1, minWidth: 0 }}
            value={theme}
            onChange={(e) => {
              const nextTheme = e.target.value as BgThemeId;
              const def = THEME_BY_ID.get(nextTheme);
              onChangeTheme(nextTheme, def?.defaultSky ?? '0x0F');
            }}
            title="Switch Tileset (built-in & custom NES CHR0 tilesets)"
          >
            {BG_THEMES.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </select>
          <select
            className="select-input"
            value={String(selectedStampPal)}
            onChange={(e) => onSelectStampPal(Number(e.target.value) as 0 | 1 | 2 | 3)}
            title="NES BG Palette for placed stamp / element"
          >
            <option value="0">P0</option>
            <option value="1">P1</option>
            <option value="2">P2</option>
            <option value="3">P3</option>
          </select>
          {['el:upward_slope', 'el:downward_slope', 'el:ceiling_slope_l', 'el:ceiling_slope_r'].includes(selectedStampId) && (
            <button
              type="button"
              className="btn-mini"
              style={{ whiteSpace: 'nowrap', borderColor: '#c4b5fd', color: '#ddd6fe' }}
              title="Rotate selected slope 90° clockwise (shortcut: R)"
              onClick={() => {
                const order = ['el:upward_slope', 'el:downward_slope', 'el:ceiling_slope_l', 'el:ceiling_slope_r'];
                const idx = order.indexOf(selectedStampId);
                const nextId = order[(idx + 1) % order.length];
                const el = customElements.find((c) => `el:${c.id}` === nextId);
                if (el) onSelectStamp(nextId, el.defaultPal);
              }}
            >
              ↻ 90° (R)
            </button>
          )}
        </div>

        <div className="palette-scroll">
          {theme === 'classic' && (
            <div className="check-item warn" style={{ marginBottom: 8 }}>
              Placing a stamp will switch Theme from Classic to Japan automatically.
            </div>
          )}

          {customElements.length > 0 && (
            <div className="palette-section">
              <div className="palette-sec-title">🧩 Grouped Tileset Elements ({customElements.length})</div>
              <div className="stamp-grid">
                {customElements.map((el) => {
                  const key = `el:${el.id}`;
                  const isSel = selectedStampId === key;
                  const pal = isSel ? selectedStampPal : el.defaultPal;
                  const roleTag =
                    el.role === 'solid'
                      ? 'Solid'
                      : el.role === 'breakable'
                      ? 'Breakable'
                      : el.role === 'oneway'
                      ? '1-Way'
                      : el.role === 'hazard'
                      ? 'Hazard'
                      : el.role === 'slope_l'
                      ? 'Slope /'
                      : el.role === 'slope_r'
                      ? 'Slope \\'
                      : el.role === 'ladder'
                      ? 'Ladder'
                      : el.role === 'bridge'
                      ? 'Bridge'
                      : 'Decor';
                  return (
                    <div
                      key={el.id}
                      className={`stamp-card ${isSel ? 'selected' : ''}`}
                      style={{ position: 'relative', cursor: 'pointer' }}
                      onClick={() => onSelectStamp(key, el.defaultPal)}
                      onDoubleClick={() => onEditGroupedElement?.(previewTheme, el.id)}
                      title={`${el.name} (${el.w}×${el.h} tiles · ${roleTag}) · Click to stamp · Double-click or ✏️ to re-edit grouped element`}
                    >
                      {onEditGroupedElement && (
                        <button
                          type="button"
                          className="btn-mini"
                          style={{
                            position: 'absolute',
                            top: 3,
                            right: 3,
                            padding: '1px 4px',
                            fontSize: 10,
                            lineHeight: 1.2,
                            background: 'rgba(15, 23, 42, 0.88)',
                            borderColor: '#38bdf8',
                            color: '#7dd3fc',
                            zIndex: 2,
                          }}
                          onClick={(e) => {
                            e.stopPropagation();
                            onEditGroupedElement(previewTheme, el.id);
                          }}
                          title={`Re-edit grouped ${el.w}×${el.h} element '${el.name}' (paint, shift, flip, trim, copy)`}
                        >
                          ✏️
                        </button>
                      )}
                      <div className="stamp-thumb-wrap" style={{ background: skyRgb }}>
                        <img
                          src={`/themes/${previewTheme}/elements/${el.id}_p${pal}.png${q}`}
                          alt={el.name}
                          className="stamp-thumb-img"
                        />
                      </div>
                      <div className="tile-meta">
                        <span className="tile-name">{el.name}</span>
                        <span className="tile-sub">
                          {el.w}×{el.h} · {roleTag} · P{el.defaultPal}
                        </span>
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          <div className="palette-section">
            <div className="palette-sec-title">Sky &amp; Parallax (3-Step CHR Drift)</div>
            <div className="stamp-grid">
              {skyStamps.map((s) => {
                const isSel = selectedStampId === s.id;
                const pal = isSel ? selectedStampPal : s.defaultPal;
                return (
                  <button
                    key={s.id}
                    className={`stamp-card ${isSel ? 'selected' : ''}`}
                    onClick={() => onSelectStamp(s.id, s.defaultPal)}
                    title={`${s.name} (${s.w}×${s.h} tiles) · Parallax animated · Left-click to place, Right-click canvas to remove`}
                  >
                    <div className="stamp-thumb-wrap" style={{ background: skyRgb }}>
                      <img
                        src={`/themes/${previewTheme}/stamps/${s.id}_p${pal}.png${q}`}
                        alt={s.name}
                        className="stamp-thumb-img"
                      />
                    </div>
                    <div className="tile-meta">
                      <span className="tile-name">{s.name}</span>
                      <span className="tile-sub">
                        {s.w}×{s.h} · ✦ Parallax · P{s.defaultPal}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="palette-section">
            <div className="palette-sec-title">Landmarks &amp; Grounded Props</div>
            <div className="stamp-grid">
              {landStamps.map((s) => {
                const isSel = selectedStampId === s.id;
                const pal = isSel ? selectedStampPal : s.defaultPal;
                return (
                  <button
                    key={s.id}
                    className={`stamp-card ${isSel ? 'selected' : ''}`}
                    onClick={() => onSelectStamp(s.id, s.defaultPal)}
                    title={`${s.name} (${s.w}×${s.h} tiles) · Left-click to place, Right-click canvas to remove`}
                  >
                    <div className="stamp-thumb-wrap" style={{ background: skyRgb }}>
                      <img
                        src={`/themes/${previewTheme}/stamps/${s.id}_p${pal}.png${q}`}
                        alt={s.name}
                        className="stamp-thumb-img"
                      />
                    </div>
                    <div className="tile-meta">
                      <span className="tile-name">{s.name}</span>
                      <span className="tile-sub">
                        {s.w}×{s.h} · P{s.defaultPal}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>
        </div>
      </div>
    );
  }

  const filtered = TILES.filter((t) => {
    if (t.advOnly && editorMode !== 'adventure') return false;
    if (palFilter !== 'all' && String(t.pal) !== palFilter) return false;
    return true;
  });

  const sections: Array<{ title: string; tiles: TileDef[] }> = [
    { title: '⚡ Adventure Mechanics', tiles: filtered.filter((t) => t.group === 'adventure') },
    { title: 'Solid & Platforms', tiles: filtered.filter((t) => t.group === 'solid' || t.group === 'oneway') },
    { title: 'Hazards', tiles: filtered.filter((t) => t.group === 'hazard') },
    { title: 'Torii & Roof', tiles: filtered.filter((t) => t.group === 'torii') },
    { title: 'Props & Empty', tiles: filtered.filter((t) => t.group === 'deco' || t.group === 'empty') },
  ].filter((s) => s.tiles.length > 0);

  return (
    <div className="panel tileset-panel">
      <div className="panel-header">
        <h3>NES Tileset</h3>
        <div className="btn-row">
          {THEME_BY_ID.get(theme)?.custom && onEditGroupedElement && (
            <button
              className="btn-mini"
              style={{ borderColor: '#38bdf8', color: '#7dd3fc' }}
              onClick={() => onEditGroupedElement(theme)}
              title="Re-edit this custom tileset's grouped elements (2×2, 3×4, etc.)"
            >
              🧩 Grouped
            </button>
          )}
          <button
            className="btn-mini"
            onClick={onNewTileset}
            title="Create a brand-new NES tileset from a reference image"
          >
            ➕ New
          </button>
          <button
            className="btn-mini"
            onClick={() => onOpenTileEditor(theme)}
            title="Open this tileset's CHR bank in the NES Tile Editor"
          >
            🎨 CHR
          </button>
        </div>
      </div>

      <div style={{ display: 'flex', gap: 6, marginBottom: 8 }}>
        <select
          className="select-input"
          style={{ flex: 1, minWidth: 0 }}
          value={theme}
          onChange={(e) => {
            const nextTheme = e.target.value as BgThemeId;
            const def = THEME_BY_ID.get(nextTheme);
            onChangeTheme(nextTheme, def?.defaultSky ?? '0x0F');
          }}
          title="Switch Tileset (all 8 NES CHR0 biome tilesets)"
        >
          {BG_THEMES.map((t) => (
            <option key={t.id} value={t.id}>
              {t.name}
            </option>
          ))}
        </select>
        <select
          className="select-input"
          value={palFilter}
          onChange={(e) => setPalFilter(e.target.value)}
          title="Filter by NES Background Palette"
        >
          <option value="all">All</option>
          <option value="0">P0</option>
          <option value="1">P1</option>
          <option value="2">P2</option>
          <option value="3">P3</option>
        </select>
      </div>

      <div className="palette-scroll">
        {(THEME_BY_ID.get(theme)?.elements?.length ?? 0) > 0 && (
          <div className="palette-section">
            <div className="palette-sec-title">
              🧩 Grouped Elements ({THEME_BY_ID.get(theme)!.elements!.length}) — 1-Click Stamp
            </div>
            <div className="stamp-grid">
              {THEME_BY_ID.get(theme)!.elements!.map((el) => {
                const key = `el:${el.id}`;
                const roleTag =
                  el.role === 'solid'
                    ? 'Solid'
                    : el.role === 'breakable'
                    ? 'Breakable'
                    : el.role === 'oneway'
                    ? '1-Way'
                    : el.role === 'hazard'
                    ? 'Hazard'
                    : el.role === 'slope_l'
                    ? 'Slope /'
                    : el.role === 'slope_r'
                    ? 'Slope \\'
                    : el.role === 'ladder'
                    ? 'Ladder'
                    : el.role === 'bridge'
                    ? 'Bridge'
                    : 'Decor';
                return (
                  <button
                    key={el.id}
                    className={`stamp-card ${selectedStampId === key ? 'selected' : ''}`}
                    onClick={() => onSelectStamp(key, el.defaultPal)}
                    title={`Click to stamp whole ${el.w}×${el.h} '${el.name}' (${roleTag}) on the canvas`}
                  >
                    <div className="stamp-thumb-wrap" style={{ background: skyRgb }}>
                      <img
                        src={`/themes/${theme}/elements/${el.id}_p${el.defaultPal}.png${q}`}
                        alt={el.name}
                        className="stamp-thumb-img"
                      />
                    </div>
                    <div className="tile-meta">
                      <span className="tile-name">{el.name}</span>
                      <span className="tile-sub">
                        {el.w}×{el.h} · {roleTag} · P{el.defaultPal}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>
        )}
        {sections.map((sec) => (
          <div key={sec.title} className="palette-section">
            <div className="palette-sec-title">{sec.title}</div>
            <div className="tile-grid">
              {sec.tiles.map((t) => {
                const palInfo = PALETTE_LABELS[t.pal];
                const displayName = themeOverrides[t.char] ?? t.name;
                return (
                  <button
                    key={t.char}
                    className={`tile-card ${selectedTileChar === t.char ? 'selected' : ''}`}
                    onClick={() => onSelectTile(t.char)}
                    title={`${displayName} ('${t.char}') — ${t.desc ? `${t.desc} — ` : ''}${t.col} — ${palInfo.label}${t.hotkey ? ` [Key ${t.hotkey}]` : ''}`}
                  >
                    <div className="tile-thumb-wrap" style={{ background: skyRgb }}>
                      <img src={`/themes/${theme}/tiles/${t.id}.png${q}`} alt={displayName} className="tile-thumb-img" />
                      <span className="tile-pal-dot" style={{ background: palInfo.color }} />
                    </div>
                    <div className="tile-meta">
                      <span className="tile-name">{displayName}</span>
                      <span className="tile-sub">
                        <code>{t.char}</code> · P{t.pal}
                      </span>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
