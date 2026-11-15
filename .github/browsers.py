"""Start here and the kit's page in each system's own browsers, on GitHub's machines.

  python .github/browsers.py place <zip>          unzip the kit into the home folder, as a friend does
  python .github/browsers.py walk <page folder> <out folder> <browser>...

The kit sits at job-search-kit in the home folder. Start here opens from that real file. The kit's page is served
from the page folder on this machine, with a stand in for the runtime of claude.ai put before the page's own
script, as tests/page_harness.py of the repo it came from does in Chrome. Each browser opens both at 400 and 1440 px
wide and takes a picture each. A browser that refuses a size or a file link says so, and that item is not run.
Every check goes to checks.log and results.json in the out folder. The exit code is 1 when any check fails.
This file lives in the test repository only, never in the kit.
"""

import functools
import http.server
import json
import os
import platform
import sys
import threading
import time
import traceback
import urllib.parse
import zipfile
from pathlib import Path

WIDTHS = (400, 1440)
HEIGHT = 900
SYSTEM = {"Darwin": "mac", "Windows": "windows", "Linux": "linux"}[platform.system()]
KIT = Path.home() / "job-search-kit"
RESULTS = []
LOG = []


def say(line):
    print(line, flush=True)
    LOG.append(line)


def record(browser, item, width, result, detail="", picture=""):
    RESULTS.append({"system": SYSTEM, "browser": browser, "item": item, "width": width, "result": result,
                    "detail": detail, "picture": picture})
    say(f"[{result.upper()}] {SYSTEM} {browser} {item} {width}px: {detail}" + (f" (picture {picture})" if picture else ""))


# the kit in the home folder.

def place(zip_path):
    if KIT.exists():
        say(f"{KIT} is there already. It is left as it is.")
        return 0
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(Path.home())
    n = sum(1 for p in KIT.rglob("*") if p.is_file())
    say(f"The kit is at {KIT}, {n} files.")
    return 0 if (KIT / "Start here.html").is_file() else 1


# what Start here promises.

def encode(text):
    """What encodeURIComponent writes."""
    return urllib.parse.quote(text, safe="-_.!~*'()")


START_FACTS = r"""
const os = arguments[0];
const box = document.getElementById('open-claude');
const a = box ? box.querySelector('a.btn') : null;
const h = document.querySelector('section.step[data-step="2"] .home');
const n = h ? h.nextSibling : null;
const c = n ? n.nextSibling : null;
const other = [], own = [];
document.querySelectorAll('[data-os]').forEach(el => {
  const d = getComputedStyle(el).display;
  const row = { tag: el.tagName, os: el.getAttribute('data-os'), display: d, text: (el.textContent || '').trim().slice(0, 60) };
  (row.os === os ? own : other).push(row);
});
const de = document.documentElement;
const wide = [];
document.querySelectorAll('body *').forEach(el => {
  const r = el.getBoundingClientRect();
  if (r.width && r.right > de.clientWidth + 1) wide.push(el.tagName + (el.id ? '#' + el.id : '') + (el.className && typeof el.className === 'string' ? '.' + el.className.split(' ')[0] : '') + ' right ' + Math.round(r.right));
});
return {
  href: a ? a.getAttribute('href') : null,
  boxText: box ? box.textContent.trim().slice(0, 160) : null,
  homeWords: h ? h.textContent : null, after: n ? n.textContent : null,
  codeTag: c ? c.tagName : null, codeText: c ? c.textContent : null,
  bodyClass: document.body.className, other, own,
  scrollWidth: Math.max(de.scrollWidth, document.body.scrollWidth), clientWidth: de.clientWidth, innerWidth: innerWidth,
  wide: wide.slice(0, 8), step: (document.querySelector('#steptop .where') || {}).textContent || '',
  platform: navigator.platform, ua: navigator.userAgent,
};
"""


