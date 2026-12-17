# Pipeline de vlog dentro de repo-central

**Fecha:** 2026-12-17
**Decide:** Chris

## Contexto
Chris pidió un sistema al que se le pasan las grabaciones de un periodo y hace el recorte, el plan de publicaciones, un preview y la publicación. La regla de `docs/acuerdos.md` dice que cada proyecto con código tiene su propio repo.

## Opciones
1. Repo aparte `pipeline-de-vlog`.
2. Carpeta `pipeline-de-vlog/` dentro de este repo.

## Qué decidimos y por qué
Opción 2, por decisión de Chris: queda junto a los demás proyectos y se puede reutilizar para los lives de TikTok del negocio Pokémon TCG y para otros canales. No tiene dependencias de Python fuera de la librería estándar, así que no afecta `requirements.txt` ni las pruebas de `mercados/`.

Si crece mucho, se puede mover a su propio repo con `git subtree split` sin perder historial.
