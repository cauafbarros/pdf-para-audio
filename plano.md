# Plano do Projeto: PDF para Áudio (.mp3)

## 1. Objetivo
Criar uma ferramenta na pasta `pdf-para-audio` capaz de receber um arquivo `.pdf` e convertê-lo em um arquivo de áudio `.mp3` com leitura natural, fluida e agradável, evitando os problemas clássicos de conversão direta (leitura de números de página, cabeçalhos repetidos, palavras quebradas por hifenização e pausas artificiais no meio de frases).

---

## 2. Diagnóstico Inicial do Ambiente
Durante a preparação deste plano, foi verificado no ambiente local:
- Pasta `pdf-para-audio/`: atualmente vazia.
- `Python 3.14.3` e `Node.js v24.20.0` disponíveis.
- `ffmpeg`: **não encontrado no PATH**.

> **Ponto de atenção:** Como o `Python 3.14` é muito recente, algumas bibliotecas com extensões nativas podem ainda não ter *wheels* pré-compiladas. Ao iniciar a implementação, o primeiro passo deve ser validar a criação do `.venv` e a instalação das dependências escolhidas. Para o `ffmpeg`, pode-se instalar via `winget` ou embutir via pacote Python (`imageio-ffmpeg`) para evitar dependência manual no sistema.

---

## 3. Arquitetura do Pipeline

O processo será dividido em 5 etapas independentes e testáveis:

```text
[PDF] -> 1. Extração -> 2. Limpeza/Normalização -> 3. Chunking -> 4. Síntese (TTS) -> 5. Montagem MP3
```

### Etapa 1: Extração de Texto (`extractor`)
- **Biblioteca principal sugerida:** `PyMuPDF` (`fitz`), por ser rápida, precisa e fornecer coordenadas dos blocos de texto (essencial para identificar cabeçalhos, rodapés e múltiplas colunas).
  - *Alternativa pura em Python:* `pypdf` ou `pdfplumber` (caso haja incompatibilidade de wheel no Python 3.14).
- **Ordenação de leitura:** Garantir leitura correta em PDFs de 2+ colunas (ordenando blocos por coluna/posição, não apenas por linha Y global).
- **Metadados e Sumário:** Extrair título, autor e *Table of Contents* (TOC / bookmarks), caso existam no PDF.
- **PDFs escaneados (OCR - Fase posterior/opcional):** Detectar páginas sem texto selecionável e sinalizar ao usuário (ou acionar fallback com `pytesseract` / `ocrmypdf`).

### Etapa 2: Limpeza e Normalização para Fala (`cleaner`)
Texto feito para leitura visual soa mal quando lido em voz alta. O limpador deve:
- **Remover ruídos repetitivos:** Identificar e descartar cabeçalhos, rodapés e números de página isolados (analisando blocos recorrentes nas margens superior/inferior entre páginas).
- **Reconstruir palavras e parágrafos:**
  - Unir palavras quebradas por hífen no fim da linha (`desen-\nvolvimento` → `desenvolvimento`).
  - Unir quebras de linha dentro do mesmo parágrafo para evitar pausas erradas do TTS.
- **Tratar elementos não-textuais:**
  - Remover ou resumir URLs muito longas, referências numéricas soltas (`[12]`), e símbolos decorativos (`---`, `***`).
  - Expandir abreviações comuns quando útil (ex.: `pág.` → `página`, `cap.` → `capítulo`).
- **Marcadores de pausa:** Garantir pontuação ou quebras explícitas após títulos e subtítulos para que o narrador faça pausas naturais.

### Etapa 3: Segmentação / Chunking (`chunker`)
Motores TTS possuem limites de caracteres ou de duração por requisição, e textos longos precisam de tolerância a falhas:
- Dividir o texto limpo em blocos (*chunks*) de aproximadamente **2.000 a 3.500 caracteres**.
- **Regra de ouro:** nunca cortar no meio de uma palavra ou frase — priorizar quebra por parágrafo e, em último caso, por fim de sentença (`.`, `!`, `?`).
- Gerar um hash por chunk para permitir **cache e retomada** caso um PDF grande (ex.: livro) falhe no meio da conversão.

### Etapa 4: Síntese de Voz / TTS (`tts`)
Usar uma interface abstrata (`TTSProvider`) para permitir trocar o motor sem alterar o resto do código:

1. **Opção Padrão (MVP) — `edge-tts` (Online, gratuito, alta naturalidade):**
   - Utiliza as vozes neurais da Microsoft Edge (ex.: `pt-BR-AntonioNeural`, `pt-BR-FranciscaNeural`, `en-US-AndrewNeural`).
   - Gera `.mp3` diretamente e permite controlar velocidade (`--rate`) e tom (`--pitch`).
   - *Limitação:* exige conexão com a internet e depende de endpoint não-oficial (exige retry com backoff).
2. **Opção Offline / Local — `Piper TTS` ou `Kokoro` (Futuro/Opcional):**
   - Roda 100% local, sem limite de requisições e com privacidade total para documentos sensíveis.
   - Gera áudio WAV, exigindo conversão para MP3 via `ffmpeg`.
3. **Opção API Comercial — OpenAI TTS / ElevenLabs (Opcional):**
   - Qualidade premium mediante chave de API do usuário.

### Etapa 5: Montagem Final e Metadados MP3 (`audio`)
- **Concatenação:** Unir os arquivos de áudio gerados na ordem exata, inserindo pequenos silêncios configuráveis (ex.: 400ms entre parágrafos/seções e 1s entre capítulos).
- **Correção de container MP3:** Concatenar bytes MP3 diretamente pode quebrar a barra de tempo/duração em players devido aos cabeçalhos Xing/VBR. Passar pelo `ffmpeg` (ou `pydub` + `imageio-ffmpeg`) garante um `.mp3` válido com duração exata e volume normalizado.
- **Tags ID3 (`mutagen`):** Preencher título, autor/narrador e álbum no `.mp3` final a partir dos metadados do PDF.

