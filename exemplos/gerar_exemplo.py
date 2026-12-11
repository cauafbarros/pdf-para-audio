"""Gera um PDF de demonstração de 3 páginas para testar limpeza e síntese de áudio."""

from __future__ import annotations

from pathlib import Path

try:
    import pymupdf as fitz
except ImportError:
    import fitz  # type: ignore[no-redef]


def create_sample_pdf(dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    doc.set_metadata(
        {
            "title": "Demonstração PDF para Áudio",
            "author": "Protótipo Cercomp",
        }
    )

    pages_body = [
        [
            (72, 110, 16, "Introdução ao Conversor de PDF para Áudio"),
            (
                72,
                150,
                11,
                "Este documento foi gerado para testar a transforma-\n"
                "ção automática de arquivos PDF em áudio MP3 com leitura\n"
                "natural em português brasileiro [1].",
            ),
            (
                72,
                220,
                11,
                "Repare que cabeçalhos repetidos no topo da página e a\n"
                "numeração no rodapé são removidos automaticamente antes\n"
                "da síntese de voz, evitando interrupções irritantes.",
            ),
        ],
        [
            (72, 110, 14, "Principais Recursos do Protótipo"),
            (
                72,
                150,
                11,
                "- Reconstrução inteligente de palavras separadas por hífen\n"
                "- Pausas suaves entre títulos, itens de lista e parágrafos\n"
                "- Retomada automática via cache em documentos longos",
            ),
            (
                72,
                230,
                11,
                "Para mais detalhes técnicos, consulte https://exemplo.org/documentacao/muito/longa/com/parametros?utm_source=pdf "
                "durante os seus testes.",
            ),
        ],
        [
            (72, 110, 14, "Conclusão"),
            (
                72,
                150,
                11,
                "Se você está ouvindo esta frase com fluidez, sem ouvir\n"
                "números de página nem palavras cortadas ao meio, o protó-\n"
                "tipo funcionou perfeitamente!",
            ),
        ],
    ]

    for idx, items in enumerate(pages_body, start=1):
        page = doc.new_page(width=595, height=842)  # A4
        # Cabeçalho repetido (deve ser ignorado pelo cleaner)
        page.insert_text(
            (72, 42),
            "Apostila de Demonstração — Projeto PDF para Áudio",
            fontsize=9,
            fontname="helv",
        )
        for x, y, size, text in items:
            page.insert_textbox(
                fitz.Rect(x, y, 523, y + 90),
                text,
                fontsize=size,
                fontname="helv",
            )
        # Rodapé com número de página (deve ser ignorado pelo cleaner)
        page.insert_text(
            (255, 805),
            f"Página {idx} de {len(pages_body)}",
            fontsize=9,
            fontname="helv",
        )

    doc.save(dest)
    doc.close()
    return dest


if __name__ == "__main__":
    target = Path(__file__).resolve().parent / "exemplo_teste.pdf"
    created = create_sample_pdf(target)
    print(f"PDF de exemplo criado em: {created}")
