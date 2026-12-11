"""HTTP server: panely (HTML), stav (JSON), hlášení (mp3), vzdálené ovládání APEXu z telefonu/tabletu (v místní síti).
Správa řidičů a zastávky na znamení (tajné adresy) jsou dostupné jen z tohoto počítače."""
import os, io, json, socket, threading, mimetypes, urllib.parse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(HERE, "web")
AUDIO = os.path.join(HERE, "data", "audio")


def lan_ip():
    """Adresa tohoto počítače v místní síti (pro QR kódy)."""
    try:
        so = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        so.connect(("10.255.255.255", 1))
        ip = so.getsockname()[0]
        so.close()
        if ip and not ip.startswith("127."):
            return ip
    except Exception:
        pass
    try:
        return socket.gethostbyname(socket.gethostname())
    except Exception:
        return "127.0.0.1"


def make_handler(engine):
    from .finder import Finder
    finder = Finder(engine.g)
    frame = {"key": None, "jpg": b""}

    def remote(cmd):
        q = getattr(engine, "remote_q", None)
        if q is not None:
            q.append(cmd)                 # zpracuje hlavní smyčka aplikace
        elif cmd[0] == "click":
            engine.apex.click(cmd[1], cmd[2])
        else:
            engine.apex.key(cmd[1])

    def apex_jpeg():
        img = engine.apex.last_img
        if img is None:
            engine.apex.render()
            img = engine.apex.last_img
        if frame["key"] is not id(img):
            from PIL import Image
            im = Image.fromarray(img).convert("RGB")
            if im.width > 1600:
                im = im.resize((1600, int(im.height * 1600 / im.width)))
            b = io.BytesIO()
            im.save(b, "JPEG", quality=90)
            frame["jpg"], frame["key"] = b.getvalue(), id(img)
        return frame["jpg"]

    class H(BaseHTTPRequestHandler):
        def _local(self):
            return self.client_address[0] in ("127.0.0.1", "::1", "::ffff:127.0.0.1")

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
            if path == "/apex/click":
                try:
                    remote(("click", float(body.get("x")), float(body.get("y"))))
                    return self._json(dict(ok=True))
                except Exception:
                    return self._json(dict(ok=False), 400)
            if path == "/apex/key":
                k = str(body.get("k", ""))
                if k in ("enter", "back", "left", "right", "up", "down", "esc") or (len(k) == 1 and k.isdigit()):
                    remote(("key", k))
                    return self._json(dict(ok=True))
                return self._json(dict(ok=False), 400)
            U = engine.users
            if not self._local():
                return self._json(dict(ok=False, msg="neznámé"), 404)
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
            if path.startswith(pre) and not self._local():
                return self._send(404, b"not found", "text/plain")
            if path in ("/apex", "/apex.html"):
                return self._file(WEB, "apex.html")
            if path in ("/telefon", "/telefon.html"):
                return self._file(WEB, "telefon.html")
            if path == "/apex/frame.jpg":
                return self._send(200, apex_jpeg(), "image/jpeg")
            if path in ("/fs.js", "/ui.css", "/theme.js"):
                return self._file(WEB, path[1:])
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
            if path in ("/panel2", "/panel2.html", "/venkovni", "/venkovni.html"):
                return self._file(WEB, "panel2.html")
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
            srv = ThreadingHTTPServer(("0.0.0.0", p), make_handler(engine))
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            return srv, p
        except OSError as ex:
            last = ex
    raise last
