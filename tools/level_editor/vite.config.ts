import { defineConfig, Plugin } from 'vite';
import react from '@vitejs/plugin-react';
import fs from 'fs';
import path from 'path';
import os from 'os';
import { exec, execSync, spawn } from 'child_process';

const TOOLCHAIN_TOOLS = ['python3', 'make', 'cl65'];

function probeTools(): { ok: boolean; detail: { [k: string]: string } } {
  const detail: { [k: string]: string } = {};
  let ok = true;
  for (const t of TOOLCHAIN_TOOLS) {
    try {
      execSync(`${t} --version 2>&1 || ${t} -v 2>&1`, { stdio: 'ignore' });
      detail[t] = 'runs';
    } catch (e: any) {
      const msg = String((e && e.message) || e);
      if (/ENOENT|ENOEXEC|Exec format error|command not found|not recognized/i.test(msg) || e.status === 127 || e.status === 126) {
        detail[t] = `MISSING (${msg.split('\n')[0]})`;
        ok = false;
      } else {
        detail[t] = 'runs';
      }
    }
  }
  return { ok, detail };
}

const toolchainProbe = probeTools();

function getNixBin(): string {
  const candidates = ['/run/current-system/sw/bin/nix', '/usr/bin/nix', '/bin/nix'];
  for (const c of candidates) {
    try {
      if (fs.existsSync(c)) return c;
    } catch {}
  }
  return 'nix';
}

const nixBin = getNixBin();

