# 2026-12-09 · Crear un repo central para los negocios en común

**Contexto:** Tenemos varias ideas y proyectos juntos (my-pantry, MCP + consultoría, Pokémon TCG, análisis de mercados) y el contexto está repartido entre chats, notas y repos sueltos.

**Decisión:** Un repo `repo-central` compartido entre los dos que funcione como índice: estado de cada negocio, decisiones, y un registro (`repos.yaml`) de los repos de código, que se sincronizan localmente con `scripts/sync_repos.py`.

**Por qué no submódulos:** dan lata al clonar y actualizar; un script que clona en `./repos/` (ignorado) es más simple y cada repo sigue siendo independiente.

**Pendiente:** que Fer confirme y agregue la URL de my-pantry.
