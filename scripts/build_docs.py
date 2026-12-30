"""Render the authored Markdown subset into static offline HTML (stdlib only).
No user-supplied content, raw HTML, external scripts or network resources.
Run from any directory: python scripts/build_docs.py
"""
from html import escape
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1] / "docs" / "project"
FILES = sorted(ROOT.glob("[0-9][0-9]-*.md"))
SLUGS = {p.stem: p.read_text(encoding="utf-8").splitlines()[0][2:] for p in FILES}

def inline(s):
    # Escape everything, then render only inline code and bold markup.
    s = escape(s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    return re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)

def cells(line):
    return [inline(x.strip()) for x in line.strip("|").split("|")]

def render(text):
    lines = text.splitlines()
    out, i = [], 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
        elif line.startswith("```"):
            i += 1
            code = []
            while i < len(lines) and not lines[i].startswith("```"):
                code.append(lines[i]); i += 1
            if i == len(lines):
                raise ValueError("Unclosed fenced code")
            out.append("<pre><code>" + escape("\n".join(code)) + "</code></pre>")
            i += 1
        elif line.startswith("|"):
            headers = cells(line)
            i += 1
            if i >= len(lines) or not re.fullmatch(r"[|\-: ]+", lines[i]):
                raise ValueError("Missing table divider")
            i += 1
            out.append('<div class="table-wrap"><table><thead><tr>' + "".join('<th scope="col">'+x+"</th>" for x in headers) + "</tr></thead><tbody>")
            while i < len(lines) and lines[i].startswith("|"):
                row = cells(lines[i])
                if len(row) != len(headers):
                    raise ValueError("Invalid table row")
                out.append("<tr>" + "".join("<td>"+x+"</td>" for x in row) + "</tr>")
                i += 1
            out.append("</tbody></table></div>")
        elif line.startswith("- "):
            out.append("<ul>")
            while i < len(lines) and lines[i].startswith("- "):
                out.append("<li>"+inline(lines[i][2:])+"</li>"); i += 1
            out.append("</ul>")
        elif line.startswith("#"):
            m = re.fullmatch(r"(#{1,3}) (.+)", line)
            if not m:
                raise ValueError("Unsupported heading")
            level = len(m[1])+1
            out.append(f"<h{level}>"+inline(m[2])+f"</h{level}>"); i += 1
        elif line.startswith("!["):
            m = re.fullmatch(r"!\[([^\]]+)\]\(([a-z-]+\.svg)\)", line)
            if not m or not (ROOT / m[2]).is_file():
                raise ValueError("Invalid diagram")
            name = escape(m[2],quote=True)
            out.append(f'<figure><a href="/docs/{name}" target="_blank" rel="noopener"><img src="/docs/{name}" alt="{escape(m[1],quote=True)}"></a><figcaption>{escape(m[1])} — abrir diagrama em tamanho integral.</figcaption></figure>')
            i += 1
        else:
            out.append("<p>"+inline(line)+"</p>"); i += 1
    return "\n".join(out)

def build():
    nav = "".join(f'<a href="#{escape(key)}">{escape(label)}</a>' for key,label in SLUGS.items())
    articles = "\n".join(f'<article id="{p.stem}">{render(p.read_text(encoding="utf-8"))}<a class="toplink" href="#top">Voltar ao índice</a></article>' for p in FILES)
    return f"""<!doctype html>
<html lang="pt-PT"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>CCM Lab — Documentação</title><link rel="stylesheet" href="/static/style.css"></head>
<body id="top"><header class="topbar"><div class="brand"><div class="brandmark" aria-hidden="true">C</div><div><strong>CCM Lab</strong><small>Documentação técnica</small></div></div><div class="top-status"><span class="simulation">Ambiente fictício</span><a href="/">Abrir aplicação</a></div></header>
<div class="docs-layout"><aside class="sidebar"><nav aria-label="Índice da documentação">{nav}</nav><div class="sidebar-bottom">Fase 7.1B · Laboratório independente</div></aside>
<main class="docs-content"><h1>Documentação do projeto</h1><p>Requisitos, arquitetura, instalação e demonstração técnica.</p>{articles}<footer>CCM Lab · Sem dados ou pagamentos reais.</footer></main></div></body></html>
"""

if __name__ == "__main__":
    (ROOT / "index.html").write_text(build(), encoding="utf-8")
