"""Provedores de síntese de voz (Text-to-Speech)."""

from .base import TTSProvider
from .edge import EdgeTTSProvider, VOICE_ALIASES, list_edge_voices, resolve_voice

__all__ = [
    "TTSProvider",
    "EdgeTTSProvider",
    "VOICE_ALIASES",
    "list_edge_voices",
    "resolve_voice",
]
