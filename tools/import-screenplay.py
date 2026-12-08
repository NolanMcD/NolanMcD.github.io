"""Import a screenplay-style Word document without rewriting its text."""

import argparse
import re
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree as ET
from zipfile import ZipFile


NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
}
SCENE = re.compile(r"^(?:(?:INT|EXT)[./\s–—-]|I/E[.\s])", re.I)
TRANSITION = re.compile(r"^(?:.*\bTO|FADE (?:IN|OUT|TO BLACK)|CUT TO BLACK)[:.]?$", re.I)
PAGE_CUE = re.compile(r"^[\[(]\s*(?:MORE|CONT(?:[’']?D)?\.?)\s*[)\]]$", re.I)


def attribute(node, path, key, ns="w"):
    child = node.find(path, NS)
    return child.get(f"{{{NS[ns]}}}{key}", "") if child is not None else ""


def text(paragraph):
    pieces = []
    for item in paragraph.iter():
        tag = item.tag.removeprefix(f"{{{NS['w']}}}")
        if tag == "t":
            pieces.append(item.text or "")
        elif tag == "tab":
            pieces.append(" ")
        elif tag == "br" and not item.get(f"{{{NS['w']}}}type"):
            pieces.append("\n")
    return "\n".join(line.strip() for line in "".join(pieces).splitlines() if line.strip())


def import_docx(document, output):
    with ZipFile(document) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))
        relationships = ET.fromstring(archive.read("word/_rels/document.xml.rels"))
        media = {rel.attrib["Id"]: rel.attrib["Target"] for rel in relationships
                 if rel.attrib["Type"].endswith("/image")}
        if root.findall(".//w:tbl", NS) or root.findall(".//w:ins", NS) or root.findall(".//w:del", NS):
            raise ValueError("Review tables or tracked changes before importing this document.")
        header = [f"title: {document.stem}"]
        blocks = []
        images = {}
        title_page = True
        for paragraph in root.findall(".//w:body/w:p", NS):
            value = text(paragraph)
            style = attribute(paragraph, "w:pPr/w:pStyle", "val")
            alignment = attribute(paragraph, "w:pPr/w:jc", "val")
            indent = attribute(paragraph, "w:pPr/w:ind", "left")
            if style == "CompanyInformation":
                continue
            if title_page and value:
                if style == "Title" or value.casefold() == document.stem.casefold():
                    continue
                if style in {"Author", "Subtitle"} and paragraph.find("w:pPr/w:numPr", NS) is None:
                    header.append(f"credit: {value}")
                    continue
                if value == "Modern Adaptation":
                    header.append(f"subtitle: {value}")
                    continue
                title_page = False
            if value and not (style == "MORE" and PAGE_CUE.fullmatch(value)):
                if style == "CharacterName":
                    kind = "cue"
                elif style == "Dialogue" and indent != "0":
                    kind = "paren" if value.startswith("(") and value.endswith(")") else "dialogue"
                elif style == "FadeInActionSceneSetting" and SCENE.match(value):
                    kind = "scene"
                elif value.casefold() == "fade in:":
                    kind = "left"
                    if blocks and blocks[0] == ("center", "Cast") and all(
                        previous_kind in {"center", "action", "image"} for previous_kind, _ in blocks
                    ):
                        blocks.append(("break", ""))
                elif style == "FadeOut" or (style == "Transition" and alignment != "left"
                                             and TRANSITION.fullmatch(value)):
                    kind = "right"
                elif alignment == "center" or style in {"TheEnd", "MORE", "Subtitle"}:
                    kind = "center"
                elif paragraph.find("w:pPr/w:numPr", NS) is not None:
                    kind = "action"
                    value = ("- " if style == "ListParagraph" else "") + value
                else:
                    kind = "action"
                indent_lines = value.replace("\n", "\n  ")
                blocks.append((kind, indent_lines))
            for blip in paragraph.findall(".//a:blip", NS):
                target = media[blip.attrib[f"{{{NS['r']}}}embed"]]
                suffix = PurePosixPath(target).suffix.lower()
                name = f"reference-{len(images) + 1:02d}{suffix}"
                images[name] = archive.read(f"word/{target}")
                blocks.append(("image", name))

    chunks = ["\n".join(header)]
    for kind, value in blocks:
        if kind == "break":
            chunks.append("break")
        elif kind in {"dialogue", "paren"} and chunks[-1].startswith("cue: "):
            chunks[-1] += f"\n{kind}: {value}"
        else:
            chunks.append(f"{kind}: {value}")
    output.parent.mkdir(parents=True, exist_ok=True)
    if images:
        directory = output.parent / output.stem
        directory.mkdir(exist_ok=True)
        for name, data in images.items():
            (directory / name).write_bytes(data)
    output.write_text("\n\n".join(chunks) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("document", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error(f"will not overwrite {args.output}")
    import_docx(args.document, args.output)


if __name__ == "__main__":
    main()
