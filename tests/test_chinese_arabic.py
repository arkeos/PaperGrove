"""Ler, agrupar e pesquisar artigos escritos em chinês e em árabe (textos inventados para os testes)."""

from __future__ import annotations

from pathlib import Path

import pymupdf as fitz
import pytest

from organizador import graphs
from organizador.clustering import cluster_articles, document_text
from organizador.crossref import similarity
from organizador.duplicates import _norm_title
from organizador.extract import before_references, extract_article, is_journal_name, metadata_from_text
from organizador.markdown import article_to_markdown
from organizador.models import Article
from organizador.native_fields import language_of
from organizador.ris import metadata_to_ris
from organizador.search import SearchIndex, find_on_page, highlight_terms, parse_query
from organizador.writing import join_han, join_words, main_script, page_text, plain_arabic, rebuild_lines, segment

ZH_TOPICS = {
    "redes": (["机器学习与神经网络在图像分类中的应用", "深度学习模型的训练与优化方法研究"], "神经网络；深度学习；图像分类",
              ["本文研究神经网络和深度学习方法在图像分类中的应用。", "实验结果表明，该模型的图像分类准确率明显提高。",
               "训练数据集包括大量图像，神经网络的参数经过优化。"]),
    "clima": (["气候变化对沿海地区降水的影响分析", "海平面上升与全球气候变暖的关系"], "气候变化；降水；海平面",
              ["本文分析气候变化和降水的关系。", "结果显示，海洋温度升高导致海平面上升。",
               "沿海地区的干旱和洪水增加，气候变化影响降水。"]),
}


def make_zh_pdf(path: Path, title: str, keywords: str, sentences: list[str], cite: str = "") -> None:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 90), title[:14], fontname="china-s", fontsize=20)
    page.insert_text((72, 118), title[14:], fontname="china-s", fontsize=20)
    page.insert_text((72, 145), "王小明1，李　华2*", fontname="china-s", fontsize=12)
    page.insert_text((72, 165), "（1. 某某大学某某学院，北京，100000）", fontname="china-s", fontsize=9)
    lines = ["摘　要：" + sentences[0], *sentences[1:], *sentences, "关键词：" + keywords, "中图分类号：X000", "一、引言"]
    lines += sentences * 4 + [cite]
    for i, line in enumerate(lines):
        page.insert_text((72, 190 + 16 * i), line, fontname="china-s", fontsize=9)
    doc.set_metadata({"author": "ScanStation"})
    doc.save(path)
    doc.close()


@pytest.fixture
def zh_articles(tmp_path: Path) -> list[Article]:
    out = []
    for topic, (titles, keywords, sentences) in ZH_TOPICS.items():
        for i, title in enumerate(titles):
            path = tmp_path / f"{topic}_{i}.pdf"
            make_zh_pdf(path, title, keywords, sentences)
            out.append(extract_article(path))
    return out


# ------------------------------------------------------------------ escrita
def test_main_script_and_language():
    assert main_script("气候变化 and rain") == "han"
    assert main_script("تغير المناخ في المدن") == "arabic"
    assert main_script("Climate change in 北京 and other large cities") == ""
    assert language_of("气候变化对降水的影响") == "zh"
    assert language_of("これはきこうへんどうのけんきゅうです気候") == ""  # japonês
    assert language_of("تغير المناخ في المدن") == "ar"
    assert language_of("پژوهش چگونگی گفتگو") == ""  # persa


def test_chinese_words_are_separated_only_to_count_them():
    assert segment("气候变化影响降水").split() == ["气候变化", "影响", "降水"]
    assert join_words("气候变化 影响") == "气候变化影响"
    assert join_words("climate change") == "climate change"
    assert join_han("气候\n变化， 降水 in 2020") == "气候变化，降水 in 2020"
    assert join_han("气 候\n变化", keep_lines=True) == "气候\n变化"


def test_arabic_letters_are_unified():
    assert plain_arabic("\ufefb\ufee3") == "لام"  # formas de apresentação
    assert plain_arabic("كتـــاب") == "كتاب"
    assert segment("الکتابُ") == "الكتاب"
    assert segment("المعنى") == "المعنى"  # nos nomes dos grupos, fica bem escrito


def _raw(chars, size=10.0, y=100.0):
    """Uma linha do rawdict do PyMuPDF: (letra, x0, x1)."""
    span = {"size": size, "font": "F", "flags": 0, "origin": (chars[0][1], y),
            "bbox": (min(c[1] for c in chars), y - size, max(c[2] for c in chars), y),
            "chars": [{"c": c, "bbox": (a, y - size, b, y), "origin": (a, y)} for c, a, b in chars]}
    return {"type": 0, "lines": [{"spans": [span], "bbox": span["bbox"]}]}