---

## 4. Estrutura de Diretórios Planejada

```text
pdf-para-audio/
├── plano.md
├── README.md
├── pyproject.toml
├── requirements.txt
├── src/
│   └── pdf_para_audio/
│       ├── __init__.py
│       ├── cli.py           # Interface de linha de comando
│       ├── pipeline.py      # Orquestração ponta a ponta + cache/progresso
│       ├── extractor.py     # Leitura do PDF, detecção de colunas e metadados
│       ├── cleaner.py       # Limpeza de ruídos, hifenização e normalização
│       ├── chunker.py       # Quebra inteligente em blocos
│       ├── audio.py         # Junção de áudios, pausas, normalização e ID3
│       └── tts/
│           ├── __init__.py
│           ├── base.py      # Interface comum para provedores TTS
│           └── edge.py      # Implementação inicial com edge-tts + retries
└── tests/
    ├── test_cleaner.py
    ├── test_chunker.py
    └── test_extractor.py
```

---

## 5. Interface Planejada (CLI no MVP)

Uso pensado para ser direto no terminal:

```bash
# Conversão básica (gera arquivo com o mesmo nome .mp3)
python -m pdf_para_audio documento.pdf

# Especificando saída, voz, velocidade e intervalo de páginas
python -m pdf_para_audio livro.pdf -o livro.mp3 --voice pt-BR-AntonioNeural --rate "+10%" --pages 1-25

# Listar vozes disponíveis em português
python -m pdf_para_audio --list-voices pt-BR
```

Funcionalidades úteis na CLI:
- Barra de progresso por página/chunk (`rich` ou `tqdm`).
- Modo `--dry-run` ou `--export-txt` para inspecionar o texto limpo antes de gerar o áudio (ótimo para ajustar regras de limpeza em PDFs difíceis).
- Cache temporário (`.cache/`) com limpeza automática ao concluir, permitindo continuar de onde parou se a internet cair.

---

## 6. Fases de Entrega

### Fase 1 — MVP Funcional (End-to-End)
- [x] Validar `.venv` no Python 3.14 e instalar dependências (`pymupdf`, `pypdf`, `edge-tts`, `imageio-ffmpeg`, `mutagen`, `rich`).
- [x] Implementar extração básica de texto + intervalo de páginas (`--pages`).
- [x] Implementar limpeza essencial (hifenização, quebras de linha, números de página simples).
- [x] Implementar chunking respeitando limites de sentença.
- [x] Integrar `edge-tts` com processamento assíncrono controlado (concorrência limitada para não tomar bloqueio) e retry.
- [x] Concatenar chunks em um único `.mp3` válido e gravar tags ID3 básicas.
- [x] Testar com um PDF em português (`exemplos/exemplo_teste.pdf` -> `exemplos/exemplo_teste.mp3`).

### Fase 2 — Qualidade de Texto e Experiência de Uso
- [x] Detecção automática de cabeçalhos e rodapés repetitivos por posição/frequência.
- [x] Melhoria na ordenação de layouts com múltiplas colunas.
- [x] Opção `--export-txt` para inspecionar o texto limpo.
- [ ] Opção `--chapters` (dividir em 1 MP3 por capítulo usando o sumário do PDF, se disponível).
- [ ] Detecção de idioma automática para escolher voz padrão quando o usuário não informar `--voice`.
- [x] Testes unitários automatizados para `cleaner`, `chunker` e `extractor`.

### Fase 3 — Recursos Avançados (Sob Demanda)
- [ ] Suporte a TTS offline (`Piper` / `Kokoro`) para uso sem internet ou com documentos privados.
- [ ] Fallback com OCR para PDFs escaneados (imagem).
- [ ] Interface web local simples (arrastar e soltar PDF, escolher voz, ouvir e baixar MP3).

---

## 7. Riscos e Decisões Pendentes

| Risco / Dúvida | Impacto | Mitigação / Decisão Necessária |
|---|---|---|
| Compatibilidade de pacotes com Python 3.14 | Médio | Testar `pip install` logo no início da Fase 1; se necessário, usar `pypdf` no lugar de `PyMuPDF` ou criar venv com Python 3.12. |
| Falha/limite de taxa no `edge-tts` em PDFs longos | Alto | Limitar concorrência (ex.: 2-3 requisições simultâneas), aplicar *retry* com backoff exponencial e salvar cache por chunk. |
| PDFs escaneados sem texto | Médio | Detectar páginas vazias e avisar claramente o usuário (OCR fica como extensão da Fase 3). |
| Ausência de `ffmpeg` no sistema | Médio | Usar `imageio-ffmpeg` no projeto (baixa o binário automaticamente para o ambiente virtual) ou orientar instalação via `winget`. |

### Perguntas para alinhar antes de começar o código:
1. **Motor de voz:** O `edge-tts` (gratuito, ótima voz em PT-BR, porém precisa de internet) atende bem para começar, ou você precisa que rode **100% offline** desde o início?
2. **Tipo de uso:** Prefere começar com linha de comando (**CLI**) ou já quer uma **interface web local** (abrir no navegador, subir o PDF e baixar o MP3)?
3. **Tipo de PDF:** Os PDFs serão documentos com texto selecionável (artigos, apostilas, livros) ou também haverá PDFs escaneados (que precisam de OCR)?
