/**
 * npm run smoke —— 后端契约冒烟测试（零第三方依赖，只用 Node 内置模块）。
 *
 * 覆盖 docs/CONTRACT.md §7 验收清单中的后端部分：
 *   1. 启动 backend/.venv/Scripts/python.exe -m app.main --dev --config-dir <临时目录>
 *   2. 解析 stdout 的 __SECRETGATOR_READY__ 握手（port + token）
 *   3. GET  /api/health               → 200 且 status=ok
 *   4. POST /api/redact（带 token）    → 200，占位符存在、原文不再出现
 *   5. POST /api/redact（无 token）    → 401
 *   6. POST /api/analyze（未脱敏密钥）  → 400（不能是 500）
 *   7. 杀掉进程树并断言其退出（无孤儿进程）
 *
 * 退出码：0 全部通过；1 存在失败项。
 */

import { spawn } from 'node:child_process';
import fs from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import readline from 'node:readline';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const BACKEND_DIR = path.join(ROOT, 'backend');
const IS_WINDOWS = process.platform === 'win32';
const PYTHON = IS_WINDOWS
  ? path.join(BACKEND_DIR, '.venv', 'Scripts', 'python.exe')
  : path.join(BACKEND_DIR, '.venv', 'bin', 'python');
const READY_PREFIX = '__SECRETGATOR_READY__';
const DEV_PORT = 8765;
const HANDSHAKE_TIMEOUT_MS = 60_000;

const SAMPLE_TEXT = [
  '2026-01-15 12:30:45,123 ERROR payment-service failed to reach db',
  'upstream=192.168.1.10 user=zhangwei@example.com phone=13800138000',
  'id_card=11010519491231002X',
  'Authorization: Bearer sk-proj-abcdefghijklmnopqrstuvwxyz0123456789',
  'dsn=postgresql://root:S3cretP%40ss@10.0.0.12:5432/payments',
].join('\n');

// 样例中必须消失的原文
const SECRET_LITERALS = [
  'sk-proj-abcdefghijklmnopqrstuvwxyz0123456789',
  '192.168.1.10',
  'zhangwei@example.com',
  '13800138000',
  '11010519491231002X',
  'S3cretP',
];

// 样例中必须出现的占位符类型
const EXPECTED_PLACEHOLDERS = ['API_KEY', 'IP_ADDRESS', 'EMAIL', 'PHONE_NUMBER', 'ID_CARD', 'CONNECTION_STRING'];

const checks = [];
let backendToken = '';

function check(name, passed, detail = '') {
  checks.push({ name, passed: Boolean(passed), detail });
  const mark = passed ? '✓' : '✗';
  console.log(`  ${mark} ${name}${detail ? ` — ${detail}` : ''}`);
}

function sanitize(text) {
  let value = String(text);
  if (backendToken) value = value.split(backendToken).join('<token>');
  return value.replace(/(X-DR-Token\s*[:=]\s*)\S+/gi, '$1<token>');
}

function isAlive(pid) {
  try {
    process.kill(pid, 0);
    return true;
  } catch {
    return false;
  }
}

function isPortInUse(port) {
  return new Promise((resolve) => {
    const socket = net.connect({ port, host: '127.0.0.1' });
    const finish = (used) => {
      socket.destroy();
      resolve(used);
    };
    socket.setTimeout(800);
    socket.once('connect', () => finish(true));
    socket.once('timeout', () => finish(false));
    socket.once('error', () => finish(false));
  });
}

