# 详细使用说明

## 1. 准备

### Python 与依赖

- Python 3.9+。启动脚本会在仓库内创建 `.venv` 并安装 `requirements.txt`。
- 依赖只有两个：`edge-tts`（语音合成）、`certifi`（证书）。PPTX 解析用标准库，不需要 `python-pptx`。
- **必须用服务方式打开页面**：`app/web/index.html` 只是前端，上传 PPT、LLM 分析、视频生成都依赖后端 `/api/...` 接口。直接双击 HTML（`file://`）会导致解析失败。请先启动服务，再访问 `http://127.0.0.1:8768`。

### FFmpeg

仓库不附带任何 FFmpeg 二进制，请安装与**本机 CPU 架构匹配**的版本：

1. 已加入 `PATH`：`ffmpeg -version` 能运行即可（Windows x64/ARM64、macOS Intel/Apple Silicon、Linux x86_64/ARM64 均可）。
   - Windows：`winget install Gyan.FFmpeg` 或 `scoop install ffmpeg`
   - macOS：`brew install ffmpeg`
   - Linux：`sudo apt install ffmpeg` 或对应发行版包管理器
2. 放到仓库的 `.local-tools/ffmpeg/bin/`（Windows 为 `ffmpeg.exe`，其他系统为 `ffmpeg`）。该目录被 `.gitignore` 忽略，适合本地放置二进制。
3. 在 `.env` 中设置 `PPTVS_FFMPEG=/absolute/path/to/ffmpeg`。

页面顶部 `FFmpeg` 状态为绿色即表示探测成功。可运行 `python scripts/check_env.py` 查看当前系统、Python、FFmpeg 路径与版本、字幕字体。

### LLM provider 与密钥

复制 `.env.example` 为 `.env`。默认使用智谱：

```env
PPTVS_LLM_PROVIDER=zhipu
ZHIPU_API_KEY=你的密钥
PPTVS_LLM_MODELS=glm-4.7-flash,glm-4.5-flash,glm-4-flash-250414
```

`PPTVS_LLM_MODELS` 可填智谱的任意多个模型，按顺序回退；遇到 429 会退避并切换。Key 同时用于文本分析、脚本生成与 CogView 出图。Windows 用户如果已把 `ZHIPU_API_KEY` 写进用户环境变量，也可以不建 `.env`。

要使用其它 OpenAI 兼容大模型：

```env
PPTVS_LLM_PROVIDER=openai-compatible
PPTVS_LLM_BASE_URL=https://api.example.com/v1
PPTVS_LLM_CHAT_PATH=/chat/completions
PPTVS_LLM_API_KEY=你的密钥
PPTVS_LLM_MODELS=your-model-name
PPTVS_IMAGE_PROVIDER=openai-compatible
PPTVS_IMAGE_BASE_URL=https://api.example.com/v1
PPTVS_IMAGE_PATH=/images/generations
PPTVS_IMAGE_API_KEY=你的出图密钥
```

要预留自己的私有接口，设置 `PPTVS_LLM_PROVIDER=placeholder`（出图同理）。`placeholder` 是代位符：不会发网络请求，只会在 `app/llm.py` 的两个占位类里明确报错，供你填入实现。详见 README 的「LLM provider」章节。

## 2. 启动与停止

Windows 双击 `scripts/start.bat`，或在 PowerShell 中运行；macOS/Linux 执行 `./scripts/start.sh`。启动后浏览器自动打开 `http://127.0.0.1:8768`。

停止：Windows 用 PowerShell 运行 `scripts/stop.ps1`；macOS/Linux 执行 `./scripts/stop.sh`。默认只停止 8768 端口上的进程，可通过 `PPTVS_PORT` 修改。

## 3. 网页操作

页面提供两种使用方式：

