#!/usr/bin/env python3
"""Builds unified/index.html from the round prototypes: one page, hash routes, one site per kind.
Prototype tooling only (this folder is deleted with the rest of design/)."""
import re, pathlib

R = pathlib.Path(__file__).resolve().parent.parent / "rounds"
OUT = pathlib.Path(__file__).resolve().parent / "index.html"


def main_of(path):
    s = (R / path).read_text()
    return re.search(r"<main[^>]*>(.*)</main>", s, re.S).group(1)


def strip_head(b):
    """drop the site header and tab strip of a round page (rebuilt here)"""
    return b[b.find("</nav>") + 6:]


def remove(b, open_re):
    """remove every element whose start tag matches open_re (balanced, same tag name)"""
    while True:
        m = re.search(open_re, b)
        if not m:
            return b
        name = re.match(r"<(\w+)", m.group(0)).group(1)
        depth, i = 0, m.start()
        for t in re.finditer(r"<(/?)%s\b[^>]*>" % name, b[i:]):
            depth += -1 if t.group(1) else 1
            if depth == 0:
                b = b[:i] + b[i + t.end():]
                break


def keep_notice(b):
    return remove(b, r'<div class="notice" data-s="info"[^>]*>')


ROUTES = {
    "backup.html": "#/wp/backup", "visual-diff-backup.html": "#/wp/backup",
    "visual-diff.html": "#/wp/run", "check-run.html": "#/wp/run",
    "checks.html": "#/wp/checks", "checks-static.html": "#/st/checks",
    "restore.html": "#/wp/restore", "backups-site.html": "#/wp/backups",
    "promote.html": "#/st/promote", "rollback.html": "#/st/rollback",
    "releases.html": "#/st/releases", "site-jobs.html": "#/jobs", "updates.html": "#/wp",
    "alerts.html": "#/alerts", "jobs.html": "#/jobs", "backups.html": "#/backups",
    "audit.html": "#/audit", "metrics-wp.html": "#/wp/metrics", "metrics-static.html": "#/st/metrics",
    "config-wp.html": "#/wp/config", "config-static.html": "#/st/config",
    "sites.html": "#/dash", "checks.html#": "#/wp/checks",
}


def relink(b):
    def f(m):
        url = m.group(1)
        if url.startswith(("http", "#")):
            return m.group(0)
        if "site=notebook" in url:
            return 'href="#/st"'
        if "site=" in url:
            return 'href="#/wp"'
        if "job-log" in url:
            return 'href="#/job"'
        if "02-dashboard" in url:
            return 'href="#/dash"'
        base = url.split("?")[0].split("/")[-1]
        return 'href="%s"' % ROUTES.get(base, "#")
    return re.sub(r'href="([^"]*)"', f, b)


def wp_names(b):
    """one WordPress site across all tabs"""
    for old in ("kettle-reviews.test", "gabriela-sanz.test"):
        b = b.replace(old, "atelier-ruiz.test")
    b = b.replace("Gabriela Sanz", "Atelier Ruiz")
    for a, c in (("17.8 GB", "3.4 GB"), ("17.7 GB", "3.4 GB"), ("17.5 GB", "3.3 GB"), ("17.4 GB", "3.3 GB"),
                 ("17.3 GB", "3.2 GB"), ("420 MB", "180 MB")):
        b = b.replace(a, c)
    return b


def status(kind):
    return '<span class="status" data-s="ok"><span class="g">✓</span> ok</span>'


def site_view(vid, kind, host, tab, inner, crumb_tab):
    tabs = ([("", "Overview"), ("/backups", "Backups"), ("/checks", "Checks"), ("/metrics", "Metrics"), ("/config", "Config")]
            if kind == "wp" else
            [("", "Overview"), ("/releases", "Releases"), ("/checks", "Checks"), ("/metrics", "Metrics"), ("/config", "Config")])
    base = "#/" + ("wp" if kind == "wp" else "st")
    nav = "".join('<a href="%s%s"%s>%s</a>' % (base, p, " aria-current=page" if p == tab else "", n) for p, n in tabs)
    kindname = "wordpress" if kind == "wp" else "static"
    crumbs = '<a href="#/dash">muelle.example.test</a> / <a href="%s">%s</a>%s' % (
        base, host, (" / " + crumb_tab) if crumb_tab else "")
    head = ('<div class="shead"><h1>%s</h1><span class="muted">%s</span><span class="right">%s</span></div>'
            '<nav class="snav" aria-label="site sections">%s</nav>' % (host, kindname, status(kind), nav))
    return view(vid, "dash", crumbs, head + inner)


