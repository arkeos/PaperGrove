"""Escrita chinesa e árabe: o que o resto da análise precisa de saber sobre as duas.

- O chinês escreve-se sem espaços: ``segment`` separa as palavras (jieba, offline) para que o
  agrupamento, os termos e os nomes dos grupos usem palavras e não frases inteiras.
- O árabe sai baralhado de muitos PDFs: o MuPDF devolve as ligaduras com as letras trocadas
  («خالل» em vez de «خلال») e parte as linhas a meio das palavras. ``page_text`` volta a montar
  cada linha a partir da posição das letras.
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

HAN = "\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff"
_CJK_MARKS = "\u3000-\u303f\uff00-\uffef"
ARABIC = "\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufefe"
HAN_RE = re.compile(f"[{HAN}]")
ARABIC_RE = re.compile(f"[{ARABIC}]")
_HAN_RUN = re.compile(f"[{HAN}]+")
_HAN_GAP = re.compile(f"(?<=[{HAN}{_CJK_MARKS}])\\s+(?=[{HAN}{_CJK_MARKS}])")
_HAN_SPACE = re.compile(_HAN_GAP.pattern.replace(r"\s+", r"[^\S\n]+"))
_WORD_GAP = re.compile(f"(?<=[{HAN}]) (?=[{HAN}])")
_PRESENTATION = re.compile("[\ufb50-\ufdff\ufe70-\ufefc]+")
_TATWEEL = re.compile(f"(?<=[{ARABIC}])\u0640+|\u0640+(?=[{ARABIC}])")
ARABIC_MARKS = re.compile("[\u064b-\u065f\u0670]")
# Letras persas usadas em muitos PDFs árabes: parecem iguais, mas são outros carateres.
ARABIC_LETTERS = {"ی": "ي", "ى": "ي", "ک": "ك", "ھ": "ه", "ہ": "ه"}
_LETTERS = str.maketrans({a: b for a, b in ARABIC_LETTERS.items() if a != "ى"})  # «المعنى» fica como se escreve


def main_script(text: str) -> str:
    """"han", "arabic" ou "" (alfabeto latino e outros), conforme a escrita dominante."""
    han, arabic = len(HAN_RE.findall(text)), len(ARABIC_RE.findall(text))
    latin = sum(c.isalpha() for c in text) - han - arabic
    if max(han, arabic) * 2 < latin:
        return ""
    return "han" if han > arabic else "arabic" if arabic else ""


def join_han(text: str, keep_lines: bool = False) -> str:
    """Tira os espaços e (salvo ``keep_lines``) as mudanças de linha entre carateres chineses."""
    if not HAN_RE.search(text):
        return text
    return (_HAN_SPACE if keep_lines else _HAN_GAP).sub("", text)


def plain_arabic(text: str) -> str:
    """Letras árabes normais em vez das formas de apresentação, e sem o traço de alongamento."""
    if not ARABIC_RE.search(text):
        return text
    text = _PRESENTATION.sub(lambda m: unicodedata.normalize("NFKC", m[0]), text)
    return _TATWEEL.sub("", text)


def segment(text: str) -> str:
    """Texto para contar palavras: chinês com espaços entre palavras, árabe sem vogais nem variantes."""
    if ARABIC_RE.search(text):
        text = ARABIC_MARKS.sub("", plain_arabic(text)).translate(_LETTERS)
    if HAN_RE.search(text):
        import rjieba  # só quando há chinês: carrega o dicionário
        text = _HAN_RUN.sub(lambda m: f" {' '.join(rjieba.cut(m[0], True))} ", join_han(text))
    return text


def join_words(term: str) -> str:
    """Termo para mostrar: «社会 工作» -> «社会工作»."""
    return _WORD_GAP.sub("", term)


# --------------------------------------------------------------------- linhas de um PDF em árabe
def _units(chars: list[dict]) -> list[tuple[str, float, float]]:
    """(texto, x0, x1) de cada letra, com as ligaduras repostas pela ordem certa.

    Numa ligadura, o MuPDF dá as últimas letras primeiro, sem avançar, encostadas à direita da
    primeira: «ا» (sem avanço) + «ل» é a ligadura «لا».
    """
    out: list[tuple[str, float, float]] = []
    waiting: list[tuple[str, float]] = []
    previous = None  # onde começa a letra anterior
    for c in chars:
        ch, (x0, _, x1, _) = c["c"], c["bbox"]
        if ch.isspace():
            if not c.get("synthetic"):
                out.append((" ", x0, x1))
            continue
        still = x1 - x0 < 0.05 or previous is not None and abs(x0 - previous) < 0.02 and ARABIC_RE.match(ch)
        if unicodedata.category(ch) == "Lo":
            previous = x0
        if still:
            if unicodedata.category(ch) == "Lo" and ARABIC_RE.match(ch):
                waiting.append((ch, x0))
            elif out:
                out[-1] = (out[-1][0] + ch, *out[-1][1:])
            continue
        if waiting and x0 < waiting[0][1] < x1 + 0.6:
            ch += "".join(w for w, _ in reversed(waiting))
        else:
            out += [(w, x, x) for w, x in waiting]
        waiting = []
        out.append((ch, x0, x1))
    return out + [(w, x, x) for w, x in waiting]


def _is_ltr(text: str) -> bool:
    return text[0].isalnum() and not ARABIC_RE.match(text) or "٠" <= text[0] <= "٩" or "۰" <= text[0] <= "۹"


def _drop_covered_spaces(row: list[tuple[str, float, float]]) -> list[tuple[str, float, float]]:
    """Tira os espaços desenhados por cima de uma letra encostada à seguinte («الملخ ص»)."""
    letters = [u for u in row if u[0] != " "]

    def covered(space) -> bool:
        for _, x0, x1 in letters:
            if x0 - 0.3 <= space[1] and space[2] <= x1 + 0.3:
                edge = x0 if space[1] - x0 < x1 - space[2] else x1
                if any(abs((b if edge == x0 else a) - edge) < 0.3 for _, a, b in letters if (a, b) != (x0, x1)):
                    return True
        return False

    return [u for u in row if u[0] != " " or not covered(u)]


def _logical(units: list[tuple[str, float, float]], size: float, ocr: bool = False) -> str:
    """Texto pela ordem de leitura, a partir das letras de uma linha."""
    rtl = any(ARABIC_RE.match(u[0]) for u in units)
    if rtl and not ocr:
        units = _drop_covered_spaces(units)
    row = sorted(units, key=lambda u: -(u[1] + u[2]) if rtl else u[1] + u[2])
    if rtl:  # os trechos latinos e os números leem-se da esquerda para a direita
        i = 0
        while i < len(row):
            if _is_ltr(row[i][0]):
                last, latin = i, False
                for j in range(i, len(row)):
                    if _is_ltr(row[j][0]):
                        last = j
                        latin = latin or row[j][0][0].isalpha()
                    elif ARABIC_RE.match(row[j][0]) or row[j][0] == " " and not latin:
                        break  # «10 - 20» são dois números, pela ordem da frase
                row[i:last + 1] = row[i:last + 1][::-1]
                i = last
            i += 1
    text, prev = "", None
    for u in row:
        if prev is not None and u[0] != " " and prev[0] != " ":
            gap = max(prev[1], u[1]) - min(prev[2], u[2])
            border = rtl and bool(ARABIC_RE.match(u[0])) != bool(ARABIC_RE.match(prev[0])) \
                and u[0][0].isalpha() and prev[0][0].isalpha()  # «موقعFree»
            if gap > 0.2 * size and _neighbours(prev, u) or border:
                text += " "
        text += u[0]
        prev = u
    text = re.sub(f"\\s+(?={ARABIC_MARKS.pattern})", "", text)  # a vogal pertence à letra anterior
    text = re.sub(f"(?<![{ARABIC}])ا (?=ل[{ARABIC}])", "ا", text)  # «ا لحياة»: o artigo nunca está sozinho
    return re.sub(r"\s+", " ", text).strip()


def _neighbours(a, b) -> bool:
    """Falso na passagem entre um trecho latino e o árabe à volta, onde o salto não é um espaço."""
    return _is_ltr(a[0]) == _is_ltr(b[0]) or not (a[0][0].isalnum() and b[0][0].isalnum())


def rebuild_lines(data: dict, ocr: bool = False) -> list[dict]:
    """Linhas (``text``, ``size``, ``bold``, ``y``, ``bbox``, ``block``) de um ``get_text("rawdict")`` em árabe.

    No OCR cada fragmento é uma palavra, e os espaços entre elas não vêm no texto.
    """
    pieces = []  # (linha de base, tamanho, bloco, caixa, letras, negrito)
    for b_no, block in enumerate(data.get("blocks", [])):
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                units = _units(span.get("chars", []))
                if any(u[0] != " " for u in units):
                    pieces.append((span["origin"][1] if "origin" in span else span["chars"][0]["origin"][1],
                                   span["size"], b_no, span["bbox"], units, bool(
                                       span.get("flags", 0) & 16 or "bold" in span.get("font", "").lower())))
    rows: list[list] = []
    for piece in sorted(pieces, key=lambda p: p[0]):
        near = next((r for r in reversed(rows[-3:]) if abs(r[0][0] - piece[0]) <= 0.25 * max(r[0][1], piece[1])), None)
        if near is None:
            rows.append([piece])
        else:
            near.append(piece)
    lines = []
    for row in rows:
        size = max(p[1] for p in row)
        row.sort(key=lambda p: -p[3][2])
        parts = [[row[0]]]
        for p in row[1:]:  # um salto grande separa colunas
            if min(q[3][0] for q in parts[-1]) - p[3][2] > 2 * size:
                parts.append([p])
            else:
                parts[-1].append(p)
        for part in parts:
            units = [u for p in part for u in p[4]]
            if ocr:
                units += [(" ", x, x) for x in (max(u[2] for u in p[4]) for p in part)]
            text = _logical(units, size, ocr)
            if text:
                boxes = [p[3] for p in part]
                lines.append({"text": text, "size": size, "y": part[0][0], "block": min(p[2] for p in part),
                              "bold": all(p[5] for p in part),
                              "bbox": (min(b[0] for b in boxes), min(b[1] for b in boxes),
                                       max(b[2] for b in boxes), max(b[3] for b in boxes))})
    lines.sort(key=lambda ln: (ln["block"], ln["y"]))
    return lines


def is_arabic_page(text: str) -> bool:
    """Se a página tem árabe que chegue para valer a pena repor as linhas (mais lento)."""
    return len(ARABIC_RE.findall(text)) >= 10


def page_text(page, textpage=None) -> str:
    """Como ``page.get_text()``, com as linhas árabes repostas."""
    text = page.get_text(textpage=textpage)
    if not is_arabic_page(text):
        return text
    return "\n".join(ln["text"] for ln in rebuild_lines(page.get_text("rawdict", textpage=textpage),
                                                              ocr=textpage is not None)) + "\n"