- **一键跑完（推荐）**：上传 PPT 后直接点「⚡ 一键跑完」，自动完成「分析 → 逐故事生成视频 → 合成演讲 HTML」，并在生成完毕后**自动打开演讲演示**。默认勾选「生成完毕后自动打开演讲 HTML 演示（新标签页）」，不想要可取消。为避免浏览器拦截异步弹窗，点击时会在用户手势内先开一个占位标签页（显示「演讲演示准备中…」），完成后自动跳转到演示页；建议保持该标签页打开。
- **分步操作**：按下面步骤 1→2→3 逐步进行，可在生成前编辑关键点与故事梗概。

两种方式的工作量相同，一键模式只是把分析、生成、等待、打开演示串成一次点击。

### 步骤 1：上传 PPTX

支持 `.pptx`，最大 40MB。服务端只读取幻灯片 XML 文本，不调用在线文档服务。解析结果会按页列出标题、正文和备注。

旧版二进制 `.ppt` 需要先另存为 `.pptx`。

### 步骤 2：分析与故事编排

点击分析后，LLM 会输出：

- `logic`：整体逻辑主线（背景 → 问题/张力 → 展开 → 落点），用于检查自洽性；
- `key_points`：5–12 个要点，每个标注来源页码；
- `stories`：2–6 个故事，每个包含标题、中文梗概、英文画面关键词和覆盖的要点编号。

这些内容都可以在页面上编辑后再生成。如果智谱接口不可用，页面会显示 `local_fallback` 原因，并用 PPT 页序分组生成兜底故事，仍可继续。

### 步骤 3：生成视频

填写标题，选择比例，点击「生成全部故事视频」。后端按以下顺序执行：

```text
故事 1 脚本（1 次 LLM 调用）
  → 故事 1 视频（1 个子进程：逐句 TTS → 逐句出图 → 字幕 → 合成）
  → 故事 2 脚本
  → 故事 2 视频
  → ... → presentation.html + ZIP
```

同时只处理一个生成任务；所有 LLM 调用共用一把进程内锁，不会并发请求。

### 步骤 4：查看进度

右侧显示当前故事序号、阶段和日志。每个故事有独立工作目录，已生成的句子音频和图片会缓存复用；中断后重新提交可继续利用缓存。

### 步骤 5：演讲

完成后打开 `presentation.html`：

- `←` / `→` / 空格 / `PageUp` / `PageDown` 翻页；
- 点击屏幕左右边缘翻页；
- `F` 全屏；
- 「播完自动翻页」开关默认开启，视频结束后自动进入下一页；
- 页面右上角显示进度，底部圆点可直接跳页。

下载 `presentation_bundle.zip` 后解压到任意目录，保持 HTML 与所有 mp4 同级，双击 HTML 即可离线演讲。

## 4. 生成产物

```text
storage/<task_id>/
├─ story_01.mp4              第一个故事视频
├─ story_02.mp4              ...
├─ story_01/                 该故事的分镜缓存（音频/图片/字幕）
├─ presentation.html         翻页演讲稿
└─ presentation_bundle.zip   HTML + 所有 mp4 的离线包
```

任务元数据与日志在 `app/tasks/<task_id>.json|log`，这些目录均被 `.gitignore` 忽略。

## 5. 常见问题

- **状态灯 Key 不亮**：检查 `.env` 或环境变量 `ZHIPU_API_KEY`，修改后重启服务。
- **分析显示 local_fallback**：接口超时、限流或 Key 无效；故事梗概可直接编辑后继续。
- **出图 429**：CogView 限流会自动退避重试；日志会显示重试次数。
- **字幕字体异常**：字幕字体按平台自动选择（Windows `Microsoft YaHei`、macOS `PingFang SC`、Linux `Noto Sans CJK SC`）。若系统缺少对应中文字体，或在其它架构/发行版上字体名不同，设置 `.env` 中的 `PPTVS_SUBTITLE_FONT=你的字体名` 即可，无需改代码。Linux 可先安装 `fonts-noto-cjk`。
- **视频比例**：CogView 要求尺寸为 16 的倍数，界面三种比例均合规；如需自定义比例，请同步检查 `server.py` 的 `size` 映射与 `scene_engine.py` 的 `aspect_map`。
- **端口冲突**：设置 `PPTVS_PORT` 为其他端口，启动脚本与停止脚本都会读取该环境变量。
