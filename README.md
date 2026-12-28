# PaperGrove

Aplicação para Windows e Ubuntu que ajuda investigadores a organizar coleções de artigos em PDF: agrupa-os
por tema, mostra uma pré-visualização de cada um e exporta as referências em RIS, BibTeX ou
CSL-JSON para o EndNote, o Zotero ou o Mendeley.

**[Descarregar o instalador](https://github.com/arkeos/PaperGrove/releases)** ·
[O que faz](#o-que-faz) · [Instalar](#instalar) · [Desenvolvimento](#desenvolvimento) ·
[Limitações](#limitações-conhecidas) · [Como citar](#como-citar) · [Licença](#licença)

![Janela principal: grupos temáticos à esquerda, artigos do grupo ao centro e pré-visualização à direita](docs/screenshot.png)

> **English:** Windows and Ubuntu app that helps researchers organise folders of PDF articles. It groups them
> by topic, previews each one and exports references as RIS, BibTeX or CSL-JSON (EndNote, Zotero,
> Mendeley). The interface is available in Portuguese, English, French, Simplified Chinese and Arabic.
>
> **Français :** application Windows et Ubuntu qui aide les chercheurs à organiser leurs articles PDF. Elle
> les regroupe par thème, affiche un aperçu de chacun et exporte les références en RIS, BibTeX ou
> CSL-JSON (EndNote, Zotero, Mendeley). Interface en portugais, anglais, français, chinois
> simplifié et arabe.
>
> **中文：** 帮助研究人员整理 PDF 文章的 Windows 和 Ubuntu 应用。按主题分组、预览每篇文章，并将参考文献导出为 RIS、
> BibTeX 或 CSL-JSON（EndNote、Zotero、Mendeley）。界面支持简体中文。
>
> **العربية:** تطبيق لنظامي Windows وUbuntu يساعد الباحثين على تنظيم مقالات PDF حسب الموضوع ومعاينتها وتصدير المراجع
> بصيغة RIS أو BibTeX أو CSL-JSON (EndNote وZotero وMendeley). الواجهة متاحة بالعربية.

## O que faz

1. **Escolhe-se uma pasta** com PDFs (as subpastas também são lidas).
2. Cada PDF é lido com o **PyMuPDF**: texto das primeiras páginas, título, autores, ano,
   resumo, palavras-chave e DOI.
3. **Metadados fiáveis:** quando há DOI (ou um título que coincide quase exatamente), os
   metadados vêm do **CrossRef**. As respostas ficam em cache em
   `%LOCALAPPDATA%\OrganizadorArtigos\crossref.json`, por isso a segunda análise é instantânea
   e funciona sem internet. O DOI é procurado na primeira página, nos metadados XMP do PDF
   (`prism:doi`, onde as editoras o guardam) e só depois no resto do texto, para não confundir
   o artigo com um DOI da bibliografia.
   **Completar referências:** *Exportar › Completar referências no CrossRef* preenche, em todos
   os artigos, a revista, volume, número, páginas, editora, ISSN/ISBN, editores, idioma e data
   em falta. As correções manuais nunca são substituídas: só se completam os campos vazios (e
   ficam guardadas). No separador *Metadados / RIS*, o botão **Completar pelo DOI** faz o mesmo
   para um artigo, por exemplo depois de colar um DOI (aceita `https://doi.org/…` ou `doi:…`).
   As correções escritas nesse separador guardam-se sozinhas ao mudar de artigo, exportar,
   reanalisar ou fechar; *Repor* desfaz primeiro o que ainda não foi guardado e só depois as
   correções anteriores.
4. **Agrupamento temático**, com três métodos à escolha (barra *Agrupamento*). Em todos, o
   número de grupos é escolhido automaticamente pelo índice de silhueta, ou fixado pelo
   utilizador, e cada grupo recebe um nome com os seus termos mais característicos.
   - **Clássico (por omissão):** TF-IDF (título, palavras-chave e resumo pesam mais) → LSA →
     KMeans ou agrupamento hierárquico, o que der grupos mais coerentes. Rápido e leve.
   - **Tópicos (NMF):** descobre tópicos pelas palavras que aparecem juntas. Um artigo pode
     pertencer a vários tópicos: nos secundários aparece marcado com ↪ (e a contagem do grupo
     mostra-o como «4 + 1»). O nome do tópico vem das suas palavras mais pesadas.
   - **Semântico:** compara o significado dos textos com o modelo multilingue
     `multilingual-e5-small` (ONNX quantizado, ~130 MB, funciona sem internet). Junta artigos
     sobre o mesmo assunto mesmo com vocabulário ou línguas diferentes. Os grupos são nomeados
     com um TF-IDF por grupo, como no BERTopic (sem as dependências pesadas do BERTopic:
     PyTorch, UMAP, numba). É um componente opcional do instalador (tipo «Completa»).
   Mudar de método reagrupa a pasta aberta; o texto, o OCR e o CrossRef vêm da cache.
5. Os grupos aparecem na **lista à esquerda** e cada um pode ser **aberto numa janela própria**
   (botão *Abrir em janela própria*). Fechar a janela devolve-o à janela principal.
   **Mudar um artigo de grupo:** *Seleção › Mover para o grupo* (ou clique direito na tabela). O
   artigo fica marcado com ⇄ e a escolha é guardada (`movidos.json`): ao reanalisar, volta para o
   grupo onde estiver pelo menos metade dos artigos com que foi junto. *Voltar ao grupo automático*
   desfaz a mudança.
6. Clicar num artigo mostra a **pré-visualização** (páginas, zoom, abrir no leitor de PDF). Muda-se de
   página com as setas, escrevendo o número, com a roda do rato no fim da página ou com PgUp/PgDn.
   No separador *Metadados / RIS* é possível corrigir os dados antes de exportar ou, se os dados
   estimados estiverem certos, *Marcar como revisto* (também para vários artigos, em *Seleção*).
7. **Exportação RIS** de todos os artigos, de um grupo ou da seleção. Cada registo inclui
   o caminho do PDF (`L1`), para que o EndNote o anexe, e, quando o CrossRef os tem, os
   editores (`A2`), a data completa (`DA`), o ISBN nos livros e capítulos (`SN`) e o idioma (`LA`).
   **Também em BibTeX (`.bib`) e CSL-JSON (`.json`)**: ao gravar escolhe-se o tipo de ficheiro
   (a app lembra o último). O BibTeX serve para LaTeX/BibLaTeX, JabRef e Overleaf, e o
   CSL-JSON para o Zotero, o Mendeley e o Pandoc/Quarto. Levam a mesma informação que o RIS:
   palavras-chave + etiquetas (`keywords` / `keyword`), nota pessoal (`annote` / `note`), grupo
   (`groups` no BibTeX, `custom.group` no CSL-JSON) e o PDF (`file`). As chaves de citação são
   `apelidoAnoPalavra` (ex.: `silva2021climate`, com `a`, `b`… quando se repetem).

8. **As correções de metadados ficam guardadas** neste computador
   (`%LOCALAPPDATA%\OrganizadorArtigos\edicoes.json`) e são reaplicadas sempre que o PDF
   volta a ser analisado, mesmo que tenha mudado de nome ou de pasta (cada PDF é
   identificado pelo conteúdo). O botão *Repor* apaga a correção e volta aos metadados automáticos.
9. **OCR de PDFs digitalizados**, sem internet: o motor Tesseract já vem dentro do PyMuPDF
   e o instalador inclui os ficheiros de idioma (português, inglês, espanhol, francês,
   alemão, chinês simplificado e árabe, ~15 MB). São lidas as primeiras 4 páginas de cada PDF sem texto; o resultado
   fica em cache (`%LOCALAPPDATA%\OrganizadorArtigos\ocr\`), por isso só demora na primeira
   análise. O idioma escolhe-se na barra de ferramentas.

10. **Grupos com nome próprio:** botão *Renomear…*, duplo clique no grupo ou F2. O nome fica
    guardado (`grupos.json`) e é reconhecido na análise seguinte mesmo que o grupo mude um pouco
    (basta partilhar metade dos artigos). Um nome vazio repõe o automático.
11. **RIS por grupo:** *Exportar › RIS / BibTeX / CSL-JSON: um ficheiro por grupo…* cria um ficheiro por tema numa pasta.
    Todas as exportações levam o nome do grupo no campo `LB` (*Label* no EndNote), útil para
    criar grupos inteligentes.
12. **Pesquisa no texto integral:** escolher *Pesquisar no texto* ao lado da caixa de pesquisa.
    Procura em todas as páginas e nas notas pessoais, ignora maiúsculas e acentos e só mostra
    artigos com todos os termos. Cada palavra é procurada no início das palavras (`clima`
    encontra *climáticas*, mas `rat` não encontra *generation*). Aceita `"expressões exatas"`,
    alternativas com `OU`/`OR` (`seca OU cheia`) e exclusões com `-` (`-glaciar`); por baixo
    da caixa aparece como a pesquisa foi interpretada. Clicar numa página abre-a na
    pré-visualização com os termos destacados (um resultado na nota abre o separador *Notas*), e
    *Exportar resultados…* exporta os artigos encontrados. Nos PDFs digitalizados pesquisa o texto do OCR (primeiras páginas) e não
    há destaque na imagem.

13. **Idioma da aplicação:** português europeu (por omissão), inglês, francês, chinês simplificado ou
    árabe, na caixa 🌐 à direita da barra de ferramentas. Em árabe, a janela fica da direita para a esquerda. A escolha fica guardada e aplica-se ao reiniciar (a app oferece-se
    para reiniciar logo, com a mesma pasta). O instalador também está nas cinco línguas e define o
    idioma inicial da app conforme a língua escolhida na instalação.

14. **Ajuda** (botão *ⓘ Ajuda* ou F1): por onde começar, métodos, símbolos e atalhos.
    **Sobre e IA no desenvolvimento** (*ⓘ Ajuda › Sobre*): créditos e estatísticas da IA
    usada para desenvolver a app — commits feitos com IA, modelo, sessões, linhas escritas,
    versões, pull requests e dimensão do código. São geradas a partir do histórico git quando o
    instalador é criado (`packaging/dev_stats.py`); a app não usa a internet para as mostrar.
    Tokens, custo e duração das conversas não ficam no repositório e por isso não aparecem.

15. **Converter para Markdown (.md):** *Exportar › Markdown* (todos os artigos, uma pasta por
    grupo), *Exportar › Markdown* em cada grupo (seleção ou grupo todo) ou *⇩ .md* na
    pré-visualização. Um ficheiro por artigo com cabeçalho YAML (título, autores, ano, DOI,
    palavras-chave, grupo… já com as correções), resumo e texto integral: parágrafos
    reconstruídos, hifenização desfeita, secções detetadas pelo tamanho da letra, cabeçalhos,
    rodapés e números de página removidos, e marcas `<!-- p. N -->` no início de cada página.
    Tabelas, figuras e fórmulas não são convertidas. Artigos a duas colunas são lidos pela
    ordem certa (coluna esquerda inteira, depois a direita).
16. **Notas pessoais:** separador *Notas* na pré-visualização. Gravadas automaticamente
    (`notas.json`), marcadas com ✎ na tabela, incluídas no filtro, no RIS (campo `N1`, *Notes*
    no EndNote) e no `.md` (secção *Notas pessoais*). A pesquisa no texto também procura nas notas.
    **Etiquetas:** no mesmo separador, etiquetas livres separadas por vírgulas (`método, a ler`),
    com as já usadas noutros artigos a um clique; *Seleção › Etiquetar* etiqueta vários artigos
    selecionados de uma vez. Ficam em `etiquetas.json`, aparecem na tabela (🏷) e numa lista à
    esquerda (clicar filtra os artigos; no filtro também se pode escrever `#etiqueta`), e são
    exportadas no RIS como `KW` (*Keywords* no EndNote; etiquetas no Zotero/Mendeley) e no `.md`
    (`tags:` no cabeçalho, reconhecido pelo Obsidian).
17. **Duplicados:** botão *⧉ Duplicados* quando a pasta tem artigos repetidos: o mesmo ficheiro
    (mesmo com outro nome ou noutra subpasta), o mesmo DOI, ou o mesmo título no mesmo ano
    (versão do editor e preprint). O mesmo título exato com anos próximos (até 2 anos) aparece
    como *outra versão* (preprint e publicado), só como aviso. Marcados com ⧉ na tabela; a janela
    mostra onde está cada cópia e marca com ✓ a cópia a manter (a que tem correções ou notas,
    metadados do CrossRef, mais páginas, nome mais simples). As cópias a mais **não entram nas
    exportações RIS** (o EndNote não recebe referências repetidas) e podem ser **postas de
    parte** (uma ou todas) na subpasta `_Duplicados`, que a análise ignora. Nada é apagado.
18. **Linha temporal:** botão *📈 Linha temporal*. Duas vistas: *Artigos por ano* (barras
    empilhadas por grupo temático, com o total por cima) e *Evolução dos temas (%)* (que parte
    dos artigos de cada período pertence a cada grupo). Os anos podem juntar-se em períodos de
    2, 5 ou 10 anos; a legenda assinala os temas a crescer ou a perder peso. Passar o rato
    mostra os números; clicar num período lista os artigos e os termos mais frequentes (clicar
    num artigo abre-o na janela principal). Exporta PNG e CSV (Excel). As cores dos grupos são
    as mesmas dos grafos; artigos sem ano são contados à parte.
    Na evolução dos temas, o nome de cada grupo está no fim da sua linha; clicar num grupo da
    legenda realça-o.
19. **Atualizações automáticas:** uma vez por dia a app pergunta ao GitHub (Releases) se há uma
    versão mais nova; se houver, mostra as novidades e *Instalar agora* descarrega o instalador,
    confirma o SHA-256 e instala em silêncio, voltando a abrir a app. Pode desligar-se em
    *ⓘ Ajuda › Procurar atualizações automaticamente*. Para publicar uma versão:
    `git tag organizador-v0.8.0 && git push origin organizador-v0.8.0` (o workflow compila e
    cria a versão com o instalador). Os pré-lançamentos `teste-vX.Y.Z` são ignorados: enquanto não
    houver uma versão `organizador-vX.Y.Z`, a app não encontra atualizações.
20. **Grafos de autores e de palavras-chave:** botão *🕸 Grafos*. Abre uma janela com a rede de
    **coautoria** (autores ligados quando assinam o mesmo artigo) ou a rede de **palavras-chave**
    (termos ligados quando aparecem no mesmo artigo). O tamanho do nó é o número de artigos, a
    espessura da ligação o número de artigos em comum e a cor o grupo temático mais comum.
    Clicar num nó mostra os seus artigos e coautores (ou termos vizinhos); clicar num artigo
    abre-o na janela principal. As variantes do mesmo nome juntam-se («Silva, J.», «João Silva»,
    «SILVA, Joao»): mesmo apelido e mesma inicial, sem acentos; dois nomes próprios diferentes
    com a mesma inicial («João» e «José») ficam separados. Nas palavras-chave ignoram-se
    maiúsculas, acentos, hífenes e o plural simples; os artigos sem palavras-chave podem usar os
    termos característicos do agrupamento (nós com padrão). Filtros: ligações mínimas, número
    máximo de nós, esconder nós soltos. Exporta PNG e GraphML (Gephi, Cytoscape, yEd).
21. **Renomear os PDFs:** *🗂 Pasta › Renomear PDFs…*. Escolhe-se um padrão (por omissão
    `{autor}_{ano}_{titulo}`; também `{autores}` = Silva, Silva_Costa ou Silva_et_al,
    `{titulo_completo}` e `{revista}`) e a janela mostra o nome atual e o novo de cada PDF antes
    de mudar; só os marcados são renomeados. Os campos vazios desaparecem com o separador, os
    nomes são válidos no Windows (caracteres proibidos, nomes reservados, caminho < 260) e nunca
    substituem outro ficheiro (` (2)`, ` (3)`…). Opção para nomes sem acentos nem espaços.
    Correções, notas e etiquetas não se perdem (estão ligadas ao conteúdo do PDF). *Desfazer a
    última renomeação* repõe os nomes anteriores (`renomeacoes.json`).
22. **Vigiar a pasta:** *🗂 Pasta › Vigiar a pasta* (ligado por omissão). Os PDFs copiados para
    a pasta (ou subpastas) são lidos como na análise (texto, OCR, CrossRef, correções) assim que
    acabam de ser copiados, e postos no grupo existente mais parecido (TF-IDF, semelhança do
    cosseno com o centro de cada grupo); os grupos e os seus nomes não mudam. Os PDFs apagados
    saem da lista. Para reorganizar tudo de raiz, *⟳ Reanalisar*.

23. **Cancelar a análise:** o progresso ocupa o meio da janela, com um botão *Cancelar*. Ao
    cancelar, ficam no ecrã a pasta e os grupos que lá estavam.
24. **Filtro:** ignora acentos e maiúsculas (`regiao` encontra «Região»). Cada grupo mostra
    quantos artigos correspondem («2 de 7»).
25. **Teclado:** Tab percorre a janela toda (as setas mudam de grupo ou de artigo). Pesquisa: Ctrl+F;
    grafos: Ctrl+G; linha temporal: Ctrl+T, com as setas, Início e Fim para escolher o período.
26. **Opções por aplicar:** mudar o número de grupos, o OCR ou o modo online realça *Reanalisar*.
    Depois de reanalisar a mesma pasta, voltam o artigo e a página que estavam abertos e as
    janelas próprias dos grupos que se mantêm.

27. **Sem ligação ao CrossRef:** um aviso por cima dos grupos diz quantos artigos ficaram com metadados
    estimados, com *Tentar de novo*. *Completar referências* pode ser cancelado a meio: o que já foi
    preenchido mantém-se.

Os PDFs digitalizados (se o OCR estiver desligado), protegidos por palavra-passe ou danificados ficam
num grupo à parte, «Por ler», com o motivo na coluna *Metadados*, em vez de interromperem a análise.

### Importar no EndNote

*File › Import › File…* → escolher o `.ris` → *Import Option: Reference Manager (RIS)* →
*Text Translation: Unicode (UTF-8)*.

## Instalar

### Windows

Descarregar `PaperGrove-Setup-x.y.z.exe` das
[Releases](https://github.com/arkeos/PaperGrove/releases) do repositório e executar.
Requer o Windows 10 ou 11 de 64 bits. As versões marcadas como *Pre-release* são de teste.
O instalador não tem assinatura digital, por isso o Windows pode mostrar um aviso do SmartScreen.
O instalador não pede privilégios de administrador. Opcionalmente, acrescenta
*Organizar com o PaperGrove* ao menu de clique direito das pastas no Explorador.

Até à versão 0.19.2 a aplicação chamava-se **Organizador de Artigos**. O instalador do PaperGrove
atualiza essa versão e troca os atalhos. As notas, correções, etiquetas e definições mantêm-se: a
pasta de dados continua a ser `%LOCALAPPDATA%\OrganizadorArtigos`.

### Ubuntu

Requer o Ubuntu 22.04 ou mais recente, de 64 bits (Intel/AMD). Descarregar
`papergrove_x.y.z_amd64.deb` das [Releases](https://github.com/arkeos/PaperGrove/releases) e, no
terminal, dentro da pasta das transferências:

```bash
sudo apt install ./papergrove_x.y.z_amd64.deb     # instalar ou atualizar
sudo apt remove papergrove                         # desinstalar
```

A aplicação aparece no menu como **PaperGrove** e abre no idioma do sistema (ou em inglês). Para
organizar uma pasta a partir do gestor de ficheiros: clique direito › *Abrir com…* › *PaperGrove*. O
pacote traz tudo o que o instalador do Windows tem, incluindo o OCR e o agrupamento semântico. Quando
há uma versão nova, a aplicação avisa e abre a página de transferência; a instalação é feita à mão.

No Ubuntu, as notas, correções e etiquetas ficam em `~/.local/share/OrganizadorArtigos` (a pasta que
neste documento aparece como `%LOCALAPPDATA%\OrganizadorArtigos`) e mantêm-se ao desinstalar.

## Desenvolvimento

```bash
python -m venv .venv && .venv\Scripts\activate      # Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
python packaging/get_tessdata.py                   # ficheiros de idioma do OCR (opcional)
python packaging/get_model.py                      # modelo do agrupamento semântico (opcional)
python -m organizador                              # interface gráfica
python -m organizador --cli C:\Artigos --ris todos.ris   # modo texto (--bib, --csl, --sem-ocr, --ocr-idioma eng, -m topics|semantic)
pytest -q                                          # testes (a interface corre sem ecrã)
```

### Gerar o instalador no Windows

Requer Python 3.11+ e [Inno Setup 6](https://jrsoftware.org/isinfo.php):

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build.ps1
```

O resultado fica em `dist\installer\`. O mesmo processo corre automaticamente no GitHub
Actions (`.github/workflows/organizador-windows.yml`) em cada envio para o repositório.

### Gerar o pacote para Ubuntu

No Ubuntu 22.04 (o pacote só corre em versões iguais ou mais recentes do que a de quem o compila):

```bash
pyinstaller packaging/organizador.spec --noconfirm
bash packaging/linux/build_deb.sh                  # resultado em dist/deb/
```

`packaging/linux/test_deb.sh` instala o pacote num Ubuntu limpo, abre a aplicação e desinstala-a.

## Estrutura

| Ficheiro | Função |
|---|---|
| `organizador/extract.py` | Texto e metadados heurísticos (título pelo tamanho da letra, DOI, ano, resumo, palavras-chave) |
| `organizador/crossref.py` | Consulta ao CrossRef por DOI ou título, com cache; completar campos em falta |
| `organizador/clustering.py` | Os três métodos de agrupamento e os rótulos dos grupos |
| `organizador/semantic.py` | Embeddings multilingues offline (onnxruntime + tokenizers) |
| `organizador/writing.py`, `native_fields.py` | Artigos em chinês e árabe: separação das palavras, linhas árabes, resumo e autores |
| `organizador/ocr.py` | OCR offline das primeiras páginas de PDFs digitalizados |
| `organizador/store.py` | Correções de metadados, notas, nomes de grupos e cache de OCR guardados entre sessões |
| `organizador/moves.py` | Artigos mudados de grupo à mão, repostos depois de cada análise |
| `organizador/search.py` | Pesquisa no texto integral e nas notas (sem acentos/maiúsculas, OU, exclusões, excertos por página) |
| `organizador/gui/help.py` | Janela «Ajuda»: primeiros passos, métodos, símbolos e atalhos |
| `organizador/gui/about.py` | Janela «Sobre» e estatísticas da IA no desenvolvimento |
| `organizador/i18n.py` | Idioma da interface: `tr()` e a tradução inglesa de todos os textos |
| `organizador/i18n_fr.py`, `i18n_zh.py`, `i18n_ar.py` | Traduções francesa, chinesa e árabe da interface |
| `organizador/gui/bidi.py` | Janela da direita para a esquerda (árabe): listas, tabelas e páginas HTML |
| `organizador/markdown.py` | Conversão de artigos para Markdown |
| `organizador/ris.py` | Escrita de ficheiros RIS |
| `organizador/rename.py` | Nomes de ficheiro a partir dos metadados (padrão, Windows, sem colisões) e desfazer |
| `organizador/watch.py` | PDFs novos ou apagados na pasta vigiada, colocação no grupo mais próximo |
| `organizador/formats.py` | Exportação em BibTeX e CSL-JSON (chaves de citação, tipos, datas) e um ficheiro por grupo |
| `organizador/duplicates.py` | Deteção de artigos repetidos (ficheiro, DOI, título, outra versão), cópia a manter, pôr de parte |
| `organizador/graphs.py` | Grafos de coautoria e de palavras-chave, junção de variantes de nomes, disposição e GraphML |
| `organizador/timeline.py` | Linha temporal: artigos por período e grupo, termos de cada período, CSV |
| `organizador/updater.py` | Procura, descarga e verificação de versões novas (GitHub Releases) |
| `organizador/pipeline.py` | Análise completa de uma pasta (em paralelo) |
| `organizador/gui/` | Interface PySide6: janela principal, janelas temáticas, pré-visualização |
| `organizador/linux.py` | O que é próprio do Linux: pasta de dados, idioma inicial, ambiente dos programas abertos |
| `packaging/` | PyInstaller, Inno Setup, pacote .deb (`linux/`), script de build, ícone (`make_icon.py`) e `get_tessdata.py` |

## Limitações conhecidas

- O OCR lê só as primeiras páginas (chega para o tema e os metadados) e não cria uma
  cópia pesquisável do PDF. Autores raramente são detetados em PDFs digitalizados sem DOI.
- Com menos de ~15 artigos os grupos são pouco estáveis; pode fixar-se o número de grupos.
- Sem DOI, os metadados são estimados e devem ser revistos (a tabela indica a origem:
  *CrossRef ✓*, *estimado · rever*, *revisto ✓* ou *manual ✎*).
- As correções ficam guardadas só neste computador (não são sincronizadas).
- O grafo de coautoria depende dos autores identificados: vêm do CrossRef (com DOI) ou dos
  metadados do PDF, que muitas vezes estão vazios. Podem acrescentar-se à mão no separador
  *Metadados / RIS*. Dois investigadores com o mesmo apelido e a mesma inicial, escritos só
  com iniciais, ficam juntos.
- **Artigos escritos em chinês ou árabe:** o título, os autores, o resumo, as palavras-chave, os grupos, a
  pesquisa e o OCR funcionam nas duas línguas (só chinês simplificado no OCR). Quando o artigo traz também o
  resumo em inglês, a app usa o da língua do artigo. Alguns PDFs árabes antigos têm as letras mal codificadas
  e uma ou outra palavra sai trocada. Em PDFs digitalizados, confirme o título e os autores.

## Como citar

Os dados de citação estão em [`CITATION.cff`](CITATION.cff). No GitHub, *Cite this repository*, na
coluna da direita, mostra a referência em APA e em BibTeX.

## Problemas e sugestões

Podem ser comunicados em [Issues](https://github.com/arkeos/PaperGrove/issues). As
Issues são públicas: não anexe PDFs com direitos de autor nem dados pessoais.

## Licença

Copyright © 2026 António Jorge Costa. Distribuído com a licença
[GNU Affero General Public License v3.0](LICENSE) (AGPL-3.0-only): pode usar, estudar, alterar e
partilhar a aplicação; quem distribuir uma versão alterada, ou a disponibilizar através de uma
rede, tem de publicar o código dessa versão com a mesma licença. É fornecida sem garantias.

Os componentes de terceiros mantêm as suas licenças: PyMuPDF / MuPDF (AGPL v3), PySide6 / Qt
(LGPL v3), scikit-learn e NumPy (BSD), ONNX Runtime e rjieba (MIT), tokenizers e tessdata_fast (Apache 2.0)
e multilingual-e5-small (MIT).
