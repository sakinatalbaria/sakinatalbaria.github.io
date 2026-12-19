#!/usr/bin/env python3
"""Publish ساكنة البرية on schedule.

Reads episodes.json, and for every episode whose air_at has passed AND whose page
(or draft) actually exists:
  1. publishes its page from its draft (if the page is not there yet),
  2. rewrites the season index block between the NOW markers,
  3. rewrites the home hero from _tpl_index.html.
Writes nothing when nothing is due. Safe to run every 15 minutes.
"""
import json, os, re, sys
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.abspath(__file__))
NOW_START, NOW_END = "<!--NOW:START-->", "<!--NOW:END-->"
WATCH_START, WATCH_END = "<!--WATCH:START-->", "<!--WATCH:END-->"


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def hero_block(ep):
    return f"""  <div class="hero-media">
    <img src="{ep['image']}" srcset="{ep['image']} 900w, {ep['image_big']} 1600w"
         sizes="100vw" width="1600" height="900" alt="" fetchpriority="high" decoding="async">
  </div>
  <div class="hero-scrim"></div>
  <div class="wrap hero-body">
    <p class="eyebrow">{ep['eyebrow']}</p>
    <h1>{ep['hero_title']}</h1>
    <span class="stand">{ep['stand']}</span>
    <p class="lead">{ep['lead']}</p>
    <div class="hero-cta">
      <a class="btn" href="{('https://youtu.be/' + ep['video']) if ep.get('video') else ep['page']}" target="_blank" rel="noopener">{ep['cta']}</a>
      <a class="btn ghost" href="halqat.html">كل الحلقات</a>
    </div>
  </div>"""


def watch_block(ep):
    vid = ep.get("video")
    if not vid:
        return None
    url = f"https://youtu.be/{vid}"
    return f"""{WATCH_START}
    <a class="player" href="{url}" target="_blank" rel="noopener">
      <i>▶</i>
      <span><span class="pt">شوف الحلقة فـيوتيوب</span><span class="pm">{ep['runtime']} · {ep.get('air_label','')}</span></span>
    </a>
    {WATCH_END}"""


def now_block(ep):
    return f"""{NOW_START}
    <div class="now">
      <div class="now-media"><img src="{ep['image']}" width="900" height="506" alt="" loading="lazy" decoding="async"></div>
      <div class="now-body">
        <div class="n">الحلقة {ep['n']:02d} · دابا</div>
        <h2>{ep['title']}</h2>
        <p>{ep['standfirst']}</p>
        <a class="btn" href="{('https://youtu.be/' + ep['video']) if ep.get('video') else ep['page']}" target="_blank" rel="noopener">شوف الحلقة</a>
      </div>
    </div>
    {NOW_END}"""


def main():
    data = json.loads(read(os.path.join(ROOT, "episodes.json")))
    now = datetime.now(timezone.utc)
    due = []
    for ep in data["episodes"]:
        air = datetime.fromisoformat(ep["air_at"]).astimezone(timezone.utc)
        if air > now:
            continue
        page_path = os.path.join(ROOT, ep["page"])
        draft = os.path.join(ROOT, ep.get("draft", "")) if ep.get("draft") else ""
        if not os.path.exists(page_path) and not (draft and os.path.exists(draft)):
            # nothing to publish yet: do not point the site at a page that does not exist
            print(f"skip {ep['slug']}: no page and no draft")
            continue
        if not os.path.exists(page_path) and draft and os.path.exists(draft):
            write(page_path, read(draft))
            print(f"published {ep['page']} from draft")
        due.append((air, ep))
    if not due:
        print("nothing due")
        return 0
    due.sort(key=lambda pair: (pair[0], pair[1]["n"]))
    latest = due[-1][1]

    changed = False
    index = os.path.join(ROOT, "halqat.html")
    if os.path.exists(index):
        html = read(index)
        if NOW_START in html and NOW_END in html:
            pattern = re.compile(re.escape(NOW_START) + r".*?" + re.escape(NOW_END), re.S)
            new = pattern.sub(now_block(latest), html)
            if new != html:
                write(index, new)
                changed = True
                print("season index updated")

    ep_page = os.path.join(ROOT, latest["page"])
    wb = watch_block(latest)
    if wb and os.path.exists(ep_page):
        html = read(ep_page)
        if WATCH_START in html and WATCH_END in html:
            pattern = re.compile(re.escape(WATCH_START) + r".*?" + re.escape(WATCH_END), re.S)
            new = pattern.sub(wb, html)
            if new != html:
                write(ep_page, new)
                changed = True
                print("episode page watch link updated")

    home = os.path.join(ROOT, "index.html")
    tpl = os.path.join(ROOT, "_tpl_index.html")
    if os.path.exists(tpl):
        rendered = read(tpl).replace("{{HERO}}", hero_block(latest))
        if not os.path.exists(home) or read(home) != rendered:
            write(home, rendered)
            changed = True
            print("home hero updated")

    if changed:
        try:
            with open("/tmp/last_publish.json", "w", encoding="utf-8") as f:
                json.dump({"page": latest["page"], "title": latest["title"],
                           "n": latest["n"], "when": datetime.now(timezone.utc).isoformat()}, f, ensure_ascii=False)
            print("wrote /tmp/last_publish.json")
        except Exception as exc:  # never fail the publish over the report
            print(f"could not write publish report: {exc}")
    print("changed" if changed else "no change")
    return 0


if __name__ == "__main__":
    sys.exit(main())
