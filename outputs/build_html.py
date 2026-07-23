import re
import markdown
import pathlib

SRC = "/sessions/friendly-funny-cannon/mnt/uploads/ded674ed-f4e5-49b5-b121-e3419b89652c-1784806297378_HOW_IT_WORKS.md"
MERMAID_JS = pathlib.Path(
    "/sessions/friendly-funny-cannon/mnt/outputs/node_modules/mermaid/dist/mermaid.min.js"
).read_text()

text = pathlib.Path(SRC).read_text()

# Extract mermaid code blocks and replace with placeholder divs
mermaid_blocks = []


def stash_mermaid(m):
    mermaid_blocks.append(m.group(1))
    return f"\n@@MERMAID{len(mermaid_blocks) - 1}@@\n"


text = re.sub(r"```mermaid\n(.*?)```", stash_mermaid, text, flags=re.DOTALL)

html_body = markdown.markdown(
    text,
    extensions=["tables", "fenced_code", "codehilite", "toc", "sane_lists"],
    extension_configs={"codehilite": {"guess_lang": False, "noclasses": True}},
)

# Restore mermaid blocks as <div class="mermaid">
for i, block in enumerate(mermaid_blocks):
    div = f'<div class="mermaid">\n{block}\n</div>'
    html_body = html_body.replace(f"<p>@@MERMAID{i}@@</p>", div)
    html_body = html_body.replace(f"@@MERMAID{i}@@", div)

CSS = """
* { box-sizing: border-box; }
body { font-family: -apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
  color: #1f2328; line-height: 1.6; max-width: 820px; margin: 0 auto; padding: 32px 40px;
  font-size: 14px; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
h1 { font-size: 26px; border-bottom: 2px solid #d0d7de; padding-bottom: 10px; margin-top: 0; }
h2 { font-size: 20px; border-bottom: 1px solid #d0d7de; padding-bottom: 6px; margin-top: 32px; }
h3 { font-size: 16px; margin-top: 24px; }
h1,h2,h3 { color: #0d1117; font-weight: 650; }
a { color: #0969da; text-decoration: none; }
code { background: #eff1f3; padding: 2px 5px; border-radius: 5px; font-size: 12.5px;
  font-family: 'SF Mono', 'Menlo', Consolas, monospace; color: #24292f; }
pre { background: #f6f8fa; border: 1px solid #d0d7de; border-radius: 8px; padding: 14px 16px;
  overflow-x: auto; font-size: 12.5px; line-height: 1.5; }
pre code { background: none; padding: 0; font-size: 12.5px; }
table { border-collapse: collapse; width: 100%; margin: 16px 0; font-size: 13px; }
th, td { border: 1px solid #d0d7de; padding: 8px 12px; text-align: left; vertical-align: top; }
th { background: #f6f8fa; font-weight: 600; }
tr:nth-child(even) td { background: #fafbfc; }
hr { border: none; border-top: 1px solid #d0d7de; margin: 28px 0; }
ul, ol { padding-left: 26px; }
li { margin: 4px 0; }
blockquote { border-left: 4px solid #d0d7de; margin: 0; padding: 0 16px; color: #57606a; }
.mermaid { text-align: center; margin: 24px 0; page-break-inside: avoid; }
.mermaid svg { max-width: 100%; height: auto; }
"""

html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><style>{CSS}</style></head>
<body>
{html_body}
<script>{MERMAID_JS}</script>
<script>
mermaid.initialize({{ startOnLoad: false, theme: 'default', securityLevel: 'loose',
  sequence: {{ useMaxWidth: true }} }});
window.renderMermaid = async () => {{ await mermaid.run(); return true; }};
</script>
</body></html>"""

pathlib.Path(
    "/sessions/friendly-funny-cannon/mnt/outputs/HOW_IT_WORKS.html"
).write_text(html)
print("wrote HTML, mermaid blocks:", len(mermaid_blocks))
