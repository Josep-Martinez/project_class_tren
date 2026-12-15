# Arquitectura

## Flujo de datos

```mermaid
flowchart LR
  A["Renfe GTFS-RT AV/LD/MD"] --> B["Adaptador de trenes"]
  C["GTFS estático NAP"] --> B
  D["Adif / IGN: geometría"] --> E["Adaptador de infraestructura"]
  B --> F["Modelo normalizado"]
  E --> F
  F --> G["Map matching tentativo"]
  G --> H["Simulador de conflictos"]
  H --> I["API FastAPI"]
  I --> J["UI React + OpenLayers"]
```

La app de Renfe consultada usa OpenLayers, ficheros JSON/GeoJSON y actualización periódica del navegador. La arquitectura propuesta conserva ese patrón de mapa y capas, pero mueve la ingesta a un servicio backend, normaliza las fuentes y deja claro de qué fuente procede cada dato.

## Estructura del repositorio

- `backend/app/api/`: API propia consumida por la interfaz.
- `backend/app/domain/`: contratos y modelos compartidos.
- `backend/app/ingestion/train_feed/`: adaptadores de posiciones GTFS-RT y GTFS estático.
- `backend/app/ingestion/track_network/`: adaptadores de geometría Adif e IGN.
- `backend/app/processing/`: validación, normalización, calidad y asociación tentativa.
- `backend/app/simulation/`: escenarios experimentales explicables.
- `frontend/src/api/`, `components/`, `map/` y `types/`: cliente, interfaz, mapa y tipos de presentación.
- `data/raw/`, `processed/` y `simulations/`: almacenamiento local ignorado por Git; las capturas originales no se sobrescriben.

El esqueleto inicial crea los paquetes backend y las carpetas del frontend. La aplicación ejecutable y sus dependencias se incorporarán por etapas.

## Componentes

### 1. Adaptadores de datos

- `train_feed/renfe_gtfs_rt.py`: obtiene el feed público de posiciones AV/LD/MD.
- `train_feed/gtfs_static.py`: descarga/lee GTFS y resuelve `trip_id`/rutas; clasificación de servicio con nivel de confianza.
- `track_network/adif.py`: consulta segmentación común/servicios espaciales de Adif para el corredor seleccionado.
- `track_network/ign.py`: consulta `railwaylink`, nodos y estaciones del IGN/IDEE.
- Guardar bytes originales, URL, hora de descarga, ETag/Last-Modified si existen y checksum.

### 2. Modelo normalizado

Definido en `docs/data-contracts.md`. Los campos no disponibles quedan nulos. Guardar timestamps, procedencia y flags de calidad; la integración no debe parsear fuentes ajenas directamente.

### 3. Asociación espacial

Asociar GPS a una geometría de red como una lista de candidatos, no como estado confirmado. Combinar distancia a geometría con viaje/recorrido/sentido cuando existan. Si más de una vía es plausible, emitir `ambiguous`.

### 4. Movimiento y conflictos

- Derivar velocidad solo con dos o más observaciones del mismo tren, tiempos coherentes y distancia por la red; guardar método y ventana temporal.
- Detectar candidatos a conflicto sobre recursos ferroviarios compartidos e incompatibles y ventanas de ocupación estimadas.
- Un futuro criterio de frenado requiere datos específicos de tren y vía. No calibrar una `DS` fija con posiciones GPS.
- El simulador recibe un estado explícito (`known`, `estimated`, `unknown`) para cada variable crítica; no convertir `unknown` en “libre”.

### 5. API propia

Endpoints iniciales sugeridos:

- `GET /api/v1/trains`: observaciones normalizadas más freshness/quality flags.
- `GET /api/v1/network`: geometría seleccionada para pintar el mapa.
- `GET /api/v1/risk-events`: solo escenarios simulados/candidatos, con explicación y entradas.
- `GET /api/v1/health/data`: hora/estado de cada fuente, no un estado de seguridad ferroviaria.

Frontend conecta con nuestra API por polling o SSE. No depender de llamadas directas del navegador a APIs de Renfe.

## Invariantes

1. No publicar “seguro” o “sin riesgo” si la topología, posición, velocidad o frescura son insuficientes.
2. Mostrar la última actualización y calidad al lado de cada resultado.
3. No mezclar la hora del feed con la hora de recepción.
4. Todas las alertas son experimentales y explicables.
5. No integrar escritura ni control operacional.
