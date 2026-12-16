import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { BG_THEMES, BgThemeDef, nesHexToRgb } from '../model/Arena';
import {
  TilesetDraftSummary,
  copyTilesetPalettes,
  deleteTilesetDraft,
  deleteTilesetRemote,
  fetchTilesetDrafts,
  fetchTilesets,
  transferTilesetElements,
} from '../io/api';

interface TilesetGalleryProps {
  activeThemeId: string;
  assetRev: number;
  onBuildNew: () => void;
  onEditTileset: (tilesetId: string, elementId?: string) => void;
  onUseInLevel: (themeId: string, defaultSky: string) => void;
  onOpenChrEditor: (themeId: string) => void;
  onThemesChanged: (updatedThemes: BgThemeDef[]) => void;
}

const ROLE_COLORS: Record<string, { label: string; color: string }> = {
  solid:     { label: 'Solid',     color: '#86efac' },
  breakable: { label: 'Breakable', color: '#fb923c' },
  oneway:    { label: '1-Way',     color: '#fde047' },
  bridge:    { label: 'Bridge',    color: '#f59e0b' },
  hazard:    { label: 'Hazard',    color: '#fca5a5' },
  slope_l:   { label: 'Slope /',   color: '#c4b5fd' },
  slope_r:   { label: 'Slope \\',  color: '#f0abfc' },
  ladder:    { label: 'Ladder',    color: '#fdba74' },
  decor:     { label: 'Decor',     color: '#7dd3fc' },
};

