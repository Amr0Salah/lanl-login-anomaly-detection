"""
Build the multi-page HTML report in results/reports/.

Edit:   src/report/content.html (text), layout.html (page layout), report.css, report.js
Run:    .venv/bin/python src/build_report.py
Needs:  the saved files in results/ and the .parquet file from preprocess_lanl.py

Most tables, the figures, and the login, v1-v3 detection and alert charts are filled in from
saved files. Numbers in the text, captions and the remaining tables and charts (including the
ALS, GRU and second UEBA performance results) are written by hand in content.html.
Check them whenever the results change.
"""
import html
import json
import re
import shutil

import matplotlib.image as mpimg
import pandas as pd

from paths import LANL_PARQUET, PROJECT_ROOT, REPORTS_DIR, RESULTS_DIR

SOURCE = PROJECT_ROOT / "src" / "report"
SITE = "LANL Login Anomaly Study"

# section id in content.html, page file, menu title, menu group
PAGES = [
    ("summary", "index.html", "Main findings", "Overview"),
    ("data", "data.html", "Data and method", "Overview"),
    ("time", "time.html", "Activity over time", "Data analysis"),
    ("users", "users.html", "Users", "Data analysis"),
    ("computers", "computers.html", "Computers", "Data analysis"),
    ("pairs", "pairs.html", "User-computer pairs", "Data analysis"),
    ("features", "features.html", "Exploratory features", "Data analysis"),
    ("screening", "screening.html", "First checks for unusual activity", "Investigations"),
    ("cases", "investigations.html", "Account investigations", "Investigations"),
    ("model", "model.html", "Anomaly model", "Detection"),
    ("results", "results.html", "Detection results", "Detection"),
    ("alerts", "alerts.html", "Alerts in the original data", "Detection"),
    ("experiments", "experiments.html", "Additional experiments", "Detection"),
    ("limits", "limitations.html", "Limitations", "Conclusions"),
    ("next", "conclusion.html", "Conclusion and next steps", "Conclusions"),
    ("files", "references.html", "Files and references", "Conclusions"),
]

INTRO = """<header class="intro">
  <div class="eyebrow">Security analytics · LANL login data</div>
  <h1>LANL Login Anomaly Study</h1>
  <p class="lede">What can 67 million logins show about unusual account activity? This report covers the data, four account investigations, the chosen anomaly detector and three additional experiments.</p>
  <div class="callout"><b>This is a research prototype.</b> The data has no attack labels, so detection was tested with simulated attacks. No account is confirmed as malicious, and performance on real attacks is unknown.</div>
</header>"""
NOTICE = ('<p class="notice"><b>Research prototype:</b> detection was tested with simulated attacks, and no account is '
          'confirmed as malicious. <b>Days are numbered {days}.</b> '
          '<a href="#how-days-are-numbered">How days are numbered</a></p>')

# ------------------------------------------------------------ tables from saved results
LABELS = {
    "user": "User", "day": "Day", "hour": "Hour", "events": "Logins",
    "distinct_computers": "Computers", "active_days": "Active days", "distinct_users": "Users",
    "new_computers": "New computers", "computers_that_day": "Computers that day", "usual_avg": "User's average",
    "z": "Standard deviations above average", "computers_in_hour": "Computers", "night_share": "Share in quiet hours",
    "computers": "Computers", "% computers": "% of computers", "% events": "% of logins",
    "mean": "Mean", "50%": "Median", "90%": "90th percentile", "99%": "99th percentile", "max": "Maximum",
    "score": "Score", "anomaly_score": "Score", "n_events": "Logins", "n_computers": "Computers",
    "n_new_computers": "New computers", "frac_off_hours": "Off-hours share", "affinity_min": "Lowest affinity",
    "rare_computers": "Rare computers", "new_single_touch": "New with 1–2 logins",
    "new_to_network": "New to the network", "new_unmanaged": "No earlier routine access",
}


def check(condition, message):
    if not condition:
        raise SystemExit(f"Report not built: {message}")


def format_cell(value):
    """Return (text, is_number)."""
    s = str(value).strip()
    try:
        x = float(s)
    except ValueError:
        return html.escape(s), s.endswith("%")
    if "e+" in s or abs(x) >= 1000:
        return f"{x:,.0f}", True
    return s, True


