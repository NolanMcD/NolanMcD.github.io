"""Render editable screenplay sources and verify the Jekyll publication."""

import argparse
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from reportlab.lib.pagesizes import letter
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas


ROOT = Path(__file__).resolve().parents[1]
SOURCES = ROOT / "screenplays"
FONT = "Courier Prime"
SIZE = 12
LEADING = 12
TOP = 710
BOTTOM = 72
LEFT = 108
RIGHT = 540
# Positions measured from the physical left edge of US Letter.
POSITIONS = {
    "action": (LEFT, RIGHT),
    "scene": (LEFT, RIGHT),
    "cue": (266, RIGHT),
    "dialogue": (180, 432),
    "paren": (223, 396),
    "left": (LEFT, RIGHT),
    "right": (LEFT, RIGHT),
    "center": (LEFT, RIGHT),
}
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def read_source(path):
    lines = path.read_text(encoding="utf-8").splitlines()
    metadata = {"title": [], "credit": [], "subtitle": []}
    blocks = []
    for number, line in enumerate(lines, 1):
        if not line.strip():
            continue
        kind, sep, value = line.partition(": ")
        if kind in metadata and not blocks and sep and value.strip():
            metadata[kind].append(value.strip())
        elif kind == "break" and line == "break":
            blocks.append((kind, ""))
        elif kind in (*POSITIONS, "image", "note") and sep and value.strip():
            blocks.append((kind, value.strip()))
        elif line.startswith("  ") and blocks and blocks[-1][0] in POSITIONS:
            kind, preceding = blocks[-1]
            blocks[-1] = kind, preceding + "\n" + line.strip()
        else:
            raise ValueError(f"{path}:{number}: invalid screenplay line")
    if len(metadata["title"]) != 1:
        raise ValueError(f"{path}: expected exactly one title")
    return metadata, [(kind, value) for kind, value in blocks if kind != "note"]


def wrap(text, width):
    def measure(value):
        return pdfmetrics.stringWidth(value, FONT, SIZE)

    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split():
            candidate = f"{line} {word}" if line else word
            if measure(candidate) <= width:
                line = candidate
                continue
            if line:
                yield line
            while measure(word) > width:
                limit = int(width / measure("M"))
                yield word[:limit]
                word = word[limit:]
            line = word
        yield line


