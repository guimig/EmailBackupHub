"""Browser navigation on a synthetic interstitial and passive view only."""
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
from urllib.parse import urljoin, urlsplit

from passive_package_pilot import interstitial, view_path
from passive_table_pilot import parse_tables, project


class Inspect(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.active = []
        self.csp = []

    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if tag == "a":
            self.links.append(values.get("href"))
        if tag in ("script", "iframe", "object", "embed", "form", "img", "link"):
            self.active.append(tag)
        if tag == "meta" and values.get("http-equiv", "").lower() == "content-security-policy":
            self.csp.append(values.get("content", ""))


def inspect(text):
    result = Inspect()
    result.feed(text)
    result.close()
    return result


def main():
    chrome = next((shutil.which(x) for x in ("google-chrome", "google-chrome-stable", "chromium")
                   if shutil.which(x)), None)
    if not chrome:
        raise RuntimeError("chromium_unavailable")
    source = "emails/synthetic/synthetic_05-12-2026.html"
    view = view_path(source)
    fixture = b'<table><tr><td>R$ 1.234,56</td><td>&lt;script&gt;fixture&lt;/script&gt;</td></tr></table>'
    output, _ = project(fixture)
    expected, _ = parse_tables(output)
    pages = {"/"+source: interstitial(source, view), "/"+view: output.encode()}
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            requests.append(self.path)
            payload = pages.get(self.path)
            if payload is None:
                self.send_response(204)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(payload)

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = f"http://127.0.0.1:{server.server_port}"
    checks = {}
    try:
        with tempfile.TemporaryDirectory(prefix="ebh-passive-navigation-") as temp:
            for label, size in (("desktop", "1440,900"), ("mobile", "440,900")):
                args = [chrome, "--headless=new", "--no-sandbox", "--disable-gpu",
                        "--disable-dev-shm-usage", "--disable-background-networking",
                        "--disable-extensions", "--no-proxy-server",
                        "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
                        "--user-data-dir="+str(Path(temp)/label), "--window-size="+size, "--dump-dom"]

                def navigate(url):
                    return subprocess.run(args+[url], stdout=subprocess.PIPE,
                                          stderr=subprocess.DEVNULL, timeout=60,
                                          check=True).stdout.decode("utf-8")

                start = len(requests)
                source_url = origin+"/"+source
                dom = navigate(source_url)
                stub = inspect(dom)
                checks[label+"_explicit_unavailability"] = "HTML original indisponivel neste pacote" in dom
                checks[label+"_safe_interstitial"] = not stub.active and len(stub.csp) == 1
                checks[label+"_no_automatic_view_load"] = "/"+view not in requests[start:]
                target = urljoin(source_url, stub.links[0]) if len(stub.links) == 1 else ""
                checks[label+"_exact_link_target"] = target == origin+"/"+view
                if target != origin+"/"+view:
                    continue
                # Navigate only to the observed, validated local link; no source HTML is served.
                derived = navigate(target)
                parsed = inspect(derived)
                recovered, _ = parse_tables(derived)
                checks[label+"_derived_identity"] = "Projecao passiva de tabelas - piloto" in derived
                checks[label+"_derived_cell_model"] = recovered == expected
                checks[label+"_derived_no_active_content"] = not parsed.active and not parsed.links and len(parsed.csp) == 1
        checks["only_fixture_requests"] = all(p in (*pages, "/favicon.ico") for p in requests)
        checks["both_routes_loaded"] = all(requests.count(p) >= 2 for p in pages)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
    ok = bool(checks) and all(checks.values())
    print(json.dumps({"scope": "synthetic_passive_navigation", "checks": checks, "ok": ok,
                      "real_html_served": False, "deployed": False}, sort_keys=True))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
