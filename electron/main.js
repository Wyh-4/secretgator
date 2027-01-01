'use strict';

/**
 * SecretGator — Electron 主进程
 *
 * 职责（见 docs/CONTRACT.md §1）：
 *  1. 单实例锁 + 无边框窗口（暗色底、最小 1080x700、默认隐藏）。
 *  2. 静默拉起 Python 后端（hidden console），逐行解析 stdout 握手行
 *     `__SECRETGATOR_READY__ {json}`，拿到 port/token/pid/version。
 *  3. 健康检查通过后才 show()，失败弹中文错误框并退出。
 *  4. 退出时用 taskkill /T /F（Windows）杀掉整个子进程树，杜绝孤儿进程。
 *  5. IPC：runtime:get / window:* 。token 只经 IPC 交给渲染进程，绝不写日志或 dialog。
 */

const { app, BrowserWindow, ipcMain, dialog, shell, Menu, session } = require('electron');
const { spawn, spawnSync } = require('node:child_process');
const path = require('node:path');
const fs = require('node:fs');
const readline = require('node:readline');

// 环境变量 ELECTRON_RUN_AS_NODE=1 会让 electron.exe 以纯 Node 运行，
// 此时 require('electron') 只返回可执行文件路径，app 为 undefined。
// 给出一句明确的中文报错，而不是让人摸不着头脑的 TypeError。
if (!app || typeof app.getPath !== 'function') {
  console.error(
    'SecretGator 启动失败：当前进程不是 Electron 主进程。\n' +
      '检测到 ELECTRON_RUN_AS_NODE 环境变量？请清除后重试：\n' +
      '  PowerShell: Remove-Item Env:ELECTRON_RUN_AS_NODE\n' +
      '  cmd:        set ELECTRON_RUN_AS_NODE=\n' +
      '并改用 npm run dev / npm start 启动。'
  );
  process.exit(1);
}

// ---------------------------------------------------------------------------
// 常量
// ---------------------------------------------------------------------------

const READY_PREFIX = '__SECRETGATOR_READY__';
const DEV_SERVER_URL = process.env.VITE_DEV_SERVER_URL || 'http://localhost:5173';
const BACKEND_HANDSHAKE_TIMEOUT_MS = 90_000; // 开发模式 import Python 包可能较慢
const HEALTH_ATTEMPT_TIMEOUT_MS = 3_000;
const HEALTH_MAX_ATTEMPTS = 60;
const HEALTH_INTERVAL_MS = 250;
const DEV_LOAD_MAX_ATTEMPTS = 30;
const DEV_LOAD_RETRY_MS = 500;
const LOG_ROTATE_BYTES = 2 * 1024 * 1024;
const SPLASH_MIN_MS = 1700; // 启动动画至少停留 1.7s，避免一闪而过
const SPLASH_FADE_MS = 240;
const ALLOWED_EXTERNAL_PROTOCOLS = new Set(['https:']);

// ---------------------------------------------------------------------------
// 全局状态
// ---------------------------------------------------------------------------

/** @type {BrowserWindow | null} */
let mainWindow = null;

/** 正在运行的后端，字段齐全表示握手已完成 */
/** @type {{child: import('node:child_process').ChildProcess, pid: number, port: number, token: string, version: string, dev: boolean} | null} */
let backend = null;

/** 暴露给渲染进程的运行时信息（token 只在这里与 preload 之间流动） */
/** @type {{apiBase: string, token: string, version: string, dev: boolean} | null} */
let runtime = null;

let quitting = false;
let backendKilled = false;
let backendExitNotified = false;
let startupFailed = false;

/** 后端是否由本进程拉起（复用外部 dev 后端时为 false，避免误杀别人的进程） */
let ownsBackend = false;

// 用户数据目录统一为 %APPDATA%\SecretGator（与 docs/CONTRACT.md §2.4 一致），
// 避免产品名/包名变化导致配置分裂。
app.setPath('userData', path.join(app.getPath('appData'), 'SecretGator'));

