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

        if (req.method === 'POST' && req.url === '/api/compile-rom') {
          const cmd =
            'python3 tools/arena_compiler/compile.py && make && make dist && python3 tools/arena_compiler/export_editor_assets.py';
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
          const findStale = (): boolean => {
            if (!fs.existsSync(romPath)) return true;
            const romMtime = fs.statSync(romPath).mtimeMs;
            for (const f of fs.readdirSync(arenasDir)) {
              if (!f.endsWith('.json')) continue;
              if (fs.statSync(path.join(arenasDir, f)).mtimeMs > romMtime) return true;
            }
            return false;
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

          if (!findStale()) {
            launch();
          } else {
            runInToolchain('python3 tools/arena_compiler/compile.py && make && make dist', (err, stdout, stderr) => {
              if (err || !fs.existsSync(romPath)) {
                sendJson({ success: false, error: [stderr, stdout, err && err.message].filter(Boolean).join('\n\n') });
                return;
              }
              launch();
            });
          }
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
    port: 3000,
  },
});
