"""Orquestração completa do pipeline PDF -> Texto Limpo -> Chunks -> TTS -> MP3."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path
import shutil

from rich.console import Console
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
    TimeElapsedColumn,
)

from .audio import merge_mp3_chunks, write_id3_tags
from .chunker import TextChunk, chunk_text
from .cleaner import clean_document
from .extractor import extract_pdf
from .tts.base import TTSProvider


@dataclass
class ConversionResult:
    pdf_path: Path
    output_mp3: Path
    exported_txt: Path | None
    pages_processed: int
    total_pages: int
    total_chars: int
    chunks_total: int
    chunks_from_cache: int
    duration_seconds: float
    file_size_bytes: int
    voice: str


async def convert_pdf_to_mp3(
    pdf_path: str | Path,
    tts: TTSProvider,
    output_mp3: str | Path | None = None,
    pages_spec: str | None = None,
    max_chunk_chars: int = 2600,
    concurrency: int = 2,
    pause_ms: int = 350,
    export_txt: bool = False,
    keep_cache: bool = False,
    use_cache: bool = True,
    console: Console | None = None,
) -> ConversionResult:
    """Executa todas as etapas para transformar um PDF em um arquivo MP3."""
    ui = console or Console()
    src_pdf = Path(pdf_path).expanduser().resolve()
    out_mp3 = (
        Path(output_mp3).expanduser().resolve()
        if output_mp3
        else src_pdf.with_suffix(".mp3")
    )

    ui.print(f"[bold cyan]1/4[/bold cyan] Extraindo texto de [bold]{src_pdf.name}[/bold]...")
    doc = extract_pdf(src_pdf, pages_spec=pages_spec)

    ui.print(
        f"[bold cyan]2/4[/bold cyan] Limpando e normalizando texto "
        f"({len(doc.pages)}/{doc.total_pages} página(s))..."
    )
    cleaned_text = clean_document(doc)

    txt_path: Path | None = None
    if export_txt:
        txt_path = out_mp3.with_suffix(".limpo.txt")
        txt_path.parent.mkdir(parents=True, exist_ok=True)
        txt_path.write_text(cleaned_text, encoding="utf-8")
        ui.print(f"      Texto limpo salvo em: [dim]{txt_path}[/dim]")

    chunks = chunk_text(cleaned_text, max_chars=max_chunk_chars)
    if not chunks:
        raise ValueError("Nenhum bloco de texto gerado para conversão.")

    cache_dir = out_mp3.parent / ".cache_pdf_audio" / out_mp3.stem
    cache_dir.mkdir(parents=True, exist_ok=True)

    ui.print(
        f"[bold cyan]3/4[/bold cyan] Sintetizando áudio em [bold]{len(chunks)}[/bold] bloco(s) "
        f"({len(cleaned_text):,} caracteres | voz: [green]{tts.voice}[/green])..."
    )

    semaphore = asyncio.Semaphore(max(1, concurrency))
    chunk_paths: list[Path] = [Path()] * len(chunks)
    cached_count = 0

    progress = Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        MofNCompleteColumn(),
        TimeElapsedColumn(),
        console=ui,
    )

    async def process_chunk(chunk: TextChunk, task_id: int) -> None:
        nonlocal cached_count
        key = chunk.cache_key(tts.voice, tts.rate, tts.pitch)
        cpath = cache_dir / f"chunk_{chunk.index:04d}_{key}.mp3"

        if use_cache and cpath.exists() and cpath.stat().st_size > 0:
            cached_count += 1
            chunk_paths[chunk.index] = cpath
            progress.advance(task_id, 1)
            return

        async with semaphore:
            await tts.synthesize(chunk.text, cpath)
            chunk_paths[chunk.index] = cpath
            progress.advance(task_id, 1)

    with progress:
        tid = progress.add_task("Gerando voz...", total=len(chunks))
        await asyncio.gather(*(process_chunk(ch, tid) for ch in chunks))

    ui.print(f"[bold cyan]4/4[/bold cyan] Unindo áudio e gravando metadados em [bold]{out_mp3.name}[/bold]...")
    merge_mp3_chunks(chunk_paths, out_mp3, pause_ms=pause_ms)
    duration = write_id3_tags(
        out_mp3,
        title=doc.title,
        author=f"{doc.author} ({tts.voice})",
        album=src_pdf.stem,
    )

    if not keep_cache and cache_dir.exists():
        shutil.rmtree(cache_dir, ignore_errors=True)
        parent_cache = cache_dir.parent
        if parent_cache.exists() and not any(parent_cache.iterdir()):
            parent_cache.rmdir()

    return ConversionResult(
        pdf_path=src_pdf,
        output_mp3=out_mp3,
        exported_txt=txt_path,
        pages_processed=len(doc.pages),
        total_pages=doc.total_pages,
        total_chars=len(cleaned_text),
        chunks_total=len(chunks),
        chunks_from_cache=cached_count,
        duration_seconds=duration,
        file_size_bytes=out_mp3.stat().st_size,
        voice=tts.voice,
    )