// 从旧品牌目录迁移配置（%APPDATA%\DataRedactor → %APPDATA%\SecretGator），只搬一次
try {
  const oldDir = path.join(app.getPath('appData'), 'DataRedactor');
  const newDir = app.getPath('userData');
  const oldConfig = path.join(oldDir, 'config.json');
  const newConfig = path.join(newDir, 'config.json');
  if (fs.existsSync(oldConfig) && !fs.existsSync(newConfig)) {
    fs.mkdirSync(newDir, { recursive: true });
    fs.copyFileSync(oldConfig, newConfig);
  }
} catch {
  /* 迁移失败不影响启动，用户重新填一次 key 即可 */
}

app.setAppUserModelId('com.secretgator.app');

// ---------------------------------------------------------------------------
// 小工具
// ---------------------------------------------------------------------------

const delay = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function sanitizeLogLine(line) {
  let text = String(line);
  if (backend && backend.token) {
    text = text.split(backend.token).join('<token>');
  }
  // 兜底：即使 token 还没解析出来，也把显式出现的令牌头打码
  text = text.replace(/(X-DR-Token\s*[:=]\s*)\S+/gi, '$1<token>');
  text = text.replace(/(Authorization\s*[:=]\s*Bearer\s+)\S+/gi, '$1<token>');
  return text;
}

/**
 * 把后端 stderr/stdout 追加写入 <userData>/backend.log（带时间戳）。
 * 日志写失败绝不允许影响启动/退出流程。
 */
function appendBackendLog(source, line) {
  const message = String(line);
  if (!message.trim()) return;
  try {
    const dir = app.getPath('userData');
    fs.mkdirSync(dir, { recursive: true });
    const logFile = path.join(dir, 'backend.log');
    try {
      const stat = fs.statSync(logFile);
      if (stat.size > LOG_ROTATE_BYTES) fs.renameSync(logFile, `${logFile}.1`);
    } catch {
      /* 文件不存在或轮转失败，忽略 */
    }
    fs.appendFileSync(logFile, `[${new Date().toISOString()}] [${source}] ${sanitizeLogLine(message)}\n`, 'utf8');
  } catch {
    /* 日志系统永不抛出 */
  }
}

function readAppVersion() {
  try {
    return app.getVersion() || '0.1.0';
  } catch {
    return '0.1.0';
  }
}

function isAllowedInAppUrl(rawUrl) {
  try {
    const url = new URL(rawUrl);
    if (url.protocol === 'file:') return true;
    if (!app.isPackaged && url.origin === new URL(DEV_SERVER_URL).origin) return true;
    // 打包后渲染进程走 file://，不应再导航到任何 http(s) 页面
    return false;
  } catch {
    return false;
  }
}

function openExternalIfAllowed(rawUrl) {
  try {
    const url = new URL(rawUrl);
    if (ALLOWED_EXTERNAL_PROTOCOLS.has(url.protocol)) {
      shell.openExternal(url.toString()).catch(() => {});
    }
  } catch {
    /* 非法 URL 直接忽略 */
  }
}

// ---------------------------------------------------------------------------
// 后端进程管理
// ---------------------------------------------------------------------------

/**
 * 计算后端启动参数。开发模式用仓库内 venv，生产模式用 resources 下的单文件 exe。
 */
function backendLaunchSpec() {
  const userData = app.getPath('userData');
  if (!app.isPackaged) {
    const backendDir = path.join(app.getAppPath(), 'backend');
    const python =
      process.platform === 'win32'
        ? path.join(backendDir, '.venv', 'Scripts', 'python.exe')
        : path.join(backendDir, '.venv', 'bin', 'python');
    return {
      command: python,
      args: ['-m', 'app.main', '--dev', '--config-dir', userData],
      cwd: backendDir,
      dev: true,
    };
  }
  return {
    command: path.join(
      process.resourcesPath,
      process.platform === 'win32' ? 'secretgator-backend.exe' : 'secretgator-backend',
    ),
    args: ['--config-dir', userData],
    cwd: userData,
    dev: false,
  };
}

