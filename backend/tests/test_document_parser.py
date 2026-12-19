import io

import pytest
from docx import Document
from PIL import Image
from pptx import Presentation
from pptx.util import Inches

from app import document_parser
from app.document_parser import DocumentParseError, extract_document_text


def make_pdf(text: str = "") -> bytes:
    text_operation = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET" if text else ""
    stream = text_operation.encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length " + str(len(stream)).encode("ascii") + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for object_id, body in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{object_id} 0 obj\n".encode("ascii"))
        output.extend(body + b"\nendobj\n")

    xref_offset = len(output)
    output.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode("ascii")
    )
    return bytes(output)


def make_docx() -> bytes:
    document = Document()
    document.add_paragraph("Python and SQL analytics experience")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Power BI"
    table.cell(0, 1).text = "Tableau"
    output = io.BytesIO()
    document.save(output)
    return output.getvalue()


def make_pptx() -> bytes:
    presentation = Presentation()
    slide = presentation.slides.add_slide(presentation.slide_layouts[6])
    shape = slide.shapes.add_textbox(Inches(1), Inches(1), Inches(5), Inches(1))
    shape.text = "Data analysis and stakeholder reporting"
    output = io.BytesIO()
    presentation.save(output)
    return output.getvalue()


def test_extracts_text_from_pdf_with_page_location():
    parsed = extract_document_text(
        "resume.pdf",
        make_pdf("Python and SQL analytics experience"),
    )

    assert parsed.parser == "pdf_text"
    assert "Page 1" in parsed.text
    assert "Python and SQL analytics experience" in parsed.text
    assert parsed.warning is None


def test_uses_ocr_for_scanned_pdf_pages(monkeypatch):
    monkeypatch.setattr(document_parser, "_ocr_image", lambda _image: ("OCR extracted resume text", 75.0))

    parsed = extract_document_text("resume.pdf", make_pdf())

    assert parsed.parser == "pdf_ocr"
    assert "OCR extracted resume text" in parsed.text
    assert parsed.warning is not None


def test_reports_when_ocr_is_unavailable(monkeypatch):
    def fail_ocr(*_args, **_kwargs):
        raise document_parser.pytesseract.TesseractNotFoundError()

    monkeypatch.setattr(document_parser.pytesseract, "image_to_data", fail_ocr)
    image = Image.new("RGB", (100, 100), color="white")
    output = io.BytesIO()
    image.save(output, format="PNG")

    with pytest.raises(DocumentParseError) as error:
        extract_document_text("resume.png", output.getvalue())

    assert error.value.code == "OCR_UNAVAILABLE"


def test_extracts_word_paragraphs_and_table_cells():
    parsed = extract_document_text("resume.docx", make_docx())

    assert parsed.parser == "docx"
    assert "Python and SQL analytics experience" in parsed.text
    assert "Power BI | Tableau" in parsed.text


def test_extracts_powerpoint_slide_text():
    parsed = extract_document_text("resume.pptx", make_pptx())

    assert parsed.parser == "pptx"
    assert "Slide 1" in parsed.text
    assert "Data analysis and stakeholder reporting" in parsed.text


def test_rejects_legacy_word_formats_explicitly():
    with pytest.raises(DocumentParseError) as error:
        extract_document_text("resume.doc", b"legacy document")

    assert error.value.code == "UNSUPPORTED_FILE_TYPE"


def test_rejects_oversized_files():
    with pytest.raises(DocumentParseError) as error:
        extract_document_text("resume.txt", b"x" * (document_parser.MAX_UPLOAD_BYTES + 1))

    assert error.value.code == "FILE_TOO_LARGE"


def test_rejects_invalid_office_archive():
    with pytest.raises(DocumentParseError) as error:
        extract_document_text("resume.docx", b"not a zip archive")

    assert error.value.code == "INVALID_OFFICE_FILE"
