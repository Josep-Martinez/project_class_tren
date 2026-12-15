# Flujo de datos de trenes AV

## Fuentes

- Dataset Renfe AV/LD/MD: <https://data.renfe.com/es/dataset/posicion-vehiculos-av-ld-md>
- JSON GTFS-RT: <https://gtfsrt.renfe.com/vehicle_positions_LD.json>
- GTFS estático NAP: <https://nap.transportes.gob.es/ConjuntoDato/Detail/897>

El feed dinámico agrupa Alta Velocidad, Larga Distancia y Media Distancia. La ficha declara una actualización cada 15 s. En cada captura hay que inspeccionar qué campos aparecen realmente; `speed`, `trip_id` u otros pueden ser opcionales. No asumir que velocidad está disponible.

## Tareas del flujo

1. Guardar JSON original sin editar y sin sobrescribir; registrar hora UTC, URL, ETag/Last-Modified y checksum cuando existan.
2. Informar `header.timestamp`, número de entidades, campos, duplicados, coordenadas inválidas y antigüedad.
3. Enlazar `trip_id` con GTFS estático; describir con qué campos se distingue AV de LD/MD y cuáles quedan sin clasificar.
4. Normalizar observaciones al contrato `TrainObservation`.
5. Capturar al menos dos actualizaciones sucesivas antes de intentar estimar movimiento.

## Criterios de salida

- Parser tolera campos ausentes y conserva `raw_ref`.
- Clasificación reproducible; ambiguos quedan `unknown`.
- Descargas repetidas no destruyen capturas previas.
- El cálculo de velocidad es un dato derivado separado, no una propiedad fuente.
