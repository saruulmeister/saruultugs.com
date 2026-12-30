#!/usr/bin/env python3
"""Build the blog: turn posts/*.md into pages, and refresh everything
that lists them (blog.html, feed.xml, feed.json, sitemap.xml, robots.txt,
and each page's social preview tags).

To write a new post:
    1. Copy posts/_template.md to posts/your-slug.md
    2. Fill in the fields and write your post in Markdown
    3. Run: python3 build.py

That's the whole workflow. Files starting with "_" (like _template.md)
are ignored. A post with draft: true still gets rendered to HTML so you
can preview it, but is left out of the blog list, feeds, and sitemap.
"""
import json
import re
import sys
from datetime import date, datetime, timezone
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
POSTS_DIR = ROOT / "posts"

POSTS_MARK_RE = re.compile(r"(<!-- POSTS:START -->)(.*?)(<!-- POSTS:END -->)", re.S)
OG_MARK_RE = re.compile(r"(<!-- OG:START -->)(.*?)(<!-- OG:END -->)", re.S)
TITLE_RE = re.compile(r"<title>(.*?)</title>", re.S)
DESC_RE = re.compile(r'<meta name="description" content="(.*?)">')

POST_SHELL = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="author" content="Saruultugs Batbayar">
<meta name="description" content="{description}">
<title>{title} — Saruultugs Batbayar</title>
<!-- OG:START -->
{og_block}
<!-- OG:END -->
<link rel="icon" href="data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 100 100%22><text y=%22.9em%22 font-size=%2290%22>🌾</text></svg>">
<link rel="alternate" type="application/rss+xml" title="Saruultugs Batbayar" href="../feed.xml">
<link rel="alternate" type="application/json" title="Saruultugs Batbayar" href="../feed.json">
<link rel="stylesheet" href="../styles.css?v=3">
</head>
<body>
<canvas id="particles" aria-hidden="true"></canvas>
<div class="wrap">

  <header class="site-header">
    <div class="brand">
      <a href="../gallery.html" class="avatar-link" aria-label="View all photos" title="View all photos">
        <img class="avatar" src="../images/avatar.jpg" alt="Saruultugs Batbayar">
      </a>
      <a href="../index.html" class="brand-name-link">
        <span class="brand-name">Saruultugs Batbayar</span>
      </a>
    </div>
    <nav class="site-nav">
      <a href="../blog.html" aria-current="page">Blog</a>
      <a href="mailto:saruultugs@aum.edu.mn">Contact</a>
      <button id="theme-toggle" type="button" aria-label="Toggle dark mode" title="Toggle dark mode">
        <svg class="icon icon-sun" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/></svg>
        <svg class="icon icon-moon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8Z"/></svg>
      </button>
    </nav>
  </header>

  <main>
    <article>
      <p class="post-meta"><a href="../blog.html">&larr; Blog</a> &middot; <time>{date_display}</time></p>
      <h1>{title}</h1>

{content}
    </article>
  </main>

  <footer class="site-footer">
    <p>&copy; <span id="year"></span> Saruultugs Batbayar</p>
    <p class="hint">click the particles</p>
  </footer>

