"""Gera as estatísticas sobre a IA usada no desenvolvimento (janela «Sobre» da app).

Uso, a partir da raiz do repositório (precisa do histórico git completo):
    python packaging/dev_stats.py                  # só git, sem internet
    python packaging/dev_stats.py --github arkeos/organizador-de-artigos   # junta os pull requests (GITHUB_TOKEN)

Resultado: organizador/assets/dev_stats.json, incluído no executável. A app só lê
este ficheiro; nunca consulta a internet para o mostrar.

Um commit conta como feito com IA quando tem a linha «Co-Authored-By: <modelo>» de um
modelo Claude, que o Claude Code acrescenta a cada commit seu. O modelo vem dessa linha
e as sessões contam-se pelas linhas «Claude-Session».
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "organizador" / "assets" / "dev_stats.json"
SCOPE = ["."]  # o repositório é só da aplicação
# Até 6/12/2026 a app viveu na pasta pdf-organizer/ do repositório arkeos/Test01 (privado, com outro projeto);
# o histórico foi trazido com git filter-repo, mas os pull requests ficaram lá e registam-se aqui.
LEGACY_PRS = [
    {"number": 1, "title": "Organizador de Artigos: MVP da app Windows para agrupar PDFs e exportar RIS",
     "state": "closed", "merged": True, "by_ai": True, "repo": "arkeos/Test01"},
    {"number": 2, "title": "Organizador 0.7.0: correções, OCR, grupos, RIS por grupo, pesquisa, 3 métodos, inglês, "
     "estatísticas da IA e Markdown", "state": "closed", "merged": True, "by_ai": True, "repo": "arkeos/Test01"},
    {"number": 3, "title": "Organizador 0.8.0: notas, duplicados, atualizações automáticas (+ correções 0.7.1)",
     "state": "closed", "merged": True, "by_ai": True, "repo": "arkeos/Test01"},
]
SEP = "\x1e"  # separa commits na saída do git

CO_AUTHOR_RE = re.compile(r"^Co-Authored-By:\s*(.+?)\s*<([^>]*)>", re.I | re.M)
SESSION_RE = re.compile(r"^Claude-Session:\s*(\S+)", re.I | re.M)


def git(*args: str, cwd: Path = ROOT) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                          text=True, encoding="utf-8").stdout


def ai_model(body: str) -> str:
    for name, email in CO_AUTHOR_RE.findall(body):
        if "claude" in name.lower() or "anthropic" in email.lower():
            return name.strip()
    return ""


def collect_commits() -> list[dict]:
    top = Path(git("rev-parse", "--show-toplevel").strip())
    scope = [ROOT.resolve().relative_to(top.resolve()).as_posix() or "."]
    raw = git("log", "--reverse", "--no-merges", "--numstat", f"--format={SEP}%H%x1f%aI%x1f%an%x1f%s%x1f%B%x1f", "--", *scope,
              cwd=top)
    commits = []
    for chunk in raw.split(SEP)[1:]:
        sha, date, author, subject, body, stats = chunk.split("\x1f", 5)
        added = removed = files = 0
        for line in stats.strip().splitlines():
            parts = line.split("\t")
            if len(parts) == 3:
                files += 1
                added += int(parts[0]) if parts[0].isdigit() else 0  # binários: «-»
                removed += int(parts[1]) if parts[1].isdigit() else 0
        model = ai_model(body)
        sessions = SESSION_RE.findall(body)
        commits.append({
            "sha": sha[:7], "date": date, "author": author, "subject": subject.strip(),
            "model": model, "ai": bool(model), "added": added, "removed": removed, "files": files,
            "session": sessions[0].rstrip("/").rsplit("/", 1)[-1] if sessions else "",
        })
    return commits


def collect_versions(by_sha: dict[str, dict]) -> list[dict]:
    """Cada alteração de ``__version__`` em organizador/__init__.py é uma versão."""
    top = Path(git("rev-parse", "--show-toplevel").strip())
    init = (ROOT / "organizador" / "__init__.py").resolve().relative_to(top.resolve()).as_posix()
    raw = git("log", "--reverse", "-p", f"--format={SEP}%H%x1f%aI", "--", init, cwd=top)
    versions = []
    for chunk in raw.split(SEP)[1:]:
        head, _, diff = chunk.partition("\n")
        sha, date = head.split("\x1f")
        m = re.search(r'^\+__version__ = "([^"]+)"', diff, re.M)
        if m:
            c = by_sha.get(sha[:7], {})
            versions.append({"version": m.group(1), "date": date[:10], "subject": c.get("subject", ""),
                             "ai": c.get("ai", False)})
    return versions


def github_prs(repo: str) -> dict | None:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        return None

    def get(url: str):
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}",
                                                   "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.load(resp)

    try:
        prs = get(f"https://api.github.com/repos/{repo}/pulls?state=all&per_page=100")
        found = []
        for pr in prs:
            files = get(f"https://api.github.com/repos/{repo}/pulls/{pr['number']}/files?per_page=100")
            if files:
                found.append({"number": pr["number"], "title": pr["title"], "state": pr["state"],
                              "merged": bool(pr.get("merged_at")),
                              "by_ai": pr["head"]["ref"].startswith("claude/"), "repo": repo})
        found = LEGACY_PRS + found
        return {"total": len(found), "by_ai": sum(p["by_ai"] for p in found),
                "merged": sum(p["merged"] for p in found), "list": found}
    except (OSError, ValueError, KeyError) as exc:
        print(f"Aviso: não foi possível ler os pull requests ({exc})", file=sys.stderr)
        return None


def count_code() -> dict:
    py = list((ROOT / "organizador").rglob("*.py"))
    tests = list((ROOT / "tests").glob("test_*.py"))
    n_tests = sum(len(re.findall(r"^def test_", t.read_text(encoding="utf-8"), re.M)) for t in tests)
    lines = sum(len(p.read_text(encoding="utf-8").splitlines()) for p in py)
    return {"python_files": len(py), "python_lines": lines, "test_functions": n_tests}


def build(repo: str | None) -> dict:
    commits = collect_commits()
    ai = [c for c in commits if c["ai"]]
    versions = collect_versions({c["sha"]: c for c in commits})
    days = sorted({c["date"][:10] for c in ai})
    return {
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "scope": SCOPE,
        "commits_total": len(commits),
        "commits_ai": len(ai),
        "commits_human": len(commits) - len(ai),
        "models": dict(Counter(c["model"] for c in ai).most_common()),
        "sessions": len({c["session"] for c in ai if c["session"]}),
        "first_ai": ai[0]["date"] if ai else "",
        "last_ai": ai[-1]["date"] if ai else "",
        "active_days": len(days),
        "lines_added_ai": sum(c["added"] for c in ai),
        "lines_removed_ai": sum(c["removed"] for c in ai),
        "lines_added_total": sum(c["added"] for c in commits),
        "lines_removed_total": sum(c["removed"] for c in commits),
        "versions": versions,
        "pull_requests": github_prs(repo) if repo else None,
        "code": count_code(),
        "commits": [{k: c[k] for k in ("sha", "date", "subject", "model", "added", "removed")} for c in commits],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--github", metavar="DONO/REPO", help="juntar os pull requests (precisa de GITHUB_TOKEN)")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args(argv)
    try:
        stats = build(args.github)
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        print(f"Sem histórico git: estatísticas não geradas ({exc})", file=sys.stderr)
        return 0  # o build continua; a app diz que os dados não estão disponíveis
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{stats['commits_ai']} de {stats['commits_total']} commits com IA -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
