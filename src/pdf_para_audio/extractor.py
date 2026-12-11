"""Extração de texto, metadados e blocos estruturados a partir de arquivos PDF."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

try:
    import pymupdf as fitz
except ImportError:  # pragma: no cover
    import fitz  # type: ignore[no-redef]


@dataclass
class TextBlock:
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    page_number: int
    page_width: float
    page_height: float


@dataclass
class PageContent:
    page_number: int
    width: float
    height: float
    blocks: list[TextBlock] = field(default_factory=list)


@dataclass
class DocumentContent:
    path: Path
    title: str
    author: str
    total_pages: int
    pages: list[PageContent] = field(default_factory=list)


def parse_page_selection(spec: str | None, total_pages: int) -> list[int]:
    """Converte uma especificação como '1-5' ou '1,3,5-8' em lista ordenada (base 1)."""
    if total_pages <= 0:
        raise ValueError("O PDF não possui páginas.")
    if not spec or not spec.strip():
        return list(range(1, total_pages + 1))

    selected: set[int] = set()
    for part in spec.split(","):
        token = part.strip()
        if not token:
            continue
        if "-" in token:
            start_s, end_s = token.split("-", 1)
            start = int(start_s.strip()) if start_s.strip() else 1
            end = int(end_s.strip()) if end_s.strip() else total_pages
            if start < 1 or end < 1 or start > end:
                raise ValueError(f"Intervalo de páginas inválido: '{token}'.")
            if end > total_pages:
                raise ValueError(
                    f"Página {end} fora do limite do documento ({total_pages} páginas)."
                )
            selected.update(range(start, end + 1))
        else:
            page_num = int(token)
            if page_num < 1 or page_num > total_pages:
                raise ValueError(
                    f"Página {page_num} fora do limite do documento (1 a {total_pages})."
                )
            selected.add(page_num)

    if not selected:
        raise ValueError(f"Nenhuma página válida selecionada em '{spec}'.")
    return sorted(selected)


def _sort_blocks_reading_order(blocks: list[TextBlock], page_width: float) -> list[TextBlock]:
    """Ordena blocos respeitando layouts de 1 ou 2 colunas com títulos de largura total."""
    if len(blocks) <= 1 or page_width <= 0:
        return blocks

    mid_left = page_width * 0.45
    mid_right = page_width * 0.55

    left_candidates = [b for b in blocks if b.x1 <= mid_right and (b.x1 - b.x0) < page_width * 0.55]
    right_candidates = [b for b in blocks if b.x0 >= mid_left and (b.x1 - b.x0) < page_width * 0.55]
    is_two_column = len(left_candidates) >= 2 and len(right_candidates) >= 2

    if not is_two_column:
        return sorted(blocks, key=lambda b: (round(b.y0 / 6.0), b.x0))

    # Divide a página em faixas verticais separadas por blocos largos (ex.: títulos/rodapés)
    wide_blocks = sorted(
        [
            b
            for b in blocks
            if b not in left_candidates and b not in right_candidates
        ],
        key=lambda b: (b.y0, b.x0),
    )
    col_blocks = [b for b in blocks if b in left_candidates or b in right_candidates]

    ordered: list[TextBlock] = []
    current_y = -1e9

    for wb in wide_blocks:
        band = [b for b in col_blocks if current_y <= b.y0 < wb.y0]
        ordered.extend(_order_two_column_band(band, page_width))
        ordered.append(wb)
        current_y = wb.y0

    remaining = [b for b in col_blocks if b.y0 >= current_y]
    ordered.extend(_order_two_column_band(remaining, page_width))
    return ordered


def _order_two_column_band(band: list[TextBlock], page_width: float) -> list[TextBlock]:
    if not band:
        return []
    midpoint = page_width * 0.5
    left = sorted(
        [b for b in band if (b.x0 + b.x1) / 2.0 < midpoint],
        key=lambda b: (round(b.y0 / 6.0), b.x0),
    )
    right = sorted(
        [b for b in band if (b.x0 + b.x1) / 2.0 >= midpoint],
        key=lambda b: (round(b.y0 / 6.0), b.x0),
    )
    return left + right


def extract_pdf(pdf_path: str | Path, pages_spec: str | None = None) -> DocumentContent:
    """Extrai metadados e blocos de texto ordenados das páginas selecionadas do PDF."""
    path = Path(pdf_path).expanduser().resolve()
    if not path.exists():
        raise FileNotFoundError(f"Arquivo PDF não encontrado: {path}")
    if path.suffix.lower() != ".pdf":
        raise ValueError(f"O arquivo informado não parece ser um PDF: {path.name}")

    doc = fitz.open(path)
    try:
        total_pages = doc.page_count
        selected_pages = parse_page_selection(pages_spec, total_pages)

        meta = doc.metadata or {}
        title = (meta.get("title") or "").strip() or path.stem
        author = (meta.get("author") or "").strip() or "PDF para Áudio"

        pages: list[PageContent] = []
        total_chars = 0

        for page_num in selected_pages:
            page = doc.load_page(page_num - 1)
            rect = page.rect
            width = float(rect.width)
            height = float(rect.height)

            raw_blocks = page.get_text("blocks")
            text_blocks: list[TextBlock] = []

            for blk in raw_blocks:
                # Formato: (x0, y0, x1, y1, text, block_no, block_type)
                if len(blk) >= 7 and blk[6] != 0:
                    continue
                txt = (blk[4] or "").strip()
                if not txt:
                    continue
                total_chars += len(txt)
                text_blocks.append(
                    TextBlock(
                        text=txt,
                        x0=float(blk[0]),
                        y0=float(blk[1]),
                        x1=float(blk[2]),
                        y1=float(blk[3]),
                        page_number=page_num,
                        page_width=width,
                        page_height=height,
                    )
                )

            ordered_blocks = _sort_blocks_reading_order(text_blocks, width)
            pages.append(
                PageContent(
                    page_number=page_num,
                    width=width,
                    height=height,
                    blocks=ordered_blocks,
                )
            )
    finally:
        doc.close()

    if total_chars == 0:
        raise ValueError(
            "Nenhum texto selecionável foi encontrado nas páginas escolhidas. "
            "O PDF pode ser um documento escaneado (apenas imagem), exigindo OCR."
        )

    return DocumentContent(
        path=path,
        title=title,
        author=author,
        total_pages=total_pages,
        pages=pages,
    )
