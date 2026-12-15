# Inspección del visor de Renfe

Inspección del navegador realizada el 15/12/2026 en <https://tiempo-real.renfe.com/>. El título observado es **“Renfe - Visor Tiempo Real - Cercanías”**. Se observó el tráfico de red de una carga pública y se leyeron los recursos GET que la propia página usa; no se intentó eludir autenticación ni acceder a infraestructura privada.

## UI y tecnología

- Mapa basado en OpenLayers, con capas para trenes, líneas, estaciones y capas/avisos adicionales.
- Carga ficheros estáticos GeoJSON para líneas y estaciones.
- El panel permite seleccionar núcleos de Cercanías y consultar capas; el mapa incluye refresco, geolocalización, pausa y zoom.
- La ficha de tren usa identificadores de viaje/tren/línea, estación actual/siguiente, retraso, posición y campos de vía.

## Llamadas de datos observadas

| Recurso | Tipo y uso observado | Notas |
|---|---|---|
| `/renfe-visor/flota_anterior.json?v=...` | GET JSON de flota anterior al primer render | Se carga al inicio para animar la transición hacia la flota actual. |
| `/renfe-visor/flota.json?v=...` | GET JSON de la flota actual | La aplicación lo vuelve a solicitar con intervalo de 20 s (`timeRefreshInterval = 20000` en JS observado). La URL añade `Date.now()` como parámetro de caché. Respuesta vista con `fechaActualizacion` y `trenes[]`. |
| `/renfe-visor/lineas.geojson?v=10` | GET GeoJSON de líneas de Cercanías | 73 features en la inspección; propiedades de muestra: `IDNUCLEO`, `CODIGO`, `NOMBRE`, `COLOR`, `NUCLEO`. |
| `./data/estaciones.geojson?v=10` | GET GeoJSON de estaciones | 879 features en la inspección; propiedades incluyen código/nombre/coord., núcleo, accesibilidad, conexiones y líneas. |
| `https://grt-nginx-visor-publico.desa.sir.renfe.es/renfe-visor/alerts.json?v=...` | GET JSON de avisos | Llamada auxiliar detectada en JS; host con apariencia de entorno `desa`, no tratar como API estable de producción sin confirmación. |
| `https://grt-nginx-visor-publico.desa.sir.renfe.es/renfe-json-cutter/write/salidas/estacion/{id}.json?v=...` | GET salidas de estación | Se solicita al abrir/actualizar las salidas; auxiliar y no necesario para el MVP AV. |
| IGN WMTS | GET teselas del mapa base | Cartografía raster de fondo, no datos de vía consultables. |

## Esquema observado en `flota.json`

El objeto raíz contiene `fechaActualizacion` y `trenes`. En las entidades observadas aparecieron:

```text
tripId, codTren, codLinea, retrasoMin,
codEstAct, codEstSig, horaLlegadaSigEst,
codEstDest, codEstOrig, porAvanc,
latitud, longitud, nucleo, accesible, via, nextVia
```

Advertencias de interpretación:

- Esto describe el feed visible de Cercanías y no el esquema del feed GTFS-RT de AV.
- `via`/`nextVia` no son cantón de bloqueo ni ocupación operacional; a menudo aparecen vacíos.
- `porAvanc` aparecía con valores mixtos (códigos y valores numéricos), por lo que hay que revisar el código de presentación antes de asignarle una semántica uniforme.
- En la respuesta revisada, el servidor declaraba `Cache-Control: max-age=30`; la aplicación forzaba URL nueva periódicamente. Son observaciones de una fecha concreta y pueden cambiar.

## Implicación para este proyecto

Copiar el patrón visual es razonable. Copiar estos endpoints para la solución AV no lo es: la propia web es de Cercanías, los IDs/campos corresponden a su feed y su API está pensada para ese visor. Para AV el adaptador debe consumir el feed GTFS-RT AV/LD/MD publicado por Renfe, resolver sus viajes contra GTFS estático y manejar los campos disponibles realmente.

Fuentes oficiales AV: [Renfe Data](https://data.renfe.com/es/dataset/posicion-vehiculos-av-ld-md), [recurso JSON GTFS-RT](https://gtfsrt.renfe.com/vehicle_positions_LD.json), [GTFS de Renfe en NAP](https://nap.transportes.gob.es/ConjuntoDato/Detail/897).
