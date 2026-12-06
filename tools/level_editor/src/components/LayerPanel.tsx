import React from 'react';

export type EditLayer = 'terrain' | 'spawns' | 'powerups' | 'hazards';

interface LayerPanelProps {
  activeLayer: EditLayer;
  onSelectLayer: (layer: EditLayer) => void;
  showEntities: boolean;
  onToggleShowEntities: () => void;
  spawnCount: number;
  powerupCount: number;
  hazardCount: number;
  selectedSlot: number;
  onSelectSlot: (slot: number) => void;
}

export const LayerPanel: React.FC<LayerPanelProps> = ({
  activeLayer,
  onSelectLayer,
  showEntities,
  onToggleShowEntities,
  spawnCount,
  powerupCount,
  hazardCount,
  selectedSlot,
  onSelectSlot,
}) => {
  return (
    <div className="panel layer-panel">
      <div className="panel-header">
        <h3>Edit Layer</h3>
        <button
          className={`btn-mini ${showEntities ? 'active' : ''}`}
          onClick={onToggleShowEntities}
          title="Toggle Spawns / Powerups / Hazards Overlay"
        >
          {showEntities ? '👁️ Entities' : '🙈 Hidden'}
        </button>
      </div>

      <div className="layer-list">
        <button
          className={`layer-btn ${activeLayer === 'terrain' ? 'active' : ''}`}
          onClick={() => onSelectLayer('terrain')}
        >
          <span>🗺️ Terrain & Tiles</span>
          <span className="badge">32×26</span>
        </button>

        <button
          className={`layer-btn ${activeLayer === 'spawns' ? 'active' : ''}`}
          onClick={() => {
            onSelectLayer('spawns');
            onSelectSlot(0);
          }}
        >
          <span>🏹 Archer Spawns</span>
          <span className="badge">{spawnCount}</span>
        </button>

        {activeLayer === 'spawns' && (
          <div className="subslot-row">
            {['P1', 'P2', 'P3', 'P4'].map((lbl, idx) => (
              <button
                key={lbl}
                className={`slot-pill p${idx + 1} ${selectedSlot === idx ? 'active' : ''}`}
                onClick={() => onSelectSlot(idx)}
              >
                {lbl}
              </button>
            ))}
          </div>
        )}

        <button
          className={`layer-btn ${activeLayer === 'powerups' ? 'active' : ''}`}
          onClick={() => {
            onSelectLayer('powerups');
            onSelectSlot(0);
          }}
        >
          <span>✨ Powerup Pedestals</span>
          <span className="badge">{powerupCount}</span>
        </button>

        {activeLayer === 'powerups' && (
          <div className="subslot-row">
            {[0, 1].map((idx) => (
              <button
                key={idx}
                className={`slot-pill pup ${selectedSlot === idx ? 'active' : ''}`}
                onClick={() => onSelectSlot(idx)}
              >
                Pedestal {idx + 1}
              </button>
            ))}
          </div>
        )}

        <button
          className={`layer-btn ${activeLayer === 'hazards' ? 'active' : ''}`}
          onClick={() => {
            onSelectLayer('hazards');
            onSelectSlot(0);
          }}
        >
          <span>⚙️ Moving Shurikens</span>
          <span className="badge">{hazardCount}/2</span>
        </button>
      </div>
    </div>
  );
};