function delay(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

/** 杀掉进程树：Windows taskkill /T /F；其他平台 SIGTERM→SIGKILL */
function killTree(pid) {
  if (!pid) return Promise.resolve(false);
  if (IS_WINDOWS) {
    return new Promise((resolve) => {
      let settled = false;
      const done = (value) => {
        if (settled) return;
        settled = true;
        resolve(value);
      };
      try {
        const killer = spawn('taskkill', ['/PID', String(pid), '/T', '/F'], {
          stdio: 'ignore',
          windowsHide: true,
        });
        killer.once('close', () => done(true));
        killer.once('error', () => done(false));
      } catch {
        done(false);
      }
      setTimeout(() => done(false), 15_000).unref?.();
    });
  }
  try {
    process.kill(pid, 'SIGTERM');
  } catch {
    return Promise.resolve(false);
  }
  return delay(1500)
    .then(() => {
      try {
        process.kill(pid, 'SIGKILL');
      } catch {
        /* 已退出 */
      }
      return true;
    });
}

function waitForExit(child, timeoutMs) {
  if (!child || child.exitCode !== null || child.signalCode) return Promise.resolve(true);
  return new Promise((resolve) => {
    const timer = setTimeout(() => resolve(false), timeoutMs);
    child.once('exit', () => {
      clearTimeout(timer);
      resolve(true);
    });
  });
}

function launchBackend(configDir) {
  const stderrTail = [];
  const stdoutTail = [];

  const child = spawn(PYTHON, ['-m', 'app.main', '--dev', '--config-dir', configDir], {
    cwd: BACKEND_DIR,
    windowsHide: true,
    stdio: ['ignore', 'pipe', 'pipe'],
    env: {
      ...process.env,
      PYTHONUNBUFFERED: '1',
      PYTHONIOENCODING: 'utf-8',
      PYTHONUTF8: '1',
    },
  });

  const ready = new Promise((resolve, reject) => {
    let settled = false;
    const timer = setTimeout(() => {
      finish(reject, new Error(`等待后端握手超时（${HANDSHAKE_TIMEOUT_MS / 1000} 秒）。`));
    }, HANDSHAKE_TIMEOUT_MS);
    timer.unref?.();

    const finish = (fn, value) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      fn(value);
    };

    child.once('error', (error) => finish(reject, new Error(`无法启动后端：${error.message}`)));

    child.once('exit', (code, signal) => {
      finish(
        reject,
        new Error(
          `后端在握手前退出（code=${code ?? 'null'} signal=${signal ?? 'null'}）。\n最近 stderr：\n${sanitize(
            stderrTail.join('\n') || '(空)'
          )}`
        )
      );
    });

    if (child.stdout) {
      const lines = readline.createInterface({ input: child.stdout, crlfDelay: Infinity });
      lines.on('line', (line) => {
        if (line.startsWith(READY_PREFIX)) {
          try {
            const info = JSON.parse(line.slice(READY_PREFIX.length).trim());
            if (info && Number.isInteger(info.port) && info.port > 0 && typeof info.token === 'string' && info.token) {
              backendToken = info.token;
              finish(resolve, info);
              return;
            }
            finish(reject, new Error('握手 JSON 缺少合法的 port/token 字段。'));
          } catch (error) {
            finish(reject, new Error(`握手 JSON 解析失败：${error.message}`));
          }
          return;
        }
        stdoutTail.push(line);
        if (stdoutTail.length > 100) stdoutTail.shift();
      });
    }

    if (child.stderr) {
      const lines = readline.createInterface({ input: child.stderr, crlfDelay: Infinity });
      lines.on('line', (line) => {
        stderrTail.push(line);
        if (stderrTail.length > 200) stderrTail.shift();
      });
    }
  });

  return { child, ready, stderrTail, stdoutTail };
}

async function httpJson(url, { method = 'GET', token, body, timeoutMs = 20_000 } = {}) {
  const headers = {};
  if (token) headers['X-DR-Token'] = token;
  if (body !== undefined) headers['Content-Type'] = 'application/json';
  const response = await fetch(url, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
    signal: AbortSignal.timeout(timeoutMs),
  });
  const text = await response.text();
  let json = null;
  try {
    json = JSON.parse(text);
  } catch {
    /* 非 JSON 响应，保留 text */
  }
  return { status: response.status, json, text, contentType: response.headers.get('content-type') || '' };
}