def test_arabic_ligature_is_put_back_in_order():
    # «خلال»: o MuPDF dá a ligadura «لا» como «ا» sem largura seguido de «ل».
    block = _raw([("خ", 90, 95), ("ا", 90, 90), ("ل", 84, 90), ("ل", 80, 84)])
    assert [ln["text"] for ln in rebuild_lines({"blocks": [block]})] == ["خلال"]


def test_arabic_line_with_latin_words_and_numbers():
    chars = [("م", 95, 100), ("ن", 90, 95), (" ", 88, 90),
             ("1", 74, 78), ("0", 78, 82), (" ", 72, 74), ("P", 60, 64), ("D", 64, 68), ("F", 68, 72)]
    assert rebuild_lines({"blocks": [_raw(chars)]})[0]["text"] == "من 10 PDF"


def test_space_drawn_over_a_letter_is_not_a_word_break():
    chars = [("ل", 96, 100), ("خ", 90, 96), (" ", 90, 92), ("ص", 80, 90), (" ", 76, 78), ("م", 70, 76)]
    assert rebuild_lines({"blocks": [_raw(chars)]})[0]["text"] == "لخص م"


def test_pages_without_arabic_are_left_as_they_are(pdf_folder):
    with fitz.open(next(pdf_folder.glob("*.pdf"))) as doc:
        assert page_text(doc[0]) == doc[0].get_text()


# ------------------------------------------------------------------ metadados
def test_chinese_pdf_metadata(zh_articles):
    meta = zh_articles[0].metadata
    assert meta.title == "机器学习与神经网络在图像分类中的应用"
    assert meta.authors == ["王小明", "李华"]  # e não o autor do ficheiro
    assert meta.keywords == ["神经网络", "深度学习", "图像分类"]
    assert meta.abstract.startswith("本文研究神经网络") and "关键词" not in meta.abstract and " " not in meta.abstract
    assert meta.language == "zh"
    ris = metadata_to_ris(meta)
    assert "TI  - 机器学习与神经网络在图像分类中的应用" in ris and "LA  - zh" in ris


def test_short_chinese_title_is_enough(tmp_path):
    make_zh_pdf(tmp_path / "a.pdf", "城市水资源管理", "水资源；城市", ZH_TOPICS["clima"][2])
    assert extract_article(tmp_path / "a.pdf").metadata.title == "城市水资源管理"


def test_chinese_citation_line_gives_the_journal(tmp_path):
    titles, keywords, sentences = ZH_TOPICS["clima"]
    make_zh_pdf(tmp_path / "a.pdf", titles[0], keywords, sentences,
                f"引文格式：王小明，李华. {titles[0]}［J］.测试学刊，2024，12(3):15-28.")
    meta = extract_article(tmp_path / "a.pdf").metadata
    assert (meta.journal, meta.year, meta.volume, meta.issue, meta.pages) == ("测试学刊", "2024", "12", "3", "15-28")
    assert meta.authors == ["王小明", "李华"] and meta.title == titles[0]


AR_TITLE = "أثر تغير المناخ في مدن الساحل"
AR_ABSTRACT = "يتناول هذا البحث أثر تغير المناخ في هطول الأمطار على المدن الساحلية ويقترح طرقا للتكيف معه."
AR_PAGE = f"""{AR_TITLE}
سالم محمد الأحمد1، ليلى يوسف الحداد2
قسم الجغرافيا بجامعة المدينة
Abstract
This paper studies the effect of climate change on rainfall in coastal cities and proposes ways to adapt to it.
Keywords: climate; rain
ملخص البحث
{AR_ABSTRACT}
الکلمات المفتاحیة: المناخ؛ الأمطار؛ المدن الساحلية
المقدمة
{AR_ABSTRACT * 5}
"""


def test_arabic_text_metadata():
    meta = metadata_from_text({"title": "مجلة علمية محكمة: نصف سنوية لقسم الجغرافيا", "author": "admin"},
                              AR_PAGE, AR_PAGE, AR_TITLE)
    assert meta.title == AR_TITLE  # e não o nome da revista
    assert meta.authors == ["الأحمد, سالم محمد", "الحداد, ليلى يوسف"]
    assert meta.abstract == AR_ABSTRACT  # a versão árabe, não a inglesa
    assert meta.keywords == ["المناخ", "الأمطار", "المدن الساحلية"]
    assert meta.language == "ar"


