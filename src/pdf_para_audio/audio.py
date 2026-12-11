"""Montagem final do arquivo MP3, inserção de pausas e gravação de metadados ID3."""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import tempfile

import imageio_ffmpeg
from mutagen.id3 import ID3, ID3NoHeaderError, TALB, TCON, TIT2, TPE1
from mutagen.mp3 import MP3


def get_ffmpeg_binary() -> str:
    """Retorna o caminho do ffmpeg do sistema ou o embutido pelo imageio-ffmpeg."""
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def _ffmpeg_escape_concat_path(path: Path) -> str:
    posix = path.resolve().as_posix()
    return posix.replace("'", "'\\''")


def merge_mp3_chunks(
    chunk_files: list[Path],
    output_path: Path,
    pause_ms: int = 350,
    bitrate: str = "96k",
) -> None:
    """Concatena os chunks MP3 com pausas suaves e cabeçalho de duração válido."""
    if not chunk_files:
        raise ValueError("Nenhum chunk de áudio para concatenar.")

    ffmpeg_bin = get_ffmpeg_binary()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="pdf_audio_merge_") as tmp_dir_str:
        tmp_dir = Path(tmp_dir_str)
        silence_path: Path | None = None

        if len(chunk_files) > 1 and pause_ms > 0:
            silence_path = tmp_dir / "silence.mp3"
            pause_sec = f"{pause_ms / 1000.0:.3f}"
            silence_cmd = [
                ffmpeg_bin,
                "-y",
                "-f",
                "lavfi",
                "-i",
                "anullsrc=r=24000:cl=mono",
                "-t",
                pause_sec,
                "-c:a",
                "libmp3lame",
                "-b:a",
                bitrate,
                str(silence_path),
            ]
            res = subprocess.run(silence_cmd, capture_output=True, text=True, check=False)
            if res.returncode != 0:
                raise RuntimeError(f"Erro ao gerar silêncio no ffmpeg: {res.stderr[-400:]}")

        concat_list = tmp_dir / "concat.txt"
        lines: list[str] = []
        for idx, chunk_file in enumerate(chunk_files):
            if not chunk_file.exists() or chunk_file.stat().st_size == 0:
                raise FileNotFoundError(f"Chunk ausente ou vazio: {chunk_file}")
            lines.append(f"file '{_ffmpeg_escape_concat_path(chunk_file)}'")
            if silence_path is not None and idx < len(chunk_files) - 1:
                lines.append(f"file '{_ffmpeg_escape_concat_path(silence_path)}'")

        concat_list.write_text("\n".join(lines) + "\n", encoding="utf-8")

        merged_tmp = tmp_dir / "merged.mp3"
        merge_cmd = [
            ffmpeg_bin,
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_list),
            "-vn",
            "-ar",
            "24000",
            "-ac",
            "1",
            "-c:a",
            "libmp3lame",
            "-b:a",
            bitrate,
            str(merged_tmp),
        ]
        res = subprocess.run(merge_cmd, capture_output=True, text=True, check=False)
        if res.returncode != 0 or not merged_tmp.exists():
            raise RuntimeError(f"Erro ao unir MP3 com ffmpeg: {res.stderr[-500:]}")

        shutil.move(str(merged_tmp), str(output_path))


def write_id3_tags(mp3_path: Path, title: str, author: str, album: str) -> float:
    """Grava tags ID3v2 no MP3 final e retorna a duração total em segundos."""
    try:
        tags = ID3(mp3_path)
    except ID3NoHeaderError:
        tags = ID3()

    tags.delall("TIT2")
    tags.delall("TPE1")
    tags.delall("TALB")
    tags.delall("TCON")

    tags.add(TIT2(encoding=3, text=title))
    tags.add(TPE1(encoding=3, text=author))
    tags.add(TALB(encoding=3, text=album))
    tags.add(TCON(encoding=3, text="Audiobook"))
    tags.save(mp3_path)

    audio_info = MP3(mp3_path)
    return float(audio_info.info.length)
