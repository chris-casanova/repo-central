"""Publicación en YouTube (videos largos y Shorts) con la YouTube Data API v3.

Sube el video como privado con `publishAt`, así YouTube lo publica solo a la hora
del plan. Se autoriza una vez con `vlog youtube-autorizar` (ver docs/PUBLICACION.md).

Nota: escrito siguiendo la documentación oficial; probarlo primero con un video
de prueba antes de confiarle el calendario.
"""
from __future__ import annotations

import json
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from .base import NoConfigurado, Publicador, guardar_credencial, leer_credencial

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
THUMB_URL = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set"
SCOPE = "https://www.googleapis.com/auth/youtube.upload"


def _post_form(url: str, datos: dict) -> dict:
    req = urllib.request.Request(url, data=urllib.parse.urlencode(datos).encode(), method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def autorizar(client_secret_json: str | Path, puerto: int = 8766) -> Path:
    """Flujo OAuth de app de escritorio: abre el navegador y guarda el refresh token."""
    datos = json.loads(Path(client_secret_json).read_text())
    app = datos.get("installed") or datos.get("web") or {}
    client_id, client_secret = app["client_id"], app["client_secret"]
    redirect = f"http://127.0.0.1:{puerto}"
    estado = secrets.token_urlsafe(16)
    url = AUTH_URL + "?" + urllib.parse.urlencode({
        "client_id": client_id, "redirect_uri": redirect, "response_type": "code",
        "scope": SCOPE, "access_type": "offline", "prompt": "consent", "state": estado,
    })
    recibido: dict = {}

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            recibido.update({k: v[0] for k, v in q.items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write("Listo, ya puedes cerrar esta pestaña.".encode())

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", puerto), H)
    print("Abre este enlace si no se abrió solo:\n" + url)
    webbrowser.open(url)
    while "code" not in recibido and "error" not in recibido:
        srv.handle_request()
    srv.server_close()
    if recibido.get("state") != estado or "code" not in recibido:
        raise NoConfigurado(f"Autorización cancelada o inválida: {recibido.get('error', 'estado no coincide')}")
    tok = _post_form(TOKEN_URL, {
        "code": recibido["code"], "client_id": client_id, "client_secret": client_secret,
        "redirect_uri": redirect, "grant_type": "authorization_code",
    })
    return guardar_credencial("youtube", {
        "client_id": client_id, "client_secret": client_secret, "refresh_token": tok["refresh_token"],
    })


class PublicadorYouTube(Publicador):
    programa_nativo = True

    def verificar(self) -> None:
        cred = leer_credencial("youtube")
        if not cred or "refresh_token" not in cred:
            raise NoConfigurado("YouTube no está autorizado. Corre: vlog youtube-autorizar --secreto client_secret.json")

    def _token(self) -> str:
        cred = leer_credencial("youtube")
        if not cred:
            self.verificar()
        tok = _post_form(TOKEN_URL, {
            "client_id": cred["client_id"], "client_secret": cred["client_secret"],
            "refresh_token": cred["refresh_token"], "grant_type": "refresh_token",
        })
        return tok["access_token"]

    def publicar(self, item: dict) -> dict:
        self.verificar()
        token = self._token()
        ruta = Path(item["ruta"])
        tam = ruta.stat().st_size
        cuando = datetime.fromisoformat(item["fecha"]).astimezone(timezone.utc)
        privacidad = self.cfg["publicacion"]["youtube_privacidad"]
        status = {"privacyStatus": privacidad, "selfDeclaredMadeForKids": False}
        if privacidad == "private" and cuando > datetime.now(timezone.utc):
            status["publishAt"] = cuando.strftime("%Y-%m-%dT%H:%M:%S.000Z")
        cuerpo = {
            "snippet": {
                "title": item["titulo"][:100],
                "description": item["descripcion"][:5000],
                "tags": [h.lstrip("#") for h in item.get("hashtags", [])][:15],
                "categoryId": self.cfg["publicacion"]["categoria_youtube"],
            },
            "status": status,
        }
        inicio = urllib.request.Request(
            UPLOAD_URL + "?uploadType=resumable&part=snippet,status",
            data=json.dumps(cuerpo).encode(), method="POST",
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json; charset=UTF-8",
                "X-Upload-Content-Type": "video/mp4",
                "X-Upload-Content-Length": str(tam),
            },
        )
        with urllib.request.urlopen(inicio, timeout=60) as r:
            sesion = r.headers["Location"]
        for intento in range(3):
            try:
                with ruta.open("rb") as fh:
                    subida = urllib.request.Request(sesion, data=fh, method="PUT", headers={
                        "Content-Type": "video/mp4", "Content-Length": str(tam)})
                    with urllib.request.urlopen(subida, timeout=3600) as r:
                        video = json.loads(r.read())
                break
            except urllib.error.URLError:
                if intento == 2:
                    raise
                time.sleep(5 * (intento + 1))
        vid = video["id"]
        mini = item.get("miniatura")
        if mini and Path(mini).exists():
            try:  # requiere cuenta verificada; si falla no pasa nada
                req = urllib.request.Request(f"{THUMB_URL}?videoId={vid}", data=Path(mini).read_bytes(), method="POST",
                                             headers={"Authorization": f"Bearer {token}", "Content-Type": "image/jpeg"})
                urllib.request.urlopen(req, timeout=60).read()
            except urllib.error.URLError:
                pass
        url = f"https://youtube.com/shorts/{vid}" if item["plataforma"] == "youtube_shorts" else f"https://youtu.be/{vid}"
        return {"id": vid, "url": url}
