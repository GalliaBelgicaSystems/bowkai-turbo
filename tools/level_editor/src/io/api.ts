import { ArenaData } from '../model/Arena';

export interface ArenaListItem {
  id: string;
  name: string;
  index: number;
  hazards: number;
}

export async function fetchArenaList(): Promise<{ arenas: ArenaListItem[]; order: string[] }> {
  const res = await fetch('/api/arenas');
  const body = await res.json();
  if (!res.ok || !body.success) throw new Error(body.error || 'Failed to fetch arena list');
  return { arenas: body.arenas || [], order: body.order || [] };
}

export async function fetchArenaData(id: string): Promise<ArenaData> {
  const res = await fetch(`/api/arena?id=${encodeURIComponent(id)}`);
  const body = await res.json();
  if (!res.ok || !body.success) throw new Error(body.error || `Failed to load arena ${id}`);
  return body.data;
}

export async function saveArenaToServer(
  data: ArenaData,
  previousId?: string | null
): Promise<{ success: boolean; id?: string; path?: string; order?: string[]; error?: string }> {
  const res = await fetch('/api/save-arena', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id: data.id, data, previousId: previousId ?? null }),
  });
  return await res.json();
}

export async function deleteArenaOnServer(
  id: string
): Promise<{ success: boolean; order?: string[]; error?: string }> {
  const res = await fetch('/api/delete-arena', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ id }),
  });
  return await res.json();
}

export async function reorderArenasOnServer(
  order: string[]
): Promise<{ success: boolean; order?: string[]; error?: string }> {
  const res = await fetch('/api/reorder-arenas', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ order }),
  });
  return await res.json();
}

export async function validateArenaRemote(
  data: ArenaData,
  strict = false
): Promise<{ ok: boolean; errors: string[]; warnings: string[]; stats?: any; error?: string }> {
  const res = await fetch('/api/validate-arena', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ data, strict }),
  });
  return await res.json();
}

export async function describeArenaRemote(
  data: ArenaData,
  format: 'markdown' | 'json' = 'markdown'
): Promise<{ success: boolean; output?: string; error?: string }> {
  const res = await fetch('/api/describe-arena', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ data, format }),
  });
  return await res.json();
}

export async function compileRomRemote(): Promise<{
  success: boolean;
  log?: string;
  romPath?: string[];
  error?: string;
}> {
  const res = await fetch('/api/compile-rom', { method: 'POST' });
  return await res.json();
}

export async function runGameRemote(): Promise<{
  success: boolean;
  emulator?: string;
  message?: string;
  error?: string;
}> {
  const res = await fetch('/api/run-game', { method: 'POST' });
  return await res.json();
}

export function downloadArenaJson(arena: ArenaData): void {
  const blob = new Blob([JSON.stringify(arena, null, 2) + '\n'], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = `${arena.id || 'arena'}.json`;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

export function promptUploadArenaJson(): Promise<ArenaData | null> {
  return new Promise((resolve) => {
    const input = document.createElement('input');
    input.type = 'file';
    input.accept = '.json,application/json';
    input.onchange = () => {
      const file = input.files?.[0];
      if (!file) {
        resolve(null);
        return;
      }
      const reader = new FileReader();
      reader.onload = () => {
        try {
          resolve(JSON.parse(String(reader.result)));
        } catch {
          resolve(null);
        }
      };
      reader.readAsText(file);
    };
    input.click();
  });
}
