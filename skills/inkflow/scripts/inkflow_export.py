#!/usr/bin/env python3
"""inkflow export — EPUB (stdlib), PDF (reportlab), DOCX (python-docx).

Export is gated in code: every planned chapter must exist, and each chapter
must carry a current (non-stale) passing review before an edition can be
produced. Missing optional renderers report UNAVAILABLE, never a fake pass.
"""
from __future__ import annotations

import json
import re
import zipfile
from html import escape
from pathlib import Path

from inkflow_store import (blocked, bump, check_revision, connect, content_sha,
                           envelope, load_input, need, now_iso, require_stage,
                           sha256_file, unavailable)

TRIMS_PT = {"6x9": (432, 648), "5x8": (360, 576), "5.5x8.5": (396, 612),
            "8.5x11": (612, 792), "5.25x8": (378, 576)}


def _current_chapters(conn):
    return conn.execute(
        "SELECT c.* FROM chapters c "
        "JOIN (SELECT id, MAX(revision) r FROM chapters GROUP BY id) m "
        "ON c.id=m.id AND c.revision=m.r ORDER BY c.id").fetchall()


def _review_gate(conn):
    """Return (problems, chapters). Every chapter needs a current pass."""
    chapters = _current_chapters(conn)
    if not chapters:
        return ["no chapters exist"], chapters
    current = content_sha(conn)
    problems = []
    for ch in chapters:
        row = conn.execute(
            "SELECT id FROM reviews WHERE target_kind='chapter' AND "
            "target_id=? AND result='pass' AND subject_sha=? LIMIT 1",
            (ch["id"], current)).fetchone()
        if not row:
            problems.append(f"chapter '{ch['id']}' lacks a current passing "
                            "review")
    return problems, chapters


def _md_to_blocks(text: str):
    """Tiny markdown subset: headings and paragraphs."""
    blocks = []
    paragraph: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        heading = re.match(r"^(#{1,3})\s+(.*)$", stripped)
        if heading:
            if paragraph:
                blocks.append(("p", " ".join(paragraph)))
                paragraph = []
            blocks.append((f"h{len(heading.group(1))}", heading.group(2)))
        elif not stripped:
            if paragraph:
                blocks.append(("p", " ".join(paragraph)))
                paragraph = []
        else:
            paragraph.append(stripped)
    if paragraph:
        blocks.append(("p", " ".join(paragraph)))
    return blocks


def _chapter_xhtml(chapter, lang: str) -> str:
    body = []
    for kind, text in _md_to_blocks(chapter["body"]):
        body.append(f"<{kind}>{escape(text)}</{kind}>")
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<!DOCTYPE html>\n'
        f'<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="{lang}">\n'
        f"<head><title>{escape(chapter['title'])}</title></head>\n"
        f"<body><section>\n" + "\n".join(body) + "\n</section></body>\n</html>\n")


def _write_epub(path: Path, title: str, author: str, lang: str, chapters):
    import uuid
    uid = uuid.uuid4().hex
    manifest_items, spine_items, nav_items = [], [], []
    files: dict[str, str] = {}
    for index, ch in enumerate(chapters, start=1):
        name = f"ch{index}.xhtml"
        files[f"OEBPS/{name}"] = _chapter_xhtml(ch, lang)
        manifest_items.append(
            f'<item id="{name}" href="{name}" '
            'media-type="application/xhtml+xml"/>')
        spine_items.append(f'<itemref idref="{name}"/>')
        nav_items.append(
            f'<li><a href="{name}">{escape(ch["title"])}</a></li>')
    files["mimetype"] = "application/epub+zip"
    files["META-INF/container.xml"] = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<container version="1.0" '
        'xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
        '<rootfiles><rootfile full-path="OEBPS/content.opf" '
        'media-type="application/oebps-package+xml"/></rootfiles>'
        "</container>")
    files["OEBPS/content.opf"] = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" '
        f'unique-identifier="uid" xml:lang="{lang}">'
        '<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f'<dc:identifier id="uid">urn:uuid:{uid}</dc:identifier>'
        f"<dc:title>{escape(title)}</dc:title>"
        f"<dc:creator>{escape(author)}</dc:creator>"
        f"<dc:language>{escape(lang)}</dc:language>"
        f'<meta property="dcterms:modified">{now_iso().replace("+00:00", "Z")}'
        "</meta></metadata>"
        f"<manifest>{''.join(manifest_items)}"
        '<item id="nav" href="nav.xhtml" '
        'media-type="application/xhtml+xml" properties="nav"/>'
        f"</manifest><spine>{''.join(spine_items)}</spine></package>")
    files["OEBPS/nav.xhtml"] = (
        '<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE html>\n'
        f'<html xmlns="http://www.w3.org/1999/xhtml" xml:lang="{lang}">'
        f"<head><title>{escape(title)}</title></head><body>"
        '<nav epub:type="toc" '
        'xmlns:epub="http://www.idpf.org/2007/ops"><ol>'
        + "".join(nav_items) + "</ol></nav></body></html>")
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("mimetype", files["mimetype"],
                    compress_type=zipfile.ZIP_STORED)
        for name, content in files.items():
            if name == "mimetype":
                continue
            zf.writestr(name, content, compress_type=zipfile.ZIP_DEFLATED)


