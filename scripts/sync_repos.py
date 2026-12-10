#!/usr/bin/env python3
"""Clona o actualiza todos los repos de repos.yaml dentro de ./repos.

Uso:
    python scripts/sync_repos.py            # clona faltantes, pull de existentes
    python scripts/sync_repos.py --status   # solo muestra estado
    python scripts/sync_repos.py --solo my-pantry
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent
DESTINO = RAIZ / "repos"


def git(*args: str, cwd: Path | None = None) -> tuple[int, str]:
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


def cargar_registro() -> list[dict]:
    with open(RAIZ / "repos.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f).get("repos", [])


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--status", action="store_true", help="solo mostrar estado")
    p.add_argument("--solo", help="procesar solo este repo")
    a = p.parse_args()

    DESTINO.mkdir(exist_ok=True)
    errores = 0
    for repo in cargar_registro():
        nombre, url = repo["nombre"], (repo.get("url") or "").strip()
        if a.solo and nombre != a.solo:
            continue
        ruta = DESTINO / nombre
        if not url:
            print(f"⏭  {nombre}: sin URL en repos.yaml, lo salto")
            continue

        if not ruta.exists():
            if a.status:
                print(f"·  {nombre}: no clonado")
                continue
            code, out = git("clone", url, str(ruta))
            print(f"{'✅' if code == 0 else '❌'} {nombre}: clonado" if code == 0 else f"❌ {nombre}: {out}")
            errores += code != 0
            continue

        _, rama = git("rev-parse", "--abbrev-ref", "HEAD", cwd=ruta)
        _, cambios = git("status", "--porcelain", cwd=ruta)
        pendiente = f" · {len(cambios.splitlines())} cambios sin commit" if cambios else ""
        if a.status:
            print(f"·  {nombre} [{rama}]{pendiente}")
            continue
        code, out = git("pull", "--ff-only", cwd=ruta)
        estado = "al día" if "Already up to date" in out else "actualizado"
        print(f"{'✅' if code == 0 else '⚠️ '} {nombre} [{rama}]: {estado if code == 0 else out}{pendiente}")
        errores += code != 0
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
