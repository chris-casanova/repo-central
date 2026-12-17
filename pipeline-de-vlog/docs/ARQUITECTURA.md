# Arquitectura

## Principios

- **Sin dependencias**: solo librería estándar de Python + ffmpeg. Whisper es opcional.
- **Todo en archivos**: cada etapa lee el JSON de la anterior y escribe el suyo en la carpeta de la corrida. Se puede inspeccionar, editar a mano y repetir cualquier etapa.
- **Idempotente**: el análisis se guarda por clip y los renders llevan una huella en el nombre; si nada cambió, no se repite.
- **Seguro por defecto**: la publicación simula hasta que se activa a propósito, y nada se publica sin aprobación.

## Módulos

| Archivo | Etapa | Entrada → salida |
|---|---|---|
| `config.py` | – | `vlog.toml` mezclado sobre valores por defecto, con validación |
| `corrida.py` | – | carpeta `salida/<desde>_<hasta>/`, `estado.json` |
| `media.py` | – | envoltorios de ffprobe/ffmpeg |
| `ingesta.py` | 1 | carpeta de videos → `manifiesto.json` |
| `analisis.py` | 2 | manifiesto → `analisis/<clip>.json` (+ `.srt`) |
| `momentos.py` | 3 | análisis → `momentos.json` |
| `recorte.py` | 4 | momentos → `render/*.mp4`, `salidas.json` |
| `plan.py` | 5 | salidas → `plan.json`, `plan.csv`, `plan.ics` |
| `preview.py` | 6 | todo → `preview.html`, `resumen.md`, servidor local |
| `publicar.py` + `publicadores/` | 7 | plan aprobado → plataformas, `publicaciones.log` |

## Cómo se eligen los momentos

El audio se divide en ventanas de 0.5 s. Cada ventana recibe un puntaje:

```
0.35·volumen + 0.25·habla + 0.20·emoción + 0.10·cambio de escena + 0.40·palabra clave
```

- **volumen**: qué tan arriba del silencio está.
- **habla**: hay transcripción en ese instante (sin Whisper se aproxima con el volumen).
- **emoción**: pico de volumen respecto a lo normal de ese clip (risas, gritos, música).
- **cambio de escena**: hubo un corte o movimiento fuerte cerca.
- **palabra clave**: dijiste alguna de `momentos.palabras_clave`.

Las ventanas que pasan `puntaje_min` se juntan en regiones (tolerando huecos de 1.5 s). Las regiones largas se parten tomando la mejor sub-ventana de `duracion_max`; las cortas se alargan a `duracion_min`. Si hay transcripción, los bordes se mueven para no cortar a media frase. Al final se toman los mejores por clip y en total, y se ordenan cronológicamente.

## Render

- **Vertical 9:16**: modo `desenfoque` (el video completo sobre una copia borrosa que llena la pantalla) o `recorte` (centro de la imagen).
- **Horizontal 16:9**: con barras si hace falta; estos segmentos se concatenan sin recodificar para el video largo.
- Audio normalizado a −14 LUFS, fundidos de entrada y salida, subtítulos quemados con libass, `+faststart` para que carguen rápido en web.
- Clips sin audio reciben una pista silenciosa (algunas plataformas la exigen).

## Plan

Por plataforma se generan horarios (días + horas, `max_por_dia`) desde `plan.inicio` durante `horizonte_dias`, y se asignan los videos por puntaje o en orden cronológico. Al replanear se conservan aprobaciones, ediciones y lo ya publicado.

## Publicadores

| Plataforma | Adaptador | Notas |
|---|---|---|
| youtube, youtube_shorts | `youtube.py` | Data API v3, subida reanudable, `publishAt` para que YouTube lo publique solo |
| tiktok | `tiktok.py` | Content Posting API, subida directa; privado mientras la app no esté auditada |
| instagram_reels y otras | `manual.py` | deja video + texto en `para_subir/<fecha>/<plataforma>/` |
| cualquiera en simulación | `simulacion.py` | no sale nada a internet |

Agregar una plataforma = una clase con `verificar()` y `publicar(item)` registrada en `publicadores/__init__.py`.