/**
 * 从一行 stdout 中解析握手 JSON。命中返回 info，否则返回 null。
 */
function parseHandshakeLine(line) {
  if (!line.startsWith(READY_PREFIX)) return null;
  const raw = line.slice(READY_PREFIX.length).trim();
  if (!raw) return null;
  let info;
  try {
    info = JSON.parse(raw);
  } catch {
    return null;
  }
  if (!info || typeof info !== 'object') return null;
  const port = Number(info.port);
  const token = typeof info.token === 'string' ? info.token : '';
  if (!Number.isInteger(port) || port <= 0 || port > 65535) return null;
  if (!token) return null;
  return {
    port,
    token,
    pid: Number.isInteger(info.pid) && info.pid > 0 ? info.pid : null,
    version: typeof info.version === 'string' && info.version ? info.version : readAppVersion(),
    dev: typeof info.dev === 'boolean' ? info.dev : !app.isPackaged,
  };
}

/**
 * 开发模式下若 8765 上已有健康的 dev 后端（例如 scripts/dev.mjs 已经拉起），
 * 直接复用，避免 Electron 再 spawn 一个抢端口。返回健康检查结果或 null。
 */
async function adoptRunningDevBackend() {
  const url = 'http://127.0.0.1:8765/api/health';
  try {
    const response = await fetch(url, { signal: AbortSignal.timeout(1500) });
    if (!response.ok) return null;
    const body = await response.json().catch(() => null);
    if (!body || body.status !== 'ok') return null;
    return body;
  } catch {
    return null;
  }
}

/**
 * 启动后端并等待握手 + 健康检查通过。
 * @returns {Promise<void>}
 */
