"""One command that rebuilds everything and checks that it works. Exit code 0 = every check passed.

  python tools/see_it_run.py              all checks, including the page in Chromium (needs Playwright)
  python tools/see_it_run.py --no-browser everything except the page in Chromium

Power BI Desktop itself cannot be run here (it is a Windows program); the DAX is checked through the Python
and JavaScript copies of the same measures, and BUILD_STEPS.md step 9 compares Power BI with the same values.
"""
import csv
import functools
import http.server
import pathlib
import subprocess
import sys
import threading
import time

# Windows: npm and npx are .cmd files that subprocess finds only by full path, and program
# output is UTF-8 while Python reads it as the Windows code page by default.
if sys.platform == "win32":
    import shutil as _shutil
    _subprocess_run = subprocess.run
    _subprocess_popen = subprocess.Popen

    def _win_args(cmd, kw):
        if isinstance(cmd, (list, tuple)) and cmd and not kw.get("shell"):
            found = _shutil.which(str(cmd[0]))
            if found:
                cmd = [found, *cmd[1:]]
        if kw.get("text") or kw.get("universal_newlines"):
            kw.setdefault("encoding", "utf-8")
            kw.setdefault("errors", "replace")
        return cmd, kw

    def _run(cmd, *args, **kw):
        cmd, kw = _win_args(cmd, kw)
        return _subprocess_run(cmd, *args, **kw)

    class _Popen(_subprocess_popen):
        def __init__(self, cmd, *args, **kw):
            cmd, kw = _win_args(cmd, kw)
            super().__init__(cmd, *args, **kw)

    subprocess.run = _run
    subprocess.Popen = _Popen


ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
results = []


def check(name, ok, detail=""):
    results.append(ok)
    print(f"{'ok  ' if ok else 'FAIL'} {name}" + (f"  ({detail})" if detail else ""), flush=True)
    return ok


def run(cmd):
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    return p.returncode, (p.stdout + p.stderr).strip()


def expected_lookup():
    with open(ROOT / "powerbi" / "expected_values.csv", encoding="utf-8") as f:
        return {(r["Context"], r["Measure"], r["Visual row"]): r["Expected value"] for r in csv.DictReader(f)}


def browser_checks(expected):
    from playwright.sync_api import sync_playwright

    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *args):
            pass

    handler = functools.partial(Quiet, directory=str(ROOT / "site"))
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    threading.Thread(target=server.serve_forever, daemon=True).start()
    errors = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            page = browser.new_page(viewport={"width": 1280, "height": 800})
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            t0 = time.perf_counter()
            page.goto(f"http://127.0.0.1:{port}/index.html")
            page.wait_for_selector("body[data-ready=yes]", timeout=15000)
            check("page loads the data model", True, f"{time.perf_counter() - t0:.2f} s, "
                  f"{page.locator('body').get_attribute('data-postings')} postings in view")

            def card(name):
                return page.locator(f'.card[data-measure="{name}"] .v').inner_text()

            def measure(name):
                return page.evaluate(f"window.__dashboard.out[{name!r}]")

            cases = [
                ("No role", "", {}),
                ("Role: Chile Only", "Chile Only", {}),
                ("Role: Country Manager, user analyst.andes@example.com", "Country Manager|analyst.andes@example.com", {}),
                ("Role: Chile Only, slicer Seniority = junior", "Chile Only", {"seniority": "junior"}),
                ("Role: Country Manager, user nobody@example.com", "Country Manager|nobody@example.com", {}),
            ]
            for label, role, slicers in cases:
                page.click("#reset")
                page.select_option("#role", role)
                for k, v in slicers.items():
                    page.select_option(f"#{k}", v)
                wrong = []
                for m in ("Postings", "Companies Hiring", "Median Salary USD", "Salary P25 USD", "Salary P75 USD",
                          "Postings Published Last 30 Days", "Top Skill", "Salary Disclosure %"):
                    want = expected[(label, m, "")]
                    got = measure(m)
                    got_s = "(blank)" if got is None else (f"{got:.6f}".rstrip("0").rstrip(".") if isinstance(got, float) else str(got))
                    if got_s != want:
                        wrong.append(f"{m}: page {got_s}, expected {want}")
                shown = card("Postings")
                want_card = expected[(label, "Postings", "")]
                if want_card != "(blank)" and shown != f"{int(want_card):,}":
                    wrong.append(f"Postings card shows {shown}")
                check(f"page equals expected values: {label}", not wrong, "; ".join(wrong) or f"Postings card {shown}")

            page.click("#reset")
            page.click('rect[data-skill="Python"]')
            detail = page.locator("#skill-detail").inner_text()
            check("clicking a skill bar shows its salary", detail.startswith("Python: rank 1"), detail)
            bars = page.locator("#skills rect.bar").count()
            check("skills chart draws the top 15", bars == 15, f"{bars} bars")
            rows = page.locator("#premium tbody tr").count()
            check("premium table lists skills with 10 or more salaried postings", rows > 0, f"{rows} rows")
            text = page.locator("#which").inner_text()
            check("page says it is the browser copy and where the Power BI parts are",
                  "Browser copy" in text and "powerbi/" in text)
            check("no script errors on the page", not errors, "; ".join(errors[:3]))
            browser.close()
    finally:
        server.shutdown()


def main():
    no_browser = "--no-browser" in sys.argv
    code, out = run([sys.executable, "-m", "jobmarket.clean"])
    check("clean.py rebuilds the model from the raw snapshot", code == 0, out.splitlines()[0] if out else "")
    before = (ROOT / "powerbi" / "expected_values.csv").read_bytes()
    code, out = run([sys.executable, "-m", "jobmarket.reference"])
    after = (ROOT / "powerbi" / "expected_values.csv").read_bytes()
    check("reference.py writes the same expected values as committed", code == 0 and before == after, out)
    code, out = run([sys.executable, "-m", "pytest", "-q"])
    check("Python tests", code == 0, out.splitlines()[-1] if out else "")
    code, out = run(["node", "--test", "tests/measures.test.mjs"])
    line = next((l for l in out.splitlines() if "expected values equal" in l), out.splitlines()[-1] if out else "")
    check("browser measures equal the Python reference (Node)", code == 0, line.strip("# \\"))
    code, out = run(["node", "--check", "site/app.js"])
    check("site/app.js parses", code == 0, out)
    if no_browser:
        print("skip the page in Chromium (--no-browser)")
    else:
        try:
            browser_checks(expected_lookup())
        except ImportError:
            check("Playwright installed (pip install playwright && python -m playwright install chromium)", False)
    print(f"\n{sum(results)} of {len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
