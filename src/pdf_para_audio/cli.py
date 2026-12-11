"""Interface de linha de comando (CLI) para o conversor PDF para Áudio."""

from __future__ import annotations

import argparse
import asyncio
import sys

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from .pipeline import convert_pdf_to_mp3
from .tts.edge import DEFAULT_VOICE, EdgeTTSProvider, VOICE_ALIASES, list_edge_voices


def _format_duration(seconds: float) -> str:
    total = int(round(seconds))
    mins, secs = divmod(total, 60)
    hours, mins = divmod(mins, 60)
    if hours > 0:
        return f"{hours}h {mins:02d}m {secs:02d}s"
    return f"{mins}m {secs:02d}s"


def _format_size(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


def build_parser() -> argparse.ArgumentParser:
    aliases_help = ", ".join(f"{k} ({v})" for k, v in VOICE_ALIASES.items())
    parser = argparse.ArgumentParser(
        prog="pdf-para-audio",
        description="Converte arquivos PDF em áudio MP3 com leitura fluida e natural.",
    )
    parser.add_argument(
        "pdf",
        nargs="?",
        help="Caminho do arquivo .pdf de entrada.",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="Caminho do arquivo .mp3 de saída (padrão: mesmo nome do PDF).",
    )
    parser.add_argument(
        "-v",
        "--voice",
        default=DEFAULT_VOICE,
        help=f"Voz neural ou apelido ({aliases_help}). Padrão: {DEFAULT_VOICE}.",
    )
    parser.add_argument(
        "-r",
        "--rate",
        default="+0%",
        help="Velocidade da fala, ex.: '+15%%' ou '-10%%' (padrão: +0%%).",
    )
    parser.add_argument(
        "--pitch",
        default="+0Hz",
        help="Ajuste de tom, ex.: '+5Hz' ou '-5Hz' (padrão: +0Hz).",
    )
    parser.add_argument(
        "-p",
        "--pages",
        help="Páginas a converter, ex.: '1-5' ou '1,3,5-8' (padrão: todas).",
    )
    parser.add_argument(
        "--pause-ms",
        type=int,
        default=350,
        help="Pausa em milissegundos entre blocos de áudio (padrão: 350).",
    )
    parser.add_argument(
        "--max-chars",
        type=int,
        default=2600,
        help="Tamanho máximo de caracteres por chunk de TTS (padrão: 2600).",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=2,
        help="Número de requisições simultâneas ao TTS (padrão: 2).",
    )
    parser.add_argument(
        "--export-txt",
        action="store_true",
        help="Salva também o texto limpo (.limpo.txt) para conferência.",
    )
    parser.add_argument(
        "--keep-cache",
        action="store_true",
        help="Mantém os chunks temporários em .cache_pdf_audio após concluir.",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Ignora chunks salvos anteriormente no cache.",
    )
    parser.add_argument(
        "--list-voices",
        nargs="?",
        const="pt-BR",
        metavar="FILTRO",
        help="Lista vozes disponíveis (padrão: pt-BR; use 'all' para todas).",
    )
    return parser


async def _print_voices(console: Console, locale_filter: str) -> int:
    voices = await list_edge_voices(locale_filter)
    table = Table(title=f"Vozes Disponíveis (filtro: {locale_filter})")
    table.add_column("ShortName", style="cyan", no_wrap=True)
    table.add_column("Gênero", style="magenta")
    table.add_column("Idioma", style="green")

    for v in voices:
        table.add_row(
            str(v.get("ShortName", "")),
            str(v.get("Gender", "")),
            str(v.get("Locale", "")),
        )
    console.print(table)
    console.print(f"[dim]Total: {len(voices)} voz(es).[/dim]")
    return 0


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass

    console = Console()
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list_voices is not None:
        try:
            return asyncio.run(_print_voices(console, args.list_voices))
        except Exception as exc:  # noqa: BLE001
            console.print(f"[bold red]Erro ao listar vozes:[/bold red] {exc}")
            return 1

    if not args.pdf:
        parser.print_help()
        return 2

    tts = EdgeTTSProvider(
        voice=args.voice,
        rate=args.rate,
        pitch=args.pitch,
    )

    try:
        result = asyncio.run(
            convert_pdf_to_mp3(
                pdf_path=args.pdf,
                tts=tts,
                output_mp3=args.output,
                pages_spec=args.pages,
                max_chunk_chars=args.max_chars,
                concurrency=args.concurrency,
                pause_ms=args.pause_ms,
                export_txt=args.export_txt,
                keep_cache=args.keep_cache,
                use_cache=not args.no_cache,
                console=console,
            )
        )
    except KeyboardInterrupt:
        console.print("\n[yellow]Conversão interrompida pelo usuário. O cache foi mantido para retomada.[/yellow]")
        return 130
    except Exception as exc:  # noqa: BLE001
        console.print(f"\n[bold red]Erro na conversão:[/bold red] {exc}")
        return 1

    summary = Table.grid(padding=(0, 2))
    summary.add_column(style="bold")
    summary.add_column()
    summary.add_row("Arquivo MP3:", str(result.output_mp3))
    summary.add_row("Duração:", _format_duration(result.duration_seconds))
    summary.add_row("Tamanho:", _format_size(result.file_size_bytes))
    summary.add_row("Voz utilizada:", result.voice)
    summary.add_row(
        "Páginas lidas:", f"{result.pages_processed} de {result.total_pages}"
    )
    summary.add_row(
        "Blocos TTS:",
        f"{result.chunks_total} ({result.chunks_from_cache} reaproveitado(s) do cache)",
    )
    if result.exported_txt:
        summary.add_row("Texto limpo:", str(result.exported_txt))

    console.print()
    console.print(
        Panel(
            summary,
            title="[bold green]Conversão Concluída[/bold green]",
            expand=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
