import React, { useState } from 'react';
import {
  BG_STAMPS,
  BG_THEMES,
  BgThemeId,
  EditorMode,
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
  selectedStampId: string;
  selectedStampPal: 0 | 1 | 2 | 3;
  onSelectStamp: (stampId: string, defaultPal: 0 | 1 | 2 | 3) => void;
  onSelectStampPal: (pal: 0 | 1 | 2 | 3) => void;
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
  selectedStampId,
  selectedStampPal,
  onSelectStamp,
  onSelectStampPal,
}) => {
  const [palFilter, setPalFilter] = useState<string>('all');
  const q = assetRev > 0 ? `?v=${assetRev}` : '';
  const themeOverrides = THEME_TILE_NAMES[theme] ?? {};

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
            <button
              className="btn-mini"
              onClick={onNewTileset}
              title="Create or edit a custom NES tileset & grouped elements"
            >
              ➕ New
            </button>
            <button
              className="btn-mini"
              onClick={() => onOpenTileEditor(previewTheme)}
              title="Open this tileset's CHR bank in the NES Tile Editor"
            >
              🎨 Edit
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
                      className={`stamp-card ${isSel ? 'selected' : ''}`}
                      onClick={() => onSelectStamp(key, el.defaultPal)}
                      title={`${el.name} (${el.w}×${el.h} tiles · ${roleTag}) · Left-click canvas to stamp whole element, Right-click to remove`}
                    >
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
                    </button>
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
    if (palFilter !== 'all' && String(t.pal) !== palFilter) return false;
    return true;
  });

  const sections: Array<{ title: string; tiles: TileDef[] }> = [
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
            🎨 Edit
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
                    title={`${displayName} ('${t.char}') — ${t.col} — ${palInfo.label}${t.hotkey ? ` [Key ${t.hotkey}]` : ''}`}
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
