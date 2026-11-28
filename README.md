# PPT Video Speech

把一份 PPTX 自动变成一场可翻页的「视频演讲」：解析幻灯片 → 抽取逻辑自洽的 key points → 编排成相互衔接的故事 → 逐故事生成口播脚本与视频 → 合成为一个支持翻页过渡的 `presentation.html`。

这是一个**完全独立**的仓库：不依赖任何其他本地项目目录，所有路径都相对于本仓库或来自环境变量。

## 跨平台与硬件架构

仓库**不提交任何操作系统或 CPU 架构相关的二进制文件**（FFmpeg、Python 都由使用者自行提供）。代码只用 Python 标准库路径处理和环境变量，因此：

| 平台 | 说明 |
| --- | --- |
| Windows x64 / ARM64 | 安装匹配架构的 Python，把 `ffmpeg.exe` 加入 PATH 或设置 `PPTVS_FFMPEG` |
| macOS Intel / Apple Silicon | 用 `python3` + `brew install ffmpeg`，或把 ffmpeg 放到 `.local-tools/ffmpeg/bin/ffmpeg` |
| Linux x86_64 / ARM64 | 用系统包管理器安装 `ffmpeg`，同样支持 `.local-tools/ffmpeg/bin/ffmpeg` |

仓库内 `.local-tools/` 与 `tools/ffmpeg/` 都被 `.gitignore` 忽略，仅作为**本机可选**的 FFmpeg 放置位置；换机器、换 CPU 时只需换掉本地 FFmpeg，代码与仓库内容无需改变。

中文字幕字体按平台自动选择（Windows `Microsoft YaHei`、macOS `PingFang SC`、Linux `Noto Sans CJK SC`），可用 `PPTVS_SUBTITLE_FONT` 覆盖。生成的 HTML 字体栈也包含这些跨平台字体。

可以用下面的命令检查本机环境（不联网、不需要密钥）：

```bash
python scripts/check_env.py
```

## 功能

- **PPTX 解析**：直接读取 OOXML（标准库），提取每页标题、正文和演讲备注；无需 `python-pptx`，文件不上传云端。
- **关键点与故事逻辑**：通过可插拔 LLM provider 抽取 5–12 个 key points 并标注来源页码，按「背景 → 问题/张力 → 展开 → 落点」检查整体逻辑，编排 2–6 个连贯故事。默认使用智谱的多个模型；也可切换为其它 OpenAI 兼容大模型，或保留 placeholder 占位实现。结果可在网页上直接修改；LLM 不可用时用本地分组兜底并明确提示。
- **逐故事视频生成**：每个故事先生成口播脚本和逐句英文画面词，再逐句 TTS、CogView 出图、烧录字幕、合成 mp4。
- **翻页演讲 HTML**：封面 + 故事页 + 结束页，支持 ← → / 空格、按钮、点击边缘翻页、F 全屏、播完自动翻页；可下载整包 ZIP（HTML + 全部 mp4）。
- **一键跑完 + 自动演示**：上传 PPT 后点「⚡ 一键跑完」，自动完成关键点分析 → 逐故事视频生成 → 合成演讲 HTML；生成完毕后在新标签页**自动打开翻页演讲演示**（可取消勾选）。为避免浏览器拦截异步弹窗，点击时会在用户手势内先开一个占位标签页，完成后自动跳转到演示页。
- **严格串行**：全局只有一个任务 worker，所有 LLM 调用共用进程内锁；「故事 i 脚本 → 故事 i 视频 → 故事 i+1」逐个执行，不并行打接口。

## 目录结构

