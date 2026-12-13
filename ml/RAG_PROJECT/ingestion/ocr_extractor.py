"""
ocr_extractor.py — Extract text from scanned PDF pages using Tesseract OCR.

A "scanned" page is one where pdfplumber/PyMuPDF find little or no text
because the page is really just a photo with no text layer underneath.

Strategy:
  - Rasterize the page to an image using PyMuPDF (page.get_pixmap()).
  - Run the Tesseract executable on that image to get text.
  - Return plain text, identical in shape to normally-extracted text,
    so it flows through the existing chunker/embedder unchanged.

Tesseract itself is a separate program (not a pip package) and must be
installed on the system. Set TESSERACT_CMD to override the default path.
"""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

# Default Tesseract install path on Windows; TESSERACT_CMD or PATH can override it.
TESSERACT_CMD = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

# A page is considered "scanned" (no usable text layer) if normal
# extraction returns fewer than this many characters.
MIN_TEXT_CHARS = 20

# Resolution multiplier for rasterizing pages before OCR.
# Higher = better accuracy but slower. 2.0 ≈ 144 DPI, good balance for CPU.
ZOOM_FACTOR = 2.0


def is_scanned_page(text: str) -> bool:
    """Return True if extracted text is too short to be a real text layer."""
    return len(text.strip()) < MIN_TEXT_CHARS


class OCRExtractor:
    """
    OCR a single PDF page (given as a PyMuPDF page object) using Tesseract.

    Usage
    -----
    extractor = OCRExtractor()
    text = extractor.ocr_page(fitz_page)
    """

    def __init__(self):
        self._configured = False
        self.tesseract_cmd = None

    def _configure(self):
        """Find the Tesseract executable from the environment, default path or PATH."""
        if self._configured:
            return
        configured = os.getenv("TESSERACT_CMD", TESSERACT_CMD)
        if Path(configured).is_file():
            self.tesseract_cmd = configured
        else:
            self.tesseract_cmd = shutil.which(configured) or shutil.which("tesseract")
        if not self.tesseract_cmd:
            raise FileNotFoundError(
                "Tesseract OCR was not found. Install Tesseract or set TESSERACT_CMD "
                "to the full path of tesseract.exe."
            )
        self._configured = True

    def ocr_page(self, fitz_page) -> str:
        """
        Rasterize a PyMuPDF page and run Tesseract OCR on it.

        Parameters
        ----------
        fitz_page : a page object from fitz.open(path)[page_index]

        Returns
        -------
        Extracted text (empty string if OCR fails or finds nothing).
        """
        self._configure()

        import fitz       # PyMuPDF

        try:
            # Rasterize page to an image at higher resolution for better OCR accuracy
            mat = fitz.Matrix(ZOOM_FACTOR, ZOOM_FACTOR)
            pix = fitz_page.get_pixmap(matrix=mat)
            result = subprocess.run(
                [self.tesseract_cmd, "stdin", "stdout", "-l", "eng"],
                input=pix.tobytes("png"),
                capture_output=True,
                timeout=180,
                check=False,
            )
            if result.returncode != 0:
                detail = result.stderr.decode("utf-8", errors="replace").strip()
                print(f"    OCR failed on page: {detail or 'Tesseract returned an error'}")
                return ""
            return result.stdout.decode("utf-8", errors="replace").strip()
        except Exception as exc:
            print(f"    ⚠️  OCR failed on page: {exc}")
            return ""

    def ocr_pdf_scanned_pages(self, pdf_path: str, page_numbers: list) -> dict:
        """
        Run OCR only on the given 1-indexed page numbers of a PDF.

        Parameters
        ----------
        pdf_path    : path to the PDF
        page_numbers: list of 1-indexed page numbers to OCR

        Returns
        -------
        dict mapping page_number -> ocr_text
        """
        import fitz

        results = {}
        doc = fitz.open(pdf_path)
        for page_num in page_numbers:
            page = doc[page_num - 1]   # fitz is 0-indexed
            text = self.ocr_page(page)
            results[page_num] = text
        doc.close()
        return results