</div>
<script src="../script.js?v=3"></script>
<script src="../particles.js?v=3"></script>
<script type="module" src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon='{{"token": "50faf67bbcef481c8988f49f79e6611f"}}'></script>
</body>
</html>
"""


# ---------- tiny markdown renderer (no dependencies) ----------

def render_inline(text):
    text = escape(text)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", text)
    text = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", r'<img src="\2" alt="\1" loading="lazy">', text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', text)
    return text


def render_markdown(text):
    lines = text.replace("\r\n", "\n").split("\n")
    out = []
    para, list_buf, list_type = [], [], None
    i, n = 0, len(lines)

    def flush_para():
        if para:
            out.append("      <p>" + render_inline(" ".join(para)) + "</p>")
            para.clear()

    def flush_list():
        nonlocal list_type
        if list_buf:
            tag = "ol" if list_type == "ol" else "ul"
            items = "".join(f"<li>{render_inline(item)}</li>" for item in list_buf)
            out.append(f"      <{tag}>{items}</{tag}>")
            list_buf.clear()
            list_type = None

    while i < n:
        stripped = lines[i].strip()

        if stripped.startswith("```"):
            flush_para(); flush_list()
            code = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            out.append("      <pre><code>" + escape("\n".join(code)) + "</code></pre>")
            i += 1
            continue

        if not stripped:
            flush_para(); flush_list()
            i += 1
            continue

        heading = re.match(r"^(#{1,5})\s+(.*)", stripped)
        if heading:
            flush_para(); flush_list()
            level = len(heading.group(1)) + 1
            out.append(f"      <h{level}>{render_inline(heading.group(2))}</h{level}>")
            i += 1
            continue

        if stripped.startswith(">"):
            flush_para(); flush_list()
            quote = []
            while i < n and lines[i].strip().startswith(">"):
                quote.append(re.sub(r"^>\s?", "", lines[i].strip()))
                i += 1
            out.append("      <blockquote><p>" + render_inline(" ".join(quote)) + "</p></blockquote>")
            continue

        bullet = re.match(r"^[-*]\s+(.*)", stripped)
        if bullet:
            flush_para()
            if list_type != "ul":
                flush_list(); list_type = "ul"
            list_buf.append(bullet.group(1))
            i += 1
            continue

        numbered = re.match(r"^\d+\.\s+(.*)", stripped)
        if numbered:
            flush_para()
            if list_type != "ol":
                flush_list(); list_type = "ol"
            list_buf.append(numbered.group(1))
            i += 1
            continue

        flush_list()
        para.append(stripped)
        i += 1

    flush_para(); flush_list()
    return "\n".join(out)


def parse_post(path):
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"^\s*<!--.*?-->\s*", "", text, count=1, flags=re.S)
    if not text.lstrip().startswith("---"):
        raise ValueError(f"{path.name}: missing --- front matter block")
    parts = text.lstrip().split("---", 2)
    if len(parts) < 3:
        raise ValueError(f"{path.name}: malformed front matter (need opening and closing ---)")
    meta = {}
    for line in parts[1].strip().split("\n"):
        if ":" in line:
            key, val = line.split(":", 1)
            meta[key.strip()] = val.strip().strip('"').strip("'")
    body = parts[2].lstrip("\n")
    for required in ("title", "date"):
        if not meta.get(required):
            raise ValueError(f"{path.name}: missing required field '{required}'")
    meta["draft"] = meta.get("draft", "false").lower() == "true"
    meta["slug"] = path.stem
    meta["content_html"] = render_markdown(body)
    return meta


# ---------- shared helpers ----------

def load_json(name, default):
    path = ROOT / name
    if not path.exists():
        return default
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def format_date(iso_date):
    dt = datetime.strptime(iso_date, "%Y-%m-%d")
    return dt.strftime("%b %-d, %Y") if sys.platform != "win32" else dt.strftime("%b %d, %Y")


def feed_html(html, home):
    """Feed readers can't resolve ../ paths, so give them full URLs."""
    return re.sub(r'(src|href)="\.\./', lambda m: f'{m.group(1)}="{home}', html)


def rfc822(dt):
    return dt.strftime("%a, %d %b %Y %H:%M:%S +0000")


def build_og_block(site, home, page_type, title, description, url, image, published=None):
    lines = [f'<meta property="og:type" content="{page_type}">']
    if published:
        lines.append(f'<meta property="article:published_time" content="{published}T00:00:00Z">')
    lines += [
        f'<meta property="og:site_name" content="{escape(site.get("title", ""))}">',
        f'<meta property="og:title" content="{escape(title)}">',
        f'<meta property="og:description" content="{escape(description)}">',
        f'<meta property="og:url" content="{escape(url)}">',
        f'<meta property="og:image" content="{escape(image)}">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{escape(title)}">',
        f'<meta name="twitter:description" content="{escape(description)}">',
        f'<meta name="twitter:image" content="{escape(image)}">',
        f'<link rel="canonical" href="{escape(url)}">',
    ]
    return "\n".join(lines)


def update_static_page_og(path, site, home, social_image):
    if not path.exists():
        return
    html = path.read_text(encoding="utf-8")
    title = (TITLE_RE.search(html).group(1).strip() if TITLE_RE.search(html) else site.get("title", ""))
    description = (DESC_RE.search(html).group(1).strip() if DESC_RE.search(html) else site.get("description", ""))
    url_path = "" if path.name == "index.html" else path.name
    url = home + url_path
    block = "\n" + build_og_block(site, home, "website", title, description, url, social_image) + "\n"
    new_html, count = OG_MARK_RE.subn(r"\1" + block + r"\3", html)
    if count == 0:
        print(f"Warning: OG:START/OG:END markers not found in {path.name}.", file=sys.stderr)
        return
    path.write_text(new_html, encoding="utf-8")


def write_post_html(meta, site, home, social_image):
    out_path = POSTS_DIR / f"{meta['slug']}.html"
    url = f"{home}posts/{meta['slug']}.html"
    og_block = build_og_block(
        site, home, "article", meta["title"], meta["summary"], url, social_image, published=meta["date"]
    )
    html = POST_SHELL.format(
        description=escape(meta["summary"]),
        title=escape(meta["title"]),
        date_display=format_date(meta["date"]),
        content=meta["content_html"],
        og_block=og_block,
    )
    out_path.write_text(html, encoding="utf-8")