```text
ppt-video-speech/
├─ README.md                 本文件
├─ LICENSE                   MIT License
├─ requirements.txt          Python 依赖
├─ pyproject.toml            可 pip install -e . 安装
├─ .env.example              配置模板（复制为 .env）
├─ .gitignore                忽略密钥、venv、生成产物与本地 FFmpeg
├─ app/
│  ├─ config.py              路径/端口/密钥/FFmpeg 解析
│  ├─ llm.py                 可插拔 LLM / 出图 provider（智谱 / 其它模型 / 占位）
│  ├─ server.py              本地 Web 服务与串行任务队列
│  ├─ ppt_parser.py          PPTX → 幻灯片文本（标准库）
│  ├─ story_engine.py        LLM 分析、故事编排、口播脚本
│  ├─ scene_engine.py        单故事：TTS/出图/字幕/合成
│  ├─ presentation.py        翻页演讲 HTML 生成
│  ├─ web/index.html         单页操作界面
│  └─ tasks/                 任务元数据与日志（运行时生成）
├─ scripts/
│  ├─ start.bat / start.sh   启动
│  └─ stop.ps1 / stop.sh     按端口停止
├─ examples/
│  └─ sample_presentation.pptx  可直接试用的示例 PPT
├─ docs/usage.md             详细使用说明
├─ tests/test_smoke.py       离线冒烟测试
├─ storage/                  上传文件与生成视频（运行时生成）
└─ .local-tools/             本地放入 FFmpeg 的位置（不提交）
```

## 快速开始

### 前置条件

1. Python 3.9+（含 `venv` 与 `pip`）。
2. FFmpeg（请使用与**你本机 CPU 架构匹配**的版本）：
   - Windows：`winget install Gyan.FFmpeg` 或 `scoop install ffmpeg`，并确保 `ffmpeg.exe` 在 PATH 中；
   - macOS：`brew install ffmpeg`；
   - Linux：`sudo apt install ffmpeg` / `sudo dnf install ffmpeg` 等；
   - 或手动放到 `.local-tools/ffmpeg/bin/ffmpeg.exe`（Windows）/ `.local-tools/ffmpeg/bin/ffmpeg`（macOS/Linux），或设置 `PPTVS_FFMPEG` 指向可执行文件。
3. 一个可用的 LLM provider：默认使用智谱，也可配置其它 OpenAI 兼容服务。

### 配置

```bash
cp .env.example .env
# 编辑 .env，填写 ZHIPU_API_KEY=你的密钥（默认 provider）
```

`.env` 被 `.gitignore` 忽略，不会被提交。也可直接设置系统环境变量。
详细 provider 配置见下方「LLM provider」章节。

### 启动

Windows：

```bat
scripts\start.bat
```

macOS / Linux：

```bash
chmod +x scripts/start.sh
./scripts/start.sh
```

或者手动：

```bash
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt   # Windows: .venv\Scripts\python.exe
.venv/bin/python -m app.server                        # Windows: .venv\Scripts\python.exe
```

浏览器打开 `http://127.0.0.1:8768`。页面顶部状态灯全绿即表示 Key / Python / FFmpeg / 分镜引擎就绪。

> **注意：不能直接用浏览器双击打开 `app/web/index.html`。** 它是前后端分离的前端页面，PPT 解析、LLM 分析和视频生成都要通过 `/api/...` 调用本地 Python 服务。用 `file://` 直接打开时这些请求会失败（表现为「上传 PPT 后解析失败 / Failed to fetch」）。必须先按上面步骤启动服务，再通过 `http://` 地址访问。页面在 `file://` 下会显示醒目提示并禁用按钮。

停止服务：`scripts/stop.ps1`（PowerShell）或 `scripts/stop.sh`；默认只停 8768 端口。

## 使用流程

**方式 A — 一键跑完（推荐）**

1. 上传 `.pptx`（拖拽或点击选择，最大 40MB），可填写演讲目标/风格、标题与画面比例。
2. 点「⚡ 一键跑完」；如需生成后自动演示，保持「生成完毕后自动打开演讲 HTML 演示」勾选。
3. 系统自动完成分析 → 逐故事生成视频 → 合成 HTML，全程严格串行。右侧实时显示进度。
4. 完成后演讲页在**新标签页自动打开**并开始演示；也可手动点「打开演讲 HTML」或下载 ZIP。

**方式 B — 分步操作**