def check_start(driver, browser, width, shots, logs, plain=None):
    file = KIT / "Start here.html"
    url = file.as_uri()
    try:
        driver.get(url)
    except Exception as e:
        record(browser, "Start here opens from the real file", width, "not run", f"the browser refused {url}: {short(e)}")
        return
    try:
        driver.execute_script("try { localStorage.clear() } catch (e) {}")
        driver.get(url)
    except Exception as e:
        record(browser, "Start here opens from the real file", width, "not run", f"the browser refused {url} again: {short(e)}")
        return
    time.sleep(1)
    if not driver.current_url.startswith("file:"):
        pic = picture(driver, shots, f"{browser}-start-here-refused-{width}.png")
        said = " ".join(driver.execute_script("return document.body ? document.body.innerText : ''").split())[:240]
        for item in ("Start here opens from the real file", "Open in Claude links to this kit folder with set me up",
                     "the words your home folder are followed by the real home folder"):
            record(browser, item, width, "not run",
                   f"the browser refused the file link {url}. It went to {driver.current_url} and says: {said!r}", pic)
        if plain:
            check_start_plain(driver, browser, width, shots, plain)
        return
    got = driver.execute_script(START_FACTS, SYSTEM)
    pic = picture(driver, shots, f"{browser}-start-here-{width}.png")
    said = f"url {driver.current_url}, platform {got['platform']}, body class '{got['bodyClass']}', at '{got['step']}'"
    record(browser, "Start here opens from the real file", width,
           "pass" if got["bodyClass"] and got["step"] else "fail", said, pic)

    folder = str(KIT)
    want = "claude://code/new?folder=" + encode(folder) + "&q=set%20me%20up"
    record(browser, "Open in Claude links to this kit folder with set me up", width,
           "pass" if got["href"] == want else "fail",
           f"href {got['href']!r}, wanted {want!r}" + ("" if got["href"] else f", the box says {got['boxText']!r}"))

    home = str(Path.home())
    ok = got["homeWords"] and got["after"] == " (" and got["codeTag"] == "CODE" and got["codeText"] == home
    record(browser, "the words your home folder are followed by the real home folder", width, "pass" if ok else "fail",
           f"{got['homeWords']!r} then {got['after']!r} then {got['codeTag']} {got['codeText']!r}, wanted {home!r}")

    shown = [r for r in got["other"] if r["display"] != "none"]
    hidden = [r for r in got["own"] if r["display"] == "none"]
    ok = not shown and not hidden and got["other"] and got["own"] and f"os-{SYSTEM}" in got["bodyClass"].split()
    record(browser, "the lines for the other systems are hidden", width, "pass" if ok else "fail",
           f"{len(got['other'])} lines of the other systems, {len(shown)} of them shown {shown[:3]}, "
           f"{len(got['own'])} of {SYSTEM}, {len(hidden)} of them hidden {hidden[:3]}")

    wide_check(browser, "Start here, one step: nothing wider than the window", width, got, pic)

    # Show all steps, so every step and part is drawn.
    try:
        box = driver.find_element("css selector", '#steptop [data-go="all"]')
        try:
            box.click()
        except Exception:
            driver.execute_script("arguments[0].click()", box)
        time.sleep(0.5)
        got = driver.execute_script(START_FACTS, SYSTEM)
        pic = picture(driver, shots, f"{browser}-start-here-all-steps-{width}.png", full=True)
        wide_check(browser, "Start here, all steps: nothing wider than the window", width, got, pic)
    except Exception as e:
        record(browser, "Start here, all steps: nothing wider than the window", width, "fail", f"Show all steps did not open: {short(e)}")
    if logs:
        bad = [m for m in browser_log(driver) if m.get("level") == "SEVERE" and "favicon" not in m.get("message", "")]
        record(browser, "Start here: no page error", width, "pass" if not bad else "fail",
               f"{len(bad)} errors in the browser log {[m.get('message') for m in bad][:3]}")


