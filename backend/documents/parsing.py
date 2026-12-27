"""Offsets count Python Unicode code points in the immutable extracted text."""
import re
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from docx import Document as WordDocument
from docx.table import Table
from pypdf import PdfReader

MAX_BYTES = 5 * 1024 * 1024
MAX_TEXT = 300_000
VERSION = "extract-v2"
MIME = {
    ".txt": "text/plain",
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


class InvalidDocument(ValueError):
    pass


def validate(name, data, content_type=None):
    ext = Path(name).suffix.lower()
    if ext not in MIME:
        raise InvalidDocument("Choose a PDF, DOCX or UTF-8 TXT file.")
    if not 0 < len(data) <= MAX_BYTES:
        raise InvalidDocument("File must be nonempty and at most 5 MiB.")
    if content_type and content_type.split(";")[0].strip().lower() != MIME[ext]:
        raise InvalidDocument("Content type does not match the file extension.")
    magic = ".pdf" if data.startswith(b"%PDF-") else ".docx" if data.startswith(b"PK\x03\x04") else ".txt"
    if ext != magic:
        raise InvalidDocument("File signature does not match the extension.")
    return ext


def parts(ext, data):
    if ext == ".txt":
        try:
            yield None, data.decode("utf-8-sig"), False
        except UnicodeDecodeError:
            raise InvalidDocument("TXT must be UTF-8.") from None
    elif ext == ".pdf":
        pdf = PdfReader(BytesIO(data))
        if pdf.is_encrypted:
            raise InvalidDocument("Encrypted PDFs are unsupported.")
        if len(pdf.pages) > 100:
            raise InvalidDocument("PDF exceeds 100 pages.")
        for page, obj in enumerate(pdf.pages, 1):
            text = obj.extract_text() or ""
            if not text.strip():
                raise InvalidDocument(f"Page {page} has no extractable text. Scanned or blank pages are unsupported.")
            yield page, text, False
    else:
        with ZipFile(BytesIO(data)) as archive:
            files = archive.infolist()
            if len(files) > 1000 or sum(f.file_size for f in files) > 25 * 1024 * 1024:
                raise InvalidDocument("DOCX exceeds safe expansion limits.")
            if "word/document.xml" not in archive.namelist() or any(
                f.flag_bits & 1 or f.filename.lower().endswith("vbaproject.bin") for f in files
            ):
                raise InvalidDocument("Expected an unencrypted, macro-free DOCX.")
        for item in WordDocument(BytesIO(data)).iter_inner_content():
            if isinstance(item, Table):
                for row in item.rows:
                    yield None, "\t".join(c.text for c in row.cells), False
            else:
                yield None, item.text, item.style.name.startswith("Heading")


def extract(ext, data):
    """Join pages or Word paragraphs with explicit separators, retaining all whitespace."""
    chunks, blocks, offset = [], [], 0
    try:
        for page, text, heading in parts(ext, data):
            if re.search(r"[\x00-\x08\x0b\x0e-\x1f]", text):
                raise InvalidDocument("Binary or invalid control characters in document.")
            if chunks:
                chunks.append("\f" if page else "\n")
                offset += 1
            if offset + len(text) > MAX_TEXT or len(chunks) > 10000:
                raise InvalidDocument("Document exceeds extraction limits.")
            chunks.append(text)
            for match in re.finditer(r"[^\r\n\f]+", text):
                if match.group().strip():
                    blocks.append(dict(page=page, paragraph=len(blocks) + 1,
                                       start=offset + match.start(), end=offset + match.end(),
                                       heading=heading, word_paragraph=ext == ".docx" and match.start() == 0))
            offset += len(text)
    except InvalidDocument:
        raise
    except Exception as exc:
        raise InvalidDocument("Malformed or unreadable document. Export a fresh copy.") from exc
    if not blocks or len(blocks) > 5000:
        raise InvalidDocument("Expected 1–5000 nonempty source blocks.")
    return "".join(chunks), blocks


def normalize(text):
    return " ".join(text.split())


def raw_range(raw, start, end):
    """Map a half-open normalized selection without searching for its quotation."""
    if not 0 <= start < end:
        raise ValueError("Invalid selection")
    left = None
    for index, match in enumerate(re.finditer(r"\s+|\S", raw)):
        if index == start:
            left = match.start()
        if index + 1 == end:
            return left, match.end()
    raise ValueError("Selection exceeds clause")


NUMBER = re.compile(r"^(?:Section\s+)?(\d+(?:\.\d+)*|[A-Z]|\([a-z0-9]+\))(?:[.)]|\s*[:–-])?\s+(.+)$")
LIMIT = 1400


def segments(raw, blocks):
    """Structure first. Continue wrapped lines across pages until a real boundary."""
    groups = []
    number = heading = ""
    previous = ""
    for block in blocks:
        a, b = block["start"], block["end"]
        line = raw[a:b].strip()
        a += len(raw[a:b]) - len(raw[a:b].lstrip())
        b = a + len(line)
        match = NUMBER.match(line)
        is_title = block["heading"] or (line.isupper() and len(line) < 100)
        if match:
            number, body = match.groups()
            if "." not in number and not number.startswith("("):
                heading = re.split(r"[.:]\s|[—–]", body, maxsplit=1)[0].strip().rstrip(".")[:120]
        elif is_title:
            heading, number = line, ""
        gap = raw[groups[-1][1]:a] if groups else ""
        paragraph = len(re.findall(r"\r\n|[\r\n]", gap)) >= 2 and "\f" not in gap
        boundary = match or is_title or paragraph or block["word_paragraph"] or (
            previous.endswith((".", "!", "?")) and not previous.isupper()
        )
        if groups and not boundary:
            groups[-1][1] = b
        else:
            groups.append([a, b, number, heading])
        previous = line

    for index, (a, b, number, heading) in enumerate(groups):
        # A standalone numbered heading is context for its children, not an answer.
        if (number and len(raw[a:b]) < 100 and index + 1 < len(groups)
                and groups[index + 1][2].startswith(number + ".")
                and not raw[a:b].endswith((".", "!", "?"))):
            continue
        while a < b:
            cut = min(a + LIMIT, b)
            if cut < b:
                window = raw[a:cut]
                # Prefer complete paragraphs, then sentences, then words.
                for sep in ("\n", ". ", "; ", " "):
                    at = window.rfind(sep)
                    if at >= LIMIT // 3:
                        cut = a + at + len(sep)
                        break
            section = raw[a:cut].rstrip()
            if section:
                yield dict(number=number, heading=heading, start=a, end=a + len(section),
                           text=normalize(section))
            a = cut
            while a < b and raw[a].isspace():
                a += 1
