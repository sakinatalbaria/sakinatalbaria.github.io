#!/usr/bin/env python3
"""Publish ساكنة البرية on schedule.

Two things can go live on their own, both driven by a date in a data file:

  episodes.json  an episode's page, the season index block and the home hero
  notes.json     a written note: its page and its row on malfat.html

Both also feed sitemap.xml between their markers. Nothing is written when
nothing is due, so this is safe to run every 15 minutes.
"""
import json, os, re, sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.abspath(__file__))
NOW_START, NOW_END = "<!--NOW:START-->", "<!--NOW:END-->"
WATCH_START, WATCH_END = "<!--WATCH:START-->", "<!--WATCH:END-->"
NOTES_START, NOTES_END = "<!--NOTES:START-->", "<!--NOTES:END-->"
SITEMAP_START, SITEMAP_END = "<!--EPISODES:START-->", "<!--EPISODES:END-->"
SITEMAP_NOTES_START, SITEMAP_NOTES_END = "<!--NOTES:START-->", "<!--NOTES:END-->"


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def fill(path, start, end, body):
    """Replace the region between two markers. Returns True if the file changed."""
    if not os.path.exists(path):
        return False
    html = read(path)
    if start not in html or end not in html:
        return False
    pattern = re.compile(re.escape(start) + r".*?" + re.escape(end), re.S)
    new = pattern.sub(body, html)
    if new == html:
        return False
    write(path, new)
    return True


def report(page, title):
    try:
        with open("/tmp/last_publish.json", "w", encoding="utf-8") as f:
            json.dump({"page": page, "title": title,
                       "when": datetime.now(timezone.utc).isoformat()}, f, ensure_ascii=False)
    except Exception as exc:  # never fail a publish over the report
        print(f"could not write publish report: {exc}")


def hero_block(ep):
    href = f"https://youtu.be/{ep['video']}" if ep.get("video") else ep["page"]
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
      <a class="btn" href="{href}" target="_blank" rel="noopener">{ep['cta']}</a>
      <a class="btn ghost" href="halqat.html">كل الحلقات</a>
    </div>
  </div>"""


def watch_block(ep):
    vid = ep.get("video")
    if not vid:
        return None
    return f"""{WATCH_START}
    <a class="player" href="https://youtu.be/{vid}" target="_blank" rel="noopener">
      <i>▶</i>
      <span><span class="pt">شوف الحلقة فـيوتيوب</span><span class="pm">{ep['runtime']} · {ep.get('air_label','')}</span></span>
    </a>
    {WATCH_END}"""


def now_block(ep):
    href = f"https://youtu.be/{ep['video']}" if ep.get("video") else ep["page"]
    return f"""{NOW_START}
    <div class="now">
      <div class="now-media"><img src="{ep['image']}" width="900" height="506" alt="" loading="lazy" decoding="async"></div>
      <div class="now-body">
        <div class="n">الحلقة {ep['n']:02d} · دابا</div>
        <h2>{ep['title']}</h2>
        <p>{ep['standfirst']}</p>
        <a class="btn" href="{href}" target="_blank" rel="noopener">شوف الحلقة</a>
      </div>
    </div>
    {NOW_END}"""


def note_row(n):
    return f"""      <a class="note-row" href="{n['page']}">
        <span class="note-d">{n.get('date_label','')}</span>
        <span class="note-b"><b>{n['title']}</b><span>{n.get('summary','')}</span></span>
      </a>"""


def publish_if_due(item, now):
    """Publish a draft page when its date has passed. Returns True if it published."""
    page_path = os.path.join(ROOT, item["page"])
    if os.path.exists(page_path):
        return False
    draft = item.get("draft")
    draft_path = os.path.join(ROOT, draft) if draft else ""
    if draft and os.path.exists(draft_path):
        write(page_path, read(draft_path))
        print(f"published {item['page']} from draft")
        return True
    return False


def main():
    now = datetime.now(timezone.utc)
    changed = False
    published = None

    # ---- episodes -------------------------------------------------------
    data = json.loads(read(os.path.join(ROOT, "episodes.json")))
    due = []
    for ep in data["episodes"]:
        if datetime.fromisoformat(ep["air_at"]).astimezone(timezone.utc) > now:
            continue
        page_path = os.path.join(ROOT, ep["page"])
        draft = ep.get("draft")
        if not os.path.exists(page_path) and not (draft and os.path.exists(os.path.join(ROOT, draft))):
            print(f"skip {ep['slug']}: no page and no draft")
            continue
        if publish_if_due(ep, now):
            changed = True
        due.append((datetime.fromisoformat(ep["air_at"]).astimezone(timezone.utc), ep))

    if due:
        due.sort(key=lambda pair: (pair[0], pair[1]["n"]))
        latest = due[-1][1]
        published = (latest["page"], latest["title"])
        if fill(os.path.join(ROOT, "halqat.html"), NOW_START, NOW_END, now_block(latest)):
            changed = True
            print("season index updated")
        wb = watch_block(latest)
        if wb and fill(os.path.join(ROOT, latest["page"]), WATCH_START, WATCH_END, wb):
            changed = True
            print("episode page watch link updated")
        tpl = os.path.join(ROOT, "_tpl_index.html")
        home = os.path.join(ROOT, "index.html")
        if os.path.exists(tpl):
            rendered = read(tpl).replace("{{HERO}}", hero_block(latest))
            if not os.path.exists(home) or read(home) != rendered:
                write(home, rendered)
                changed = True
                print("home hero updated")
        if fill(os.path.join(ROOT, "sitemap.xml"), SITEMAP_START, SITEMAP_END,
                SITEMAP_START + "\n" + "\n".join(
                    f"  <url><loc>https://sakinatalbaria.github.io/{ep['page']}</loc><lastmod>{now:%Y-%m-%d}</lastmod></url>"
                    for _, ep in due) + "\n  " + SITEMAP_END):
            changed = True
            print("sitemap updated")

    # ---- written notes --------------------------------------------------
    notes_path = os.path.join(ROOT, "notes.json")
    if os.path.exists(notes_path):
        notes = json.loads(read(notes_path)).get("notes", [])
        live = []
        for n in notes:
            at = datetime.fromisoformat(n["publish_at"]).astimezone(timezone.utc)
            if at > now:
                continue
            if publish_if_due(n, now):
                changed = True
                published = (n["page"], n["title"])
            live.append((at, n))
        if live:
            live.sort(key=lambda pair: pair[0], reverse=True)
            rows = "\n".join(note_row(n) for _, n in live)
            if fill(os.path.join(ROOT, "malfat.html"), NOTES_START, NOTES_END,
                    NOTES_START + "\n" + rows + "\n    " + NOTES_END):
                changed = True
                print("notes index updated")
            if fill(os.path.join(ROOT, "sitemap.xml"), SITEMAP_NOTES_START, SITEMAP_NOTES_END,
                    SITEMAP_NOTES_START + "\n" + "\n".join(
                        f"  <url><loc>https://sakinatalbaria.github.io/{n['page']}</loc><lastmod>{at:%Y-%m-%d}</lastmod></url>"
                        for at, n in live) + "\n  " + SITEMAP_NOTES_END):
                changed = True
                print("sitemap notes updated")

    if published:
        report(*published)
    print("changed" if changed else "no change")
    return 0


if __name__ == "__main__":
    sys.exit(main())
