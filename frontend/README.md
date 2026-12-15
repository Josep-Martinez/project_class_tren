# Frontend

Interfaz prevista en React + TypeScript + Vite con OpenLayers.

## Módulos

- `src/api/`: cliente de la API propia.
- `src/components/`: componentes reutilizables.
- `src/map/`: mapa y capas.
- `src/types/`: tipos de respuesta y modelos de presentación.

El frontend consumirá datos normalizados del backend. No descargará directamente los feeds de Renfe ni deducirá ocupación ferroviaria a partir del mapa.
