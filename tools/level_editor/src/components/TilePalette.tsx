import React, { useState } from 'react';
import {
  BG_STAMPS,
  BgThemeId,
  PALETTE_LABELS,
  TILES,
  TileDef,
} from '../model/Arena';
import { EditLayer } from './LayerPanel';

interface TilePaletteProps {
  activeLayer: EditLayer;
  theme: BgThemeId;
  skyRgb: string;
  assetRev?: number;
  selectedTileChar: string;
  onSelectTile: (ch: string) => void;
  selectedStampId: string;
  selectedStampPal: 0 | 1 | 2 | 3;
  onSelectStamp: (stampId: string, defaultPal: 0 | 1 | 2 | 3) => void;
  onSelectStampPal: (pal: 0 | 1 | 2 | 3) => void;
}

export const TilePalette: React.FC<TilePaletteProps> = ({
  activeLayer,
  theme,
  skyRgb,
  assetRev = 0,
  selectedTileChar,
  onSelectTile,
  selectedStampId,
  selectedStampPal,
  onSelectStamp,
  onSelectStampPal,
}) => {
  const [palFilter, setPalFilter] = useState<string>('all');
  const q = assetRev > 0 ? `?v=${assetRev}` : '';

  if (activeLayer === 'background') {
    const previewTheme: BgThemeId = theme === 'classic' ? 'japan' : theme;
    const skyStamps = BG_STAMPS.filter((s) => s.parallax);
    const landStamps = BG_STAMPS.filter((s) => !s.parallax);

    return (
      <div className="panel tileset-panel">
        <div className="panel-header">
          <h3>Scenic Stamps ({previewTheme})</h3>
          <select
            className="select-input"
            value={String(selectedStampPal)}
            onChange={(e) => onSelectStampPal(Number(e.target.value) as 0 | 1 | 2 | 3)}
            title="NES BG Palette for placed stamp"
          >
            <option value="0">Pal 0</option>
            <option value="1">Pal 1</option>
            <option value="2">Pal 2</option>
            <option value="3">Pal 3</option>
          </select>
        </div>

        <div className="palette-scroll">
          {theme === 'classic' && (
            <div className="check-item warn" style={{ marginBottom: 8 }}>
              Placing a stamp will switch Theme from Classic to Japan automatically.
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
        <h3>NES Tileset ({theme})</h3>
        <select
          className="select-input"
          value={palFilter}
          onChange={(e) => setPalFilter(e.target.value)}
          title="Filter by NES Background Palette"
        >
          <option value="all">All Palettes</option>
          <option value="0">P0 Wood/Torii</option>
          <option value="1">P1 Jade/Stone</option>
          <option value="2">P2 Steel/Spike</option>
        </select>
      </div>

      <div className="palette-scroll">
        {sections.map((sec) => (
          <div key={sec.title} className="palette-section">
            <div className="palette-sec-title">{sec.title}</div>
            <div className="tile-grid">
              {sec.tiles.map((t) => {
                const palInfo = PALETTE_LABELS[t.pal];
                return (
                  <button
                    key={t.char}
                    className={`tile-card ${selectedTileChar === t.char ? 'selected' : ''}`}
                    onClick={() => onSelectTile(t.char)}
                    title={`${t.name} ('${t.char}') — ${t.col} — ${palInfo.label}${t.hotkey ? ` [Key ${t.hotkey}]` : ''}`}
                  >
                    <div className="tile-thumb-wrap" style={{ background: skyRgb }}>
                      <img src={`/themes/${theme}/tiles/${t.id}.png${q}`} alt={t.name} className="tile-thumb-img" />
                      <span className="tile-pal-dot" style={{ background: palInfo.color }} />
                    </div>
                    <div className="tile-meta">
                      <span className="tile-name">{t.name}</span>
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
