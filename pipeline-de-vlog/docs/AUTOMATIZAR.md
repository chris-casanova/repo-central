# Dejarlo corriendo solo

La idea: tú solo grabas y apruebas; lo demás pasa solo.

```
domingo 9 PM   procesar la semana  →  te llega el preview
cuando puedas  aprobar en el preview
cada hora      publicar lo aprobado que ya toca
```

## Mac (launchd)

Guarda esto como `~/Library/LaunchAgents/com.kasanov.vlog.semana.plist` (ajusta las rutas):

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.kasanov.vlog.semana</string>
  <key>WorkingDirectory</key><string>/Users/TU_USUARIO/dev/repo-central/pipeline-de-vlog</string>
  <key>ProgramArguments</key>
  <array>
    <string>/Users/TU_USUARIO/dev/repo-central/pipeline-de-vlog/.venv/bin/vlog</string>
    <string>procesar</string><string>--ultimos</string><string>7</string>
  </array>
  <key>StartCalendarInterval</key><dict><key>Weekday</key><integer>0</integer><key>Hour</key><integer>21</integer><key>Minute</key><integer>0</integer></dict>
  <key>StandardOutPath</key><string>/tmp/vlog-semana.log</string>
  <key>StandardErrorPath</key><string>/tmp/vlog-semana.log</string>
</dict></plist>
```

Y otro igual llamado `com.kasanov.vlog.publicar` con `publicar --real` y `<key>StartInterval</key><integer>3600</integer>` en vez del calendario.

Actívalos con:

```bash
launchctl load ~/Library/LaunchAgents/com.kasanov.vlog.semana.plist
launchctl load ~/Library/LaunchAgents/com.kasanov.vlog.publicar.plist
```

## Linux (cron)

```cron
0 21 * * 0  cd ~/dev/repo-central/pipeline-de-vlog && .venv/bin/vlog procesar --ultimos 7 >> /tmp/vlog.log 2>&1
0 * * * *   cd ~/dev/repo-central/pipeline-de-vlog && .venv/bin/vlog publicar --real   >> /tmp/vlog.log 2>&1
```

## Consejos

- Pon la carpeta de grabaciones en iCloud Drive o Google Drive y que el celular suba ahí: así los videos llegan solos a la compu.
- `vlog publicar` es seguro de correr cuantas veces quieras: solo toca lo aprobado y cuya hora llegó, y no repite lo ya publicado.
- YouTube no necesita que la compu esté prendida a la hora: el video ya va programado.