def make_table(head, rows, first="", tall=False):
    head = [first if (i == 0 and not h) else LABELS.get(h, h) for i, h in enumerate(head)]
    cells = [[format_cell(v) for v in row] for row in rows]
    cls = [' class="n"' if all(row[i][1] for row in cells) else "" for i in range(len(head))]
    th = "".join(f"<th{c}>{html.escape(h)}</th>" for c, h in zip(cls, head))
    trs = "\n".join("<tr>" + "".join(f"<td{c}>{v}</td>" for c, (v, _) in zip(cls, row)) + "</tr>" for row in cells)
    box = 'class="tbl tall" tabindex="0" role="region" aria-label="Table"' if tall else 'class="tbl"'
    return f"<div {box}><table><thead><tr>{th}</tr></thead><tbody>\n{trs}\n</tbody></table></div>"


def read_md_table(file, marker):
    """Read the first Markdown table after the line containing marker."""
    path = RESULTS_DIR / file
    check(path.exists(), f"missing {path}")
    lines = path.read_text().splitlines()
    start = next((i for i, line in enumerate(lines) if marker in line), None)
    check(start is not None, f'"{marker}" not found in {path}')
    first = next((i for i in range(start, len(lines)) if lines[i].startswith("|")), None)
    check(first is not None, f'no table after "{marker}" in {path}')

    def split(line):
        return [c.strip() for c in line.strip()[1:-1].split("|")]

    head, rows = split(lines[first]), []
    for line in lines[first + 2:]:
        if not line.startswith("|"):
            break
        rows.append(split(line))
    check(rows and all(len(r) == len(head) for r in rows), f'unexpected table after "{marker}" in {path}')
    return head, rows


def read_csv(file):
    path = RESULTS_DIR / file
    check(path.exists(), f"missing {path}")
    return pd.read_csv(path)


