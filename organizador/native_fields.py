"""Título, autores, resumo e palavras-chave de artigos escritos em chinês ou em árabe.

Muitas revistas chinesas e árabes trazem também um resumo em inglês. Aqui procura-se sempre a
versão na língua do artigo; quem chama usa a inglesa quando esta falta.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .stopwords import ARABIC as ARABIC_STOP
from .stopwords import CHINESE as CHINESE_STOP
from .writing import ARABIC, ARABIC_LETTERS, ARABIC_MARKS, HAN, join_han, main_script

_LETTERS = str.maketrans(ARABIC_LETTERS)  # troca letra por letra: as posições não mudam

# Começo do resumo e das palavras-chave. Em árabe, já com as letras normalizadas (ي, ك, ه final).
_KEYWORDS_HEAD = {
    "han": r"[【\[［〔]?[ \t\u3000]*(?:关[ \t\u3000]*键[ \t\u3000]*[词字]|關[ \t\u3000]*鍵[ \t\u3000]*[詞字])"
           r"[ \t\u3000]*[】\]］〕]?[ \t\u3000]*[:：]?",
    "arabic": r"(?:(?:ال)?كلمات\s*(?:ال)?(?:مفتاحي[ةه]|مفاتيح|مفتاح|دال[ةه]|[اأ]ساسي[ةه]|رئيسي?[ةه])|"
              r"مفاتيح\s+البحث|المصطلحات\s+(?:الرئيسي?[ةه]|الأساسي[ةه]))[ \t]*[:.\-–—]?",
}
_ABSTRACT_HEAD = {
    "han": r"[【\[［〔]?[ \t\u3000]*(?:内[ \t\u3000]*容[ \t\u3000]*)?[摘提][ \t\u3000]*要"
           r"[ \t\u3000]*[】\]］〕]?[ \t\u3000]*(?:[:：]|(?<=[】\]］〕])|\n|(?=[\u3000 ]))",
    "arabic": r"(?:ال)?(?:ملخص|مستخلص|خلاص[ةه])(?:\s+(?:ال)?(?:بحث|دراس[ةه]|مقال[ةه]?))?[ \t]*(?:[:.\-–—]|\n)",
}
_ABSTRACT_END = {
    "han": r"[ \t\u3000]*(?:[一1][、.．]|引[ \t\u3000]*言|前[ \t\u3000]*言|中图分类号|\[?Abstract\b|\[?Key ?words\b)",
    "arabic": r"[ \t]*(?:\d[.\-]?\s*)?(?:ال)?(?:مقدم[ةه]|تمهيد)\b|[ \t]*(?:Abstract|Key ?words)\b",
}
_HEAD = {s: re.compile(rf"(?:^|\n)[ \t\u3000]*{_ABSTRACT_HEAD[s]}") for s in _ABSTRACT_HEAD}
_ABSTRACT = {
    s: re.compile(rf"(?:^|\n)[ \t\u3000]*{_ABSTRACT_HEAD[s]}(.{{40,4000}}?)"
                  rf"(?=\n[ \t\u3000]*(?:{_KEYWORDS_HEAD[s]}|{_ABSTRACT_END[s]}))", re.DOTALL | re.IGNORECASE)
    for s in _ABSTRACT_HEAD
}
_KEYWORDS = {s: re.compile(rf"(?:^|\n)[ \t\u3000]*{_KEYWORDS_HEAD[s]}[ \t\u3000]*\n?([^\n]+(?:\n[^\n]*){{0,3}})")
             for s in _KEYWORDS_HEAD}
# Linhas que vêm a seguir às palavras-chave numa revista chinesa.
_AFTER_KEYWORDS = re.compile(r"\s*$|\s*(?:[\[【［]?(?:中图|中圖|文献标|文章编|DOI|Abstract|基金|收稿)|[一1][、.．])", re.I)
_OPEN_LIST = re.compile(r"[;；,，、؛،]\s*$")

_CITATION = re.compile(
    r"引[用文][^\n:：]{0,6}[:：]\s*(?P<authors>[^.．]{2,80})[.．]\s*(?P<title>.{4,200}?)\s*[\[［【]\s*J[^\]］】]{0,6}[\]］】]"
    r"\s*[.．,，]?\s*(?P<journal>[^,，.．]{2,60})\s*[,，]\s*(?P<year>\d{4})(?:\s*[,，]\s*(?P<volume>\d+))?"
    r"\s*(?:[(（]\s*(?P<issue>[\w./-]+)\s*[)）])?(?:\s*[:：]\s*(?P<pages>\d+\s*(?:[-–—~]\s*\d+)?))?", re.DOTALL)

REFERENCES_RE = re.compile(
    r"^[ \t\u3000]*[【\[［]?(?:参[ \t\u3000]*考[ \t\u3000]*文[ \t\u3000]*献|參考文獻|"
    r"(?:قائمة\s+)?(?:المصادر\s+والمراجع|المراجع\s+والمصادر|المراجع|المصادر))[】\]］]?[ \t]*[:：]?[ \t]*$", re.MULTILINE)

# O nome da revista, que vários PDFs árabes têm no lugar do título.
JOURNAL_TITLE = re.compile(r"مجل[ةه]\s+(?:علمي|فصلي|دولي|محكم|جامع|كلي)|فصلي[ةه]|نصف\s*سنوي|دوري[ةه]\s+(?:علمي|محكم)|"
                           r"(?:العدد|المجلد)\s*[(\d٠-٩]|学报|第.{1,5}[卷期]")

_NOT_AUTHORS = re.compile(r"@|https?:|大学|学院|研究|中心|公司|医院|摘|"
                          r"جامع[ةه]|كلي[ةه]|قسم|معهد|مركز|وزار[ةه]|[أا]ستاذ|باحث|طالب|البريد|ملخص|مستخلص|المقال")
_DEGREE = re.compile(r"^(?:[أا]?\s*\.?\s*[دم]\s*\.\s*)+|^(?:الدكتور[ةه]?|الأستاذ[ةه]?)\s+")
_HAN_NAME = re.compile(rf"[{HAN}]{{2,4}}|[{HAN}]{{1,8}}·[{HAN}]{{1,8}}")
_ARABIC_NAME = re.compile(rf"[{ARABIC}]{{2,14}}(?: [{ARABIC}\-]{{1,14}}){{1,5}}")


@dataclass
class NativeFields:
    """O que se encontrou na língua do artigo; os campos vazios não foram encontrados."""

    title: str = ""
    authors: list[str] = field(default_factory=list)
    abstract: str = ""
    keywords: list[str] = field(default_factory=list)
    journal: str = ""
    year: str = ""
    volume: str = ""
    issue: str = ""
    pages: str = ""


def has_abstract_heading(text: str, script: str) -> bool:
    return bool(_HEAD[script].search(text.translate(_LETTERS)))


def _tidy(text: str) -> str:
    return re.sub(r"\s+", " ", join_han(text)).strip()


def _keywords(text: str, script: str) -> list[str]:
    match = _KEYWORDS[script].search(text.translate(_LETTERS))
    if not match:
        return []
    lines = text[match.start(1):match.end(1)].split("\n")
    # A lista continua na linha seguinte se acabar numa vírgula ou, em chinês, até ao campo seguinte.
    n = 1
    while n < len(lines) and _OPEN_LIST.search(lines[n - 1]):
        n += 1
    if script == "han":
        n = next((i for i in range(1, len(lines)) if _AFTER_KEYWORDS.match(lines[i])), n)
    raw = " ".join(lines[:n]) if script == "arabic" else "".join(lines[:n])
    for separators in ("[;；؛]", "[,，،、·•|]", r"[ \u3000]+" if script == "han" else r"\s[-–—]\s"):
        parts = re.split(separators, raw)
        if len(parts) > 1:
            break
    words = [_tidy(p).strip(" .。:：") for p in parts]
    return [w for w in words if 2 <= len(w) <= 60][:12]


def _abstract(text: str, script: str) -> str:
    match = _ABSTRACT[script].search(text.translate(_LETTERS))
    if not match:
        return ""
    body = text[match.start(1):match.end(1)]
    if script == "arabic":  # cabeçalho da página seguinte, com o número colado ao texto
        body = re.sub(rf"^\d{{1,4}}(?=[{ARABIC}]).*\n", "", body, flags=re.MULTILINE)
    return _tidy(body)


def _names_in(line: str, script: str) -> list[str]:
    """Os nomes de uma linha de autores, ou [] se a linha for outra coisa."""
    if _NOT_AUTHORS.search(line.translate(_LETTERS)):
        return []
    line = re.sub(r"[\d٠-٩*†‡#¹²³⁴-⁹()（）\[\]［］]+", " ", ARABIC_MARKS.sub("", line))
    if script == "han":  # «常 卓  柳静虹»: um espaço dentro do nome, dois ou uma vírgula entre nomes
        line = re.sub(rf"(?<![{HAN}])([{HAN}])[ \u3000]+([{HAN}])(?![{HAN}])", r"\1\2", line)
        parts, name_re = re.split(r"[,，、;；\s]+", line), _HAN_NAME
    else:
        parts, name_re = re.split(r"[,،;؛]", line), _ARABIC_NAME
    names = [_DEGREE.sub("", re.sub(r"\s+", " ", p).strip(" .:-–")).strip() for p in parts]
    names = [n for n in names if n]
    stop = CHINESE_STOP if script == "han" else ARABIC_STOP
    if all(name_re.fullmatch(n) and not any(w in stop for w in n.translate(_LETTERS).split()) for n in names):
        return names
    return []


def authors_after_title(page_text: str, title: str, script: str) -> list[str]:
    """Os autores vêm logo a seguir ao título: numa linha só, ou um por linha."""
    squash = lambda s: re.sub(r"\s+", "", s)
    lines = [ln.strip() for ln in page_text.split("\n") if ln.strip()]
    wanted = squash(title)
    if not wanted:
        return []
    start = next((i for i, ln in enumerate(lines) if wanted.startswith(squash(ln)) and len(squash(ln)) > 3), None)
    if start is None:
        return []
    seen = ""
    while start < len(lines) and len(seen) < len(wanted) and wanted.startswith(seen + squash(lines[start])):
        seen += squash(lines[start])
        start += 1
    authors: list[str] = []
    for line in lines[start:start + 8]:
        if not re.search(r"[^\W\d_]", line):  # números das notas, numa linha à parte
            continue
        names = _names_in(line, script)
        if not names:
            break
        authors += [n for n in names if n not in authors]
    return authors


def native_fields(text: str, title_page: str, title: str, script: str) -> NativeFields:
    """``title_page`` é a página do título na língua do artigo; ``title``, o que lá se reconheceu."""
    found = NativeFields(title=title, abstract=_abstract(text, script), keywords=_keywords(text, script))
    if script == "han":
        cited = _CITATION.search(join_han(title_page))
        if cited:  # «引文格式：autores. título［J］. revista，ano，vol(n.º):páginas»
            found.authors = [n for n in _names_in(re.sub("等$", "", cited["authors"].strip()), script)]
            found.title = _tidy(cited["title"])
            found.journal = _tidy(cited["journal"])
            found.year, found.volume, found.issue = cited["year"], cited["volume"] or "", cited["issue"] or ""
            found.pages = re.sub(r"\s*[-–—~]\s*", "-", cited["pages"] or "")
    found.authors = found.authors or authors_after_title(title_page, title, script)
    return found


def language_of(text: str) -> str:
    """"zh", "ar" ou "": o japonês e o persa usam as mesmas letras, mas não são chinês nem árabe."""
    script = main_script(text)
    if script == "han":
        return "zh" if len(re.findall("[\u3040-\u30ff]", text)) * 20 < len(re.findall(f"[{HAN}]", text)) else ""
    if script == "arabic":
        return "ar" if len(re.findall("[پچژگ]", text)) * 100 < len(re.findall(f"[{ARABIC}]", text)) else ""
    return ""
