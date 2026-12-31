"""Petit serveur qui imite TMDB, pour les tests."""
import json, sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
JPG = bytes.fromhex("ffd8ffe000104a46494600010100000100010000") + b"\0" * 200
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        u = urlparse(self.path); q = parse_qs(u.query); p = u.path
        def send(d, code=200):
            b = d if isinstance(d, bytes) else json.dumps(d).encode(); self.send_response(code); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
        if p.startswith("/img/"): return send(JPG) if "absente" not in p else send(b"<h1>404</h1>", 404)
        if q.get("api_key") != ["bonne"]: return send({}, 401)
        if "/search/" in p: return send({"results": [{"id": 7, "title": "Fiche 7", "name": "Série 7", "release_date": "2000-05-05", "poster_path": "/a.jpg"}]})
        if "/season/" in p: return send({"episodes": [{"episode_number": 1, "name": "Épisode un", "overview": "Début", "still_path": None}, {"episode_number": 2, "name": "Deux", "overview": None, "still_path": "/s.jpg"}]})
        if p.endswith("/configuration"): return send({"ok": 1})
        send({"title": "Fiche 7", "name": "Série 7", "original_title": "Card 7", "overview": "Résumé", "release_date": "2000-05-05", "runtime": 121, "vote_average": 8.2, "poster_path": "/a.jpg", "backdrop_path": "/absente.jpg", "genres": [{"name": "Drame"}, {"name": "Action"}], "belongs_to_collection": None,
              "credits": {"cast": [{"name": "Ada"}, {"name": "Alan"}], "crew": [{"name": "Grace", "job": "Director"}]}, "created_by": [{"name": "Grace"}], "similar": {"results": [{"id": 11}]},
              "release_dates": {"results": [{"iso_3166_1": "FR", "release_dates": [{"certification": ""}, {"certification": "12"}]}]}})
ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
