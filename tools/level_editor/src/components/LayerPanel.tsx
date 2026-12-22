import React from 'react';
import { EditorMode, MAX_BG_STAMPS } from '../model/Arena';

export type EditLayer = 'terrain' | 'background' | 'adv_entities' | 'spawns' | 'checkpoints' | 'powerups' | 'hazards';

interface LayerPanelProps {
  editorMode: EditorMode;
  gridCols: number;
  gridRows: number;
  activeLayer: EditLayer;
  onSelectLayer: (layer: EditLayer) => void;
  showEntities: boolean;
  onToggleShowEntities: () => void;
  showBg: boolean;
  onToggleShowBg: () => void;
  animateParallax: boolean;
  onToggleAnimateParallax: () => void;
  bgStampCount: number;
  advEnemyCount?: number;
  advHazardCount?: number;
  advPickupCount?: number;
  advSpawnCoord?: { x: number; y: number } | null;
  advCheckpointCount?: number;
  spawnCount: number;
  powerupCount: number;
  hazardCount: number;
  selectedSlot: number;
  onSelectSlot: (slot: number) => void;
}

export const LayerPanel: React.FC<LayerPanelProps> = ({
  editorMode,
  gridCols,
  gridRows,
  activeLayer,
  onSelectLayer,
  showEntities,
  onToggleShowEntities,
  showBg,
  onToggleShowBg,
  animateParallax,
  onToggleAnimateParallax,
  bgStampCount,
  advEnemyCount = 0,
  advHazardCount = 0,
  advPickupCount = 0,
  advSpawnCoord = null,
  advCheckpointCount = 0,
  spawnCount,
  powerupCount,
  hazardCount,
  selectedSlot,
  onSelectSlot,
}) => {
  const isAdv = editorMode === 'adventure';

  return (
    <div className="panel layer-panel">
      <div className="panel-header">
        <h3>Edit Layer</h3>
        <div className="btn-row">
          <button
            className={`btn-mini ${showBg ? 'active' : ''}`}
            onClick={onToggleShowBg}
            title="Toggle Background Scenery Overlay"
          >
            {showBg ? '🏞️ BG' : '🙈 BG'}
          </button>
          <button
            className={`btn-mini ${showEntities ? 'active' : ''}`}
            onClick={onToggleShowEntities}
            title="Toggle Spawns / Targets / Enemies Overlay"
          >
            {showEntities ? '👁️ Ent' : '🙈 Ent'}
          </button>
        </div>
      </div>

      <div className="layer-list">
        <button
          className={`layer-btn ${activeLayer === 'terrain' ? 'active' : ''}`}
          onClick={() => onSelectLayer('terrain')}
        >
          <span>🗺️ Terrain &amp; Tiles</span>
          <span className="badge">
            {gridCols}×{gridRows}
          </span>
        </button>

        <button
          className={`layer-btn ${activeLayer === 'background' ? 'active' : ''}`}
          onClick={() => onSelectLayer('background')}
        >
          <span>🏞️ Background Scenery</span>
          <span className="badge">
            {isAdv ? bgStampCount : `${bgStampCount}/${MAX_BG_STAMPS}`}
          </span>
        </button>

        {activeLayer === 'background' && (
          <div className="subslot-row">
            <button
              className={`slot-pill ${animateParallax ? 'active' : ''}`}
              onClick={onToggleAnimateParallax}
              title="Animate 3-step CHR parallax clouds, mist & wisps"
            >
              {animateParallax ? '✦ Parallax: ON' : '✦ Parallax: OFF'}
            </button>
          </div>
        )}

        {isAdv && (
          <>
            <button
              className={`layer-btn ${activeLayer === 'adv_entities' ? 'active' : ''}`}
              onClick={() => onSelectLayer('adv_entities')}
            >
              <span>👹 Enemies &amp; Items</span>
              <span className="badge">{advEnemyCount + advHazardCount + advPickupCount}</span>
            </button>
            <button
              className={`layer-btn ${activeLayer === 'spawns' ? 'active' : ''}`}
              onClick={() => {
                onSelectLayer('spawns');
                onSelectSlot(0);
              }}
              title="Click or drag anywhere on the stage to move Player 1's start spawn"
            >
              <span>🏹 Player 1 Spawn</span>
              <span className="badge">
                {advSpawnCoord ? `${advSpawnCoord.x},${advSpawnCoord.y}` : 'P1'}
              </span>
            </button>
            <button
              className={`layer-btn ${activeLayer === 'checkpoints' ? 'active' : ''}`}
              onClick={() => {
                onSelectLayer('checkpoints');
                onSelectSlot(0);
              }}
              title="Click or drag anywhere on the stage to move Checkpoint / Torii Gate 1 or 2"
            >
              <span>⛩️ Checkpoints / Torii</span>
              <span className="badge">{advCheckpointCount}</span>
            </button>
            {activeLayer === 'checkpoints' && (
              <div className="subslot-row">
                {['CHK 1', 'CHK 2'].map((lbl, idx) => (
                  <button
                    key={lbl}
                    className={`slot-pill pup ${selectedSlot === idx ? 'active' : ''}`}
                    onClick={() => onSelectSlot(idx)}
                  >
                    {lbl}
                  </button>
                ))}
              </div>
            )}
          </>
        )}

        {!isAdv && (
          <>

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
          </>
        )}
      </div>
    </div>
  );
};
