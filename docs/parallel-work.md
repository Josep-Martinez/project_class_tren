# Trabajo en paralelo

## Reglas para no bloquearse

- Cada flujo trabaja en su módulo y documentación asignados.
- Las salidas se validan contra `docs/data-contracts.md`.
- Para cambiar un contrato, proponer el cambio en el documento y coordinarlo antes de modificar integraciones.
- No escribir datasets descargados al repositorio; guardar en `data/` local, ignorada por Git.

## Flujo A — Posiciones y GTFS AV

**Propietario:** `backend/app/ingestion/train_feed/` y `docs/data/train-feed.md`.

**Tareas:** descargar snapshots inmutables del GTFS-RT AV/LD/MD; inspeccionar los campos reales; leer el GTFS estático; enlazar viajes; clasificar AV/LD/MD solo con evidencia; normalizar a `TrainObservation`; marcar campos ausentes y feed obsoleto.

**Salida para integración:** ejemplos pequeños anonimizados/sintéticos, documentación de campos/cadencia observada y función adaptadora estable.

## Flujo B — Infraestructura ferroviaria

**Propietario:** `backend/app/ingestion/track_network/` y `docs/data/track-network.md`.

**Tareas:** evaluar IDEAdif/IGN; descargar datos acotados del corredor; registrar fecha, licencia, CRS y esquema; comprobar geometría y conectividad; normalizar a `TrackSegment`; documentar qué no se puede modelar.

**Salida para integración:** capa geográfica reproducible y lista de limitaciones. No generar cantones/ocupación a partir del mapa.

## Flujo C — UI inspirada en Renfe

**Propietario:** `frontend/` y `docs/ui.md`.

**Tareas:** mapa interactivo, selección de tren, capas/leyenda, actualización visible, estados de datos viejos/desconocidos, diseño y accesibilidad. Trabajar con GeoJSON y observaciones sintéticas hasta que A/B entreguen contratos.

## Integración / simulación

**Propietario:** `backend/app/domain/`, `backend/app/simulation/`, `backend/app/api/`.

Solo integrar cuando haya un ejemplo inspeccionable de A y B. Implementar primero escenarios sintéticos: alcance con tren parado, trenes paralelos, vías de sentidos opuestos y cruce por ramal. Resultados explicables, sin mandar órdenes.
