"""Lokální HTTP server: panel (HTML), stav (JSON), hlášení (mp3). Pouze 127.0.0.1."""
import os, json, threading, mimetypes, urllib.parse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(HERE, "web")
AUDIO = os.path.join(HERE, "data", "audio")


def make_handler(engine):
    from .finder import Finder
    finder = Finder(engine.g)
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body, ctype, extra=None):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Access-Control-Allow-Origin", "*")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _file(self, base, rel):
            rel = urllib.parse.unquote(rel).lstrip("/")
            p = os.path.normpath(os.path.join(base, rel))
            if not p.startswith(os.path.normpath(base)) or not os.path.isfile(p):
                return self._send(404, b"not found", "text/plain")
            ct = mimetypes.guess_type(p)[0] or "application/octet-stream"
            with open(p, "rb") as f:
                data = f.read()
            if ct.startswith("text/") or ct == "application/javascript":
                ct += "; charset=utf-8"
            self._send(200, data, ct)

        def _json(self, obj, code=200):
            self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def do_POST(self):
            path = urllib.parse.urlparse(self.path).path
            try:
                n = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
            except Exception:
                return self._json(dict(ok=False, msg="Neplatná data"), 400)
            U = engine.users
            if not path.startswith("/" + U.secret + "/"):
                return self._json(dict(ok=False, msg="neznámé"), 404)
            path = path[len(U.secret) + 1:]
            if path == "/api/login":
                tok, msg = U.admin_login(str(body.get("heslo", "")))
                return self._json(dict(ok=bool(tok), msg=msg, token=tok))
            if not U.admin_ok(self.headers.get("X-Token")):
                return self._json(dict(ok=False, msg="Nepřihlášen"), 401)
            if path == "/api/driver":
                ok, msg = U.set_driver(body)
            elif path == "/api/req":
                ok, msg = U.set_req(str(body.get("name", "")), bool(body.get("on")))
            elif path == "/api/remote":
                ok, msg = U.set_remote_url(str(body.get("url", "")))
            elif path == "/api/driver/delete":
                ok, msg = U.del_driver(str(body.get("kod", "")))
            else:
                return self._json(dict(ok=False, msg="neznámé"), 404)
            self._json(dict(ok=ok, msg=msg))

        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            path = u.path
            if path in ("/", "/panel", "/panel.html"):
                return self._file(WEB, "panel.html")
            pre = "/" + engine.users.secret
            if path == pre:                              # skrytá správa řidičů (adresa je náhodná)
                return self._file(WEB, "admin.html")
            if path == pre + "/api/state":
                return self._json(dict(admin=engine.users.admin_state()))
            if path == pre + "/api/export":                 # sdílený seznam řidičů (jen hashe) ke stažení
                if not engine.users.admin_ok(self.headers.get("X-Token")):
                    return self._json(dict(ok=False, msg="Nepřihlášen"), 401)
                return self._json(engine.users.export_shared())
            if path == pre + "/api/remote":
                if not engine.users.admin_ok(self.headers.get("X-Token")):
                    return self._json(dict(ok=False, msg="Nepřihlášen"), 401)
                return self._json(engine.users.remote_info())
            if path == pre + "/api/users":
                if not engine.users.admin_ok(self.headers.get("X-Token")):
                    return self._json(dict(ok=False, msg="Nepřihlášen"), 401)
                return self._json(dict(drivers=engine.users.public_drivers()))
            if path in ("/sluzby", "/sluzby.html"):
                return self._file(WEB, "sluzby.html")
            if path == pre + "/znameni":                 # zastávky na znamení: jen správce (tajná adresa + heslo)
                return self._file(WEB, "znameni.html")
            if path == pre + "/api/zn":
                if not engine.users.admin_ok(self.headers.get("X-Token")):
                    return self._json(dict(ok=False, msg="Nepřihlášen"), 401)
                sl = finder.stops_with_lines()
                return self._json(dict(stops=sl, req=[x["name"] for x in sl if engine.users.is_req(x["name"])]))
            if path == "/api/stops":
                return self._json(dict(stops=finder.stops()))
            if path == "/api/find":
                q = urllib.parse.parse_qs(u.query)
                try:
                    hh, mm = (q.get("time", ["0:00"])[0] + ":0").split(":")[:2]
                    res = finder.find(q.get("stop", [""])[0], int(q.get("typ", ["1"])[0]), int(hh) * 3600 + int(mm) * 60,
                                      q.get("line", [""])[0], whole_day=q.get("all", ["0"])[0] == "1")
                except Exception as ex:
                    res = dict(ok=False, msg=str(ex))
                return self._json(res)
            if path == "/state":
                return self._send(200, json.dumps(engine.panel_state(), ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
            if path in ("/panely", "/panely.html"):
                return self._file(WEB, "panely.html")
            if path in ("/venkovni", "/venkovni.html"):
                return self._file(WEB, "venkovni.html")
            if path.startswith("/led/"):
                return self._file(os.path.join(WEB, "led"), path[5:])
            if path.startswith("/audio/"):
                return self._file(AUDIO, path[7:])
            if path.startswith("/fonts/"):
                return self._file(os.path.join(WEB, "fonts"), path[7:])
            if path.startswith("/img/"):
                return self._file(os.path.join(WEB, "img"), path[5:])
            if path.startswith("/api/"):
                q = urllib.parse.parse_qs(u.query)
                if path == "/api/service":
                    ok, msg = engine.set_service(q.get("code", [""])[0], q.get("typ", ["1"])[0])
                    return self._send(200, json.dumps(dict(ok=ok, msg=msg), ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
                if path == "/api/step":
                    engine.step(int(q.get("d", ["1"])[0]))
                elif path == "/api/announce":
                    engine.manual_announce(None)
                elif path == "/api/lag":
                    engine.add_lag(float(q.get("s", ["30"])[0]))
                return self._send(200, b'{"ok":true}', "application/json")
            self._send(404, b"not found", "text/plain")

    return H


def start(engine, port=8017):
    last = None
    for p in range(port, port + 20):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", p), make_handler(engine))
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            return srv, p
        except OSError as ex:
            last = ex
    raise last
