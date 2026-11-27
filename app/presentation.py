# -*- coding: utf-8 -*-
"""Build a self-contained presentation HTML from generated story videos.

Output: <task_dir>/presentation.html plus story_01.mp4 ... in the same folder.
It can be opened directly from disk or served through /files/<task_id>/...
Videos are referenced by relative filename, so the whole folder is portable.
"""
import html
from pathlib import Path


def esc(value):
    return html.escape(str(value or ""), quote=True)


def build_presentation(meta, stories, task_dir):
    """Write presentation.html into task_dir and return its path."""
    task_dir = Path(task_dir)
    title = meta.get("title") or "PPT 视频演讲"
    logic = meta.get("analysis", {}).get("logic", "") if isinstance(meta.get("analysis"), dict) else ""
    key_points = []
    if isinstance(meta.get("analysis"), dict):
        key_points = meta["analysis"].get("key_points") or []

    cover_points = "".join(
        "<li><span class='num'>%02d</span>%s</li>" % (i + 1, esc(p.get("text", "")))
        for i, p in enumerate(key_points[:12])
    )
    pages = []
    for i, s in enumerate(stories, 1):
        keywords = "".join(
            "<span class='kw'>%s</span>" % esc(k) for k in (s.get("keywords") or [])[:8]
        )
        pages.append("""
<section class="page story" data-index="{idx}" data-video="{video}">
  <div class="sheet">
    <div class="stage">
      <div class="stage-head"><span class="chapter">STORY {idx:02d} / {total:02d}</span>
        <span class="tag">{video}</span></div>
      <video class="clip" src="{video}" controls playsinline preload="metadata"></video>
      <p class="hint-video">点击播放本故事；播完可自动翻到下一页（右上角开关）</p>
    </div>
    <aside class="notes">
      <div class="kicker">故事 {idx:02d}</div>
      <h2>{title}</h2>
      <p class="synopsis">{synopsis}</p>
      <div class="kwbox">{keywords}</div>
      <div class="rule"></div>
      <p class="navhint">← → / 空格 翻页 &nbsp;·&nbsp; F 全屏 &nbsp;·&nbsp; 点击左右边缘翻页</p>
    </aside>
  </div>
</section>""".format(
            idx=i, total=len(stories),
            video=esc(s.get("video_file", "story_%02d.mp4" % i)),
            title=esc(s.get("title", "故事 %d" % i)),
            synopsis=esc(s.get("synopsis", "")).replace("\n", "<br>"),
            keywords=keywords,
        ))

    cover = """
<section class="page cover active" data-index="0">
  <div class="sheet cover-sheet">
    <div class="kicker">PPT · VIDEO PRESENTATION</div>
    <h1>{title}</h1>
    <p class="logic">{logic}</p>
    <div class="cover-grid">
      <div><span class="metric">{nstory}</span><span class="metric-label">个故事</span></div>
      <div><span class="metric">{npoint}</span><span class="metric-label">个关键点</span></div>
      <div><span class="metric">{nslide}</span><span class="metric-label">页原始PPT</span></div>
    </div>
    <div class="pointbox"><h3>关键点</h3><ol>{points}</ol></div>
    <button class="start" id="startBtn">开始演讲 →</button>
  </div>
</section>""".format(
        title=esc(title), logic=esc(logic).replace("\n", "<br>"),
        nstory=len(stories), npoint=len(key_points),
        nslide=int(meta.get("slide_count") or 0), points=cover_points,
    )

    ending = """
<section class="page ending" data-index="{end}">
  <div class="sheet end-sheet">
    <div class="kicker">THE END</div>
    <h1>演讲完成</h1>
    <p>共 {n} 个故事视频，已按 PPT 逻辑顺序串联。</p>
    <button class="start" id="restartBtn">回到封面</button>
  </div>
</section>""".format(end=len(stories) + 1, n=len(stories))

    dots = "".join(
        "<button class='dot%s' data-go='%d' title='%s'></button>"
        % (" active" if i == 0 else "", i,
           esc("封面" if i == 0 else ("结束" if i == len(stories) + 1
                                     else stories[i - 1].get("title", "故事"))))
        for i in range(len(stories) + 2)
    )

    doc = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · 视频演讲</title>