def test_english_fields_are_kept_when_the_native_ones_are_missing():
    page = "\n".join(ln for ln in AR_PAGE.split("\n") if "ملخص" not in ln and "الکلمات" not in ln)
    meta = metadata_from_text({}, page, page, AR_TITLE)
    assert meta.abstract.startswith("This paper studies") and meta.keywords == ["climate", "rain"]


def test_journal_name_and_references_heading():
    assert is_journal_name("بحوث الجغرافيا: فصلية علمية محكمة") and is_journal_name("测试大学学报")
    assert not is_journal_name(AR_TITLE)
    assert before_references("نص\nالمراجع\n10.1000/other") == "نص\n"
    assert before_references("正文\n参考文献：\n10.1000/other") == "正文\n"


def test_latin_article_with_some_chinese_is_unchanged():
    text = "Abstract\n" + "Climate policy in China and its effects. " * 5 + "\nKeywords: climate; 气候\n1. Introduction\n"
    meta = metadata_from_text({"author": "Ana Silva"}, text, text, "Climate policy in China")
    assert meta.authors == ["Silva, Ana"] and meta.language == "" and meta.title == "Climate policy in China"


# ------------------------------------------------------------------ grupos
def test_chinese_groups_have_word_labels(zh_articles):
    clusters = cluster_articles(zh_articles, 2)
    assert sorted(sorted(a.path.stem[:-2] for a in c.articles) for c in clusters) == [["clima"] * 2, ["redes"] * 2]
    for cluster in clusters:
        for term in cluster.label.split(" · "):
            assert 2 <= len(term) <= 8 and "本文" not in term and " " not in term


def test_arabic_common_words_do_not_name_groups():
    texts = {"مناخ": "المناخ والأمطار والجفاف في الساحل. ", "تعليم": "التلاميذ والمدرسة والمعلم والقراءة. "}
    arts = [Article(path=Path(f"{k}{i}.pdf"), text=("هذا البحث من خلال التي إلى على " + v) * 20)
            for k, v in texts.items() for i in range(2)]
    labels = " ".join(c.label for c in cluster_articles(arts, 2))
    assert labels and not {"هذا", "التي", "إلى", "على", "خلال", "البحث"} & set(labels.split())


def test_document_text_separates_words(zh_articles):
    assert " 神经网络 " in document_text(zh_articles[0])


# ------------------------------------------------------------------ pesquisa
def test_search_chinese_in_the_middle_of_a_sentence(zh_articles):
    index = SearchIndex(zh_articles)
    assert {h.article.path.stem[:-2] for h in index.search("海平面")} == {"clima"}
    assert index.search("海 平 面") and index.search('"气候 变化"')
    assert not index.search("量子")
    assert parse_query("海") == ["海"] and highlight_terms("海") == ["海"]


def test_search_arabic_ignores_article_marks_and_variants():
    index = SearchIndex([Article(path=Path("a.pdf"), text="دِراسةُ المناخ والتربية في المدينة")])
    for query in ("مناخ", "المناخ", "دراسه", "تربیة", "المدينه", "دِراسة"):
        assert index.search(query), query
    assert not index.search("ناخ")  # a meio da palavra não conta


def test_highlight_falls_back_to_the_arabic_line():
    class Page:
        def search_for(self, term):
            return []

        def get_text(self, kind):
            return {"blocks": [_raw([("خ", 90, 95), ("ا", 90, 90), ("ل", 84, 90), ("ل", 80, 84)])]}

    assert len(find_on_page(Page(), "خلال")) == 1
    assert find_on_page(Page(), "climate") == []


# ------------------------------------------------------------------ comparações que só viam a-z
def test_titles_and_names_in_other_scripts_are_compared():
    assert _norm_title("气候变化研究") != _norm_title("神经网络研究") != ""
    assert similarity("气候变化研究", "气候变化研究") == 1
    assert similarity("气候变化", "神经网络") < 0.5
    groups = graphs.author_groups(["王小明", "李华", "الأحمد, سالم"])
    assert len(set(groups.values())) == 3


def test_chinese_markdown_has_no_spaces_between_lines(zh_articles):
    text = article_to_markdown(zh_articles[0])
    assert "机器学习与神经网络在图像分类中的应用" in text
    assert "明显提高。训练数据集" in text


def test_ocr_offers_both_languages(tmp_path):
    from organizador.ocr import language_choices
    for code in ("eng", "chi_sim", "ara"):
        (tmp_path / f"{code}.traineddata").touch()
    assert [c for c, _ in language_choices(tmp_path)] == ["eng", "chi_sim+eng", "ara+eng"]
