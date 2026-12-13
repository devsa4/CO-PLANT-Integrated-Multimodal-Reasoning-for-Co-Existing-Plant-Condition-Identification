"""
Multimodal PDF extraction for images, tables, and OCR text.

This module is intentionally a sidecar to the existing text loader/chunker. It
adds retrievable evidence objects while preserving the original text RAG path.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

from ..config import MultimodalConfig
from .chunker import TextChunk
from .document_loader import RawPage
from .metadata import ChunkMetadata


@dataclass
class ImageAsset:
    image_id: str
    page_number: int
    file_path: str
    caption: str
    nearby_text: str
    section_heading: str
    bbox: str = ""


@dataclass
class MultimodalExtractionResult:
    chunks: List[TextChunk]
    images: List[ImageAsset]
    page_count: int


_FIGURE_CAPTION_RE = re.compile(
    r"(?im)^\s*((?:fig(?:ure)?|image|diagram|chart)\s*\.?\s*\d+[A-Za-z]?"
    r"(?:\s*[:.\-]\s*.*)?)$"
)
_TABLE_CAPTION_RE = re.compile(
    r"(?im)^\s*((?:table)\s*\.?\s*\d+[A-Za-z]?(?:\s*[:.\-]\s*.*)?)$"
)
_HEADING_RE = re.compile(r"(?m)^(#{1,6}\s+.+|[A-Z][A-Z0-9 :,/\-]{4,80}|(?:\d+\.)+\s+.+)$")


def _clean_text(text: str) -> str:
    return re.sub(r"\n{3,}", "\n\n", text or "").strip()


def _nearest_heading(text: str) -> str:
    best = ""
    for match in _HEADING_RE.finditer(text or ""):
        candidate = match.group(1).strip().lstrip("#").strip()
        if candidate:
            best = candidate[:100]
    return best


def _caption(text: str, pattern: re.Pattern[str], fallback: str) -> str:
    matches = list(pattern.finditer(text or ""))
    if matches:
        return matches[-1].group(1).strip()[:240]
    return fallback


def _nearby_text(text: str, limit: int) -> str:
    text = _clean_text(text)
    if len(text) <= limit:
        return text
    half = max(100, limit // 2)
    return f"{text[:half].strip()}\n...\n{text[-half:].strip()}"


def _table_to_markdown(rows: Iterable[Iterable[object]]) -> str:
    cleaned: List[List[str]] = []
    for row in rows:
        values = [str(cell if cell is not None else "").replace("\n", " ").strip() for cell in row]
        if any(values):
            cleaned.append(values)
    if not cleaned:
        return ""

    width = max(len(row) for row in cleaned)
    cleaned = [row + [""] * (width - len(row)) for row in cleaned]
    header = cleaned[0]
    separator = ["---"] * width
    body = cleaned[1:] if len(cleaned) > 1 else []

    def line(row: List[str]) -> str:
        return "| " + " | ".join(row) + " |"

    return "\n".join([line(header), line(separator), *[line(row) for row in body]])


class PDFMultimodalExtractor:
    """Extract non-plain-text PDF evidence into retrievable chunks/assets."""

    def __init__(self, config: MultimodalConfig):
        self.cfg = config

    def extract(self, file_path: str, doc_info: Dict, pages: List[RawPage]) -> MultimodalExtractionResult:
        if not self.cfg.enabled or Path(file_path).suffix.lower() != ".pdf":
            return MultimodalExtractionResult([], [], doc_info.get("total_pages", 0))

        try:
            import fitz
        except ImportError as exc:
            raise ImportError("PyMuPDF is required for multimodal PDF extraction.") from exc

        text_by_page = {p.page_number: p.text for p in pages}
        chunks: List[TextChunk] = []
        images: List[ImageAsset] = []

        with fitz.open(file_path) as pdf:
            page_count = len(pdf)
            image_root = Path(self.cfg.image_output_dir)
            if not image_root.is_absolute():
                image_root = Path(doc_info["doc_path"]).parent / image_root
            output_dir = image_root / doc_info["doc_id"]
            output_dir.mkdir(parents=True, exist_ok=True)

            table_index = 0
            image_index = 0
            global_index = 1_000_000

            for page_idx, page in enumerate(pdf, start=1):
                page_text = text_by_page.get(page_idx, "")
                if self.cfg.perform_ocr and len(page_text.strip()) < self.cfg.scanned_text_threshold:
                    ocr_text = self._ocr_page(page)
                    if ocr_text:
                        page_text = _clean_text(f"{page_text}\n\n[OCR]\n{ocr_text}")
                        chunks.append(self._make_chunk(
                            text=ocr_text,
                            doc_info=doc_info,
                            page_number=page_idx,
                            page_total=page_count,
                            content_type="ocr",
                            chunk_global_index=global_index,
                            extraction_method="ocr",
                            section_heading=_nearest_heading(ocr_text),
                        ))
                        global_index += 1

                if self.cfg.extract_tables:
                    table_chunks = self._extract_tables(file_path, doc_info, page_idx, page_count, page_text, table_index, global_index)
                    chunks.extend(table_chunks)
                    table_index += len(table_chunks)
                    global_index += len(table_chunks)

                if self.cfg.extract_images:
                    page_images, image_chunks = self._extract_images(
                        page=page,
                        doc_info=doc_info,
                        page_number=page_idx,
                        page_total=page_count,
                        page_text=page_text,
                        output_dir=output_dir,
                        start_image_index=image_index,
                        start_global_index=global_index,
                    )
                    images.extend(page_images)
                    chunks.extend(image_chunks)
                    image_index += len(page_images)
                    global_index += len(image_chunks)

                if self.cfg.render_page_images:
                    asset, chunk = self._render_page_image(
                        page=page,
                        doc_info=doc_info,
                        page_number=page_idx,
                        page_total=page_count,
                        page_text=page_text,
                        output_dir=output_dir,
                        image_index=image_index,
                        global_index=global_index,
                    )
                    images.append(asset)
                    chunks.append(chunk)
                    image_index += 1
                    global_index += 1

        return MultimodalExtractionResult(chunks=chunks, images=images, page_count=page_count)

    def _ocr_page(self, page) -> str:
        try:
            import fitz
            import pytesseract
            from PIL import Image
        except ImportError:
            return ""

        pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
        image = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        try:
            return _clean_text(pytesseract.image_to_string(image, lang=self.cfg.ocr_language))
        except Exception:
            return ""

    def _extract_tables(
        self,
        file_path: str,
        doc_info: Dict,
        page_number: int,
        page_total: int,
        page_text: str,
        start_table_index: int,
        start_global_index: int,
    ) -> List[TextChunk]:
        try:
            import pdfplumber
        except ImportError:
            return []

        chunks: List[TextChunk] = []
        with pdfplumber.open(file_path) as pdf:
            if page_number > len(pdf.pages):
                return chunks
            page = pdf.pages[page_number - 1]
            try:
                tables = page.find_tables()
            except Exception:
                tables = []

            for local_idx, table in enumerate(tables):
                rows = table.extract() or []
                markdown = _table_to_markdown(rows)
                if not markdown:
                    continue
                table_id = f"table_{start_table_index + local_idx + 1:03d}"
                caption = _caption(page_text, _TABLE_CAPTION_RE, f"Table on page {page_number}")
                body = (
                    f"{table_id} | Page {page_number}\n"
                    f"Caption: {caption}\n\n"
                    f"Structured table:\n{markdown}\n\n"
                    f"Nearby text:\n{_nearby_text(page_text, self.cfg.nearby_text_chars)}"
                )
                chunks.append(self._make_chunk(
                    text=body,
                    doc_info=doc_info,
                    page_number=page_number,
                    page_total=page_total,
                    content_type="table",
                    chunk_global_index=start_global_index + len(chunks),
                    table_id=table_id,
                    caption=caption,
                    nearby_text=_nearby_text(page_text, self.cfg.nearby_text_chars),
                    bbox=json.dumps([round(v, 2) for v in table.bbox]),
                    extraction_method="pdfplumber",
                    section_heading=_nearest_heading(page_text),
                ))
        return chunks

    def _extract_images(
        self,
        page,
        doc_info: Dict,
        page_number: int,
        page_total: int,
        page_text: str,
        output_dir: Path,
        start_image_index: int,
        start_global_index: int,
    ) -> Tuple[List[ImageAsset], List[TextChunk]]:
        import fitz

        assets: List[ImageAsset] = []
        chunks: List[TextChunk] = []
        seen_xrefs = set()

        for image_info in page.get_images(full=True):
            xref = image_info[0]
            if xref in seen_xrefs:
                continue
            seen_xrefs.add(xref)

            pix = fitz.Pixmap(page.parent, xref)
            if pix.width < self.cfg.min_image_width or pix.height < self.cfg.min_image_height:
                continue
            if pix.n - pix.alpha > 3:
                pix = fitz.Pixmap(fitz.csRGB, pix)

            image_id = f"image_{start_image_index + len(assets) + 1:03d}"
            image_path = output_dir / f"page_{page_number:03d}_{image_id}.png"
            pix.save(str(image_path))
            pix = None

            caption = _caption(page_text, _FIGURE_CAPTION_RE, f"Image on page {page_number}")
            nearby = _nearby_text(page_text, self.cfg.nearby_text_chars)
            section = _nearest_heading(page_text)
            asset = ImageAsset(
                image_id=image_id,
                page_number=page_number,
                file_path=str(image_path),
                caption=caption,
                nearby_text=nearby,
                section_heading=section,
            )
            assets.append(asset)

            surrogate = (
                f"{image_id} | Page {page_number}\n"
                f"Caption: {caption}\n"
                f"Image path: {image_path}\n\n"
                f"Nearby text:\n{nearby}"
            )
            chunks.append(self._make_chunk(
                text=surrogate,
                doc_info=doc_info,
                page_number=page_number,
                page_total=page_total,
                content_type="image",
                chunk_global_index=start_global_index + len(chunks),
                image_id=image_id,
                caption=caption,
                file_path=str(image_path),
                nearby_text=nearby,
                extraction_method="pymupdf",
                section_heading=section,
            ))

        return assets, chunks

    def _render_page_image(
        self,
        page,
        doc_info: Dict,
        page_number: int,
        page_total: int,
        page_text: str,
        output_dir: Path,
        image_index: int,
        global_index: int,
    ) -> Tuple[ImageAsset, TextChunk]:
        import fitz

        image_id = f"page_image_{image_index + 1:03d}"
        image_path = output_dir / f"page_{page_number:03d}_{image_id}.png"
        pix = page.get_pixmap(matrix=fitz.Matrix(self.cfg.page_render_zoom, self.cfg.page_render_zoom), alpha=False)
        pix.save(str(image_path))

        caption = _caption(page_text, _FIGURE_CAPTION_RE, f"Full-page visual snapshot for page {page_number}")
        nearby = _nearby_text(page_text, self.cfg.nearby_text_chars)
        section = _nearest_heading(page_text)
        bbox = json.dumps([0, 0, round(page.rect.width, 2), round(page.rect.height, 2)])
        asset = ImageAsset(
            image_id=image_id,
            page_number=page_number,
            file_path=str(image_path),
            caption=caption,
            nearby_text=nearby,
            section_heading=section,
            bbox=bbox,
        )
        text = (
            f"{image_id} | Page {page_number}\n"
            f"Caption: {caption}\n"
            f"Image path: {image_path}\n\n"
            f"Full-page visual snapshot. Use this for charts, diagrams, flowcharts, "
            f"scanned layouts, mathematical figures, and mixed text-image layouts.\n\n"
            f"Nearby text:\n{nearby}"
        )
        chunk = self._make_chunk(
            text=text,
            doc_info=doc_info,
            page_number=page_number,
            page_total=page_total,
            content_type="image",
            chunk_global_index=global_index,
            extraction_method="pymupdf_page_render",
            section_heading=section,
            image_id=image_id,
            caption=caption,
            file_path=str(image_path),
            nearby_text=nearby,
            bbox=bbox,
        )
        return asset, chunk

    def _make_chunk(
        self,
        text: str,
        doc_info: Dict,
        page_number: int,
        page_total: int,
        content_type: str,
        chunk_global_index: int,
        extraction_method: str,
        section_heading: str = "",
        image_id: str = "",
        table_id: str = "",
        caption: str = "",
        file_path: str = "",
        nearby_text: str = "",
        bbox: str = "",
    ) -> TextChunk:
        text = _clean_text(text)
        metadata = ChunkMetadata(
            doc_id=doc_info["doc_id"],
            doc_name=doc_info["doc_name"],
            doc_path=doc_info["doc_path"],
            doc_type=doc_info["doc_type"],
            page_number=page_number,
            page_total=page_total,
            chunk_global_index=chunk_global_index,
            section_heading=section_heading,
            content_type=content_type,
            image_id=image_id,
            table_id=table_id,
            caption=caption,
            file_path=file_path,
            nearby_text=nearby_text,
            bbox=bbox,
            extraction_method=extraction_method,
            chunk_size=len(text),
            word_count=len(text.split()),
        )
        return TextChunk(text=text, metadata=metadata)