1. 上传 `.pptx`。
2. 在「关键点与故事逻辑」里检查整体逻辑、key points 和故事梗概，可直接编辑；填写演讲目标/风格。
3. 填写演讲标题、选择画面比例（16:9 / 9:16 / 1:1），点击「生成全部故事视频」。
4. 右侧查看当前故事、日志与已完成的单故事视频。生成顺序严格逐个执行。
5. 完成后打开 `presentation.html`，或下载 `presentation_bundle.zip` 离线演讲；点「打开演讲 HTML」演示。

详细说明见 [docs/usage.md](docs/usage.md)。

## LLM provider（智谱 / 其它模型 / 占位实现）

LLM 与出图调用集中在 `app/llm.py`。所有调用共用一把进程内锁，配合单 worker 任务队列，**始终是 1 by 1 串行调用**。

### 1. 智谱（默认）

```env
PPTVS_LLM_PROVIDER=zhipu
ZHIPU_API_KEY=你的智谱密钥
PPTVS_LLM_MODELS=glm-4.7-flash,glm-4.5-flash,glm-4-flash-250414
```

- 可以使用智谱的**各个模型**：`PPTVS_LLM_MODELS` 用逗号分隔，按顺序尝试；遇到 429 会退避并切换到下一个模型。
- `ZHIPU_API_KEY` 同时用于 LLM 分析与 CogView 出图。
- Windows 也支持从 `HKCU\Environment` 的 `ZHIPU_API_KEY` 读取。

### 2. 其它 OpenAI 兼容大模型

```env
PPTVS_LLM_PROVIDER=openai-compatible
PPTVS_LLM_BASE_URL=https://api.example.com/v1
PPTVS_LLM_CHAT_PATH=/chat/completions
PPTVS_LLM_API_KEY=你的其它模型密钥
PPTVS_LLM_MODELS=your-model-name

# 出图服务（默认跟随 LLM provider；若不同则单独设置）
PPTVS_IMAGE_PROVIDER=openai-compatible
PPTVS_IMAGE_BASE_URL=https://api.example.com/v1
PPTVS_IMAGE_PATH=/images/generations
PPTVS_IMAGE_API_KEY=你的出图密钥
PPTVS_IMAGE_MODEL=your-image-model
```

适用于 DeepSeek、Moonshot、Qwen、本地 Ollama 等任何 OpenAI 风格接口。只需改 `.env`，**不需要改代码**。若本地服务不需要密钥，设置 `PPTVS_LLM_SEND_KEY=0` / `PPTVS_IMAGE_SEND_KEY=0`。

### 3. 占位实现（placeholder）

```env
PPTVS_LLM_PROVIDER=placeholder
PPTVS_IMAGE_PROVIDER=placeholder
```

这是**代位符/占位实现**：`PlaceholderLLMProvider.chat()` 与 `PlaceholderImageProvider.generate()` 明确抛出“未配置”错误，不会发起网络请求，也不会假装成功。它用于：

- 预留你自己的私有模型接口：在这两个类里填入实现即可；
- 在未配置任何模型时避免误调用，网页会显示 `local_fallback`，故事仍可手动编辑后继续生成（出图阶段会提示 provider 未配置）。

任何其它未知的 `PPTVS_LLM_PROVIDER` 值也会安全回退到 placeholder。

## 配置参考