async function startBackend() {
  // 开发模式：优先复用已经跑在 8765 的 dev 后端（scripts/dev.mjs 会先拉起它）
  if (!app.isPackaged) {
    const existing = await adoptRunningDevBackend();
    if (existing) {
      runtime = {
        apiBase: 'http://127.0.0.1:8765',
        token: 'dev-local-token',
        version: typeof existing.version === 'string' ? existing.version : readAppVersion(),
        dev: true,
      };
      appendBackendLog('main', '复用已在运行的开发后端 127.0.0.1:8765');
      return;
    }
  }

  const spec = backendLaunchSpec();

  if (!fs.existsSync(spec.command)) {
    throw new Error(
      spec.dev
        ? `未找到本地引擎解释器：${spec.command}\n请先在 backend 目录执行：python -m venv .venv && .venv/Scripts|bin/pip install -r requirements.txt`
        : `未找到本地引擎：${spec.command}\n安装包不完整，请重新安装 SecretGator。`
    );
  }

  appendBackendLog('main', `启动本地引擎：${spec.command} ${spec.args.join(' ')}（cwd=${spec.cwd}）`);

  let child;
  try {
    child = spawn(spec.command, spec.args, {
      cwd: spec.cwd,
      windowsHide: true,
      stdio: ['ignore', 'pipe', 'pipe'],
      env: {
        ...process.env,
        PYTHONUNBUFFERED: '1',
        PYTHONIOENCODING: 'utf-8',
        PYTHONUTF8: '1',
      },
    });
  } catch (error) {
    throw new Error(`无法启动本地引擎：${error.message}`);
  }

  backend = {
    child,
    pid: child.pid || 0,
    port: 0,
    token: '',
    version: readAppVersion(),
    dev: spec.dev,
  };
  ownsBackend = true;

  const handshake = new Promise((resolve, reject) => {
    let settled = false;
    const timer = setTimeout(() => {
      if (settled) return;
      settled = true;
      reject(new Error(`本地引擎启动超时（${Math.round(BACKEND_HANDSHAKE_TIMEOUT_MS / 1000)} 秒内未收到握手信号）。`));
    }, BACKEND_HANDSHAKE_TIMEOUT_MS);
    timer.unref?.();

    const finish = (fn, value) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      fn(value);
    };

    // stdout：握手行 + 常规日志（握手行绝不落盘，避免 token 泄漏）
    if (child.stdout) {
      const stdoutLines = readline.createInterface({ input: child.stdout, crlfDelay: Infinity });
      stdoutLines.on('line', (line) => {
        const info = parseHandshakeLine(line);
        if (info) {
          finish(resolve, info);
          return;
        }
        appendBackendLog('backend:stdout', line);
      });
    }

    // stderr：全部追加进 backend.log，供崩溃排查
    if (child.stderr) {
      const stderrLines = readline.createInterface({ input: child.stderr, crlfDelay: Infinity });
      stderrLines.on('line', (line) => appendBackendLog('backend:stderr', line));
    }

    child.once('error', (error) => {
      finish(reject, new Error(`本地引擎进程异常：${error.message}`));
    });

    child.once('exit', (code, signal) => {
      if (quitting || backendKilled) return;
      const detail = `退出码 ${code ?? 'null'}，信号 ${signal ?? 'null'}`;
      if (backend && backend.token) {
        // 已握手后异常退出：提示用户
        finish(reject, new Error(`本地引擎意外退出（${detail}）。`));
        notifyBackendCrash(detail);
      } else {
        // 启动阶段就退出：握手失败
        finish(reject, new Error(`本地引擎启动失败（${detail}）。请查看 ${path.join(app.getPath('userData'), 'backend.log')} 获取详情。`));
      }
    });
  });

  let info;
  try {
    info = await handshake;
  } catch (error) {
    throw error;
  }

  if (!backend) throw new Error('本地引擎状态丢失。');
  backend.port = info.port;
  backend.token = info.token;
  backend.pid = info.pid || backend.pid;
  backend.version = info.version;
  backend.dev = info.dev;

  // 拿到握手后才允许健康检查（后端此时可能还在注册路由）
  await waitForHealth(info.port);

  runtime = {
    apiBase: `http://127.0.0.1:${info.port}`,
    token: info.token,
    version: info.version,
    dev: info.dev,
  };
  appendBackendLog('main', `本地引擎就绪：port=${info.port} version=${info.version} dev=${info.dev}`);
}

/**
 * 轮询 /api/health，全部失败则抛错。
 */
async function waitForHealth(port) {
  const url = `http://127.0.0.1:${port}/api/health`;
  let lastError = '未知错误';
  for (let attempt = 1; attempt <= HEALTH_MAX_ATTEMPTS; attempt += 1) {
    if (quitting || backendKilled) throw new Error('启动已取消。');
    try {
      const response = await fetch(url, { signal: AbortSignal.timeout(HEALTH_ATTEMPT_TIMEOUT_MS) });
      if (response.ok) {
        const body = await response.json().catch(() => null);
        if (!body || body.status === 'ok') return body;
        lastError = `健康检查返回异常状态：${JSON.stringify(body).slice(0, 200)}`;
      } else {
        lastError = `健康检查 HTTP ${response.status}`;
      }
    } catch (error) {
      if (error && (error.name === 'TimeoutError' || error.name === 'AbortError')) {
        lastError = '健康检查请求超时（3 秒）';
      } else {
        lastError = (error && error.cause && error.cause.code) || (error && error.message) || String(error);
      }
    }
    if (attempt < HEALTH_MAX_ATTEMPTS) await delay(HEALTH_INTERVAL_MS);
  }
  throw new Error(`本地引擎健康检查失败（已尝试 ${HEALTH_MAX_ATTEMPTS} 次，每次 3 秒超时）：${lastError}`);
}

/**
 * 若进程仍在运行则返回 true。
 */
function isBackendPidAlive(pid) {
  if (!pid) return false;
  try {
    process.kill(pid, 0);
    return true;
  } catch {
    return false;
  }
}

/**
 * 杀掉后端整棵进程树。可重复调用；只做一次。
 * Windows: taskkill /PID <pid> /T /F（spawn 后不等待）；其他平台: SIGTERM。
 */