<style>
:root{{--bg:#0e1014;--sheet:#191c22;--sheet2:#20242c;--line:#343945;--text:#eef1f6;--muted:#a7b0be;--accent:#6ec7d9;--gold:#e0b978}}
*{{box-sizing:border-box}}
html,body{{margin:0;height:100%;background:var(--bg);color:var(--text);font-family:system-ui,-apple-system,"Segoe UI","Microsoft YaHei","PingFang SC","Noto Sans CJK SC",sans-serif}}
body{{overflow:hidden}}
#top{{height:58px;display:flex;align-items:center;gap:14px;padding:0 22px;border-bottom:1px solid var(--line);background:#13161b}}
#brand{{font-weight:700;color:var(--accent);font-size:15px;max-width:38vw;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
#counter{{font-size:13px;color:var(--muted);margin-left:auto}}
button{{font-family:inherit;cursor:pointer}}
.tbtn{{background:transparent;border:1px solid var(--line);color:var(--text);border-radius:8px;padding:6px 13px;font-size:12px}}
.tbtn:hover{{border-color:var(--accent);color:var(--accent)}}
.tbtn.on{{border-color:var(--accent);color:var(--accent);background:#18323a}}
#deck{{position:absolute;inset:58px 0 46px;perspective:1800px;overflow:hidden}}
.page{{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;padding:22px 34px;
  opacity:0;pointer-events:none;transform:rotateY(88deg) scale(.96);transform-origin:left center;
  transition:transform .72s cubic-bezier(.22,.72,.2,1),opacity .48s ease;backface-visibility:hidden}}
.page.active{{opacity:1;pointer-events:auto;transform:rotateY(0) scale(1);z-index:5}}
.page.leave-left{{opacity:0;transform:rotateY(-88deg) scale(.96);transform-origin:right center;z-index:4}}
.page.leave-right{{opacity:0;transform:rotateY(88deg) scale(.96);transform-origin:left center;z-index:4}}
.sheet{{width:min(1340px,100%);height:min(720px,100%);background:linear-gradient(145deg,var(--sheet),var(--sheet2));
  border:1px solid var(--line);border-radius:18px;box-shadow:0 26px 70px rgba(0,0,0,.55);
  display:grid;grid-template-columns:minmax(0,1.6fr) minmax(280px,1fr);gap:26px;padding:26px;overflow:hidden}}
.stage{{min-width:0;display:flex;flex-direction:column;justify-content:center}}
.stage-head{{display:flex;justify-content:space-between;align-items:center;margin-bottom:12px}}
.chapter,.kicker{{color:var(--accent);font-size:11px;letter-spacing:.16em;font-weight:700}}
.tag{{font-size:11px;color:var(--muted);border:1px solid var(--line);border-radius:6px;padding:3px 8px}}
.clip{{width:100%;max-height:74vh;background:#000;border-radius:12px;display:block}}
.hint-video{{font-size:11px;color:var(--muted);margin:10px 0 0}}
.notes{{display:flex;flex-direction:column;justify-content:center;min-width:0}}
.notes h2{{font-size:clamp(20px,2.3vw,32px);line-height:1.25;margin:12px 0 18px}}
.synopsis{{font-size:15px;line-height:1.95;color:#d9dee8;margin:0 0 22px}}
.kwbox{{display:flex;flex-wrap:wrap;gap:8px}}
.kw{{font-size:11px;color:var(--gold);border:1px solid #6a5734;background:#2a2418;border-radius:999px;padding:5px 11px}}
.rule{{height:1px;background:linear-gradient(90deg,var(--accent),transparent);margin:26px 0 14px}}
.navhint{{font-size:11px;color:var(--muted);line-height:1.8}}
.cover-sheet,.end-sheet{{display:flex;flex-direction:column;justify-content:center;gap:14px;padding:48px 60px}}
.cover-sheet h1,.end-sheet h1{{font-size:clamp(30px,4.2vw,56px);margin:0;line-height:1.2}}
.logic{{color:var(--muted);font-size:15px;line-height:1.9;max-width:860px;margin:0}}
.cover-grid{{display:flex;gap:36px;margin:12px 0 4px}}
.cover-grid div{{display:flex;flex-direction:column}}
.metric{{font-size:34px;font-weight:800;color:var(--accent)}}
.metric-label{{font-size:12px;color:var(--muted)}}
.pointbox{{background:#15181e;border:1px solid var(--line);border-radius:12px;padding:14px 20px;max-height:180px;overflow:auto}}
.pointbox h3{{font-size:12px;color:var(--gold);margin:0 0 8px;letter-spacing:.1em}}
.pointbox ol{{margin:0;padding-left:22px;color:#cdd4df;font-size:12px;line-height:1.9}}
.num{{color:var(--accent);font-weight:700;margin-right:8px}}
.start{{align-self:flex-start;background:var(--accent);color:#0a1b20;border:none;border-radius:9px;padding:11px 24px;font-size:14px;font-weight:700}}
.end-sheet p{{color:var(--muted)}}
#dots{{position:absolute;bottom:0;left:0;right:0;height:46px;display:flex;align-items:center;justify-content:center;gap:8px;background:#13161b;border-top:1px solid var(--line)}}
.dot{{width:9px;height:9px;border-radius:50%;border:1px solid var(--muted);background:transparent;padding:0}}
.dot.active{{background:var(--accent);border-color:var(--accent);transform:scale(1.25)}}
.edge{{position:absolute;top:50%;transform:translateY(-50%);width:46px;height:90px;z-index:8;background:transparent;border:none;color:var(--muted);font-size:28px;opacity:.25}}
.edge:hover{{opacity:1;color:var(--accent)}}
#prevEdge{{left:4px}}#nextEdge{{right:4px}}
@media(max-width:900px){{.sheet{{grid-template-columns:1fr;overflow:auto}}.notes{{padding-bottom:12px}}.clip{{max-height:46vh}}}}
</style>
</head>
<body>
<div id="top">
  <span id="brand">{title}</span>
  <span id="counter">封面</span>
  <button class="tbtn on" id="autoBtn" title="视频播完后自动翻页">播完自动翻页：开</button>
  <button class="tbtn" id="fullBtn">全屏 F</button>
</div>
<div id="deck">
  <button class="edge" id="prevEdge" aria-label="上一页">‹</button>
  <button class="edge" id="nextEdge" aria-label="下一页">›</button>
  {cover}
  {pages}
  {ending}
</div>
<div id="dots">{dots}</div>
<script>
(function(){{
  const pages=[...document.querySelectorAll('.page')];
  const dots=[...document.querySelectorAll('.dot')];
  const counter=document.getElementById('counter');
  const autoBtn=document.getElementById('autoBtn');
  let cur=0,auto=true,busy=false;
  const names={names};
  function render(n,dir){{
    if(n<0||n>=pages.length||n===cur||busy)return;
    busy=true;
    const from=pages[cur],to=pages[n];
    from.classList.remove('active');
    from.classList.add(dir>0?'leave-left':'leave-right');
    const sv=from.querySelector('video'); if(sv)sv.pause();
    to.classList.remove('leave-left','leave-right');
    requestAnimationFrame(()=>requestAnimationFrame(()=>to.classList.add('active')));
    cur=n;
    from.querySelectorAll('video').forEach(v=>{{try{{v.currentTime=0}}catch(e){{}}}});
    update();
    setTimeout(()=>{{from.classList.remove('leave-left','leave-right');busy=false;
      const tv=to.querySelector('video');if(tv){{tv.currentTime=0;tv.play().catch(()=>{{}});}}
    }},740);
  }}
  function update(){{
    counter.textContent=cur===0?'封面':(cur===pages.length-1?'结束':(cur+' / '+(pages.length-2)));
    dots.forEach((d,i)=>d.classList.toggle('active',i===cur));
  }}
  function go(n){{render(n,n>cur?1:-1)}}
  function next(){{go(cur+1)}}function prev(){{go(cur-1)}}
  document.getElementById('startBtn').onclick=next;
  document.getElementById('restartBtn').onclick=()=>go(0);
  document.getElementById('nextEdge').onclick=next;
  document.getElementById('prevEdge').onclick=prev;
  dots.forEach(d=>d.onclick=()=>go(parseInt(d.dataset.go)));
  autoBtn.onclick=()=>{{auto=!auto;autoBtn.classList.toggle('on',auto);
    autoBtn.textContent='播完自动翻页：'+(auto?'开':'关');}};
  document.getElementById('fullBtn').onclick=()=>{{
    if(!document.fullscreenElement)document.documentElement.requestFullscreen();
    else document.exitFullscreen();}};
  document.addEventListener('keydown',e=>{{
    if(e.key==='ArrowRight'||e.key===' '||e.key==='PageDown'){{e.preventDefault();next();}}
    if(e.key==='ArrowLeft'||e.key==='PageUp'){{e.preventDefault();prev();}}
    if(e.key.toLowerCase()==='f'){{document.getElementById('fullBtn').click();}}
  }});
  pages.forEach(p=>{{
    const v=p.querySelector('video');
    if(v)v.addEventListener('ended',()=>{{if(auto&&cur===pages.indexOf(p))next();}});
  }});
  const first=pages[0].querySelector('video');if(first)first.play().catch(()=>{{}});
  update();
}})();
</script>
</body>
</html>""".format(
        title=esc(title), cover=cover, pages="\n".join(pages), ending=ending,
        dots=dots, names="[" + ",".join('"%s"' % esc("封面" if i == 0 else
            ("结束" if i == len(stories) + 1 else stories[i - 1].get("title", "故事")))
            for i in range(len(stories) + 2)) + "]",
    )
    out = task_dir / "presentation.html"
    out.write_text(doc, encoding="utf-8")
    return out