| 环境变量 | 默认值 | 说明 |
| --- | --- | --- |
| `PPTVS_LLM_PROVIDER` | `zhipu` | `zhipu` / `openai-compatible` / `placeholder` |
| `ZHIPU_API_KEY` | 无 | 智谱 API Key；Windows 也支持从 `HKCU\Environment` 读取 |
| `PPTVS_LLM_MODELS` | 智谱三款模型 | 逗号分隔，按顺序尝试与回退 |
| `PPTVS_LLM_BASE_URL` | 无 | 其它模型的 API base URL |
| `PPTVS_LLM_CHAT_PATH` | `/chat/completions` | 其它模型的 chat 路径 |
| `PPTVS_LLM_API_KEY` | 无 | 其它模型的密钥 |
| `PPTVS_LLM_SEND_KEY` | `1` | 设为 `0` 时不发送 Authorization 头 |
| `PPTVS_IMAGE_PROVIDER` | 跟随 LLM | `zhipu` / `openai-compatible` / `placeholder` |
| `PPTVS_IMAGE_ENDPOINT` | 智谱 CogView | 覆盖智谱出图端点 |
| `PPTVS_IMAGE_MODEL` | `cogview-3-flash` | 出图模型 |
| `PPTVS_IMAGE_BASE_URL` | 无 | 其它出图服务的 base URL |
| `PPTVS_IMAGE_PATH` | `/images/generations` | 其它出图服务路径 |
| `PPTVS_IMAGE_API_KEY` | 无 | 其它出图服务密钥 |
| `PPTVS_HOST` | `127.0.0.1` | 监听地址 |
| `PPTVS_PORT` | `8768` | 服务端口 |
| `PPTVS_VOICE` | `zh-CN-XiaoxiaoNeural` | Edge TTS 中文音色 |
| `PPTVS_SUBTITLE_FONT` | 按平台自动选择 | 字幕字体名；Linux 需已安装对应中文字体 |
| `PPTVS_FFMPEG` | 自动探测 | FFmpeg 可执行文件或所在目录 |

## API（本地）

- `GET /api/health`：依赖状态
- `POST /api/ppt/parse`：`{name, data}`，data 为 base64 的 pptx
- `POST /api/analyze`：`{upload_id}` 或 `{slides, focus}`
- `POST /api/generate`：`{title, aspect, analysis, stories, slide_count}`
- `GET /api/status?id=<task_id>`：进度与日志
- `GET /api/tasks`：任务列表
- `GET /files/<task_id>/<filename>`：视频与演讲稿（支持 Range）
- `GET /api/download?id=<task_id>&kind=zip`：整包下载

## 测试

```bash
.venv/bin/python -m unittest discover -s tests -v
```

冒烟测试不调用网络，只验证 PPTX 解析、故事兜底、HTML 构建与配置解析。

## GitHub Actions（推送后自动检查）

仓库自带 `.github/workflows/ci.yml`。首次 `git push` 之后，GitHub 会在 **Ubuntu x64 / macOS Apple Silicon / Windows x64** 三种 runner 上自动运行：

- 安装 `requirements.txt` 依赖
- 运行 `scripts/check_env.py`，打印各平台探测到的 Python / FFmpeg / 字幕字体 / LLM provider（不要求预装 FFmpeg）
- 运行离线冒烟测试：PPTX 解析、故事兜底、HTML 构建、provider 占位行为
- 另外检查 tracked 文件中没有平台二进制（`.exe/.dll/.so/.dylib`）或疑似密钥

该 workflow **不需要任何 API Key 或 Secret**，也不会调用智谱 / CogView / Edge TTS 等网络服务。

> 注意：GitHub Actions 不能用来创建承载它自己的仓库 —— 没有仓库就没有 workflow 的载体。首次建仓 + 首次 push 仍需通过 GitHub 网页或带权限的 API 完成；workflow 只在代码进入仓库后生效。
>
> 如果以后想让 Actions 自动执行“上传 PPT → 生成演讲视频 → 发布 GitHub Pages”，可在仓库 Settings → Secrets 中配置 `ZHIPU_API_KEY`，再增加一个 `workflow_dispatch` 工作流。这属于可选增强，当前 CI 不涉及。

## 推送到 GitHub

```bash
git init -b standalone
git add .
git commit -m "Initial standalone release of PPT Video Speech"
git remote add origin https://github.com/<你的用户名>/<仓库名>.git
git push -u origin standalone
```

如果想用 `main` 作为默认分支，把上面两处的 `standalone` 改成 `main` 即可。

## 许可证

MIT，见 [LICENSE](LICENSE)。
