# Ideas extra

Cosas que no están todavía y que harían el sistema más completo. Están ordenadas por lo que más ayudaría con menos trabajo.

## Primero (alto impacto, poco esfuerzo)

1. **Títulos, ganchos y descripciones con Claude**. Mandar la transcripción de cada momento a la API de Claude y pedir 3 títulos, el gancho de los primeros 3 segundos y la descripción en tu estilo. Hoy el título sale de una plantilla con las palabras más repetidas.
2. **Aviso cuando el preview está listo**. Al terminar `procesar`, mandar un correo o mensaje de Telegram con el resumen y el link del preview, para aprobar desde el celular.
3. **Velocidad en Mac**. Usar `h264_videotoolbox` (el chip de la Mac) en lugar de `libx264`: renders varias veces más rápidos. Sería una opción `recorte.codec`.
4. **Lugar en el título**. Muchos celulares guardan GPS en el video; convertirlo en "Progreso, Yucatán" para títulos y hashtags.
5. **Carpeta vigilada**. Un modo `vlog vigilar` que detecte grabaciones nuevas y vaya analizando durante la semana, así el domingo solo falta renderizar.

## Mejor contenido

6. **Recorte vertical inteligente**. Detectar caras o al sujeto principal y mover el recorte 9:16 para seguirlo, en lugar de centrar o usar fondo borroso.
7. **Gancho al inicio**. Detectar la frase más fuerte del momento y ponerla como texto grande en el primer segundo.
8. **Música de fondo con "ducking"**. Una carpeta de música libre de derechos; bajarle volumen automáticamente cuando hablas.
9. **Limpieza de audio**. Quitar ruido de viento y fondo con los filtros `afftdn` o `arnndn` de ffmpeg.
10. **Estabilización y color**. `vidstab` para videos movidos y una corrección de color común para que todos los clips se vean parecidos.
11. **Quitar tomas repetidas**. Detectar cuando grabaste lo mismo dos veces y quedarte con la mejor.
12. **Subtítulos en inglés**. Whisper puede traducir; un segundo .srt duplica el alcance en YouTube.
13. **Miniaturas con texto**. Elegir el cuadro con mejor cara/expresión y ponerle 2-3 palabras grandes.

## Publicación

14. **Instagram Reels automático** con la Graph API (cuenta profesional + página de Facebook).
15. **Refrescar el token de TikTok** solo (caduca cada 24 h) con el refresh token.
16. **Facebook Reels y X** como adaptadores nuevos.
17. **Mejor horario por datos**. Leer las estadísticas de YouTube y TikTok y mover los horarios del plan a cuando tu público está activo.
18. **Aprender de lo que funciona**. Guardar vistas y retención por video y ajustar los pesos del puntaje de momentos (volumen, habla, emoción…) según lo que mejor rindió.
19. **Pruebas A/B de títulos y miniaturas** en YouTube.

## Organización

20. **Integrarlo al repo-central** como un módulo más, con su tablero de estado.
21. **Panel web** con todas las corridas, el calendario y métricas, en lugar de un preview por corrida.
22. **Series y episodios**: numerar automáticamente ("Semana 12") y mantener una lista de reproducción por serie.
23. **Privacidad**: desenfocar caras de desconocidos y placas de autos antes de publicar.
24. **Revisión de derechos**: avisar si un momento tiene música comercial de fondo (riesgo de que YouTube o TikTok lo silencien).

## Reusar el sistema para tus otros proyectos

25. **Lives de TikTok de cartas Pokémon**. Pasar la grabación de un live y sacar los mejores momentos (aperturas de sobres, cartas buenas) como cortos. Bastaría agregar palabras clave como "holo", "full art", "no puede ser".
26. **Canal de historias con IA**. Usar la etapa de plan y publicación para los videos que genere ese sistema, aunque no vengan de grabaciones.
27. **Varias cámaras**. Sincronizar por audio grabaciones del celular y otra cámara del mismo momento y alternar ángulos.