function killBackend() {
  if (!ownsBackend) return;
  if (backendKilled) return;
  backendKilled = true;
  if (!backend) return;
  const { child } = backend;
  const pid = backend.pid || child.pid;
  if (!pid) return;

  appendBackendLog('main', `结束本地引擎进程树 pid=${pid}`);

  // 断开管道，避免子进程写入阻塞
  try {
    child.stdout?.destroy();
    child.stderr?.destroy();
  } catch {
    /* ignore */
  }

  if (process.platform === 'win32') {
    // 必须同步等待 taskkill 完成：Electron 主进程一旦退出，未完成的子进程（taskkill 自己）
    // 可能被 job object 连带杀掉，后端就残留成孤儿进程。spawnSync 只阻塞几十毫秒。
    let killed = false;
    try {
      const result = spawnSync('taskkill', ['/PID', String(pid), '/T', '/F'], {
        windowsHide: true,
        stdio: 'ignore',
        timeout: 5000,
      });
      killed = result.status === 0;
    } catch {
      killed = false;
    }
    if (!killed) {
      try {
        child.kill('SIGKILL');
      } catch {
        /* ignore */
      }
    }
  } else {
    try {
      child.kill('SIGTERM');
    } catch {
      /* ignore */
    }
    const forceTimer = setTimeout(() => {
      if (isBackendPidAlive(pid)) {
        try {
          child.kill('SIGKILL');
        } catch {
          /* ignore */
        }
      }
    }, 3000);
    forceTimer.unref?.();
  }
}

/**
 * 握手完成后后端意外退出：弹中文提示并退出应用。
 */
function notifyBackendCrash(detail) {
  if (backendExitNotified || quitting) return;
  backendExitNotified = true;
  backendKilled = true;
  appendBackendLog('main', `本地引擎异常退出：${detail}`);
  const logFile = path.join(app.getPath('userData'), 'backend.log');
  try {
    dialog.showErrorBox(
      'SecretGator 本地引擎已停止',
      `本地引擎意外退出（${detail}）。\n\n应用将自动关闭，请重新启动 SecretGator。\n诊断日志：${logFile}`
    );
  } catch {
    /* 对话框失败时仍然退出 */
  }
  quitting = true;
  app.quit();
}

// ---------------------------------------------------------------------------
// 渲染进程加载
// ---------------------------------------------------------------------------

async function loadRenderer(win) {
  if (!app.isPackaged) {
    let lastError = null;
    for (let attempt = 1; attempt <= DEV_LOAD_MAX_ATTEMPTS; attempt += 1) {
      try {
        await win.loadURL(DEV_SERVER_URL);
        appendBackendLog('main', `已加载开发服务器 ${DEV_SERVER_URL}（第 ${attempt} 次尝试成功）`);
        return;
      } catch (error) {
        lastError = error;
        appendBackendLog('main', `加载开发服务器失败（第 ${attempt}/${DEV_LOAD_MAX_ATTEMPTS} 次）：${error.message}`);
        if (attempt < DEV_LOAD_MAX_ATTEMPTS) await delay(DEV_LOAD_RETRY_MS);
      }
    }
    throw new Error(
      `无法连接前端开发服务器 ${DEV_SERVER_URL}。\n请确认已运行 npm run web（Vite 默认端口 5173）。\n最后一次错误：${lastError ? lastError.message : '未知'}`
    );
  }

  // 生产：前端产物位于 asar 内的 frontend/dist/index.html。
  // __dirname 在 asar 中形如 ...\resources\app.asar\electron，
  // 因此 ../frontend/dist/index.html 经 Electron 的 asar 补丁后可被 fs/loadFile 正常读取。
  const indexHtml = path.join(__dirname, '..', 'frontend', 'dist', 'index.html');
  if (!fs.existsSync(indexHtml)) {
    throw new Error(`缺少前端构建产物：${indexHtml}\n请先执行 npm run build:web 并重新打包。`);
  }
  await win.loadFile(indexHtml);
  appendBackendLog('main', `已加载界面 ${indexHtml}`);
}

