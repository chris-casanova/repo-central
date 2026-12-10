# Cómo trabajamos

Reglas cortas para no pisarnos. Si algo no funciona, se cambia con un PR a este archivo.

## Repo
- `main` siempre funciona. Nadie hace push directo: todo entra por Pull Request.
- Ramas: `negocio/<nombre>-<tema>` para docs de un negocio, `feat/<tema>` para código, `fix/<tema>` para arreglos.
- Un PR chico se puede autoaprobar si es solo docs de tu propio negocio; código o decisiones compartidas → el otro revisa.

## Cada negocio tiene
- `README.md` con: qué es, estado, quién lidera, próximo paso concreto, repos relacionados.
- Si se toma una decisión importante (dinero, socios, clientes, descartar algo), se registra en `docs/decisiones/`.

## Decisiones
- Archivo `docs/decisiones/AAAA-MM-DD-titulo-corto.md` con: contexto, opciones, qué decidimos y por qué.
- Las decisiones no se borran; si cambian, se escribe una nueva que diga cuál reemplaza.

## Repos de código
- Cada proyecto con código tiene su propio repo y se registra en `repos.yaml`.
- Este repo solo guarda código que es compartido entre negocios o que es pequeño (como `mercados/`).

## Secretos
- Nunca subir llaves de API, contraseñas ni `.env`. Usar `.env` local (está en `.gitignore`) y documentar las variables en `.env.example`.
