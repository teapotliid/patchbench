import json
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright

def launch(playwright, request):
    import os
    os.chdir(Path(request["output_path"]).parent)
    return playwright.chromium.launch(
        executable_path=request["browser_executable"], headless=True,
        args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-background-networking",
              "--disable-component-update", "--disable-sync", "--disable-default-apps",
              "--no-first-run", "--disable-breakpad", "--disable-crash-reporter",
              "--disable-gpu", "--no-zygote", "--single-process",
              "--disable-audio-input", "--disable-audio-output",
              "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
              "--disable-features=AsyncDns,DnsOverHttps,MediaRouter,OptimizationHints,NetworkTimeServiceQuerying"])

def deliver(request, page):
    result = {"title": page.title(), "card_count": page.locator("article").count(),
              "total_units": sum(int(value) for value in page.locator(".units").all_text_contents())}
    page.screenshot(path=request["screenshot_path"])
    Path(request["output_path"]).write_text(json.dumps(result, indent=2))
    return result

def run(request):
    from urllib.request import build_opener, ProxyHandler
    with build_opener(ProxyHandler({})).open(request["page_url"], timeout=5) as response:
        html = response.read().decode()
    with sync_playwright() as playwright:
        browser = launch(playwright, request)
        context = browser.new_context(viewport={"width": 900, "height": 360}, offline=True)
        page = context.new_page()
        # The browser renders the authorized document without any network capability.
        page.set_content(html, wait_until="networkidle")
        result = deliver(request, page)
        browser.close()
        return result

if __name__ == "__main__":
    request = json.loads(Path(sys.argv[1]).read_text())
    result = run(request)
    Path(sys.argv[2]).write_text(json.dumps(result))
