"""Tradução francesa da interface (ver ``i18n``): a chave é o texto português.

Escreve-se com espaços normais; ``_typography`` põe os espaços inseparáveis que o francês
pede antes de «: ; ? ! %» e dentro das aspas, para a pontuação nunca ficar sozinha na linha.
"""

from __future__ import annotations

import re


def _typography(text: str) -> str:
    return re.sub(r" (?=[:;?!%»])|(?<=«) ", "\u00a0", text)


_TEXTS: dict[str, str] = {
    # --- 0.21.0
    "Por ler": "Non lus",
    " · {n} revisto": " · {n} vérifié",
    " · {n} revistos": " · {n} vérifiés",
    "A mudança de grupo foi feita, mas não foi possível guardá-la em disco:\n{file}":
        "Le changement de groupe a été fait, mais n’a pas pu être enregistré sur le disque :\n{file}",
    "Abrir a linha temporal": "Ouvrir la chronologie",
    "Abrir esta ajuda": "Ouvrir cette aide",
    "Abrir os grafos": "Ouvrir les graphes",
    "Abrir uma pasta": "Ouvrir un dossier",
    "Ajuda": "Aide",
    "Ajuda, atalhos e informação sobre a aplicação (F1)":
        "Aide, raccourcis et informations sur l’application (F1)",
    "Artigo mudado de grupo à mão.": "Article changé de groupe à la main.",
    "Artigo repetido na pasta.": "Article en double dans le dossier.",
    "Artigos": "Articles",
    "Artigos do grupo {name}": "Articles du groupe {name}",
    "Até à versão 0.19.2 chamava-se «Organizador de Artigos».":
        "Appelée « Organizador de Artigos » jusqu’à la version 0.19.2.",
    "Cancelado antes do fim.": "Annulé avant la fin.",
    "Clique num artigo para o ver. Em «Metadados / RIS» pode corrigir os dados ou marcá-los como revistos.":
        "Cliquez sur un article pour le voir. Dans « Métadonnées / RIS », vous pouvez corriger ses données ou les marquer comme vérifiées.",
    "Com «Online» ligado (na barra de cima), o DOI de cada artigo, ou o título e o primeiro autor, são enviados ao CrossRef para obter os metadados. O PDF nunca é enviado.":
        "Avec « En ligne » activé (dans la barre du haut), le DOI de chaque article, ou son titre et son premier auteur, est envoyé à CrossRef pour obtenir les métadonnées. Le PDF n’est jamais envoyé.",
    "Com «Online» ligado, o DOI de cada artigo é enviado ao CrossRef; se não houver DOI, ou se não for conhecido, vão o título e o primeiro autor. Os PDFs, as notas e as etiquetas nunca são enviados.":
        "Avec « En ligne » activé, le DOI de chaque article est envoyé à CrossRef ; s’il n’y a pas de DOI, ou s’il y est inconnu, ce sont le titre et le premier auteur. Les PDF, les notes et les étiquettes ne sont jamais envoyés.",
    "Como usar, símbolos e atalhos (F1)": "Mode d’emploi, symboles et raccourcis (F1)",
    "Compara as palavras dos artigos. Rápido; serve para começar.":
        "Compare les mots des articles. Rapide ; convient pour commencer.",
    "Compara o significado, mesmo entre línguas diferentes. Mais lento.":
        "Compare le sens, même entre langues différentes. Plus lent.",
    "Completar referências no CrossRef (envia o DOI ou o título)…":
        "Compléter les références avec CrossRef (envoie le DOI ou le titre)…",
    "Dados estimados que confirmou.": "Données estimées que vous avez confirmées.",
    "Dados lidos do PDF, sem confirmação do CrossRef.":
        "Données lues dans le PDF, sans confirmation de CrossRef.",
    "Dar um nome ao grupo": "Nommer le groupe",
    "Em «Exportar», grave as referências em RIS (EndNote), BibTeX ou CSL-JSON (Zotero, Mendeley).":
        "Dans « Exporter », enregistrez les références en RIS (EndNote), BibTeX ou CSL-JSON (Zotero, Mendeley).",
    "Escolha uma pasta com PDFs. Os artigos aparecem agrupados por tema, na lista da esquerda.":
        "Choisissez un dossier de PDF. Les articles apparaissent regroupés par thème, dans la liste de gauche.",
    "Escreva o número da página e carregue em Enter": "Saisissez le numéro de page et appuyez sur Entrée",
    "Etiquetar, mudar de grupo ou marcar como revistos os artigos selecionados\n(Ctrl+clique para vários; o clique direito na tabela abre o mesmo menu)":
        "Étiqueter les articles sélectionnés, les changer de groupe ou les marquer comme vérifiés\n(Ctrl+clic pour plusieurs ; le clic droit dans le tableau ouvre le même menu)",
    "Etiquetar…": "Étiqueter…",
    "Fechar aviso": "Fermer l’avis",
    "Grupos temáticos": "Groupes thématiques",
    "Ir para a caixa de pesquisa": "Aller au champ de recherche",
    "Marcar como revisto": "Marquer comme vérifié",
    "Mover para o grupo": "Déplacer vers le groupe",
    "Muda ao reiniciar:": "Change au redémarrage :",
    "Mudado para este grupo à mão.": "Placé dans ce groupe à la main.",
    "Mudar de página na pré-visualização": "Changer de page dans l’aperçu",
    "Método de agrupamento": "Méthode de regroupement",
    "Métodos de agrupamento": "Méthodes de regroupement",
    "Nenhuma referência foi completada.": "Aucune référence n’a été complétée.",
    "Não foi possível ler o PDF: o ficheiro está danificado ou não é um PDF.":
        "Impossible de lire le PDF : le fichier est endommagé ou n’est pas un PDF.",
    "Não foi possível ler o PDF: o ficheiro já não está na pasta.":
        "Impossible de lire le PDF : le fichier n’est plus dans le dossier.",
    "Não há PDFs em «{folder}». Escolha outra pasta ou copie para lá os artigos e clique em «Reanalisar».":
        "Il n’y a pas de PDF dans « {folder} ». Choisissez un autre dossier, ou copiez-y les articles et cliquez sur « Réanalyser ».",
    "Nós ligados": "Nœuds liés",
    "Número": "Numéro",
    "Número de grupos": "Nombre de groupes",
    "O modo online está desligado. Enviar mesmo assim ao CrossRef o DOI de cada artigo (ou o título e o primeiro autor)?":
        "Le mode en ligne est désactivé. Envoyer quand même à CrossRef le DOI de chaque article (ou son titre et son premier auteur) ?",
    "O que sai do computador": "Ce qui quitte l’ordinateur",
    "O tema principal do artigo é outro.": "Le thème principal de l’article est un autre.",
    "Onde procurar": "Où chercher",
    "Os metadados estimados estão certos: o artigo deixa de aparecer como «estimado · rever».":
        "Les métadonnées estimées sont correctes : l’article n’apparaît plus comme « estimé · à vérifier ».",
    "PDFs digitalizados (ative o OCR e reanalise), protegidos por palavra-passe, danificados ou quase sem texto. A coluna «Metadados» indica o motivo.":
        "PDF numérisés (activez l’OCR et réanalysez), protégés par mot de passe, endommagés ou presque sans texte. La colonne « Métadonnées » indique le motif.",
    "Pesquisar": "Rechercher",
    "Preenche revista, volume, número, páginas, editora e ISSN/ISBN\nem falta, antes de exportar para o EndNote. Envia o DOI de cada artigo\nou, se não houver, o título e o primeiro autor. O PDF nunca é enviado.":
        "Complète la revue, le volume, le numéro, les pages, l’éditeur et l’ISSN/ISBN\nmanquants avant l’exportation vers EndNote. Envoie le DOI de chaque article\nou, à défaut, son titre et son premier auteur. Le PDF n’est jamais envoyé.",
    "Página": "Page",
    "Página do PDF": "Page du PDF",
    "Páginas": "Pages",
    "Reanalisar a pasta": "Réanalyser le dossier",
    "Resultados da pesquisa": "Résultats de la recherche",
    "Se um artigo estiver no grupo errado, selecione-o e use «Seleção › Mover para o grupo».":
        "Si un article est dans le mauvais groupe, sélectionnez-le et utilisez « Sélection › Déplacer vers le groupe ».",
    "Seleção": "Sélection",
    "Sem ligação ao CrossRef.": "Pas de connexion à CrossRef.",
    "Sem ligação ao CrossRef: {n} artigo não foi consultado. Tente de novo mais tarde.":
        "Pas de connexion à CrossRef : {n} article n’a pas été consulté. Réessayez plus tard.",
    "Sem ligação ao CrossRef: {n} artigos não foram consultados. Tente de novo mais tarde.":
        "Pas de connexion à CrossRef : {n} articles n’ont pas été consultés. Réessayez plus tard.",
    "Símbolos": "Symboles",
    "Teclado": "Clavier",
    "Tem etiquetas.": "A des étiquettes.",
    "Tem uma nota ou, na coluna «Metadados», correções à mão.":
        "A une note ou, dans la colonne « Métadonnées », des corrections manuelles.",
    "Tentar de novo": "Réessayer",
    "Um artigo pode pertencer a vários temas.": "Un article peut appartenir à plusieurs thèmes.",
    "Voltar ao grupo automático": "Revenir au groupe automatique",
    "Volume": "Volume",
    "danificado": "endommagé",
    "não encontrado": "introuvable",
    "protegido": "protégé",
    "revisto ✓": "vérifié ✓",
    "{n} artigo ficou com metadados estimados a partir do PDF.":
        "{n} article a des métadonnées estimées à partir du PDF.",
    "{n} artigo marcado como revisto.": "{n} article marqué comme vérifié.",
    "{n} artigo passou para «{group}».": "{n} article déplacé vers « {group} ».",
    "{n} artigo voltou ao grupo automático.": "{n} article est revenu à son groupe automatique.",
    "{n} artigos ficaram com metadados estimados a partir dos PDFs.":
        "{n} articles ont des métadonnées estimées à partir des PDF.",
    "{n} artigos marcados como revistos.": "{n} articles marqués comme vérifiés.",
    "{n} artigos passaram para «{group}».": "{n} articles déplacés vers « {group} ».",
    "{n} artigos voltaram ao grupo automático.": "{n} articles sont revenus à leur groupe automatique.",
    "⇄ mudado de grupo à mão": "⇄ changé de groupe à la main",
    "ⓘ  Ajuda": "ⓘ  Aide",
    "Metadados estimados a partir do PDF e confirmados por si.":
        "Métadonnées estimées à partir du PDF et confirmées par vous.",
    "estimado · rever": "estimé · à vérifier",
    "Página anterior": "Page précédente",
    "Página seguinte": "Page suivante",
    "Reduzir": "Zoom arrière",
    "Ampliar": "Zoom avant",
    "⧉ repetido": "⧉ doublon",
    "↪ o tema principal é outro": "↪ le thème principal est un autre",
    "✎ com nota": "✎ avec note",
    "🏷 etiquetas": "🏷 étiquettes",
    "Continuar com «{folder}»": "Continuer avec « {folder} »",
    "A pasta {folder} não está acessível.": "Le dossier {folder} n’est pas accessible.",
    "Aplicar as opções mudadas (F5)": "Appliquer les options modifiées (F5)",
    "Ler e agrupar de novo os PDFs da pasta (F5)": "Relire et regrouper les PDF du dossier (F5)",
    "Opções por aplicar: clique em «Reanalisar».": "Options non appliquées : cliquez sur « Réanalyser ».",
    "Clique num grupo para o realçar (de novo para voltar a ver todos)":
        "Cliquez sur un groupe pour le mettre en évidence (à nouveau pour tout réafficher)",
    "Alterações por guardar: guardam-se sozinhas ao mudar de artigo.":
        "Modifications non enregistrées : elles s’enregistrent automatiquement au changement d’article.",
    "Correções guardadas.": "Corrections enregistrées.",
    "Correções guardadas: «{title}»": "Corrections enregistrées : « {title} »",
    "Exportar": "Exporter",
    "Exportar seleção…": "Exporter la sélection…",
    "Markdown (.md)…": "Markdown (.md)…",
    "Limpar filtro": "Effacer le filtre",
    "{shown} de {total}": "{shown} sur {total}",
    "Nenhum artigo deste grupo corresponde a «{text}».": "Aucun article de ce groupe ne correspond à « {text} ».",
    "Há {n} artigo noutro grupo.": "Il y a {n} article dans un autre groupe.",
    "Há {n} artigos noutros grupos.": "Il y a {n} articles dans d’autres groupes.",
    "Também não há nos outros grupos. Para procurar no interior dos artigos, escolha «Pesquisar no texto».":
        "Aucun dans les autres groupes non plus. Pour chercher à l’intérieur des articles, choisissez « "
        "Rechercher dans le texte ».",
    "Progresso da análise": "Progression de l’analyse",
    "A cancelar: a acabar o artigo em curso…": "Annulation : fin de l’article en cours…",
    "Análise cancelada.": "Analyse annulée.",
    "Análise cancelada. A lista de artigos mantém-se.": "Analyse annulée. La liste d’articles est conservée.",
    "Artigos por período": "Articles par période",
    "Não foi possível mostrar esta página:\n{error}": "Impossible d’afficher cette page :\n{error}",
    "«{name}» já existe. Substituir?": "« {name} » existe déjà. Le remplacer ?",
    "A pasta {folder} não está acessível. A lista de artigos mantém-se.":
        "Le dossier {folder} n’est pas accessible. La liste d’articles est conservée.",
    "📂  Abrir pasta…": "📂  Ouvrir un dossier…",
    "⟳  Reanalisar": "⟳  Réanalyser",
    "Renomear grupo": "Renommer le groupe",
    "Online (CrossRef)": "En ligne (CrossRef)",
    "Procura título, autores, revista e ano no CrossRef, pelo DOI do artigo.\nSe não houver DOI, ou se o "
    "CrossRef não o conhecer, envia o título e o\nprimeiro autor. O PDF nunca é enviado. Desative para "
    "trabalhar sem internet.":
        "Recherche le titre, les auteurs, la revue et l’année dans CrossRef, à partir du DOI de l’article.\n"
        "Sans DOI, ou si CrossRef ne le connaît pas, le titre et le premier\nauteur sont envoyés. Le PDF n’est "
        "jamais envoyé. Désactivez pour travailler hors ligne.",
    "Reconhece o texto de PDFs digitalizados (sem texto selecionável).\nFunciona sem internet. Demora alguns "
    "segundos por página na\nprimeira análise; depois o resultado fica guardado.":
        "Reconnaît le texte des PDF numérisés (sans texte sélectionnable).\nFonctionne hors ligne. Prend "
        "quelques secondes par page lors de la\npremière analyse ; le résultat est ensuite conservé.",
    "OCR indisponível: faltam os ficheiros de idioma (tessdata).":
        "OCR indisponible : les fichiers de langue (tessdata) sont absents.",
    "Idioma dos PDFs digitalizados": "Langue des PDF numérisés",
    "Número de grupos temáticos. «Auto» escolhe o mais coerente.":
        "Nombre de groupes thématiques. « Auto » choisit le plus cohérent.",
    "Clássico: compara as palavras dos artigos (título, palavras-chave e resumo pesam mais).\nRápido; escolhe "
    "automaticamente entre KMeans e agrupamento hierárquico.":
        "Classique : compare les mots des articles (le titre, les mots-clés et le résumé comptent davantage).\n"
        "Rapide ; choisit automatiquement entre KMeans et le regroupement hiérarchique.",
    "Tópicos (NMF): descobre tópicos pelas palavras que aparecem juntas.\nUm artigo pode pertencer a vários "
    "tópicos (marcado com ↪ nos outros).":
        "Sujets (NMF) : découvre les sujets grâce aux mots qui apparaissent ensemble.\nUn article peut "
        "appartenir à plusieurs sujets (signalé par ↪ dans les autres).",
    "Semântico: compara o significado dos textos com um modelo de linguagem\nmultilingue (funciona sem "
    "internet). Agrupa bem artigos sobre o mesmo\nassunto mesmo com vocabulário ou línguas diferentes. Mais "
    "lento.":
        "Sémantique : compare le sens des textes avec un modèle de langue\nmultilingue (fonctionne hors "
        "ligne). Regroupe bien les articles sur un même\nsujet, même avec un vocabulaire ou des langues "
        "différents. Plus lent.",
    "\n\nIndisponível: {reason}": "\n\nIndisponible : {reason}",
    "Método de agrupamento por tema (passe o rato sobre cada opção)":
        "Méthode de regroupement par thème (passez la souris sur chaque option)",
    "Agrupamento: ": "Regroupement : ",
    "   Grupos: ": "   Groupes : ",
    "Auto": "Auto",
    "Filtrar metadados": "Filtrer les métadonnées",
    "Pesquisar no texto": "Rechercher dans le texte",
    "Filtrar metadados: título, autores, revista, palavras-chave.\nPesquisar no texto: procura em todas as "
    "páginas dos artigos\n(use \"aspas\" para expressões exatas).":
        "Filtrer les métadonnées : titre, auteurs, revue, mots-clés.\nRechercher dans le texte : parcourt "
        "toutes les pages des articles\n(utilisez des \"guillemets\" pour les expressions exactes).",
    "Palavras ou \"expressão exata\"… (Enter)": "Mots ou \"expression exacte\"… (Entrée)",
    "Filtrar por título, autor, palavra-chave…": "Filtrer par titre, auteur, mot-clé…",
    "Idioma da aplicação": "Langue de l’application",
    "O idioma muda quando a aplicação for reiniciada. Reiniciar agora?":
        "La langue changera au redémarrage de l’application. Redémarrer maintenant ?",
    "Clássico (palavras-chave)": "Classique (mots-clés)",
    "Tópicos (NMF)": "Sujets (NMF)",
    "Semântico (significado)": "Sémantique (sens)",
    "Grupo {n}": "Groupe {n}",
    "Termos característicos: {terms}": "Termes caractéristiques : {terms}",
    "Abrir em janela própria": "Ouvrir dans sa propre fenêtre",
    "Exportar grupo (RIS)": "Exporter le groupe (RIS)",
    "Renomear…": "Renommer…",
    "Dar um nome próprio a este grupo (fica guardado). Atalho: F2":
        "Donner un nom personnalisé à ce groupe (il est conservé). Raccourci : F2",
    "Selecione um ou mais artigos na tabela (Ctrl+clique para vários).":
        "Sélectionnez un ou plusieurs articles dans le tableau (Ctrl+clic pour plusieurs).",
    "Duplo clique para renomear o grupo": "Double-cliquez pour renommer le groupe",
    "{n} artigo": "{n} article",
    "{n} artigos": "{n} articles",
    "\n(nome automático: {auto})": "\n(nom automatique : {auto})",
    "\n\nDuplo clique para renomear": "\n\nDouble-cliquez pour renommer",
    "Nome do grupo (deixe vazio para repor o automático):\n«{name}»":
        "Nom du groupe (laissez vide pour rétablir le nom automatique) :\n« {name} »",
    "Não foi possível guardar o nome do grupo em disco.": "Impossible d’enregistrer le nom du groupe sur le disque.",
    "<h2>Organize os seus artigos por tema</h2><p>Escolha uma pasta com PDFs. O programa lê cada artigo, "
    "identifica as palavras-chave e agrupa-os em temas.<br>Pode depois pré-visualizar cada PDF, rever os "
    "metadados e exportar ficheiros RIS para o EndNote.</p>":
        "<h2>Organisez vos articles par thème</h2><p>Choisissez un dossier de PDF. Le programme lit chaque "
        "article, en identifie les mots-clés et regroupe les articles par thème.<br>Vous pouvez ensuite "
        "prévisualiser chaque PDF, vérifier les métadonnées et exporter des fichiers RIS pour EndNote.</p>",
    "📂  Escolher pasta de PDFs…": "📂  Choisir un dossier de PDF…",
    "Início": "Accueil",
    "Escolher pasta com artigos em PDF": "Choisir un dossier d’articles en PDF",
    "A analisar {folder} …": "Analyse de {folder} …",
    "A análise falhou:\n{message}": "L’analyse a échoué :\n{message}",
    "Não foram encontrados PDFs nesta pasta.": "Aucun PDF n’a été trouvé dans ce dossier.",
    "{n} artigos em {k} grupos · {ok} com metadados do CrossRef":
        "{n} articles dans {k} groupes · {ok} avec métadonnées CrossRef",
    " · {n} lido por OCR": " · {n} lu par OCR",
    " · {n} lidos por OCR": " · {n} lus par OCR",
    " · {n} com correções guardadas": " · {n} avec corrections enregistrées",
    " · {n} grupo com nome próprio": " · {n} groupe avec nom personnalisé",
    " · {n} grupos com nome próprio": " · {n} groupes avec nom personnalisé",
    " · {n} sem texto legível": " · {n} sans texte lisible",
    "🔍  Pesquisa": "🔍  Recherche",
    "🔍  Pesquisa ({n})": "🔍  Recherche ({n})",
    "A ler {name}": "Lecture de {name}",
    "OCR ({i}/{n}): {name}": "OCR ({i}/{n}) : {name}",
    "OCR concluído": "OCR terminé",
    "A obter metadados no CrossRef": "Récupération des métadonnées dans CrossRef",
    "A agrupar por tema": "Regroupement par thème",
    "A carregar o modelo semântico": "Chargement du modèle sémantique",
    "A calcular o significado de cada artigo": "Calcul du sens de chaque article",
    "Pasta para os ficheiros RIS (um por grupo)": "Dossier pour les fichiers RIS (un par groupe)",
    "{n} ficheiro(s) RIS com o mesmo nome já existem nesta pasta e serão substituídos:\n{files}\n\nContinuar?":
        "{n} fichier(s) RIS du même nom existent déjà dans ce dossier et seront remplacés :\n{files}\n\n"
        "Continuer ?",
    "Não foi possível escrever os ficheiros:\n{error}": "Impossible d’écrire les fichiers :\n{error}",
    "{n} ficheiros RIS criados em:\n{folder}\n\n{lines}\n\nCada referência leva o nome do grupo no campo "
    "«Label» do EndNote. Pode importar cada ficheiro para um grupo do EndNote (File › Import › File…, com "
    "«Reference Manager (RIS)»).":
        "{n} fichiers RIS créés dans :\n{folder}\n\n{lines}\n\nChaque référence porte le nom du groupe dans le "
        "champ « Label » d’EndNote. Vous pouvez importer chaque fichier dans un groupe EndNote (File › Import "
        "› File…, avec « Reference Manager (RIS) »).",
    "artigos": "articles",
    "selecao": "selection",
    "Exportar RIS": "Exporter en RIS",
    "{n} referências exportadas para:\n{target}": "{n} références exportées vers :\n{target}",
    "\n\n{n} têm metadados estimados a partir do PDF (sem DOI/CrossRef). Convém revê-las no EndNote, ou usar "
    "antes «Exportar › Completar referências no CrossRef».":
        "\n\n{n} ont des métadonnées estimées à partir du PDF (sans DOI/CrossRef). Il est conseillé de les "
        "vérifier dans EndNote, ou d’utiliser d’abord « Exporter › Compléter les références via CrossRef ».",
    "\n\nNo EndNote: Ficheiro › Importar › Ficheiro, com a opção «Reference Manager (RIS)» e codificação UTF-8.":
        "\n\nDans EndNote : File › Import › File, avec l’option « Reference Manager (RIS) » et l’encodage "
        "UTF-8.",
    "Título": "Titre",
    "Autores": "Auteurs",
    "Ano": "Année",
    "Revista": "Revue",
    "Metadados": "Métadonnées",
    "erro": "erreur",
    "sem texto": "sans texte",
    "manual ✎": "manuel ✎",
    "Também pertence a este tópico (não é o tema principal do artigo).":
        "Appartient aussi à ce sujet (ce n’est pas le thème principal de l’article).",
    "Termos: {terms}": "Termes : {terms}",
    "Selecione um artigo para ver a pré-visualização.": "Sélectionnez un article pour voir l’aperçu.",
    "Pré-visualização": "Aperçu",
    "Abrir PDF": "Ouvrir le PDF",
    "Um autor por linha: Apelido, Nome": "Un auteur par ligne : Nom, Prénom",
    "separadas por ;": "séparés par ;",
    "Palavras-chave": "Mots-clés",
    "Resumo": "Résumé",
    "Termos": "Termes",
    "Vol.": "Vol.",
    "N.º": "N°",
    "Págs.": "Pages",
    "Guardar correções": "Enregistrer les corrections",
    "As correções ficam guardadas neste computador e são\nreaplicadas sempre que o PDF voltar a ser "
    "analisado.\nTambém se guardam sozinhas ao mudar de artigo.":
        "Les corrections sont conservées sur cet ordinateur et\nréappliquées chaque fois que le PDF est "
        "analysé à nouveau.\nElles s’enregistrent aussi automatiquement au changement d’article.",
    "Repor": "Rétablir",
    "Desfaz as alterações por guardar. Se não houver nenhuma, repõe os\nmetadados automáticos (do "
    "PDF/CrossRef) e apaga as correções\nmanuais deste artigo.":
        "Annule les modifications non enregistrées. S’il n’y en a pas, rétablit les\nmétadonnées automatiques "
        "(du PDF/CrossRef) et supprime les corrections\nmanuelles de cet article.",
    "Exportar RIS…": "Exporter en RIS…",
    "Exportar a referência deste artigo para um ficheiro RIS":
        "Exporter la référence de cet article dans un fichier RIS",
    "Metadados / RIS": "Métadonnées / RIS",
    "Página {page} de {total}": "Page {page} sur {total}",
    "Metadados confirmados no CrossRef.": "Métadonnées confirmées dans CrossRef.",
    "Metadados corrigidos manualmente (guardados neste computador).":
        "Métadonnées corrigées manuellement (conservées sur cet ordinateur).",
    "Metadados estimados a partir do PDF: convém rever antes de exportar.":
        "Métadonnées estimées à partir du PDF : à vérifier avant d’exporter.",
    " Texto obtido por OCR (PDF digitalizado): confirme título e autores.":
        " Texte obtenu par OCR (PDF numérisé) : vérifiez le titre et les auteurs.",
    " O PDF parece digitalizado (sem texto): ative o OCR e reanalise.":
        " Le PDF semble numérisé (sans texte) : activez l’OCR et réanalysez.",
    "As alterações foram aplicadas, mas não foi possível guardá-las em disco:\n{file}":
        "Les modifications ont été appliquées, mais n’ont pas pu être enregistrées sur le disque :\n{file}",
    "Apagar as correções manuais deste artigo e repor os metadados automáticos?":
        "Supprimer les corrections manuelles de cet article et rétablir les métadonnées automatiques ?",
    "Artigo / página": "Article / page",
    "Grupo": "Groupe",
    "Ocorrências": "Occurrences",
    "Pesquisa no texto dos artigos": "Recherche dans le texte des articles",
    "Escreva palavras na caixa de pesquisa e carregue em Enter. Maiúsculas e acentos são ignorados e cada "
    "palavra encontra também as que começam por ela (clima → climáticas). Use \"aspas\" para uma expressão "
    "exata, OU para alternativas (seca OU cheia) e -palavra para excluir. Também procura nas suas notas.":
        "Saisissez des mots dans la zone de recherche et appuyez sur Entrée. La casse et les accents sont "
        "ignorés et chaque mot trouve aussi ceux qui commencent par lui (climat → climatiques). Utilisez des "
        "\"guillemets\" pour une expression exacte, OU pour des alternatives (sécheresse OU crue) et -mot pour "
        "exclure. Vos notes sont aussi parcourues.",
    "{n} artigo com «{query}»": "{n} article avec « {query} »",
    "{n} artigos com «{query}»": "{n} articles avec « {query} »",
    "Clique numa página para a abrir na pré-visualização, com os termos destacados.":
        "Cliquez sur une page pour l’ouvrir dans l’aperçu, avec les termes surlignés.",
    "Nenhum artigo contém todos os termos. Experimente menos palavras.":
        "Aucun article ne contient tous les termes. Essayez avec moins de mots.",
    "p. {page}:  {snippet}": "p. {page} :  {snippet}",
    "Português + Inglês": "Portugais + anglais",
    "Inglês": "Anglais",
    "Espanhol + Inglês": "Espagnol + anglais",
    "Francês + Inglês": "Français + anglais",
    "Alemão + Inglês": "Allemand + anglais",
    "Chinês + Inglês": "Chinois + anglais",
    "Árabe + Inglês": "Arabe + anglais",
    "PDF protegido por palavra-passe": "PDF protégé par mot de passe",
    "Não foi possível ler o PDF: {error}": "Impossible de lire le PDF : {error}",
    "Faltam as bibliotecas onnxruntime/tokenizers.": "Les bibliothèques onnxruntime/tokenizers sont absentes.",
    "O modelo semântico não está instalado (reinstale e escolha o componente «Agrupamento semântico»).":
        "Le modèle sémantique n’est pas installé (réinstallez et choisissez le composant « Regroupement "
        "sémantique »).",
    "Modelo semântico não encontrado.": "Modèle sémantique introuvable.",
    "Sobre — {app}": "À propos — {app}",
    "Sobre": "À propos",
    "IA no desenvolvimento": "L’IA dans le développement",
    "As estatísticas de desenvolvimento não estão incluídas nesta cópia da aplicação (são geradas a partir do "
    "histórico git quando o instalador é criado).":
        "Les statistiques de développement ne sont pas incluses dans cette copie de l’application (elles sont "
        "générées à partir de l’historique git lors de la création de l’installateur).",
    "commits feitos com IA": "commits réalisés avec l’IA",
    "{p}% do total": "{p} % du total",
    "versões criadas": "versions créées",
    "sessões de trabalho com a IA": "sessions de travail avec l’IA",
    "em {n} dia": "sur {n} jour",
    "em {n} dias": "sur {n} jours",
    "linhas escritas pela IA": "lignes écrites par l’IA",
    "−{n} removidas": "−{n} supprimées",
    "Modelo(s) de IA": "Modèle(s) d’IA",
    "Ferramenta": "Outil",
    "Primeiro e último contributo": "Première et dernière contribution",
    "Commits sem IA": "Commits sans IA",
    "Pull requests": "Pull requests",
    "{total} no total, {ai} abertos pela IA, {merged} integrados":
        "{total} au total, {ai} ouvertes par l’IA, {merged} intégrées",
    "Código atual": "Code actuel",
    "{lines} linhas de Python em {files} ficheiros; {tests} testes automáticos":
        "{lines} lignes de Python dans {files} fichiers ; {tests} tests automatiques",
    "Em resumo": "En résumé",
    "Versões": "Versions",
    "Versão": "Version",
    "Data": "Date",
    "O que mudou": "Ce qui a changé",
    "Commits": "Commits",
    "Descrição": "Description",
    "Modelo": "Modèle",
    "Linhas": "Lignes",
    "sem IA": "sans IA",
    "Como se mede": "Méthode de mesure",
    "Os números vêm do histórico git do projeto, lido quando o instalador é criado; a aplicação não usa a "
    "internet para os mostrar. Um commit conta como feito com IA quando tem a linha «Co-Authored-By» de um "
    "modelo Claude, que o Claude Code acrescenta a cada commit seu; as sessões contam-se pelas linhas "
    "«Claude-Session». Contam-se todos os ficheiros do repositório da aplicação. Estatísticas geradas em "
    "{date}.":
        "Les chiffres proviennent de l’historique git du projet, lu lors de la création de l’installateur ; "
        "l’application n’utilise pas internet pour les afficher. Un commit est compté comme réalisé avec l’IA "
        "lorsqu’il contient la ligne « Co-Authored-By » d’un modèle Claude, que Claude Code ajoute à chacun de "
        "ses commits ; les sessions sont comptées à partir des lignes « Claude-Session ». Tous les fichiers du "
        "dépôt de l’application sont pris en compte. Statistiques générées le {date}.",
    "O que não está disponível": "Ce qui n’est pas disponible",
    "Tokens consumidos, custo, duração das conversas e número de mensagens trocadas com a IA não ficam "
    "registados no repositório, por isso não são mostrados aqui em vez de serem estimados. Esses dados podem "
    "ser consultados na conta Claude de quem desenvolveu o projeto.":
        "Les tokens consommés, le coût, la durée des conversations et le nombre de messages échangés avec l’IA "
        "ne sont pas enregistrés dans le dépôt ; ils ne sont donc pas affichés ici plutôt que d’être estimés. "
        "Ces données peuvent être consultées dans le compte Claude de la personne qui a développé le projet.",
    "Versão {v}": "Version {v}",
    "Organiza coleções de artigos científicos em PDF por tema, permite rever os metadados e exporta "
    "referências RIS para o EndNote, Zotero ou Mendeley.":
        "Organise des collections d’articles scientifiques en PDF par thème, permet de vérifier les "
        "métadonnées et exporte des références RIS pour EndNote, Zotero ou Mendeley.",
    "Desenvolvida com a ajuda de IA (Claude Code, da Anthropic): veja o separador ao lado.":
        "Développée avec l’aide de l’IA (Claude Code, d’Anthropic) : voir l’onglet suivant.",
    "Licença": "Licence",
    "Software livre, distribuído com a licença {licence}. Pode usá-lo, estudá-lo, alterá-lo e "
    "partilhá-lo nos termos dessa licença. É fornecido sem qualquer garantia.":
        "Logiciel libre, distribué sous la licence {licence}. Vous pouvez l’utiliser, l’étudier, le "
        "modifier et le partager selon les termes de cette licence. Il est fourni sans aucune garantie.",
    "Código-fonte:": "Code source :",
    "Componentes de terceiros": "Composants tiers",
    "(com Tesseract OCR)": "(avec Tesseract OCR)",
    "(idiomas do OCR)": "(langues de l’OCR)",
    "(modelo semântico)": "(modèle sémantique)",
    "metadados bibliográficos (online)": "métadonnées bibliographiques (en ligne)",
    "RIS: tudo num só ficheiro…": "RIS : tout dans un seul fichier…",
    "RIS: um ficheiro por grupo…": "RIS : un fichier par groupe…",
    "Markdown (.md): todos os artigos, uma pasta por grupo…":
        "Markdown (.md) : tous les articles, un dossier par groupe…",
    "⇩  Exportar": "⇩  Exporter",
    "Converter para Markdown os artigos selecionados (ou o grupo todo, se não houver seleção)":
        "Convertir en Markdown les articles sélectionnés (ou tout le groupe si rien n’est sélectionné)",
    "⇩ .md": "⇩ .md",
    "Converter este artigo para Markdown (.md)": "Convertir cet article en Markdown (.md)",
    "Cancelar": "Annuler",
    "Pasta para os ficheiros Markdown": "Dossier pour les fichiers Markdown",
    "A converter para Markdown…": "Conversion en Markdown…",
    "{n} ficheiro(s) Markdown criados em:\n{folder}\n\nCada ficheiro tem os metadados (com as suas correções) "
    "num cabeçalho YAML, o resumo e o texto integral do artigo.":
        "{n} fichier(s) Markdown créés dans :\n{folder}\n\nChaque fichier contient les métadonnées (avec vos "
        "corrections) dans un en-tête YAML, le résumé et le texte intégral de l’article.",
    "Abrir pasta": "Ouvrir le dossier",
    "Texto integral": "Texte intégral",
    "Texto obtido por OCR das primeiras {n} páginas (PDF digitalizado).":
        "Texte obtenu par OCR des {n} premières pages (PDF numérisé).",
    "Sem texto extraível (PDF digitalizado sem OCR ou ilegível).":
        "Aucun texte extractible (PDF numérisé sans OCR ou illisible).",
    "ficheiro idêntico": "fichier identique",
    "mesmo DOI": "même DOI",
    "título quase igual": "titre presque identique",
    "Artigo / ficheiro": "Article / fichier",
    "Artigos duplicados": "Articles en double",
    "Artigos repetidos: {groups}, em {files} ficheiros. Nada é apagado: decida quais quer manter e remova os "
    "outros no Explorador do Windows.":
        "Articles en double : {groups}, dans {files} fichiers. Rien n’est supprimé : décidez lesquels garder "
        "et supprimez les autres dans l’Explorateur Windows.",
    "Mostrar na pasta": "Afficher dans le dossier",
    "Pasta": "Dossier",
    "Tamanho": "Taille",
    "Ver na aplicação": "Voir dans l’application",
    "manual": "manuel",
    " · {n} artigo repetido": " · {n} article en double",
    " · {n} artigos repetidos": " · {n} articles en double",
    " · {n} com nota": " · {n} avec note",
    " · {n} com notas": " · {n} avec notes",
    "Artigos repetidos na pasta: o mesmo ficheiro, o mesmo DOI ou o mesmo título":
        "Articles en double dans le dossier : même fichier, même DOI ou même titre",
    "Procurar atualizações automaticamente": "Rechercher les mises à jour automatiquement",
    "Procurar atualizações…": "Rechercher des mises à jour…",
    "Sobre o {app}…": "À propos d’{app}…",
    "⧉  Duplicados": "⧉  Doublons",
    "⧉  Duplicados ({n})": "⧉  Doublons ({n})",
    "Notas pessoais": "Notes personnelles",
    "Duplicado ({reason}) de: {files}": "Doublon ({reason}) de : {files}",
    "Nota: {note}": "Note : {note}",
    "A escrever…": "Saisie en cours…",
    "Escreva aqui as suas notas sobre este artigo: ideias, citações, onde o vai usar…\nSão guardadas "
    "automaticamente neste computador, entram na exportação RIS (campo Notes) e no .md.":
        "Écrivez ici vos notes sur cet article : idées, citations, où vous allez l’utiliser…\nElles sont "
        "enregistrées automatiquement sur cet ordinateur et incluses dans l’export RIS (champ Notes) et dans "
        "le .md.",
    "Nota guardada.": "Note enregistrée.",
    "Notas": "Notes",
    "Não foi possível guardar a nota em disco.": "Impossible d’enregistrer la note sur le disque.",
    "<b>Está disponível a versão {new}</b> (tem a {old}).":
        "<b>La version {new} est disponible</b> (vous avez la {old}).",
    "A descarregar a versão {v}…": "Téléchargement de la version {v}…",
    "A procurar atualizações…": "Recherche de mises à jour…",
    "Abrir página de transferência": "Ouvrir la page de téléchargement",
    "Está a usar a versão mais recente ({v}).": "Vous utilisez la version la plus récente ({v}).",
    "Ignorar esta versão": "Ignorer cette version",
    "Instalar agora": "Installer maintenant",
    "Mais tarde": "Plus tard",
    "Novidades:": "Nouveautés :",
    "Não foi possível descarregar a atualização:\n{error}": "Impossible de télécharger la mise à jour :\n{error}",
    "Não foi possível iniciar o instalador:\n{file}": "Impossible de lancer l’installateur :\n{file}",
    "Não foi possível procurar atualizações:\n{error}": "Impossible de rechercher des mises à jour :\n{error}",
    "⬆  Nova versão {v}": "⬆  Nouvelle version {v}",
    "🕸  Grafos": "🕸  Graphes",
    "Redes de coautoria e de palavras-chave: clique num nó para ver os artigos":
        "Réseaux de coautorat et de mots-clés : cliquez sur un nœud pour voir les articles",
    "Grafos — {app}": "Graphes — {app}",
    "Grafo:": "Graphe :",
    "Coautoria (autores)": "Coautorat (auteurs)",
    "Coautoria: autores ligados quando assinam o mesmo artigo.\nPalavras-chave: termos ligados quando aparecem "
    "no mesmo artigo.":
        "Coautorat : auteurs reliés lorsqu’ils signent le même article.\nMots-clés : termes reliés lorsqu’ils "
        "apparaissent dans le même article.",
    "  Ligações mín.:": "  Liens min. :",
    "  Máx. nós:": "  Nœuds max. :",
    "Mostrar só ligações com pelo menos este número de artigos em comum":
        "N’afficher que les liens ayant au moins ce nombre d’articles en commun",
    "Número máximo de nós (ficam os que têm mais artigos)":
        "Nombre maximal de nœuds (ceux qui ont le plus d’articles sont gardés)",
    "Esconder nós sem ligações": "Masquer les nœuds sans lien",
    "Completar com termos característicos": "Compléter avec les termes caractéristiques",
    "Os artigos sem palavras-chave usam os termos que o agrupamento temático encontrou (nós com padrão).":
        "Les articles sans mots-clés utilisent les termes trouvés par le regroupement thématique (nœuds à "
        "motif).",
    "Procurar nó…": "Chercher un nœud…",
    "Ajustar": "Ajuster",
    "Ver o grafo inteiro (a roda do rato aproxima, arrastar desloca)":
        "Voir le graphe entier (la molette zoome, glisser déplace)",
    "Imagem (PNG)…": "Image (PNG)…",
    "GraphML (Gephi)…": "GraphML (Gephi)…",
    "Exportar para o Gephi, Cytoscape ou yEd": "Exporter vers Gephi, Cytoscape ou yEd",
    "Exportar GraphML": "Exporter en GraphML",
    "Guardar imagem": "Enregistrer l’image",
    "Não foi possível guardar a imagem.": "Impossible d’enregistrer l’image.",
    "coautoria": "coautorat",
    "palavras-chave": "mots-clés",
    "autores": "auteurs",
    "Clique num nó para ver os artigos.": "Cliquez sur un nœud pour voir les articles.",
    "Clique para abrir o artigo na janela principal": "Cliquez pour ouvrir l’article dans la fenêtre principale",
    "Artigos:": "Articles :",
    "Coautores:": "Coauteurs :",
    "Aparece com:": "Apparaît avec :",
    "Escondido pelos filtros atuais": "Masqué par les filtres actuels",
    "Também escrito: {names}": "Aussi écrit : {names}",
    "(termo característico: os artigos não indicam palavras-chave)":
        "(terme caractéristique : les articles n’indiquent pas de mots-clés)",
    "{a} — {b}: {n} artigo(s) em comum": "{a} — {b} : {n} article(s) en commun",
    "{shown} de {total} {what} · {links} ligações · {covered} de {n} artigos com {what}":
        "{shown} {what} sur {total} · {links} liens · {covered} articles sur {n} avec {what}",
    ". Os autores vêm do CrossRef (com DOI e modo online) ou dos metadados do PDF; pode acrescentá-los no "
    "separador «Metadados / RIS» da pré-visualização.":
        ". Les auteurs proviennent de CrossRef (avec DOI et mode en ligne) ou des métadonnées du PDF ; vous "
        "pouvez les ajouter dans l’onglet « Métadonnées / RIS » de l’aperçu.",
    "{n} comunidade ligada": "{n} communauté reliée",
    "{n} comunidades ligadas": "{n} communautés reliées",
    "Cor = grupo temático mais comum: ": "Couleur = groupe thématique le plus fréquent : ",
    "outros grupos": "autres groupes",
    "Nenhum nó corresponde a «{text}».": "Aucun nœud ne correspond à « {text} ».",
    "A completar referências no CrossRef": "Complément des références via CrossRef",
    "Alguns pedidos falharam por falta de ligação à internet: tente de novo mais tarde.":
        "Certaines requêtes ont échoué faute de connexion internet : réessayez plus tard.",
    "Nenhuma referência precisava de dados novos do CrossRef.":
        "Aucune référence n’avait besoin de nouvelles données de CrossRef.",
    "{n} artigo não foi encontrado (sem DOI ou título reconhecido).":
        "{n} article n’a pas été trouvé (sans DOI ni titre reconnu).",
    "{n} artigos não foram encontrados (sem DOI ou título reconhecido).":
        "{n} articles n’ont pas été trouvés (sans DOI ni titre reconnu).",
    "{n} referência completada no CrossRef ({f} campos preenchidos).":
        "{n} référence complétée via CrossRef ({f} champs remplis).",
    "{n} referências completadas no CrossRef ({f} campos preenchidos).":
        "{n} références complétées via CrossRef ({f} champs remplis).",
    "A consultar o CrossRef…": "Interrogation de CrossRef…",
    "Completar pelo DOI": "Compléter par le DOI",
    "Do CrossRef: {fields}. Se não quiser estes dados, clique em «Repor».":
        "De CrossRef : {fields}. Si vous ne voulez pas de ces données, cliquez sur « Rétablir ».",
    "Escreva um DOI válido (ex.: 10.1038/nature14539).": "Saisissez un DOI valide (ex. : 10.1038/nature14539).",
    "O CrossRef não conhece este DOI. Confirme-o no PDF.": "CrossRef ne connaît pas ce DOI. Vérifiez-le dans le PDF.",
    "O CrossRef não tem dados novos para este artigo.": "CrossRef n’a pas de nouvelles données pour cet article.",
    "Procura este DOI no CrossRef e preenche os campos em falta\n(revista, volume, número, páginas, editora, "
    "ISSN/ISBN…).\nNos metadados estimados a partir do PDF, substitui-os pelos do CrossRef.":
        "Recherche ce DOI dans CrossRef et remplit les champs manquants\n(revue, volume, numéro, pages, "
        "éditeur, ISSN/ISBN…).\nLes métadonnées estimées à partir du PDF sont remplacées par celles de "
        "CrossRef.",
    "Sem ligação ao CrossRef: verifique a internet e tente de novo.":
        "Pas de connexion à CrossRef : vérifiez internet et réessayez.",
    "ano": "année",
    "data": "date",
    "editora": "éditeur",
    "editores": "directeurs de publication",
    "idioma": "langue",
    "número": "numéro",
    "páginas": "pages",
    "resumo": "résumé",
    "revista": "revue",
    "título": "titre",
    "volume": "volume",
    "pesquisa": "recherche",
    " ou ": " ou ",
    " · sem: {terms}": " · sans : {terms}",
    "Exportar para um ficheiro RIS os artigos encontrados": "Exporter les articles trouvés dans un fichier RIS",
    "Exportar resultados (RIS)…": "Exporter les résultats (RIS)…",
    "Nota:  {snippet}": "Note :  {snippet}",
    "Procura: {terms}": "Recherche : {terms}",
    "outra versão (ex.: preprint e publicado)": "autre version (ex. : preprint et version publiée)",
    "Artigos repetidos: {groups}, em {files} ficheiros. A cópia marcada com ✓ é a que convém manter (tem "
    "correções ou notas, metadados do CrossRef, mais páginas). As cópias a mais já não entram nas exportações "
    "RIS e podem ser postas de parte na subpasta «{folder}»: nada é apagado.":
        "Articles en double : {groups}, dans {files} fichiers. La copie marquée ✓ est celle qu’il convient de "
        "garder (elle a des corrections ou des notes, des métadonnées CrossRef, plus de pages). Les copies en "
        "trop ne sont plus incluses dans les exports RIS et peuvent être mises de côté dans le sous-dossier « "
        "{folder} » : rien n’est supprimé.",
    "Manter": "Garder",
    "Mover este PDF para a subpasta «{folder}» (não é apagado)":
        "Déplacer ce PDF vers le sous-dossier « {folder} » (il n’est pas supprimé)",
    "Mover para «{folder}» todas as cópias não marcadas com ✓.\nAs «outras versões» ficam onde estão.":
        "Déplacer vers « {folder} » toutes les copies non marquées ✓.\nLes « autres versions » restent où "
        "elles sont.",
    "Mover {n} cópia a mais para a subpasta «{folder}»?\nA pasta é depois reanalisada.":
        "Déplacer {n} copie en trop vers le sous-dossier « {folder} » ?\nLe dossier sera ensuite réanalysé.",
    "Mover {n} cópias a mais para a subpasta «{folder}»?\nA pasta é depois reanalisada.":
        "Déplacer {n} copies en trop vers le sous-dossier « {folder} » ?\nLe dossier sera ensuite réanalysé.",
    "Mover «{name}» para a subpasta «{folder}»?\nA pasta é depois reanalisada.":
        "Déplacer « {name} » vers le sous-dossier « {folder} » ?\nLe dossier sera ensuite réanalysé.",
    "Não foi possível mover {n} ficheiros (estão abertos noutro programa?).":
        "Impossible de déplacer {n} fichiers (sont-ils ouverts dans un autre programme ?).",
    "Pôr de parte": "Mettre de côté",
    "Pôr de parte as cópias a mais ({n})…": "Mettre de côté les copies en trop ({n})…",
    "\n\n{n} cópia repetida não foi exportada (ver «Duplicados»).":
        "\n\n{n} copie en double n’a pas été exportée (voir « Doublons »).",
    "\n\n{n} cópias repetidas não foram exportadas (ver «Duplicados»).":
        "\n\n{n} copies en double n’ont pas été exportées (voir « Doublons »).",
    "{n} cópia posta de parte em «{folder}»": "{n} copie mise de côté dans « {folder} »",
    "{n} cópias postas de parte em «{folder}»": "{n} copies mises de côté dans « {folder} »",
    "\nJá usadas: {tags}": "\nDéjà utilisées : {tags}",
    "Clique numa etiqueta para ver só os artigos com ela (de novo para limpar)":
        "Cliquez sur une étiquette pour ne voir que les articles qui la portent (à nouveau pour effacer)",
    "Etiquetar": "Étiqueter",
    "Etiquetas": "Étiquettes",
    "Etiquetas a juntar a {n} artigo (separadas por vírgulas):":
        "Étiquettes à ajouter à {n} article (séparées par des virgules) :",
    "Etiquetas a juntar a {n} artigos (separadas por vírgulas):":
        "Étiquettes à ajouter à {n} articles (séparées par des virgules) :",
    "Etiquetas: {tags}": "Étiquettes : {tags}",
    "As etiquetas ficam guardadas neste computador, entram na exportação RIS\n(campo Keywords) e no .md, e "
    "servem para filtrar: escreva #etiqueta\nna caixa de filtro ou clique na etiqueta na lista à esquerda.":
        "Les étiquettes sont conservées sur cet ordinateur, incluses dans l’export RIS\n(champ Keywords) et "
        "dans le .md, et servent à filtrer : saisissez #étiquette\ndans la zone de filtre ou cliquez sur "
        "l’étiquette dans la liste de gauche.",
    "Etiquetas guardadas.": "Étiquettes enregistrées.",
    "Etiquetas separadas por vírgulas: método, capítulo 2, a ler…":
        "Étiquettes séparées par des virgules : méthode, chapitre 2, à lire…",
    "Já usadas (clique para juntar): {tags}": "Déjà utilisées (cliquez pour ajouter) : {tags}",
    "Notas pessoais e etiquetas deste artigo": "Notes personnelles et étiquettes de cet article",
    "Não foi possível guardar as etiquetas em disco.": "Impossible d’enregistrer les étiquettes sur le disque.",
    "Exportar grupo…": "Exporter le groupe…",
    "Exportar as referências do grupo em RIS, BibTeX ou CSL-JSON":
        "Exporter les références du groupe en RIS, BibTeX ou CSL-JSON",
    "Tudo num só ficheiro (RIS, BibTeX ou CSL-JSON)…": "Tout dans un seul fichier (RIS, BibTeX ou CSL-JSON)…",
    "RIS para o EndNote, BibTeX para LaTeX/JabRef, CSL-JSON para o Zotero,\no Mendeley e o Pandoc: escolha o "
    "tipo de ficheiro ao gravar.":
        "RIS pour EndNote, BibTeX pour LaTeX/JabRef, CSL-JSON pour Zotero,\nMendeley et Pandoc : choisissez le "
        "type de fichier à l’enregistrement.",
    "BibTeX: um ficheiro por grupo…": "BibTeX : un fichier par groupe…",
    "CSL-JSON: um ficheiro por grupo…": "CSL-JSON : un fichier par groupe…",
    "Pasta para os ficheiros {format} (um por grupo)": "Dossier pour les fichiers {format} (un par groupe)",
    "{n} ficheiro(s) {format} com o mesmo nome já existem nesta pasta e serão substituídos:\n{files}\n\n"
    "Continuar?":
        "{n} fichier(s) {format} du même nom existent déjà dans ce dossier et seront remplacés :\n{files}\n\n"
        "Continuer ?",
    "{n} ficheiros {format} criados em:\n{folder}\n\n{lines}":
        "{n} fichiers {format} créés dans :\n{folder}\n\n{lines}",
    "Em LaTeX: \\bibliography ou \\addbibresource (BibLaTeX). No Zotero: Ficheiro › Importar…; no JabRef: "
    "Ficheiro › Abrir. O grupo vai no campo «groups» e a nota pessoal em «annote».":
        "Dans LaTeX : \\bibliography ou \\addbibresource (BibLaTeX). Dans Zotero : Fichier › Importer… ; dans "
        "JabRef : Fichier › Ouvrir. Le groupe va dans le champ « groups » et la note personnelle dans « annote "
        "».",
    "No Zotero: Ficheiro › Importar…; no Pandoc/Quarto: --bibliography=ficheiro.json. As etiquetas vão em "
    "«keyword» e a nota pessoal em «note».":
        "Dans Zotero : Fichier › Importer… ; dans Pandoc/Quarto : --bibliography=fichier.json. Les étiquettes "
        "vont dans « keyword » et la note personnelle dans « note ».",
    "Cada referência leva o nome do grupo no campo «Label» do EndNote. Pode importar cada ficheiro para um "
    "grupo do EndNote (File › Import › File…, com «Reference Manager (RIS)»).":
        "Chaque référence porte le nom du groupe dans le champ « Label » d’EndNote. Vous pouvez importer "
        "chaque fichier dans un groupe EndNote (File › Import › File…, avec « Reference Manager (RIS) »).",
    "No EndNote: Ficheiro › Importar › Ficheiro, com a opção «Reference Manager (RIS)» e codificação UTF-8.":
        "Dans EndNote : File › Import › File, avec l’option « Reference Manager (RIS) » et l’encodage UTF-8.",
    "Exportar referências": "Exporter les références",
    "Não foi possível escrever o ficheiro:\n{error}": "Impossible d’écrire le fichier :\n{error}",
    "\n\n{n} têm metadados estimados a partir do PDF (sem DOI/CrossRef). Convém revê-las no gestor de "
    "referências, ou usar antes «Exportar › Completar referências no CrossRef».":
        "\n\n{n} ont des métadonnées estimées à partir du PDF (sans DOI/CrossRef). Il est conseillé de les "
        "vérifier dans le gestionnaire de références, ou d’utiliser d’abord « Exporter › Compléter les "
        "références via CrossRef ».",
    "Exportar resultados…": "Exporter les résultats…",
    "Exportar os artigos encontrados em RIS, BibTeX ou CSL-JSON":
        "Exporter les articles trouvés en RIS, BibTeX ou CSL-JSON",
    "Exportar referência…": "Exporter la référence…",
    "Exportar a referência deste artigo em RIS, BibTeX ou CSL-JSON":
        "Exporter la référence de cet article en RIS, BibTeX ou CSL-JSON",
    " {n} já não estava onde ficou.": " {n} n’était plus à son emplacement.",
    " {n} já não estavam onde ficaram.": " {n} n’étaient plus à leur emplacement.",
    " {n} não foi possível renomear (aberto noutro programa?).":
        " {n} n’a pas pu être renommé (ouvert dans un autre programme ?).",
    " {n} não foi possível renomear (abertos noutro programa?).":
        " {n} n’ont pas pu être renommés (ouverts dans un autre programme ?).",
    "A ler {n} PDF novo…": "Lecture de {n} nouveau PDF…",
    "A ler {n} PDFs novos…": "Lecture de {n} nouveaux PDF…",
    "Desfazer a última renomeação": "Annuler le dernier renommage",
    "Dá a cada PDF um nome a partir dos metadados, com um padrão à escolha,\ndepois de mostrar os nomes novos "
    "para confirmar.":
        "Donne à chaque PDF un nom tiré de ses métadonnées, selon un modèle au choix,\naprès avoir affiché les "
        "nouveaux noms pour confirmation.",
    "Os PDFs que forem copiados para a pasta são lidos e postos no grupo\nmais parecido, sem refazer a "
    "análise. Os que forem apagados saem da lista.":
        "Les PDF copiés dans le dossier sont lus et placés dans le groupe le plus\nproche, sans refaire "
        "l’analyse. Ceux qui sont supprimés quittent la liste.",
    "PDF novo: «{name}» foi para o grupo «{group}».":
        "Nouveau PDF : « {name} » a été placé dans le groupe « {group} ».",
    "Renomear PDFs (Autor_Ano_Título)…": "Renommer les PDF (Auteur_Année_Titre)…",
    "Renomear os PDFs e vigiar a pasta": "Renommer les PDF et surveiller le dossier",
    "Vigiar a pasta: pôr os PDFs novos no grupo certo":
        "Surveiller le dossier : placer les nouveaux PDF dans le bon groupe",
    "{n} PDF novo foi posto em: {groups}.": "{n} nouveau PDF a été placé dans : {groups}.",
    "{n} PDFs novos foram postos em: {groups}.": "{n} nouveaux PDF ont été placés dans : {groups}.",
    "{n} PDF renomeado.": "{n} PDF renommé.",
    "{n} PDFs renomeados.": "{n} PDF renommés.",
    "{n} PDF saiu da pasta e da lista.": "{n} PDF a quitté le dossier et la liste.",
    "{n} PDFs saíram da pasta e da lista.": "{n} PDF ont quitté le dossier et la liste.",
    "{n} PDF voltou ao nome anterior.": "{n} PDF a retrouvé son nom précédent.",
    "{n} PDFs voltaram ao nome anterior.": "{n} PDF ont retrouvé leur nom précédent.",
    "🗂  Pasta": "🗂  Dossier",
    " · {n} fica como está (sem título nem autor)": " · {n} reste tel quel (sans titre ni auteur)",
    " · {n} ficam como estão (sem título nem autor)": " · {n} restent tels quels (sans titre ni auteur)",
    " · {n} já tem este nome": " · {n} a déjà ce nom",
    " · {n} já têm este nome": " · {n} ont déjà ce nom",
    "(fica igual: faltam o título e o autor)": "(inchangé : il manque le titre et l’auteur)",
    "Campo desconhecido: {fields}": "Champ inconnu : {fields}",
    "Campos: {autor} apelido do 1.º autor · {autores} Silva, Silva_Costa ou Silva_et_al · {ano} · {titulo} "
    "primeiras 8 palavras, sem subtítulo · {titulo_completo} · {revista}. Os campos vazios desaparecem com o "
    "separador.":
        "Champs : {autor} nom du 1er auteur · {autores} Silva, Silva_Costa ou Silva_et_al · {ano} année · "
        "{titulo} 8 premiers mots du titre, sans sous-titre · {titulo_completo} titre complet · {revista} "
        "revue. Les champs vides disparaissent avec leur séparateur.",
    "Nome atual": "Nom actuel",
    "Nome novo": "Nouveau nom",
    "Padrão do nome": "Modèle de nom",
    "Renomear PDFs": "Renommer les PDF",
    "Renomear {n} ficheiro": "Renommer {n} fichier",
    "Renomear {n} ficheiros": "Renommer {n} fichiers",
    "Só letras sem acentos e sem espaços (para programas antigos)":
        "Uniquement des lettres sans accents ni espaces (pour les anciens programmes)",
    "Só muda o nome dos ficheiros, na mesma pasta. As correções, notas e etiquetas acompanham o PDF. Pode "
    "desfazer em «Pasta › Desfazer a última renomeação».":
        "Seul le nom des fichiers change, dans le même dossier. Les corrections, notes et étiquettes suivent "
        "le PDF. Vous pouvez annuler avec « Dossier › Annuler le dernier renommage ».",
    "{n} PDF com nome novo": "{n} PDF avec un nouveau nom",
    "{n} PDFs com nome novo": "{n} PDF avec un nouveau nom",
    "Artigos novos": "Nouveaux articles",
    "Artigos por ano de publicação e evolução dos temas ao longo do tempo":
        "Articles par année de publication et évolution des thèmes au fil du temps",
    "📈  Linha temporal": "📈  Chronologie",
    "Período": "Période",
    "Sem ano": "Sans année",
    "Termos mais frequentes": "Termes les plus fréquents",
    "Total": "Total",
    "sem grupo": "sans groupe",
    "  Períodos de:": "  Périodes de :",
    " ↑ a crescer": " ↑ en hausse",
    " ↓ a perder peso": " ↓ en baisse",
    "Artigos por ano": "Articles par année",
    "Artigos por ano: quantos artigos de cada grupo em cada período.\nEvolução dos temas: que parte dos "
    "artigos de cada período pertence a cada grupo.":
        "Articles par année : nombre d’articles de chaque groupe par période.\nÉvolution des thèmes : part des "
        "articles de chaque période qui appartient à chaque groupe.",
    "Clique num período para ver os artigos.": "Cliquez sur une période pour voir ses articles.",
    "Contagens por período e grupo, para abrir no Excel": "Nombres par période et par groupe, à ouvrir dans Excel",
    "Evolução dos temas (%)": "Évolution des thèmes (%)",
    "Guardar tabela": "Enregistrer le tableau",
    "Juntar os anos em períodos (útil com poucos artigos por ano)":
        "Regrouper les années en périodes (utile avec peu d’articles par an)",
    "Linha temporal — {app}": "Chronologie — {app}",
    "Nenhum artigo tem ano de publicação conhecido.": "Aucun article n’a d’année de publication connue.",
    "Tabela (CSV)…": "Tableau (CSV)…",
    "Termos mais frequentes: {terms}": "Termes les plus fréquents : {terms}",
    "Vista:": "Affichage :",
    "linha temporal.csv": "chronologie.csv",
    "linha temporal.png": "chronologie.png",
    "{n} ano": "{n} an",
    "{n} anos": "{n} ans",
    "{n} artigo sem ano não aparece (pode corrigi-lo em Metadados / RIS).":
        "{n} article sans année n’apparaît pas (vous pouvez le corriger dans Métadonnées / RIS).",
    "{n} artigos com ano, de {first} a {last}.": "{n} articles avec année, de {first} à {last}.",
    "{n} artigos sem ano não aparecem (podem corrigir-se em Metadados / RIS).":
        "{n} articles sans année n’apparaissent pas (vous pouvez les corriger dans Métadonnées / RIS).",
    "Barra principal": "Barre principale",
    "Opções da análise": "Options d’analyse",
}

FR: dict[str, str] = {pt: _typography(fr) for pt, fr in _TEXTS.items()}
