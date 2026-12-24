from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Any

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from config import CHUNK_OVERLAP, CHUNK_SIZE, OCR_ENABLED, OCR_LANGUAGE, OCR_MIN_TEXT_LENGTH


logger = logging.getLogger(__name__)

# Strategy A — TOC page regex: matches "12. Tech Stack" and nested "3.1 Subsection".
_NUMBERED_TOC_RE = re.compile(r"^\d{1,3}(\.\d+)*\.\s+\S.{1,79}$")
# Strategy D — body "Section N" pattern. Letter suffix (e.g. "Section 7A") is allowed
# and flagged as low-confidence by the strategy itself.
_BODY_SECTION_RE = re.compile(r"^\s*Section\s+(\d+[A-Za-z]?)\b")
# Heading-style cluster key threshold — a (size, bold) combo must repeat this many
# times across the document to count as a heading style (Strategy C).
_HEADING_STYLE_MIN_REPEATS = 3
_HEADING_STYLE_MAX_WORDS = 15
# Minimum entries any strategy must produce to win (priority selection).
_OUTLINE_MIN_ENTRIES = 3
# Strategy priority order — first with >= _OUTLINE_MIN_ENTRIES wins.
_STRATEGY_ORDER: list[str] = ["pdf_bookmarks", "toc_numbered", "heading_style", "body_pattern"]


def load_pdf(path: str) -> list[Document]:
    """Load a PDF file and preserve page number metadata.

    Pages with little extracted text are re-extracted via Tesseract OCR
    (PyMuPDF rendering + pytesseract) when OCR_ENABLED is true.
    """
    try:
        from langchain_community.document_loaders import PyPDFLoader

        loader = PyPDFLoader(path)
        docs = loader.load()
        for doc in docs:
            doc.metadata["source"] = path
            doc.metadata["filename"] = Path(path).name
            doc.metadata["page"] = int(doc.metadata.get("page", 0)) + 1
        return _maybe_ocr_pdf_pages(path, docs)
    except Exception as exc:
        raise RuntimeError(f"Could not read PDF file '{path}': {exc}") from exc


def load_txt(path: str) -> list[Document]:
    """Load a TXT file as a LangChain document."""
    try:
        text = Path(path).read_text(encoding="utf-8", errors="ignore")
        return [Document(page_content=text, metadata={"source": path, "filename": Path(path).name, "page": 1})]
    except Exception as exc:
        raise RuntimeError(f"Could not read TXT file '{path}': {exc}") from exc


def load_documents(paths: list[str]) -> list[Document]:
    """Load all supported PDF and TXT files."""
    docs: list[Document] = []
    for path in paths:
        suffix = Path(path).suffix.lower()
        if suffix == ".pdf":
            docs.extend(load_pdf(path))
        elif suffix == ".txt":
            docs.extend(load_txt(path))
        else:
            raise ValueError(f"Unsupported file type: {suffix}")
    return docs


def split_documents(documents: list[Document]) -> list[Document]:
    """Split loaded documents into overlapping chunks."""
    try:
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=CHUNK_SIZE,
            chunk_overlap=CHUNK_OVERLAP,
            separators=["\n\n", "\n", ".", " ", ""],
        )
        chunks = splitter.split_documents(documents)
        for index, chunk in enumerate(chunks, start=1):
            chunk.metadata["chunk_id"] = index
        return chunks
    except Exception as exc:
        raise RuntimeError(f"Could not split documents: {exc}") from exc


def _maybe_ocr_pdf_pages(path: str, docs: list[Document]) -> list[Document]:
    """Replace empty/short PDF page text with OCR output when available.

    Per page: if extracted text is below OCR_MIN_TEXT_LENGTH and OCR_ENABLED
    is true, attempt Tesseract OCR. On success, replace page_content and tag
    metadata. On failure, log a warning and zero out the page content (page
    still exists with its page metadata so the page count stays accurate).
    """
    if not OCR_ENABLED:
        for doc in docs:
            doc.metadata.setdefault("extraction", "native")
        return docs

    for doc in docs:
        page_number = int(doc.metadata.get("page", 1) or 1)
        if len((doc.page_content or "").strip()) >= OCR_MIN_TEXT_LENGTH:
            doc.metadata.setdefault("extraction", "native")
            continue
        try:
            doc.page_content = _ocr_page(path, page_number)
            doc.metadata["extraction"] = "ocr"
            logger.info("OCR used for %s page %s", Path(path).name, page_number)
        except Exception as exc:
            logger.warning(
                "OCR failed for %s page %s: %s — skipping page",
                Path(path).name,
                page_number,
                exc,
            )
            doc.page_content = ""
            doc.metadata["extraction"] = "ocr_failed"
    return docs


