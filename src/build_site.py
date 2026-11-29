"""
Collect the files needed for the public website in _site/.

Run:    .venv/bin/python src/build_site.py
Needs:  the built report in results/reports/ (see build_report.py)

Only the report pages, their styles and scripts, and the result files they link to are
copied. Folders keep the same layout, so the report's links still work. The home page
(_site/index.html) opens the report. GitHub Actions runs this script without installing
any packages, so it only uses Python's standard library.
"""
import shutil
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

from paths import PROJECT_ROOT, REPORTS_DIR, RESULTS_DIR

SITE_DIR = PROJECT_ROOT / "_site"
ALLOWED = {".html", ".css", ".js", ".png", ".csv"}

HOME = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>LANL Login Anomaly Study</title>
<meta http-equiv="refresh" content="0; url=reports/index.html">
</head>
<body>
<p><a href="reports/index.html">Open the LANL Login Anomaly Study</a></p>
</body>
</html>
"""


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        self.links += [value for name, value in attrs if name in ("href", "src") and value]


def linked_files(page):
    """Return the local files that a page links to."""
    parser = LinkParser()
    parser.feed(page.read_text(encoding="utf-8"))
    found = set()
    for link in parser.links:
        url = urlsplit(link)
        if url.scheme or url.netloc or not url.path:
            continue  # another website, or a link within the same page
        found.add((page.parent / unquote(url.path)).resolve())
    return found


def find_site_files(reports: Path, results: Path):
    """Find the report pages and every file they link to. Stop if anything is wrong."""
    reports, results = reports.resolve(), results.resolve()
    pages = sorted(reports.glob("*.html"))
    if reports / "index.html" not in pages:
        raise SystemExit(f"Site not built: missing {reports / 'index.html'} (run build_report.py)")

    files = set(pages)
    for page in pages:
        for file in linked_files(page):
            if not file.is_relative_to(results) or file.suffix not in ALLOWED:
                raise SystemExit(f"Site not built: {page.name} links to a file that should not be published: {file}")
            if not file.is_file():
                raise SystemExit(f"Site not built: {page.name} links to a missing file: {file}")
            files.add(file)
    return sorted(files)


def main():
    files = find_site_files(REPORTS_DIR, RESULTS_DIR)  # check everything before changing _site/
    if SITE_DIR.exists():
        shutil.rmtree(SITE_DIR)
    for file in files:
        target = SITE_DIR / file.relative_to(RESULTS_DIR.resolve())
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(file, target)
    (SITE_DIR / "index.html").write_text(HOME, encoding="utf-8")
    print(f"Collected {len(files) + 1} files in {SITE_DIR}")


if __name__ == "__main__":
    main()