// ---------------------------------------------------------------------------
// 窗口
// ---------------------------------------------------------------------------

function sendMaximizeState(win, isMaximized) {
  if (!win || win.isDestroyed()) return;
  win.webContents.send('window:maximized', isMaximized);
}


// ---------------------------------------------------------------------------
// 启动动画（splash）：深色卡片 + logo + 呼吸光环 + 进度条，至少停留 SPLASH_MIN_MS
// ---------------------------------------------------------------------------

function splashLogoDataUrl() {
  try {
    const logoPath = path.join(__dirname, 'splash-logo.png');
    if (fs.existsSync(logoPath)) {
      return 'data:image/png;base64,' + fs.readFileSync(logoPath).toString('base64');
    }
  } catch {
    /* 读取失败则回退到字母徽标 */
  }
  return null;
}

function splashHtml(logoDataUrl) {
  const chinese = /^zh(?:[-_]|$)/i.test(app.getLocale());
  const logo = logoDataUrl
    ? `<img class="logo" src="${logoDataUrl}" alt="" />`
    : `<div class="core">SG</div>`;
  return `<!doctype html><html><head><meta charset="utf-8"><style>
  * { box-sizing: border-box; }
  html, body { margin: 0; height: 100%; background: #0b0d10; color: #e6edf3;
    font-family: "Segoe UI", system-ui, sans-serif; overflow: hidden; }
  .wrap { height: 100%; display: flex; flex-direction: column; align-items: center;
    justify-content: center; gap: 18px; position: relative;
    transition: opacity .22s ease; }
  body.fade-out .wrap { opacity: 0; }
  .halo { position: relative; width: 88px; height: 88px; display: grid; place-items: center; }
  .halo::before, .halo::after { content: ""; position: absolute; inset: 0; border-radius: 50%;
    border: 1px solid rgba(34, 211, 238, .35); animation: breathe 2.2s ease-in-out infinite; }
  .halo::after { animation-delay: 1.1s; }
  .logo { width: 64px; height: 64px; border-radius: 18px; object-fit: cover;
    box-shadow: 0 0 32px rgba(34, 211, 238, .45); animation: corePulse 2.2s ease-in-out infinite; }
  .core { width: 52px; height: 52px; border-radius: 16px;
    background: radial-gradient(circle at 30% 25%, #22d3ee, #0e7490 70%);
    box-shadow: 0 0 32px rgba(34, 211, 238, .45), inset 0 0 12px rgba(255,255,255,.25);
    display: grid; place-items: center; font-weight: 700; font-size: 20px; color: #041014;
    animation: corePulse 2.2s ease-in-out infinite; }
  .name { font-size: 20px; font-weight: 650; letter-spacing: .4px; }
  .name b { color: #22d3ee; font-weight: 650; }
  .sub { font-size: 11.5px; color: #8b98a5; letter-spacing: .06em; }
  .bar { width: 210px; height: 3px; border-radius: 3px; background: #1f2630; overflow: hidden; }
  .bar > i { display: block; height: 100%; width: 38%; border-radius: 3px;
    background: linear-gradient(90deg, #22d3ee, #a78bfa); animation: slide 1.35s ease-in-out infinite; }
  .hint { position: absolute; bottom: 14px; font-size: 10.5px; color: #5b6673; letter-spacing: .04em; }
  @keyframes breathe { 0% { transform: scale(.72); opacity: .9; } 70% { transform: scale(1.18); opacity: 0; } 100% { opacity: 0; } }
  @keyframes corePulse { 0%, 100% { transform: scale(1); } 50% { transform: scale(1.06); } }
  @keyframes slide { 0% { transform: translateX(-110%); } 100% { transform: translateX(285%); } }
</style></head><body><div class="wrap">
  <div class="halo">${logo}</div>
  <div class="name">Secret<b>Gator</b></div>
  <div class="sub">${chinese ? '本地引擎启动中' : 'Starting local engine'}</div>
  <div class="bar"><i></i></div>
  <div class="hint">${chinese ? '断网可用 · 本地脱敏' : 'Offline redaction on this device'}</div>
</div></body></html>`;
}

