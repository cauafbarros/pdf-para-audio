"""Limpeza e normalização de texto extraído de PDF para leitura natural em voz alta."""

from __future__ import annotations

from collections import Counter
import re
from urllib.parse import urlparse

from .extractor import DocumentContent, PageContent, TextBlock

_LIGATURES = str.maketrans(
    {
        "ﬁ": "fi",
        "ﬂ": "fl",
        "ﬀ": "ff",
        "ﬃ": "ffi",
        "ﬄ": "ffl",
        "\u00a0": " ",
        "\u200b": "",
        "\u00ad": "",
    }
)

_STANDALONE_PAGE_NUM_RE = re.compile(
    r"^\s*(?:[-–—|•]*\s*)?(?:p(?:ág(?:ina)?|ag)?\.?\s*)?\d{1,4}"
    r"(?:\s*(?:/|de|of)\s*\d{1,4})?(?:\s*[-–—|•]*)?\s*$",
    re.IGNORECASE,
)
_HYPHEN_BREAK_RE = re.compile(r"([A-Za-zÀ-ÖØ-öø-ÿ]{2,})-\s*\n\s*([a-zà-öø-ÿ]{2,})")
_TOC_DOTS_RE = re.compile(r"\s*\.{4,}\s*\d+\s*$", re.MULTILINE)
_DECORATIVE_LINE_RE = re.compile(r"^\s*[-=_*~•]{3,}\s*$", re.MULTILINE)
_URL_RE = re.compile(r"https?://[^\s<>()\[\]\"']+")
_CITATION_BRACKETS_RE = re.compile(r"\s*\[(?:\d+(?:\s*[-,–]\s*\d+)*)\]")
_BULLET_START_RE = re.compile(r"^\s*(?:[-•*▪◦]|\d{1,3}[.)]|[a-zA-Z][.)])\s+")
_TERMINAL_PUNCT_RE = re.compile(r"[.!?…:;]\s*[\"')»”]*$")
_MULTI_SPACE_RE = re.compile(r"[ \t]{2,}")

_ABBREVIATIONS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bpág\.\s*(?=\d)", re.IGNORECASE), "página "),
    (re.compile(r"\bpágs\.\s*(?=\d)", re.IGNORECASE), "páginas "),
    (re.compile(r"\bcap\.\s*(?=\d|[IVXLCDM]+\b)", re.IGNORECASE), "capítulo "),
    (re.compile(r"\bfig\.\s*(?=\d)", re.IGNORECASE), "figura "),
]


def _margin_signature(text: str) -> str:
    """Normaliza um texto de margem trocando números por '#' para detectar repetição."""
    cleaned = text.translate(_LIGATURES).strip().lower()
    cleaned = re.sub(r"\d+", "#", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned


def _is_margin_block(block: TextBlock) -> bool:
    if block.page_height <= 0:
        return False
    top_limit = block.page_height * 0.11
    bottom_limit = block.page_height * 0.89
    return block.y1 <= top_limit or block.y0 >= bottom_limit


def _detect_repeated_margins(pages: list[PageContent]) -> set[str]:
    """Identifica assinaturas de cabeçalhos/rodapés que se repetem entre páginas."""
    if len(pages) < 3:
        return set()

    counts: Counter[str] = Counter()
    for page in pages:
        seen_on_page: set[str] = set()
        for blk in page.blocks:
            if _is_margin_block(blk) and len(blk.text.strip()) <= 140:
                sig = _margin_signature(blk.text)
                if sig:
                    seen_on_page.add(sig)
        for sig in seen_on_page:
            counts[sig] += 1

    threshold = max(2, int(len(pages) * 0.4))
    return {sig for sig, count in counts.items() if count >= threshold}


def _simplify_url(match: re.Match[str]) -> str:
    url = match.group(0).rstrip(".,;:!?)")
    trailing = match.group(0)[len(url) :]
    if len(url) <= 32:
        return match.group(0)
    parsed = urlparse(url)
    host = (parsed.netloc or "").removeprefix("www.")
    if host:
        return f"link em {host}{trailing}"
    return f"link externo{trailing}"


def clean_block_text(raw_text: str) -> str:
    """Limpa um bloco individual de texto reconstruindo linhas e pontuação para fala."""
    text = raw_text.translate(_LIGATURES)
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # Remove linhas puramente decorativas e pontilhados de sumário
    text = _DECORATIVE_LINE_RE.sub("", text)
    text = _TOC_DOTS_RE.sub("", text)

    # Une palavras separadas por hifenização de quebra de linha
    text = _HYPHEN_BREAK_RE.sub(r"\1\2", text)

    # Reconstrói linhas internas preservando itens de lista
    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
    if not lines:
        return ""

    rebuilt_lines: list[str] = []
    current: list[str] = []

    for ln in lines:
        if _BULLET_START_RE.match(ln):
            if current:
                rebuilt_lines.append(" ".join(current))
                current = []
            # Remove marcador visual simples e garante pausa no fim do item
            item_txt = _BULLET_START_RE.sub("", ln).strip()
            if item_txt and not _TERMINAL_PUNCT_RE.search(item_txt):
                item_txt += "."
            if item_txt:
                rebuilt_lines.append(item_txt)
        else:
            current.append(ln)

    if current:
        rebuilt_lines.append(" ".join(current))

    joined = "\n".join(rebuilt_lines)

    # Simplifica URLs longas e remove colchetes de citação numérica [1], [2, 3]
    joined = _URL_RE.sub(_simplify_url, joined)
    joined = _CITATION_BRACKETS_RE.sub("", joined)

    for pattern, replacement in _ABBREVIATIONS:
        joined = pattern.sub(replacement, joined)

    joined = _MULTI_SPACE_RE.sub(" ", joined).strip()
    if not joined:
        return ""

    # Se parece um título/subtítulo curto sem pontuação final, adiciona ponto para pausa natural
    if "\n" not in joined and len(joined) <= 95 and not _TERMINAL_PUNCT_RE.search(joined):
        joined += "."

    return joined


def clean_document(doc: DocumentContent) -> str:
    """Limpa todas as páginas extraídas e retorna o texto consolidado pronto para chunking."""
    repeated_margins = _detect_repeated_margins(doc.pages)
    cleaned_paragraphs: list[str] = []

    for page in doc.pages:
        for blk in page.blocks:
            raw = blk.text.strip()
            if not raw:
                continue

            # Descarta números de página isolados na margem superior ou inferior
            if (
                blk.page_height > 0
                and (blk.y1 <= blk.page_height * 0.13 or blk.y0 >= blk.page_height * 0.87)
                and _STANDALONE_PAGE_NUM_RE.match(raw)
            ):
                continue

            # Descarta cabeçalhos/rodapés repetitivos
            if _is_margin_block(blk) and len(raw) <= 140:
                if _margin_signature(raw) in repeated_margins:
                    continue

            cleaned = clean_block_text(raw)
            if cleaned:
                cleaned_paragraphs.append(cleaned)

    # Junta parágrafos que terminaram abertos no fim de uma página e continuam na próxima
    merged: list[str] = []
    for para in cleaned_paragraphs:
        if (
            merged
            and not _TERMINAL_PUNCT_RE.search(merged[-1])
            and para[0].islower()
        ):
            merged[-1] = f"{merged[-1]} {para}"
        else:
            merged.append(para)

    final_text = "\n\n".join(merged).strip()
    if not final_text:
        raise ValueError("Após a limpeza, não restou texto válido para síntese de voz.")
    return final_text
