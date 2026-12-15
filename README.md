# Proyecto de monitorización experimental de trenes AV

## Objetivo

Crear una aplicación inspirada en el [Visor Tiempo Real de Renfe](https://tiempo-real.renfe.com/) que muestre **trenes de alta velocidad** en un mapa y permita estudiar posibles conflictos entre trayectorias.

La web enviada es el visor de **Cercanías**. Nos sirve para observar el patrón de uso: mapa interactivo, capas, trenes, líneas, estaciones, avisos y actualización periódica. El producto usará fuentes AV independientes; no reutilizará el feed ni las APIs internas de Cercanías como datos de alta velocidad.

## Solución por etapas

1. **Datos AV:** descargar y guardar capturas del feed GTFS-Realtime de Renfe AV/LD/MD. Enlazar viajes con el GTFS estático y separar AV de larga/media distancia con una clasificación auditable.
2. **Mapa:** obtener geometría de la red de Adif/IGN, mostrar trenes y recorridos planificados, enseñar cuándo se actualizó cada dato y señalar posiciones ambiguas.
3. **Movimiento:** comparar capturas consecutivas para estimar desplazamiento. Si solo hay una posición o los datos están viejos, no estimar velocidad.
4. **Simulación:** proyectar trayectorias sobre tramos y recursos ferroviarios. Marcar conflictos posibles cuando rutas incompatibles podrían ocupar el mismo recurso al mismo tiempo. Usar escenarios sintéticos para probar alcances, tren detenido, vías paralelas y cruces.
5. **Interfaz:** mapa tipo Renfe con filtros, ficha del tren y panel de alertas experimentales que incluya datos utilizados, hora y nivel de incertidumbre.

## Fuentes

- [Renfe: posiciones de AV, larga y media distancia](https://data.renfe.com/es/dataset/posicion-vehiculos-av-ld-md) — GTFS-RT; el recurso público se actualiza cada 15 s según su ficha. El feed contiene las tres categorías, así que no equivale a “solo AV”.
- [GTFS estático Renfe AV/LD/MD en el NAP](https://nap.transportes.gob.es/ConjuntoDato/Detail/897) — ficha y metadatos; también se puede descargar desde [Renfe Data](https://data.renfe.com/es/dataset/horarios-alta-velocidad-larga-distancia-media-distancia).
- [IDEAdif](https://ideadif.adif.es/) — segmentación y recursos geográficos públicos de la infraestructura.
- [Red ferroviaria del IGN/IDEE](https://api-features.idee.es/collections/railwaylink) — geometría ferroviaria nacional para complementar/contrastar.
- [Visor Renfe de Cercanías](https://tiempo-real.renfe.com/) — referencia visual inspeccionada; su API se documenta en `docs/renfe-inspection.md` y no se toma como fuente AV.

## Qué significa “conflicto” en este prototipo

No se usará una distancia GPS fija (“DS”) como criterio único. Dos trenes pueden estar próximos en el mapa y circular por vías distintas; un conflicto depende de que sus trayectorias compartan una vía/recurso incompatible y coincidan en el tiempo. Una estimación futura podría comparar separación sobre la vía con una envolvente de frenado, pero requeriría datos fiables de velocidad, tren, vía, pendiente, frenado y latencia.

Los datos públicos no incluyen el estado real de cantones/circuitos, señales, agujas, enclavamientos, autorizaciones de movimiento ni estado LZB/ETCS. Por eso el producto es un **monitor y simulador experimental**. No puede determinar si la circulación está protegida ni ordenar frenadas.

Urda es el caso que motiva la investigación. Lo usaríamos como escenario de validación solo con hechos confirmados por informes oficiales; hasta entonces, recrearíamos situaciones genéricas con tren detenido y tren aproximándose, sin atribuir causas al accidente.

## Arquitectura propuesta

- **Frontend:** React + TypeScript + Vite; mapa con OpenLayers para mantener afinidad con el visor observado. El primer piloto se limita al corredor valenciano; la expansión nacional queda para etapas posteriores.
- **Backend:** Python + FastAPI. Adaptadores separados para GTFS-RT/GTFS y geometría del piloto valenciano; validación y normalización; API propia para la UI. Adif/IGN quedan como fuentes candidatas para ampliar la red después.
- **Almacenamiento MVP:** archivos JSON/GeoJSON inmutables en `data/raw/` y SQLite para capturas/metadatos. Incorporar PostGIS solo si el volumen/análisis espacial lo justifica.
- **Motor de simulación:** módulo separado, determinista y explicable; se activa solo con escenarios sintéticos y supuestos visibles.
- **Actualización:** un colector backend lee el feed respetando frecuencia y caché de la fuente; el frontend consulta nuestra API. No hacer que cada navegador descargue el feed directamente.

## Estructura sugerida

```text
.
├── AGENTS.md
├── README.md
├── .gitignore
├── docs/
│   ├── plan-general.md
│   ├── architecture.md
│   ├── data-contracts.md
│   ├── data/
│   │   ├── train-feed.md
│   │   ├── valencian-pilot.md
│   │   └── track-network.md
│   ├── ui.md
│   ├── parallel-work.md
│   └── renfe-inspection.md
├── backend/
│   ├── README.md
│   └── app/
│       ├── api/
│       ├── domain/
│       ├── ingestion/
│       │   ├── train_feed/
│       │   └── track_network/
│       ├── processing/
│       └── simulation/
├── frontend/
│   ├── README.md
│   └── src/{components,map,api,types}/
└── data/                 # directorio local, ignorado por Git
    ├── raw/{trains,gtfs,tracks}/
    ├── processed/
    └── simulations/
```

## Cómo trabajar

Leer primero [`AGENTS.md`](AGENTS.md), [`docs/architecture.md`](docs/architecture.md), [`docs/data-contracts.md`](docs/data-contracts.md) y [`docs/parallel-work.md`](docs/parallel-work.md). No empezar el predictor hasta que ambos flujos de datos hayan producido ejemplos normalizados e inspeccionables.

## Plan general

Consulta el [plan general del proyecto](docs/plan-general.md) para ver el alcance, la arquitectura, los pasos de implementación, las fuentes necesarias y la estructura propuesta.

El primer piloto espacial se limita a la [malla valenciana](docs/data/valencian-pilot.md) proporcionada localmente.

## Mapa nacional de trenes AV

El mapa experimental muestra la colección nacional de tramos ferroviarios IGN/IDEE y las posiciones Renfe clasificadas como AV. En la primera ejecución descarga y archiva los datos de red; después consulta el feed de Renfe cada 15 segundos mientras el servidor local siga abierto.

```bash
python3 -m backend.app.live_map
```

Abre <http://127.0.0.1:8765/> en el navegador. Detén el servidor con `Ctrl+C`. Las posiciones proceden del feed de Renfe AV/LD/MD y solo aparecen los viajes clasificados como AV por GTFS; no incluye posiciones en vivo de Ouigo o Iryo. Las vías físicas de la capa se resaltan en naranja; los enlaces ficticios de conectividad se dibujan grises y discontinuos. Si el timestamp del feed es antiguo o incoherente, el mapa lo indica, mantiene la incertidumbre y omite la dirección. Cuando hay dos observaciones frescas y coherentes, muestra una flecha con el desplazamiento GPS estimado entre consultas; esto no confirma la ruta ni la vía física ocupada.

El mapa no calcula ni alerta de colisiones reales: los datos públicos usados no revelan ocupación de vías, señales, agujas, cantones ni autorizaciones. La interfaz mantiene el estado **“Riesgo de colisión: no evaluable”**; una distancia o dirección GPS por sí sola no permite determinar conflicto ferroviario ni prevenir accidentes.

## Fuentes de datos y alcance

| Necesidad                                        | Dataset o fuente                                                                                                    | Para qué sirve                                                                                                                                 | Qué no aporta                                                                               |
| ------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------- |
| Posiciones de trenes AV, larga y media distancia | [Renfe: posiciones AV, LD y MD](https://data.renfe.com/es/dataset/posicion-vehiculos-av-ld-md)                      | Posiciones GPS en tiempo real; Renfe indica una actualización cada 15 segundos.                                                                | No equivale al estado de señales, agujas ni tramos ocupados del sistema de protección.      |
| Recorridos y horarios                            | [NAP: GTFS de Renfe AV, LD y MD](https://nap.transportes.gob.es/ConjuntoDato/Detail/897)                            | Conocer viajes, rutas, paradas y geometría planificada.                                                                                        | El horario y la ruta prevista no confirman la vía física que ocupa el tren en cada momento. |
| Geometría ferroviaria de Adif                    | [IDEAdif](https://ideadif.adif.es/) y [mapa de la red de Adif](https://www.adif.es/sobre-adif/red-ferroviaria/mapa) | Construir el mapa de tramos y consultar características de la red. Adif indica que su mapa distingue, entre otras cosas, vías únicas y dobles. | No es un mapa en tiempo real de ocupación o autorizaciones.                                 |
| Geometría nacional alternativa                   | [IGN: colección de tramos ferroviarios](https://api-features.idee.es/collections/railwaylink)                       | Contrastar o completar la geometría de la red.                                                                                                 | No sustituye a la topología operativa de Adif.                                              |