/** @type {BrowserWindow | null} */
let splashWindow = null;

function createSplash() {
  try {
    splashWindow = new BrowserWindow({
      width: 460,
      height: 300,
      frame: false,
      resizable: false,
      movable: true,
      show: true,
      center: true,
      alwaysOnTop: true,
      skipTaskbar: true,
      backgroundColor: '#0b0d10',
      webPreferences: { contextIsolation: true, nodeIntegration: false, sandbox: true },
    });
    splashWindow.loadURL('data:text/html;charset=utf-8,' + encodeURIComponent(splashHtml(splashLogoDataUrl())));
    splashWindow.on('closed', () => {
      splashWindow = null;
    });
  } catch (error) {
    appendBackendLog('main', `启动动画创建失败（忽略）：${error.message}`);
    splashWindow = null;
  }
  return splashWindow;
}

async function fadeOutSplash() {
  const splash = splashWindow;
  if (!splash || splash.isDestroyed()) return;
  try {
    await splash.webContents.executeJavaScript("document.body.classList.add('fade-out')");
  } catch {
    /* 页面还没加载完就直接关 */
  }
  await delay(SPLASH_FADE_MS);
  if (splashWindow === splash && !splash.isDestroyed()) splash.destroy();
  splashWindow = null;
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1360,
    height: 880,
    minWidth: 1080,
    minHeight: 700,
    show: false,
    frame: false,
    backgroundColor: '#0b0d10',
    autoHideMenuBar: true,
    title: 'SecretGator',
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      webSecurity: true,
      allowRunningInsecureContent: false,
      webviewTag: false,
      spellcheck: false,
      devTools: !app.isPackaged,
    },
  });

  const { webContents } = mainWindow;

  // 外部链接一律不新开窗口；仅 https 交给系统浏览器（白名单协议）
  webContents.setWindowOpenHandler(({ url }) => {
    openExternalIfAllowed(url);
    return { action: 'deny' };
  });

  // 禁止导航到应用之外的页面（防钓鱼/防渲染进程被劫持后跳转外网）
  webContents.on('will-navigate', (event, url) => {
    if (isAllowedInAppUrl(url)) return;
    event.preventDefault();
    appendBackendLog('main', `已拦截外部导航：${url}`);
    openExternalIfAllowed(url);
  });

  webContents.on('will-attach-webview', (event) => {
    event.preventDefault();
  });

  webContents.on('render-process-gone', (_event, details) => {
    appendBackendLog('main', `渲染进程退出：reason=${details.reason} exitCode=${details.exitCode}`);
  });

  mainWindow.on('maximize', () => sendMaximizeState(mainWindow, true));
  mainWindow.on('unmaximize', () => sendMaximizeState(mainWindow, false));
  mainWindow.on('close', () => killBackend());
  mainWindow.on('closed', () => {
    mainWindow = null;
  });

  return mainWindow;
}

// 只允许从 app 会话发起必要权限（本应用不需要任何设备权限）
function hardenSession() {
  try {
    session.defaultSession.setPermissionRequestHandler((_wc, _permission, callback) => callback(false));
    session.defaultSession.setPermissionCheckHandler(() => false);
  } catch {
    /* 某些平台可能不支持，忽略 */
  }
}

// ---------------------------------------------------------------------------
// IPC
// ---------------------------------------------------------------------------