function bowkaiEditorApiPlugin(): Plugin {
  return {
    name: 'bowkai-arena-editor-api',
    configureServer(server) {
      console.log(
        `[bowkai-editor] toolchain=${toolchainProbe.ok ? 'direct' : 'nix-develop'}`,
        JSON.stringify(toolchainProbe.detail)
      );

      const repoRoot = path.resolve(__dirname, '../..');
      const arenasDir = path.join(repoRoot, 'arenas');
      const registryPath = path.join(arenasDir, 'registry.json');
      const isSafeId = (id: unknown): id is string =>
        typeof id === 'string' && /^[a-z][a-z0-9_]{0,23}$/.test(id);

      const writeJsonAtomic = (abs: string, obj: unknown) => {
        fs.mkdirSync(path.dirname(abs), { recursive: true });
        const tmp = `${abs}.tmp`;
        fs.writeFileSync(tmp, JSON.stringify(obj, null, 2) + '\n', 'utf-8');
        fs.renameSync(tmp, abs);
      };

      const readRegistry = (): { version: number; arenas: string[] } => {
        if (!fs.existsSync(registryPath)) return { version: 1, arenas: [] };
        return JSON.parse(fs.readFileSync(registryPath, 'utf-8'));
      };

      function runInToolchain(
        cmd: string,
        callback: (err: any, stdout: string, stderr: string) => void
      ) {
        const execCmd = toolchainProbe.ok
          ? cmd
          : `${nixBin} develop path:. --command bash --norc -c ${JSON.stringify(cmd)}`;
        exec(execCmd, { cwd: repoRoot, maxBuffer: 10 * 1024 * 1024 }, callback);
      }

      // Auto-prepare NES tiles & ROM-exact previews on server startup if missing or stale
      try {
        const samplePreview = path.join(repoRoot, 'tools', 'level_editor', 'public', 'rom_previews', 'adv_stage_2_z0.png');
        const watchFiles = [
          path.join(repoRoot, 'assets', 'tiles.chr'),
          path.join(repoRoot, 'assets', 'custom_tilesets.json'),
          path.join(repoRoot, 'src', 'adv_rle.c'),
          path.join(repoRoot, 'src', 'adv_rle_hi_b9.c'),
          path.join(repoRoot, 'src', 'adv_zone0_b6.c'),
          path.join(repoRoot, 'src', 'adv_zone0_hi_b6.c'),
          path.join(repoRoot, 'src', 'adv_overrides.h'),
          path.join(repoRoot, 'src', 'screens.c'),
          path.join(repoRoot, 'tools', 'arena_compiler', 'rom_render.py'),
          path.join(repoRoot, 'tools', 'arena_compiler', 'adventure_io.py'),
          path.join(repoRoot, 'tools', 'arena_compiler', 'export_editor_assets.py'),
        ];
        const advDirStartup = path.join(repoRoot, 'adventure');
        if (fs.existsSync(advDirStartup)) {
          for (const f of fs.readdirSync(advDirStartup)) {
            if (f.endsWith('.json')) watchFiles.push(path.join(advDirStartup, f));
          }
        }
        const previewMtime = fs.existsSync(samplePreview) ? fs.statSync(samplePreview).mtimeMs : 0;
        const needPrep =
          !previewMtime ||
          watchFiles.some((f) => fs.existsSync(f) && fs.statSync(f).mtimeMs > previewMtime);
        if (needPrep) {
          runInToolchain('python3 tools/arena_compiler/export_editor_assets.py', (err, stdout, stderr) => {
            if (err) console.error('[bowkai-editor] Asset prepare failed:', stderr || err.message);
            else if (stdout) console.log('[bowkai-editor]', stdout.trim());
          });
        }
      } catch {
        // Non-fatal; make editor also runs export_editor_assets.py
      }

      server.middlewares.use((req, res, next) => {
        const sendJson = (obj: unknown, status = 200) => {
          res.writeHead(status, { 'Content-Type': 'application/json' });
          res.end(JSON.stringify(obj));
        };

        const readBody = (cb: (body: any) => void) => {
          let raw = '';
          req.on('data', (c) => { raw += c; });
          req.on('end', () => {
            try {
              cb(raw ? JSON.parse(raw) : {});
            } catch (err: any) {
              sendJson({ success: false, error: `Invalid JSON: ${err.message}` }, 400);
            }
          });
        };

        if (req.method === 'GET' && req.url === '/api/arenas') {
          try {
            const reg = readRegistry();
            const arenas = reg.arenas.map((id, idx) => {
              const p = path.join(arenasDir, `${id}.json`);
              let name = id.toUpperCase();
              let hazards = 0;
              if (fs.existsSync(p)) {
                const d = JSON.parse(fs.readFileSync(p, 'utf-8'));
                name = d.name || name;
                hazards = Array.isArray(d.hazards) ? d.hazards.length : 0;
              }
              return { id, name, index: idx, hazards };
            });
            sendJson({ success: true, arenas, order: reg.arenas });
          } catch (err: any) {
            sendJson({ success: false, error: err.message }, 500);
          }
          return;
        }

        if (req.method === 'GET' && (req.url || '').startsWith('/api/arena?')) {
          try {
            const u = new URL(req.url || '', 'http://localhost');
            const id = u.searchParams.get('id');
            if (!isSafeId(id)) {
              sendJson({ success: false, error: 'Invalid arena id' }, 400);
              return;
            }
            const p = path.join(arenasDir, `${id}.json`);
            if (!fs.existsSync(p)) {
              sendJson({ success: false, error: `Arena '${id}' not found` }, 404);
              return;
            }
            const data = JSON.parse(fs.readFileSync(p, 'utf-8'));
            sendJson({ success: true, data });
          } catch (err: any) {
            sendJson({ success: false, error: err.message }, 500);
          }
          return;
        }

        if (req.method === 'POST' && req.url === '/api/save-arena') {
          readBody(({ id, data, previousId }) => {
            try {
              if (!isSafeId(id)) {
                sendJson({ success: false, error: `Invalid arena id '${id}'` }, 400);
                return;
              }
              if (!data || typeof data !== 'object') {
                sendJson({ success: false, error: 'Missing arena data' }, 400);
                return;
              }
              const toWrite = { ...data, schema_version: 1, id };
              const targetAbs = path.join(arenasDir, `${id}.json`);
              writeJsonAtomic(targetAbs, toWrite);

              const reg = readRegistry();
              const prevValid = isSafeId(previousId);
              if (prevValid && previousId !== id) {
                const prevIdx = reg.arenas.indexOf(previousId);
                if (prevIdx >= 0) {
                  reg.arenas[prevIdx] = id;
                } else if (!reg.arenas.includes(id)) {
                  reg.arenas.push(id);
                }
                const oldAbs = path.join(arenasDir, `${previousId}.json`);
                if (fs.existsSync(oldAbs)) fs.unlinkSync(oldAbs);
              } else if (!reg.arenas.includes(id)) {
                reg.arenas.push(id);
              }
              writeJsonAtomic(registryPath, reg);
              sendJson({ success: true, id, path: path.relative(repoRoot, targetAbs), order: reg.arenas });
            } catch (err: any) {
              sendJson({ success: false, error: err.message }, 500);
            }
          });
          return;
        }

        if (req.method === 'POST' && req.url === '/api/delete-arena') {
          readBody(({ id }) => {
            try {
              if (!isSafeId(id)) {
                sendJson({ success: false, error: `Invalid arena id '${id}'` }, 400);
                return;
              }
              const reg = readRegistry();
              if (reg.arenas.length <= 1) {
                sendJson({ success: false, error: 'Cannot delete the last remaining arena' }, 400);
                return;
              }
              reg.arenas = reg.arenas.filter((a) => a !== id);
              writeJsonAtomic(registryPath, reg);
              const abs = path.join(arenasDir, `${id}.json`);
              if (fs.existsSync(abs)) fs.unlinkSync(abs);
              sendJson({ success: true, order: reg.arenas });
            } catch (err: any) {
              sendJson({ success: false, error: err.message }, 500);
            }
          });
          return;
        }

        if (req.method === 'POST' && req.url === '/api/reorder-arenas') {
          readBody(({ order }) => {
            try {
              if (!Array.isArray(order) || order.length === 0 || !order.every(isSafeId)) {
                sendJson({ success: false, error: 'Invalid arena order list' }, 400);
                return;
              }
              const reg = readRegistry();
              const missing = reg.arenas.filter((a) => !order.includes(a));
              const nextOrder = [...order, ...missing].filter((id) =>
                fs.existsSync(path.join(arenasDir, `${id}.json`))
              );
              writeJsonAtomic(registryPath, { version: 1, arenas: nextOrder });
              sendJson({ success: true, order: nextOrder });
            } catch (err: any) {
              sendJson({ success: false, error: err.message }, 500);
            }
          });
          return;
        }

        if (req.method === 'POST' && req.url === '/api/validate-arena') {
          readBody(({ data, strict }) => {
            let tmpDir: string | null = null;
            try {
              tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'bowkai-val-'));
              const tmpFile = path.join(tmpDir, 'arena.json');
              fs.writeFileSync(tmpFile, JSON.stringify(data, null, 2));
              const cmd = `python3 tools/arena_compiler/validate.py --json ${strict ? '--strict ' : ''}${JSON.stringify(tmpFile)}`;
              runInToolchain(cmd, (err, stdout, stderr) => {
                if (tmpDir) { try { fs.rmSync(tmpDir, { recursive: true, force: true }); } catch {} }
                try {
                  const parsed = JSON.parse(stdout || '{}');
                  const first = (parsed.results && parsed.results[0]) || parsed;
                  sendJson({ success: true, ...first });
                } catch {
                  sendJson({ success: false, error: (stderr || stdout || (err && err.message) || 'Validation failed').trim() });
                }
              });
            } catch (err: any) {
              if (tmpDir) { try { fs.rmSync(tmpDir, { recursive: true, force: true }); } catch {} }
              sendJson({ success: false, error: err.message }, 500);
            }
          });
          return;
        }

        if (req.method === 'POST' && req.url === '/api/describe-arena') {
          readBody(({ data, format }) => {
            let tmpDir: string | null = null;
            try {
              tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'bowkai-desc-'));
              const tmpFile = path.join(tmpDir, 'arena.json');
              fs.writeFileSync(tmpFile, JSON.stringify(data, null, 2));
              const fmt = format === 'json' ? 'json' : 'markdown';
              const cmd = `python3 tools/arena_compiler/describe.py --format ${fmt} ${JSON.stringify(tmpFile)}`;
              runInToolchain(cmd, (err, stdout, stderr) => {
                if (tmpDir) { try { fs.rmSync(tmpDir, { recursive: true, force: true }); } catch {} }
                if (err) {
                  sendJson({ success: false, error: (stderr || err.message).trim() });
                } else {
                  sendJson({ success: true, output: stdout });
                }
              });
            } catch (err: any) {
              if (tmpDir) { try { fs.rmSync(tmpDir, { recursive: true, force: true }); } catch {} }
              sendJson({ success: false, error: err.message }, 500);
            }
          });
          return;
        }

        const isSafeAdvId = (id: unknown): id is string =>
          typeof id === 'string' && /^stage_(?:[1-9]|1[0-2])_z[01]$/.test(id);

        if (req.method === 'GET' && req.url === '/api/adventure/levels') {
          runInToolchain('python3 tools/arena_compiler/adventure_io.py --list', (err, stdout, stderr) => {
            if (err) {
              sendJson({ success: false, error: (stderr || err.message).trim() }, 500);
              return;
            }
            try {
              sendJson(JSON.parse(stdout));
            } catch (e: any) {
              sendJson({ success: false, error: e.message }, 500);
            }
          });
          return;
        }

        if (req.method === 'GET' && (req.url || '').startsWith('/api/adventure/level?')) {
          const u = new URL(req.url || '', 'http://localhost');
          const id = u.searchParams.get('id');
          if (!isSafeAdvId(id)) {
            sendJson({ success: false, error: 'Invalid adventure level id' }, 400);
            return;
          }
          runInToolchain(`python3 tools/arena_compiler/adventure_io.py --get ${id}`, (err, stdout, stderr) => {
            if (err) {
              sendJson({ success: false, error: (stderr || err.message).trim() }, 500);
              return;
            }
            try {
              sendJson(JSON.parse(stdout));
            } catch (e: any) {
              sendJson({ success: false, error: e.message }, 500);
            }
          });
          return;
        }

        if (req.method === 'POST' && req.url === '/api/adventure/save') {
          readBody(({ id, data }) => {
            if (!isSafeAdvId(id)) {
              sendJson({ success: false, error: `Invalid adventure level id '${id}'` }, 400);
              return;
            }
            let tmpDir: string | null = null;
            try {
              tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'bowkai-adv-'));
              const tmpFile = path.join(tmpDir, `${id}.json`);
              fs.writeFileSync(tmpFile, JSON.stringify(data, null, 2));
              runInToolchain(
                `python3 tools/arena_compiler/adventure_io.py --save ${id} ${JSON.stringify(tmpFile)} && python3 tools/arena_compiler/rom_render.py --prepare-adv ${id} >/dev/null`,
                (err, stdout, stderr) => {
                  if (tmpDir) { try { fs.rmSync(tmpDir, { recursive: true, force: true }); } catch {} }
                  if (err) {
                    sendJson({ success: false, error: (stderr || err.message).trim() }, 500);
                    return;
                  }
                  try {
                    sendJson(JSON.parse(stdout));
                  } catch (e: any) {
                    sendJson({ success: false, error: e.message }, 500);
                  }
                }
              );
            } catch (err: any) {
              if (tmpDir) { try { fs.rmSync(tmpDir, { recursive: true, force: true }); } catch {} }
              sendJson({ success: false, error: err.message }, 500);
            }
          });
          return;
        }

        if (req.method === 'POST' && req.url === '/api/adventure/reset') {
          readBody(({ id }) => {
            if (!isSafeAdvId(id)) {
              sendJson({ success: false, error: `Invalid adventure level id '${id}'` }, 400);
              return;
            }
            runInToolchain(
              `python3 tools/arena_compiler/adventure_io.py --reset ${id} && python3 tools/arena_compiler/rom_render.py --prepare-adv ${id} >/dev/null`,
              (err, _stdout, stderr) => {
                if (err) {
                  sendJson({ success: false, error: (stderr || err.message).trim() }, 500);
                } else {
                  sendJson({ success: true, id });
                }
              }
            );
          });
          return;
        }

        if (req.method === 'POST' && req.url === '/api/compile-rom') {
          const advDir = path.join(repoRoot, 'adventure');
          const hasAdvOverrides =
            (fs.existsSync(advDir) && fs.readdirSync(advDir).some((f) => f.endsWith('.json'))) ||
            fs.existsSync(path.join(repoRoot, 'assets', 'custom_tilesets.json'));
          const advStep = hasAdvOverrides ? 'python3 tools/compile_adventure.py && ' : '';
          const cmd =
            `python3 tools/arena_compiler/compile.py && ${advStep}make && make dist && python3 tools/arena_compiler/export_editor_assets.py`;
          runInToolchain(cmd, (err, stdout, stderr) => {
            if (err) {
              const combined = [stderr, stdout, err.message].filter(Boolean).join('\n\n');
              sendJson({ success: false, error: combined, log: stdout });
            } else {
              sendJson({ success: true, log: stdout, romPath: ['build/Bowkai.nes', 'dist/Bowkai.nes'] });
            }
          });
          return;
        }

        if (req.method === 'POST' && req.url === '/api/run-game') {
          const romPath = path.join(repoRoot, 'build', 'Bowkai.nes');
          const advDir = path.join(repoRoot, 'adventure');
          const findStale = (): { stale: boolean; advStale: boolean } => {
            if (!fs.existsSync(romPath)) return { stale: true, advStale: false };
            const romMtime = fs.statSync(romPath).mtimeMs;
            let stale = false;
            let advStale = false;
            for (const f of fs.readdirSync(arenasDir)) {
              if (!f.endsWith('.json')) continue;
              if (fs.statSync(path.join(arenasDir, f)).mtimeMs > romMtime) stale = true;
            }
            const chrPath = path.join(repoRoot, 'assets', 'tiles.chr');
            if (fs.existsSync(chrPath) && fs.statSync(chrPath).mtimeMs > romMtime) stale = true;
            if (fs.existsSync(advDir)) {
              for (const f of fs.readdirSync(advDir)) {
                if (!f.endsWith('.json')) continue;
                if (fs.statSync(path.join(advDir, f)).mtimeMs > romMtime) {
                  stale = true;
                  advStale = true;
                }
              }
            }
            return { stale, advStale };
          };

          const launch = () => {
            runInToolchain('which fceux Mesen 2>&1', (_err, stdout) => {
              const lines = (stdout || '').split('\n').map((l) => l.trim()).filter((l) => l && !l.includes('no '));
              const emu = lines[0] || 'fceux';
              const direct = toolchainProbe.ok;
              try {
                const child = direct
                  ? spawn(emu, [romPath], { cwd: repoRoot, detached: true, stdio: 'ignore' })
                  : spawn(nixBin, ['develop', 'path:.', '--command', emu, romPath], {
                      cwd: repoRoot,
                      detached: true,
                      stdio: 'ignore',
                    });
                child.unref();
                sendJson({
                  success: true,
                  emulator: path.basename(emu),
                  message: `Launched ${path.basename(emu)} with build/Bowkai.nes`,
                });
              } catch (spawnErr: any) {
                sendJson({ success: false, error: spawnErr.message });
              }
            });
          };

          const { stale, advStale } = findStale();
          if (!stale) {
            launch();
          } else {
            const advStep = advStale ? 'python3 tools/compile_adventure.py && ' : '';
            runInToolchain(`python3 tools/arena_compiler/compile.py && ${advStep}make && make dist`, (err, stdout, stderr) => {
              if (err || !fs.existsSync(romPath)) {
                sendJson({ success: false, error: [stderr, stdout, err && err.message].filter(Boolean).join('\n\n') });
                return;
              }
              launch();
            });
          }
          return;
        }

        const isSafeTheme = (t: unknown): t is string =>
          typeof t === 'string' && /^[a-z0-9_]{1,24}$/.test(t);

        if (req.method === 'GET' && req.url === '/api/tilesets') {
          runInToolchain('python3 tools/arena_compiler/tileset_io.py --list', (err, stdout, stderr) => {
            if (err) {
              sendJson({ success: false, error: (stderr || err.message).trim() }, 500);
              return;
            }
            try {
              sendJson(JSON.parse(stdout));
            } catch (e: any) {
              sendJson({ success: false, error: e.message }, 500);
            }
          });
          return;
        }

        const postJsonTilesetCmd = (flag: string) => {
          readBody((payload) => {
            let tmpDir: string | null = null;
            try {
              tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'bowkai-ts-'));
              const tmpFile = path.join(tmpDir, 'payload.json');
              fs.writeFileSync(tmpFile, JSON.stringify(payload, null, 2));
              runInToolchain(
                `python3 tools/arena_compiler/tileset_io.py ${flag} ${JSON.stringify(tmpFile)}`,
                (err, stdout, stderr) => {
                  if (tmpDir) { try { fs.rmSync(tmpDir, { recursive: true, force: true }); } catch {} }
                  if (err) {
                    sendJson({ success: false, error: (stderr || err.message).trim() }, 500);
                    return;
                  }
                  try {
                    sendJson(JSON.parse(stdout));
                  } catch (e: any) {
                    sendJson({ success: false, error: e.message }, 500);
                  }
                }
              );
            } catch (err: any) {
              if (tmpDir) { try { fs.rmSync(tmpDir, { recursive: true, force: true }); } catch {} }
              sendJson({ success: false, error: err.message }, 500);
            }
          });
        };

        if (req.method === 'POST' && req.url === '/api/tilesets/create') {
          postJsonTilesetCmd('--create');
          return;
        }

        if (req.method === 'POST' && req.url === '/api/tilesets/transfer-element') {
          postJsonTilesetCmd('--transfer-element');
          return;
        }

        if (req.method === 'POST' && req.url === '/api/tilesets/set-element-pal') {
          postJsonTilesetCmd('--set-element-pal');
          return;
        }

        if (req.method === 'POST' && req.url === '/api/tilesets/copy-palettes') {
          postJsonTilesetCmd('--copy-palettes');
          return;
        }

        if (req.method === 'POST' && req.url === '/api/tilesets/delete') {
          readBody(({ id }) => {
            if (!isSafeTheme(id)) {
              sendJson({ success: false, error: `Invalid tileset id '${id}'` }, 400);
              return;
            }
            runInToolchain(`python3 tools/arena_compiler/tileset_io.py --delete ${id}`, (err, stdout, stderr) => {
              if (err) {
                sendJson({ success: false, error: (stderr || err.message).trim() }, 500);
                return;
              }
              try {
                sendJson(JSON.parse(stdout));
              } catch (e: any) {
                sendJson({ success: false, error: e.message }, 500);
              }
            });
          });
          return;
        }

        if (req.method === 'GET' && req.url === '/api/tilesets/drafts') {
          runInToolchain('python3 tools/arena_compiler/tileset_io.py --list-drafts', (err, stdout, stderr) => {
            if (err) {
              sendJson({ success: false, error: (stderr || err.message).trim() }, 500);
              return;
            }
            try {
              sendJson(JSON.parse(stdout));
            } catch (e: any) {
              sendJson({ success: false, error: e.message }, 500);
            }
          });
          return;
        }

        if (req.method === 'GET' && (req.url || '').startsWith('/api/tilesets/draft?')) {
          const u = new URL(req.url || '', 'http://localhost');
          const id = u.searchParams.get('id') || '';
          if (!isSafeTheme(id)) {
            sendJson({ success: false, error: `Invalid draft id '${id}'` }, 400);
            return;
          }
          runInToolchain(`python3 tools/arena_compiler/tileset_io.py --get-draft ${id}`, (err, stdout, stderr) => {
            if (err) {
              sendJson({ success: false, error: (stderr || err.message).trim() }, 500);
              return;
            }
            try {
              sendJson(JSON.parse(stdout));
            } catch (e: any) {
              sendJson({ success: false, error: e.message }, 500);
            }
          });
          return;
        }

        if (req.method === 'POST' && req.url === '/api/tilesets/draft/save') {
          readBody((payload) => {
            let tmpDir: string | null = null;
            try {
              tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'bowkai-draft-'));
              const tmpFile = path.join(tmpDir, 'draft.json');
              fs.writeFileSync(tmpFile, JSON.stringify(payload));
              runInToolchain(
                `python3 tools/arena_compiler/tileset_io.py --save-draft ${JSON.stringify(tmpFile)}`,
                (err, stdout, stderr) => {
                  if (tmpDir) { try { fs.rmSync(tmpDir, { recursive: true, force: true }); } catch {} }
                  if (err) {
                    sendJson({ success: false, error: (stderr || err.message).trim() }, 500);
                    return;
                  }
                  try {
                    sendJson(JSON.parse(stdout));
                  } catch (e: any) {
                    sendJson({ success: false, error: e.message }, 500);
                  }
                }
              );
            } catch (err: any) {
              if (tmpDir) { try { fs.rmSync(tmpDir, { recursive: true, force: true }); } catch {} }
              sendJson({ success: false, error: err.message }, 500);
            }
          });
          return;
        }

        if (req.method === 'POST' && req.url === '/api/tilesets/draft/delete') {
          readBody(({ id }) => {
            if (!isSafeTheme(id)) {
              sendJson({ success: false, error: `Invalid draft id '${id}'` }, 400);
              return;
            }
            runInToolchain(`python3 tools/arena_compiler/tileset_io.py --delete-draft ${id}`, (err, stdout, stderr) => {
              if (err) {
                sendJson({ success: false, error: (stderr || err.message).trim() }, 500);
                return;
              }
              try {
                sendJson(JSON.parse(stdout));
              } catch (e: any) {
                sendJson({ success: false, error: e.message }, 500);
              }
            });
          });
          return;
        }

        if (req.method === 'GET' && req.url === '/api/chr/banks') {
          runInToolchain('python3 tools/arena_compiler/chr_io.py --list-banks', (err, stdout, stderr) => {
            if (err) {
              sendJson({ success: false, error: (stderr || err.message).trim() }, 500);
              return;
            }
            try {
              sendJson(JSON.parse(stdout));
            } catch (e: any) {
              sendJson({ success: false, error: e.message }, 500);
            }
          });
          return;
        }

        const ALLOWED_ASSET_DIRS: Array<{ dir: string; group: string }> = [
          { dir: 'assets/normal_japan_v2', group: 'Normal Japan v2 Sprites' },
          { dir: 'assets/reference',       group: 'Reference Tilesets & Sheets' },
          { dir: 'assets/sengoku_bosses',  group: 'Sengoku Bosses' },
          { dir: 'assets/kenney',          group: 'Kenney Tileset' },
          { dir: 'assets/custom_tiles',    group: 'Custom Saved Tiles' },
        ];

        if (req.method === 'GET' && req.url === '/api/assets/list') {
          try {
            const assets: Array<{ path: string; name: string; group: string }> = [];
            for (const entry of ALLOWED_ASSET_DIRS) {
              const absDir = path.join(repoRoot, entry.dir);
              if (!fs.existsSync(absDir)) continue;
              const files = fs
                .readdirSync(absDir)
                .filter((f) => f.toLowerCase().endsWith('.png') && !f.startsWith('preview_'))
                .sort();
              for (const f of files) {
                assets.push({ path: `${entry.dir}/${f}`, name: f, group: entry.group });
              }
            }
            sendJson({ success: true, assets });
          } catch (err: any) {
            sendJson({ success: false, error: err.message }, 500);
          }
          return;
        }

        if (req.method === 'GET' && (req.url || '').startsWith('/api/assets/file?')) {
          try {
            const u = new URL(req.url || '', 'http://localhost');
            const rel = u.searchParams.get('path') || '';
            const norm = rel.replace(/\\/g, '/');
            const okPrefix = ALLOWED_ASSET_DIRS.some((e) => norm.startsWith(`${e.dir}/`));
            if (!okPrefix || norm.includes('..') || !norm.toLowerCase().endsWith('.png')) {
              sendJson({ success: false, error: 'Invalid asset path' }, 400);
              return;
            }
            const abs = path.resolve(repoRoot, norm);
            if (!abs.startsWith(path.join(repoRoot, 'assets') + path.sep) || !fs.existsSync(abs)) {
              sendJson({ success: false, error: 'Asset not found' }, 404);
              return;
            }
            const buf = fs.readFileSync(abs);
            res.writeHead(200, { 'Content-Type': 'image/png', 'Content-Length': buf.length });
            res.end(buf);
          } catch (err: any) {
            sendJson({ success: false, error: err.message }, 500);
          }
          return;
        }

        if (req.method === 'POST' && req.url === '/api/assets/upload') {
          readBody(({ filename, dataUrl }) => {
            try {
              if (!dataUrl || typeof dataUrl !== 'string' || !dataUrl.includes(',')) {
                sendJson({ success: false, error: 'Missing image dataUrl' }, 400);
                return;
              }
              const rawBase = path.basename(String(filename || 'uploaded.png')).replace(/[^a-zA-Z0-9._-]+/g, '_');
              const safeName = rawBase.toLowerCase().endsWith('.png') ? rawBase : `${rawBase}.png`;
              const refDir = path.join(repoRoot, 'assets', 'reference');
              fs.mkdirSync(refDir, { recursive: true });
              const abs = path.join(refDir, safeName);
              const b64 = dataUrl.slice(dataUrl.indexOf(',') + 1);
              const buf = Buffer.from(b64, 'base64');
              fs.writeFileSync(abs, buf);
              sendJson({
                success: true,
                path: `assets/reference/${safeName}`,
                name: safeName,
                bytes: buf.length,
              });
            } catch (err: any) {
              sendJson({ success: false, error: err.message }, 500);
            }
          });
          return;
        }

        if (req.method === 'GET' && (req.url || '').startsWith('/api/chr/bank?')) {
          const u = new URL(req.url || '', 'http://localhost');
          const theme = u.searchParams.get('theme');
          if (!isSafeTheme(theme)) {
            sendJson({ success: false, error: `Invalid theme '${theme}'` }, 400);
            return;
          }
          runInToolchain(`python3 tools/arena_compiler/chr_io.py --bank ${theme}`, (err, stdout, stderr) => {
            if (err) {
              sendJson({ success: false, error: (stderr || err.message).trim() }, 500);
              return;
            }
            try {
              sendJson(JSON.parse(stdout));
            } catch (e: any) {
              sendJson({ success: false, error: e.message }, 500);
            }
          });
          return;
        }

        if (req.method === 'POST' && req.url === '/api/chr/save') {
          readBody((payload) => {
            if (!isSafeTheme(payload?.theme)) {
              sendJson({ success: false, error: `Invalid theme '${payload?.theme}'` }, 400);
              return;
            }
            let tmpDir: string | null = null;
            try {
              tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'bowkai-chr-'));
              const tmpFile = path.join(tmpDir, 'tile.json');
              fs.writeFileSync(tmpFile, JSON.stringify(payload, null, 2));
              runInToolchain(`python3 tools/arena_compiler/chr_io.py --save ${JSON.stringify(tmpFile)}`, (err, stdout, stderr) => {
                if (tmpDir) { try { fs.rmSync(tmpDir, { recursive: true, force: true }); } catch {} }
                if (err) {
                  sendJson({ success: false, error: (stderr || err.message).trim() }, 500);
                  return;
                }
                try {
                  sendJson(JSON.parse(stdout));
                } catch (e: any) {
                  sendJson({ success: false, error: e.message }, 500);
                }
              });
            } catch (err: any) {
              if (tmpDir) { try { fs.rmSync(tmpDir, { recursive: true, force: true }); } catch {} }
              sendJson({ success: false, error: err.message }, 500);
            }
          });
          return;
        }

        if (req.method === 'POST' && req.url === '/api/chr/revert') {
          readBody(({ theme, slots }) => {
            if (!isSafeTheme(theme) || !Array.isArray(slots) || slots.length === 0) {
              sendJson({ success: false, error: 'Invalid theme or slots' }, 400);
              return;
            }
            const cleanSlots = slots.map((s: any) => Number(s)).filter((n: number) => Number.isInteger(n) && n >= 0 && n <= 255);
            if (cleanSlots.length === 0) {
              sendJson({ success: false, error: 'No valid slots' }, 400);
              return;
            }
            runInToolchain(
              `python3 tools/arena_compiler/chr_io.py --revert ${theme} ${cleanSlots.join(',')}`,
              (err, stdout, stderr) => {
                if (err) {
                  sendJson({ success: false, error: (stderr || err.message).trim() }, 500);
                  return;
                }
                try {
                  sendJson(JSON.parse(stdout));
                } catch (e: any) {
                  sendJson({ success: false, error: e.message }, 500);
                }
              }
            );
          });
          return;
        }

        if (req.method === 'POST' && req.url === '/api/rom-preview') {
          readBody((payload) => {
            let tmpDir: string | null = null;
            try {
              tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'bowkai-romprev-'));
              const inJson = path.join(tmpDir, 'level.json');
              const outPng = path.join(tmpDir, 'preview.png');
              fs.writeFileSync(inJson, JSON.stringify(payload));
              runInToolchain(
                `python3 tools/arena_compiler/rom_render.py --render-json ${JSON.stringify(inJson)} --out ${JSON.stringify(outPng)}`,
                (err, _stdout, stderr) => {
                  try {
                    if (err || !fs.existsSync(outPng)) {
                      sendJson({ success: false, error: (stderr || (err && err.message) || 'Render failed').trim() }, 500);
                    } else {
                      const buf = fs.readFileSync(outPng);
                      res.writeHead(200, {
                        'Content-Type': 'image/png',
                        'Content-Length': buf.length,
                        'Cache-Control': 'no-store',
                      });
                      res.end(buf);
                    }
                  } finally {
                    if (tmpDir) { try { fs.rmSync(tmpDir, { recursive: true, force: true }); } catch {} }
                  }
                }
              );
            } catch (err: any) {
              if (tmpDir) { try { fs.rmSync(tmpDir, { recursive: true, force: true }); } catch {} }
              sendJson({ success: false, error: err.message }, 500);
            }
          });
          return;
        }

        if (req.method === 'GET' && req.url === '/api/rom') {
          const romPath = path.join(repoRoot, 'build', 'Bowkai.nes');
          if (fs.existsSync(romPath)) {
            const buf = fs.readFileSync(romPath);
            res.writeHead(200, {
              'Content-Type': 'application/octet-stream',
              'Content-Length': buf.length,
              'Content-Disposition': 'inline; filename="Bowkai.nes"',
            });
            res.end(buf);
          } else {
            sendJson({ error: 'ROM not built yet. Click Compile ROM first.' }, 404);
          }
          return;
        }

        next();
      });
    },
  };
}

export default defineConfig({
  plugins: [react(), bowkaiEditorApiPlugin()],
  server: {
    port: 4000,
  },
});
