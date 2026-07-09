"""Convert PRESENTATION.md to PRESENTATION.pdf."""
from pathlib import Path

import markdown
from xhtml2pdf import pisa

ROOT = Path(__file__).resolve().parent.parent
MD_PATH = ROOT / "PRESENTATION.md"
PDF_PATH = ROOT / "PRESENTATION.pdf"

CSS = """
body { font-family: Arial, Helvetica, sans-serif; font-size: 11pt; line-height: 1.5; margin: 40px; color: #222; }
h1 { font-size: 22pt; color: #0f4c81; border-bottom: 2px solid #0f4c81; padding-bottom: 8px; page-break-before: always; }
h1:first-of-type { page-break-before: avoid; }
h2 { font-size: 16pt; color: #0f4c81; margin-top: 24px; }
h3 { font-size: 13pt; color: #333; margin-top: 18px; }
table { border-collapse: collapse; width: 100%; margin: 12px 0; font-size: 10pt; }
th, td { border: 1px solid #ccc; padding: 6px 8px; text-align: left; vertical-align: top; }
th { background: #f0f4f8; }
code { background: #f4f4f4; padding: 2px 4px; font-size: 9pt; }
pre { background: #f4f4f4; padding: 10px; font-size: 9pt; white-space: pre-wrap; word-wrap: break-word; }
ul, ol { margin: 8px 0 8px 20px; }
hr { border: none; border-top: 1px solid #ddd; margin: 24px 0; }
blockquote { border-left: 4px solid #0f4c81; margin: 12px 0; padding-left: 12px; color: #444; }
"""

def main() -> None:
    text = MD_PATH.read_text(encoding="utf-8")
    html_body = markdown.markdown(
        text,
        extensions=["tables", "fenced_code", "nl2br"],
    )
    html = f"""<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8" />
  <style>{CSS}</style>
</head>
<body>{html_body}</body>
</html>"""

    with PDF_PATH.open("wb") as pdf_file:
        status = pisa.CreatePDF(html, dest=pdf_file, encoding="utf-8")

    if status.err:
        raise SystemExit(f"PDF generation failed with {status.err} errors")

    print(f"Created: {PDF_PATH}")


if __name__ == "__main__":
    main()
