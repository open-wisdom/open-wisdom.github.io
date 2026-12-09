#!/usr/bin/env python3
"""Build the Open Wisdom site from the seeds repository.

    python3 build.py --seeds ../seeds --out _site

Words live in the seeds (pages) and site.toml (everything around them).
"""
import argparse
import calendar
import html
import posixpath
import re
import shutil
import time
import tomllib
from pathlib import Path

from markdown_it import MarkdownIt
from markdown_it.token import Token
from PIL import Image

HERE = Path(__file__).parent
SITE = tomllib.loads((HERE / "site.toml").read_text())
TEMPLATE = (HERE / "template.html").read_text()
md = MarkdownIt("commonmark")


def moon_phase():
    synodic = 29.530588853
    known_new = calendar.timegm((2000, 1, 6, 18, 14, 0)) / 86400
    age = (time.time() / 86400 - known_new) % synodic
    return f"{min(28, int(age / synodic * 28) + 1):02d}"


def out_path(src):
    return "index.html" if src == "README.md" else src[:-3] + ".html"


def url_for(out):
    if out == "index.html":
        return "/"
    return "/" + (out[: -len("index.html")] if out.endswith("/index.html") else out)


def strip_footer(text):
    """Drop the trailing `---` + nav-links line; the site nav replaces it."""
    lines = text.rstrip().split("\n")
    if lines and lines[-1].startswith("[Home]"):
        lines.pop()
        while lines and not lines[-1].strip():
            lines.pop()
        if lines and lines[-1].strip() == "---":
            lines.pop()
    return "\n".join(lines) + "\n"


def plain(inline_html):
    return html.unescape(re.sub(r"<[^>]+>", "", inline_html)).strip()


def drop_sections(tokens, names):
    """Leave out the sections whose heading is in names, up to the next heading at the same level or above."""
    out, skip = [], None
    for i, t in enumerate(tokens):
        if t.type == "heading_open":
            if skip and t.tag <= skip:
                skip = None
            if not skip and tokens[i + 1].content.strip() in names:
                skip = t.tag
        if not skip:
            out.append(t)
    return out


class Page:
    def __init__(self, seeds, src, images):
        self.src = src
        self.out = out_path(src)
        self.url = url_for(self.out)
        self.section = src.split("/")[0] if "/" in src else ""
        tokens = drop_sections(md.parse(strip_footer((seeds / src).read_text())), SITE.get("hide", {}).get(src, []))

        self.title = None
        if tokens and tokens[0].type == "heading_open" and tokens[0].tag == "h1":
            self.title = md.renderInline(tokens[1].content).strip()
            tokens = tokens[3:]

        for i, t in enumerate(tokens):
            if t.type in ("heading_open", "heading_close"):
                t.tag = "h%d" % min(int(t.tag[1]) + 1, 4)
            if t.type == "inline":
                for c in t.children or []:
                    if c.type == "link_open":
                        c.attrSet("href", self.rewrite(c.attrGet("href"), images, link=True))
                    if c.type == "image":
                        c.attrSet("src", self.rewrite(c.attrGet("src"), images, link=False))
            if t.type == "bullet_list_open":
                self.mark_terms(tokens, i)

        first = next((i for i, t in enumerate(tokens) if t.type == "paragraph_open"), None)
        texts = [plain(md.renderInline(tokens[i + 1].content)) for i, t in enumerate(tokens) if t.type == "paragraph_open"]
        self.summary = next((t for t in texts if t.strip()), "")
        if first == 0 and len(texts[0]) < 240:
            tokens[0].attrSet("class", "lede")
        self.body = md.renderer.render(tokens, md.options, {})

    def rewrite(self, ref, images, link):
        if re.match(r"^[a-z]+:|^#", ref):
            return ref
        path, _, frag = ref.partition("#")
        target = path[1:] if path.startswith("/") else posixpath.normpath(posixpath.join(posixpath.dirname(self.src), path))
        if link and target.endswith(".md"):
            new = url_for(out_path(target))
        elif not link:
            new = "/" + images.setdefault(target, re.sub(r"\.png$", ".jpg", target, flags=re.I))
        else:
            new = "/" + target
        return new + ("#" + frag if frag else "")

    @staticmethod
    def mark_terms(tokens, start):
        """A list whose items all read `**Term**: description` (or `[Term](link): ...`)
        shows each as term · description on one line."""
        level, items, i = tokens[start].level, [], start + 1
        while tokens[i].type != "bullet_list_close" or tokens[i].level != level:
            if tokens[i].type == "inline" and tokens[i].level == level + 3:
                items.append(tokens[i])
            i += 1

        def colon_after_term(t):
            kids = [c for c in t.children or [] if not (c.type == "text" and not c.content)]
            if not kids or kids[0].type not in ("strong_open", "link_open"):
                return None
            close = kids[0].type.replace("_open", "_close")
            end = next((j for j, c in enumerate(kids) if c.type == close), None)
            if end is None or end + 1 >= len(kids) or kids[end + 1].type != "text":
                return None
            return kids[end + 1] if kids[end + 1].content.startswith(":") else None

        found = [colon_after_term(t) for t in items]
        if items and all(found):
            tokens[start].attrSet("class", "terms")
            for text_token, t in zip(found, items):
                text_token.content = re.sub(r"^:\s*", "", text_token.content)
                sep = Token("html_inline", "", 0)
                sep.content = '<span class="sep">·</span>'
                t.children.insert(t.children.index(text_token), sep)


