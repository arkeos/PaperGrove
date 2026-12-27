"""Janela «Sobre»: a aplicação, créditos e estatísticas da IA usada no desenvolvimento."""

from __future__ import annotations

import html
import json
from pathlib import Path

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QTabWidget, QTextBrowser, QVBoxLayout

from .. import APP_NAME, COPYRIGHT, SOURCE_URL, __version__
from ..i18n import ltr, plural, tr
from .bidi import set_page

STATS_FILE = Path(__file__).resolve().parent.parent / "assets" / "dev_stats.json"


def load_stats(path: Path = STATS_FILE) -> dict | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) and "commits_total" in data else None
    except (OSError, ValueError):
        return None


def _e(value) -> str:
    return html.escape(str(value))


def _card(value: str, label: str, detail: str = "") -> str:
    extra = f"<div class='detail'>{detail}</div>" if detail else ""
    return f"<td class='card'><div class='value'>{value}</div><div class='label'>{label}</div>{extra}</td>"


CSS = """
<style>
 body { font-size: 10pt; color: #1f2430; }
 h2 { margin: 0 0 4px 0; } h3 { margin: 16px 0 6px 0; color: #2457c5; }
 td.card { background: #f1f4fa; border-radius: 8px; padding: 10px 14px; }
 .value { font-size: 17pt; font-weight: 600; color: #13306e; }
 .label { color: #3a4150; } .detail { color: #6b7385; font-size: 9pt; }
 table.list td, table.list th { padding: 3px 10px 3px 0; text-align: left; vertical-align: top; }
 table.list th { color: #5b6475; font-weight: 600; }
 .muted { color: #6b7385; }
</style>
"""


def stats_html(stats: dict | None) -> str:
    """O separador «IA no desenvolvimento» (HTML simples para um QTextBrowser)."""
    if not stats:
        return CSS + "<p>" + tr("As estatísticas de desenvolvimento não estão incluídas nesta cópia da aplicação "
                                "(são geradas a partir do histórico git quando o instalador é criado).") + "</p>"
    total, ai = stats["commits_total"], stats["commits_ai"]
    share = round(100 * ai / total) if total else 0
    models = ", ".join(f"{_e(m)} ({n})" for m, n in stats.get("models", {}).items()) or "—"
    first, last = stats.get("first_ai", "")[:10], stats.get("last_ai", "")[:10]
    prs = stats.get("pull_requests")
    code = stats.get("code", {})
    versions = stats.get("versions", [])

    cards = [
        _card(ltr(f"{ai} / {total}"), tr("commits feitos com IA"), tr("{p}% do total", p=share)),
        _card(_e(len(versions)), tr("versões criadas"),
              _e(ltr(f"{versions[0]['version']} → {versions[-1]['version']}")) if versions else ""),
        _card(_e(stats.get("sessions", 0)), tr("sessões de trabalho com a IA"),
              plural(stats.get("active_days", 0), "em {n} dia", "em {n} dias")),
        _card(ltr(f"+{stats.get('lines_added_ai', 0):,}".replace(",", " ")), tr("linhas escritas pela IA"),
              tr("−{n} removidas", n=f"{stats.get('lines_removed_ai', 0):,}".replace(",", " "))),
    ]
    out = [CSS, "<table cellspacing='8'><tr>", *cards, "</tr></table>"]

    rows = [
        (tr("Modelo(s) de IA"), models),
        (tr("Ferramenta"), "Claude Code (Anthropic)"),
        (tr("Primeiro e último contributo"), _e(f"{first} — {last}") if first else "—"),
        (tr("Commits sem IA"), _e(stats.get("commits_human", 0))),
    ]
    if prs:
        rows.append((tr("Pull requests"), tr("{total} no total, {ai} abertos pela IA, {merged} integrados",
                                             total=prs["total"], ai=prs["by_ai"], merged=prs["merged"])))
    if code:
        rows.append((tr("Código atual"), tr("{lines} linhas de Python em {files} ficheiros; {tests} testes automáticos",
                                            lines=code.get("python_lines", 0), files=code.get("python_files", 0),
                                            tests=code.get("test_functions", 0))))
    out.append("<h3>" + tr("Em resumo") + "</h3><table class='list'>")
    out += [f"<tr><th>{k}</th><td>{v}</td></tr>" for k, v in rows]
    out.append("</table>")

    if versions:
        out.append("<h3>" + tr("Versões") + "</h3><table class='list'><tr><th>" + tr("Versão") + "</th><th>"
                   + tr("Data") + "</th><th>" + tr("O que mudou") + "</th></tr>")
        out += [f"<tr><td>{_e(v['version'])}</td><td>{_e(v['date'])}</td><td>{_e(v['subject'])}</td></tr>"
                for v in versions]
        out.append("</table>")

    commits = stats.get("commits", [])
    if commits:
        out.append("<h3>" + tr("Commits") + "</h3><table class='list'><tr><th>" + tr("Data") + "</th><th>"
                   + tr("Descrição") + "</th><th>" + tr("Modelo") + "</th><th>" + tr("Linhas") + "</th></tr>")
        out += [f"<tr><td>{_e(c['date'][:10])}</td><td>{_e(c['subject'])}</td>"
                f"<td>{_e(c['model'] or tr('sem IA'))}</td>"
                "<td>" + ltr(f"+{c['added']} −{c['removed']}") + "</td></tr>"
                for c in reversed(commits)]
        out.append("</table>")

    out.append("<h3>" + tr("Como se mede") + "</h3><p class='muted'>" + tr(
        "Os números vêm do histórico git do projeto, lido quando o instalador é criado; a aplicação não usa a "
        "internet para os mostrar. Um commit conta como feito com IA quando tem a linha «Co-Authored-By» de um "
        "modelo Claude, que o Claude Code acrescenta a cada commit seu; as sessões contam-se pelas linhas "
        "«Claude-Session». Contam-se todos os ficheiros do repositório da aplicação. "
        "Estatísticas geradas em {date}.", date=_e(stats.get("generated", "")[:10])) + "</p>")
    out.append("<h3>" + tr("O que não está disponível") + "</h3><p class='muted'>" + tr(
        "Tokens consumidos, custo, duração das conversas e número de mensagens trocadas com a IA não ficam "
        "registados no repositório, por isso não são mostrados aqui em vez de serem estimados. Esses dados "
        "podem ser consultados na conta Claude de quem desenvolveu o projeto.") + "</p>")
    return "".join(out)


