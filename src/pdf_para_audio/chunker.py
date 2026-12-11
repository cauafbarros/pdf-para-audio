"""Segmentação inteligente de texto em blocos adequados para síntese de voz (TTS)."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import re

_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?…:;])\s+")


@dataclass(frozen=True)
class TextChunk:
    index: int
    text: str

    def cache_key(self, voice: str, rate: str, pitch: str) -> str:
        payload = f"{voice}|{rate}|{pitch}|{self.text}".encode("utf-8")
        return hashlib.sha256(payload).hexdigest()[:24]


def _split_long_piece(piece: str, max_chars: int) -> list[str]:
    """Divide um trecho maior que max_chars respeitando frases e, em último caso, palavras."""
    if len(piece) <= max_chars:
        return [piece]

    sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(piece) if s.strip()]
    parts: list[str] = []
    buffer = ""

    for sent in sentences:
        if len(sent) > max_chars:
            if buffer:
                parts.append(buffer)
                buffer = ""
            parts.extend(_split_by_words(sent, max_chars))
            continue

        candidate = f"{buffer} {sent}".strip() if buffer else sent
        if len(candidate) <= max_chars:
            buffer = candidate
        else:
            if buffer:
                parts.append(buffer)
            buffer = sent

    if buffer:
        parts.append(buffer)
    return parts


def _split_by_words(text: str, max_chars: int) -> list[str]:
    words = text.split()
    parts: list[str] = []
    current: list[str] = []
    current_len = 0

    for word in words:
        extra = len(word) + (1 if current else 0)
        if current and current_len + extra > max_chars:
            parts.append(" ".join(current))
            current = [word]
            current_len = len(word)
        else:
            current.append(word)
            current_len += extra

    if current:
        parts.append(" ".join(current))
    return parts


def chunk_text(text: str, max_chars: int = 2600) -> list[TextChunk]:
    """Agrupa parágrafos em chunks de até max_chars sem cortar frases ao meio."""
    if max_chars < 200:
        raise ValueError("max_chars deve ser pelo menos 200 caracteres.")

    paragraphs = [p.strip() for p in re.split(r"\n{2,}", text.strip()) if p.strip()]
    if not paragraphs:
        return []

    raw_chunks: list[str] = []
    current_paras: list[str] = []
    current_len = 0

    for para in paragraphs:
        if len(para) > max_chars:
            if current_paras:
                raw_chunks.append("\n\n".join(current_paras))
                current_paras = []
                current_len = 0
            raw_chunks.extend(_split_long_piece(para, max_chars))
            continue

        sep_len = 2 if current_paras else 0
        if current_paras and (current_len + sep_len + len(para) > max_chars):
            raw_chunks.append("\n\n".join(current_paras))
            current_paras = [para]
            current_len = len(para)
        else:
            current_paras.append(para)
            current_len += sep_len + len(para)

    if current_paras:
        raw_chunks.append("\n\n".join(current_paras))

    return [TextChunk(index=i, text=chunk) for i, chunk in enumerate(raw_chunks)]
