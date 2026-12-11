# PDF para Áudio (`.mp3`)

Protótipo funcional que converte documentos `.pdf` em arquivos de áudio `.mp3` com leitura natural em português (e outros idiomas), tratando automaticamente:
- Remoção de **cabeçalhos e rodapés repetitivos** e **numeração de páginas**;
- Reconstrução de palavras quebradas por **hifenização** no fim da linha;
- Quebra inteligente em blocos sem cortar frases ao meio, com **cache automático** para retomar PDFs grandes;
- Síntese neural gratuita via **Microsoft Edge TTS** (`pt-BR-FranciscaNeural`, `pt-BR-AntonioNeural`, `pt-BR-ThalitaMultilingualNeural`);
- Junção dos blocos com pausas naturais via `ffmpeg` (já embutido no `.venv` via `imageio-ffmpeg`) e gravação de metadados **ID3**.

---

## Como usar (Modo Rápido — Recomendado)

1. Coloque um ou mais arquivos `.pdf` dentro da pasta `pdf/`.
2. **No Windows (mais fácil):** dê **duplo clique** em `executar.bat` na raiz do projeto.
   - Ou, via terminal (Git Bash / WSL / Linux):

```bash
cd pdf-para-audio
bash executar.bash
```

Tanto o `executar.bat` quanto o `executar.bash` preparam automaticamente o ambiente (`.venv` e dependências, se ainda não existirem), leem todos os PDFs em `pdf/`, salvam os áudios em `pdf-audio/` com o **mesmo nome de arquivo** trocando apenas para `.mp3` e **movem o `.pdf` original** para `pdf-audio/` ao concluir cada conversão.

Opções extras que também funcionam direto no `executar.bash`:
```bash
# Trocar voz e velocidade
bash executar.bash --voice antonio --rate "+10%"

# Reprocessar arquivos que já foram convertidos antes
bash executar.bash --force

# Salvar também o texto limpo (.limpo.txt) junto aos áudios
bash executar.bash --export-txt
```

---

## Como usar (Modo Individual via CLI)

Todos os comandos abaixo podem ser executados dentro da pasta `pdf-para-audio`:

```powershell
cd pdf-para-audio
```

### 1. Converter um PDF completo (gera `<nome>.mp3` na mesma pasta do PDF)
```powershell
.\.venv\Scripts\python.exe converter.py caminho\para\arquivo.pdf
```

### 2. Escolher voz, velocidade, páginas e arquivo de saída
```powershell
# Usando a voz masculina (antonio), velocidade +10% e apenas páginas 1 a 5
.\.venv\Scripts\python.exe converter.py livro.pdf -o capitulo1.mp3 --voice antonio --rate "+10%" --pages 1-5
```

Apelidos rápidos de vozes em PT-BR aceitos em `--voice`:
- `francisca` → `pt-BR-FranciscaNeural` *(padrão)*
- `antonio` → `pt-BR-AntonioNeural`
- `thalita` → `pt-BR-ThalitaMultilingualNeural`

### 3. Salvar também o texto limpo (`.limpo.txt`) para conferir a extração
```powershell
.\.venv\Scripts\python.exe converter.py artigo.pdf --export-txt
```

### 4. Listar outras vozes e idiomas disponíveis
```powershell
# Vozes em português
.\.venv\Scripts\python.exe converter.py --list-voices pt-BR

# Vozes em inglês
.\.venv\Scripts\python.exe converter.py --list-voices en-US
```

---

## Testando com o PDF de exemplo incluso

Já existe um PDF de demonstração pronto em `exemplos/exemplo_teste.pdf`:

```powershell
.\.venv\Scripts\python.exe converter.py exemplos\exemplo_teste.pdf --export-txt
```

Para rodar os testes automatizados de limpeza e extração:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
