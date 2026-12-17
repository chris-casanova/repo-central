# Pipeline de vlog

Vive dentro de `repo-central`; todos los comandos se corren desde esta carpeta (`pipeline-de-vlog/`).

Le pasas las grabaciones de un periodo (un fin de semana, una semana, un viaje) y el sistema:

1. **Ingesta**: encuentra los videos de esas fechas (usa la fecha que guarda la cámara o el celular).
2. **Análisis**: mide volumen, silencios y cambios de escena; si tienes Whisper instalado, transcribe lo que dices.
3. **Momentos**: elige los mejores tramos de cada grabación (habla, picos de emoción, palabras clave, acción).
4. **Recorte**: renderiza cada momento como corto vertical 9:16 con subtítulos, y arma un video largo horizontal con capítulos. Normaliza el audio y saca miniaturas.
5. **Plan**: reparte los videos en un calendario por plataforma (YouTube, Shorts, TikTok, Reels) con títulos, descripciones y hashtags. Exporta a `.ics` para verlo en tu calendario.
6. **Preview**: una página para ver todo lo que se hizo, aprobar, rechazar o cambiar títulos antes de publicar.
7. **Publicación**: publica lo aprobado a su hora. Por defecto **solo simula**; publicar de verdad requiere activarlo y conectar tus cuentas.

```
grabaciones/ ──▶ ingesta ──▶ análisis ──▶ momentos ──▶ recorte ──▶ plan ──▶ preview ──▶ (tú apruebas) ──▶ publicación
```

## Requisitos

- Python 3.11 o más nuevo (no necesita librerías extra).
- ffmpeg: `brew install ffmpeg` en Mac.
- Opcional, para subtítulos y mejores momentos: `pip install faster-whisper`.

## Uso rápido

```bash
git clone git@github.com:chris-casanova/repo-central.git
cd repo-central/pipeline-de-vlog
python3 -m venv .venv && source .venv/bin/activate
pip install -e .                      # instala el comando `vlog`
pip install faster-whisper            # opcional: transcripción y subtítulos
cp vlog.ejemplo.toml vlog.toml        # y ajusta la carpeta de grabaciones

vlog procesar --entrada ~/Movies/vlog --desde 2026-12-01 --hasta 2026-12-07
vlog preview --servir                 # abre el preview con botones de aprobar
vlog publicar                         # publica (simulado) lo aprobado cuya hora ya llegó
```

Sin instalar nada también funciona: `python3 -m pipeline_vlog procesar …`.

Atajo para la semana: `vlog procesar --ultimos 7`.

## Comandos

| Comando | Qué hace |
|---|---|
| `vlog procesar` | Todo, de la ingesta al preview |
| `vlog ingerir` / `analizar` / `momentos` / `recortar` / `planear` | Cada etapa por separado |
| `vlog preview [--servir]` | Genera el preview; con `--servir` abre un servidor local con botones |
| `vlog aprobar <ids…>` | Aprueba publicaciones (acepta id, plataforma, id de video o `todo`) |
| `vlog rechazar <ids…>` | Las saca del plan |
| `vlog editar <id> --titulo … --fecha 2026-12-20T18:30` | Cambia título, descripción u hora |
| `vlog publicar [--real] [--ignorar-fecha]` | Publica lo aprobado |
| `vlog estado` | Qué etapas ya corrieron y cómo va el plan |
| `vlog youtube-autorizar --secreto client_secret.json` | Conecta tu canal de YouTube (una vez) |

Por defecto los comandos trabajan sobre la corrida más reciente; usa `--corrida 2026-12-01_2026-12-07` para otra.

## Qué deja cada corrida

```
salida/2026-12-01_2026-12-07/
  manifiesto.json   grabaciones encontradas y descartadas
  analisis/         volumen, escenas y transcripción por clip
  momentos.json     tramos elegidos con su puntaje y por qué
  render/           cortos verticales, segmentos, video largo, miniaturas, .srt
  plan.json/.csv/.ics
  preview.html  resumen.md
  publicaciones.log
```

Todo se guarda en archivos, así que puedes volver a correr una etapa sin repetir las demás. El análisis y los renders se reutilizan si no cambió nada.

## Seguridad al publicar

- `publicacion.modo = "simulacion"` por defecto: nada sale a ninguna red.
- Para publicar de verdad hacen falta **las dos cosas**: `modo = "real"` en `vlog.toml` **y** `vlog publicar --real`.
- Con `requiere_aprobacion = true` (por defecto) solo se publica lo que apruebes.
- Las credenciales viven en `~/.config/pipeline-de-vlog/`, fuera del repo.

Cómo conectar cada plataforma: [docs/PUBLICACION.md](docs/PUBLICACION.md).
Cómo dejarlo corriendo solo: [docs/AUTOMATIZAR.md](docs/AUTOMATIZAR.md).
Cómo está hecho por dentro: [docs/ARQUITECTURA.md](docs/ARQUITECTURA.md).
Ideas para lo que sigue: [IDEAS.md](IDEAS.md).

## Pruebas

```bash
make pruebas      # o: python3 -m unittest discover -s tests -t .
```

La prueba de punta a punta genera grabaciones sintéticas con ffmpeg y corre todo el pipeline en segundos.
