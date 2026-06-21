# Font Converter

Ferramenta web **local** para converter fontes entre os formatos usados na web e
gerar o `@font-face` pronto para colar no projeto.

- **Entrada:** TTF, OTF, WOFF, WOFF2, EOT (qualquer um).
- **Saída:** WOFF2, WOFF, TTF, OTF, EOT (selecionáveis).
- **Extras:** pré-visualização ao vivo no navegador, download em `.zip` com tudo
  e snippet `@font-face` "bulletproof" com propriedades editáveis.
- **100% local e offline.** Nenhuma fonte sai da sua máquina. Sem dependência de
  serviços externos, Node ou FontForge — só Python + [fontTools].

## Instalação

A ferramenta roda na sua própria máquina (Linux, macOS ou Windows). Você não
precisa de servidor, conta ou internet — só de Python.

### Pré-requisitos

- **Python 3.10 ou superior** — verifique com `python3 --version`.
- **Git** — para clonar o repositório.
- No **Linux (Debian/Ubuntu)**, instale também o pacote de ambiente virtual:
  ```bash
  sudo apt install python3-venv
  ```

### 1. Clone o repositório

```bash
git clone https://github.com/danielcubas/font-converter.git
cd font-converter
```

### 2. Suba a ferramenta

**Linux / macOS** — use o script (cria o ambiente virtual, instala as
dependências e inicia o servidor automaticamente):

```bash
./run.sh
```

**Windows** (ou qualquer SO, manualmente):

```bash
python3 -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows (PowerShell):
#   .venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --port 8080
```

### 3. Abra no navegador

Acesse **http://localhost:8080**. Pronto — arraste uma fonte e converta.
Para parar o servidor, pressione `Ctrl+C`.

> As dependências são poucas e puramente Python (`fontTools`, `brotli`,
> `zopfli`, `fastapi`, `uvicorn`) — a instalação leva poucos segundos e não
> exige compilador nem bibliotecas de sistema.

## Execução no dia a dia

Depois de instalado, basta o script (Linux/macOS):

```bash
./run.sh              # http://localhost:8080
./run.sh 9000         # porta customizada
```

Na primeira vez ele cria o `.venv` e instala as dependências; nas próximas, sobe
direto. Para deixar acessível de outras máquinas da rede local, o `run.sh` já
usa `--host 0.0.0.0` — basta acessar pelo IP da máquina.

## Uso

1. Arraste uma fonte (ou clique para escolher).
2. Marque os formatos de saída desejados e ajuste as propriedades do CSS
   (`font-family`, `font-weight`, `font-style`, `font-display`, URL base).
3. Clique em **Converter**. Baixe os arquivos individualmente ou o `.zip`,
   copie o `@font-face` e confira a pré-visualização.

## Como funciona

```
entrada (qualquer formato)
   │  detecta por magic bytes (app/detect.py)
   │  EOT → remove o header e recupera o sfnt embutido (app/converters/eot.py)
   ▼
normaliza para um TTFont (fontTools)
   │
   ├─ WOFF2  → flavor='woff2'           (brotli)
   ├─ WOFF   → flavor='woff'            (zopfli, opcional)
   ├─ TTF    → sfnt glyf (CFF→glyf via cu2qu quando a origem é OTF)
   ├─ OTF    → sfnt CFF  (apenas quando a origem já é CFF)
   └─ EOT    → EOT-Lite (IE9+), escrito em Python puro
   │
   ▼
@font-face (app/fontface.py)  +  bundle .zip (app/bundle.py)
```

### Decisões e limitações conhecidas

- **`* → OTF` só a partir de OTF/CFF.** Reconstruir outlines CFF a partir de
  TrueType (glyf) é frágil; quando a origem é TTF, a saída OTF fica indisponível
  (com aviso). Use TTF/WOFF/WOFF2.
- **`OTF → TTF` é aproximado.** A conversão de curvas cúbicas para quadráticas
  (cu2qu) altera ligeiramente os contornos e não preserva hinting. Adequado para
  uso web.
- **EOT comprimido (MicroType Express/MTX) não é suportado** na entrada — é
  rejeitado com mensagem clara. EOTs "EOT-Lite" não comprimidos (o caso comum de
  webfont) funcionam.
- **SVG font** não é gerado (formato praticamente morto; só Safari/Android antigo).
- Se a entrada e uma saída forem o mesmo formato, o arquivo original é
  reaproveitado (não há reconversão), e o `@font-face` referencia o formato correto.

## Desenvolvimento e testes

```bash
pip install -r requirements.txt pytest
pytest -q
```

Os testes geram fontes TTF (glyf) e OTF (CFF) mínimas em memória e cobrem a
matriz de conversão, o round-trip de EOT (incl. rejeição de comprimido) e a
geração do `@font-face`.

## Estrutura

```
app/
  main.py              # FastAPI: rotas + frontend estático
  detect.py            # detecção de formato por magic bytes
  converter.py         # orquestração entrada → saídas
  metadata.py          # lê family/weight/style do name/OS-2/head
  fontface.py          # geração do @font-face
  bundle.py            # jobs temporários + .zip
  converters/
    core.py            # fontTools: WOFF/WOFF2/TTF/OTF + cu2qu
    eot.py             # EOT in/out (Python puro)
  static/              # frontend (HTML/CSS/JS, sem build)
tests/                 # pytest
run.sh                 # cria venv + instala deps + sobe o servidor
requirements.txt
```

[fontTools]: https://github.com/fonttools/fonttools