def update_blog_list(published):
    blog_path = ROOT / "blog.html"
    html = blog_path.read_text(encoding="utf-8")
    items = []
    for p in published:
        items.append(
            '        <li class="post-item">\n'
            f'          <a href="posts/{p["slug"]}.html">\n'
            f'            <span class="post-title">{escape(p["title"])}</span>\n'
            f'            <span class="post-date">{format_date(p["date"])}</span>\n'
            "          </a>\n"
            "        </li>"
        )
    block = "\n" + "\n".join(items) + "\n      " if items else "\n      "
    new_html, count = POSTS_MARK_RE.subn(r"\1" + block + r"\3", html)
    if count == 0:
        print("Warning: POSTS:START/END markers not found in blog.html.", file=sys.stderr)
        return
    blog_path.write_text(new_html, encoding="utf-8")


def write_rss(site, home, published):
    now = rfc822(datetime.now(timezone.utc))
    items_xml = []
    for p in published:
        url = f"{home}posts/{p['slug']}.html"
        pub = rfc822(datetime.strptime(p["date"], "%Y-%m-%d").replace(tzinfo=timezone.utc))
        items_xml.append(
            "    <item>\n"
            f"      <title>{escape(p['title'])}</title>\n"
            f"      <link>{escape(url)}</link>\n"
            f"      <pubDate>{pub}</pubDate>\n"
            f"      <guid>{escape(url)}</guid>\n"
            f"      <description>{escape(feed_html(p['content_html'], home))}</description>\n"
            "    </item>"
        )
    rss = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        "  <channel>\n"
        f"    <title>{escape(site.get('title', ''))}</title>\n"
        f"    <link>{escape(home)}</link>\n"
        f"    <description>{escape(site.get('description', ''))}</description>\n"
        f'    <atom:link href="{escape(home)}feed.xml" rel="self" type="application/rss+xml" />\n'
        "    <language>en</language>\n"
        f"    <lastBuildDate>{now}</lastBuildDate>\n"
        + ("\n" + "\n".join(items_xml) + "\n" if items_xml else "\n")
        + "  </channel>\n</rss>\n"
    )
    (ROOT / "feed.xml").write_text(rss, encoding="utf-8")


def write_json_feed(site, home, published):
    items = []
    for p in published:
        url = f"{home}posts/{p['slug']}.html"
        items.append({
            "id": url,
            "url": url,
            "title": p["title"],
            "date_published": f"{p['date']}T00:00:00Z",
            "summary": p["summary"],
            "content_html": feed_html(p["content_html"], home),
        })
    feed = {
        "version": "https://jsonfeed.org/version/1.1",
        "title": site.get("title", ""),
        "description": site.get("description", ""),
        "home_page_url": home,
        "feed_url": f"{home}feed.json",
        "items": items,
    }
    (ROOT / "feed.json").write_text(json.dumps(feed, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_sitemap(entries):
    urls = []
    for loc, lastmod in entries:
        urls.append(f"  <url>\n    <loc>{escape(loc)}</loc>\n    <lastmod>{lastmod}</lastmod>\n  </url>")
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(urls) + "\n</urlset>\n"
    )
    (ROOT / "sitemap.xml").write_text(xml, encoding="utf-8")


def write_robots(home):
    txt = (
        "User-agent: *\nAllow: /\nDisallow: /posts/_template.md\n"
        f"Sitemap: {home}sitemap.xml\n"
    )
    (ROOT / "robots.txt").write_text(txt, encoding="utf-8")


def main():
    site = load_json("site.json", {})
    if site.get("home_page_url", "").startswith("https://REPLACE"):
        print("Warning: site.json home_page_url is still a placeholder. "
              "Links, feeds, and social tags will point to a fake domain "
              "until you set your real one.", file=sys.stderr)
    home = site.get("home_page_url", "").rstrip("/") + "/"
    social_image = home + site.get("social_image", "images/profile.jpg").lstrip("/")

    posts = []
    for md_path in sorted(POSTS_DIR.glob("*.md")):
        if md_path.stem.startswith("_"):
            continue
        try:
            posts.append(parse_post(md_path))
        except ValueError as e:
            print(f"Error: {e}", file=sys.stderr)
            sys.exit(1)

    posts.sort(key=lambda p: p["date"], reverse=True)
    published = [p for p in posts if not p["draft"]]

    for p in posts:
        write_post_html(p, site, home, social_image)

    update_blog_list(published)
    write_rss(site, home, published)
    write_json_feed(site, home, published)

    for name in ("index.html", "blog.html", "gallery.html"):
        update_static_page_og(ROOT / name, site, home, social_image)

    sitemap_entries = [(home, date.today().isoformat())]
    sitemap_entries.append((home + "blog.html", date.today().isoformat()))
    sitemap_entries.append((home + "gallery.html", date.today().isoformat()))
    for p in published:
        sitemap_entries.append((f"{home}posts/{p['slug']}.html", p["date"]))
    write_sitemap(sitemap_entries)
    write_robots(home)

    draft_count = len(posts) - len(published)
    print(f"Done. {len(published)} published post(s), {draft_count} draft(s), "
          f"{len(posts)} total rendered.")


if __name__ == "__main__":
    main()