async function main() {
  console.log('—— SecretGator 后端冒烟测试 ——');

  if (!fs.existsSync(PYTHON)) {
    check('Python 虚拟环境存在', false, `缺少 ${PYTHON}`);
    return;
  }
  check('Python 虚拟环境存在', true, PYTHON);
  console.log(`  python: ${PYTHON}`);

  // 后端调用 bind_socket() 时若 8765 被占用会自动退回系统随机端口，因此这里只提示不阻塞
  if (await isPortInUse(DEV_PORT)) {
    console.log(`  note: 端口 ${DEV_PORT} 已被占用，后端将自动改用随机端口（不影响本次冒烟）。`);
  } else {
    console.log(`  note: 端口 ${DEV_PORT} 空闲（本次冒烟使用 --dev 固定端口）。`);
  }

  const configDir = fs.mkdtempSync(path.join(os.tmpdir(), 'secretgator-smoke-'));
  /** @type {import('node:child_process').ChildProcess | null} */
  let child = null;
  let backendPid = 0;

  try {
    console.log(`  config-dir: ${configDir}`);
    const launched = launchBackend(configDir);
    child = launched.child;
    backendPid = child.pid || 0;

    let info;
    try {
      info = await launched.ready;
    } catch (error) {
      check('后端完成 __SECRETGATOR_READY__ 握手', false, sanitize(error.message));
      return;
    }
    backendPid = Number.isInteger(info.pid) && info.pid > 0 ? info.pid : backendPid;
    check(
      '后端完成 __SECRETGATOR_READY__ 握手',
      true,
      `port=${info.port} version=${info.version ?? '?'} pid=${backendPid}`
    );

    const base = `http://127.0.0.1:${info.port}`;
    const token = info.token;

    // ---- 健康检查（免 token，允许短暂重试） --------------------------------
    let health = null;
    for (let attempt = 1; attempt <= 120; attempt += 1) {
      try {
        const response = await httpJson(`${base}/api/health`, { timeoutMs: 3000 });
        if (response.status === 200) {
          health = response;
          break;
        }
      } catch {
        /* 后端还没开始监听 */
      }
      await delay(250);
    }
    check('GET /api/health 返回 200', Boolean(health), health ? '健康检查通过' : '120 次轮询均失败');
    if (health) {
      check('GET /api/health status=ok', health.json?.status === 'ok', JSON.stringify(health.json ?? health.text).slice(0, 240));
      check(
        'GET /api/health 含 version / max_text_length',
        typeof health.json?.version === 'string' && typeof health.json?.max_text_length === 'number',
        `version=${health.json?.version} max_text_length=${health.json?.max_text_length}`
      );
    }

    // ---- 带 token 的脱敏 --------------------------------------------------
    const redact = await httpJson(`${base}/api/redact`, {
      method: 'POST',
      token,
      body: { text: SAMPLE_TEXT, options: { enable_ner: true } },
    });
    check('POST /api/redact（带 token）返回 200', redact.status === 200, `HTTP ${redact.status}`);
    const redactedText = typeof redact.json?.redacted_text === 'string' ? redact.json.redacted_text : '';

    const missingPlaceholders = EXPECTED_PLACEHOLDERS.filter(
      (type) => !new RegExp(`<${type}_\\d+>`).test(redactedText)
    );
    check(
      '脱敏结果包含全部预期占位符',
      missingPlaceholders.length === 0,
      missingPlaceholders.length
        ? `缺少 ${missingPlaceholders.join(', ')}；实际输出：${redactedText.slice(0, 400)}`
        : EXPECTED_PLACEHOLDERS.join(', ')
    );

    const leaked = SECRET_LITERALS.filter((literal) => redactedText.includes(literal));
    check(
      '脱敏结果中原文不再出现',
      leaked.length === 0,
      leaked.length ? `泄漏：${leaked.join(', ')}` : `${SECRET_LITERALS.length} 类原文均已替换`
    );

    const entities = Array.isArray(redact.json?.entities) ? redact.json.entities : [];
    check(
      'entities 结构完整',
      entities.length > 0 &&
        entities.every(
          (entity) =>
            typeof entity?.type === 'string' &&
            typeof entity?.original === 'string' &&
            typeof entity?.placeholder === 'string' &&
            Number.isInteger(entity?.occurrences)
        ),
      `entities=${entities.length} 条`
    );

    // ---- 无 token 的脱敏 --------------------------------------------------
    const unauthorized = await httpJson(`${base}/api/redact`, {
      method: 'POST',
      body: { text: 'ping 192.168.1.10' },
    });
    check('POST /api/redact（无 token）返回 401', unauthorized.status === 401, `HTTP ${unauthorized.status}`);

    const wrongToken = await httpJson(`${base}/api/redact`, {
      method: 'POST',
      token: 'deadbeef'.repeat(8),
      body: { text: 'ping 192.168.1.10' },
    });
    check('POST /api/redact（错误 token）返回 401', wrongToken.status === 401, `HTTP ${wrongToken.status}`);

    // ---- analyze 兜底拦截（即使没有配置用户 key，也必须是 400） ------------
    const analyze = await httpJson(`${base}/api/analyze`, {
      method: 'POST',
      token,
      body: {
        redacted_text: 'please check log line with sk-proj-abcdefghijklmnopqrstuvwxyz0123456789 inside',
        instruction: '定位报错原因',
      },
    });
    check(
      'POST /api/analyze（未脱敏密钥）返回 400 拦截',
      analyze.status === 400,
      `HTTP ${analyze.status}${analyze.status === 500 ? '（不得为 500）' : ''} detail=${String(
        analyze.json?.detail ?? ''
      ).slice(0, 160)}`
    );
  } catch (error) {
    check('冒烟流程未抛出未预期异常', false, sanitize(error && (error.stack || error.message || error)));
  } finally {
    // ---- 退出与清理 --------------------------------------------------------
    if (backendPid) {
      const pidAliveBefore = isAlive(backendPid);
      const killed = await killTree(backendPid);
      const exited = await waitForExit(child, 15_000);
      const aliveAfter = isAlive(backendPid);
      check(
        '杀掉后端进程树后进程已退出（无残留）',
        killed && exited && !aliveAfter,
        `pid=${backendPid} 结束前存活=${pidAliveBefore} 结束后存活=${aliveAfter}`
      );
    }
    try {
      fs.rmSync(configDir, { recursive: true, force: true });
    } catch {
      /* ignore */
    }
  }
}

const failed = () => checks.filter((item) => !item.passed).length;

main()
  .catch((error) => {
    check('冒烟测试运行未崩溃', false, sanitize(error && (error.stack || error.message || error)));
  })
  .finally(() => {
    const passedCount = checks.filter((item) => item.passed).length;
    console.log(`\n—— 结果：${passedCount}/${checks.length} 项通过 ——`);
    if (failed() > 0) {
      console.log('失败项：');
      for (const item of checks.filter((entry) => !entry.passed)) {
        console.log(`  ✗ ${item.name}${item.detail ? `\n      ${item.detail}` : ''}`);
      }
      process.exitCode = 1;
    } else {
      console.log('全部通过 ✓');
      process.exitCode = 0;
    }
  });
