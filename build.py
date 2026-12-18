#!/usr/bin/env python3
"""Publish ساكنة البرية on schedule.

Reads episodes.json, and for every episode whose air_at has passed:
  1. publishes its page from its draft (if the page is not there yet),
  2. rewrites the season index block between the NOW markers,
  3. keeps sitemap.xml in step.
Writes nothing when nothing is due. Safe to run every 15 minutes.
"""
import json, os, re, sys
from datetime import datetime, timezone, timedelta

ROOT = os.path.dirname(os.path.abspath(__file__))
MOROCCO = timezone(timedelta(hours=1))
NOW_START, NOW_END = "<!--NOW:START-->", "<!--NOW:END-->"
SITEMAP_START, SITEMAP_END = "<!--EPISODES:START-->", "<!--EPISODES:END-->"


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def now_block(ep):
    return f"""{NOW_START}
    <div class="now">
      <div class="now-media"><img src="{ep['image']}" width="900" height="506" alt="" loading="lazy" decoding="async"></div>
      <div class="now-body">
        <div class="n">الحلقة {ep['n']:02d} · دابا</div>
        <h2>{ep['title']}</h2>
        <p>{ep['standfirst']}</p>
        <a class="btn" href="{ep['page']}">شوف الحلقة</a>
      </div>
    </div>
    {NOW_END}"""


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
      <a class="btn" href="{ep['page']}">{ep['cta']}</a>
      <a class="btn ghost" href="halqat.html">كل الحلقات</a>
    </div>
  </div>"""


def main():
    data = json.loads(read(os.path.join(ROOT, "episodes.json")))
    now = datetime.now(timezone.utc)
    due = []
    for ep in data["episodes"]:
        air = datetime.fromisoformat(ep["air_at"]).astimezone(timezone.utc)
        if air > now:
            continue
        due.append((air, ep))
        page_path = os.path.join(ROOT, ep["page"])
        draft = os.path.join(ROOT, ep.get("draft", ""))
        if not os.path.exists(page_path) and ep.get("draft") and os.path.exists(draft):
            write(page_path, read(draft))
            print(f"published {ep['page']} from draft")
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

    home = os.path.join(ROOT, "index.html")
    tpl = os.path.join(ROOT, "_tpl_index.html")
    if os.path.exists(tpl):
        rendered = read(tpl).replace("{{HERO}}", hero_block(latest))
        if not os.path.exists(home) or read(home) != rendered:
            write(home, rendered)
            changed = True
            print("home hero updated")

    sitemap = os.path.join(ROOT, "sitemap.xml")
    if os.path.exists(sitemap):
        xml = read(sitemap)
        if SITEMAP_START in xml and SITEMAP_END in xml:
            urls = "\n".join(
                f"  <url><loc>https://sakinatalbaria.github.io/{ep['page']}</loc><lastmod>{datetime.now(timezone.utc):%Y-%m-%d}</lastmod></url>"
                for _, ep in due
            )
            pattern = re.compile(re.escape(SITEMAP_START) + r".*?" + re.escape(SITEMAP_END), re.S)
            new = pattern.sub(f"{SITEMAP_START}\n{urls}\n{SITEMAP_END}", xml)
            if new != xml:
                write(sitemap, new)
                changed = True
                print("sitemap updated")
    print("changed" if changed else "no change")
    return 0


if __name__ == "__main__":
    sys.exit(main())
