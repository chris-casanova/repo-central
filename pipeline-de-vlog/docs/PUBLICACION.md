# Conectar las plataformas para publicar de verdad

Mientras no hagas esto, `vlog publicar` solo simula. Haz primero una prueba con un video que no te importe.

## 1. Activar el modo real

En `vlog.toml`:

```toml
[publicacion]
modo = "real"
```

Y publica con `vlog publicar --real`. Sin las dos cosas, simula.

## 2. YouTube (videos largos y Shorts)

1. En [Google Cloud Console](https://console.cloud.google.com/) crea un proyecto y habilita **YouTube Data API v3**.
2. En *Pantalla de consentimiento OAuth* elige tipo externo y agrégate como usuario de prueba.
3. En *Credenciales* crea un **ID de cliente OAuth** de tipo *App de escritorio* y descarga el JSON.
4. Corre una vez:
   ```bash
   vlog youtube-autorizar --secreto ~/Downloads/client_secret_xxx.json
   ```
   Se abre el navegador, eliges tu canal y queda guardado en `~/.config/pipeline-de-vlog/youtube.json`.

Cómo se comporta:
- Sube como **privado con fecha de publicación**: YouTube lo hace público solo a la hora del plan, aunque tu compu esté apagada. Por eso los aprobados de YouTube se suben en cuanto corres `vlog publicar --real`.
- La cuota gratis de la API alcanza para unas 6 subidas al día.
- Las miniaturas personalizadas requieren tener el canal verificado; si no, se usa la automática.

## 3. TikTok

1. En [developers.tiktok.com](https://developers.tiktok.com/) crea una app y agrega el producto **Content Posting API** con el permiso `video.publish`.
2. Obtén un access token de tu cuenta (Login Kit) y guárdalo en `~/.config/pipeline-de-vlog/tiktok.json`:
   ```json
   {"access_token": "act.xxxxxx"}
   ```
3. Mientras TikTok no audite la app, los videos se publican **solo para ti** (`tiktok_privacidad = "SELF_ONLY"`); después los cambias a público desde la app. Tras la auditoría puedes poner `PUBLIC_TO_EVERYONE`.

El token caduca cada 24 h; refrescarlo automáticamente está en [IDEAS.md](../IDEAS.md).

## 4. Instagram Reels (manual por ahora)

Con `metodo = "manual"` el pipeline deja en `salida/<corrida>/para_subir/<fecha>/instagram_reels/` el video y un `.txt` con el texto listo para copiar. Si esa carpeta está dentro de iCloud Drive o Google Drive, te llega al celular.

La publicación automática en Instagram necesita una cuenta profesional ligada a una página de Facebook y la Graph API; está en [IDEAS.md](../IDEAS.md).

## Seguridad

- Las credenciales están en `~/.config/pipeline-de-vlog/` con permisos `600`, fuera del repo (y `.gitignore` bloquea `client_secret*.json`).
- Para revocar acceso: en tu cuenta de Google, *Seguridad → Apps con acceso*; en TikTok, *Configuración → Seguridad → Apps*.
