"""Scrape both of Casper's WordPress sites into ./scraped/<site>/.

Outputs per site:
  html/<slug>.html        raw HTML of every sitemap URL
  text/<slug>.md          readable text (headings, paragraphs, lists, links, image refs)
  api/*.json              WordPress REST API dumps (pages, posts, media, ...)
  assets/...              every image / video / pdf / css / font found, mirrored by URL path
  embeds.txt              external video embeds (YouTube / Vimeo / etc.) for yt-dlp
  manifest.json           url -> files, assets per page
"""
import json, re, sys, time, hashlib
from pathlib import Path
from urllib.parse import urljoin, urlparse, unquote
import urllib.request, urllib.error
import lxml.html

ROOT = Path(__file__).resolve().parent.parent / "scraped"
UA = "Mozilla/5.0 (site-archive script)"
SITES = ["knaeeksperten.dk", "fysplus.dk"]
SKIP_SLUGS = re.compile(r"(login|logout|log-ud|log-ind|password-reset|register|registration|membership-profile|account|^user$|auto-draft)")
ASSET_EXT = re.compile(r"\.(jpe?g|png|gif|webp|svg|avif|mp4|webm|mov|m4v|mp3|pdf|css|woff2?|ttf|otf|ico)(\?|$)", re.I)


def get(url, binary=False, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                data = r.read()
                return (data if binary else data.decode("utf-8", "replace")), r.headers, r.geturl()
        except urllib.error.HTTPError as e:
            if e.code in (404, 403, 401):
                return None, None, url
            time.sleep(1 + i)
        except Exception:
            time.sleep(1 + i)
    return None, None, url


def slug_for(url):
    p = urlparse(url).path.strip("/")
    return p.replace("/", "__") or "index"


def sitemap_urls(site):
    idx, _, _ = get(f"https://{site}/sitemap_index.xml")
    urls = []
    for sm in re.findall(r"<loc>([^<]+)</loc>", idx or ""):
        if any(k in sm for k in ("page-sitemap", "post-sitemap", "project-sitemap")):
            body, _, _ = get(sm)
            urls += re.findall(r"<loc>([^<]+)</loc>", body or "")
    return list(dict.fromkeys(urls))


def dump_api(site, out):
    api = out / "api"; api.mkdir(parents=True, exist_ok=True)
    types = ["pages", "posts", "media", "categories", "tags", "users"]
    root, _, _ = get(f"https://{site}/wp-json/")
    if root:
        (api / "_root.json").write_text(root, encoding="utf-8")
        try:
            for k, v in json.loads(root).get("routes", {}).items():
                m = re.fullmatch(r"/wp/v2/([a-z0-9_-]+)", k)
                if m and m.group(1) not in types and m.group(1) not in ("types", "statuses", "taxonomies", "settings", "themes", "plugins", "search", "block-types", "blocks", "global-styles", "templates", "template-parts", "navigation", "menu-items", "menus", "menu-locations", "font-families", "font-collections", "sidebars", "widgets", "widget-types", "block-directory", "pattern-directory", "block-patterns", "comments"):
                    types.append(m.group(1))
        except Exception:
            pass
    result = {}
    for t in types:
        items, page = [], 1
        while True:
            body, hdr, _ = get(f"https://{site}/wp-json/wp/v2/{t}?per_page=100&page={page}")
            if not body:
                break
            try:
                data = json.loads(body)
            except Exception:
                break
            if not isinstance(data, list) or not data:
                break
            items += data
            if page >= int((hdr or {}).get("X-WP-TotalPages", 1) or 1):
                break
            page += 1
        if items:
            (api / f"{t}.json").write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
            result[t] = items
    return result


def to_markdown(doc, base):
    """Walk the content and emit readable markdown-ish text."""
    for bad in doc.xpath("//script|//style|//noscript|//svg|//header//nav|//form"):
        bad.drop_tree()
    lines = []
    blocks = {"h1": "# ", "h2": "## ", "h3": "### ", "h4": "#### ", "h5": "##### ", "h6": "###### "}

    def text(el):
        return re.sub(r"\s+", " ", el.text_content()).strip()

    seen = set()
    body = doc.find("body") if doc.find("body") is not None else doc
    for el in body.iter():
        tag = el.tag if isinstance(el.tag, str) else ""
        if tag in blocks:
            t = text(el)
            if t: lines.append("\n" + blocks[tag] + t)
        elif tag == "p" or (tag == "div" and "elementor-text-editor" in (el.get("class") or "") and not el.xpath(".//p")):
            t = text(el)
            if t and t not in seen:
                seen.add(t); lines.append(t)
        elif tag == "li":
            t = text(el)
            if t and t not in seen and len(t) < 600:
                seen.add(t); lines.append("- " + t)
        elif tag == "blockquote":
            t = text(el)
            if t: lines.append("> " + t)
        elif tag == "img":
            src = el.get("data-src") or el.get("src")
            if src and not src.startswith("data:"):
                lines.append(f"![{el.get('alt','')}]({urljoin(base, src)})")
        elif tag in ("video", "iframe"):
            src = el.get("src") or (el.xpath(".//source/@src") or [""])[0]
            if src: lines.append(f"[{tag.upper()}: {urljoin(base, src)}]")
        elif tag == "a" and el.get("href") and ("elementor-button" in (el.get("class") or "") or "button" in (el.get("class") or "")):
            lines.append(f"[BUTTON: {text(el)} -> {urljoin(base, el.get('href'))}]")
    return "\n".join(lines).strip() + "\n"


def collect_assets(html, doc, base):
    found = set()
    for attr in ("src", "data-src", "href", "poster", "data-lazy-src", "data-bg", "data-settings"):
        for v in doc.xpath(f"//@{attr}"):
            found.add(v)
    for v in doc.xpath("//@srcset|//@data-srcset"):
        for part in v.split(","):
            if part.strip(): found.add(part.strip().split(" ")[0])
    # background images, elementor JSON settings, escaped URLs
    for m in re.findall(r"url\(['\"]?([^'\")]+)", html):
        found.add(m)
    for m in re.findall(r"https?:\\?/\\?/[^\s\"'<>]+", html):
        found.add(m.replace("\\/", "/"))
    assets, embeds = set(), set()
    for v in found:
        v = v.strip().replace("\\/", "/").replace("&amp;", "&")
        if not v or v.startswith(("data:", "#", "mailto:", "tel:", "javascript:")):
            continue
        u = urljoin(base, v)
        host = urlparse(u).netloc
        if re.search(r"(youtube\.com/(embed|watch)|youtu\.be/|vimeo\.com/\d|player\.vimeo|wistia|vidyard|loom\.com/(share|embed))", u):
            embeds.add(u.split("&")[0] if "youtube" in u else u)
        elif ASSET_EXT.search(urlparse(u).path) and (host.endswith(urlparse(base).netloc) or "wp-content" in u or "googleusercontent" in u or "fonts.gstatic" in u):
            assets.add(u)
    return assets, embeds


def asset_path(out, url):
    p = urlparse(url)
    path = unquote(p.path).lstrip("/") or "index"
    if p.query and not ASSET_EXT.search(path):
        path += "_" + hashlib.md5(p.query.encode()).hexdigest()[:8]
    host = p.netloc
    dest = out / "assets" / host / path
    return dest


def main():
    for site in SITES:
        out = ROOT / site
        (out / "html").mkdir(parents=True, exist_ok=True)
        (out / "text").mkdir(parents=True, exist_ok=True)
        print(f"\n===== {site}", flush=True)
        api = dump_api(site, out)
        print("api:", {k: len(v) for k, v in api.items()}, flush=True)

        urls = sitemap_urls(site)
        # add any API page/post links the sitemap missed
        for t in ("pages", "posts"):
            for it in api.get(t, []):
                if it.get("link"): urls.append(it["link"])
        urls = list(dict.fromkeys(urls))
        manifest, all_assets, all_embeds = {}, set(), set()
        for it in api.get("media", []):
            if it.get("source_url"): all_assets.add(it["source_url"])

        for url in urls:
            slug = slug_for(url)
            if SKIP_SLUGS.search(slug):
                continue
            html, _, final = get(url)
            if not html:
                print("  !! failed", url); continue
            (out / "html" / f"{slug}.html").write_text(html, encoding="utf-8")
            doc = lxml.html.fromstring(html)
            assets, embeds = collect_assets(html, doc, final)
            title = (doc.findtext(".//title") or "").strip()
            desc = (doc.xpath("//meta[@name='description']/@content") or [""])[0]
            md = f"<!-- source: {url} -->\n# PAGE TITLE: {title}\n_Meta description: {desc}_\n\n" + to_markdown(lxml.html.fromstring(html), final)
            (out / "text" / f"{slug}.md").write_text(md, encoding="utf-8")
            manifest[url] = {"slug": slug, "title": title, "final_url": final, "redirected": final.rstrip('/') != url.rstrip('/'),
                             "assets": sorted(assets), "embeds": sorted(embeds)}
            all_assets |= assets; all_embeds |= embeds
            print(f"  page {slug}: {len(assets)} assets, {len(embeds)} embeds{' (redirect->'+final+')' if manifest[url]['redirected'] else ''}", flush=True)

        # Download assets; also pull url()s out of downloaded CSS (fonts / bg images)
        queue, done = sorted(all_assets), set()
        while queue:
            u = queue.pop(0)
            if u in done: continue
            done.add(u)
            dest = asset_path(out, u)
            if dest.exists(): continue
            data, _, _ = get(u, binary=True)
            if data is None:
                print("  !! asset failed", u); continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            if dest.suffix.lower() == ".css":
                for m in re.findall(r"url\(['\"]?([^'\")]+)", data.decode("utf-8", "replace")):
                    if not m.startswith("data:"):
                        nu = urljoin(u, m)
                        if ASSET_EXT.search(urlparse(nu).path): queue.append(nu)
        print(f"  downloaded {len(done)} asset urls", flush=True)
        (out / "embeds.txt").write_text("\n".join(sorted(all_embeds)) + "\n", encoding="utf-8")
        (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
