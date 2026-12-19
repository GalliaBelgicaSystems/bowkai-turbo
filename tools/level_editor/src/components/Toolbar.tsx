import React from 'react';
import { BoxSelection } from '../model/regionOps';

export type ToolType = 'select' | 'brush' | 'eraser' | 'rect' | 'fill' | 'eyedropper' | 'ground';

export interface GroundSelection {
  c0: number;
  c1: number;
}

interface ToolbarProps {
  activeTool: ToolType;
  onSelectTool: (t: ToolType) => void;
  groundSelection: GroundSelection | null;
  onShiftGround: (dy: number) => void;
  onClearGroundSelection: () => void;
  boxSelection?: BoxSelection | null;
  hasClipboard?: boolean;
  onEraseBoxSelection?: () => void;
  onCopyBoxSelection?: () => void;
  onPasteBoxSelection?: () => void;
  onDuplicateBoxSelection?: () => void;
  onFillBoxSelection?: () => void;
  onClearBoxSelection?: () => void;
  symmetryX: boolean;
  onToggleSymmetryX: () => void;
  canUndo: boolean;
  canRedo: boolean;
  onUndo: () => void;
  onRedo: () => void;
  zoom: number;
  onZoomChange: (z: number) => void;
  romView: boolean;
  onToggleRomView: () => void;
  showGrid: boolean;
  onToggleGrid: () => void;
  showAttrGrid: boolean;
  onToggleAttrGrid: () => void;
  showCollision: boolean;
  onToggleCollision: () => void;
  onNew: () => void;
  onLoadFile: () => void;
  onSave: () => void;
  onCompileRom: () => void;
  onRunGame: () => void;
  onValidate: () => void;
  onDescribe: () => void;
  onDownload: () => void;
  isCompiling: boolean;
  isRunning: boolean;
  isDirty: boolean;
}

