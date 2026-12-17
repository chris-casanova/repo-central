# Repo Central · Chris + Fer

Repo central para administrar los negocios y proyectos que tenemos en común.
Aquí vive **lo que decidimos, en qué estado va cada cosa y dónde está el código**.
El código de cada proyecto sigue en su propio repo; este repo los conecta.

## Negocios y proyectos

| Proyecto | Estado | Lidera | Carpeta | Repo de código |
|---|---|---|---|---|
| Análisis de mercados (bolsa + cripto) | 🟡 Idea / arrancando | Chris + Fer | [negocios/analisis-mercados](negocios/analisis-mercados) | este repo (`mercados/`) |
| Tienda Pokémon TCG + lives TikTok | 🟡 Idea | Chris + Fer | [negocios/pokemon-tcg](negocios/pokemon-tcg) | — |
| MCP + consultoría | 🟠 En evaluación | Fer | [negocios/mcp-consultoria](negocios/mcp-consultoria) | — |
| my-pantry | 🟢 En desarrollo | Fer | [negocios/my-pantry](negocios/my-pantry) | ver `repos.yaml` |
| Pipeline de vlog (grabaciones → cortos → publicación) | 🟢 Activo | Chris | [pipeline-de-vlog](pipeline-de-vlog) | este repo (`pipeline-de-vlog/`) |

Leyenda: 🟡 idea · 🟠 evaluando · 🟢 activo · 🔵 en pausa · ⚫ descartado

## Estructura

```
repo-central/
├── negocios/            # una carpeta por negocio: estado, decisiones, próximos pasos
│   └── _plantilla.md    # copia esto para un negocio nuevo
├── docs/
│   ├── acuerdos.md      # cómo trabajamos (ramas, PRs, quién decide qué)
│   └── decisiones/      # registro de decisiones importantes (una por archivo)
├── repos.yaml           # registro de TODOS nuestros repos relacionados
├── scripts/
│   └── sync_repos.py    # clona/actualiza todos los repos del registro en ./repos
├── mercados/            # código del análisis de bolsa y cripto
├── pipeline-de-vlog/    # sistema de vlog: recorte, plan, preview y publicación
├── config/watchlist.yaml
├── reportes/            # salidas generadas (CSV / Markdown)
└── tests/
```

## Conectar con nuestros otros repos

Todos los repos relacionados están en [`repos.yaml`](repos.yaml). Para tenerlos todos juntos en tu máquina:

```bash
python scripts/sync_repos.py          # clona los que falten y hace pull de los demás
python scripts/sync_repos.py --status # solo muestra rama y cambios pendientes de cada uno
```

Se clonan en `./repos/` (ignorado por git), así este repo no se vuelve pesado ni hay que pelearse con submódulos.
Para agregar un repo nuevo: añádelo a `repos.yaml` y haz PR.

## Arranque rápido (análisis de mercados)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m mercados.escenario_2030            # usa config/watchlist.yaml
python -m mercados.escenario_2030 --multiplo 4 --meta 2030
pytest
```

Genera `reportes/escenario_<fecha>.md` y `.csv`.

> ⚠️ Esto es una herramienta de análisis para aprender y explorar escenarios, no una recomendación de inversión.
