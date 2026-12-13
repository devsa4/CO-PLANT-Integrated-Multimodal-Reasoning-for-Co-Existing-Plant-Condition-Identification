"""
image_extractor.py — Extract images from PDFs and prepare them as searchable chunks.

Strategy:
  - Use PyMuPDF (fitz) which is already installed as the PDF fallback.
  - For every page, pull embedded raster images via page.get_images().
  - Skip tiny images (icons, bullets, watermarks) below MIN_WIDTH x MIN_HEIGHT.
  - Save each image as PNG in the configured figures directory.
  - Try to find the figure caption from page text using regex.
  - Return ExtractedImage objects that pipeline.py converts to TextChunks.

The text stored in ChromaDB for each image is:
    [FIGURE] <caption>
    <~300 chars of surrounding page text>

This makes figures semantically searchable alongside regular text.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import List

# Minimum pixel dimensions — anything smaller is a decoration/icon
MIN_WIDTH  = 80
MIN_HEIGHT = 80

# Matches "Figure 3", "Fig. 2.1", "Table 4", etc. and captures up to 150 chars of caption
_CAPTION_RE = re.compile(
    r"(?:Fig(?:ure)?\.?\s*\d+[\.\-]?\d*\s*[:\.]?|Table\s*\d+[\.\-]?\d*\s*[:\.]?)"
    r"\s*[^\n]{0,150}",
    re.IGNORECASE,
)


@dataclass
class ExtractedImage:
    image_path:   str    # absolute path to saved PNG
    page_number:  int    # 1-indexed
    img_index:    int    # 1-indexed within this page
    width:        int    # pixels
    height:       int    # pixels
    caption:      str    # matched caption text, or ""
    context_text: str    # ≤300 chars of surrounding page text for embedding
    doc_name:     str
    doc_id:       str
    image_id:     str    # unique: {doc_id}_p{page}_img{idx}


class ImageExtractor:
    """
    Extracts images from a PDF and saves them as PNGs.

    Usage
    -----
    extractor = ImageExtractor(output_dir="./extracted_figures")
    images = extractor.extract(pdf_path, doc_info)
    """

    def __init__(self, output_dir: str):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    # ── Public API ─────────────────────────────────────────────────────────────

    def extract(self, pdf_path: str, doc_info: dict) -> List[ExtractedImage]:
        """
        Walk every page of a PDF, extract images that pass the size filter,
        save them as PNGs, and return structured metadata.

        Parameters
        ----------
        pdf_path : path to the PDF file
        doc_info : dict from DocumentLoader containing doc_id, doc_name, etc.

        Returns
        -------
        List of ExtractedImage objects (may be empty if no images found)
        """
        try:
            import fitz  # PyMuPDF
        except ImportError:
            raise ImportError(
                "PyMuPDF is required for image extraction. "
                "Install it: pip install PyMuPDF"
            )

        doc_name = doc_info["doc_name"]
        doc_id   = doc_info["doc_id"]
        stem     = Path(doc_name).stem   # filename without extension

        results: List[ExtractedImage] = []
        pdf = fitz.open(pdf_path)

        for page_idx in range(len(pdf)):
            page      = pdf[page_idx]
            page_num  = page_idx + 1
            page_text = page.get_text("text")  # plain text for caption search

            img_count = 0  # count of kept images on this page

            for xref, *_ in page.get_images(full=True):
                try:
                    base = pdf.extract_image(xref)
                except Exception:
                    continue  # broken xref — skip silently

                w = base["width"]
                h = base["height"]

                # ── Filter: skip decorations and tiny icons ────────────────
                if w < MIN_WIDTH or h < MIN_HEIGHT:
                    continue

                img_count += 1
                image_id = f"{doc_id}_p{page_num}_img{img_count}"
                filename = f"{stem}_p{page_num}_img{img_count}.png"
                img_path = self.output_dir / filename

                # ── Save as PNG ───────────────────────────────────────────
                try:
                    pix = fitz.Pixmap(pdf, xref)
                    # Convert any colorspace (CMYK, Gray, etc.) to RGB
                    if pix.colorspace and pix.colorspace.n > 3:
                        pix = fitz.Pixmap(fitz.csRGB, pix)
                    pix.save(str(img_path))
                except Exception:
                    continue  # skip this image if conversion fails

                caption      = self._find_caption(page_text, img_count)
                context_text = self._context_around(page_text, caption)

                results.append(ExtractedImage(
                    image_path   = str(img_path.resolve()),
                    page_number  = page_num,
                    img_index    = img_count,
                    width        = w,
                    height       = h,
                    caption      = caption,
                    context_text = context_text,
                    doc_name     = doc_name,
                    doc_id       = doc_id,
                    image_id     = image_id,
                ))

        pdf.close()
        return results

    # ── Private helpers ────────────────────────────────────────────────────────

    def _find_caption(self, page_text: str, img_index: int) -> str:
        """
        Find the caption for the img_index-th image on the page.
        Returns empty string if nothing matches.
        """
        matches = _CAPTION_RE.findall(page_text)
        if not matches:
            return ""
        # Map image index to caption index (best-effort — PDFs don't expose mapping)
        idx = min(img_index - 1, len(matches) - 1)
        return matches[idx].strip()

    def _context_around(self, page_text: str, caption: str) -> str:
        """
        Return up to 300 chars of page text surrounding the caption.
        Falls back to the first 300 chars of the page if no caption.
        """
        if not caption:
            return page_text[:300].strip()

        # Locate caption start in the page text
        pos = page_text.find(caption[:40])   # match on first 40 chars
        if pos == -1:
            return page_text[:300].strip()

        start = max(0, pos - 80)
        end   = min(len(page_text), pos + len(caption) + 220)
        return page_text[start:end].strip()