export const Toolbar: React.FC<ToolbarProps> = ({
  activeTool,
  onSelectTool,
  groundSelection,
  onShiftGround,
  onClearGroundSelection,
  boxSelection = null,
  hasClipboard = false,
  onEraseBoxSelection,
  onCopyBoxSelection,
  onPasteBoxSelection,
  onDuplicateBoxSelection,
  onFillBoxSelection,
  onClearBoxSelection,
  symmetryX,
  onToggleSymmetryX,
  canUndo,
  canRedo,
  onUndo,
  onRedo,
  zoom,
  onZoomChange,
  romView,
  onToggleRomView,
  showGrid,
  onToggleGrid,
  showAttrGrid,
  onToggleAttrGrid,
  showCollision,
  onToggleCollision,
  onNew,
  onLoadFile,
  onSave,
  onCompileRom,
  onRunGame,
  onValidate,
  onDescribe,
  onDownload,
  isCompiling,
  isRunning,
  isDirty,
}) => {
  return (
    <div className="toolbar">
      <div className="tool-group">
        <button className="btn btn-primary" onClick={onNew} title="Create New Arena">
          ➕ New
        </button>
        <button className="btn" onClick={onLoadFile} title="Import Arena JSON from Disk">
          📂 Import
        </button>
        <button
          className={`btn ${isDirty ? 'btn-warning' : 'btn-success'}`}
          onClick={onSave}
          title="Save Arena to arenas/<id>.json"
        >
          {isDirty ? '💾 Save*' : '💾 Save'}
        </button>
        <button
          className="btn btn-compile"
          onClick={onCompileRom}
          disabled={isCompiling}
          title="Compile arenas & build build/Bowkai.nes + dist/Bowkai.nes"
        >
          {isCompiling ? '⏳ Compiling...' : '🔨 Compile ROM'}
        </button>
        <button
          className="btn btn-run"
          onClick={onRunGame}
          disabled={isCompiling || isRunning}
          title="Launch build/Bowkai.nes in FCEUX / Mesen"
        >
          {isRunning ? '⏳ Launching...' : '▶️ Run Game'}
        </button>
        <button className="btn" onClick={onValidate} title="Run compiler validation & NES attribute checks">
          ✓ Validate
        </button>
        <button className="btn btn-accent" onClick={onDescribe} title="Inspect semantic Markdown/JSON arena summary">
          🤖 Describe
        </button>
        <button className="btn" onClick={onDownload} title="Download JSON">
          ⬇️ Export
        </button>
      </div>

      <div className="tool-divider" />

      <div className="tool-group">
        {(
          [
            ['select', '↖️ Select (V)'],
            ['brush', '🖌️ Brush (B)'],
            ['eraser', '🧽 Erase (E)'],
            ['rect', '▭ Rect (R)'],
            ['fill', '🪣 Fill (G)'],
            ['eyedropper', '💉 Pick (I)'],
            ['ground', '⛰️ Ground (H)'],
          ] as Array<[ToolType, string]>
        ).map(([id, label]) => (
          <button
            key={id}
            className={`btn ${activeTool === id ? 'active' : ''}`}
            onClick={() => onSelectTool(id)}
            title={
              id === 'select'
                ? 'Click entity to edit/move, or drag a rectangle to select, move, erase, copy, or fill groups (V)'
                : id === 'rect'
                ? 'Draw filled rectangle with any terrain tile or custom element/stamp (R)'
                : id === 'fill'
                ? 'Flood-fill contiguous area with any terrain tile or custom element/stamp (G)'
                : id === 'ground'
                ? 'Drag across ground columns to select, then Raise (↑) or Lower (↓) platforms from below'
                : undefined
            }
          >
            {label}
          </button>
        ))}

        {boxSelection && (
          <div className="box-select-bar">
            <span className="box-sel-badge" title="Active rectangle selection (drag inside to move, or use Arrow keys)">
              ▭ {boxSelection.x1 - boxSelection.x0 + 1}×{boxSelection.y1 - boxSelection.y0 + 1}
            </span>
            <button
              className="btn btn-warning"
              onClick={onEraseBoxSelection}
              title="Erase all tiles, elements & entities inside selection (Delete / Backspace)"
            >
              🗑️ Erase
            </button>
            <button
              className="btn btn-success"
              onClick={onDuplicateBoxSelection}
              title="Duplicate selected group (Ctrl+D)"
            >
              📑 Dup
            </button>
            <button
              className="btn"
              onClick={onCopyBoxSelection}
              title="Copy selected group (Ctrl+C)"
            >
              📋 Copy
            </button>
            {hasClipboard && (
              <button
                className="btn"
                onClick={onPasteBoxSelection}
                title="Paste copied group (Ctrl+V)"
              >
                📌 Paste
              </button>
            )}
            <button
              className="btn"
              onClick={onFillBoxSelection}
              title="Fill selection rectangle with active tile or element"
            >
              🪣 Fill
            </button>
            <button
              className="btn"
              onClick={onClearBoxSelection}
              title="Clear selection (Esc)"
            >
              ✕
            </button>
          </div>
        )}

        {(activeTool === 'ground' || groundSelection) && (
          <div className="ground-sculpt-bar">
            {groundSelection ? (
              <>
                <span className="ground-sel-badge" title="Selected ground columns">
                  Cols {groundSelection.c0}..{groundSelection.c1} ({groundSelection.c1 - groundSelection.c0 + 1})
                </span>
                <button
                  className="btn btn-success"
                  onClick={() => onShiftGround(-1)}
                  title="Raise selected ground 1 tile from below (ArrowUp; Shift+ArrowUp for 2)"
                >
                  ⬆️ Raise
                </button>
                <button
                  className="btn btn-warning"
                  onClick={() => onShiftGround(1)}
                  title="Lower selected ground 1 tile (ArrowDown; Shift+ArrowDown for 2)"
                >
                  ⬇️ Lower
                </button>
                <button
                  className="btn"
                  onClick={onClearGroundSelection}
                  title="Clear ground selection (Esc)"
                >
                  ✕
                </button>
              </>
            ) : (
              <span className="ground-sel-hint">Drag across ground to select cols</span>
            )}
          </div>
        )}

        <button
          className={`btn ${symmetryX ? 'active-sym' : ''}`}
          onClick={onToggleSymmetryX}
          title="Mirror horizontal edits across column 15/16 (flips / <-> \\ and T <-> R)"
        >
          🪞 Sym X
        </button>
      </div>

      <div className="tool-divider" />

      <div className="tool-group">
        <button className="btn" disabled={!canUndo} onClick={onUndo} title="Undo (Ctrl+Z)">
          ↩️
        </button>
        <button className="btn" disabled={!canRedo} onClick={onRedo} title="Redo (Ctrl+Y)">
          ↪️
        </button>
      </div>

      <div className="tool-divider" />

      <div className="tool-group">
        <button
          className={`btn ${romView ? 'active' : ''}`}
          onClick={onToggleRomView}
          title="Render exact NES ROM output (autotiled metatiles, runtime backdrop, per-stage palettes & 2x2 hardware attributes)"
        >
          📺 ROM View
        </button>
        <button className={`btn ${showGrid ? 'active' : ''}`} onClick={onToggleGrid} title="8x8 Tile Grid">
          # Grid
        </button>
        <button
          className={`btn ${showAttrGrid ? 'active' : ''}`}
          onClick={onToggleAttrGrid}
          title="Show NES 2x2 Attribute Blocks & Color Clash warnings"
        >
          🎨 2×2 Attr
        </button>
        <button
          className={`btn ${showCollision ? 'active' : ''}`}
          onClick={onToggleCollision}
          title="Highlight Solid / One-Way / Spike Collision"
        >
          🧱 Col
        </button>
        <select
          className="select-input zoom-select"
          value={zoom}
          onChange={(e) => onZoomChange(Number(e.target.value))}
          title="Canvas Zoom"
        >
          <option value={1}>1× (Overview)</option>
          <option value={2}>2× (512px)</option>
          <option value={3}>3× (768px)</option>
          <option value={4}>4× (1024px)</option>
        </select>
      </div>
    </div>
  );
};
