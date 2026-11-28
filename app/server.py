# -*- coding: utf-8 -*-
"""PPT Video Speech — standalone local web service.

Pipeline: PPT upload -> key-point & story analysis -> for each story, ONE LLM
script call followed by ONE scene-engine subprocess, strictly sequential.

All runtime paths come from app/config.py (repo-relative or environment
variables). This project has no dependency on any other application folder.
"""
import base64
import json
import os
import queue
import re
import subprocess
import threading
import time
import urllib.parse
import uuid
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

try:
    from . import config, ppt_parser, story_engine, presentation, llm
except ImportError:  # executed directly as a script
    import config
    import ppt_parser
    import story_engine
    import presentation
    import llm

BASE = config.ROOT
WEB = config.APP_DIR
TASKS_DIR = config.TASKS_DIR
STORAGE = config.STORAGE
UPLOADS = config.UPLOADS
INDEX = config.INDEX
SCENE_ENGINE = config.SCENE_ENGINE
PORT = config.PORT

TASK_QUEUE = queue.Queue()
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)
FILE_RE = re.compile(r"^[A-Za-z0-9._\u4e00-\u9fff -]+$")

import sys
sys.path.insert(0, str(WEB))


# ---------------------------------------------------------------- meta / log

def meta_path(task_id):
    return TASKS_DIR / (task_id + ".json")


def log_path(task_id):
    return TASKS_DIR / (task_id + ".log")


def load_meta(task_id):
    if not UUID_RE.match(task_id or ""):
        return None
    p = meta_path(task_id)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except Exception:
        return None


def save_meta(meta):
    meta["updated_at"] = time.time()
    meta_path(meta["id"]).write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def write_log(task_id, text):
    with log_path(task_id).open("a", encoding="utf-8") as f:
        f.write(time.strftime("[%H:%M:%S] ") + str(text) + "\n")


def tail_log(task_id, lines=30):
    p = log_path(task_id)
    if not p.exists():
        return ""
    try:
        return "\n".join(p.read_text(encoding="utf-8", errors="replace").splitlines()[-lines:])
    except Exception:
        return ""


# ------------------------------------------------------------------ pipeline

def point_text_for(analysis, ids):
    points = (analysis or {}).get("key_points") or []
    lookup = {int(p.get("id", 0)): p.get("text", "") for p in points if isinstance(p, dict)}
    return "\n".join("- %s" % lookup.get(int(i), "") for i in (ids or []) if int(i) in lookup)


def bundle_zip(task_dir, stories, title):
    zpath = task_dir / "presentation_bundle.zip"
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as zf:
        html_file = task_dir / "presentation.html"
        if html_file.exists():
            zf.write(html_file, "presentation.html")
        for s in stories:
            name = s.get("video_file", "")
            f = task_dir / name
            if name and f.exists():
                zf.write(f, name)
        zf.writestr("使用说明.txt",
                    "解压后双击 presentation.html 即可翻页演讲。\n"
                    "请保持所有 mp4 与 html 在同一目录。\n"
                    "标题：%s\n" % title)
    return zpath


