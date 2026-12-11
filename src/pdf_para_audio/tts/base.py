"""Interface base para provedores de síntese de voz (TTS)."""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path


class TTSProvider(ABC):
    """Contrato comum para qualquer motor de TTS (online ou offline)."""

    voice: str
    rate: str
    pitch: str

    @abstractmethod
    async def synthesize(self, text: str, output_path: Path) -> None:
        """Sintetiza `text` e grava o áudio resultante em `output_path`."""
