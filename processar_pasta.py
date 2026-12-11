"""Processa automaticamente todos os PDFs da pasta 'pdf/' e salva os MP3 em 'pdf-audio/'."""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from rich.console import Console  # noqa: E402
from rich.panel import Panel  # noqa: E402
from rich.table import Table  # noqa: E402

from pdf_para_audio.pipeline import convert_pdf_to_mp3  # noqa: E402
from pdf_para_audio.tts.edge import DEFAULT_VOICE, EdgeTTSProvider, VOICE_ALIASES  # noqa: E402


def build_parser() -> argparse.ArgumentParser:
    aliases_help = ", ".join(f"{k} ({v})" for k, v in VOICE_ALIASES.items())
    parser = argparse.ArgumentParser(
        prog="processar_pasta.py",
        description="Converte automaticamente todos os PDFs da pasta 'pdf' para MP3 na pasta 'pdf-audio'.",
    )
    parser.add_argument(
        "--input-dir",
        default=str(ROOT / "pdf"),
        help="Pasta de entrada dos PDFs (padrão: ./pdf).",
    )
    parser.add_argument(
        "--output-dir",
        default=str(ROOT / "pdf-audio"),
        help="Pasta de saída dos arquivos MP3 (padrão: ./pdf-audio).",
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
        help="Velocidade da fala, ex.: '+10%%' ou '-10%%' (padrão: +0%%).",
    )
    parser.add_argument(
        "--pitch",
        default="+0Hz",
        help="Ajuste de tom, ex.: '+5Hz' ou '-5Hz' (padrão: +0Hz).",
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
        help="Tamanho máximo de caracteres por bloco TTS (padrão: 2600).",
    )
    parser.add_argument(
        "--concurrency",
        type=int,
        default=2,
        help="Requisições simultâneas ao TTS (padrão: 2).",
    )
    parser.add_argument(
        "--export-txt",
        action="store_true",
        help="Salva também o texto limpo (.limpo.txt) junto ao MP3.",
    )
    parser.add_argument(
        "-f",
        "--force",
        action="store_true",
        help="Reprocessa mesmo que o arquivo .mp3 já exista em 'pdf-audio'.",
    )
    return parser


async def process_folder(args: argparse.Namespace, console: Console) -> int:
    input_dir = Path(args.input_dir).expanduser().resolve()
    output_dir = Path(args.output_dir).expanduser().resolve()

    input_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    pdf_files = sorted(
        p for p in input_dir.rglob("*") if p.is_file() and p.suffix.lower() == ".pdf"
    )

    console.print(
        Panel.fit(
            f"[bold]Pasta de entrada:[/bold] {input_dir}\n"
            f"[bold]Pasta de saída:[/bold]   {output_dir}\n"
            f"[bold]PDFs encontrados:[/bold] {len(pdf_files)}",
            title="[bold cyan]PDF para Áudio — Processamento em Lote[/bold cyan]",
        )
    )

    if not pdf_files:
        console.print(
            f"\n[yellow]Nenhum arquivo .pdf encontrado em '{input_dir}'.[/yellow]\n"
            "Coloque um ou mais arquivos PDF nessa pasta e execute novamente."
        )
        return 0

    tts = EdgeTTSProvider(
        voice=args.voice,
        rate=args.rate,
        pitch=args.pitch,
    )

    converted = 0
    skipped = 0
    failed = 0

    for idx, pdf_file in enumerate(pdf_files, start=1):
        rel = pdf_file.relative_to(input_dir)
        out_mp3 = (output_dir / rel).with_suffix(".mp3")

        console.print(f"\n[bold]=== [{idx}/{len(pdf_files)}] {rel} ===[/bold]")

        if out_mp3.exists() and out_mp3.stat().st_size > 0 and not args.force:
            console.print(
                f"[dim]Pulando (já existe): {out_mp3.name}. Use --force para regerar.[/dim]"
            )
            skipped += 1
            continue

        try:
            res = await convert_pdf_to_mp3(
                pdf_path=pdf_file,
                tts=tts,
                output_mp3=out_mp3,
                max_chunk_chars=args.max_chars,
                concurrency=args.concurrency,
                pause_ms=args.pause_ms,
                export_txt=args.export_txt,
                console=console,
            )
            mins, secs = divmod(int(round(res.duration_seconds)), 60)
            console.print(
                f"[green]OK:[/green] salvo em [bold]{res.output_mp3}[/bold] "
                f"({mins}m {secs:02d}s | {res.file_size_bytes / 1024:.1f} KB)"
            )

            out_pdf = output_dir / rel
            out_pdf.parent.mkdir(parents=True, exist_ok=True)
            if out_pdf.exists():
                out_pdf.unlink()
            shutil.move(str(pdf_file), str(out_pdf))
            console.print(f"[dim]PDF movido para: {out_pdf}[/dim]")

            converted += 1
        except Exception as exc:  # noqa: BLE001
            console.print(f"[bold red]Falha em {rel}:[/bold red] {exc}")
            failed += 1

    summary = Table.grid(padding=(0, 2))
    summary.add_column(style="bold")
    summary.add_column()
    summary.add_row("Convertidos agora:", f"[green]{converted}[/green]")
    summary.add_row("Pulados (já existiam):", f"[yellow]{skipped}[/yellow]")
    summary.add_row("Com erro:", f"[red]{failed}[/red]" if failed else "0")
    summary.add_row("Pasta de saída:", str(output_dir))

    console.print()
    console.print(Panel(summary, title="[bold]Resumo Final[/bold]", expand=False))
    return 1 if failed > 0 else 0


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass

    console = Console()
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        return asyncio.run(process_folder(args, console))
    except KeyboardInterrupt:
        console.print("\n[yellow]Execução interrompida pelo usuário.[/yellow]")
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
