# 本地开发与验收记录（实测）

> 本文件记录 SecretGator 在本机（Windows 11，`10.0.26300`）上的实测命令与结果，
> 以及两个**必须知道的环境坑**。所有数字都来自实际执行，不是估算。

## 1. 环境

| 项目 | 版本 |
|---|---|
| 操作系统 | Windows 11 x64（10.0.26300） |
| Python | 3.13.1（`backend/.venv`） |
| Node.js | v24.16.0 |
| npm | 11.13.0 |
| Electron | 33.4.11 |
| electron-builder | 25.1.8 |
| PyInstaller | 6.22.3 |
| 项目路径 | `E:\github.dsh\逃课通\SecretGator` |

## 2. 后端核心

```powershell
cd E:\github.dsh\逃课通\SecretGator\backend
.\.venv\Scripts\python.exe -m pytest tests -q
```

```
76 passed in 6.17s
```

覆盖：强格式命中（API Key / JWT / PEM / IP / 邮箱 / 手机号 / 身份证 / 银行卡 / 连接串 / MAC / 内网域名）、
软隐私（人名 / 机构 / 地址 / 英文全大写姓氏 / 微信号）、一致性编号、幂等、误杀护栏、
UTF-16 span 对齐、200k 上限、性能护栏、简历样例回归。

单次脱敏实测（7,036 字符的真实简历结构文本，软隐私开启）：**64 处替换，10 ms**（覆盖姓名/电话/邮箱/微信/QQ/出生日期/年龄/学号/证书编号/学校/院系/专业/籍贯）。

```powershell
cd E:\github.dsh\逃课通\SecretGator
npm run smoke
```

```
—— 结果：13/13 项通过 ——
✓ 握手 → ✓ health → ✓ redact（占位符齐全、原文消失）→ ✓ 无 token 401 → ✓ analyze 兜底 400
✓ 杀进程树后后端退出，无残留
```

## 3. 前端构建

```powershell
npm --prefix frontend install
npm --prefix frontend run build
```

```
✓ 1603 modules transformed
dist/index.html                   0.94 kB
dist/assets/index-*.css          30.44 kB
dist/assets/index-*.js          227.75 kB
✓ built in 2.28s
```

## 4. 后端单文件（PyInstaller）

```powershell
npm run build:backend
```

```
[secretgator] 后端构建完成：backend/dist/secretgator-backend.exe（21.0 MB）
```