def check_start_plain(driver, browser, width, shots, plain):
    """Start here served over http from the kit folder, when the browser refuses the file. Layout only: no
    Open in Claude and no home folder, since a page that is not a file cannot tell where it is."""
    tag = "Start here over http, not the real file"
    driver.get(plain + "Start%20here.html")
    time.sleep(1)
    try:
        driver.execute_script("try { localStorage.clear() } catch (e) {}")
        driver.get(plain + "Start%20here.html")
        time.sleep(1)
    except Exception:
        pass
    got = driver.execute_script(START_FACTS, SYSTEM)
    pic = picture(driver, shots, f"{browser}-start-here-over-http-{width}.png")
    shown = [r for r in got["other"] if r["display"] != "none"]
    hidden = [r for r in got["own"] if r["display"] == "none"]
    ok = not shown and not hidden and got["other"] and got["own"] and f"os-{SYSTEM}" in got["bodyClass"].split()
    record(browser, f"{tag}: the lines for the other systems are hidden", width, "pass" if ok else "fail",
           f"{len(got['other'])} lines of the other systems, {len(shown)} of them shown {shown[:3]}, "
           f"{len(got['own'])} of {SYSTEM}, {len(hidden)} of them hidden {hidden[:3]}", pic)
    wide_check(browser, f"{tag}, one step: nothing wider than the window", width, got, pic)
    try:
        box = driver.find_element("css selector", '#steptop [data-go="all"]')
        try:
            box.click()
        except Exception:
            driver.execute_script("arguments[0].click()", box)
        time.sleep(0.5)
        got = driver.execute_script(START_FACTS, SYSTEM)
        pic = picture(driver, shots, f"{browser}-start-here-over-http-all-steps-{width}.png")
        wide_check(browser, f"{tag}, all steps: nothing wider than the window", width, got, pic)
    except Exception as e:
        record(browser, f"{tag}, all steps: nothing wider than the window", width, "fail", f"Show all steps did not open: {short(e)}")


def wide_check(browser, item, width, got, pic):
    ok = got["scrollWidth"] <= got["clientWidth"]
    record(browser, item, width, "pass" if ok else "fail",
           f"page {got['scrollWidth']} px wide in a window of {got['clientWidth']} px (inner {got['innerWidth']})"
           + ("" if ok else f", wider: {got['wide']}"), pic)


# the kit's page, with a stand in for the runtime.

