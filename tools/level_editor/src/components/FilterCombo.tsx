import React, { useState, useRef, useEffect } from 'react';

export interface FilterOption {
  value: string;
  label: string;
  meta?: string;
}

interface FilterComboProps {
  value: string;
  options: FilterOption[];
  onChange: (value: string) => void;
  placeholder?: string;
  className?: string;
}

export const FilterCombo: React.FC<FilterComboProps> = ({
  value,
  options,
  onChange,
  placeholder = 'Select arena...',
  className = '',
}) => {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState('');
  const wrapRef = useRef<HTMLDivElement>(null);

  const selected = options.find((o) => o.value === value);
  const displayValue = open ? query : selected ? selected.label : value;

  useEffect(() => {
    const onDocClick = (e: MouseEvent) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', onDocClick);
    return () => document.removeEventListener('mousedown', onDocClick);
  }, []);

  const q = query.trim().toLowerCase();
  const filtered = q
    ? options.filter((o) => o.label.toLowerCase().includes(q) || o.value.toLowerCase().includes(q))
    : options;

  return (
    <div ref={wrapRef} className={`filter-combo ${className}`}>
      <input
        className="filter-combo-input"
        value={displayValue}
        placeholder={placeholder}
        onFocus={() => {
          setQuery('');
          setOpen(true);
        }}
        onChange={(e) => {
          setQuery(e.target.value);
          setOpen(true);
        }}
      />
      {open && (
        <div className="filter-combo-menu">
          {filtered.length === 0 ? (
            <div className="filter-combo-empty">No matching arenas</div>
          ) : (
            filtered.map((opt) => (
              <button
                key={opt.value}
                className={`filter-combo-item ${opt.value === value ? 'selected' : ''}`}
                onClick={() => {
                  onChange(opt.value);
                  setOpen(false);
                }}
              >
                <span className="combo-label">{opt.label}</span>
                {opt.meta && <span className="combo-meta">{opt.meta}</span>}
              </button>
            ))
          )}
        </div>
      )}
    </div>
  );
};