产物在 `C:\`、`F:\` 等普通路径下可直接运行：握手约 **1.0 s**，`/api/health` 正常，
`/api/redact` 正常；`console=False` 下由 `scripts/pyi_runtime_stdio.py` 运行时钩子恢复 stdout，
握手行可被 Electron 正确解析。

## 5. 安装包（electron-builder）

```powershell
npm run dist:win        # 或 node node_modules\electron-builder\cli.js --win
```

产物（`dist_electron/`）：

| 文件 | 体积 |
|---|---|
| `SecretGator Setup 0.1.0.exe`（NSIS 安装包） | 98.7 MB |
| `SecretGator-0.1.0-portable.exe`（免安装） | 98.5 MB |
| `backend/dist/secretgator-backend.exe` | 21.0 MB |

静默安装与验收（安装路径为纯英文，见 §7）：

```powershell
SecretGator Setup 0.1.0.exe /S
& "$env:LOCALAPPDATA\Programs\SecretGator\SecretGator.exe"
```

实测时间线（`%APPDATA%\SecretGator\backend.log` + 窗口可见时间）：

| 指标 | 实测 |
|---|---|
| 双击 → 后端握手完成 | ≈ 1.0 s |
| 双击 → 界面加载完成（`app.asar\frontend\dist\index.html`） | ≈ 1.2 s |
| 双击 → 窗口可见 | ≈ 2.3 s |
| 关闭窗口 → 后端进程树退出 | 立即，无残留（已修复，见 §6） |

端到端验收（真实简历 7,036 字符，软隐私开启）：**64 处替换，10 ms**，
姓名/微信/手机/邮箱/学校/籍贯全部替换为占位符，映射表 13 条。

## 6. 已修复缺陷：关闭窗口后后端残留

**现象**：关闭窗口后 Electron 退出，但 `secretgator-backend.exe` 仍在 LISTENING。

**原因**：`killBackend()` 用 `spawn('taskkill', ...)` 且 `unref()` 不等待；
Electron 主进程立即退出时，taskkill 子进程可能被 job object 连带杀掉，来不及清理后端。

**修复**（`electron/main.js`）：Windows 分支改用 `spawnSync('taskkill', ['/PID', pid, '/T', '/F'], { timeout: 5000 })`，
同步等 taskkill 完成后再退出；失败回退 `child.kill('SIGKILL')`。

**复测**：关闭窗口 5 秒后 `Get-Process secretgator-backend` 为空，端口不监听，
`backend.log` 末行为 `结束本地引擎进程树 pid=…`。

## 7. 两个环境坑（重要）

### 7.1 `ELECTRON_RUN_AS_NODE=1`

本机 DSH 宿主进程设置了这个环境变量，会让 `electron.exe` 退化成纯 Node，
`require('electron')` 返回路径字符串 → 主进程 `app.setPath` 直接抛 `TypeError`。

- `scripts/dev.mjs` 启动 Electron 前会剔除该变量；
- `electron/main.js` 顶部检测到该变量时给出中文错误提示；
- 手动跑 Electron 时请先 `Remove-Item Env:ELECTRON_RUN_AS_NODE`。

### 7.2 `E:\github.dsh` 目录下的可执行文件无法运行

在本机实测：**任何从 `E:\github.dsh` 目录树启动的 exe（Electron、PyInstaller 产物、NSIS 安装器）
都会瞬间退出**（无 stderr，部分场景 0x80000003）。同一文件复制到 `C:\`、`F:\`、
`E:\` 根目录却能正常运行。这不是代码问题，而是该目录所在位置的安全策略限制。

因此：

- **代码**放在工作区 `E:\github.dsh\逃课通\SecretGator`（可正常编辑、跑 pytest、前端构建）；
- **构建与运行**放到工作区之外（本次用 `F:\drbuild` 暂存目录完成 electron-builder 打包），
  或直接使用安装包（安装到 `%LOCALAPPDATA%\Programs\SecretGator`，纯英文路径，正常）；
- 若在 workspace 内直接 `npm start` / `npm run dev`，Electron 会启动失败，属环境限制。

## 8. 安装/运行注意事项

1. **SmartScreen**：安装包未做代码签名，首次运行会提示"无法识别的应用"。
   点「更多信息」→「仍要运行」即可；这不是文件损坏。
2. **Could not create temporary directory**：NSIS 安装器的临时目录冲突，
   通常是**同时跑了两份安装器**（或前一次安装未退出）。结束多余的
   `SecretGator Setup *.exe` / `Un_A*.exe` 进程后重试即可，本次已复现并验证。
3. 安装后从开始菜单或 `%LOCALAPPDATA%\Programs\SecretGator\SecretGator.exe` 启动；
   **不要**从 `E:\github.dsh\...` 里直接双击 `win-unpacked\SecretGator.exe`（见 §7.2）。
4. 卸载：设置 → 应用，或 `%LOCALAPPDATA%\Programs\SecretGator\Uninstall SecretGator.exe`。

## 9. 安全验证

```powershell
# 无 token 调接口 → 401
curl.exe -s -o NUL -w "%{http_code}" -X POST http://127.0.0.1:8765/api/redact -H "Content-Type: application/json" -d "{\"text\":\"10.0.0.1\"}"

# analyze 兜底：文本里还带着未脱敏密钥 → 400
curl.exe -s -X POST http://127.0.0.1:8765/api/analyze -H "Content-Type: application/json" -H "X-DR-Token: dev-local-token" -d "{\"redacted_text\":\"key sk-proj-aaaaaaaaaaaaaaaaaaaaaaaaaaaa\"}"
```

`config.json` 中 `api_key_enc` 为 `dpapi:` 前缀密文，`GET /api/config` 只返回 `key_hint`；
`backend.log` 内的 token 会被打码，`access_log=False` 不记录请求行。