def _write_pdf(path: Path, title: str, author: str, trim: str, chapters):
    try:
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import (PageBreak, Paragraph, SimpleDocTemplate,
                                        Spacer)
    except ImportError:
        return unavailable(
            "reportlab is not installed; run "
            "`pip install reportlab` and retry")
    width, height = TRIMS_PT.get(trim, TRIMS_PT["6x9"])
    doc = SimpleDocTemplate(str(path), pagesize=(width, height),
                            leftMargin=54, rightMargin=36,
                            topMargin=54, bottomMargin=54,
                            title=title, author=author)
    styles = getSampleStyleSheet()
    story = [Paragraph(escape(title), styles["Title"]),
             Paragraph(escape(author), styles["Italic"]), PageBreak()]
    for ch in chapters:
        story.append(Paragraph(escape(ch["title"]), styles["Heading1"]))
        story.append(Spacer(1, 12))
        for kind, text in _md_to_blocks(ch["body"]):
            style = styles["Heading2"] if kind.startswith("h") \
                else styles["BodyText"]
            story.append(Paragraph(escape(text), style))
            story.append(Spacer(1, 6))
        story.append(PageBreak())
    doc.build(story)
    return None


def _write_docx(path: Path, title: str, author: str, chapters):
    try:
        import docx
    except ImportError:
        return unavailable(
            "python-docx is not installed; run "
            "`pip install python-docx` and retry")
    document = docx.Document()
    document.add_heading(title, 0)
    document.add_paragraph(author)
    for ch in chapters:
        document.add_page_break()
        document.add_heading(ch["title"], 1)
        for kind, text in _md_to_blocks(ch["body"]):
            if kind.startswith("h"):
                document.add_heading(text, 2)
            else:
                document.add_paragraph(text)
    document.save(str(path))
    return None


def op_export(args):
    data = load_input(args)
    missing = need(data, "id", "format")
    if missing:
        return blocked(missing)
    if data["format"] not in {"epub", "pdf", "docx"}:
        return envelope("ERROR", error="format must be epub, pdf or docx")
    conn = connect(args.workspace)
    gate = require_stage(conn, "draft")
    if gate:
        return gate
    conflict = check_revision(conn, data.get("expected_revision"))
    if conflict:
        return conflict
    problems, chapters = _review_gate(conn)
    if problems:
        return blocked(["reviews"], problems=problems,
                       message="Export is gated on a current passing review "
                               "for every chapter.")
    plan = conn.execute(
        "SELECT payload FROM plans ORDER BY revision DESC LIMIT 1").fetchone()
    meta = json.loads(plan["payload"]) if plan else {}
    title, author = meta.get("title", "Untitled"), meta.get("author", "")
    lang = meta.get("language", "en")
    trim = data.get("trim", "6x9")
    out_dir = Path(args.workspace) / "editions"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{data['id']}.{data['format']}"
    if path.exists():
        return envelope("ERROR", error=f"destination exists: {path.name}",
                        hint="Pick a new edition id; exports never overwrite.")
    if data["format"] == "epub":
        _write_epub(path, title, author, lang, chapters)
    elif data["format"] == "pdf":
        failure = _write_pdf(path, title, author, trim, chapters)
        if failure:
            return failure
    else:
        failure = _write_docx(path, title, author, chapters)
        if failure:
            return failure
    digest = sha256_file(path)
    source = content_sha(conn)
    conn.execute(
        "INSERT INTO editions(id,format,path,sha256,source_sha,created_at) "
        "VALUES (?,?,?,?,?,?)",
        (data["id"], data["format"], str(path), digest, source, now_iso()))
    new_revision = bump(conn, stage="produce")
    return envelope(edition_id=data["id"], format=data["format"],
                    path=str(path), sha256=digest, source_sha=source,
                    revision=new_revision,
                    next="Validate externally (EPUBCheck / retailer preview), "
                         "then `publish prepare`.")


OPS = {"export": op_export}