def run_task(task_id):
    meta = load_meta(task_id)
    if not meta:
        return
    meta["state"] = "running"
    meta["stage"] = "准备中"
    save_meta(meta)
    write_log(task_id, "任务开始，故事数 %d（脚本与视频严格逐个串行）" % len(meta.get("stories") or []))

    task_dir = STORAGE / task_id
    task_dir.mkdir(parents=True, exist_ok=True)
    stories = meta.get("stories") or []
    analysis = meta.get("analysis") or {}
    aspect = meta.get("aspect", "16:9")
    size = {"16:9": "1440x720", "9:16": "720x1280", "1:1": "1024x1024"}.get(aspect, "1440x720")
    key = config.get_key()
    env = os.environ.copy()
    if key:
        env["ZHIPU_API_KEY"] = key

    try:
        for i, story in enumerate(stories, 1):
            # Step 1: one LLM call for this story's script/terms.
            meta["story_index"] = i
            meta["stage"] = "故事 %d/%d：生成口播脚本" % (i, len(stories))
            save_meta(meta)
            write_log(task_id, "故事 %d/%d [%s] 开始生成脚本（等待 LLM 锁）" % (
                i, len(stories), story.get("title", "")))
            script_data = story_engine.write_story_script(
                story, analysis, point_text_for(analysis, story.get("point_ids"))
            )
            story.update(script_data)
            save_meta(meta)
            write_log(task_id, "故事 %d/%d 脚本完成：%d 句（%s）" % (
                i, len(stories), script_data["sentences"], script_data["model"]))

            # Step 2: one scene-engine subprocess for this story's video.
            meta["stage"] = "故事 %d/%d：生成视频" % (i, len(stories))
            save_meta(meta)
            write_log(task_id, "故事 %d/%d 视频引擎启动（逐句配音/出图，串行）" % (i, len(stories)))
            out = task_dir / ("story_%02d.mp4" % i)
            cmd = [
                str(config.PYTHON), str(SCENE_ENGINE),
                "--task-id", task_id,
                "--story-index", str(i),
                "--script", story["script"],
                "--terms", story.get("terms", ""),
                "--aspect", aspect,
                "--size", size,
                "--out", str(out),
                "--ffmpeg", str(config.ffmpeg_path()),
            ]
            with log_path(task_id).open("a", encoding="utf-8") as f:
                f.write("----- scene engine story %d -----\n" % i)
                f.flush()
                proc = subprocess.Popen(
                    cmd, stdout=f, stderr=subprocess.STDOUT, env=env, cwd=str(BASE)
                )
                rc = proc.wait()
            if rc != 0 or not out.exists():
                raise RuntimeError("故事 %d 视频生成失败，退出码 %d" % (i, rc))
            story["video_file"] = out.name
            save_meta(meta)
            write_log(task_id, "故事 %d/%d 视频完成：%s" % (i, len(stories), out.name))

        # Step 3: all videos ready -> one flip-book presentation HTML.
        meta["stage"] = "合成演讲 HTML"
        save_meta(meta)
        write_log(task_id, "所有故事视频完成，开始合成 presentation.html")
        html_file = presentation.build_presentation(meta, stories, task_dir)
        bundle_zip(task_dir, stories, meta.get("title", "PPT 视频演讲"))
        meta["presentation"] = html_file.name
        meta["state"] = "done"
        meta["stage"] = "已完成：%d 个故事视频" % len(stories)
        meta["story_index"] = len(stories)
        save_meta(meta)
        write_log(task_id, "任务完成：presentation.html + %d 个 mp4" % len(stories))
    except Exception as e:
        meta["state"] = "failed"
        meta["error"] = "%s: %s" % (type(e).__name__, str(e)[:300])
        meta["stage"] = "失败：" + meta["error"][:90]
        save_meta(meta)
        write_log(task_id, "任务失败：" + meta["error"])


def worker():
    while True:
        task_id = TASK_QUEUE.get()
        try:
            run_task(task_id)
        except Exception as e:
            m = load_meta(task_id)
            if m:
                m["state"] = "failed"
                m["error"] = "worker: " + str(e)[:200]
                save_meta(m)
        finally:
            TASK_QUEUE.task_done()


# ------------------------------------------------------------------- handler