def nav_html(current):
    links = []
    for item in SITE["nav"]:
        cur = ' aria-current="page"' if current.startswith(item["match"]) else ""
        links.append(f'<a href="{item["href"]}"{cur}>{html.escape(item["label"])}</a>')
    return "".join(links)


def render(out_dir, out, *, title, eyebrow, body, description, source, kind="", phase):
    """The wordmark names the site and the nav marks the section, so pages repeat neither."""
    page_title = f'{plain(title)} · {SITE["title"]}' if title else SITE["title"]
    header = ""
    if eyebrow:
        header += f'<p class="eyebrow settle">{html.escape(eyebrow)}</p>\n'
    url = "/" + re.sub(r"(^|/)index\.html$", r"\1", out)
    in_nav = any(i["href"] == url and i["label"].lower() == plain(title or "").lower() for i in SITE["nav"])
    if title and not in_nav:
        header += f'<h1 class="settle d1">{title}</h1>'
    source_href = f'{SITE["seeds_repo"]}/blob/main/{source}' if source else SITE["seeds_repo"]
    values = {
        "page_title": html.escape(page_title),
        "description": html.escape(description[:200], quote=True),
        "site_title": html.escape(SITE["title"]),
        "nav": nav_html(out),
        "header": header,
        "kind": kind,
        "body": body,
        "phase": phase,
        "support": html.escape(SITE["support"]),
        "substack": SITE["substack"],
        "source": html.escape(SITE["source"]),
        "source_href": source_href,
    }
    text = re.sub(r"\{(\w+)\}", lambda m: values[m.group(1)] if m.group(1) in values else m.group(0), TEMPLATE)
    dest = out_dir / out
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text)


def first_sentence(text):
    m = re.match(r"^(.+?[.!?:])(\s|$)", text)
    return m.group(1) if m else text


def section_order(key, page):
    order = SITE["sections"].get(key, {}).get("order", [])
    stem = Path(page.src).stem
    return (order.index(stem) if stem in order else len(order), stem)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", default="../seeds")
    ap.add_argument("--out", default="_site")
    args = ap.parse_args()
    seeds, out_dir = Path(args.seeds), Path(args.out)

    if out_dir.exists():
        shutil.rmtree(out_dir)
    shutil.copytree(HERE / "assets", out_dir / "assets")
    phase = moon_phase()

    sources = sorted(
        p.relative_to(seeds).as_posix()
        for p in seeds.rglob("*.md")
        if not any(part.startswith(".") for part in p.relative_to(seeds).parts) and p.name != "AGENTS.md"
    )
    images = {}
    pages = [Page(seeds, s, images) for s in sources]

    for p in pages:
        sec = SITE["sections"].get(p.section, {"label": p.section.title()})
        home = p.src == "README.md"
        render(
            out_dir, p.out,
            title=None if home else p.title or html.escape(Path(p.src).stem.replace("-", " ").capitalize()),
            eyebrow=SITE["home_eyebrow"] if home else None,
            body=p.body, description=SITE["home_eyebrow"] if home else p.summary, source=p.src,
            kind="home" if home else "", phase=phase,
        )

    for key, sec in SITE["sections"].items():
        members = sorted((p for p in pages if p.section == key and key), key=lambda p: section_order(key, p))
        if not members:
            continue
        cards = "\n".join(
            f'<a class="card" href="{p.url}"><h2>{p.title or html.escape(Path(p.src).stem)}</h2>'
            f'<p>{html.escape(first_sentence(p.summary))}</p></a>'
            for p in members
        )
        render(
            out_dir, f"{key}/index.html",
            title=html.escape(sec["label"]), eyebrow=None,
            body=(f'<p class="lede">{html.escape(sec["blurb"])}</p>\n' if sec.get("blurb") else "") + f'<div class="cards">{cards}</div>',
            description=sec.get("blurb", ""), source=None, phase=phase,
        )

    render(
        out_dir, "404.html",
        title=html.escape(SITE["not_found_title"]), eyebrow=None,
        body=f'<p class="lede">{html.escape(SITE["not_found_text"])}</p><p><a href="/">{html.escape(SITE["not_found_link"])}</a></p>',
        description=SITE["not_found_text"], source=None, phase=phase,
    )

    for src, dest in images.items():
        target = out_dir / dest
        target.parent.mkdir(parents=True, exist_ok=True)
        if dest.lower().endswith(".gif"):
            shutil.copyfile(seeds / src, target)
            continue
        with Image.open(seeds / src) as im:
            im.thumbnail((1200, 1200))
            if dest.lower().endswith(".jpg"):
                im.convert("RGB").save(target, quality=85, optimize=True, progressive=True)
            else:
                im.save(target)

    print(f"{len(pages)} pages, {len(images)} images, moon {phase} -> {out_dir}")


if __name__ == "__main__":
    main()
