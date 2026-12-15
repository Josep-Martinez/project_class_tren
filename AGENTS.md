# AGENTS.md — Proyecto de detección experimental de conflictos ferroviarios AV

## Objetivo

Desarrollar una aplicación de investigación/prototipo inspirada en la experiencia de usuario del [Visor Tiempo Real de Renfe](https://tiempo-real.renfe.com/), pero limitada a trenes de **alta velocidad**. La aplicación combinará posiciones públicas, horarios y geometría ferroviaria para mostrar trenes y simular posibles conflictos entre trayectorias.

La referencia de Renfe enviada por el usuario es el visor de Cercanías. Se toma como referencia de interfaz y de actualización, no como fuente de datos para el producto AV.

## Límite de seguridad

- El resultado es una aplicación educativa/experimental. No es un sistema ferroviario de protección, señalización, despacho ni control.
- No enviar órdenes a trenes o infraestructura, no conectar con sistemas operacionales de Adif/operadoras y no afirmar que se evitaría un accidente real.
- Los feeds públicos de posiciones y los horarios no revelan de forma autorizada el estado en tiempo real de señales, agujas, cantones/circuitos, enclavamientos, autorizaciones de movimiento ni LZB/ETCS.
- Un tren cerca de otro en coordenadas GPS no demuestra que ocupen la misma vía. No inferir vía, cantón libre ni autorización a partir del mapa, horarios o distancia euclídea.
- Si faltan datos, son antiguos o la asociación a la vía es ambigua, mostrar `unknown`/`uncertain`; no declarar “sin riesgo”.
- Las simulaciones de Urda u otros accidentes deben ser sintéticas o limitarse a hechos establecidos por fuentes oficiales. No atribuir causas sin conclusión oficial publicada.

## Fuentes de datos previstas

### Trenes de alta velocidad

- Feed oficial Renfe AV/Larga/Media Distancia: <https://data.renfe.com/es/dataset/posicion-vehiculos-av-ld-md>
- Recurso JSON observado: <https://gtfsrt.renfe.com/vehicle_positions_LD.json>
- GTFS estático NAP de Renfe AV/LD/MD: <https://nap.transportes.gob.es/ConjuntoDato/Detail/897>
- El feed de posiciones agrupa AV, larga y media distancia. Clasificar con los datos estáticos cuando sea posible; dejar desconocido lo que no se pueda identificar con certeza.

### Red ferroviaria

- IDEAdif: <https://ideadif.adif.es/>
- Colección ferroviaria del IGN/IDEE: <https://api-features.idee.es/collections/railwaylink>
- Las capas cartográficas son para geometría/topología pública; no equivalen a detección operacional de trenes.

### Referencia visual inspeccionada

- <https://tiempo-real.renfe.com/> es “Visor Tiempo Real - Cercanías”. La inspección del navegador encontró recursos `flota.json`, `flota_anterior.json`, `lineas.geojson` y `estaciones.geojson`; el JavaScript solicita `flota.json` cada 20 s y carga GeoJSON estático de líneas/estaciones. La interfaz usa OpenLayers.
- Estos recursos son propios del visor de Cercanías y no forman parte del contrato público AV. No usarlos como feed AV ni depender de endpoints internos/auxiliares no documentados.
- El análisis observado se describe en `docs/renfe-inspection.md`; puede cambiar cuando Renfe despliegue una nueva versión.

## Arquitectura acordada

Separar adaptadores de fuentes, modelo de dominio, cálculo experimental y UI. Los adaptadores AV y de infraestructura pueden avanzar en paralelo sin editar el mismo módulo.

1. Ingesta con captura original inmutable y trazabilidad (URL, hora, versión/ETag si existe).
2. Normalización a contratos comunes descritos en `docs/data-contracts.md`.
3. Asociación tentativa a infraestructura con puntuación y ambigüedad explícita.
4. Proyección/simulación de trayectorias sobre recursos ferroviarios incompatibles; nunca comparar solo coordenadas GPS.
5. UI tipo visor con mapa, estado/frescura de los datos, ficha de tren, filtros y panel de conflictos experimentales.

## Reglas para los datos

- No modificar ni sobrescribir originales en `data/raw/`; guardar una captura nueva por descarga.
- No subir dumps de feeds ni datasets grandes a Git; subir solo fixtures pequeños sintéticos o permitidos.
- Registrar timestamps en UTC y distinguir el tiempo de publicación del feed del momento de descarga.
- No asumir que `speed` u otros campos opcionales existen en GTFS-RT.
- Guardar clasificación AV/LD/MD, método y confianza; no decidirla con heurísticas opacas.
- Mantener separados recorrido planificado, geometría de vías y estado operacional.

## Trabajo paralelo y propiedad de archivos

Consultar `docs/parallel-work.md`. Un flujo es propietario de los adaptadores y documentación asignados; la integración solo consume sus salidas normalizadas. Cambiar primero el contrato compartido y comunicarlo antes de editar el trabajo de otro flujo.

## Criterio de avance

Avanzar por etapas: (1) inspección de fuentes, (2) ingesta y calidad, (3) mapa de AV, (4) geometría/topología, (5) simulación sintética. Cada etapa debe dejar una salida inspeccionable y sus limitaciones documentadas.

## Skills disponibles para este proyecto

Usar las skills ya instaladas según el flujo o módulo que se esté trabajando (sin instalar dependencias innecesarias y evitando skills de otros stacks como `backend-patterns`, orientada a Node.js/Next.js):

- **APIs propias y fuentes externas (FastAPI, Renfe GTFS-RT, NAP, IDEAdif, IGN):**
  - `api-design`: diseño de endpoints REST propios (`/api/v1/...`), filtrado, códigos de estado y errores.
  - Plugin Postman (`api-engineer`, `api-testing`, `api-mocking`, `api-documentation`, `api-discovery`, `variables`): probar endpoints reales con peticiones HTTP, mockear respuestas para el Flujo C, documentar contratos OpenAPI y manejar credenciales/tokens sin exponerlos si alguna fuente (p. ej. NAP) requiere autenticación.
  - `documentation-lookup`, `exa-search`, `deep-research` y `chrome-devtools`: apoyo para consultar librerías o inspeccionar red cuando sus MCPs estén conectados en la sesión (en su defecto, usar búsqueda web, terminal y el subagente de navegador).
- **Flujos A y B — Ingesta, calidad, contratos y simulación (`backend/`):**
  - `tdd-workflow`: pruebas unitarias con fixtures pequeños para parsers tolerantes a campos ausentes, clasificación auditable `AV/LD/MD/unknown` y escenarios sintéticos en `backend/app/simulation/`.
  - `coding-standards`: funciones pequeñas, legibilidad, inmutabilidad y control de calidad.
  - `context-and-decisions`: mantener explícito el vocabulario del dominio ferroviario y no mezclar posición observada, recorrido planificado y ocupación operacional.
  - `verification-loop`: validar cada etapa con evidencias reproducibles antes de darla por cerrada.
- **Flujo C — Interfaz visor (`frontend/`):**
  - `frontend-design`: diseño visual del mapa central, ficha de tren, frescura y alertas experimentales evitando estéticas genéricas y cumpliendo las reglas de `docs/ui.md`.
  - `react-patterns` y `frontend-patterns`: hooks, estado, polling/SSE hacia la API propia y composición en React + TypeScript.
  - `ui-canvas`: iteración visual de paneles antes de integrarlos en la app.
  - `e2e-testing` y `a11y-debugging`: pruebas Playwright de extremo a extremo y revisión de accesibilidad.