def _ocr_page(pdf_path: str, page_number: int) -> str:
    """Render a single PDF page with PyMuPDF and OCR it with pytesseract."""
    try:
        import fitz  # type: ignore
    except Exception as exc:
        raise RuntimeError("Install PyMuPDF to enable OCR.") from exc
    try:
        import pytesseract  # type: ignore
    except Exception as exc:
        raise RuntimeError("Install pytesseract to enable OCR.") from exc
    try:
        from PIL import Image  # type: ignore
    except Exception as exc:
        raise RuntimeError("Install Pillow to enable OCR.") from exc

    pdf_doc = fitz.open(pdf_path)
    try:
        if page_number > pdf_doc.page_count:
            raise RuntimeError(f"Page {page_number} out of range ({pdf_doc.page_count} pages).")
        page = pdf_doc.load_page(page_number - 1)
        pixmap = page.get_pixmap(matrix=fitz.Matrix(1.6, 1.6), alpha=False)
        image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
    finally:
        pdf_doc.close()
    return pytesseract.image_to_string(image, lang=OCR_LANGUAGE)


def extract_outline(pdf_path: str) -> list[dict[str, Any]]:
    """Walk a PDF and return ordered outline entries produced by the highest-
    priority detection strategy with at least _OUTLINE_MIN_ENTRIES matches.

    Strategies run in priority order (see _STRATEGY_ORDER):
      - pdf_bookmarks  — fitz.Document.get_toc(), author-defined (highest priority).
      - toc_numbered   — a page with >= 5 lines matching _NUMBERED_TOC_RE.
      - heading_style  — (font_size, is_bold) cluster repeated >= 3 times with short lines.
      - body_pattern   — lines matching _BODY_SECTION_RE at line start, deduped by number.

    All four strategies always run; raw counts are logged at DEBUG so the
    unused ones are visible for debugging.
    """
    try:
        import fitz  # type: ignore
    except Exception as exc:
        raise RuntimeError("Install PyMuPDF to enable outline extraction.") from exc

    pdf_doc = fitz.open(pdf_path)
    try:
        results: dict[str, list[dict[str, Any]]] = {}
        for name in _STRATEGY_ORDER:
            try:
                results[name] = _run_strategy(name, pdf_doc)
            except Exception as exc:
                logger.warning("Strategy %s raised for %s: %s", name, Path(pdf_path).name, exc)
                results[name] = []

        for name in _STRATEGY_ORDER:
            logger.debug(
                "Outline strategy %s on %s: %d entries.",
                name,
                Path(pdf_path).name,
                len(results[name]),
            )

        chosen: list[dict[str, Any]] = []
        chosen_source = ""
        for name in _STRATEGY_ORDER:
            entries = results[name]
            if chosen or len(entries) < _OUTLINE_MIN_ENTRIES:
                continue
            chosen = entries
            chosen_source = name
        if not chosen:
            return []
        # Stamp every chosen entry with the winning source so the agent can
        # tell which strategy produced the count. Confidence is set per-entry
        # by each strategy (already set on the dicts above).
        for entry in chosen:
            entry["detection_source"] = chosen_source
            entry.setdefault("confidence", "medium")
        return chosen
    finally:
        pdf_doc.close()


def _run_strategy(name: str, pdf_doc: Any) -> list[dict[str, Any]]:
    """Dispatch to the strategy function by name. All take an open fitz.Document."""
    if name == "pdf_bookmarks":
        return _strategy_pdf_bookmarks(pdf_doc)
    if name == "toc_numbered":
        return _strategy_toc_numbered(pdf_doc)
    if name == "heading_style":
        return _strategy_heading_style(pdf_doc)
    if name == "body_pattern":
        return _strategy_body_pattern(pdf_doc)
    return []


def _strategy_pdf_bookmarks(pdf_doc: Any) -> list[dict[str, Any]]:
    """Use PyMuPDF's get_toc() — author-defined PDF bookmarks. Most reliable."""
    toc = pdf_doc.get_toc()
    if not toc:
        return []
    entries: list[dict[str, Any]] = []
    for index, item in enumerate(toc):
        # PyMuPDF TOC shape: [level, title, page_number, ...?]
        if len(item) < 3:
            continue
        _level, title, page_number = item[0], item[1], item[2]
        heading_text = (title or "").strip()
        if not heading_text:
            continue
        entries.append({
            "heading_text": heading_text,
            "page_number": int(page_number),
            "position": index + 1,
            "detection_method": "toc",
            "detection_source": "pdf_bookmarks",
            "confidence": "high",
        })
    return entries