STAND_IN = r"""<script>
(() => {
  const errs = window.__errs = [];
  addEventListener('error', e => errs.push('error: ' + (e.message || e.type)));
  addEventListener('unhandledrejection', e => errs.push('rejection: ' + String(e.reason && (e.reason.message || e.reason))));
  const ce = console.error.bind(console);
  console.error = (...a) => { errs.push('console.error: ' + a.map(String).join(' ')); ce(...a); };
  const COLL = ['changes', 'applied', 'actions', 'actions_done'], MINE = ['changes', 'actions'], CAPS = ['db', 'user', 'sample', 'downloads'];
  const store = {};
  COLL.forEach(c => { store[c] = {}; });
  let subs = [];
  window.__calls = 0;
  const copy = x => x === undefined ? null : JSON.parse(JSON.stringify(x));
  const fail = (code, m) => Object.assign(new Error(m), { code });
  const stray = line => errs.push('stray: ' + line);
  const snap = (c, ok) => {
    const all = store[c] || {};
    const docs = Object.keys(all).sort().filter(id => !ok || ok(all[id])).map(id => ({ id, exists: true, data: () => copy(all[id]), metadata: {} }));
    return { docs, size: docs.length, empty: !docs.length, forEach: f => docs.forEach(f), docChanges: () => [], metadata: {} };
  };
  const later = (f, ms) => setTimeout(f, ms);
  const tell = c => { subs = subs.filter(s => s.on); for (const s of subs) if (s.c === c) later(() => { if (s.on) s.next(snap(c, s.ok)); }, 5); };
  const listen = (c, ok) => (next, error) => {
    window.__calls++;
    const f = typeof next === 'function' ? next : next && next.next;
    if (typeof f !== 'function') { stray('a listener on ' + c + ' with nothing to call'); return () => {}; }
    const s = { c, ok, next: f, on: true };
    subs.push(s);
    later(() => { if (s.on) f(snap(c, ok)); }, 5);
    return () => { s.on = false; };
  };
  const OPS = { 'in': (x, v) => v.includes(x), '>=': (x, v) => x >= v, '==': (x, v) => x === v };
  const coll = c => {
    if (!COLL.includes(c)) stray('the collection ' + c);
    return {
      onSnapshot: listen(c, null),
      where(f, op, v) {
        if (!(op in OPS)) stray('where ' + f + ' ' + op);
        const want = copy(v);
        return { onSnapshot: listen(c, b => b != null && b[f] !== undefined && b[f] !== null && op in OPS && OPS[op](b[f], want)) };
      },
      doc(id) {
        return {
          set(body) {
            window.__calls++;
            return new Promise((res, rej) => later(() => {
              if (!MINE.includes(c)) { stray('a write to ' + c); rej(fail('permission_denied', 'Only the owner writes here.')); return; }
              store[c][id] = copy(body); res(); tell(c);
            }, 5));
          },
        };
      },
    };
  };
  const db = { collection: coll };
  const user = { can: () => Promise.resolve(true) };
  const sample = async (messages, opts) => { window.__calls++; return { text: 'An answer from the record.', truncated: false }; };
  sample.limits = () => ({ tools: false, maxPromptBytes: 262144 });
  const downloads = { save: async x => { window.__calls++; } };
  const caps = { db, user, sample, downloads };
  const use = n => new Promise(res => later(() => {
    window.__calls++;
    if (!CAPS.includes(n)) stray('the capability ' + n);
    res(CAPS.includes(n) ? caps[n] : null);
  }, n === 'db' || n === 'user' ? 3 : 1));
  window.claude = Object.freeze({ use });
})();
</script>
"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Site(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path in ("/", "/index.html"):
            html = (Path(self.directory) / "index.html").read_text(encoding="utf-8")
            mark = '<meta charset="utf-8">'
            i = html.find(mark)
            html = html[:i + len(mark)] + "\n" + STAND_IN + html[i + len(mark):] if i >= 0 else STAND_IN + html
            body = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()


def serve(folder):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Site, directory=str(folder)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}/index.html"


TAB_KEY = {"my-settings": "settings"}

PAGE_FACTS = r"""
const de = document.documentElement;
const wide = [];
document.querySelectorAll('body *').forEach(el => {
  const r = el.getBoundingClientRect();
  if (r.width && r.right > de.clientWidth + 1) wide.push(el.tagName + (el.id ? '#' + el.id : '') + ' right ' + Math.round(r.right));
});
let tab = null;
try { tab = (typeof P !== 'undefined' && P.at) ? P.at.tab : null; } catch (e) { tab = 'P not readable: ' + e; }
return {
  tab, errs: (window.__errs || []).slice(), calls: window.__calls || 0,
  tabs: Array.from(document.querySelectorAll('#tabs a[href]')).map(a => [a.getAttribute('href'), a.textContent.trim()]),
  scrollWidth: Math.max(de.scrollWidth, document.body ? document.body.scrollWidth : 0), clientWidth: de.clientWidth, innerWidth: innerWidth,
  wide: wide.slice(0, 8), title: document.title,
};
"""


def wait_for(driver, js, seconds, *args):
    end = time.time() + seconds
    last = None
    while time.time() < end:
        try:
            last = driver.execute_script(js, *args)
            if last:
                return last
        except Exception as e:
            last = f"error {short(e)}"
        time.sleep(0.25)
    return None


def check_page(driver, browser, width, url, shots):
    try:
        driver.get(url)
    except Exception as e:
        record(browser, "the kit's page opens", width, "fail", f"{url} did not open: {short(e)}")
        return
    ready = wait_for(driver, "return document.querySelectorAll('#tabs a[href]').length >= 6", 40)
    time.sleep(1)
    got = driver.execute_script(PAGE_FACTS)
    pic = picture(driver, shots, f"{browser}-page-open-{width}.png")
    record(browser, "the kit's page opens with its six tabs", width, "pass" if ready and len(got["tabs"]) == 6 else "fail",
           f"title {got['title']!r}, tabs {[t[1] for t in got['tabs']]}, {got['calls']} calls to the stand in", pic)
    record(browser, "the kit's page: no page error on load", width, "pass" if not got["errs"] else "fail",
           f"{len(got['errs'])} errors {got['errs'][:3]}")
    for href, label in got["tabs"]:
        want = href.lstrip("#").split("/")[0]
        want = TAB_KEY.get(want, want)
        item = f"the kit's page, tab {label}"
        try:
            link = driver.find_element("css selector", f'#tabs a[href="{href}"]')
            how = "a tap"
            try:
                link.click()
            except Exception as e:
                how = f"a script click, since a tap did not reach it ({short(e)[:80]})"
                driver.execute_script("arguments[0].click()", link)
            at = wait_for(driver, "try { return P.at.tab === arguments[0] } catch (e) { return false }", 10, want)
            time.sleep(0.6)
            now = driver.execute_script(PAGE_FACTS)
            pic = picture(driver, shots, f"{browser}-page-{want}-{width}.png")
            ok = bool(at) and not now["errs"] and now["scrollWidth"] <= now["clientWidth"]
            record(browser, item, width, "pass" if ok else "fail",
                   f"opened by {how}, at {now['tab']!r} (wanted {want!r}), {len(now['errs'])} page errors {now['errs'][:3]}, "
                   f"page {now['scrollWidth']} px in {now['clientWidth']} px (inner {now['innerWidth']})"
                   + ("" if now["scrollWidth"] <= now["clientWidth"] else f", wider: {now['wide']}"), pic)
        except Exception as e:
            record(browser, item, width, "fail", f"{short(e)}")


# the browsers.

def short(e):
    return " ".join(str(e).split())[:300]


def picture(driver, shots, name, full=False):
    path = shots / f"{SYSTEM}-{name}"
    try:
        if full and hasattr(driver, "get_full_page_screenshot_as_file"):
            driver.get_full_page_screenshot_as_file(str(path))
        else:
            driver.save_screenshot(str(path))
        return path.name
    except Exception as e:
        say(f"no picture {name}: {short(e)}")
        return ""


def browser_log(driver):
    try:
        return driver.get_log("browser")
    except Exception as e:
        say(f"the browser log is not readable here: {short(e)[:120]}")
        return []


def start(browser):
    from selenium import webdriver
    if browser == "chrome":
        o = webdriver.ChromeOptions()
        o.add_argument("--headless=new")
        o.add_argument(f"--window-size=1440,{HEIGHT}")
        if SYSTEM == "linux":
            o.add_argument("--no-sandbox")
        o.set_capability("goog:loggingPrefs", {"browser": "ALL"})
        return webdriver.Chrome(options=o), True
    if browser == "edge":
        o = webdriver.EdgeOptions()
        o.add_argument("--headless=new")
        o.add_argument(f"--window-size=1440,{HEIGHT}")
        o.set_capability("ms:loggingPrefs", {"browser": "ALL"})
        return webdriver.Edge(options=o), True
    if browser == "firefox":
        # Firefox keeps a window at 500 px or more. A user stylesheet in a scratch profile lifts that floor,
        # so 400 px is a real window of 400 px.
        import tempfile
        prof = Path(tempfile.mkdtemp(prefix="firefox-profile-"))
        (prof / "chrome").mkdir()
        (prof / "chrome" / "userChrome.css").write_text(
            ":root, #main-window { min-width: 0 !important; min-height: 0 !important; }\n", encoding="utf-8")
        o = webdriver.FirefoxOptions()
        o.add_argument("-headless")
        o.profile = webdriver.FirefoxProfile(str(prof))
        o.set_preference("toolkit.legacyUserProfileCustomizations.stylesheets", True)
        say("Firefox runs with its 500 px floor on the window lifted by a user stylesheet in a scratch profile.")
        return webdriver.Firefox(options=o), False
    if browser == "safari":
        return webdriver.Safari(), False
    raise SystemExit(f"no browser {browser}")


def size(driver, width):
    """Make the window's inner width the width asked. None when it is, else what the browser gave.
    Chrome and Edge keep a window at 500 px or more. Then the viewport is set as tests/page_harness.py sets it,
    by the browser's own device metrics, and the log says so."""
    if hasattr(driver, "execute_cdp_cmd"):
        try:
            driver.execute_cdp_cmd("Emulation.clearDeviceMetricsOverride", {})
        except Exception:
            pass
    refused = window(driver, width)
    if refused and hasattr(driver, "execute_cdp_cmd"):
        driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride",
                               {"width": width, "height": HEIGHT, "deviceScaleFactor": 1, "mobile": False})
        time.sleep(0.3)
        inner = driver.execute_script("return innerWidth")
        if inner == width:
            say(f"The window refused {width} px ({refused}), so the viewport is {width} px by the browser's device metrics.")
            return None
        return f"{refused}, and the device metrics gave {inner} px"
    return refused


