# Análisis de mercados: bolsa + cripto

**Estado:** 🟡 idea / arrancando
**Lidera:** Chris + Fer
**Código:** `mercados/` en este repo

## Qué es
Procesar acciones, índices y criptos para medir cuánto han crecido de verdad y contrastarlo con escenarios tipo
**"¿qué pasa si para 2030 la economía (o este activo) se cuadruplica?"**.

## La pregunta del ×4 en números
Para que algo se multiplique por 4 entre finales de 2026 y finales de 2030 (4 años) necesita crecer **~41% al año**, cada año.

Como referencia, el FMI proyecta que la economía mundial crezca alrededor de 3% en 2026 y 3.4% en 2027.
A ~3% anual, la economía mundial tarda unos **47 años** en cuadruplicarse. Así que un ×4 de la economía para 2030 sería algo
sin precedente; lo interesante es medir **qué activos sí han crecido a ese ritmo** (algunas acciones de tecnología, algunas
criptos en ciertos periodos) y con cuánta volatilidad y caídas.

Eso es lo que calcula `python -m mercados.escenario_2030`:

| Métrica | Qué significa |
|---|---|
| CAGR 5a / 10a | Crecimiento anual compuesto real del activo |
| CAGR requerido | Lo que necesitaría crecer al año para llegar al múltiplo meta en el año meta |
| Años al múltiplo | A su ritmo histórico, cuántos años tardaría en hacer ×N |
| Proyección | Valor en el año meta si sigue a su ritmo histórico |
| Volatilidad anual | Qué tanto se mueve el precio (riesgo) |
| Caída máxima | La peor caída desde un máximo (ej. −75% = de 100 a 25) |
| PIB mundial | Datos del Banco Mundial para comparar contra "la economía" |

## Ideas para siguientes versiones
- [ ] Dashboard (Streamlit o una página) con gráficas por activo
- [ ] Ajustar por inflación (crecimiento real vs nominal)
- [ ] Comparar contra S&P 500 / NAFTRAC como referencia
- [ ] Alertas: avisar cuando un activo cae X% desde su máximo
- [ ] Correr el reporte automático cada semana (GitHub Actions)

## Bitácora
- 2026-12-09: idea registrada y primera versión del script.

> No es recomendación de inversión: es para entender números y escenarios.
