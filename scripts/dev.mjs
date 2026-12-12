/**
 * npm run dev —— 一条命令拉起「后端 + Vite + Electron」。
 *
 * 步骤：
 *   1. spawn Python 后端（--dev，固定端口 8765；若已在运行则复用）。
 *   2. spawn Vite（frontend，端口 5173）。
 *   3. 轮询 http://localhost:5173 就绪后 spawn Electron（Electron 会自动复用步骤 1 的后端）。
 *   4. Ctrl+C / Electron 退出时用 taskkill /T /F（Windows）清理全部子进程，不留孤儿。
 */

import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { spawn } from 'node:child_process';
import {
  BACKEND_DIR,
  DEV_API_BASE,
  DEV_API_PORT,
  DEV_WEB_URL,
  FRONTEND_DIR,
  ROOT,
  VENV_PYTHON,
  isPortInUse,
  killTree,
  log,
  requirePath,
  resolveElectronBinary,
  waitForHttp,
  warn,
} from './_shared.mjs';

/** @type {{name: string, child: import('node:child_process').ChildProcess, pid: number}[]} */
const children = [];
let shuttingDown = false;

function track(name, child) {
  children.push({ name, child, pid: child.pid || 0 });
  child.once('error', (error) => warn(`${name} 进程错误：${error.message}`));
  return child;
}

function describeExit(name, code, signal) {
  return `${name} 已退出（code=${code ?? 'null'} signal=${signal ?? 'null'}）`;
}

async function cleanup(exitCode) {
  if (shuttingDown) return;
  shuttingDown = true;
  log('正在清理子进程…');
  // 反向清理：electron → vite → backend
  for (const entry of [...children].reverse()) {
    if (!entry.pid) continue;
    log(`结束 ${entry.name} 进程树（pid=${entry.pid}）`);
    // eslint-disable-next-line no-await-in-loop
    await killTree(entry.pid);
  }
  process.exit(exitCode);
}

async function main() {
  if (!fs.existsSync(VENV_PYTHON)) {
    throw new Error(
      `未找到 Python 虚拟环境：${VENV_PYTHON}\n  → 初始化方式见 README「开发运行」章节。`
    );
  }
  requirePath(path.join(FRONTEND_DIR, 'package.json'), '前端工程尚未就绪（缺少 frontend/package.json）。');
  requirePath(path.join(ROOT, 'node_modules'), '尚未安装根依赖，请先执行：npm install');

  const electronBinary = await resolveElectronBinary();
  if (!electronBinary) {
    throw new Error('未找到 Electron 可执行文件，请先执行 npm install（会下载约 100MB 的 Electron 二进制）。');
  }

  const configDir = path.join(os.tmpdir(), 'secretgator-dev-config');
  fs.mkdirSync(configDir, { recursive: true });

  // ---- 1. 后端 -------------------------------------------------------------
  const backendAlreadyRunning = await isPortInUse(DEV_API_PORT);
  if (backendAlreadyRunning) {
    log(`端口 ${DEV_API_PORT} 已被占用，复用已在运行的后端（${DEV_API_BASE}）。`);
  } else {
    log(`启动后端：${VENV_PYTHON} -m app.main --dev --config-dir ${configDir}`);
    const backend = track(
      'backend',
      spawn(VENV_PYTHON, ['-m', 'app.main', '--dev', '--config-dir', configDir], {
        cwd: BACKEND_DIR,
        stdio: 'inherit',
        windowsHide: true,
        env: {
          ...process.env,
          PYTHONUNBUFFERED: '1',
          PYTHONIOENCODING: 'utf-8',
          PYTHONUTF8: '1',
        },
      })
    );
    backend.once('exit', (code, signal) => {
      warn(describeExit('backend', code, signal));
      if (!shuttingDown) cleanup(code ?? 1);
    });
  }

  // ---- 2. Vite -------------------------------------------------------------
  log('启动 Vite 开发服务器（frontend，端口 5173）…');
  const viteArgs = ['--prefix', 'frontend', 'run', 'dev', '--', '--port', '5173', '--strictPort'];
  const vite = track(
    'vite',
    spawn(process.platform === 'win32' ? 'npm.cmd' : 'npm', viteArgs, {
      cwd: ROOT,
      stdio: 'inherit',
      windowsHide: true,
      shell: process.platform === 'win32',
      env: process.env,
    })
  );
  vite.once('exit', (code, signal) => {
    warn(describeExit('vite', code, signal));
    if (!shuttingDown) cleanup(code ?? 1);
  });

  // ---- 3. 等 Vite 就绪 ------------------------------------------------------
  await waitForHttp(DEV_WEB_URL, { attempts: 240, intervalMs: 250, timeoutMs: 2000 });
  log(`前端就绪：${DEV_WEB_URL}`);

  // 后端可能还在 import（FastAPI 启动约 1~3 秒），等握手/健康后再开窗口
  try {
    await waitForHttp(`${DEV_API_BASE}/api/health`, { attempts: 120, intervalMs: 250, timeoutMs: 3000 });
    log(`后端就绪：${DEV_API_BASE}`);
  } catch (error) {
    warn(`${error.message}（仍继续启动 Electron，界面会显示重连状态）`);
  }

  // ---- 4. Electron ---------------------------------------------------------
  log('启动 Electron 窗口…');
  // DSH / 测试环境可能预设 ELECTRON_RUN_AS_NODE=1，那会让 electron.exe 以纯 Node
  // 运行（require('electron') 只返回路径），窗口自然起不来——这里必须剔除。
  const electronEnv = {
    ...process.env,
    ELECTRON_ENABLE_LOGGING: process.env.ELECTRON_ENABLE_LOGGING ?? '0',
  };
  delete electronEnv.ELECTRON_RUN_AS_NODE;
  const electron = track(
    'electron',
    spawn(electronBinary, [ROOT], {
      cwd: ROOT,
      stdio: 'inherit',
      windowsHide: false,
      env: electronEnv,
    })
  );
  electron.once('exit', (code, signal) => {
    log(describeExit('electron', code, signal));
    cleanup(code ?? 0);
  });
}

process.on('SIGINT', () => {
  log('收到 Ctrl+C…');
  cleanup(0);
});
process.on('SIGTERM', () => {
  log('收到 SIGTERM…');
  cleanup(0);
});
process.on('exit', () => {
  // 兜底：同步通知 taskkill（异步已由 cleanup 处理，这里只覆盖异常退出路径）
  if (shuttingDown) return;
  for (const entry of children) {
    if (!entry.pid) continue;
    try {
      if (process.platform === 'win32') {
        spawn('taskkill', ['/PID', String(entry.pid), '/T', '/F'], {
          stdio: 'ignore',
          windowsHide: true,
        }).unref();
      }
    } catch {
      /* ignore */
    }
  }
});

main().catch(async (error) => {
  console.error(`[secretgator] ✗ ${error.message}`);
  await cleanup(1);
});
