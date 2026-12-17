"""Publicación en TikTok con la Content Posting API (subida de archivo directa).

Requiere una app en developers.tiktok.com con el permiso video.publish y un
access token del usuario en ~/.config/pipeline-de-vlog/tiktok.json:
    {"access_token": "act.xxxxx"}
Mientras la app no esté auditada por TikTok, solo puede publicar en privado
(SELF_ONLY); luego se cambia a público desde la app.

Nota: escrito siguiendo la documentación oficial; probarlo primero con un video
de prueba antes de confiarle el calendario.
"""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path

from .base import NoConfigurado, Publicador, leer_credencial

INIT_URL = "https://open.tiktokapis.com/v2/post/publish/video/init/"
MAX_UN_TROZO = 64 * 1024 * 1024


class PublicadorTikTok(Publicador):
    programa_nativo = False

    def verificar(self) -> None:
        cred = leer_credencial("tiktok")
        if not cred or not cred.get("access_token"):
            raise NoConfigurado("TikTok no está autorizado: falta ~/.config/pipeline-de-vlog/tiktok.json (ver docs/PUBLICACION.md)")

    def publicar(self, item: dict) -> dict:
        self.verificar()
        token = leer_credencial("tiktok")["access_token"]
        ruta = Path(item["ruta"])
        tam = ruta.stat().st_size
        if tam > MAX_UN_TROZO:
            raise RuntimeError("El video pesa más de 64 MB; baja la calidad (recorte.crf) o la duración")
        cuerpo = {
            "post_info": {
                "title": (item["titulo"] + "\n\n" + item["descripcion"])[:2200],
                "privacy_level": self.cfg["publicacion"]["tiktok_privacidad"],
                "disable_comment": False,
                "disable_duet": False,
                "disable_stitch": False,
            },
            "source_info": {"source": "FILE_UPLOAD", "video_size": tam, "chunk_size": tam, "total_chunk_count": 1},
        }
        req = urllib.request.Request(INIT_URL, data=json.dumps(cuerpo).encode(), method="POST", headers={
            "Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"})
        with urllib.request.urlopen(req, timeout=60) as r:
            datos = json.loads(r.read())
        if datos.get("error", {}).get("code") not in (None, "ok"):
            raise RuntimeError(f"TikTok rechazó la publicación: {datos['error']}")
        upload_url, publish_id = datos["data"]["upload_url"], datos["data"]["publish_id"]
        with ruta.open("rb") as fh:
            put = urllib.request.Request(upload_url, data=fh, method="PUT", headers={
                "Content-Type": "video/mp4", "Content-Length": str(tam),
                "Content-Range": f"bytes 0-{tam - 1}/{tam}"})
            urllib.request.urlopen(put, timeout=3600).read()
        return {"id": publish_id, "url": None}
