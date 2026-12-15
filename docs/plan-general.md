# Plan general del proyecto

## Objetivo y límites

El proyecto propone una aplicación educativa y experimental para mostrar trenes de alta velocidad en un mapa y estudiar posibles conflictos entre trayectorias. Combina posiciones públicas de trenes, horarios y geometría ferroviaria.

No es un sistema de protección, señalización, despacho ni control ferroviario. No envía órdenes a trenes o infraestructura y no confirma que una vía esté ocupada o libre. Las posiciones GPS, los horarios y la cartografía pública no proporcionan el estado operacional de señales, agujas, cantones, enclavamientos ni autorizaciones de movimiento.

Si una observación está desactualizada, faltan datos o la asociación a la red es ambigua, el resultado debe indicarlo como desconocido o incierto. El prototipo no debe mostrar “sin riesgo” con información incompleta.

## Alcance del primer piloto

La primera iteración se limita al corredor representado por la malla valenciana proporcionada localmente. El CSV sirve como geometría de referencia; `export.geojson` puede aportar contexto visual de otras líneas cercanas. No se pretende cubrir toda España en esta etapa. Los detalles de los archivos y su validación están en [`data/valencian-pilot.md`](data/valencian-pilot.md).

## Qué aporta cada fuente

| Necesidad | Dataset o fuente | Para qué sirve | Qué no aporta |
|---|---|---|---|
| Posiciones de trenes AV, larga y media distancia | [Renfe: posiciones AV, LD y MD](https://data.renfe.com/es/dataset/posicion-vehiculos-av-ld-md) y [recurso JSON GTFS-RT](https://gtfsrt.renfe.com/vehicle_positions_LD.json) | Posiciones GPS en tiempo real; Renfe indica una actualización cada 15 segundos. En el recurso consultado aparecen campos como `tripId`, latitud, longitud, estado e identificador del vehículo. | No equivale al estado de señales, agujas, tramos ocupados ni autorizaciones del sistema de protección. La posición GPS no confirma la vía física. |
| Viajes, recorridos y horarios | [GTFS de Renfe Data](https://data.renfe.com/es/dataset/horarios-alta-velocidad-larga-distancia-media-distancia) y [NAP](https://nap.transportes.gob.es/ConjuntoDato/Detail/897) | Relacionar `tripId` con viajes y rutas, y clasificar el tipo de servicio usando `route_short_name`. El recurso GTFS de Renfe Data puede descargarse públicamente. | En el ZIP inspeccionado no aparece `shapes.txt`, así que no se obtiene la geometría planificada del viaje desde ese archivo. Ni el horario ni la ruta prevista confirman la vía física que ocupa el tren. |
| Geometría ferroviaria de Adif | [IDEAdif](https://ideadif.adif.es/) y [mapa de la red de Adif](https://www.adif.es/sobre-adif/red-ferroviaria/mapa) | Consultar trazados, tramos y características publicadas de la red, incluidos ancho y tramos de vía única o doble cuando estén disponibles. | No es un mapa en tiempo real de ocupación, señales, autorizaciones o vía seleccionada por el tren. |
| Geometría nacional alternativa | Colecciones del IGN/IDEE: [railwaylink](https://api-features.idee.es/collections/railwaylink) y [railwaynode](https://api-features.idee.es/collections/railwaynode) | Contrastar o completar geometría y conectividad. `railwaylink` representa enlaces lineales y `railwaynode` puntos relevantes o intersecciones. | No sustituye a la topología operativa de Adif ni aporta ocupación ferroviaria en vivo. |

### Cómo se relacionan los dos datasets de Renfe

El feed GTFS-RT da una observación del tren, por ejemplo, su `tripId` y coordenadas. El GTFS estático de Renfe Data describe viajes, rutas y horarios. Se unen mediante `tripId`; `route_id` enlaza el viaje con la ruta y un mapa explícito de `route_short_name` clasifica `AVE`, `AVE Euromed`, `AVLO`, `AVANT` y `AVANT EXP` como AV, `Intercity` como LD y `Regional` como MD. Si el viaje no se resuelve o la etiqueta es desconocida, se conserva sin clasificar.

El GTFS no es la geometría física operativa de las vías. En el piloto, la malla ICV aproxima el corredor y el GeoJSON se usa como contexto cartográfico. La asociación calcula proximidad a la geometría; no confirma que el tren circule por esa vía.

## Arquitectura y flujo de datos

```mermaid
flowchart LR
  A["Renfe GTFS-RT<br/>posición observada"] --> D["Adaptador y normalización"]
  B["NAP GTFS estático<br/>viajes y recorridos planificados"] --> D
  C["Malla ICV valenciana<br/>+ GeoJSON contextual"] --> E["Geometría del piloto"]
  D --> F["Asociación tentativa tren-red"]
  E --> F
  F --> G["API del proyecto"]
  G --> H["Interfaz: mapa y ficha de tren"]
  F --> I["Simulación experimental"]
  I --> G
```

La arquitectura separa adaptadores de fuentes, modelo de dominio, cálculo experimental y UI. El frontend consulta la API del proyecto; no interpreta directamente los formatos externos.

## Implementación paso a paso

### 1. Limitar el primer prototipo

Empezar por un corredor ferroviario y una vista de mapa que muestre trenes, recorrido planificado, geometría disponible, hora de actualización y calidad de datos. Dejar fuera cualquier control operacional o afirmación de seguridad.

### 2. Capturar e inspeccionar el feed de posiciones

Crear un adaptador para el recurso GTFS-RT de Renfe. En cada consulta:

- Guardar una captura original inmutable; cada descarga crea una nueva captura.
- Registrar URL, hora de recepción UTC, timestamp del feed, ETag o Last-Modified si existen y checksum.
- Revisar el número de entidades, campos presentes, duplicados, coordenadas inválidas y antigüedad.
- No asumir que `speed`, `trip_id` u otros campos opcionales estarán siempre presentes.

El feed agrupa AV, larga y media distancia. La clasificación debe ser reproducible y guardar método y confianza; si no hay evidencia suficiente, usar `unknown`.

### 3. Obtener y resolver el GTFS estático

Comprobar el acceso al archivo publicado por NAP y revisar los archivos y columnas reales antes de implementar el parser. En un GTFS estándar se esperan, según disponibilidad, tablas equivalentes a `trips`, `routes`, `stops`, `stop_times`, `shapes` y calendarios (`calendar` y `calendar_dates`).

Usar el `tripId` del feed para resolver el viaje y consultar su ruta, paradas, horarios y geometría planificada. Registrar los casos no encontrados o ambiguos y no clasificar AV/LD/MD mediante heurísticas opacas.

### 4. Importar la geometría de infraestructura

Seleccionar un corredor y consultar IDEAdif como fuente prioritaria de infraestructura pública. Usar IGN/IDEE como contraste o complemento. Preferir formatos vectoriales descargables o APIs de entidades; WMS/WMTS sirven para representar teselas, pero no sustituyen geometrías consultables.

Guardar procedencia, versión o fecha, licencia, sistema de coordenadas, URL y parámetros de consulta. Inspeccionar atributos, conectividad, geometrías duplicadas y vías paralelas antes de normalizar.

### 5. Normalizar y asociar las fuentes

Convertir las entradas a los contratos comunes del proyecto. Relacionar primero la observación con el viaje GTFS y después generar uno o más segmentos candidatos usando posición, geometría y recorrido planificado.

Guardar método, puntuación, alternativas y estado (`matched`, `ambiguous` o `unmatched`). Si dos vías paralelas son plausibles, mantener la ambigüedad. No derivar ocupación, cantón libre ni autorización a partir de proximidad GPS.

### 6. Construir API y mapa

Endpoints iniciales sugeridos:

- `GET /api/v1/trains`: observaciones normalizadas con frescura y calidad.
- `GET /api/v1/network`: geometría seleccionada para el mapa.
- `GET /api/v1/risk-events`: solo escenarios simulados o candidatos explicables.
- `GET /api/v1/health/data`: estado y última actualización de cada fuente.

La interfaz React + TypeScript + Vite puede usar OpenLayers para mostrar el mapa, capas, trenes clicables, detalle contextual y controles de refresco. Debe distinguir la posición observada, el recorrido planificado y la infraestructura.

### 7. Añadir simulación experimental

Después de validar la ingesta y la geometría, crear escenarios sintéticos o candidatos sobre recursos ferroviarios compartidos. Cada resultado debe incluir trenes, segmentos candidatos, intervalo estimado, supuestos, calidad, explicación y estado (`unknown`, `watch` o `potential_conflict`). No usar una distancia de seguridad fija calibrada solo con GPS ni convertir `unknown` en “libre”.

## Datos necesarios por componente

| Componente | Datos de entrada | Salida esperada |
|---|---|---|
| Adaptador de posiciones | Feed GTFS-RT de Renfe | Capturas originales y observaciones normalizadas. |
| Adaptador de horarios | GTFS estático NAP, si está accesible | Viajes, rutas, paradas, horarios, geometría planificada y clasificación con método/confianza. |
| Adaptador de infraestructura | IDEAdif; IGN/IDEE como complemento | Segmentos, nodos y estaciones con geometría, procedencia y atributos publicados. |
| Asociación tren-red | Observaciones Renfe + viaje GTFS + red Adif/IGN | Segmentos candidatos, método, confianza, alternativas y estado de ambigüedad. |
| Simulación | Observaciones y asociaciones candidatas, más supuestos declarados | Eventos experimentales explicables; no estado de seguridad operacional. |
| API e interfaz | Modelo normalizado y estado de cada fuente | Mapa, ficha de tren, hora/frescura, calidad y simulaciones etiquetadas como experimentales. |

Para conocer ocupación real de vía, señales, agujas, cantones, enclavamientos, autorizaciones o estado LZB/ETCS harían falta datos operacionales autorizados que no aportan los datasets públicos descritos aquí. Esos datos quedan fuera del prototipo definido.

## Contratos de datos

Los contratos detallados están en [`data-contracts.md`](data-contracts.md):

- **`TrainObservation`**: fuente, timestamps del feed/recepción/vehículo, `entity_id`, `trip_id`, `vehicle_id`, clase de servicio, coordenadas, velocidad fuente opcional, estado, referencia a captura original y flags de calidad.
- **`TrackSegment`**: ID y fuente original, versión, geometría y CRS, nodos extremos si existen, número de vías y otros atributos publicados, más flags de calidad.
- **`TrackMatch`**: segmento candidato, método, puntuación, alternativas y estado `matched`, `ambiguous` o `unmatched`.
- **`ConflictCandidate`**: trenes, segmentos o recursos candidatos, intervalo estimado, supuestos, calidad, explicación y estado experimental.

La velocidad estimada se guarda separada de la velocidad recibida, con método y ventana temporal. Solo se calcula con varias observaciones del mismo tren, tiempos coherentes y distancia por la red.

## Estructura de carpetas propuesta

Esta estructura es una guía para la implementación, alineada con el README y los documentos actuales:

```text
.
├── AGENTS.md
├── README.md
├── docs/
│   ├── plan-general.md
│   ├── architecture.md
│   ├── data-contracts.md
│   ├── parallel-work.md
│   └── renfe-inspection.md
├── backend/
│   ├── app/api/
│   ├── app/domain/
│   ├── app/ingestion/train_feed/
│   ├── app/ingestion/track_network/
│   ├── app/processing/
│   └── app/simulation/
├── frontend/
│   └── src/{components,map,api,types}/
└── data/                 # solo local; ignorado por Git
    ├── raw/{trains,gtfs,tracks}/
    ├── processed/
    └── simulations/
```

Los datos originales de `data/raw/` se conservan sin sobrescribir y los dumps grandes no se suben a Git. Se pueden versionar fixtures pequeños sintéticos o permitidos.

## Documentación relacionada

- [`architecture.md`](architecture.md): componentes y flujo de API.
- [`data-contracts.md`](data-contracts.md): modelo normalizado.
- [`data/train-feed.md`](data/train-feed.md): ingesta y revisión del feed de trenes.
- [`data/track-network.md`](data/track-network.md): selección y validación de la geometría ferroviaria.
- [`ui.md`](ui.md): pantallas y criterios para mostrar frescura e incertidumbre.