class Handler(BaseHTTPRequestHandler):
    server_version = "PPTVideoSpeech/1.0"

    def log_message(self, fmt, *args):
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        n = int(self.headers.get("Content-Length", "0"))
        return json.loads(self.rfile.read(n).decode("utf-8")) if n else {}

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        try:
            if u.path in ("/", "/index.html"):
                self._serve_bytes(INDEX.read_bytes(), "text/html; charset=utf-8")
            elif u.path == "/api/health":
                self._json({
                    "ok": True,
                    "edition": config.EDITION,
                    "repo_root": str(BASE),
                    "port": PORT,
                    "key_present": llm.credentials_ready(),
                    "provider": llm.get_llm_provider().name,
                    "python": config.PYTHON.exists(),
                    "ffmpeg": config.ffmpeg_available(),
                    "scene": SCENE_ENGINE.exists(),
                    "queued": TASK_QUEUE.qsize(),
                    "sequential": True,
                })
            elif u.path == "/api/tasks":
                items = []
                for p in sorted(TASKS_DIR.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True):
                    m = load_meta(p.stem)
                    if not m:
                        continue
                    items.append({
                        "id": m["id"], "title": m.get("title", ""),
                        "state": m.get("state"), "stage": m.get("stage", ""),
                        "slide_count": m.get("slide_count", 0),
                        "stories": len(m.get("stories") or []),
                        "story_index": m.get("story_index", 0),
                        "aspect": m.get("aspect", "16:9"),
                        "presentation": m.get("presentation", ""),
                        "created_at": m.get("created_at", 0),
                    })
                self._json({"tasks": items})
            elif u.path == "/api/status":
                task_id = q.get("id", [""])[0]
                m = load_meta(task_id)
                if not m:
                    self._json({"error": "任务不存在"}, 404)
                    return
                videos = []
                td = STORAGE / task_id
                for s in (m.get("stories") or []):
                    name = s.get("video_file", "")
                    f = td / name
                    if name and f.exists():
                        videos.append({"name": name, "size": f.stat().st_size,
                                       "title": s.get("title", "")})
                self._json({
                    "id": task_id, "state": m.get("state"), "stage": m.get("stage", ""),
                    "story_index": m.get("story_index", 0),
                    "story_total": len(m.get("stories") or []),
                    "queued": TASK_QUEUE.qsize(),
                    "log": tail_log(task_id),
                    "videos": videos,
                    "presentation": m.get("presentation", "") if m.get("state") == "done" else "",
                    "error": m.get("error", ""),
                })
            elif u.path.startswith("/files/"):
                parts = u.path[len("/files/"):].split("/")
                if len(parts) != 2 or not UUID_RE.match(parts[0]):
                    self.send_error(400, "bad path")
                    return
                name = urllib.parse.unquote(parts[1])
                if not FILE_RE.match(name) or name in (".", ".."):
                    self.send_error(400, "bad filename")
                    return
                path = STORAGE / parts[0] / name
                if not path.is_file():
                    self.send_error(404, "not found")
                    return
                ctype = ("text/html; charset=utf-8" if name.endswith(".html")
                         else "video/mp4" if name.endswith(".mp4")
                         else "application/octet-stream")
                self._serve_file(path, ctype)
            elif u.path == "/api/download":
                self._serve_download(q)
            else:
                self._json({"error": "not found"}, 404)
        except BrokenPipeError:
            pass
        except Exception as e:
            try:
                self._json({"error": "%s: %s" % (type(e).__name__, str(e)[:250])}, 500)
            except Exception:
                pass

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        try:
            body = self._read_json()
            if u.path == "/api/ppt/parse":
                name = str(body.get("name", ""))
                data = str(body.get("data", ""))
                if not name.lower().endswith(".pptx") or not data:
                    self._json({"error": "请上传 .pptx 文件"}, 400)
                    return
                try:
                    raw = base64.b64decode(data.split(",", 1)[-1])
                except Exception:
                    self._json({"error": "文件数据无法解码"}, 400)
                    return
                if len(raw) > 40 * 1024 * 1024:
                    self._json({"error": "文件超过 40MB"}, 400)
                    return
                upload_id = str(uuid.uuid4())
                path = UPLOADS / (upload_id + ".pptx")
                path.write_bytes(raw)
                try:
                    slides = ppt_parser.parse_pptx(path)
                except Exception as e:
                    path.unlink(missing_ok=True)
                    self._json({"error": "PPT 解析失败：%s" % str(e)[:200]}, 400)
                    return
                (UPLOADS / (upload_id + ".json")).write_text(
                    json.dumps({"id": upload_id, "name": name, "slides": slides},
                               ensure_ascii=False, indent=2), encoding="utf-8")
                self._json({"upload_id": upload_id, "name": name, "slides": slides})
            elif u.path == "/api/analyze":
                slides = body.get("slides")
                if not slides:
                    upload_id = str(body.get("upload_id", ""))
                    p = UPLOADS / (upload_id + ".json")
                    slides = json.loads(p.read_text(encoding="utf-8"))["slides"] if p.exists() else []
                if not isinstance(slides, list) or not slides:
                    self._json({"error": "没有可分析的幻灯片，请先上传 PPT"}, 400)
                    return
                result = story_engine.analyze_slides(slides, str(body.get("focus", "")))
                self._json(result)
            elif u.path == "/api/generate":
                stories = body.get("stories")
                analysis = body.get("analysis") or {}
                if not isinstance(stories, list) or not stories:
                    self._json({"error": "没有可生成的故事"}, 400)
                    return
                clean = []
                for s in stories:
                    if not isinstance(s, dict) or not str(s.get("synopsis", "")).strip():
                        continue
                    clean.append({
                        "title": str(s.get("title", "故事"))[:80],
                        "synopsis": str(s.get("synopsis", ""))[:1000],
                        "keywords": [str(k).strip() for k in (s.get("keywords") or []) if str(k).strip()][:8],
                        "point_ids": [int(i) for i in (s.get("point_ids") or []) if str(i).isdigit()],
                    })
                if not clean:
                    self._json({"error": "故事梗概为空"}, 400)
                    return
                task_id = str(uuid.uuid4())
                meta = {
                    "id": task_id,
                    "title": str(body.get("title", "PPT 视频演讲")).strip()[:80] or "PPT 视频演讲",
                    "aspect": body.get("aspect", "16:9") if body.get("aspect") in ("16:9", "9:16", "1:1") else "16:9",
                    "slide_count": int(body.get("slide_count") or 0),
                    "analysis": analysis,
                    "stories": clean,
                    "state": "queued",
                    "stage": "排队中",
                    "story_index": 0,
                    "created_at": time.time(),
                }
                save_meta(meta)
                write_log(task_id, "任务已提交；排队位置 %d" % (TASK_QUEUE.qsize() + 1))
                TASK_QUEUE.put(task_id)
                self._json({"task_id": task_id, "queued": TASK_QUEUE.qsize()})
            else:
                self._json({"error": "not found"}, 404)
        except Exception as e:
            self._json({"error": "%s: %s" % (type(e).__name__, str(e)[:300])}, 500)

    def _serve_bytes(self, data, ctype, code=200):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _serve_file(self, path, ctype):
        size = path.stat().st_size
        start, end = 0, size - 1
        m = re.match(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        if m:
            start = int(m.group(1))
            if m.group(2):
                end = min(int(m.group(2)), size - 1)
            if start >= size or start > end:
                self.send_response(416)
                self.send_header("Content-Range", "bytes */%d" % size)
                self.end_headers()
                return
        self.send_response(206 if m else 200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if m:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        self.end_headers()
        with path.open("rb") as f:
            f.seek(start)
            left = end - start + 1
            while left > 0:
                chunk = f.read(min(65536, left))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)

    def _serve_download(self, q):
        task_id = q.get("id", [""])[0]
        m = load_meta(task_id)
        if not m:
            self.send_error(404, "task not found")
            return
        td = STORAGE / task_id
        if q.get("kind", ["zip"])[0] == "zip":
            zpath = td / "presentation_bundle.zip"
            if not zpath.exists():
                zpath = bundle_zip(td, m.get("stories") or [], m.get("title", ""))
            path, name = zpath, (m.get("title", "presentation") + "_演讲包.zip")
        else:
            name = q.get("name", [""])[0]
            if not FILE_RE.match(name):
                self.send_error(400, "bad name")
                return
            path = td / name
            if not path.is_file():
                self.send_error(404, "file not found")
                return
        ctype = "application/zip" if path.suffix == ".zip" else "video/mp4"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(path.stat().st_size))
        ascii_name = re.sub(r"[^\x20-\x7e]", "_", name).replace('"', "_")
        self.send_header("Content-Disposition",
                         "attachment; filename=\"%s\"; filename*=UTF-8''%s"
                         % (ascii_name, urllib.parse.quote(name)))
        self.end_headers()
        with path.open("rb") as f:
            while True:
                chunk = f.read(65536)
                if not chunk:
                    break
                self.wfile.write(chunk)


def main():
    for p in TASKS_DIR.glob("*.json"):
        m = load_meta(p.stem)
        if m and m.get("state") in ("queued", "running"):
            m["state"] = "interrupted"
            m["stage"] = "已中断（服务重启）"
            save_meta(m)
    threading.Thread(target=worker, daemon=True).start()
    srv = ThreadingHTTPServer((config.HOST, PORT), Handler)
    srv.daemon_threads = True
    print("PPT Video Speech running at http://%s:%d" % (config.HOST, PORT), flush=True)
    try:
        webbrowser.open("http://127.0.0.1:%d" % PORT)
    except Exception:
        pass
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("stopped", flush=True)
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
