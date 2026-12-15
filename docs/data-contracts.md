# Contratos de datos

Los contratos son la frontera de coordinación entre los flujos de datos. Campos fuente opcionales deben seguir siendo opcionales.

## `TrainObservation`

| Campo | Tipo | Notas |
|---|---|---|
| `source` | string | Identificador del feed y URL. |
| `feed_timestamp_utc` | datetime nullable | Timestamp del feed; conservar offset original también si existe. |
| `received_at_utc` | datetime | Momento de captura local. |
| `vehicle_timestamp_utc` | datetime nullable | Solo si lo da el feed. |
| `entity_id` | string | ID de entidad del feed, si está presente. |
| `trip_id` | string nullable | Identificador de viaje GTFS. |
| `vehicle_id` | string nullable | Identificador del vehículo. |
| `service_class` | enum AV/LD/MD/unknown | Guardar método/confianza de clasificación. |
| `latitude`, `longitude` | float nullable | Coordenada recibida. |
| `speed_mps` | float nullable | Solo velocidad fuente; no rellenar con velocidad estimada. |
| `status` | string nullable | Estado fuente. |
| `raw_ref` | string | Ruta/ID a snapshot inmutable. |
| `quality_flags` | list[string] | `stale`, `missing_timestamp`, `invalid_coordinate`, `unmatched_trip`, etc. |

Velocidad derivada va en campos distintos (`estimated_speed_mps`, `method`, `window_s`, `quality`) y no reemplaza la velocidad fuente.

## `TrackSegment`

| Campo | Tipo | Notas |
|---|---|---|
| `segment_id` | string | ID original de la fuente. |
| `source`, `source_version` | string | Procedencia/versionado. |
| `geometry` | LineString + CRS | Geometría pública. |
| `from_node_id`, `to_node_id` | string nullable | Solo cuando la fuente los define. |
| `number_of_tracks` | nullable | Número declarado de vías; no indica vía ocupada. |
| `gauge`, `electrified`, `line_ref` | source values nullable | No inferir si no están disponibles. |
| `quality_flags` | list[string] | Conectividad/precisión/validez geométrica. |

## `TrackMatch` y `ConflictCandidate`

- `TrackMatch` es una hipótesis: `candidate_segment_id`, `method`, `score`, `alternatives`, `status=matched|ambiguous|unmatched`.
- `ConflictCandidate` registra trenes, recursos/segmentos candidatos, intervalo temporal estimado, supuestos, calidad, explicación y `status=unknown|watch|potential_conflict`.
- No existe estado `safe` en el prototipo.
- No modelar un cantón o autorización como dato si la fuente no lo proporciona.
