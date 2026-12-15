# Interfaz de usuario

## Objetivo visual

Tomar como referencia el mapa de [Renfe Tiempo Real](https://tiempo-real.renfe.com/): mapa central, panel de selección, capas, trenes clicables, detalle contextual y controles de actualización. El contenido debe identificar que la aplicación muestra AV y que los datos vienen de fuentes públicas.

## Pantallas iniciales

1. **Mapa:** trenes AV visibles, fecha/hora de feed, filtros, leyenda, estado de fuente y red disponible.
2. **Detalle de tren:** ID de viaje, categoría clasificada, origen/destino GTFS si se resolvieron, última posición y flags de calidad.
3. **Conflictos experimentales:** evento candidato, trenes implicados, recurso/tramo candidato, horizonte, explicación, supuestos y confianza.
4. **Estado de datos:** feed atrasado, no disponible, campos faltantes, viaje no clasificado y map match ambiguo.

No usar rojo/verde para sugerir “peligro/seguro” con datos incompletos. No mostrar un indicador tranquilizador cuando no se sabe la vía o la posición está vieja.
