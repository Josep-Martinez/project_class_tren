# Flujo de datos de trenes AV

## Fuentes

- Dataset Renfe AV/LD/MD: <https://data.renfe.com/es/dataset/posicion-vehiculos-av-ld-md>
- JSON GTFS-RT: <https://gtfsrt.renfe.com/vehicle_positions_LD.json>
- GTFS estático NAP: <https://nap.transportes.gob.es/ConjuntoDato/Detail/897>
- GTFS estático oficial de Renfe Data: <https://data.renfe.com/es/dataset/horarios-alta-velocidad-larga-distancia-media-distancia>
- Recurso ZIP enlazado desde Renfe Data: <https://ssl.renfe.com/gtransit/Fichero_AV_LD/google_transit.zip>

El feed dinámico agrupa Alta Velocidad, Larga Distancia y Media Distancia. La ficha declara una actualización cada 15 s. En cada captura hay que inspeccionar qué campos aparecen realmente; `speed`, `trip_id` u otros pueden ser opcionales. No asumir que velocidad está disponible.

## Primera implementación

El adaptador se ejecuta desde la raíz del repositorio. Para descargar y archivar el GTFS estático oficial, cruzarlo con las posiciones e inspeccionar el corredor valenciano:

```bash
python3 -m backend.app.ingestion.train_feed \
  --download-static-gtfs \
  --corridor-csv /ruta/a/malla_10m_lav_valenciana.csv \
  --context-geojson /ruta/a/export.geojson
```

Cada ejecución guarda sin sobrescribir:

- El JSON original en `data/raw/trains/`.
- Metadatos de captura junto al original: URL, hora de recepción UTC, estado HTTP, ETag/Last-Modified si existen, tamaño y SHA-256.
- Observaciones normalizadas en `data/processed/trains/`.

Las carpetas `data/` son locales e ignoradas por Git. La inspección incluye campos observados, IDs duplicados, viajes sin resolver, coordenadas ausentes/inválidas y frescura. El prototipo marca un feed como `stale` si tiene más de 60 segundos según el timestamp de cabecera; ese umbral es una regla de calidad configurable del prototipo, no una garantía de la fuente.

El recurso estático puede descargarse desde Renfe Data sin depender de la descarga autenticada del NAP. El adaptador enlaza `tripId` exactamente con `trips.txt`, sigue `route_id` a `routes.txt` y aplica un mapa explícito de `route_short_name`: `AVE`, `AVE Euromed`, `AVLO`, `AVANT` y `AVANT EXP` → `AV`; `Intercity` → `LD`; `Regional` → `MD`. Las etiquetas nuevas o ambiguas siguen como `unknown`; no se clasifican por el formato del ID ni por coordenadas. El ZIP inspeccionado contiene `routes.txt` y `trips.txt`, pero no `shapes.txt`, así que no aporta geometría GTFS de cada viaje.

### Captura comprobada

En una captura del 15/12/2026 a las 17:20:04 UTC, el feed devolvió 223 entidades. Las 223 tenían `tripId` y coordenadas dentro de rango; se observaron IDs de entidad duplicados. Los campos presentes incluían `tripId`, latitud, longitud, estado, `stopId`, ID y etiqueta del vehículo. No aparecieron velocidad ni timestamp individual de vehículo en esa captura, por lo que ambos quedan vacíos. El cruce encontró 222 de 223 viajes: 79 `AV`, 45 `LD`, 98 `MD` y uno sin resolver.

La cabecera GTFS tenía timestamp 16:19:56 UTC: la captura llegó unos 3.608 segundos después según ese reloj y la respuesta HTTP declaró `Last-Modified` a las 17:19:56 UTC, unos 8 segundos antes de la recepción. El adaptador registra la discrepancia (`header_stale_http_recent`); hasta aclarar el desfase del timestamp GTFS, la frescura global debe tratarse como incierta.

Pruebas locales del parser y del archivo inmutable:

```bash
python3 -m unittest discover -s backend/tests -v
```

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
