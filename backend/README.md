# Backend

Backend Python del prototipo. Las fuentes externas se procesan en `app/ingestion/`, los contratos y entidades viven en `app/domain/`, y API, procesamiento y simulación quedan desacoplados.

## Módulos

- `app/api/`: endpoints propios para el frontend.
- `app/domain/`: modelos y contratos internos.
- `app/ingestion/train_feed/`: posiciones Renfe GTFS-RT y GTFS estático.
- `app/ingestion/track_network/`: geometría de Adif e IGN.
- `app/processing/`: normalización, calidad y asociación tentativa.
- `app/simulation/`: simulaciones experimentales explicables.

Las capturas originales se almacenan localmente bajo `data/raw/`; nunca se sobrescriben ni se suben al repositorio.