def _strategy_toc_numbered(pdf_doc: Any) -> list[dict[str, Any]]:
    """Find a page with >= 5 numbered lines (TOC-style) and use those entries."""
    min_matches = 5
    for page_index in range(pdf_doc.page_count):
        page_number = page_index + 1
        page = pdf_doc.load_page(page_index)
        try:
            page_blocks = page.get_text("blocks")
            page_width = page.rect.width
        except Exception as exc:
            logger.warning("toc_numbered: failed reading %s page %s: %s", Path(pdf_doc.name).name, page_number, exc)
            continue
        lines_in_order = _extract_blocks_in_reading_order(page_blocks, page_width)
        matches: list[str] = []
        seen_keys: set[str] = set()
        for line in lines_in_order:
            if not _NUMBERED_TOC_RE.match(line):
                continue
            key = line.casefold()
            if key in seen_keys:
                continue
            seen_keys.add(key)
            matches.append(line)
        if len(matches) >= min_matches:
            return [
                {
                    "heading_text": text,
                    "page_number": page_number,
                    "position": index + 1,
                    "detection_method": "numbered",
                    "detection_source": "toc_numbered",
                    "confidence": "high",
                }
                for index, text in enumerate(matches)
            ]
    return []


def _strategy_heading_style(pdf_doc: Any) -> list[dict[str, Any]]:
    """Cluster (font_size, is_bold) combos across the document.

    Any combo that appears >= _HEADING_STYLE_MIN_REPEATS times with lines
    having <= _HEADING_STYLE_MAX_WORDS words qualifies as a heading style.
    Within each cluster we only emit lines that match the cluster's style
    and length cap.
    """
    # Pass 1: collect per-line (size, is_bold, word_count, page_number, line_text)
    # in reading order, AND build the global cluster counts.
    all_lines: list[dict[str, Any]] = []
    style_counts: dict[tuple[float, bool], int] = {}
    for page_index in range(pdf_doc.page_count):
        page_number = page_index + 1
        page = pdf_doc.load_page(page_index)
        try:
            page_dict = page.get_text("dict")
            page_blocks = page.get_text("blocks")
            page_width = page.rect.width
        except Exception as exc:
            logger.warning("heading_style: failed reading %s page %s: %s", Path(pdf_doc.name).name, page_number, exc)
            continue
        line_styles: dict[str, tuple[float, bool, int]] = {}
        for block in page_dict.get("blocks", []):
            if block.get("type") != 0:
                continue
            for line in block.get("lines", []):
                spans = [s for s in line.get("spans", []) if s.get("text", "").strip()]
                if not spans:
                    continue
                line_text = "".join(s["text"] for s in spans).strip()
                if len(line_text) < 2:
                    continue
                max_size = max(s["size"] for s in spans)
                is_bold = any("bold" in (s.get("font", "") or "").lower() for s in spans)
                word_count = len(line_text.split())
                line_styles[line_text.casefold()] = (max_size, is_bold, word_count)
        for line_text in _extract_blocks_in_reading_order(page_blocks, page_width):
            info = line_styles.get(line_text.casefold())
            if info is None:
                continue
            max_size, is_bold, word_count = info
            key = (round(float(max_size), 1), bool(is_bold))
            style_counts[key] = style_counts.get(key, 0) + 1
            all_lines.append({
                "heading_text": line_text,
                "page_number": page_number,
                "size": float(max_size),
                "is_bold": bool(is_bold),
                "word_count": word_count,
            })

    # Pass 2: emit lines whose style cluster hit the repeat threshold AND
    # whose word count is short enough.
    qualifying_styles = {key for key, count in style_counts.items() if count >= _HEADING_STYLE_MIN_REPEATS}
    if not qualifying_styles:
        return []
    entries: list[dict[str, Any]] = []
    position = 0
    seen: set[str] = set()
    for item in all_lines:
        key = (round(item["size"], 1), item["is_bold"])
        if key not in qualifying_styles:
            continue
        if item["word_count"] > _HEADING_STYLE_MAX_WORDS:
            continue
        cf = item["heading_text"].casefold()
        if cf in seen:
            continue
        seen.add(cf)
        position += 1
        entries.append({
            "heading_text": item["heading_text"],
            "page_number": item["page_number"],
            "position": position,
            "detection_method": "font",
            "detection_source": "heading_style",
            "confidence": "medium",
        })
    return entries


