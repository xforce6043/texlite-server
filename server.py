import base64, json, os, subprocess, tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class LatexHandler(BaseHTTPRequestHandler):
    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def do_OPTIONS(self):
        self.send_response(204); self._cors(); self.end_headers()

    def do_GET(self):
        self.send_response(200); self._cors()
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"TeXLite Compiler OK")

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            resources = payload.get("resources", [])
            with tempfile.TemporaryDirectory() as tmp:
                main_file = "main.tex"
                for idx, r in enumerate(resources):
                    path = os.path.basename(r.get("path") or (main_file if r.get("main") or idx == 0 else f"res_{idx}.bin"))
                    if r.get("main") or idx == 0:
                        main_file = path
                    full = os.path.join(tmp, path)
                    if "content" in r:
                        with open(full, "w", encoding="utf-8") as f:
                            f.write(r["content"])
                    elif "file" in r:
                        with open(full, "wb") as f:
                            f.write(base64.b64decode(r["file"]))
                cmd = ["pdflatex", "-interaction=nonstopmode", "-no-shell-escape", main_file]
                out = ""
                for _ in range(2):
                    p = subprocess.run(cmd, cwd=tmp, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
                    out = p.stdout.decode("utf-8", errors="replace")
                pdf_path = os.path.join(tmp, os.path.splitext(main_file)[0] + ".pdf")
                if os.path.exists(pdf_path):
                    pdf_bytes = open(pdf_path, "rb").read()
                    self.send_response(200); self._cors()
                    self.send_header("Content-Type", "application/pdf")
                    self.send_header("Content-Length", str(len(pdf_bytes)))
                    self.end_headers()
                    self.wfile.write(pdf_bytes)
                else:
                    body = json.dumps({"error": "pdflatex failed", "logs": out[-6000:]}).encode("utf-8")
                    self.send_response(400); self._cors()
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(body)
        except Exception as e:
            body = json.dumps({"error": str(e)}).encode("utf-8")
            self.send_response(500); self._cors()
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "10000"))
    ThreadingHTTPServer(("0.0.0.0", port), LatexHandler).serve_forever()