def load_results():
    exploration = "exploration/report.md"
    features = "features/features_report.md"
    model = "anomaly_detection/ml_report.md"
    tables = {
        "users_computers": make_table(*read_md_table(exploration, "Top 10 users by distinct computers"), first="User"),
        "users_events": make_table(*read_md_table(exploration, "Top 10 users by event volume"), first="User"),
        "top_computers": make_table(*read_md_table(exploration, "Top 10 computers by distinct users"), first="Computer"),
        "bursts": make_table(*read_md_table(exploration, "Largest single-day bursts")),
        "spikes": make_table(*read_md_table(exploration, "Top 15 spikes")),
        "fanout": make_table(*read_md_table(exploration, "Top 15 user-hours")),
        "quiet": make_table(*read_md_table(exploration, "highest share of activity in quiet hours")),
        "feature_summary": make_table(*read_md_table(features, "Distribution of each engineered feature"),
                                      first="Feature", tall=True),
    }

    # Computer groups: the Markdown table rounds login totals, so use the exact ones
    head, rows = read_md_table(features, "Computer types by number of distinct users")
    computers = read_csv("exploration/computer_stats.csv")
    group = pd.cut(computers["distinct_users"], [0, 1, 9, 99, float("inf")], labels=False)
    logins, sizes = computers.groupby(group)["events"].sum(), group.value_counts()
    check([int(r[1]) for r in rows] == [sizes.get(i, 0) for i in range(4)],
          "computer groups differ between features_report.md and computer_stats.csv")
    names = ["1", "2–9", "10–99", "100 or more (hubs)"]
    tables["computer_types"] = make_table(
        ["Users per computer", *head[1:]],
        [[name, r[1], int(logins[i]), *r[3:]] for i, (name, r) in enumerate(zip(names, rows))])

    # v1-v3 detection results
    versions, limits = ("v1", "v2", "v3"), ("0.1", "0.5", "1.0")
    head, rows = read_md_table(model, "## Results: detection of planted attacks")
    detection = {r[0]: r[1:] for r in rows}
    attack_names = {
        "3 hosts": "3 computers", "5 hosts": "5 computers", "10 hosts": "10 computers", "20 hosts": "20 computers",
        "all ordinary": "All ordinary users", "10 hosts on routine admin": "Routine accounts (10 computers)",
    }
    check(set(detection) == set(attack_names) and head[1:] == [f"{v} @top{b}%" for v in versions for b in limits],
          "the detection table in ml_report.md has changed")
    tables["detection"] = make_table(
        ["Attack group", *[f"{v}, top {b.removesuffix('.0')}%" for v in versions for b in limits]],
        [[attack_names[k], *v] for k, v in detection.items()])

    def recall(key):
        return [[int(x.rstrip("%")) for x in detection[key][i:i + 3]] for i in (0, 3, 6)]

    # v1-v3 alerts on the original data
    head, rows = read_md_table(model, "## Results: noise in the real alert list")
    measures = {
        "alerts": "Alerts", "distinct users": "Different users", "alerts from U4075": "Alerts from U4075",
        "max alerts from one user": "Most alerts from one user",
        "alerts from repeat users (≥3 days)": "Alerts from users with at least 3 alert days",
        "alerts from routine accounts": "Alerts from routine accounts",
        "alerts with <2 new computers": "Alerts with fewer than 2 new computers",
    }
    check(head[1:] == list(measures) and [r[0][:2] for r in rows] == list(versions),
          "the alert table in ml_report.md has changed")
    tables["noise"] = make_table(
        ["Measure", *versions],
        [[name, *[r[i + 1] for r in rows]] for i, name in enumerate(measures.values())])

    alerts = read_csv("anomaly_detection/alerts_top0.1pct.csv")
    alert_days = alerts["day"].value_counts().reindex(range(18, 28), fill_value=0).tolist()
    check(sum(alert_days) == len(alerts), "v3 alerts include days outside 18–27")
    alerts.insert(0, "Rank", range(1, len(alerts) + 1))
    alerts["score"] = alerts["score"].map("{:.3f}".format)
    columns = ["Rank", "user", "day", "score", "events", "computers", "new_computers", "new_single_touch",
               "new_to_network", "new_unmanaged"]  # new_foreign is left out because of its known problem
    alert_rows = alerts[columns].astype(object).values.tolist()
    tables["alerts10"] = make_table(columns, alert_rows[:10])
    tables["alerts68"] = make_table(columns, alert_rows, tall=True)

    ueba = read_csv("additional_experiments/top_alerts_test_week.csv")
    ueba["anomaly_score"] = ueba["anomaly_score"].map("{:.3f}".format)
    tables["ueba20"] = make_table(list(ueba.columns), ueba.astype(object).values.tolist(), tall=True)

    # Login totals, without the final second (see "How days are numbered")
    check(LANL_PARQUET.exists(), f"missing {LANL_PARQUET} (run load_lanl.py, then preprocess_lanl.py)")
    t = pd.read_parquet(LANL_PARQUET, columns=["time"])["time"]
    t = t[t < 28 * 86400]
    chart_values = {
        "days": (t // 86400).value_counts().sort_index().div(1e6).round(2).tolist(),
        "hours": ((t // 3600) % 24).value_counts().sort_index().div(1e6).round(2).tolist(),
        "alert_days": alert_days,
        "ordinary": recall("all ordinary"),
        "routine": recall("10 hosts on routine admin"),
    }
    check(len(chart_values["days"]) == 28 and len(chart_values["hours"]) == 24, "unexpected number of days or hours")
    return tables, chart_values


# ------------------------------------------------------------ content -> pages
def fill(text, tables, chart_values):
    number = 0

    def figure(match):
        nonlocal number
        number += 1
        parts = match.group(2).split("|")
        check(len(parts) == 4, f"a figure needs path|title|alt text|caption: {match.group(2)[:60]}")
        path, title, alt, caption = parts
        check((RESULTS_DIR / path).exists(), f"missing {RESULTS_DIR / path}")
        height, width = mpimg.imread(RESULTS_DIR / path).shape[:2]
        cls = ' class="narrow"' if match.group(1) == "NARROW" else ""
        return (f'<figure{cls}><a href="../{path}"><img src="../{path}" width="{width}" height="{height}" '
                f'loading="lazy" alt="{html.escape(alt)}"></a>'
                f"<figcaption><b>Figure {number}. {title}.</b> {caption}</figcaption></figure>")

    def lookup(values, as_json=False):
        def replace(match):
            check(match.group(1) in values, f"unknown placeholder {match.group(0)}")
            value = values[match.group(1)]
            return json.dumps(value) if as_json else value
        return replace

    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"\{\{(FIG|NARROW):(.+?)\}\}", figure, text)
    text = re.sub(r"\{\{TABLE:(\w+)\}\}", lookup(tables), text)
    text = re.sub(r"\{\{JSON:(\w+)\}\}", lookup(chart_values, as_json=True), text)
    check("{{" not in text, "content.html has an unfilled placeholder")
    return text, number


def plain(text):
    return html.unescape(re.sub(r"<[^>]+>", "", text)).strip()


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def add_heading_ids(section):
    """Give every <h3> an id. Return the section and its (id, title) list."""
    found = []

    def add(match):
        attrs, inner = match.groups()
        title = plain(re.sub(r'<span class="tag">.*?</span>', "", inner))
        given = re.search(r'id="([^"]+)"', attrs)
        ident = given.group(1) if given else slug(title)
        found.append((ident, title))
        return f'<h3 id="{ident}">{inner}</h3>'

    return re.sub(r"<h3([^>]*)>(.*?)</h3>", add, section, flags=re.S), found


def make_menu(current, headings):
    out, group = [], None
    for n, (ident, file, title, page_group) in enumerate(PAGES, 1):
        if page_group != group:
            if group:
                out.append("</ol>")
            out.append(f'<p class="menu-group">{page_group}</p>\n<ol>')
            group = page_group
        mark = ' aria-current="page"' if ident == current else ""
        item = f'<li><a href="{file}"{mark}><span class="num">{n}</span>{html.escape(title)}</a>'
        if ident == current and headings[ident]:
            links = "".join(f'<li><a href="#{h}">{html.escape(t)}</a></li>' for h, t in headings[ident])
            item += f'\n<ol class="sub">{links}</ol>'
        out.append(item + "</li>")
    return "\n".join([*out, "</ol>"])


def make_pager(index):
    links = []
    if index > 0:
        _, file, title, _ = PAGES[index - 1]
        links.append(f'<a class="prev" rel="prev" href="{file}"><small>← Previous</small>{html.escape(title)}</a>')
    if index < len(PAGES) - 1:
        _, file, title, _ = PAGES[index + 1]
        links.append(f'<a class="next" rel="next" href="{file}"><small>Next →</small>{html.escape(title)}</a>')
    return "\n".join(links)


def build_pages(text):
    sections = dict(re.findall(r'(?s)<section id="([\w-]+)">(.*?)</section>', text))
    check(list(sections) == [p[0] for p in PAGES], "the sections in content.html do not match PAGES")

    # Find where every id ends up, so links between sections can point to the right page
    headings, location = {}, {}
    for ident, file, _, _ in PAGES:
        sections[ident], headings[ident] = add_heading_ids(sections[ident])
        ids = re.findall(r'\bid="([^"]+)"', sections[ident])
        check(len(ids) == len(set(ids)), f"duplicate id in section {ident}")
        for i in ids:
            location.setdefault(i, []).append(file)
    for ident, file, _, _ in PAGES:
        location[ident] = [file]  # a section id links to the top of its page

    layout = (SOURCE / "layout.html").read_text()
    pages = {}
    for index, (ident, file, title, _) in enumerate(PAGES):
        def relink(match):
            target = match.group(1)
            files = location.get(target, [])
            if target in sections:
                return f'href="{files[0]}"'
            if file in files:
                return match.group(0)
            check(len(files) == 1, f"link to #{target} in section {ident} matches {len(files)} pages")
            return f'href="{files[0]}#{target}"'

        section = sections[ident]
        description = plain(re.search(r"<h2>(.*?)</h2>", section, re.S).group(1))
        if index == 0:
            intro = INTRO
        else:
            # One main heading per page: h2 -> h1, h3 -> h2
            section = re.sub(r"<(/?)h2\b", r"<\1h1", section)
            section = re.sub(r"<(/?)h3\b", r"<\1h2", section)
            intro = ""
            notice = NOTICE.format(days="1–28" if ident == "experiments" else "0–27")
            if ident != "data":
                section = section.replace("</h1>", f"</h1>\n  {notice}", 1)
            else:
                section = section.replace("</h1>", "</h1>\n  " + notice.split(" <b>Days")[0] + "</p>", 1)
        section = re.sub(r'href="#([\w-]+)"', relink, section)

        parts = {
            "TITLE": SITE if index == 0 else f"{title} | {SITE}",
            "DESCRIPTION": html.escape(f"{SITE}: {description}"),
            "MENU": make_menu(ident, headings),
            "INTRO": intro,
            "SECTION": f'<section class="page" id="{ident}">{section}</section>',
            "PAGER": make_pager(index),
            "REFERENCES": dict((p[0], p[1]) for p in PAGES)["files"],
        }
        pages[file] = re.sub(r"\[\[([A-Z]+)\]\]", lambda m: parts[m.group(1)], layout)
    return pages


def main():
    tables, chart_values = load_results()
    text, figures = fill((SOURCE / "content.html").read_text(), tables, chart_values)
    pages = build_pages(text)  # nothing is written unless every page builds

    assets = REPORTS_DIR / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    for name in ("report.css", "report.js"):
        shutil.copyfile(SOURCE / name, assets / name)
    for file, page in pages.items():
        (REPORTS_DIR / file).write_text(page)
    print(f"Built {len(pages)} pages with {figures} figures and {len(tables)} tables from saved results")
    print(f"Open {REPORTS_DIR / 'index.html'}")


if __name__ == "__main__":
    main()
