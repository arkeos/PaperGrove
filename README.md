# Organizador de Artigos

Aplicação para Windows que ajuda investigadores a organizar coleções de artigos em PDF.

![Janela principal](docs/screenshot.png)

## O que faz

1. **Escolhe-se uma pasta** com PDFs (as subpastas também são lidas).
2. Cada PDF é lido com o **PyMuPDF**: texto das primeiras páginas, título, autores, ano,
   resumo, palavras-chave e DOI.
3. **Metadados fiáveis:** quando há DOI (ou um título que coincide quase exatamente), os
   metadados vêm do **CrossRef**. As respostas ficam em cache em
   `%LOCALAPPDATA%\OrganizadorArtigos\crossref.json`, por isso a segunda análise é instantânea
   e funciona sem internet.
4. **Agrupamento temático:** TF-IDF (título e palavras-chave pesam mais) → LSA → KMeans.
   O número de grupos é escolhido automaticamente pelo índice de silhueta, ou fixado pelo
   utilizador. Cada grupo recebe um nome com os seus termos mais característicos.
5. Cada grupo aparece num **separador**, que pode ser **aberto numa janela própria**
   (botão ou duplo clique no separador). Fechar a janela devolve-o aos separadores.
6. Clicar num artigo mostra a **pré-visualização** (páginas, zoom, abrir no leitor de PDF).
   No separador *Metadados / RIS* é possível corrigir os dados antes de exportar.
7. **Exportação RIS** de todos os artigos, de um grupo ou da seleção. Cada registo inclui
   o caminho do PDF (`L1`), para que o EndNote o anexe.

PDFs digitalizados (sem texto) e ficheiros corrompidos ficam num grupo à parte,
«Sem texto», em vez de interromperem a análise.

### Importar no EndNote

*File › Import › File…* → escolher o `.ris` → *Import Option: Reference Manager (RIS)* →
*Text Translation: Unicode (UTF-8)*.

## Instalar

Descarregar `OrganizadorArtigos-Setup-x.y.z.exe` dos artefactos do workflow
*Organizador de Artigos (Windows)* no separador **Actions** do GitHub e executar.
O instalador não pede privilégios de administrador.

## Desenvolvimento

```bash
cd pdf-organizer
python -m venv .venv && .venv\Scripts\activate      # Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
python -m organizador                              # interface gráfica
python -m organizador --cli C:\Artigos --ris todos.ris   # modo texto
pytest -q                                          # testes (a interface corre sem ecrã)
```

### Gerar o instalador no Windows

Requer Python 3.11+ e [Inno Setup 6](https://jrsoftware.org/isinfo.php):

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build.ps1
```

O resultado fica em `dist\installer\`. O mesmo processo corre automaticamente no GitHub
Actions (`.github/workflows/organizador-windows.yml`) em cada alteração a esta pasta.

## Estrutura

| Ficheiro | Função |
|---|---|
| `organizador/extract.py` | Texto e metadados heurísticos (título pelo tamanho da letra, DOI, ano, resumo, palavras-chave) |
| `organizador/crossref.py` | Consulta ao CrossRef por DOI ou título, com cache |
| `organizador/clustering.py` | TF-IDF + LSA + KMeans e rótulos dos grupos |
| `organizador/ris.py` | Escrita de ficheiros RIS |
| `organizador/pipeline.py` | Análise completa de uma pasta (em paralelo) |
| `organizador/gui/` | Interface PySide6: janela principal, janelas temáticas, pré-visualização |
| `packaging/` | PyInstaller, Inno Setup e script de build |

## Limitações conhecidas (MVP)

- PDFs digitalizados não são lidos: falta OCR (possível próximo passo, com Tesseract).
- Com menos de ~15 artigos os grupos são pouco estáveis; pode fixar-se o número de grupos.
- Sem DOI, os metadados são estimados e devem ser revistos (a tabela indica a origem:
  *CrossRef ✓*, *heurística* ou *manual*).
- As edições de metadados ainda não são guardadas entre sessões.
