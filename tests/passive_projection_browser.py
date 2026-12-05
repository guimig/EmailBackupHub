"""Chromium smoke of synthetic projected HTML only; never opens source HTML."""
from __future__ import annotations

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading

from bs4 import BeautifulSoup

from passive_table_pilot import CSP, parse_tables, project


def main():
    chrome = next((shutil.which(x) for x in
                   ("google-chrome", "google-chrome-stable", "chromium")
                   if shutil.which(x)), None)
    if not chrome:
        raise RuntimeError("chromium_unavailable")
    source = ('<table><tr><th colspan=2>Relatorio sintetico</th></tr>'
              '<tr><td rowspan=2>R$ 1.234,56</td><td>'
              '<a href="/not-allowed">texto</a><img src="/not-allowed-image">'
              '&lt;script&gt;not executable&lt;/script&gt;</td></tr>'
              '<tr><td>-7,00<br>0,00</td></tr></table>').encode()
    output, _ = project(source)
    expected, _ = parse_tables(output)
    requests = []
    payload = output.encode()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            requests.append(self.path)
            if self.path == "/fixture":
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            else:
                self.send_response(204)
                self.end_headers()

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{server.server_port}/fixture"
    checks = {}
    try:
        with tempfile.TemporaryDirectory(prefix="ebh-passive-browser-") as scratch:
            scratch = Path(scratch)
            for label, size in (("desktop", "1440,900"), ("mobile", "440,900")):
                cmd = [chrome, "--headless=new", "--no-sandbox", "--disable-gpu",
                       "--disable-dev-shm-usage", "--disable-background-networking",
                       "--disable-extensions", "--no-proxy-server",
                       "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
                       "--user-data-dir="+str(scratch/label), "--window-size="+size]
                result = subprocess.run(cmd+["--dump-dom", url], stdout=subprocess.PIPE,
                                        stderr=subprocess.DEVNULL, timeout=60, check=True)
                dom = result.stdout.decode("utf-8")
                recovered, _ = parse_tables(dom)
                soup = BeautifulSoup(dom, "html.parser")
                checks[label+"_cell_model"] = recovered == expected
                checks[label+"_csp"] = any(m.get("content") == CSP for m in
                    soup.find_all("meta", attrs={"http-equiv": "Content-Security-Policy"}))
                checks[label+"_no_active_or_resource_tags"] = not soup.find(
                    ["script", "iframe", "object", "embed", "form", "a", "img", "link"])
                checks[label+"_viewport"] = bool(soup.find("meta", attrs={"name": "viewport"}))
                pdf = scratch/(label+".pdf")
                subprocess.run(cmd+["--print-to-pdf="+str(pdf), "--no-pdf-header-footer", url],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                               timeout=60, check=True)
                checks[label+"_print_artifact_created"] = (
                    pdf.is_file() and pdf.stat().st_size > 1000
                    and pdf.read_bytes().startswith(b"%PDF-"))
        checks["no_imported_resource_requests"] = all(
            p in ("/fixture", "/favicon.ico") for p in requests)
        checks["fixture_requested"] = requests.count("/fixture") >= 4
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
    print(json.dumps({"scope": "synthetic_passive_browser_smoke",
                      "checks": checks, "ok": all(checks.values()),
                      "real_source_executed": False,
                      "print_layout_equivalence_verified": False}, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