def _strategy_body_pattern(pdf_doc: Any) -> list[dict[str, Any]]:
    """Match lines starting with 'Section N' (optional letter suffix).

    Dedupes by numeric part (e.g. duplicate 'Section 7' counts once, kept at
    first occurrence). Flags as low-confidence: letter suffix, duplicate
    number, or non-sequential numbering (gap > 1 from previous seen number).
    """
    entries: list[dict[str, Any]] = []
    seen_numbers: dict[str, int] = {}  # numeric part -> count of times seen
    last_sequential: int | None = None
    position = 0
    for page_index in range(pdf_doc.page_count):
        page_number = page_index + 1
        page = pdf_doc.load_page(page_index)
        try:
            page_blocks = page.get_text("blocks")
            page_width = page.rect.width
        except Exception as exc:
            logger.warning("body_pattern: failed reading %s page %s: %s", Path(pdf_doc.name).name, page_number, exc)
            continue
        for line_text in _extract_blocks_in_reading_order(page_blocks, page_width):
            match = _BODY_SECTION_RE.match(line_text)
            if match is None:
                continue
            number_part = match.group(1)
            digits = re.match(r"\d+", number_part)
            if digits is None:
                continue
            digits_str = digits.group(0)
            has_letter_suffix = len(number_part) > len(digits_str)

            confidence = "medium"
            reasons: list[str] = []
            if has_letter_suffix:
                confidence = "low"
                reasons.append("letter_suffix")
            if digits_str in seen_numbers:
                confidence = "low"
                reasons.append("duplicate")
            else:
                seen_numbers[digits_str] = 1
            numeric_value = int(digits_str)
            if last_sequential is not None and numeric_value > last_sequential + 1:
                confidence = "low"
                reasons.append(f"gap_after_{last_sequential}")
            if last_sequential is None or numeric_value > last_sequential:
                last_sequential = numeric_value

            position += 1
            entries.append({
                "heading_text": line_text.strip(),
                "page_number": page_number,
                "position": position,
                "detection_method": "font",
                "detection_source": "body_pattern",
                "confidence": confidence,
            })
            if reasons:
                logger.debug(
                    "body_pattern low-confidence entry on page %s: %r (%s)",
                    page_number,
                    line_text.strip(),
                    ",".join(reasons),
                )
    return entries


def _extract_blocks_in_reading_order(
    page_blocks: list[tuple[Any, ...]],
    page_width: float,
) -> list[str]:
    """Return text lines in correct reading order, handling two-column pages.

    `page.get_text("blocks")` returns geometric ordering (not reading order).
    We detect a two-column layout by finding the largest x0 gap between
    sorted blocks; if that gap exceeds 15% of the page width we split into
    left and right columns and emit left top-to-bottom, then right top-to-
    bottom. Otherwise we just sort by y0.
    """
    text_blocks: list[tuple[float, float, str]] = []
    for block in page_blocks:
        # PyMuPDF text blocks are 6-tuples (x0, y0, x1, y1, text, block_no).
        # Image blocks are 2-tuples (ext, type) — skip those.
        if len(block) < 5:
            continue
        x0, y0, _x1, _y1, text = block[0], block[1], block[2], block[3], block[4]
        if not text or not text.strip():
            continue
        text_blocks.append((float(x0), float(y0), text))

    if not text_blocks:
        return []

    is_two_column, split_x = _detect_two_columns(text_blocks, page_width)
    if is_two_column:
        left = [b for b in text_blocks if b[0] < split_x]
        right = [b for b in text_blocks if b[0] >= split_x]
        ordered = sorted(left, key=lambda b: (b[1], b[0])) + sorted(right, key=lambda b: (b[1], b[0]))
    else:
        ordered = sorted(text_blocks, key=lambda b: (b[1], b[0]))

    # Each block's text already contains its own newlines; split into lines
    # and discard empties.
    lines: list[str] = []
    for _x0, _y0, text in ordered:
        for line in text.splitlines():
            stripped = line.strip()
            if stripped:
                lines.append(stripped)
    return lines


def _detect_two_columns(
    text_blocks: list[tuple[float, float, str]],
    page_width: float,
) -> tuple[bool, float]:
    """Return (is_two_column, split_x). split_x is the midpoint between columns.

    Heuristic: sort x0 values, find the largest consecutive gap, and if that
    gap exceeds 15% of the page width we treat the page as two-column. This
    adapts to any page size and doesn't depend on hardcoded absolute pixels.
    """
    if len(text_blocks) < 4 or page_width <= 0:
        return False, 0.0

    x0_values = sorted(b[0] for b in text_blocks)
    min_gap = 0.0
    min_gap_index = -1
    for i in range(1, len(x0_values)):
        gap = x0_values[i] - x0_values[i - 1]
        if gap > min_gap:
            min_gap = gap
            min_gap_index = i

    threshold = page_width * 0.15
    if min_gap < threshold or min_gap_index < 1:
        return False, 0.0

    # split_x is the midpoint of the largest gap; blocks with x0 < split_x
    # are in the left column, others in the right column.
    split_x = (x0_values[min_gap_index - 1] + x0_values[min_gap_index]) / 2.0
    left_count = sum(1 for b in text_blocks if b[0] < split_x)
    right_count = len(text_blocks) - left_count
    if left_count == 0 or right_count == 0:
        return False, 0.0
    return True, split_x