export const TilesetGallery: React.FC<TilesetGalleryProps> = ({
  activeThemeId,
  assetRev,
  onBuildNew,
  onEditTileset,
  onUseInLevel,
  onOpenChrEditor,
  onThemesChanged,
}) => {
  const [themes, setThemes] = useState<BgThemeDef[]>(BG_THEMES);
  const [freeBanks, setFreeBanks] = useState<number[]>([]);
  const [drafts, setDrafts] = useState<TilesetDraftSummary[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [search, setSearch] = useState<string>('');
  const [showBuiltins, setShowBuiltins] = useState<boolean>(false);
  const [selectedByTs, setSelectedByTs] = useState<Record<string, string[]>>({});
  const [moveTargetByTs, setMoveTargetByTs] = useState<Record<string, string>>({});
  const [transferringTs, setTransferringTs] = useState<string | null>(null);
  const [palSourceByTs, setPalSourceByTs] = useState<Record<string, string>>({});
  const [copyingPalTs, setCopyingPalTs] = useState<string | null>(null);

  const q = assetRev > 0 ? `?v=${assetRev}` : '';

  const refreshAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [tsRes, drRes] = await Promise.all([fetchTilesets(), fetchTilesetDrafts()]);
      setThemes(tsRes.themes);
      setFreeBanks(tsRes.freeBanks);
      setDrafts(drRes);
      onThemesChanged(tsRes.themes);
    } catch (err: any) {
      setError(err.message || 'Failed to load tileset gallery');
    } finally {
      setLoading(false);
    }
  }, [onThemesChanged]);

  useEffect(() => {
    refreshAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [assetRev]);

  const query = search.trim().toLowerCase();

  const customThemes = useMemo(() => {
    const list = themes.filter((t) => t.custom);
    if (!query) return list;
    return list.filter(
      (t) =>
        t.name.toLowerCase().includes(query) ||
        t.id.toLowerCase().includes(query) ||
        (t.elements ?? []).some(
          (el) => el.name.toLowerCase().includes(query) || el.id.toLowerCase().includes(query)
        )
    );
  }, [themes, query]);

  const builtinThemes = useMemo(() => {
    const list = themes.filter((t) => !t.custom);
    if (!query) return list;
    return list.filter((t) => t.name.toLowerCase().includes(query) || t.id.toLowerCase().includes(query));
  }, [themes, query]);

  const savedCustomIds = useMemo(() => new Set(themes.filter((t) => t.custom).map((t) => t.id)), [themes]);

  const filteredDrafts = useMemo(() => {
    if (!query) return drafts;
    return drafts.filter(
      (d) =>
        d.name.toLowerCase().includes(query) ||
        d.id.toLowerCase().includes(query) ||
        (d.sourceLabel || '').toLowerCase().includes(query)
    );
  }, [drafts, query]);

  const handleDeleteTileset = async (ts: BgThemeDef) => {
    if (!window.confirm(`Delete custom tileset '${ts.name}' (${ts.id}) and free CHR Bank ${ts.chr0}?`)) return;
    setError(null);
    try {
      const res = await deleteTilesetRemote(ts.id);
      if (!res.success) throw new Error(res.error || 'Failed to delete tileset');
      await refreshAll();
    } catch (err: any) {
      setError(err.message);
    }
  };

  const handleDeleteDraft = async (d: TilesetDraftSummary) => {
    if (!window.confirm(`Delete saved draft '${d.name}' (${d.id})?`)) return;
    setError(null);
    try {
      const res = await deleteTilesetDraft(d.id);
      if (res.success && res.drafts) setDrafts(res.drafts);
    } catch (err: any) {
      setError(err.message);
    }
  };

  const allCustomThemes = useMemo(() => themes.filter((t) => t.custom), [themes]);

  const toggleSelectElement = (tid: string, elId: string) => {
    setSelectedByTs((prev) => {
      const cur = prev[tid] ?? [];
      const next = cur.includes(elId) ? cur.filter((x) => x !== elId) : [...cur, elId];
      return { ...prev, [tid]: next };
    });
  };

  const handleTransferSelected = async (sourceTs: BgThemeDef, mode: 'move' | 'copy') => {
    const sel = selectedByTs[sourceTs.id] ?? [];
    if (sel.length === 0) return;
    const others = allCustomThemes.filter((t) => t.id !== sourceTs.id);
    const targetId = moveTargetByTs[sourceTs.id] && others.some((t) => t.id === moveTargetByTs[sourceTs.id])
      ? moveTargetByTs[sourceTs.id]
      : others[0]?.id;
    if (!targetId) return;
    setError(null);
    setStatusMsg(null);
    setTransferringTs(sourceTs.id);
    try {
      const res = await transferTilesetElements({
        targetTilesetId: targetId,
        sourceTilesetId: sourceTs.id,
        sourceElementIds: sel,
        mode,
        remapPalette: true,
      });
      if (!res.success) throw new Error(res.error || `Failed to ${mode} elements`);
      setSelectedByTs((prev) => ({ ...prev, [sourceTs.id]: [] }));
      const dstName = others.find((t) => t.id === targetId)?.name || targetId;
      setStatusMsg(
        `${mode === 'move' ? 'Moved' : 'Copied'} ${res.movedIds?.length ?? sel.length} element(s) from '${sourceTs.name}' → '${dstName}'`
      );
      await refreshAll();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setTransferringTs(null);
    }
  };

  const handleCopyPalettesToTileset = async (targetTs: BgThemeDef) => {
    const others = themes.filter((t) => t.id !== targetTs.id);
    const sourceId = palSourceByTs[targetTs.id] && others.some((t) => t.id === palSourceByTs[targetTs.id])
      ? palSourceByTs[targetTs.id]
      : others[0]?.id;
    if (!sourceId) return;
    const srcName = others.find((t) => t.id === sourceId)?.name || sourceId;
    if (
      !window.confirm(
        `Replace all 4 BG subpalettes (P0–P3) of '${targetTs.name}' with palettes from '${srcName}'?`
      )
    ) {
      return;
    }
    setError(null);
    setStatusMsg(null);
    setCopyingPalTs(targetTs.id);
    try {
      const res = await copyTilesetPalettes({
        sourceTilesetId: sourceId,
        targetTilesetId: targetTs.id,
      });
      if (!res.success) throw new Error(res.error || 'Failed to copy palettes');
      setStatusMsg(`Copied P0–P3 palettes from '${srcName}' → '${targetTs.name}'`);
      await refreshAll();
    } catch (err: any) {
      setError(err.message);
    } finally {
      setCopyingPalTs(null);
    }
  };

  return (
    <div
      style={{
        flex: 1,
        overflowY: 'auto',
        padding: '16px 22px 28px',
        background: '#020617',
        color: '#e2e8f0',
        display: 'flex',
        flexDirection: 'column',
        gap: 18,
      }}
    >
      {/* Top Action & Filter Bar */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: 12,
          background: '#0f172a',
          border: '1px solid #334155',
          borderRadius: 8,
          padding: '12px 16px',
        }}
      >
        <div>
          <div style={{ fontSize: 16, fontWeight: 700, color: '#f8fafc' }}>
            🧩 Imported Tilesets Gallery
          </div>
          <div style={{ fontSize: 12, color: '#94a3b8', marginTop: 2 }}>
            Click any tileset or individual grouped element to jump straight back into editing ·{' '}
            <strong style={{ color: '#86efac' }}>{themes.filter((t) => t.custom).length}</strong> custom tileset(s) ·{' '}
            <strong style={{ color: '#7dd3fc' }}>{drafts.length}</strong> draft(s) ·{' '}
            <strong style={{ color: '#fde047' }}>{freeBanks.length}</strong> free 4KB CHR bank(s)
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
          <input
            className="text-input"
            style={{ width: 220, fontSize: 12 }}
            placeholder="🔍 Search tilesets or elements…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <button className="btn btn-sm" onClick={refreshAll} disabled={loading} title="Reload tilesets & drafts from disk">
            🔄 Refresh
          </button>
          <button
            className="btn btn-sm btn-accent"
            style={{ fontWeight: 700 }}
            onClick={onBuildNew}
            title="Import PNG sprite sheet(s) into a new NES custom tileset"
          >
            ➕ Build New Tileset
          </button>
        </div>
      </div>

      {statusMsg && (
        <div
          style={{
            padding: '8px 12px',
            background: '#064e3b',
            border: '1px solid #10b981',
            borderRadius: 6,
            color: '#a7f3d0',
            fontSize: 12,
            display: 'flex',
            justifyContent: 'space-between',
          }}
        >
          <span>✓ {statusMsg}</span>
          <button className="btn-mini" onClick={() => setStatusMsg(null)}>
            Dismiss
          </button>
        </div>
      )}

      {error && (
        <div className="check-item err" style={{ padding: '8px 12px', borderRadius: 6 }}>
          {error}
        </div>
      )}

      {/* Section 1: Imported / Custom Tilesets */}
      <section style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
          <h3 style={{ margin: 0, fontSize: 14, color: '#f8fafc' }}>
            Saved Custom Tilesets ({customThemes.length})
          </h3>
        </div>

        {loading && customThemes.length === 0 ? (
          <div style={{ color: '#94a3b8', fontSize: 13 }}>Loading imported tilesets…</div>
        ) : customThemes.length === 0 ? (
          <div
            style={{
              background: '#0f172a',
              border: '1px dashed #334155',
              borderRadius: 8,
              padding: 28,
              textAlign: 'center',
              color: '#94a3b8',
            }}
          >
            <div style={{ fontSize: 14, marginBottom: 8 }}>
              {query ? `No imported tilesets match "${search}".` : 'No custom tilesets saved yet.'}
            </div>
            {!query && (
              <button className="btn btn-accent" onClick={onBuildNew}>
                ➕ Import PNG &amp; Build First Tileset
              </button>
            )}
          </div>
        ) : (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(460px, 1fr))', gap: 14 }}>
            {customThemes.map((ts) => {
              const isActive = ts.id === activeThemeId;
              const skyHex = ts.defaultSky || ts.palettes?.[0]?.[0] || '0x21';
              const skyRgb = nesHexToRgb(skyHex);
              const elements = ts.elements ?? [];
              const matchingElements = query
                ? elements.filter(
                    (el) =>
                      el.name.toLowerCase().includes(query) ||
                      el.id.toLowerCase().includes(query) ||
                      ts.name.toLowerCase().includes(query) ||
                      ts.id.toLowerCase().includes(query)
                  )
                : elements;

              return (
                <div
                  key={ts.id}
                  style={{
                    background: '#0f172a',
                    border: isActive ? '2px solid #38bdf8' : '1px solid #334155',
                    borderRadius: 8,
                    padding: 14,
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 10,
                  }}
                >
                  {/* Card Header */}
                  <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 10 }}>
                    <div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                        <span style={{ fontSize: 15, fontWeight: 700, color: '#f8fafc' }}>{ts.name}</span>
                        {isActive && (
                          <span
                            className="badge"
                            style={{ background: '#0369a1', color: '#e0f2fe', fontSize: 10 }}
                          >
                            Active in Level
                          </span>
                        )}
                      </div>
                      <div style={{ fontSize: 11, color: '#94a3b8', marginTop: 2 }}>
                        <code>{ts.id}</code> · CHR0 Bank <strong>{ts.chr0}</strong> ·{' '}
                        <strong>{elements.length}</strong> grouped element{elements.length === 1 ? '' : 's'} · Sky{' '}
                        <code>{skyHex}</code>
                      </div>
                    </div>

                    <div style={{ display: 'flex', gap: 5, flexWrap: 'wrap', justifyContent: 'flex-end' }}>
                      <button
                        className="btn-mini active"
                        style={{ background: '#0284c7', borderColor: '#38bdf8', color: '#fff', fontWeight: 700 }}
                        onClick={() => onEditTileset(ts.id)}
                        title="Open this tileset in the Guided Builder (Step 2) to edit grouped elements & palettes"
                      >
                        ✏️ Edit Tileset
                      </button>
                      <button
                        className="btn-mini"
                        style={{ borderColor: '#22c55e', color: '#86efac' }}
                        onClick={() => onUseInLevel(ts.id, skyHex)}
                        title="Apply this tileset to the active level and switch to the Level Editor"
                      >
                        🗺️ Use in Level
                      </button>
                      <button
                        className="btn-mini"
                        onClick={() => onOpenChrEditor(ts.id)}
                        title="Inspect or edit raw 8×8 tiles in the CHR Tile Editor"
                      >
                        🎨 CHR
                      </button>
                      <button
                        className="btn-mini"
                        style={{ borderColor: '#7f1d1d', color: '#fca5a5' }}
                        onClick={() => handleDeleteTileset(ts)}
                        title="Delete custom tileset & free its 4KB CHR bank"
                      >
                        🗑️
                      </button>
                    </div>
                  </div>

                  {/* 4 NES Hardware Subpalettes + Quick Copy Palettes From */}
                  {ts.palettes && ts.palettes.length === 4 && (
                    <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', alignItems: 'center' }}>
                      {ts.palettes.map((pal, pi) => (
                        <div
                          key={pi}
                          style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: 3,
                            background: '#020617',
                            border: '1px solid #1e293b',
                            borderRadius: 4,
                            padding: '2px 6px',
                          }}
                        >
                          <span style={{ fontSize: 10, color: '#94a3b8', fontWeight: 700, marginRight: 2 }}>
                            P{pi}
                          </span>
                          {pal.map((hx, ci) => (
                            <span
                              key={ci}
                              title={`P${pi}[${ci}] = ${hx}`}
                              style={{
                                width: 12,
                                height: 12,
                                borderRadius: 2,
                                background: nesHexToRgb(hx),
                                border: '1px solid rgba(255,255,255,0.28)',
                                display: 'inline-block',
                              }}
                            />
                          ))}
                        </div>
                      ))}

                      {(() => {
                        const palSources = themes.filter((t) => t.id !== ts.id);
                        if (palSources.length === 0) return null;
                        const effSource =
                          palSourceByTs[ts.id] && palSources.some((t) => t.id === palSourceByTs[ts.id])
                            ? palSourceByTs[ts.id]
                            : palSources[0].id;
                        return (
                          <div style={{ display: 'inline-flex', alignItems: 'center', gap: 5, marginLeft: 'auto' }}>
                            <span style={{ fontSize: 10, color: '#94a3b8' }}>📋 Copy Pals:</span>
                            <select
                              value={effSource}
                              onChange={(e) =>
                                setPalSourceByTs((prev) => ({ ...prev, [ts.id]: e.target.value }))
                              }
                              style={{
                                background: '#020617',
                                color: '#e2e8f0',
                                border: '1px solid #334155',
                                borderRadius: 4,
                                padding: '2px 6px',
                                fontSize: 10,
                                maxWidth: 165,
                              }}
                            >
                              {palSources.map((src) => (
                                <option key={src.id} value={src.id}>
                                  {src.name} {src.custom ? '(custom)' : '(built-in)'}
                                </option>
                              ))}
                            </select>
                            <button
                              className="btn-mini"
                              disabled={copyingPalTs === ts.id}
                              style={{
                                borderColor: '#38bdf8',
                                color: '#7dd3fc',
                                fontSize: 10,
                                padding: '2px 7px',
                              }}
                              onClick={() => handleCopyPalettesToTileset(ts)}
                              title="Replace P0–P3 on this tileset with P0–P3 from the chosen tileset (for single-palette or >4 visualization, click Edit Tileset)"
                            >
                              {copyingPalTs === ts.id ? '...' : 'Apply'}
                            </button>
                          </div>
                        );
                      })()}
                    </div>
                  )}

                  {/* Cross-Tileset Move / Copy Bar (appears when 2+ custom tilesets exist & >=1 tile/group selected) */}
                  {(() => {
                    const others = allCustomThemes.filter((t) => t.id !== ts.id);
                    const sel = selectedByTs[ts.id] ?? [];
                    const effTarget =
                      moveTargetByTs[ts.id] && others.some((t) => t.id === moveTargetByTs[ts.id])
                        ? moveTargetByTs[ts.id]
                        : others[0]?.id ?? '';
                    if (others.length === 0 || sel.length === 0) return null;
                    const busy = transferringTs === ts.id;
                    return (
                      <div
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          gap: 6,
                          flexWrap: 'wrap',
                          padding: '6px 8px',
                          background: '#172554',
                          border: '1px solid #38bdf8',
                          borderRadius: 5,
                          fontSize: 11,
                        }}
                      >
                        <strong style={{ color: '#bae6fd' }}>{sel.length} selected</strong>
                        <span style={{ color: '#94a3b8' }}>→ Target:</span>
                        <select
                          className="select-input"
                          style={{ fontSize: 11 }}
                          value={effTarget}
                          onChange={(e) => setMoveTargetByTs((prev) => ({ ...prev, [ts.id]: e.target.value }))}
                          disabled={busy}
                        >
                          {others.map((o) => (
                            <option key={o.id} value={o.id}>
                              {o.name} ({o.id})
                            </option>
                          ))}
                        </select>
                        <button
                          className="btn-mini active"
                          style={{ background: '#b45309', borderColor: '#f59e0b', color: '#fff', fontWeight: 700 }}
                          disabled={busy || !effTarget}
                          onClick={() => handleTransferSelected(ts, 'move')}
                        >
                          {busy ? 'Moving…' : '📦 Move →'}
                        </button>
                        <button
                          className="btn-mini"
                          disabled={busy || !effTarget}
                          onClick={() => handleTransferSelected(ts, 'copy')}
                        >
                          📋 Copy →
                        </button>
                        <button
                          className="btn-mini"
                          style={{ marginLeft: 'auto' }}
                          onClick={() => setSelectedByTs((prev) => ({ ...prev, [ts.id]: [] }))}
                        >
                          Clear
                        </button>
                      </div>
                    );
                  })()}

                  {/* Grouped Elements Thumbnail Grid (click thumbnail to edit; check box to move/copy to another tileset) */}
                  {matchingElements.length > 0 && (
                    <div
                      style={{
                        display: 'grid',
                        gridTemplateColumns: 'repeat(auto-fill, minmax(92px, 1fr))',
                        gap: 6,
                        background: '#020617',
                        border: '1px solid #1e293b',
                        borderRadius: 6,
                        padding: 8,
                        maxHeight: 270,
                        overflowY: 'auto',
                      }}
                    >
                      {matchingElements.map((el) => {
                        const rmeta = ROLE_COLORS[el.role] ?? ROLE_COLORS.decor;
                        const canTransfer = allCustomThemes.length > 1;
                        const isChecked = (selectedByTs[ts.id] ?? []).includes(el.id);
                        return (
                          <div
                            key={el.id}
                            style={{
                              position: 'relative',
                              background: isChecked ? '#172554' : '#0f172a',
                              border: isChecked ? '1px solid #38bdf8' : '1px solid #1e293b',
                              borderRadius: 5,
                              padding: 5,
                              display: 'flex',
                              flexDirection: 'column',
                              alignItems: 'center',
                              gap: 4,
                              color: '#e2e8f0',
                              textAlign: 'center',
                            }}
                          >
                            {canTransfer && (
                              <input
                                type="checkbox"
                                checked={isChecked}
                                onChange={() => toggleSelectElement(ts.id, el.id)}
                                title={`Select '${el.name}' to move or copy to another tileset`}
                                style={{
                                  position: 'absolute',
                                  top: 4,
                                  left: 4,
                                  margin: 0,
                                  cursor: 'pointer',
                                  accentColor: '#38bdf8',
                                  zIndex: 2,
                                }}
                              />
                            )}
                            <button
                              type="button"
                              onClick={() => onEditTileset(ts.id, el.id)}
                              title={`Click to edit '${el.name}' (${el.w}×${el.h} · ${rmeta.label} · P${el.defaultPal})`}
                              style={{
                                width: '100%',
                                background: 'transparent',
                                border: 'none',
                                padding: 0,
                                cursor: 'pointer',
                                display: 'flex',
                                flexDirection: 'column',
                                alignItems: 'center',
                                gap: 4,
                                color: 'inherit',
                                textAlign: 'center',
                              }}
                            >
                              <div
                                style={{
                                  width: '100%',
                                  height: 48,
                                  background: skyRgb,
                                  borderRadius: 3,
                                  display: 'flex',
                                  alignItems: 'center',
                                  justifyContent: 'center',
                                  overflow: 'hidden',
                                }}
                              >
                                <img
                                  src={`/themes/${ts.id}/elements/${el.id}_p${el.defaultPal}.png${q}`}
                                  alt={el.name}
                                  style={{
                                    imageRendering: 'pixelated',
                                    maxWidth: '92%',
                                    maxHeight: '92%',
                                    objectFit: 'contain',
                                  }}
                                />
                              </div>
                              <span
                                style={{
                                  fontSize: 10,
                                  fontWeight: 600,
                                  maxWidth: '100%',
                                  overflow: 'hidden',
                                  textOverflow: 'ellipsis',
                                  whiteSpace: 'nowrap',
                                }}
                              >
                                {el.name}
                              </span>
                              <span style={{ fontSize: 9, color: rmeta.color }}>
                                {el.w}×{el.h} · {rmeta.label} · P{el.defaultPal}
                              </span>
                            </button>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* Section 2: Saved Drafts (In Progress) */}
      <section style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
        <h3 style={{ margin: 0, fontSize: 14, color: '#f8fafc' }}>
          Saved Drafts ({filteredDrafts.length})
        </h3>
        {filteredDrafts.length === 0 ? (
          <div style={{ fontSize: 12, color: '#64748b' }}>
            No saved drafts. Click <strong>💾 Save Draft</strong> inside the Tileset Builder at any time to save work in progress.
          </div>
        ) : (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(300px, 1fr))', gap: 10 }}>
            {filteredDrafts.map((d) => {
              const hasSavedTs = savedCustomIds.has(d.id);
              return (
                <div
                  key={d.id}
                  style={{
                    background: '#0f172a',
                    border: '1px solid #334155',
                    borderRadius: 7,
                    padding: '10px 12px',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 6,
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 6 }}>
                    <strong style={{ fontSize: 13, color: '#f8fafc' }}>{d.name}</strong>
                    <span
                      className="badge"
                      style={{
                        background: hasSavedTs ? '#14532d' : '#1e293b',
                        color: hasSavedTs ? '#86efac' : '#fde047',
                        fontSize: 10,
                      }}
                    >
                      {hasSavedTs ? 'Published + Draft' : `Draft · Step ${d.step}`}
                    </span>
                  </div>
                  <div style={{ fontSize: 11, color: '#94a3b8' }}>
                    <code>{d.id}</code> · <strong>{d.keptCount}</strong> / {d.totalBoxes} kept
                    {d.sourceLabel ? ` · ${d.sourceLabel}` : ''}
                  </div>
                  <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginTop: 2 }}>
                    <span style={{ fontSize: 10, color: '#64748b' }}>
                      {d.updatedAt ? new Date(d.updatedAt).toLocaleString() : ''}
                    </span>
                    <div style={{ display: 'flex', gap: 5 }}>
                      <button
                        className="btn-mini active"
                        style={{ background: '#0284c7', borderColor: '#38bdf8', color: '#fff' }}
                        onClick={() => onEditTileset(d.id)}
                      >
                        ▶ Open Draft
                      </button>
                      <button
                        className="btn-mini"
                        style={{ borderColor: '#7f1d1d', color: '#fca5a5' }}
                        onClick={() => handleDeleteDraft(d)}
                        title="Delete draft file"
                      >
                        🗑️
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* Section 3: Collapsible Built-in World Tilesets */}
      <section style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        <button
          type="button"
          className="btn-mini"
          style={{ alignSelf: 'flex-start', padding: '4px 10px', fontSize: 12 }}
          onClick={() => setShowBuiltins((v) => !v)}
        >
          {showBuiltins ? '▾' : '▸'} Built-in NES World Tilesets ({builtinThemes.length})
        </button>
        {showBuiltins && (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(240px, 1fr))', gap: 8 }}>
            {builtinThemes.map((t) => (
              <div
                key={t.id}
                style={{
                  background: '#0f172a',
                  border: t.id === activeThemeId ? '1px solid #38bdf8' : '1px solid #1e293b',
                  borderRadius: 6,
                  padding: '8px 10px',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: 8,
                }}
              >
                <div>
                  <div style={{ fontSize: 12, fontWeight: 700, color: '#f8fafc' }}>{t.name}</div>
                  <div style={{ fontSize: 10, color: '#94a3b8' }}>
                    <code>{t.id}</code> · Bank {t.chr0}
                  </div>
                </div>
                <div style={{ display: 'flex', gap: 4 }}>
                  <button
                    className="btn-mini"
                    onClick={() => onUseInLevel(t.id, t.defaultSky)}
                    title="Switch active level to this tileset"
                  >
                    🗺️ Use
                  </button>
                  <button
                    className="btn-mini"
                    onClick={() => onOpenChrEditor(t.id)}
                    title="Open raw CHR bank in Tile Editor"
                  >
                    🎨 CHR
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  );
};
