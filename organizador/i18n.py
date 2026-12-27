"""Idioma da interface: português europeu (por omissão), inglês, francês, chinês simplificado e árabe.

Os textos são escritos em português no código e passam por ``tr()``; as traduções
estão nos dicionários ``EN`` (aqui), ``FR`` (``i18n_fr``), ``ZH`` (``i18n_zh``) e ``AR``
(``i18n_ar``); a chave é o texto português, com ``{campos}`` para valores.
Um texto sem tradução aparece em português, nunca dá erro.
"""

from __future__ import annotations

from .i18n_ar import AR
from .i18n_fr import FR
from .i18n_zh import ZH

LANGUAGES = {"pt": "Português", "en": "English", "fr": "Français", "zh": "简体中文", "ar": "العربية"}
RTL_LANGUAGES = {"ar"}  # escrevem-se da direita para a esquerda
DEFAULT = "pt"

_language = DEFAULT


def set_language(code: str) -> None:
    global _language
    _language = code if code in LANGUAGES else DEFAULT


def language() -> str:
    return _language


def is_rtl() -> bool:
    """O idioma ativo escreve-se da direita para a esquerda?"""
    return _language in RTL_LANGUAGES


# Controlos Unicode de texto bidirecional: isolam um trecho do que está à volta.
_LRI, _FSI, _PDI = "\u2066", "\u2068", "\u2069"


def isolate(text: str) -> str:
    """Num idioma da direita para a esquerda, mantém a ordem certa de um texto vindo de fora.

    Sem isto, a pontuação de um título, de um caminho ou de um DOI em letras latinas salta para
    o outro lado da frase árabe. Só para mostrar no ecrã: não usar em nomes de ficheiros nem no
    que se exporta.
    """
    return f"{_FSI}{text}{_PDI}" if text and is_rtl() else text


def heading(text: str) -> str:
    """Texto vindo de fora sozinho numa etiqueta: em árabe, encosta à direita mesmo que seja inglês."""
    return f"\u200f{isolate(text)}" if text and is_rtl() else text


def ltr(text: str) -> str:
    """Trecho que se lê sempre da esquerda para a direita («0.1 → 0.2», «+120», «3 / 10»)."""
    return f"{_LRI}{text}{_PDI}" if is_rtl() else text


def tr(text: str, /, **values) -> str:
    """Traduz ``text`` para o idioma ativo e preenche os ``{campos}``."""
    text = _TRANSLATIONS.get(_language, {}).get(text, text)
    if is_rtl():
        # Os números ficam como estão («Grupo 3» também dá nome a ficheiros); o nome da app vai para o
        # título da janela, que é o Windows a desenhar.
        values = {k: v if isinstance(v, (int, float)) or k == "app" else isolate(str(v))
                  for k, v in values.items()}
    return text.format(**values) if values else text


def plural(n: int, one: str, many: str, /, **values) -> str:
    """``plural(2, "{n} grupo", "{n} grupos")`` -> "2 grupos" (ou "2 groups").

    Em francês o zero é singular («0 article»).
    """
    singular = n in (0, 1) if _language == "fr" else n == 1
    return tr(one if singular else many, n=n, **values)


