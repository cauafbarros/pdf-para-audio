"""Provedor TTS baseado no Microsoft Edge Neural Voices (edge-tts)."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

import edge_tts

from .base import TTSProvider

DEFAULT_VOICE = "pt-BR-FranciscaNeural"

VOICE_ALIASES: dict[str, str] = {
    "francisca": "pt-BR-FranciscaNeural",
    "antonio": "pt-BR-AntonioNeural",
    "antônio": "pt-BR-AntonioNeural",
    "thalita": "pt-BR-ThalitaMultilingualNeural",
}


def resolve_voice(voice: str | None) -> str:
    if not voice or not voice.strip():
        return DEFAULT_VOICE
    key = voice.strip().lower()
    return VOICE_ALIASES.get(key, voice.strip())


def normalize_rate(rate: str | None) -> str:
    if not rate or not rate.strip():
        return "+0%"
    val = rate.strip()
    if not val.endswith("%"):
        val += "%"
    if not val.startswith(("+", "-")):
        val = "+" + val
    return val


def normalize_pitch(pitch: str | None) -> str:
    if not pitch or not pitch.strip():
        return "+0Hz"
    val = pitch.strip()
    if not val.lower().endswith("hz"):
        val += "Hz"
    if not val.startswith(("+", "-")):
        val = "+" + val
    return val


async def list_edge_voices(locale_filter: str | None = "pt-BR") -> list[dict[str, Any]]:
    voices = await edge_tts.list_voices()
    if not locale_filter or locale_filter.lower() in ("all", "todas", "*"):
        return voices
    needle = locale_filter.strip().lower()
    return [
        v
        for v in voices
        if needle in (v.get("Locale") or "").lower()
        or needle in (v.get("ShortName") or "").lower()
    ]


class EdgeTTSProvider(TTSProvider):
    """Sintetiza áudio MP3 usando vozes neurais gratuitas via edge-tts."""

    def __init__(
        self,
        voice: str = DEFAULT_VOICE,
        rate: str = "+0%",
        pitch: str = "+0Hz",
        max_retries: int = 4,
    ) -> None:
        self.voice = resolve_voice(voice)
        self.rate = normalize_rate(rate)
        self.pitch = normalize_pitch(pitch)
        self.max_retries = max_retries

    async def synthesize(self, text: str, output_path: Path) -> None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = output_path.with_suffix(".part.mp3")

        last_err: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            try:
                communicate = edge_tts.Communicate(
                    text=text,
                    voice=self.voice,
                    rate=self.rate,
                    pitch=self.pitch,
                )
                await communicate.save(str(tmp_path))
                if not tmp_path.exists() or tmp_path.stat().st_size == 0:
                    raise RuntimeError("O arquivo de áudio gerado veio vazio.")
                tmp_path.replace(output_path)
                return
            except Exception as exc:  # noqa: BLE001
                last_err = exc
                if tmp_path.exists():
                    tmp_path.unlink(missing_ok=True)
                if attempt < self.max_retries:
                    await asyncio.sleep(1.2 * (2 ** (attempt - 1)))

        raise RuntimeError(
            f"Falha ao sintetizar áudio com edge-tts após {self.max_retries} tentativas: {last_err}"
        ) from last_err
