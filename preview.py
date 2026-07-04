"""
Markdown Preview - Markdown dosyasını tarayıcıda HTML olarak önizler.
Dosya değişikliklerini izleyerek otomatik yeniden yükler.

Kullanım:
    python preview.py README.md
    python preview.py README.md --port 8765
    python preview.py README.md --no-open    # tarayıcıyı otomatik açma
"""

import argparse
import http.server
import re
import sys
import threading
import webbrowser
from pathlib import Path


def md_to_html(text: str) -> str:
    """Temel Markdown → HTML dönüşümü (sıfırdan implementasyon,
    harici kütüphane kullanılmaz). Başlıklar, kalın/italik,
    kod blokları, satır içi kod, listeler ve linkler desteklenir."""

    lines = text.split("\n")
    html_lines = []
    in_code_block = False
    in_ul = False

    def close_list():
        nonlocal in_ul
        if in_ul:
            html_lines.append("</ul>")
            in_ul = False

    def inline(line: str) -> str:
        # Kalın
        line = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", line)
        # İtalik
        line = re.sub(r"\*(.+?)\*", r"<em>\1</em>", line)
        # Satır içi kod
        line = re.sub(r"`(.+?)`", r"<code>\1</code>", line)
        # Link
        line = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', line)
        return line

    for line in lines:
        stripped = line.rstrip()

        if stripped.startswith("```"):
            close_list()
            if in_code_block:
                html_lines.append("</code></pre>")
                in_code_block = False
            else:
                lang = stripped[3:].strip()
                html_lines.append(f'<pre><code class="language-{lang}">')
                in_code_block = True
            continue

        if in_code_block:
            html_lines.append(stripped.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
            continue

        if not stripped:
            close_list()
            html_lines.append("<br>")
            continue

        m = re.match(r"^(#{1,6})\s+(.+)", stripped)
        if m:
            close_list()
            level = len(m.group(1))
            html_lines.append(f"<h{level}>{inline(m.group(2))}</h{level}>")
            continue

        if re.match(r"^[-*]\s+", stripped):
            if not in_ul:
                html_lines.append("<ul>")
                in_ul = True
            content = re.sub(r"^[-*]\s+", "", stripped)
            html_lines.append(f"<li>{inline(content)}</li>")
            continue

        if re.match(r"^---+$", stripped):
            close_list()
            html_lines.append("<hr>")
            continue

        close_list()
        html_lines.append(f"<p>{inline(stripped)}</p>")

    close_list()
    return "\n".join(html_lines)


HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="tr">
<head>
<meta charset="UTF-8">
<title>{title}</title>
<style>
  body {{ max-width: 860px; margin: 40px auto; padding: 0 24px;
         font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
         line-height: 1.7; color: #24292e; background: #fff; }}
  h1,h2,h3,h4,h5,h6 {{ margin-top: 1.4em; border-bottom: 1px solid #eee; padding-bottom: 0.3em; }}
  code {{ background: #f6f8fa; padding: 2px 6px; border-radius: 4px; font-size: 87%; }}
  pre {{ background: #f6f8fa; padding: 16px; border-radius: 6px; overflow-x: auto; }}
  pre code {{ background: none; padding: 0; }}
  a {{ color: #0366d6; text-decoration: none; }}
  a:hover {{ text-decoration: underline; }}
  hr {{ border: none; border-top: 1px solid #eee; margin: 24px 0; }}
  blockquote {{ border-left: 4px solid #dfe2e5; margin: 0; padding: 0 16px; color: #6a737d; }}
  ul {{ padding-left: 2em; }}
  li {{ margin: 4px 0; }}
  .reload-bar {{ position: fixed; top: 0; right: 0; background: #2ea44f;
                 color: white; padding: 4px 12px; font-size: 12px; border-radius: 0 0 0 6px; }}
</style>
<script>
setTimeout(() => location.reload(), 2000);
</script>
</head>
<body>
<div class="reload-bar">Otomatik yenileme aktif</div>
{content}
</body>
</html>"""


class MarkdownHandler(http.server.BaseHTTPRequestHandler):
    def __init__(self, md_file, *args, **kwargs):
        self.md_file = md_file
        super().__init__(*args, **kwargs)

    def do_GET(self):
        try:
            md_content = self.md_file.read_text(encoding="utf-8")
        except Exception as e:
            md_content = f"Hata: {e}"

        html_body = md_to_html(md_content)
        html = HTML_TEMPLATE.format(title=self.md_file.name, content=html_body)
        body = html.encode("utf-8")

        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        pass  # Konsol loglarını sustur


def main():
    parser = argparse.ArgumentParser(description="Markdown dosyasını tarayıcıda önizler")
    parser.add_argument("file", help="Markdown dosyası")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-open", action="store_true", help="Tarayıcıyı otomatik açma")
    args = parser.parse_args()

    md_file = Path(args.file)
    if not md_file.is_file():
        print(f"Hata: '{md_file}' bulunamadı.")
        sys.exit(1)

    import functools
    handler = functools.partial(MarkdownHandler, md_file)

    server = http.server.HTTPServer(("localhost", args.port), handler)
    url = f"http://localhost:{args.port}"

    print(f"📄 Markdown Preview — {md_file.name}")
    print(f"Tarayıcıda: {url}")
    print("Durdurmak için Ctrl+C\n")

    if not args.no_open:
        threading.Timer(0.5, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nSunucu durduruldu.")


if __name__ == "__main__":
    main()
