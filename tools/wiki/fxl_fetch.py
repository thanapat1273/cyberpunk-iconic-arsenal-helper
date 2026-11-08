"""Fetch Fextralife iconic weapon pages and their location images.

usage: python -I tools/wiki/fxl_fetch.py <project-root> [--only name1,name2]

Writes, under <root>/data/wiki/fextralife/:
  pages/<id>.html      raw page (untrusted; not committed)
  img/<id>__<n>.<ext>  content images from the page (full size where available)
  extract.json         per weapon: url, how-to-get text, location-ish text, image list
One request at a time with a pause between, an honest client name, and it stops on 403/429.
"""
import html, json, os, re, sys, time, unicodedata, urllib.error, urllib.parse, urllib.request

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.abspath(sys.argv[1])
ONLY = set()
if "--only" in sys.argv:
    ONLY = {s.strip().lower() for s in sys.argv[sys.argv.index("--only") + 1].split(",")}
BASE = "https://cyberpunk2077.wiki.fextralife.com"
UA = "IconicArsenal-personal-research/1.0 (fan checklist page; low-rate)"
OUT = os.path.join(ROOT, "data", "wiki", "fextralife")
PAGES, IMGS = os.path.join(OUT, "pages"), os.path.join(OUT, "img")
os.makedirs(PAGES, exist_ok=True); os.makedirs(IMGS, exist_ok=True)
PAUSE = 0.8


class Blocked(Exception):
    pass


def get(url, binary=False):
    time.sleep(PAUSE)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read()
            return data if binary else data.decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        if e.code in (403, 429, 503):
            raise Blocked(f"{e.code} on {url}")
        if e.code == 404:
            return None
        raise


def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\(.*?\)", "", s)             # "Mox (Weapon)", "Breakthrough (Iconic Weapon)"
    return re.sub(r"[^a-z0-9]", "", s)


def text_of(fragment):
    t = re.sub(r"<script.*?</script>|<style.*?</style>", "", fragment, flags=re.S)
    t = re.sub(r"<(br|/p|/li|/h\d|/tr|/div|/td)[^>]*>", "\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", "", t))
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", t)).strip()


def content_block(page):
    i = page.find('id="wiki-content-block"')
    body = page[i:] if i >= 0 else page
    j = body.find("Retrieved from")
    return body[:j] if j >= 0 else body


def sections(block):
    """Split the content block at h2/h3/h4 headings: [(heading, html, start offset)]."""
    parts, last, head = [], 0, "(top)"
    for m in re.finditer(r"<h([234])[^>]*>(.*?)</h\1>", block, re.S):
        parts.append((head, block[last:m.start()], last))
        head, last = text_of(m.group(2)), m.end()
    parts.append((head, block[last:], last))
    return parts


SKIP_IMG = re.compile(r"(logo|icon|money|weight|_30px|_40px|fx-|valnet|google|placeholder)", re.I)


def full_size(src):
    # .../file/cyberpunk2077/thumb/9/97/Name.png/250px-Name.png -> .../file/cyberpunk2077/9/97/Name.png
    m = re.match(r"(https://static\d\.fextralifeimages\.com/file/cyberpunk2077)/thumb/(\w/\w\w/[^/]+)/\d+px-[^/]+$", src)
    return f"{m.group(1)}/{m.group(2)}" if m else src


def images(block, first_is_infobox=True):
    out, seen = [], set()
    for m in re.finditer(r"<img[^>]+>", block):
        tag = m.group(0)
        src = (re.search(r'\ssrc="([^"]+)"', tag) or [None, None])[1]
        if not src or "fextralifeimages.com/file/cyberpunk2077" not in src or SKIP_IMG.search(src.rsplit("/", 1)[-1]):
            continue
        w = re.search(r'width="(\d+)"', tag)
        if w and int(w.group(1)) < 120:
            continue
        full = full_size(src)
        if full in seen:
            continue
        seen.add(full)
        alt = html.unescape((re.search(r'alt="([^"]*)"', tag) or [None, ""])[1])
        out.append({"src": full, "thumb": src, "alt": alt, "pos": m.start()})
    return out


def main():
    weapons = json.load(open(os.path.join(ROOT, "weapons.json"), encoding="utf-8"))
    weapons = weapons["weapons"] if isinstance(weapons, dict) else weapons
    ours = {norm(w["name"]): w for w in weapons}

    listing = get(BASE + "/Iconic_Weapons")
    block = content_block(listing)
    links = {}
    for m in re.finditer(r'<a href="(/[^"#?:]+)" title="([^"]+)"', block):
        links.setdefault(norm(html.unescape(m.group(2))), (m.group(1), html.unescape(m.group(2))))
    print("listed on Fextralife:", len(links))

    todo, theirs_only = [], []
    for k, (href, title) in links.items():
        if k in ours:
            todo.append((ours[k], href))
        else:
            theirs_only.append(title)
    listed = {w["id"] for w, _ in todo}
    for w in weapons:                       # not on the list page: try the usual page name
        if w["id"] not in listed:
            todo.append((w, "/" + urllib.parse.quote(w["name"].replace(" ", "_"), safe="/_'-:()")))
    if ONLY:
        todo = [t for t in todo if t[0]["name"].lower() in ONLY or t[0]["id"] in ONLY]

    path = os.path.join(OUT, "extract.json")
    result = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    for n, (w, href) in enumerate(todo, 1):
        url = BASE + href
        try:
            page = get(url)
        except Blocked as e:
            print("STOPPED, the site refused:", e); break
        if page is None:
            result[w["id"]] = {"name": w["name"], "url": url, "missing": True}
            print(f"[{n}/{len(todo)}] {w['name']}: no page"); continue
        open(os.path.join(PAGES, w["id"] + ".html"), "w", encoding="utf-8").write(page)
        block = content_block(page)
        secs = sections(block)
        want = [(h, text_of(s)) for h, s, _ in secs if re.search(r"how to get|location|where|obtain|acquire|find", h, re.I)]
        imgs = images(block)
        for i, im in enumerate(imgs):
            ext = os.path.splitext(urllib.parse.urlparse(im["src"]).path)[1].lower() or ".png"
            fn = f"{w['id']}__{i}{ext}"
            fp = os.path.join(IMGS, fn)
            if not os.path.exists(fp):
                try:
                    data = get(im["src"], binary=True) or (get(im["thumb"], binary=True) if im["thumb"] != im["src"] else None)
                except Blocked as e:
                    print("STOPPED, the site refused:", e); data = None
                if data:
                    open(fp, "wb").write(data)
            im["file"] = fn if os.path.exists(fp) else None
            im["section"] = [h for h, _, start in secs if start <= im["pos"]][-1]   # heading the image sits under
            del im["pos"]
        result[w["id"]] = {"name": w["name"], "url": url, "title": text_of(re.search(r"<title>(.*?)</title>", page, re.S).group(1)) if "<title>" in page else "",
                           "sections": want, "images": imgs}
        print(f"[{n}/{len(todo)}] {w['name']}: {len(want)} location sections, {len(imgs)} images")
        json.dump(result, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(result, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("only on Fextralife's list:", ", ".join(theirs_only) or "none")
    print("saved", path)


if __name__ == "__main__":
    main()