def window(driver, width):
    driver.set_window_size(width, HEIGHT)
    for _ in range(3):
        inner, outer = driver.execute_script("return [innerWidth, outerWidth]")
        if inner == width:
            return None
        rect = driver.get_window_size()
        driver.set_window_size(rect["width"] + (width - inner), HEIGHT)
        time.sleep(0.3)
    inner = driver.execute_script("return innerWidth")
    return None if inner == width else f"asked {width} px, the browser gave an inner width of {inner} px"


def walk(page_folder, out, browsers):
    out = Path(out)
    shots = out / "pictures"
    shots.mkdir(parents=True, exist_ok=True)
    say(f"system {SYSTEM}, home {Path.home()}, kit {KIT}, python {sys.version.split()[0]}")
    page_index = Path(page_folder) / "index.html"
    server, url = serve(page_folder) if page_index.is_file() else (None, None)
    kit_server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(KIT)))
    threading.Thread(target=kit_server.serve_forever, daemon=True).start()
    plain = f"http://127.0.0.1:{kit_server.server_address[1]}/"
    if not url:
        say(f"no page at {page_index}: the page step did not build it")
    for browser in browsers:
        say(f"---- {browser} ----")
        try:
            driver, logs = start(browser)
        except Exception as e:
            for w in WIDTHS:
                record(browser, "Start here and the kit's page", w, "not run", f"the browser did not start: {short(e)}")
            continue
        try:
            caps = driver.capabilities
            say(f"{browser} {caps.get('browserVersion') or caps.get('version')} on {caps.get('platformName')}")
            for w in WIDTHS:
                refused = size(driver, w)
                if refused:
                    record(browser, "Start here and the kit's page at this width", w, "not run", f"the browser refused the size: {refused}")
                    continue
                check_start(driver, browser, w, shots, logs, plain)
                if url:
                    check_page(driver, browser, w, url, shots)
                else:
                    record(browser, "the kit's page", w, "not run", "no page was built")
        except Exception as e:
            record(browser, "the walk", 0, "fail", f"stopped: {short(e)} {traceback.format_exc()[-600:]}")
        finally:
            try:
                driver.quit()
            except Exception:
                pass
    if server:
        server.shutdown()
    kit_server.shutdown()
    counts = {k: sum(1 for r in RESULTS if r["result"] == k) for k in ("pass", "fail", "not run")}
    say(f"==== {SYSTEM}: {counts['pass']} passed, {counts['fail']} failed, {counts['not run']} not run ====")
    (out / "results.json").write_text(json.dumps(RESULTS, indent=1), encoding="utf-8")
    (out / "checks.log").write_text("\n".join(LOG) + "\n", encoding="utf-8")
    return 1 if counts["fail"] else 0


def main(argv):
    if len(argv) >= 2 and argv[0] == "place":
        return place(argv[1])
    if len(argv) >= 4 and argv[0] == "walk":
        return walk(argv[1], argv[2], argv[3:])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
