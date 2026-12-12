/**
 * npm run backend —— 单独启动开发后端（固定 8765）。
 * 需要浏览器直连 Vite 调试界面时使用；Electron 会复用这个后端。
 */

import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { spawn } from 'node:child_process';
import {
  BACKEND_DIR,
  DEV_API_BASE,
  DEV_API_PORT,
  VENV_PYTHON,
  isPortInUse,
  log,
  waitForHttp,
} from './_shared.mjs';

function fail(message) {
  console.error(`[secretgator] ✗ ${message}`);
  process.exit(1);
}

if (!fs.existsSync(VENV_PYTHON)) {
  fail(
    `未找到 Python 虚拟环境：${VENV_PYTHON}\n` +
      '  请先初始化后端环境：\n' +
      '    python -m venv backend/.venv\n' +
      '    backend\\.venv\\Scripts\\python.exe -m pip install -r backend\\requirements.txt'
  );
}

const configDir = path.join(os.tmpdir(), 'secretgator-dev-config');
fs.mkdirSync(configDir, { recursive: true });

if (await isPortInUse(DEV_API_PORT)) {
  try {
    const response = await fetch(`${DEV_API_BASE}/api/health`, { signal: AbortSignal.timeout(2000) });
    if (response.ok) {
      log(`端口 ${DEV_API_PORT} 上已有健康后端在运行（${DEV_API_BASE}），直接复用。`);
      process.exit(0);
    }
  } catch {
    /* 端口被别的程序占用 */
  }
  fail(`端口 ${DEV_API_PORT} 已被其他程序占用。请先关闭占用该端口的程序，或确认没有重复运行 npm run backend。`);
}

log(`启动开发后端：${VENV_PYTHON} -m app.main --dev --config-dir ${configDir}`);
const child = spawn(VENV_PYTHON, ['-m', 'app.main', '--dev', '--config-dir', configDir], {
  cwd: BACKEND_DIR,
  stdio: 'inherit',
  windowsHide: true,
  env: {
    ...process.env,
    PYTHONUNBUFFERED: '1',
    PYTHONIOENCODING: 'utf-8',
    PYTHONUTF8: '1',
  },
});

child.once('error', (error) => fail(`无法启动后端：${error.message}`));
child.once('exit', (code, signal) => {
  log(`后端已退出（code=${code ?? 'null'} signal=${signal ?? 'null'}）`);
  process.exit(code ?? 0);
});

process.on('SIGINT', () => {
  log('收到 Ctrl+C，结束后端…');
  child.kill();
});
process.on('SIGTERM', () => child.kill());

// 等待就绪后打印提示（不阻塞进程）
waitForHttp(`${DEV_API_BASE}/api/health`, { attempts: 240, intervalMs: 250, timeoutMs: 3000 })
  .then(() => log(`后端就绪：${DEV_API_BASE}/api/health（dev token: dev-local-token）`))
  .catch((error) => console.warn(`[secretgator] ⚠ ${error.message}`));
