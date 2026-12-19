import io
import zipfile
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import PurePosixPath

import pypdfium2 as pdfium
import pytesseract
from docx.blkcntnr import BlockItemContainer
from docx import Document
from docx.document import Document as DocumentObject
from docx.opc.exceptions import PackageNotFoundError as DocxPackageNotFoundError
from docx.table import Table
from docx.text.paragraph import Paragraph
from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.exc import PackageNotFoundError as PptxPackageNotFoundError
from pptx.shapes.base import BaseShape
from pytesseract import Output

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_EXTRACTED_TEXT_CHARS = 1_000_000
MAX_PDF_PAGES = 100
MAX_OCR_PAGES = 20
MAX_ARCHIVE_ITEMS = 2_000
MAX_ARCHIVE_UNCOMPRESSED_BYTES = 50 * 1024 * 1024
MAX_IMAGE_PIXELS = 20_000_000


class DocumentParseError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class ParsedDocument:
    text: str
    parser: str
    warning: str | None = None


def extract_document_text(filename: str, content: bytes) -> ParsedDocument:
    if not content:
        raise DocumentParseError("EMPTY_FILE", "The selected file is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise DocumentParseError("FILE_TOO_LARGE", "Each file must be 10 MB or smaller.")

    extension = PurePosixPath(filename.replace("\\", "/")).suffix.lower()
    if extension == ".pdf":
        parsed = _extract_pdf(content)
    elif extension == ".docx":
        parsed = _extract_docx(content)
    elif extension == ".pptx":
        parsed = _extract_pptx(content)
    elif extension == ".txt":
        parsed = _extract_text_file(content)
    elif extension in {".png", ".jpg", ".jpeg", ".tif", ".tiff"}:
        parsed = _extract_image(content)
    else:
        raise DocumentParseError(
            "UNSUPPORTED_FILE_TYPE",
            "Supported formats are PDF, DOCX, PPTX, TXT, PNG, JPG, and TIFF. Legacy DOC/PPT files are not supported.",
        )

    if "\x00" in parsed.text:
        raise DocumentParseError("INVALID_DOCUMENT_TEXT", "The extracted text contains unsupported binary data.")
    text = parsed.text.strip()
    if len(text) < 20:
        raise DocumentParseError(
            "NO_READABLE_TEXT",
            "No readable text was extracted. The file may be blank, image-only, or password-protected.",
        )
    if len(text) > MAX_EXTRACTED_TEXT_CHARS:
        raise DocumentParseError(
            "EXTRACTED_TEXT_TOO_LARGE",
            "The extracted document text exceeds the one-million-character processing limit.",
        )
    return ParsedDocument(text=text, parser=parsed.parser, warning=parsed.warning)


def _extract_pdf(content: bytes) -> ParsedDocument:
    try:
        document = pdfium.PdfDocument(content)
    except (RuntimeError, OSError, ValueError) as exc:
        raise DocumentParseError("INVALID_PDF", "This PDF could not be opened.") from exc

    try:
        page_count = len(document)
        if page_count > MAX_PDF_PAGES:
            raise DocumentParseError("TOO_MANY_PAGES", "PDFs are limited to 100 pages.")

        pages: list[str] = []
        used_ocr = False
        low_confidence = False
        for page_number in range(page_count):
            page = document[page_number]
            try:
                text_page = page.get_textpage()
                try:
                    page_text = text_page.get_text_range(force_this=True).strip()
                finally:
                    text_page.close()
                if not page_text:
                    if page_count > MAX_OCR_PAGES:
                        raise DocumentParseError(
                            "OCR_PAGE_LIMIT",
                            "Scanned PDFs are limited to 20 pages for OCR processing.",
                        )
                    image = _render_pdf_page(page)
                    try:
                        page_text, confidence = _ocr_image(image)
                    finally:
                        image.close()
                    used_ocr = True
                    low_confidence = low_confidence or confidence < 50
                if page_text:
                    pages.append(f"Page {page_number + 1}\n{page_text}")
            finally:
                page.close()

        warning = None
        if low_confidence:
            warning = "OCR confidence was low. Verify the extracted text against the original."
        elif used_ocr:
            warning = "This PDF required OCR. Verify the extracted text against the original."
        return ParsedDocument(
            text="\n\n".join(pages),
            parser="pdf_ocr" if used_ocr else "pdf_text",
            warning=warning,
        )
    finally:
        document.close()


def _render_pdf_page(page: pdfium.PdfPage) -> Image.Image:
    bitmap = page.render(scale=2.0)
    try:
        return bitmap.to_pil()
    finally:
        bitmap.close()


def _extract_image(content: bytes) -> ParsedDocument:
    try:
        with Image.open(io.BytesIO(content)) as image:
            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise DocumentParseError("IMAGE_TOO_LARGE", "Images must be 20 megapixels or smaller.")
            image.load()
            converted = image.convert("RGB")
            try:
                text, confidence = _ocr_image(converted)
            finally:
                converted.close()
    except DocumentParseError:
        raise
    except (OSError, Image.DecompressionBombError, ValueError) as exc:
        raise DocumentParseError("INVALID_IMAGE", "This image could not be opened.") from exc

    warning = "OCR confidence was low. Verify the extracted text against the original." if confidence < 50 else None
    return ParsedDocument(text=text, parser="image_ocr", warning=warning)


def _ocr_image(image: Image.Image) -> tuple[str, float]:
    try:
        data = pytesseract.image_to_data(image, output_type=Output.DICT)
    except pytesseract.TesseractNotFoundError as exc:
        raise DocumentParseError(
            "OCR_UNAVAILABLE",
            "OCR is unavailable on this server. Use a text-based PDF or contact the administrator.",
        ) from exc
    except pytesseract.TesseractError as exc:
        raise DocumentParseError("OCR_FAILED", "OCR could not read this page.") from exc

    words: list[str] = []
    confidences: list[float] = []
    for word, raw_confidence in zip(data["text"], data["conf"]):
        word = word.strip()
        try:
            confidence = float(raw_confidence)
        except (TypeError, ValueError):
            continue
        if word and confidence >= 0:
            words.append(word)
            confidences.append(confidence)

    average_confidence = sum(confidences) / len(confidences) if confidences else 0
    return " ".join(words), average_confidence


def _validate_office_archive(content: bytes, required_member: str) -> None:
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            members = archive.infolist()
            if len(members) > MAX_ARCHIVE_ITEMS:
                raise DocumentParseError("INVALID_OFFICE_FILE", "This Office file contains too many package items.")
            total_size = sum(member.file_size for member in members)
            if total_size > MAX_ARCHIVE_UNCOMPRESSED_BYTES:
                raise DocumentParseError("OFFICE_FILE_TOO_LARGE", "Uncompressed Office content exceeds 50 MB.")
            if required_member not in archive.namelist():
                raise DocumentParseError("INVALID_OFFICE_FILE", "This file is not a valid supported Office document.")
    except DocumentParseError:
        raise
    except (OSError, ValueError, RuntimeError, zipfile.BadZipFile) as exc:
        raise DocumentParseError("INVALID_OFFICE_FILE", "This Office document could not be opened.") from exc


def _extract_docx(content: bytes) -> ParsedDocument:
    _validate_office_archive(content, "word/document.xml")
    try:
        document = Document(io.BytesIO(content))
    except (DocxPackageNotFoundError, KeyError, RuntimeError, zipfile.BadZipFile, ValueError) as exc:
        raise DocumentParseError("INVALID_DOCX", "This Word document could not be read.") from exc

    parts = _docx_text_blocks(document)
    seen_header_footer: set[tuple[str, ...]] = set()
    for section in document.sections:
        for part in (section.header, section.footer):
            text = tuple(_docx_text_blocks(part))
            if text and text not in seen_header_footer:
                parts.extend(text)
                seen_header_footer.add(text)
    return ParsedDocument(text="\n".join(parts), parser="docx")


def _docx_text_blocks(container: DocumentObject | BlockItemContainer) -> list[str]:
    parts: list[str] = []
    for block in container.iter_inner_content():
        if isinstance(block, Paragraph):
            text = block.text.strip()
            if text:
                parts.append(text)
        elif isinstance(block, Table):
            for row in block.rows:
                cells = [" ".join(_docx_text_blocks(cell)) for cell in row.cells]
                non_empty_cells = [cell for cell in cells if cell]
                if non_empty_cells:
                    parts.append(" | ".join(non_empty_cells))
    return parts


def _extract_pptx(content: bytes) -> ParsedDocument:
    _validate_office_archive(content, "ppt/presentation.xml")
    try:
        presentation = Presentation(io.BytesIO(content))
    except (PptxPackageNotFoundError, KeyError, RuntimeError, zipfile.BadZipFile, ValueError) as exc:
        raise DocumentParseError("INVALID_PPTX", "This PowerPoint document could not be read.") from exc

    slides: list[str] = []
    for slide_number, slide in enumerate(presentation.slides, start=1):
        parts = _pptx_shape_text(slide.shapes)
        if slide.has_notes_slide:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes:
                parts.append(f"Speaker notes\n{notes}")
        if parts:
            slides.append(f"Slide {slide_number}\n" + "\n".join(parts))
    return ParsedDocument(text="\n\n".join(slides), parser="pptx")


def _pptx_shape_text(shapes: Iterable[BaseShape]) -> list[str]:
    parts: list[str] = []
    for shape in shapes:
        if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
            parts.extend(_pptx_shape_text(shape.shapes))
            continue
        if shape.has_text_frame and shape.text.strip():
            parts.append(shape.text.strip())
        if shape.has_table:
            for row in shape.table.rows:
                cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if cells:
                    parts.append(" | ".join(cells))
    return parts


def _extract_text_file(content: bytes) -> ParsedDocument:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        try:
            text = content.decode("cp1252")
        except UnicodeDecodeError as exc:
            raise DocumentParseError("INVALID_TEXT_ENCODING", "This text file is not valid UTF-8 or Windows-1252.") from exc
    if "\x00" in text:
        raise DocumentParseError("INVALID_TEXT_FILE", "This file contains binary data, not plain text.")
    return ParsedDocument(text=text, parser="plain_text")
