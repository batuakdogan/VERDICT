from io import BytesIO

import pytest
from docx import Document as Word
from reportlab.pdfgen.canvas import Canvas

from documents.parsing import (
    LIMIT, MAX_BYTES, InvalidDocument, extract, normalize, segments, validate,
)
from documents.services import ingest, reference
from documents.embeddings import provider
from workspaces.models import Workspace


def pdf(*pages):
    stream = BytesIO()
    canvas = Canvas(stream)
    for text in pages:
        if text:
            canvas.drawString(60, 740, text)
        canvas.showPage()
    canvas.save()
    return stream.getvalue()


def test_docx_heading_paragraphs_and_table():
    stream = BytesIO()
    doc = Word()
    doc.add_heading("Invoicing", 1)
    doc.add_paragraph("2.1 We pay €500")
    doc.add_paragraph("Second paragraph")
    table = doc.add_table(1, 2)
    table.cell(0, 0).text = "Net"
    table.cell(0, 1).text = "30"
    doc.save(stream)
    raw, blocks = extract(".docx", stream.getvalue())
    assert raw == "Invoicing\n2.1 We pay €500\nSecond paragraph\nNet\t30"
    assert blocks[0]["heading"] and all(b["page"] is None for b in blocks)
    clauses = list(segments(raw, blocks))
    assert clauses[1]["heading"] == "Invoicing"
    assert clauses[2]["text"] == "Second paragraph"


def test_numbered_nested_and_long():
    text = "1. Terms\n1.2.3 Delivery\n(a) " + ("A complete sentence. " * 130) + "\n\nMore terms."
    raw, blocks = extract(".txt", text.encode())
    rows = list(segments(raw, blocks))
    assert rows[0]["number"] == "1.2.3"
    long = [r for r in rows if r["number"] == "(a)"]
    assert len(long) >= 2
    assert sum(r["text"].count("sentence.") for r in long) == 130
    assert all(len(r["text"]) <= LIMIT for r in rows)
    assert rows[-1]["text"] == "More terms."


@pytest.mark.parametrize("name,data,mime", [
    ("empty.txt", b"", None), ("bad.pdf", b"not a PDF", None),
    ("bad.txt", pdf("hi"), None), ("bad.docx", b"wrong", None),
    ("bad.txt", b"abc", "application/pdf"), ("x.zip", b"hi", None),
    ("huge.txt", b"x" * (MAX_BYTES + 1), None),
])
def test_file_validation(name, data, mime):
    with pytest.raises(InvalidDocument):
        validate(name, data, mime)


@pytest.mark.parametrize("ext,data", [
    (".txt", b"bad\x00"), (".txt", b"\xff"), (".txt", b"  "),
    (".docx", b"PK\x03\x04bad"), (".pdf", b"%PDF-invalid"),
])
def test_invalid_content(ext, data):
    with pytest.raises(InvalidDocument):
        extract(ext, data)


@pytest.mark.django_db
def test_pdf_cross_page():
    document = ingest(Workspace.objects.create(), "test.pdf",
                      pdf("4.2 Payment is due within", "thirty days of receipt."), provider())[0]
    row = document.clauses.get()
    assert row.text == "4.2 Payment is due within thirty days of receipt."
    mapped = reference(document, row, row.text.index("within"), row.text.index(" of"))
    assert [s["page"] for s in mapped["spans"]] == [1, 2]
    assert normalize(mapped["quote"]) == "within thirty days"
    assert "\f" in mapped["quote"]


@pytest.mark.django_db
def test_repeated_unicode_whitespace():
    text = "1.2 Café 📜 e\u0301 due now and due\t  \r\n now."
    doc = ingest(Workspace.objects.create(), "test.txt", text.encode(), provider())[0]
    row = doc.clauses.get()
    assert doc.raw == text
    start = row.text.rindex("due now")
    mapped = reference(doc, row, start, start + 7)
    assert mapped["start"] == text.rindex("due")
    assert mapped["quote"] == "due\t  \r\n now"
    for i in range(len(row.text)):
        fragment = reference(doc, row, i, i + 1)["quote"]
        assert (" " if fragment.isspace() else fragment) == row.text[i]
    for bounds in [(-1, 2), (5, 5), (0, 500)]:
        with pytest.raises(ValueError):
            reference(doc, row, *bounds)


@pytest.mark.django_db
def test_scanned_page_fails_without_partial_rows():
    doc = ingest(Workspace.objects.create(), "scan.pdf", pdf("Valid", ""), provider())[0]
    assert doc.status == "failed" and "Page 2" in doc.error and "Scanned" in doc.error
    assert not doc.clauses.exists()