def view(vid, nav, crumbs, inner):
    return ('<section data-view="%s" data-nav="%s" hidden><div class="crumbs"><div class="in">%s</div></div>'
            '<div class="page">%s</div></section>' % (vid, nav, crumbs, inner))


def global_view(vid, nav, title, inner):
    crumbs = '<a href="#/dash">muelle.example.test</a> / %s' % title
    return view(vid, nav, crumbs, inner)


def overview(site):
    s = (R / "04-site-page/index.html").read_text()
    i = s.index('<section class="site" data-site="%s">' % site)
    j = s.index("</section></main>", i) if site == "gabriela" else s.index('<section class="site"', i + 10)
    blk = s[i:j]
    k = blk.index('<div class="ov">')
    blk = blk[k:blk.rindex("</div></div></div></section>")] + "</div>"
    return blk


views = []
nbsp = ""

# ---- global pages
b = main_of("02-dashboard/index.html")
b = remove(b, r'<span class="inv stale[^>]*>')
b = remove(b, r'<span class="st-calm">')
b = b.replace('<span class="st-real">', '<span>')
b = remove(b, r'<section class="box no-alerts calm">')
b = remove(b, r'<a class="stat no-alerts"')
b = b.replace("has-alerts-i", "")
views.append(view("dash", "dash", '<a href="#/dash">muelle.example.test</a> / dashboard', relink(b)))

b = keep_notice(main_of("08-screens/jobs.html"))
views.append(global_view("jobs", "jobs", "jobs", relink(b)))

# job page: failed job, log table only
b = main_of("05-job-log/index.html")
k = b.index('<section class="job" data-job="1035">')
e = b.index('<section class="job"', k + 10)
b = b[k:e]
b = remove(b, r'<div class="log lg-a"[^>]*>')
b = remove(b, r'<div class="[^"]*lg-c[^"]*"[^>]*>')
views.append(view("job", "jobs", '<a href="#/dash">muelle.example.test</a> / <a href="#/jobs">jobs</a> / #1035', relink(b)))

b = keep_notice(main_of("08-screens/backups.html"))
views.append(global_view("backups", "backups", "backups", relink(b)))
b = keep_notice(main_of("08-screens/alerts.html"))
views.append(global_view("alerts", "alerts", "alerts", relink(b)))
b = keep_notice(main_of("08-screens/audit.html"))
views.append(global_view("audit", "audit", "audit log", relink(b)))

# ---- WordPress site: atelier-ruiz.test
H = "atelier-ruiz.test"
ov = overview("atelier").replace('<span class="right"><a href="#">updates »</a></span>', '')
views.append(site_view("wp", "wp", H, "", relink(ov), ""))

b = wp_names(strip_head(main_of("10-checks-config/backups-site.html")))
b = keep_notice(b)
b = remove(b, r'<div class="filters"><a href="#" aria-current="true">list</a>')
views.append(site_view("wp/backups", "wp", H, "/backups", relink(b), "backups"))

b = wp_names(strip_head(main_of("10-checks-config/backup.html")))
b = keep_notice(b)
b = re.sub(r' ?<a href="visual-diff-backup.html">compare »</a>', "", b)
views.append(site_view("wp/backup", "wp", H, "/backups", relink(b), '<a href="#/wp/backups">backups</a> / 2026-12-09T12:10'))

b = wp_names(strip_head(main_of("06-restore-metrics/restore.html")))
k = b.index('<div class="v v-a">')
e = b.index('<div class="v v-b">') if '<div class="v v-b">' in b else len(b)
b = b[k:e]
b = remove(b, r'<label class="ack">')
b = b.replace('<div class="v v-a">', "<div>", 1)
views.append(site_view("wp/restore", "wp", H, "/backups", relink(b), '<a href="#/wp/backups">backups</a> / restore'))

# checks: list, run (with the visual diff and the decision folded in)
b = wp_names(keep_notice(strip_head(main_of("10-checks-config/checks.html"))))
views.append(site_view("wp/checks", "wp", H, "/checks", relink(b), "checks"))

