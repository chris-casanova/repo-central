from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path

from .base import Publicador


class PublicadorManual(Publicador):
    """Para plataformas sin API configurada (p. ej. Instagram).

    Deja el video y el texto listos en una carpeta por día para subirlos a mano
    (o sincronizarlos al teléfono con iCloud/Drive).
    """

    programa_nativo = True  # se puede dejar listo antes de la fecha

    def publicar(self, item: dict) -> dict:
        fecha = datetime.fromisoformat(item["fecha"])
        destino = self.carpeta / self.cfg["publicacion"]["carpeta_manual"] / fecha.strftime("%Y-%m-%d") / item["plataforma"]
        destino.mkdir(parents=True, exist_ok=True)
        video = destino / f"{fecha.strftime('%H%M')}_{Path(item['ruta']).name}"
        shutil.copy2(item["ruta"], video)
        texto = f"{item['titulo']}\n\n{item['descripcion']}\n"
        (destino / f"{video.stem}.txt").write_text(texto, encoding="utf-8")
        return {"id": f"manual-{video.stem}", "url": video.as_uri()}
