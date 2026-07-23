from playwright.sync_api import sync_playwright
import pathlib

HTML = (
    pathlib.Path("/sessions/friendly-funny-cannon/mnt/outputs/HOW_IT_WORKS.html")
    .resolve()
    .as_uri()
)
OUT = "/sessions/friendly-funny-cannon/mnt/outputs/HOW_IT_WORKS.pdf"

with sync_playwright() as p:
    browser = p.chromium.launch()
    page = browser.new_page()
    page.goto(HTML, wait_until="networkidle")
    page.evaluate("() => window.renderMermaid()")
    page.wait_for_selector(".mermaid svg", timeout=15000)
    page.wait_for_timeout(500)
    page.pdf(
        path=OUT,
        format="A4",
        print_background=True,
        margin={"top": "14mm", "bottom": "16mm", "left": "12mm", "right": "12mm"},
        display_header_footer=True,
        header_template="<div></div>",
        footer_template='<div style="font-size:8px;color:#8b949e;width:100%;text-align:center;">'
        '<span class="pageNumber"></span> / <span class="totalPages"></span></div>',
    )
    browser.close()
print("PDF written:", OUT)
