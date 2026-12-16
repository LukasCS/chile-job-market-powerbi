"""Takes the 1280x800 screenshots in shots/ from the real page in Chromium. Needs Playwright."""
import functools
import http.server
import pathlib
import threading

from playwright.sync_api import sync_playwright

ROOT = pathlib.Path(__file__).resolve().parent.parent


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def main():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(ROOT / "site")))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}/index.html"
    out = ROOT / "shots"
    out.mkdir(exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        page.goto(url)
        page.wait_for_selector("body[data-ready=yes]")
        page.screenshot(path=out / "dashboard-1.png")
        page.click('rect[data-skill="TypeScript"]')
        page.locator("#skills-panel").scroll_into_view_if_needed()
        page.evaluate("window.scrollTo(0, document.querySelector('.grid').offsetTop - 10)")
        page.screenshot(path=out / "dashboard-2.png")
        page.click("#reset")
        page.select_option("#role", "Country Manager|analyst.andes@example.com")
        page.evaluate("window.scrollTo(0, 0)")
        page.screenshot(path=out / "dashboard-3.png")
        page.click("#reset")
        page.select_option("#role", "Chile Only")
        page.select_option("#seniority", "senior")
        page.evaluate("window.scrollTo(0, document.querySelector('#premium').offsetTop - 60)")
        page.screenshot(path=out / "dashboard-4.png")
        browser.close()
    server.shutdown()
    print("wrote", ", ".join(sorted(p.name for p in out.glob("dashboard-*.png"))))


if __name__ == "__main__":
    main()