run = wp_names(strip_head(main_of("10-checks-config/check-run.html")))
run = run.replace('<td class="nw"><a href="visual-diff.html">see diff »</a></td>', '<td class="nw"><a href="#diff">see diff »</a></td>')
diff = wp_names(strip_head(main_of("10-checks-config/visual-diff.html")))
run = remove(run, r'<section class="box">(?=<div class="hd"><h2>Failed: )')
diff = remove(diff, r'<div class="notice" data-s="warning"[^>]*>')
diff = diff.replace('<section class="box"><div class="hd"><h2>Comparison</h2>', '<section class="box" id="diff"><div class="hd"><h2>Failed: / · desktop 1280×800</h2>').replace(' <a href="check-run.html">Back to the run</a>', "")
diff = remove(diff, r'<section class="box">(?=<div class="hd"><h2>/ · desktop)')
diff = remove(diff, r'<div style="height:.7rem"></div>(?=<section class="box"><div class="hd"><h2>Comparison)')
views.append(site_view("wp/run", "wp", H, "/checks", relink(run + '<div style="height:.7rem"></div>' + diff), '<a href="#/wp/checks">checks</a> / run r212'))

b = wp_names(keep_notice(strip_head(main_of("10-checks-config/metrics-wp.html"))))
views.append(site_view("wp/metrics", "wp", H, "/metrics", relink(b), "metrics"))
b = wp_names(keep_notice(strip_head(main_of("10-checks-config/config-wp.html"))))
views.append(site_view("wp/config", "wp", H, "/config", relink(b), "config"))

# ---- static site: notebook.test
N = "notebook.test"
views.append(site_view("st", "st", N, "", relink(overview("notebook")), ""))
b = keep_notice(strip_head(main_of("09-site-tabs/releases.html")))
views.append(site_view("st/releases", "st", N, "/releases", relink(b), "releases"))
for name, label in (("promote", "promote"), ("rollback", "roll back")):
    b = keep_notice(strip_head(main_of("09-site-tabs/%s.html" % name)))
    views.append(site_view("st/" + name, "st", N, "/releases", relink(b), '<a href="#/st/releases">releases</a> / ' + label))
for tab, f in (("checks", "checks-static"), ("metrics", "metrics-static"), ("config", "config-static")):
    b = keep_notice(strip_head(main_of("10-checks-config/%s.html" % f)))
    views.append(site_view("st/" + tab, "st", N, "/" + tab, relink(b), tab))

TOP = ('<header class="topbar"><div class="in"><b>muelle</b>'
       '<a href="#/dash" data-nav="dash">dashboard</a><span class="sep">|</span>'
       '<a href="#/jobs" data-nav="jobs">jobs</a><span class="sep">|</span>'
       '<a href="#/backups" data-nav="backups">backups</a><span class="sep">|</span>'
       '<a href="#/alerts" data-nav="alerts">alerts (3)</a><span class="sep">|</span>'
       '<a href="#/audit" data-nav="audit">audit log</a><span class="right">operator</span></div></header>')

SCRIPT = """<script>
(function () {
  var views = [].slice.call(document.querySelectorAll("[data-view]"));
  function show() {
    var h = location.hash;
    if (h && h.indexOf("#/") !== 0) return;           /* in-page anchors (log lines) keep the view */
    var id = h.slice(2) || "dash";
    var v = views.filter(function (x) { return x.dataset.view === id; })[0] || views[0];
    views.forEach(function (x) { x.hidden = x !== v; });
    [].forEach.call(document.querySelectorAll(".topbar a[data-nav]"), function (a) {
      if (a.dataset.nav === v.dataset.nav) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    });
    document.title = id + " · muelle (mockup)";
    window.scrollTo(0, 0);
  }
  addEventListener("hashchange", show);
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest('a[href="#"]'); if (a) e.preventDefault();
  });
  show();
})();
</script>"""

html = ("""<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>muelle (mockup)</title>
<script src="../kit/theme.js"></script>
<link rel="stylesheet" href="../kit/kit.css">
<link rel="stylesheet" href="../kit/components.css">
<link rel="stylesheet" href="unified.css">
</head>
<body>
""" + TOP + "\n" + "\n".join(views) + """
<footer class="foot"><div class="in"><button type="button" data-theme-toggle>theme: auto</button><span>|</span><a href="#">docs</a><span>|</span><span>muelle 1.x · muelle.example.test</span></div>
<div class="in mock muted">Mockup: one page, routes by hash. Sites shown: <a href="#/wp">atelier-ruiz.test</a> (WordPress), <a href="#/st">notebook.test</a> (static). Checks (#61), alerts (#65), captures (#67), metrics (#73) and promote / roll back (#13) are proposals drawn as if they existed.</div></footer>
""" + SCRIPT + "\n</body></html>\n")
OUT.write_text(html)
print(len(html), "bytes,", len(views), "views")
