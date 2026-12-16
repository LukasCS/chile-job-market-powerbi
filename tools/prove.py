"""Re-measures every number the README states and prints it with the source. Exit code 0 = all match.

python tools/prove.py
"""
import json
import pathlib
import subprocess
import sys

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

from jobmarket import clean, reference  # noqa: E402

README_NUMBERS = {
    "postings": 596, "companies": 151, "skills": 981, "bridge rows": 4693, "postings with salary": 216,
    "median salary USD": 2500, "P25 USD": 2000, "P75 USD": 3750,
    "median junior": 1350, "median semi senior": 2150, "median senior": 3350, "median lead": 4450,
    "Chile Only postings": 480, "analyst.andes postings": 24, "expected values": 762, "DAX measures": 22,
}


def main():
    tables = clean.build(clean.read_raw())
    postings, users, skills = reference.load()
    out = reference.measures(postings, users, skills)
    measured = {
        "postings": len(tables["FactPosting"]),
        "companies": len(tables["DimCompany"]),
        "skills": len(tables["DimSkill"]),
        "bridge rows": len(tables["BridgePostingSkill"]),
        "postings with salary": out["Postings With Salary"],
        "median salary USD": out["Median Salary USD"],
        "P25 USD": out["Salary P25 USD"],
        "P75 USD": out["Salary P75 USD"],
        "median junior": out["seniority"]["junior"]["Median Salary USD"],
        "median semi senior": out["seniority"]["semi senior"]["Median Salary USD"],
        "median senior": out["seniority"]["senior"]["Median Salary USD"],
        "median lead": out["seniority"]["lead"]["Median Salary USD"],
        "Chile Only postings": reference.measures(postings, users, skills, role="Chile Only")["Postings"],
        "analyst.andes postings": reference.measures(postings, users, skills, role="Country Manager",
                                                     user="analyst.andes@example.com")["Postings"],
        "expected values": len(reference.expected_rows()),
        "DAX measures": sum(1 for line in (ROOT / "powerbi" / "measures.dax").read_text().splitlines()
                            if line.endswith(" =") and not line.startswith(("VAR", " ", "/"))),
    }
    node = subprocess.run(["node", "--test", "tests/measures.test.mjs"], cwd=ROOT, capture_output=True, text=True)
    measured_ok = node.returncode == 0
    bad = 0
    for k, want in README_NUMBERS.items():
        got = measured[k]
        ok = got == want
        bad += not ok
        print(f"{'ok  ' if ok else 'DIFF'} {k:24s} README {want!s:>8}  measured {got!s:>8}")
    print(f"{'ok  ' if measured_ok else 'FAIL'} browser measures equal the Python reference on all expected values (Node)")
    (ROOT / "tools" / "prove-result.json").write_text(json.dumps(measured, indent=2))
    return 0 if bad == 0 and measured_ok else 1


if __name__ == "__main__":
    sys.exit(main())
