import React, { useState } from 'react';
import { PALETTE_LABELS, TILES, TileDef } from '../model/Arena';

interface TilePaletteProps {
  selectedTileChar: string;
  onSelectTile: (ch: string) => void;
}

const GROUP_LABELS: Record<string, string> = {
  solid: 'Solid Terrain',
  oneway: 'Platforms',
  hazard: 'Hazards',
  torii: 'Torii & Pagoda (Deco)',
  deco: 'Shrine Props & Empty',
  empty: 'Shrine Props & Empty',
};

export const TilePalette: React.FC<TilePaletteProps> = ({ selectedTileChar, onSelectTile }) => {
  const [palFilter, setPalFilter] = useState<string>('all');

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
        <h3>NES Tileset (PT0)</h3>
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
                    <div className="tile-thumb-wrap">
                      <img src={`/tiles/${t.id}.png`} alt={t.name} className="tile-thumb-img" />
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