function registerIpc() {
  ipcMain.handle('runtime:get', () => runtime);
  ipcMain.handle('window:minimize', () => {
    const win = BrowserWindow.getFocusedWindow() || mainWindow;
    if (win && !win.isDestroyed()) win.minimize();
    return true;
  });
  ipcMain.handle('window:maximize', () => {
    const win = BrowserWindow.getFocusedWindow() || mainWindow;
    if (!win || win.isDestroyed()) return false;
    if (win.isMaximized()) win.unmaximize();
    else win.maximize();
    return win.isMaximized();
  });
  ipcMain.handle('window:close', () => {
    const win = BrowserWindow.getFocusedWindow() || mainWindow;
    if (win && !win.isDestroyed()) win.close();
    return true;
  });
  ipcMain.handle('window:is-maximized', () => {
    const win = BrowserWindow.getFocusedWindow() || mainWindow;
    return Boolean(win && !win.isDestroyed() && win.isMaximized());
  });
}

// ---------------------------------------------------------------------------
// 启动 / 退出
// ---------------------------------------------------------------------------

async function bootstrap() {
  Menu.setApplicationMenu(null);
  hardenSession();
  registerIpc();

  const win = createWindow();
  win.on('page-title-updated', (event) => event.preventDefault());
  createSplash();
  const splashStartedAt = Date.now();

  try {
    await startBackend();
  } catch (error) {
    startupFailed = true;
    quitWithError('SecretGator 启动失败', `${error.message}\n\n诊断日志：${path.join(app.getPath('userData'), 'backend.log')}`);
    return;
  }

  try {
    await loadRenderer(win);
  } catch (error) {
    startupFailed = true;
    quitWithError('SecretGator 界面加载失败', error.message);
    return;
  }

  // 保证启动动画至少停留 1.7s，再淡出切主窗口
  const remain = Math.max(0, SPLASH_MIN_MS - (Date.now() - splashStartedAt));
  if (remain > 0) await delay(remain);
  await fadeOutSplash();

  if (win.isDestroyed()) return;
  win.show();
  win.focus();
}

function quitWithError(title, message) {
  appendBackendLog('main', `${title}：${message}`);
  try {
    dialog.showErrorBox(title, message);
  } catch {
    /* ignore */
  }
  if (splashWindow && !splashWindow.isDestroyed()) splashWindow.destroy();
  splashWindow = null;
  killBackend();
  quitting = true;
  app.exit(1);
}

const gotSingleInstanceLock = app.requestSingleInstanceLock();
if (!gotSingleInstanceLock) {
  // 已有实例：本进程直接退出（第二个实例不会拉起第二个后端）
  app.quit();
} else {
  app.on('second-instance', () => {
    if (!mainWindow || mainWindow.isDestroyed()) return;
    if (mainWindow.isMinimized()) mainWindow.restore();
    mainWindow.show();
    mainWindow.focus();
  });

  app.whenReady().then(bootstrap).catch((error) => {
    startupFailed = true;
    quitWithError('SecretGator 启动异常', String((error && error.stack) || error));
  });

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0 && runtime) {
      const win = createWindow();
      loadRenderer(win)
        .then(() => win.show())
        .catch((error) => quitWithError('SecretGator 界面加载失败', error.message));
    }
  });

  app.on('window-all-closed', () => {
    killBackend();
    if (process.platform !== 'darwin') app.quit();
  });

  // 退出前确保子进程树被杀掉（Windows 用 taskkill /T /F）
  app.on('before-quit', () => {
    quitting = true;
    killBackend();
  });

  app.on('will-quit', () => {
    quitting = true;
    killBackend();
  });

  process.on('exit', () => killBackend());
  process.on('SIGINT', () => {
    quitting = true;
    killBackend();
    app.quit();
  });
  process.on('SIGTERM', () => {
    quitting = true;
    killBackend();
    app.quit();
  });

  process.on('uncaughtException', (error) => {
    appendBackendLog('main', `未捕获异常：${(error && error.stack) || error}`);
    if (startupFailed) return;
    startupFailed = true;
    quitWithError('SecretGator 运行异常', String((error && error.message) || error));
  });

  process.on('unhandledRejection', (reason) => {
    appendBackendLog('main', `未处理的 Promise 拒绝：${String((reason && reason.stack) || reason)}`);
  });
}
