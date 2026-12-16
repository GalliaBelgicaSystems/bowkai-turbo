import React from 'react';

export type ToolType = 'brush' | 'eraser' | 'rect' | 'fill' | 'eyedropper';

interface ToolbarProps {
  activeTool: ToolType;
  onSelectTool: (t: ToolType) => void;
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
            ['brush', '🖌️ Brush (B)'],
            ['eraser', '🧽 Erase (E)'],
            ['rect', '▭ Rect (R)'],
            ['fill', '🪣 Fill (G)'],
            ['eyedropper', '💉 Pick (I)'],
          ] as Array<[ToolType, string]>
        ).map(([id, label]) => (
          <button
            key={id}
            className={`btn ${activeTool === id ? 'active' : ''}`}
            onClick={() => onSelectTool(id)}
          >
            {label}
          </button>
        ))}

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