def licence_html() -> str:
    """Direitos de autor, licença e código-fonte (a AGPL pede que a interface os mostre)."""
    link = f"<a href='{SOURCE_URL}/blob/main/LICENSE'>GNU AGPL v3</a>"
    return "".join([
        "<h3>" + tr("Licença") + f"</h3><p>{_e(COPYRIGHT)}</p>",
        "<p>" + tr(
            "Software livre, distribuído com a licença {licence}. Pode usá-lo, estudá-lo, alterá-lo e "
            "partilhá-lo nos termos dessa licença. É fornecido sem qualquer garantia.",
            licence=link) + "</p>",
        "<p>" + tr("Código-fonte:") + f" <a href='{SOURCE_URL}'>{SOURCE_URL}</a></p>",
    ])


def about_html() -> str:
    return CSS + "".join([
        f"<h2>{_e(tr(APP_NAME))}</h2><p class='muted'>" + tr("Versão {v}", v=_e(__version__)) + "</p>",
        "<p class='muted'>" + tr("Até à versão 0.19.2 chamava-se «Organizador de Artigos».") + "</p>",
        "<p>" + tr("Organiza coleções de artigos científicos em PDF por tema, permite rever os metadados e "
                   "exporta referências RIS para o EndNote, Zotero ou Mendeley.") + "</p>",
        "<p>" + tr("Desenvolvida com a ajuda de IA (Claude Code, da Anthropic): veja o separador ao lado.") + "</p>",
        licence_html(),
        "<h3>" + tr("Componentes de terceiros") + "</h3><table class='list'>",
        "<tr><td>PySide6 / Qt</td><td>LGPL v3</td></tr>",
        "<tr><td>PyMuPDF / MuPDF " + tr("(com Tesseract OCR)") + "</td><td>AGPL v3</td></tr>",
        "<tr><td>scikit-learn, NumPy</td><td>BSD</td></tr>",
        "<tr><td>tessdata_fast " + tr("(idiomas do OCR)") + "</td><td>Apache 2.0</td></tr>",
        "<tr><td>multilingual-e5-small " + tr("(modelo semântico)") + "</td><td>MIT</td></tr>",
        "<tr><td>ONNX Runtime, Hugging Face tokenizers</td><td>MIT / Apache 2.0</td></tr>",
        "<tr><td>rjieba / jieba-rs</td><td>MIT</td></tr>",
        "<tr><td>CrossRef REST API</td><td>" + tr("metadados bibliográficos (online)") + "</td></tr>",
        "</table>",
    ])


class AboutDialog(QDialog):
    def __init__(self, parent=None, stats: dict | None = None, start_tab: int = 0):
        super().__init__(parent)
        self.setWindowTitle(tr("Sobre — {app}", app=tr(APP_NAME)))
        self.resize(820, 640)
        self.tabs = QTabWidget()
        about = QTextBrowser()
        about.setOpenExternalLinks(True)
        set_page(about, about_html())
        self.ai_view = QTextBrowser()
        set_page(self.ai_view, stats_html(stats if stats is not None else load_stats()))
        self.tabs.addTab(about, tr("Sobre"))
        self.tabs.addTab(self.ai_view, tr("IA no desenvolvimento"))
        self.tabs.setCurrentIndex(start_tab)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(self.tabs)
        layout.addWidget(buttons)
