from pathlib import Path

import pymupdf

from paperpilot.models import Page


def read_pages(path: Path) -> list[Page]:
    with pymupdf.open(path) as pdf:
        if not pdf.is_pdf:
            raise ValueError("This file is not a PDF.")
        if pdf.needs_pass:
            raise ValueError("This PDF is password-protected.")
        pages = [Page(number=i, text=page.get_text()) for i, page in enumerate(pdf, start=1)]
    if not any(page.text.strip() for page in pages):
        raise ValueError("This PDF has no text. It is probably a scan.")
    return pages