EN: dict[str, str] = {
    # --- 0.21.0
    "Por ler": "Not read",
    " · {n} revisto": " · {n} reviewed",
    " · {n} revistos": " · {n} reviewed",
    "A mudança de grupo foi feita, mas não foi possível guardá-la em disco:\n{file}":
        "The article changed group, but the change could not be saved to disk:\n{file}",
    "Abrir a linha temporal": "Open the timeline",
    "Abrir esta ajuda": "Open this help",
    "Abrir os grafos": "Open the graphs",
    "Abrir uma pasta": "Open a folder",
    "Ajuda": "Help",
    "Ajuda, atalhos e informação sobre a aplicação (F1)":
        "Help, shortcuts and information about the application (F1)",
    "Artigo mudado de grupo à mão.": "Article moved to another group by hand.",
    "Artigo repetido na pasta.": "Duplicate article in the folder.",
    "Artigos": "Articles",
    "Artigos do grupo {name}": "Articles in group {name}",
    "Até à versão 0.19.2 chamava-se «Organizador de Artigos».":
        "Called “Organizador de Artigos” up to version 0.19.2.",
    "Cancelado antes do fim.": "Cancelled before the end.",
    "Clique num artigo para o ver. Em «Metadados / RIS» pode corrigir os dados ou marcá-los como revistos.":
        "Click an article to see it. In “Metadata / RIS” you can correct its data or mark it as reviewed.",
    "Com «Online» ligado (na barra de cima), o DOI de cada artigo, ou o título e o primeiro autor, são enviados ao CrossRef para obter os metadados. O PDF nunca é enviado.":
        "With “Online” on (in the bar above), each article's DOI, or its title and first author, is sent to CrossRef to get the metadata. The PDF is never sent.",
    "Com «Online» ligado, o DOI de cada artigo é enviado ao CrossRef; se não houver DOI, ou se não for conhecido, vão o título e o primeiro autor. Os PDFs, as notas e as etiquetas nunca são enviados.":
        "With “Online” on, each article's DOI is sent to CrossRef; if there is no DOI, or it is not known there, the title and first author are sent. PDFs, notes and tags are never sent.",
    "Como usar, símbolos e atalhos (F1)": "How to use, symbols and shortcuts (F1)",
    "Compara as palavras dos artigos. Rápido; serve para começar.":
        "Compares the words in the articles. Fast; a good place to start.",
    "Compara o significado, mesmo entre línguas diferentes. Mais lento.":
        "Compares meaning, even across languages. Slower.",
    "Completar referências no CrossRef (envia o DOI ou o título)…":
        "Complete references from CrossRef (sends the DOI or title)…",
    "Dados estimados que confirmou.": "Estimated data that you confirmed.",
    "Dados lidos do PDF, sem confirmação do CrossRef.": "Data read from the PDF, not confirmed by CrossRef.",
    "Dar um nome ao grupo": "Name the group",
    "Em «Exportar», grave as referências em RIS (EndNote), BibTeX ou CSL-JSON (Zotero, Mendeley).":
        "In “Export”, save the references as RIS (EndNote), BibTeX or CSL-JSON (Zotero, Mendeley).",
    "Escolha uma pasta com PDFs. Os artigos aparecem agrupados por tema, na lista da esquerda.":
        "Choose a folder of PDFs. The articles appear grouped by topic, in the list on the left.",
    "Escreva o número da página e carregue em Enter": "Type the page number and press Enter",
    "Etiquetar, mudar de grupo ou marcar como revistos os artigos selecionados\n(Ctrl+clique para vários; o clique direito na tabela abre o mesmo menu)":
        "Tag the selected articles, move them to another group or mark them as reviewed\n(Ctrl+click for several; right-clicking the table opens the same menu)",
    "Etiquetar…": "Tag…",
    "Fechar aviso": "Dismiss",
    "Grupos temáticos": "Topic groups",
    "Ir para a caixa de pesquisa": "Go to the search box",
    "Marcar como revisto": "Mark as reviewed",
    "Mover para o grupo": "Move to group",
    "Muda ao reiniciar:": "Changes on restart:",
    "Mudado para este grupo à mão.": "Moved to this group by hand.",
    "Mudar de página na pré-visualização": "Turn pages in the preview",
    "Método de agrupamento": "Grouping method",
    "Métodos de agrupamento": "Grouping methods",
    "Nenhuma referência foi completada.": "No reference was completed.",
    "Não foi possível ler o PDF: o ficheiro está danificado ou não é um PDF.":
        "Could not read the PDF: the file is damaged or is not a PDF.",
    "Não foi possível ler o PDF: o ficheiro já não está na pasta.":
        "Could not read the PDF: the file is no longer in the folder.",
    "Não há PDFs em «{folder}». Escolha outra pasta ou copie para lá os artigos e clique em «Reanalisar».":
        "There are no PDFs in “{folder}”. Choose another folder, or copy the articles there and click “Re-analyse”.",
    "Nós ligados": "Linked nodes",
    "Número": "Issue",
    "Número de grupos": "Number of groups",
    "O modo online está desligado. Enviar mesmo assim ao CrossRef o DOI de cada artigo (ou o título e o primeiro autor)?":
        "Online mode is off. Send each article's DOI (or its title and first author) to CrossRef anyway?",
    "O que sai do computador": "What leaves this computer",
    "O tema principal do artigo é outro.": "The article's main topic is another one.",
    "Onde procurar": "Where to search",
    "Os metadados estimados estão certos: o artigo deixa de aparecer como «estimado · rever».":
        "The estimated metadata are correct: the article no longer shows as “estimated · review”.",
    "PDFs digitalizados (ative o OCR e reanalise), protegidos por palavra-passe, danificados ou quase sem texto. A coluna «Metadados» indica o motivo.":
        "Scanned PDFs (turn on OCR and re-analyse), password-protected, damaged or with almost no text. The “Metadata” column shows the reason.",
    "Pesquisar": "Search",
    "Preenche revista, volume, número, páginas, editora e ISSN/ISBN\nem falta, antes de exportar para o EndNote. Envia o DOI de cada artigo\nou, se não houver, o título e o primeiro autor. O PDF nunca é enviado.":
        "Fills in missing journal, volume, issue, pages, publisher and ISSN/ISBN\nbefore exporting to EndNote. Sends each article's DOI or, if there is\nnone, its title and first author. The PDF is never sent.",
    "Página": "Page",
    "Página do PDF": "PDF page",
    "Páginas": "Pages",
    "Reanalisar a pasta": "Re-analyse the folder",
    "Resultados da pesquisa": "Search results",
    "Se um artigo estiver no grupo errado, selecione-o e use «Seleção › Mover para o grupo».":
        "If an article is in the wrong group, select it and use “Selection › Move to group”.",
    "Seleção": "Selection",
    "Sem ligação ao CrossRef.": "No connection to CrossRef.",
    "Sem ligação ao CrossRef: {n} artigo não foi consultado. Tente de novo mais tarde.":
        "No connection to CrossRef: {n} article was not looked up. Try again later.",
    "Sem ligação ao CrossRef: {n} artigos não foram consultados. Tente de novo mais tarde.":
        "No connection to CrossRef: {n} articles were not looked up. Try again later.",
    "Símbolos": "Symbols",
    "Teclado": "Keyboard",
    "Tem etiquetas.": "Has tags.",
    "Tem uma nota ou, na coluna «Metadados», correções à mão.":
        "Has a note or, in the “Metadata” column, manual corrections.",
    "Tentar de novo": "Try again",
    "Um artigo pode pertencer a vários temas.": "An article can belong to several topics.",
    "Voltar ao grupo automático": "Back to the automatic group",
    "Volume": "Volume",
    "danificado": "damaged",
    "não encontrado": "not found",
    "protegido": "protected",
    "revisto ✓": "reviewed ✓",
    "{n} artigo ficou com metadados estimados a partir do PDF.":
        "{n} article has metadata estimated from the PDF.",
    "{n} artigo marcado como revisto.": "{n} article marked as reviewed.",
    "{n} artigo passou para «{group}».": "{n} article moved to “{group}”.",
    "{n} artigo voltou ao grupo automático.": "{n} article went back to its automatic group.",
    "{n} artigos ficaram com metadados estimados a partir dos PDFs.":
        "{n} articles have metadata estimated from the PDFs.",
    "{n} artigos marcados como revistos.": "{n} articles marked as reviewed.",
    "{n} artigos passaram para «{group}».": "{n} articles moved to “{group}”.",
    "{n} artigos voltaram ao grupo automático.": "{n} articles went back to their automatic groups.",
    "⇄ mudado de grupo à mão": "⇄ moved by hand",
    "ⓘ  Ajuda": "ⓘ  Help",
    "Metadados estimados a partir do PDF e confirmados por si.":
        "Metadata estimated from the PDF and confirmed by you.",
    # --- 0.18.0
    "estimado · rever": "estimated · review",
    "Página anterior": "Previous page",
    "Página seguinte": "Next page",
    "Reduzir": "Zoom out",
    "Ampliar": "Zoom in",
    "⧉ repetido": "⧉ duplicate",
    "↪ o tema principal é outro": "↪ main topic is another one",
    "✎ com nota": "✎ has a note",
    "🏷 etiquetas": "🏷 tags",
    "Continuar com «{folder}»": "Continue with “{folder}”",
    "A pasta {folder} não está acessível.": "The folder {folder} is not reachable.",
    "Aplicar as opções mudadas (F5)": "Apply the changed options (F5)",
    "Ler e agrupar de novo os PDFs da pasta (F5)": "Read and group the PDFs in the folder again (F5)",
    "Opções por aplicar: clique em «Reanalisar».": "Options not applied yet: click “Re-analyse”.",
    "Clique num grupo para o realçar (de novo para voltar a ver todos)":
        "Click a group to highlight it (again to show them all)",
    # --- 0.17.0
    "Alterações por guardar: guardam-se sozinhas ao mudar de artigo.":
        "Unsaved changes: they are saved automatically when you switch article.",
    "Correções guardadas.": "Corrections saved.",
    "Correções guardadas: «{title}»": "Corrections saved: “{title}”",
    "Exportar": "Export",
    "Exportar seleção…": "Export selection…",
    "Markdown (.md)…": "Markdown (.md)…",
    "Limpar filtro": "Clear filter",
    "{shown} de {total}": "{shown} of {total}",
    "Nenhum artigo deste grupo corresponde a «{text}».": "No article in this group matches “{text}”.",
    "Há {n} artigo noutro grupo.": "There is {n} article in another group.",
    "Há {n} artigos noutros grupos.": "There are {n} articles in other groups.",
    "Também não há nos outros grupos. Para procurar no interior dos artigos, escolha «Pesquisar no texto».":
        "None in the other groups either. To look inside the articles, choose “Search full text”.",
    "Progresso da análise": "Analysis progress",
    "A cancelar: a acabar o artigo em curso…": "Cancelling: finishing the current article…",
    "Análise cancelada.": "Analysis cancelled.",
    "Análise cancelada. A lista de artigos mantém-se.": "Analysis cancelled. The article list is kept.",
    "Artigos por período": "Articles per period",
    # --- 0.16.1
    "Não foi possível mostrar esta página:\n{error}": "Could not display this page:\n{error}",
    "«{name}» já existe. Substituir?": "“{name}” already exists. Replace it?",
    "A pasta {folder} não está acessível. A lista de artigos mantém-se.":
        "The folder {folder} is not reachable. The article list is kept.",
    # O nome da aplicação («PaperGrove») é uma marca: não se traduz.
    # --- barra de ferramentas
    "📂  Abrir pasta…": "📂  Open folder…",
    "⟳  Reanalisar": "⟳  Re-analyse",
    "Renomear grupo": "Rename group",
    "Online (CrossRef)": "Online (CrossRef)",
    "Procura título, autores, revista e ano no CrossRef, pelo DOI do artigo.\nSe não houver DOI, ou se o CrossRef "
    "não o conhecer, envia o título e o\nprimeiro autor. O PDF nunca é enviado. Desative para trabalhar sem internet.":
        "Looks up title, authors, journal and year in CrossRef, from the article's DOI.\nIf there is no DOI, or "
        "CrossRef does not know it, the title and first author\nare sent. The PDF is never sent. Turn off to work "
        "offline.",
    "Reconhece o texto de PDFs digitalizados (sem texto selecionável).\nFunciona sem internet. Demora alguns "
    "segundos por página na\nprimeira análise; depois o resultado fica guardado.":
        "Recognises the text of scanned PDFs (no selectable text).\nWorks offline. Takes a few seconds per page on "
        "the\nfirst analysis; the result is then saved.",
    "OCR indisponível: faltam os ficheiros de idioma (tessdata).":
        "OCR unavailable: the language files (tessdata) are missing.",
    "Idioma dos PDFs digitalizados": "Language of the scanned PDFs",
    "Número de grupos temáticos. «Auto» escolhe o mais coerente.":
        "Number of topic groups. “Auto” picks the most coherent one.",
    "Clássico: compara as palavras dos artigos (título, palavras-chave e resumo pesam mais).\nRápido; escolhe "
    "automaticamente entre KMeans e agrupamento hierárquico.":
        "Classic: compares the words in the articles (title, keywords and abstract weigh more).\nFast; picks "
        "between KMeans and hierarchical clustering automatically.",
    "Tópicos (NMF): descobre tópicos pelas palavras que aparecem juntas.\nUm artigo pode pertencer a vários "
    "tópicos (marcado com ↪ nos outros).":
        "Topics (NMF): finds topics from words that appear together.\nAn article can belong to several topics "
        "(marked with ↪ in the others).",
    "Semântico: compara o significado dos textos com um modelo de linguagem\nmultilingue (funciona sem internet). "
    "Agrupa bem artigos sobre o mesmo\nassunto mesmo com vocabulário ou línguas diferentes. Mais lento.":
        "Semantic: compares the meaning of the texts with a multilingual language\nmodel (works offline). Groups "
        "articles on the same subject well,\neven with different vocabulary or languages. Slower.",
    "\n\nIndisponível: {reason}": "\n\nUnavailable: {reason}",
    "Método de agrupamento por tema (passe o rato sobre cada opção)":
        "How articles are grouped by topic (hover over each option)",
    "Agrupamento: ": "Grouping: ",
    "   Grupos: ": "   Groups: ",
    "Auto": "Auto",
    "Filtrar metadados": "Filter metadata",
    "Pesquisar no texto": "Search full text",
    "Filtrar metadados: título, autores, revista, palavras-chave.\nPesquisar no texto: procura em todas as "
    "páginas dos artigos\n(use \"aspas\" para expressões exatas).":
        "Filter metadata: title, authors, journal, keywords.\nSearch full text: looks through every page of the "
        "articles\n(use \"quotes\" for exact phrases).",
    "Palavras ou \"expressão exata\"… (Enter)": "Words or \"exact phrase\"… (Enter)",
    "Filtrar por título, autor, palavra-chave…": "Filter by title, author, keyword…",
    "Idioma da aplicação": "Application language",
    "O idioma muda quando a aplicação for reiniciada. Reiniciar agora?":
        "The language changes when the application restarts. Restart now?",
    # --- métodos e grupos
    "Clássico (palavras-chave)": "Classic (keywords)",
    "Tópicos (NMF)": "Topics (NMF)",
    "Semântico (significado)": "Semantic (meaning)",
    "Grupo {n}": "Group {n}",
    # --- painel de tema
    "Termos característicos: {terms}": "Characteristic terms: {terms}",
    "Abrir em janela própria": "Open in its own window",
    "Exportar grupo (RIS)": "Export group (RIS)",
    "Renomear…": "Rename…",
    "Dar um nome próprio a este grupo (fica guardado). Atalho: F2":
        "Give this group your own name (it is saved). Shortcut: F2",
    "Selecione um ou mais artigos na tabela (Ctrl+clique para vários).":
        "Select one or more articles in the table (Ctrl+click for several).",
    "Duplo clique para renomear o grupo": "Double-click to rename the group",
    "{n} artigo": "{n} article",
    "{n} artigos": "{n} articles",
    "\n(nome automático: {auto})": "\n(automatic name: {auto})",
    "\n\nDuplo clique para renomear": "\n\nDouble-click to rename",
    "Nome do grupo (deixe vazio para repor o automático):\n«{name}»":
        "Group name (leave empty to restore the automatic one):\n“{name}”",
    "Não foi possível guardar o nome do grupo em disco.": "Could not save the group name to disk.",
    # --- boas-vindas e análise
    "<h2>Organize os seus artigos por tema</h2><p>Escolha uma pasta com PDFs. O programa lê cada artigo, "
    "identifica as palavras-chave e agrupa-os em temas.<br>Pode depois pré-visualizar cada PDF, rever os "
    "metadados e exportar ficheiros RIS para o EndNote.</p>":
        "<h2>Organise your articles by topic</h2><p>Choose a folder of PDFs. The program reads each article, "
        "identifies its keywords and groups the articles into topics.<br>You can then preview each PDF, review "
        "the metadata and export RIS files for EndNote.</p>",
    "📂  Escolher pasta de PDFs…": "📂  Choose a PDF folder…",
    "Início": "Start",
    "Escolher pasta com artigos em PDF": "Choose a folder of PDF articles",
    "A analisar {folder} …": "Analysing {folder} …",
    "A análise falhou:\n{message}": "The analysis failed:\n{message}",
    "Não foram encontrados PDFs nesta pasta.": "No PDFs were found in this folder.",
    "{n} artigos em {k} grupos · {ok} com metadados do CrossRef":
        "{n} articles in {k} groups · {ok} with CrossRef metadata",
    " · {n} lido por OCR": " · {n} read by OCR",
    " · {n} lidos por OCR": " · {n} read by OCR",
    " · {n} com correções guardadas": " · {n} with saved corrections",
    " · {n} grupo com nome próprio": " · {n} group with a custom name",
    " · {n} grupos com nome próprio": " · {n} groups with custom names",
    " · {n} sem texto legível": " · {n} without readable text",
    "🔍  Pesquisa": "🔍  Search",
    "🔍  Pesquisa ({n})": "🔍  Search ({n})",
    # --- progresso (pipeline)
    "A ler {name}": "Reading {name}",
    "OCR ({i}/{n}): {name}": "OCR ({i}/{n}): {name}",
    "OCR concluído": "OCR finished",
    "A obter metadados no CrossRef": "Fetching metadata from CrossRef",
    "A agrupar por tema": "Grouping by topic",
    "A carregar o modelo semântico": "Loading the semantic model",
    "A calcular o significado de cada artigo": "Working out the meaning of each article",
    # --- exportação
    "Pasta para os ficheiros RIS (um por grupo)": "Folder for the RIS files (one per group)",
    "{n} ficheiro(s) RIS com o mesmo nome já existem nesta pasta e serão substituídos:\n{files}\n\nContinuar?":
        "{n} RIS file(s) with the same name already exist in this folder and will be replaced:\n{files}"
        "\n\nContinue?",
    "Não foi possível escrever os ficheiros:\n{error}": "Could not write the files:\n{error}",
    "{n} ficheiros RIS criados em:\n{folder}\n\n{lines}\n\nCada referência leva o nome do grupo no campo «Label» "
    "do EndNote. Pode importar cada ficheiro para um grupo do EndNote (File › Import › File…, com «Reference "
    "Manager (RIS)»).":
        "{n} RIS files created in:\n{folder}\n\n{lines}\n\nEach reference carries the group name in EndNote's "
        "“Label” field. You can import each file into an EndNote group (File › Import › File…, with “Reference "
        "Manager (RIS)”).",
    "artigos": "articles",
    "selecao": "selection",
    "Exportar RIS": "Export RIS",
    "{n} referências exportadas para:\n{target}": "{n} references exported to:\n{target}",
    "\n\n{n} têm metadados estimados a partir do PDF (sem DOI/CrossRef). Convém revê-las no EndNote, ou usar "
    "antes «Exportar › Completar referências no CrossRef».":
        "\n\n{n} have metadata estimated from the PDF (no DOI/CrossRef). Please review them in EndNote, or use "
        "“Export › Complete references from CrossRef” first.",
    "\n\nNo EndNote: Ficheiro › Importar › Ficheiro, com a opção «Reference Manager (RIS)» e codificação UTF-8.":
        "\n\nIn EndNote: File › Import › File, with the “Reference Manager (RIS)” option and UTF-8 encoding.",
    # --- tabela
    "Título": "Title",
    "Autores": "Authors",
    "Ano": "Year",
    "Revista": "Journal",
    "Metadados": "Metadata",
    "erro": "error",
    "sem texto": "no text",
    "manual ✎": "manual ✎",
    "Também pertence a este tópico (não é o tema principal do artigo).":
        "Also belongs to this topic (not the article's main topic).",
    "Termos: {terms}": "Terms: {terms}",
    # --- pré-visualização e metadados
    "Selecione um artigo para ver a pré-visualização.": "Select an article to see the preview.",
    "Pré-visualização": "Preview",
    "Abrir PDF": "Open PDF",
    "Um autor por linha: Apelido, Nome": "One author per line: Surname, Name",
    "separadas por ;": "separated by ;",
    "Palavras-chave": "Keywords",
    "Resumo": "Abstract",
    "Termos": "Terms",
    "Vol.": "Vol.",
    "N.º": "No.",
    "Págs.": "Pages",
    "Guardar correções": "Save corrections",
    "As correções ficam guardadas neste computador e são\nreaplicadas sempre que o PDF voltar a ser analisado.\n"
    "Também se guardam sozinhas ao mudar de artigo.":
        "Corrections are saved on this computer and\nreapplied whenever the PDF is analysed again.\n"
        "They are also saved automatically when you switch article.",
    "Repor": "Reset",
    "Desfaz as alterações por guardar. Se não houver nenhuma, repõe os\nmetadados automáticos (do PDF/CrossRef) e apaga "
    "as correções\nmanuais deste artigo.":
        "Undoes unsaved changes. If there are none, restores the automatic\nmetadata (from the PDF/CrossRef) and "
        "deletes this article's\nmanual corrections.",
    "Exportar RIS…": "Export RIS…",
    "Exportar a referência deste artigo para um ficheiro RIS": "Export this article's reference to a RIS file",
    "Metadados / RIS": "Metadata / RIS",
    "Página {page} de {total}": "Page {page} of {total}",
    "Metadados confirmados no CrossRef.": "Metadata confirmed on CrossRef.",
    "Metadados corrigidos manualmente (guardados neste computador).":
        "Metadata corrected by hand (saved on this computer).",
    "Metadados estimados a partir do PDF: convém rever antes de exportar.":
        "Metadata estimated from the PDF: review before exporting.",
    " Texto obtido por OCR (PDF digitalizado): confirme título e autores.":
        " Text obtained by OCR (scanned PDF): check the title and authors.",
    " O PDF parece digitalizado (sem texto): ative o OCR e reanalise.":
        " The PDF seems to be scanned (no text): turn on OCR and re-analyse.",
    "As alterações foram aplicadas, mas não foi possível guardá-las em disco:\n{file}":
        "The changes were applied but could not be saved to disk:\n{file}",
    "Apagar as correções manuais deste artigo e repor os metadados automáticos?":
        "Delete this article's manual corrections and restore the automatic metadata?",
    # --- pesquisa
    "Artigo / página": "Article / page",
    "Grupo": "Group",
    "Ocorrências": "Matches",
    "Pesquisa no texto dos artigos": "Full-text search",
    "Escreva palavras na caixa de pesquisa e carregue em Enter. Maiúsculas e acentos são ignorados e cada "
    "palavra encontra também as que começam por ela (clima → climáticas). Use \"aspas\" para uma expressão "
    "exata, OU para alternativas (seca OU cheia) e -palavra para excluir. Também procura nas suas notas.":
        "Type words in the search box and press Enter. Case and accents are ignored and each word also finds "
        "words starting with it (climate → climatic). Use \"quotes\" for an exact phrase, OR for alternatives "
        "(drought OR flood) and -word to exclude. Your notes are searched too.",
    "{n} artigo com «{query}»": "{n} article with “{query}”",
    "{n} artigos com «{query}»": "{n} articles with “{query}”",
    "Clique numa página para a abrir na pré-visualização, com os termos destacados.":
        "Click a page to open it in the preview, with the terms highlighted.",
    "Nenhum artigo contém todos os termos. Experimente menos palavras.":
        "No article contains every term. Try fewer words.",
    "p. {page}:  {snippet}": "p. {page}:  {snippet}",
    # --- OCR, leitura e modelo semântico
    "Português + Inglês": "Portuguese + English",
    "Inglês": "English",
    "Espanhol + Inglês": "Spanish + English",
    "Francês + Inglês": "French + English",
    "Alemão + Inglês": "German + English",
    "Chinês + Inglês": "Chinese + English",
    "Árabe + Inglês": "Arabic + English",
    "PDF protegido por palavra-passe": "Password-protected PDF",
    "Não foi possível ler o PDF: {error}": "Could not read the PDF: {error}",
    "Faltam as bibliotecas onnxruntime/tokenizers.": "The onnxruntime/tokenizers libraries are missing.",
    "O modelo semântico não está instalado (reinstale e escolha o componente «Agrupamento semântico»).":
        "The semantic model is not installed (reinstall and choose the “Semantic grouping” component).",
    "Modelo semântico não encontrado.": "Semantic model not found.",
    # --- janela «Sobre» e estatísticas da IA
    "Sobre — {app}": "About — {app}",
    "Sobre": "About",
    "IA no desenvolvimento": "AI in development",
    "As estatísticas de desenvolvimento não estão incluídas nesta cópia da aplicação (são geradas a partir do "
    "histórico git quando o instalador é criado).":
        "Development statistics are not included in this copy of the application (they are generated from the "
        "git history when the installer is built).",
    "commits feitos com IA": "commits made with AI",
    "{p}% do total": "{p}% of the total",
    "versões criadas": "versions created",
    "sessões de trabalho com a IA": "working sessions with the AI",
    "em {n} dia": "over {n} day",
    "em {n} dias": "over {n} days",
    "linhas escritas pela IA": "lines written by the AI",
    "−{n} removidas": "−{n} removed",
    "Modelo(s) de IA": "AI model(s)",
    "Ferramenta": "Tool",
    "Primeiro e último contributo": "First and last contribution",
    "Commits sem IA": "Commits without AI",
    "Pull requests": "Pull requests",
    "{total} no total, {ai} abertos pela IA, {merged} integrados":
        "{total} in total, {ai} opened by the AI, {merged} merged",
    "Código atual": "Current code",
    "{lines} linhas de Python em {files} ficheiros; {tests} testes automáticos":
        "{lines} lines of Python in {files} files; {tests} automated tests",
    "Em resumo": "Summary",
    "Versões": "Versions",
    "Versão": "Version",
    "Data": "Date",
    "O que mudou": "What changed",
    "Commits": "Commits",
    "Descrição": "Description",
    "Modelo": "Model",
    "Linhas": "Lines",
    "sem IA": "no AI",
    "Como se mede": "How it is measured",
    "Os números vêm do histórico git do projeto, lido quando o instalador é criado; a aplicação não usa a internet "
    "para os mostrar. Um commit conta como feito com IA quando tem a linha «Co-Authored-By» de um modelo Claude, que "
    "o Claude Code acrescenta a cada commit seu; as sessões contam-se pelas linhas «Claude-Session». Contam-se todos os "
    "ficheiros do repositório da aplicação. Estatísticas geradas em {date}.":
        "The figures come from the project's git history, read when the installer is built; the application does "
        "not use the internet to show them. A commit counts as made with AI when it has a Claude model's "
        "“Co-Authored-By” line, which Claude Code adds to each of its commits; sessions are counted from the "
        "“Claude-Session” lines. All files in the application's repository are counted. Statistics generated on {date}.",
    "O que não está disponível": "What is not available",
    "Tokens consumidos, custo, duração das conversas e número de mensagens trocadas com a IA não ficam registados "
    "no repositório, por isso não são mostrados aqui em vez de serem estimados. Esses dados podem ser consultados "
    "na conta Claude de quem desenvolveu o projeto.":
        "Tokens used, cost, conversation length and the number of messages exchanged with the AI are not recorded "
        "in the repository, so they are left out here rather than estimated. They can be checked in the Claude "
        "account of whoever developed the project.",
    "Versão {v}": "Version {v}",
    "Organiza coleções de artigos científicos em PDF por tema, permite rever os metadados e exporta referências "
    "RIS para o EndNote, Zotero ou Mendeley.":
        "Organises collections of scientific PDF articles by topic, lets you review their metadata and exports RIS "
        "references for EndNote, Zotero or Mendeley.",
    "Desenvolvida com a ajuda de IA (Claude Code, da Anthropic): veja o separador ao lado.":
        "Developed with the help of AI (Claude Code, by Anthropic): see the next tab.",
    "Licença": "Licence",
    "Software livre, distribuído com a licença {licence}. Pode usá-lo, estudá-lo, alterá-lo e "
    "partilhá-lo nos termos dessa licença. É fornecido sem qualquer garantia.":
        "Free software, distributed under the {licence} licence. You may use, study, change and share it "
        "under the terms of that licence. It comes with no warranty of any kind.",
    "Código-fonte:": "Source code:",
    "Componentes de terceiros": "Third-party components",
    "(com Tesseract OCR)": "(with Tesseract OCR)",
    "(idiomas do OCR)": "(OCR languages)",
    "(modelo semântico)": "(semantic model)",
    "metadados bibliográficos (online)": "bibliographic metadata (online)",
    # --- Markdown
    "RIS: tudo num só ficheiro…": "RIS: everything in one file…",
    "RIS: um ficheiro por grupo…": "RIS: one file per group…",
    "Markdown (.md): todos os artigos, uma pasta por grupo…": "Markdown (.md): all articles, one folder per group…",
    "⇩  Exportar": "⇩  Export",
    "Converter para Markdown os artigos selecionados (ou o grupo todo, se não houver seleção)":
        "Convert the selected articles to Markdown (or the whole group if nothing is selected)",
    "⇩ .md": "⇩ .md",
    "Converter este artigo para Markdown (.md)": "Convert this article to Markdown (.md)",
    "Cancelar": "Cancel",
    "Pasta para os ficheiros Markdown": "Folder for the Markdown files",
    "A converter para Markdown…": "Converting to Markdown…",
    "{n} ficheiro(s) Markdown criados em:\n{folder}\n\nCada ficheiro tem os metadados (com as suas correções) num "
    "cabeçalho YAML, o resumo e o texto integral do artigo.":
        "{n} Markdown file(s) created in:\n{folder}\n\nEach file has the metadata (with your corrections) in a YAML "
        "header, the abstract and the article's full text.",
    "Abrir pasta": "Open folder",
    "Texto integral": "Full text",
    "Texto obtido por OCR das primeiras {n} páginas (PDF digitalizado).":
        "Text obtained by OCR from the first {n} pages (scanned PDF).",
    "Sem texto extraível (PDF digitalizado sem OCR ou ilegível).":
        "No extractable text (scanned PDF without OCR, or unreadable).",
    # 0.8.0: notas, duplicados, atualizações
    'ficheiro idêntico': 'identical file',
    'mesmo DOI': 'same DOI',
    'título quase igual': 'nearly identical title',
    'Artigo / ficheiro': 'Article / file',
    'Artigos duplicados': 'Duplicate articles',
    'Artigos repetidos: {groups}, em {files} ficheiros. Nada é apagado: decida quais quer manter e remova os outros no Explorador do Windows.': 'Repeated articles: {groups}, across {files} files. Nothing is deleted: decide which ones to keep and remove the others in Windows Explorer.',
    'Mostrar na pasta': 'Show in folder',
    'Pasta': 'Folder',
    'Tamanho': 'Size',
    'Ver na aplicação': 'Show in the app',
    'manual': 'manual',
    ' · {n} artigo repetido': ' · {n} repeated article',
    ' · {n} artigos repetidos': ' · {n} repeated articles',
    ' · {n} com nota': ' · {n} with a note',
    ' · {n} com notas': ' · {n} with notes',
    'Artigos repetidos na pasta: o mesmo ficheiro, o mesmo DOI ou o mesmo título': 'Repeated articles in the folder: the same file, the same DOI or the same title',
    'Procurar atualizações automaticamente': 'Check for updates automatically',
    'Procurar atualizações…': 'Check for updates…',
    'Sobre o {app}…': 'About {app}…',
    '⧉  Duplicados': '⧉  Duplicates',
    '⧉  Duplicados ({n})': '⧉  Duplicates ({n})',
    'Notas pessoais': 'Personal notes',
    'Duplicado ({reason}) de: {files}': 'Duplicate ({reason}) of: {files}',
    'Nota: {note}': 'Note: {note}',
    'A escrever…': 'Typing…',
    'Escreva aqui as suas notas sobre este artigo: ideias, citações, onde o vai usar…\nSão guardadas automaticamente neste computador, entram na exportação RIS (campo Notes) e no .md.': 'Write your notes about this article here: ideas, quotes, where you will use it…\nThey are saved automatically on this computer and included in the RIS export (Notes field) and in the .md.',
    'Nota guardada.': 'Note saved.',
    'Notas': 'Notes',
    'Não foi possível guardar a nota em disco.': 'The note could not be saved to disk.',
    '<b>Está disponível a versão {new}</b> (tem a {old}).': '<b>Version {new} is available</b> (you have {old}).',
    'A descarregar a versão {v}…': 'Downloading version {v}…',
    'A procurar atualizações…': 'Checking for updates…',
    'Abrir página de transferência': 'Open download page',
    'Está a usar a versão mais recente ({v}).': 'You are using the latest version ({v}).',
    'Ignorar esta versão': 'Skip this version',
    'Instalar agora': 'Install now',
    'Mais tarde': 'Later',
    'Novidades:': "What's new:",
    'Não foi possível descarregar a atualização:\n{error}': 'The update could not be downloaded:\n{error}',
    'Não foi possível iniciar o instalador:\n{file}': 'The installer could not be started:\n{file}',
    'Não foi possível procurar atualizações:\n{error}': 'Could not check for updates:\n{error}',
    '⬆  Nova versão {v}': '⬆  New version {v}',
    # --- grafos de coautoria e palavras-chave
    "🕸  Grafos": "🕸  Graphs",
    "Redes de coautoria e de palavras-chave: clique num nó para ver os artigos":
        "Co-authorship and keyword networks: click a node to see its articles",
    "Grafos — {app}": "Graphs — {app}",
    "Grafo:": "Graph:",
    "Coautoria (autores)": "Co-authorship (authors)",
    "Coautoria: autores ligados quando assinam o mesmo artigo.\nPalavras-chave: termos ligados quando aparecem "
    "no mesmo artigo.":
        "Co-authorship: authors linked when they sign the same article.\nKeywords: terms linked when they appear "
        "in the same article.",
    "  Ligações mín.:": "  Min. links:",
    "  Máx. nós:": "  Max. nodes:",
    "Mostrar só ligações com pelo menos este número de artigos em comum":
        "Only show links with at least this many articles in common",
    "Número máximo de nós (ficam os que têm mais artigos)": "Maximum number of nodes (those with most articles stay)",
    "Esconder nós sem ligações": "Hide unlinked nodes",
    "Completar com termos característicos": "Fill in with characteristic terms",
    "Os artigos sem palavras-chave usam os termos que o agrupamento temático encontrou (nós com padrão).":
        "Articles without keywords use the terms found by the topic grouping (patterned nodes).",
    "Procurar nó…": "Find node…",
    "Ajustar": "Fit",
    "Ver o grafo inteiro (a roda do rato aproxima, arrastar desloca)":
        "Show the whole graph (mouse wheel zooms, drag to pan)",
    "Imagem (PNG)…": "Image (PNG)…",
    "GraphML (Gephi)…": "GraphML (Gephi)…",
    "Exportar para o Gephi, Cytoscape ou yEd": "Export to Gephi, Cytoscape or yEd",
    "Exportar GraphML": "Export GraphML",
    "Guardar imagem": "Save image",
    "Não foi possível guardar a imagem.": "The image could not be saved.",
    "coautoria": "co-authorship",
    "palavras-chave": "keywords",
    "autores": "authors",
    "Clique num nó para ver os artigos.": "Click a node to see its articles.",
    "Clique para abrir o artigo na janela principal": "Click to open the article in the main window",
    "Artigos:": "Articles:",
    "Coautores:": "Co-authors:",
    "Aparece com:": "Appears with:",
    "Escondido pelos filtros atuais": "Hidden by the current filters",
    "Também escrito: {names}": "Also written: {names}",
    "(termo característico: os artigos não indicam palavras-chave)":
        "(characteristic term: the articles list no keywords)",
    "{a} — {b}: {n} artigo(s) em comum": "{a} — {b}: {n} article(s) in common",
    "{shown} de {total} {what} · {links} ligações · {covered} de {n} artigos com {what}":
        "{shown} of {total} {what} · {links} links · {covered} of {n} articles with {what}",
    ". Os autores vêm do CrossRef (com DOI e modo online) ou dos metadados do PDF; pode acrescentá-los no "
    "separador «Metadados / RIS» da pré-visualização.":
        ". Authors come from CrossRef (with a DOI and online mode) or from the PDF metadata; you can add them in "
        "the “Metadata / RIS” tab of the preview.",
    "{n} comunidade ligada": "{n} linked community",
    "{n} comunidades ligadas": "{n} linked communities",
    "Cor = grupo temático mais comum: ": "Colour = most common topic group: ",
    "outros grupos": "other groups",
    "Nenhum nó corresponde a «{text}».": "No node matches “{text}”.",
    # --- completar referências no CrossRef (0.10.0)
    "A completar referências no CrossRef": "Completing references from CrossRef",
    "Alguns pedidos falharam por falta de ligação à internet: tente de novo mais tarde.":
        "Some requests failed because there is no internet connection: try again later.",
    "Nenhuma referência precisava de dados novos do CrossRef.": "No reference needed new data from CrossRef.",
    "{n} artigo não foi encontrado (sem DOI ou título reconhecido).":
        "{n} article was not found (no DOI or recognised title).",
    "{n} artigos não foram encontrados (sem DOI ou título reconhecido).":
        "{n} articles were not found (no DOI or recognised title).",
    "{n} referência completada no CrossRef ({f} campos preenchidos).":
        "{n} reference completed from CrossRef ({f} fields filled in).",
    "{n} referências completadas no CrossRef ({f} campos preenchidos).":
        "{n} references completed from CrossRef ({f} fields filled in).",
    "A consultar o CrossRef…": "Querying CrossRef…",
    "Completar pelo DOI": "Complete from DOI",
    "Do CrossRef: {fields}. Se não quiser estes dados, clique em «Repor».":
        "From CrossRef: {fields}. If you do not want them, click “Reset”.",
    "Escreva um DOI válido (ex.: 10.1038/nature14539).": "Enter a valid DOI (e.g. 10.1038/nature14539).",
    "O CrossRef não conhece este DOI. Confirme-o no PDF.": "CrossRef does not know this DOI. Check it in the PDF.",
    "O CrossRef não tem dados novos para este artigo.": "CrossRef has no new data for this article.",
    "Procura este DOI no CrossRef e preenche os campos em falta\n(revista, volume, número, páginas, editora, "
    "ISSN/ISBN…).\nNos metadados estimados a partir do PDF, substitui-os pelos do CrossRef.":
        "Looks up this DOI in CrossRef and fills in the missing fields\n(journal, volume, issue, pages, publisher, "
        "ISSN/ISBN…).\nMetadata estimated from the PDF is replaced by CrossRef's.",
    "Sem ligação ao CrossRef: verifique a internet e tente de novo.":
        "Cannot reach CrossRef: check the internet connection and try again.",
    "ano": "year",
    "data": "date",
    "editora": "publisher",
    "editores": "editors",
    "idioma": "language",
    "número": "issue",
    "páginas": "pages",
    "resumo": "abstract",
    "revista": "journal",
    "título": "title",
    "volume": "volume",
    # --- pesquisa no texto integral (0.11.0)
    "pesquisa": "search",
    " ou ": " or ",
    " · sem: {terms}": " · without: {terms}",
    "Exportar para um ficheiro RIS os artigos encontrados": "Export the articles found to a RIS file",
    "Exportar resultados (RIS)…": "Export results (RIS)…",
    "Nota:  {snippet}": "Note:  {snippet}",
    "Procura: {terms}": "Searching for: {terms}",
    # --- duplicados: cópia a manter, pôr de parte, outras versões (0.12.0)
    "outra versão (ex.: preprint e publicado)": "another version (e.g. preprint and published)",
    "Artigos repetidos: {groups}, em {files} ficheiros. A cópia marcada com ✓ é a que convém manter (tem "
    "correções ou notas, metadados do CrossRef, mais páginas). As cópias a mais já não entram nas exportações "
    "RIS e podem ser postas de parte na subpasta «{folder}»: nada é apagado.":
        "Repeated articles: {groups}, in {files} files. The copy marked ✓ is the one worth keeping (it has "
        "corrections or notes, CrossRef metadata, more pages). Extra copies are no longer included in RIS "
        "exports and can be set aside in the “{folder}” subfolder: nothing is deleted.",
    "Manter": "Keep",
    "Mover este PDF para a subpasta «{folder}» (não é apagado)": "Move this PDF to the “{folder}” subfolder "
                                                                 "(it is not deleted)",
    "Mover para «{folder}» todas as cópias não marcadas com ✓.\nAs «outras versões» ficam onde estão.":
        "Move every copy not marked ✓ to “{folder}”.\n“Other versions” stay where they are.",
    "Mover {n} cópia a mais para a subpasta «{folder}»?\nA pasta é depois reanalisada.":
        "Move {n} extra copy to the “{folder}” subfolder?\nThe folder is then analysed again.",
    "Mover {n} cópias a mais para a subpasta «{folder}»?\nA pasta é depois reanalisada.":
        "Move {n} extra copies to the “{folder}” subfolder?\nThe folder is then analysed again.",
    "Mover «{name}» para a subpasta «{folder}»?\nA pasta é depois reanalisada.":
        "Move “{name}” to the “{folder}” subfolder?\nThe folder is then analysed again.",
    "Não foi possível mover {n} ficheiros (estão abertos noutro programa?).":
        "Could not move {n} files (are they open in another program?).",
    "Pôr de parte": "Set aside",
    "Pôr de parte as cópias a mais ({n})…": "Set aside extra copies ({n})…",
    "\n\n{n} cópia repetida não foi exportada (ver «Duplicados»).":
        "\n\n{n} repeated copy was not exported (see “Duplicates”).",
    "\n\n{n} cópias repetidas não foram exportadas (ver «Duplicados»).":
        "\n\n{n} repeated copies were not exported (see “Duplicates”).",
    "{n} cópia posta de parte em «{folder}»": "{n} copy set aside in “{folder}”",
    "{n} cópias postas de parte em «{folder}»": "{n} copies set aside in “{folder}”",
    # --- etiquetas (0.13.0)
    "\nJá usadas: {tags}": "\nAlready used: {tags}",
    "Clique numa etiqueta para ver só os artigos com ela (de novo para limpar)":
        "Click a tag to show only the articles that have it (again to clear)",
    "Etiquetar": "Tag",
    "Etiquetas": "Tags",
    "Etiquetas a juntar a {n} artigo (separadas por vírgulas):": "Tags to add to {n} article (comma-separated):",
    "Etiquetas a juntar a {n} artigos (separadas por vírgulas):": "Tags to add to {n} articles (comma-separated):",
    "Etiquetas: {tags}": "Tags: {tags}",
    "As etiquetas ficam guardadas neste computador, entram na exportação RIS\n(campo Keywords) e no .md, e "
    "servem para filtrar: escreva #etiqueta\nna caixa de filtro ou clique na etiqueta na lista à esquerda.":
        "Tags are saved on this computer, included in the RIS export\n(Keywords field) and in the .md, and can be "
        "used to filter: type #tag\nin the filter box or click the tag in the list on the left.",
    "Etiquetas guardadas.": "Tags saved.",
    "Etiquetas separadas por vírgulas: método, capítulo 2, a ler…": "Comma-separated tags: method, chapter 2, to read…",
    "Já usadas (clique para juntar): {tags}": "Already used (click to add): {tags}",
    "Notas pessoais e etiquetas deste artigo": "Personal notes and tags for this article",
    "Não foi possível guardar as etiquetas em disco.": "Could not save the tags to disk.",
    # --- BibTeX e CSL-JSON (0.15.0)
    "Exportar grupo…": "Export group…",
    "Exportar as referências do grupo em RIS, BibTeX ou CSL-JSON": "Export the group's references as RIS, BibTeX or CSL-JSON",
    "Tudo num só ficheiro (RIS, BibTeX ou CSL-JSON)…": "Everything in one file (RIS, BibTeX or CSL-JSON)…",
    "RIS para o EndNote, BibTeX para LaTeX/JabRef, CSL-JSON para o Zotero,\no Mendeley e o Pandoc: escolha o tipo "
    "de ficheiro ao gravar.":
        "RIS for EndNote, BibTeX for LaTeX/JabRef, CSL-JSON for Zotero,\nMendeley and Pandoc: choose the file type "
        "when saving.",
    "BibTeX: um ficheiro por grupo…": "BibTeX: one file per group…",
    "CSL-JSON: um ficheiro por grupo…": "CSL-JSON: one file per group…",
    "Pasta para os ficheiros {format} (um por grupo)": "Folder for the {format} files (one per group)",
    "{n} ficheiro(s) {format} com o mesmo nome já existem nesta pasta e serão substituídos:\n{files}\n\nContinuar?":
        "{n} {format} file(s) with the same name already exist in this folder and will be replaced:\n{files}"
        "\n\nContinue?",
    "{n} ficheiros {format} criados em:\n{folder}\n\n{lines}": "{n} {format} files created in:\n{folder}\n\n{lines}",
    "Em LaTeX: \\bibliography ou \\addbibresource (BibLaTeX). No Zotero: Ficheiro › Importar…; "
    "no JabRef: Ficheiro › Abrir. O grupo vai no campo «groups» e a nota pessoal em «annote».":
        "In LaTeX: \\bibliography or \\addbibresource (BibLaTeX). In Zotero: File › Import…; in JabRef: "
        "File › Open. The group goes in the «groups» field and the personal note in «annote».",
    "No Zotero: Ficheiro › Importar…; no Pandoc/Quarto: --bibliography=ficheiro.json. As etiquetas vão em "
    "«keyword» e a nota pessoal em «note».":
        "In Zotero: File › Import…; in Pandoc/Quarto: --bibliography=file.json. Tags go in «keyword» and the "
        "personal note in «note».",
    "Cada referência leva o nome do grupo no campo «Label» do EndNote. Pode importar cada ficheiro para um grupo "
    "do EndNote (File › Import › File…, com «Reference Manager (RIS)»).":
        "Each reference carries the group name in EndNote's «Label» field. You can import each file into an EndNote "
        "group (File › Import › File…, with «Reference Manager (RIS)»).",
    "No EndNote: Ficheiro › Importar › Ficheiro, com a opção «Reference Manager (RIS)» e codificação UTF-8.":
        "In EndNote: File › Import › File, with the «Reference Manager (RIS)» option and UTF-8 encoding.",
    "Exportar referências": "Export references",
    "Não foi possível escrever o ficheiro:\n{error}": "Could not write the file:\n{error}",
    "\n\n{n} têm metadados estimados a partir do PDF (sem DOI/CrossRef). Convém revê-las no gestor de "
    "referências, ou usar antes «Exportar › Completar referências no CrossRef».":
        "\n\n{n} have metadata estimated from the PDF (no DOI/CrossRef). Review them in your reference manager, "
        "or use «Export › Complete references from CrossRef» first.",
    "Exportar resultados…": "Export results…",
    "Exportar os artigos encontrados em RIS, BibTeX ou CSL-JSON": "Export the articles found as RIS, BibTeX or CSL-JSON",
    "Exportar referência…": "Export reference…",
    "Exportar a referência deste artigo em RIS, BibTeX ou CSL-JSON": "Export this article's reference as RIS, BibTeX or CSL-JSON",
    # --- renomear PDFs e vigiar a pasta (0.16.0)
    " {n} já não estava onde ficou.": " {n} was no longer where it had been left.",
    " {n} já não estavam onde ficaram.": " {n} were no longer where they had been left.",
    " {n} não foi possível renomear (aberto noutro programa?).": " {n} could not be renamed (open in another program?).",
    " {n} não foi possível renomear (abertos noutro programa?).": " {n} could not be renamed (open in another program?).",
    "A ler {n} PDF novo…": "Reading {n} new PDF…",
    "A ler {n} PDFs novos…": "Reading {n} new PDFs…",
    "Desfazer a última renomeação": "Undo the last renaming",
    "Dá a cada PDF um nome a partir dos metadados, com um padrão à escolha,\ndepois de mostrar os nomes novos para "
    "confirmar.":
        "Gives each PDF a name built from its metadata, with a pattern of your choice,\nafter showing the new names "
        "for confirmation.",
    "Os PDFs que forem copiados para a pasta são lidos e postos no grupo\nmais parecido, sem refazer a análise. Os "
    "que forem apagados saem da lista.":
        "PDFs copied into the folder are read and placed in the most similar\ngroup, without redoing the analysis. "
        "Deleted ones leave the list.",
    "PDF novo: «{name}» foi para o grupo «{group}».": "New PDF: «{name}» went to the group «{group}».",
    "Renomear PDFs (Autor_Ano_Título)…": "Rename PDFs (Author_Year_Title)…",
    "Renomear os PDFs e vigiar a pasta": "Rename the PDFs and watch the folder",
    "Vigiar a pasta: pôr os PDFs novos no grupo certo": "Watch the folder: put new PDFs in the right group",
    "{n} PDF novo foi posto em: {groups}.": "{n} new PDF was placed in: {groups}.",
    "{n} PDFs novos foram postos em: {groups}.": "{n} new PDFs were placed in: {groups}.",
    "{n} PDF renomeado.": "{n} PDF renamed.",
    "{n} PDFs renomeados.": "{n} PDFs renamed.",
    "{n} PDF saiu da pasta e da lista.": "{n} PDF left the folder and the list.",
    "{n} PDFs saíram da pasta e da lista.": "{n} PDFs left the folder and the list.",
    "{n} PDF voltou ao nome anterior.": "{n} PDF went back to its previous name.",
    "{n} PDFs voltaram ao nome anterior.": "{n} PDFs went back to their previous names.",
    "🗂  Pasta": "🗂  Folder",
    " · {n} fica como está (sem título nem autor)": " · {n} stays as it is (no title or author)",
    " · {n} ficam como estão (sem título nem autor)": " · {n} stay as they are (no title or author)",
    " · {n} já tem este nome": " · {n} already has this name",
    " · {n} já têm este nome": " · {n} already have this name",
    "(fica igual: faltam o título e o autor)": "(unchanged: title and author are missing)",
    "Campo desconhecido: {fields}": "Unknown field: {fields}",
    "Campos: {autor} apelido do 1.º autor · {autores} Silva, Silva_Costa ou Silva_et_al · {ano} · {titulo} "
    "primeiras 8 palavras, sem subtítulo · {titulo_completo} · {revista}. Os campos vazios desaparecem com o "
    "separador.":
        "Fields: {autor} first author's surname · {autores} Silva, Silva_Costa or Silva_et_al · {ano} year · "
        "{titulo} first 8 words, no subtitle · {titulo_completo} full title · {revista} journal. Empty fields "
        "disappear with their separator.",
    "Nome atual": "Current name",
    "Nome novo": "New name",
    "Padrão do nome": "Name pattern",
    "Renomear PDFs": "Rename PDFs",
    "Renomear {n} ficheiro": "Rename {n} file",
    "Renomear {n} ficheiros": "Rename {n} files",
    "Só letras sem acentos e sem espaços (para programas antigos)": "Only unaccented letters and no spaces (for older programs)",
    "Só muda o nome dos ficheiros, na mesma pasta. As correções, notas e etiquetas acompanham o PDF. Pode desfazer "
    "em «Pasta › Desfazer a última renomeação».":
        "Only the file names change, in the same folder. Corrections, notes and tags follow the PDF. You can undo "
        "with «Folder › Undo the last renaming».",
    "{n} PDF com nome novo": "{n} PDF with a new name",
    "{n} PDFs com nome novo": "{n} PDFs with a new name",
    "Artigos novos": "New articles",
    # --- linha temporal (0.14.0)
    "Artigos por ano de publicação e evolução dos temas ao longo do tempo":
        "Articles per publication year and how the topics evolve over time",
    "📈  Linha temporal": "📈  Timeline",
    "Período": "Period",
    "Sem ano": "No year",
    "Termos mais frequentes": "Most frequent terms",
    "Total": "Total",
    "sem grupo": "no group",
    "  Períodos de:": "  Periods of:",
    " ↑ a crescer": " ↑ growing",
    " ↓ a perder peso": " ↓ shrinking",
    "Artigos por ano": "Articles per year",
    "Artigos por ano: quantos artigos de cada grupo em cada período.\nEvolução dos temas: que parte dos artigos "
    "de cada período pertence a cada grupo.":
        "Articles per year: how many articles of each group in each period.\nTopic evolution: what share of each "
        "period's articles belongs to each group.",
    "Clique num período para ver os artigos.": "Click a period to see its articles.",
    "Contagens por período e grupo, para abrir no Excel": "Counts per period and group, to open in Excel",
    "Evolução dos temas (%)": "Topic evolution (%)",
    "Guardar tabela": "Save table",
    "Juntar os anos em períodos (útil com poucos artigos por ano)":
        "Group years into periods (useful with few articles per year)",
    "Linha temporal — {app}": "Timeline — {app}",
    "Nenhum artigo tem ano de publicação conhecido.": "No article has a known publication year.",
    "Tabela (CSV)…": "Table (CSV)…",
    "Termos mais frequentes: {terms}": "Most frequent terms: {terms}",
    "Vista:": "View:",
    "linha temporal.csv": "timeline.csv",
    "linha temporal.png": "timeline.png",
    "{n} ano": "{n} year",
    "{n} anos": "{n} years",
    "{n} artigo sem ano não aparece (pode corrigi-lo em Metadados / RIS).":
        "{n} article without a year is not shown (you can fix it in Metadata / RIS).",
    "{n} artigos com ano, de {first} a {last}.": "{n} articles with a year, from {first} to {last}.",
    "{n} artigos sem ano não aparecem (podem corrigir-se em Metadados / RIS).":
        "{n} articles without a year are not shown (you can fix them in Metadata / RIS).",
    # --- nomes das barras de ferramentas (menu do botão direito)
    "Barra principal": "Main toolbar",
    "Opções da análise": "Analysis options",
}

_TRANSLATIONS = {"en": EN, "fr": FR, "zh": ZH, "ar": AR}