class ScreenplayPDF:
    def __init__(self, output, source, metadata):
        self.pdf = canvas.Canvas(str(output), pagesize=letter, invariant=True)
        self.source = source
        self.pdf.setTitle(metadata["title"][0])
        self.page = 0
        self.in_scene = False
        self.y = 474
        for line in [metadata["title"][0].upper(), *metadata["subtitle"]]:
            for row in self.rows("center", line):
                self.draw(*row)
        self.y -= LEADING * 2
        for line in metadata["credit"]:
            for row in self.rows("center", line):
                self.draw(*row)

    def new_page(self):
        if self.in_scene:
            self.pdf.setFont(FONT, SIZE)
            self.pdf.drawRightString(RIGHT, BOTTOM - 2 * LEADING, "(CONTINUED)")
        self.pdf.showPage()
        self.page += 1
        self.pdf.setFont(FONT, SIZE)
        if self.page > 1:
            self.pdf.drawRightString(RIGHT, 749, f"{self.page}.")
        if self.in_scene:
            self.pdf.drawString(LEFT, TOP + 2 * LEADING, "CONTINUED:")
        self.y = TOP

    def draw(self, kind, text):
        left, right = POSITIONS[kind]
        self.pdf.setFont(FONT, SIZE)
        if kind == "right":
            self.pdf.drawRightString(right, self.y, text)
        elif kind == "center":
            self.pdf.drawCentredString((left + right) / 2, self.y, text)
        else:
            self.pdf.drawString(left, self.y, text)
        self.y -= LEADING

    def rows(self, kind, value):
        left, right = POSITIONS[kind]
        if kind in {"scene", "cue", "left", "right"}:
            value = value.upper()
        return [(kind, line) for line in wrap(value, right - left)]

    def room(self):
        return max(0, int((self.y - BOTTOM) // LEADING) + 1)

    def paragraph(self, rows, keep_next=0):
        minimum = len(rows) + keep_next if keep_next else min(len(rows), 2)
        if self.room() < minimum:
            self.new_page()
        if self.y != TOP and len(rows) == self.room() + 1:
            # Don't leave a single line of a paragraph on the next page.
            self.new_page()
        for row in rows:
            if not self.room():
                self.new_page()
            self.draw(*row)

    def dialogue(self, cue, rows):
        cue_rows = self.rows("cue", cue)
        opening = next((i + 1 for i, row in enumerate(rows) if row[0] == "dialogue"), len(rows))
        minimum = min(len(rows), max(opening, 2) + 1)
        if self.room() < len(cue_rows) + minimum:
            self.new_page()
        for row in cue_rows:
            self.draw(*row)
        while len(rows) > self.room():
            # Reserve a line for (MORE) and keep parentheticals with what follows.
            limit = self.room() - 1
            if len(rows) - limit == 1 and limit > 2 and rows[limit - 2][0] == "dialogue":
                # Leave two spoken lines on the next page when possible.
                limit -= 1
            while limit > 0 and rows[limit - 1][0] == "paren":
                limit -= 1
            if limit <= 0:
                raise ValueError(f"{self.source}: cannot paginate dialogue for {cue}")
            for row in rows[:limit]:
                self.draw(*row)
            self.draw("cue", "(MORE)")
            self.new_page()
            rows = rows[limit:]
            continued = cue if re.search(r"\(CONT[’']D\)$", cue, re.I) else f"{cue} (CONT'D)"
            for row in self.rows("cue", continued):
                self.draw(*row)
        for row in rows:
            self.draw(*row)

    def image(self, name):
        if Path(name).name != name:
            raise ValueError(f"{self.source}: image must be a sibling file: {name}")
        image = ImageReader(str(self.source.parent / self.source.stem / name))
        width, height = image.getSize()
        scale = min((RIGHT - LEFT) / width, 300 / height)
        width, height = width * scale, height * scale
        if self.y - height < BOTTOM:
            self.new_page()
        self.pdf.drawImage(image, (LEFT + RIGHT - width) / 2, self.y - height,
                           width, height, mask="auto")
        self.y -= height

    def render(self, blocks):
        if blocks:
            self.new_page()
        i = 0
        while i < len(blocks):
            kind, value = blocks[i]
            i += 1
            if kind == "break":
                if i < len(blocks) and self.y != TOP:
                    if blocks[i][0] == "scene":
                        self.in_scene = False
                    self.new_page()
                continue
            if kind == "image":
                self.image(value)
            elif kind == "cue":
                rows = []
                while i < len(blocks) and blocks[i][0] in {"dialogue", "paren"}:
                    rows.extend(self.rows(*blocks[i]))
                    i += 1
                self.dialogue(value, rows)
            else:
                rows = self.rows(kind, value)
                # Keep scene headings with the next beat, including a speaker's opening.
                keep_next = 0
                if kind == "scene" and i < len(blocks) and blocks[i][0] in POSITIONS:
                    following = blocks[i][0]
                    keep_next = min(2, len(self.rows(*blocks[i])))
                    if following == "cue":
                        j = i + 1
                        while j < len(blocks) and blocks[j][0] == "paren":
                            keep_next += len(self.rows(*blocks[j]))
                            j += 1
                        if j < len(blocks) and blocks[j][0] == "dialogue":
                            keep_next += min(3, len(self.rows(*blocks[j])))
                if kind == "scene":
                    self.in_scene = False
                self.paragraph(rows, keep_next)
                if kind == "scene":
                    self.in_scene = True
                elif kind == "right":
                    self.in_scene = False
            self.y -= LEADING
        self.pdf.save()


def render(source, output):
    metadata, blocks = read_source(source)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as scratch:
        pdf = Path(scratch) / output.name
        ScreenplayPDF(pdf, source, metadata).render(blocks)
        pdf.replace(output)


def publish(site, sources):
    index = (site / "screenplays/index.html").read_text(encoding="utf-8")
    pages = {page.parent.name: page for page in (site / "screenplays").glob("*/index.html")}
    if set(pages) != set(sources):
        raise ValueError(f"Source/page mismatch: {sorted(set(pages) ^ set(sources))}")
    for slug, page in sorted(pages.items()):
        if f"/screenplays/{slug}/" not in index:
            raise ValueError(f"{slug}: detail page is missing from the screenplay index")
        html = page.read_text(encoding="utf-8")
        legacy = f"assets/screenplays/{slug}.pdf"
        generated = f"assets/screenplays/generated/{slug}.pdf"
        if f"/{generated}\"" in html:
            render(sources[slug], site / generated)
        elif f"/{legacy}\"" not in html or not (site / legacy).is_file():
            raise ValueError(f"{slug}: no valid screenplay PDF link on {page}")
    print(f"Verified {len(pages)} screenplay detail pages and PDF links.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--site", type=Path, help="populate and verify a built Jekyll site")
    mode.add_argument("--preview", metavar="SLUG", help="render a single source, including legacy titles")
    parser.add_argument("--output", type=Path, help="override the preview path")
    args = parser.parse_args()
    if args.output and not args.preview:
        parser.error("--output requires --preview")
    sources = {}
    for path in sorted(SOURCES.glob("*/*.screenplay")):
        if not SLUG.fullmatch(path.stem) or path.stem in sources:
            parser.error(f"invalid or duplicate slug: {path}")
        sources[path.stem] = path
    pdfmetrics.registerFont(TTFont(FONT, str(ROOT / "tools/screenplay-fonts/CourierPrime-Regular.ttf")))
    if args.site:
        publish(args.site, sources)
    elif args.preview in sources:
        output = args.output or ROOT / "tmp/screenplay-previews" / f"{args.preview}.pdf"
        render(sources[args.preview], output)
        print(output)
    else:
        parser.error(f"unknown screenplay: {args.preview}")


if __name__ == "__main__":
    main()
