# Piloto de la malla valenciana

## Alcance

La primera iteración se limita al corredor representado por `malla_10m_lav_valenciana.csv`. La malla sirve como geometría de referencia para medir proximidad y preparar una capa de mapa. No confirma la vía física ocupada por un tren ni representa la tramificación operativa de Adif.

`export.geojson` se usa solo como contexto de otras líneas ferroviarias cercanas. No se convierte en estado operacional ni en una topología confirmada.

## Archivos locales inspeccionados

Los dos archivos originales están en `~/Downloads/` y no se copian al repositorio:

| Archivo | Contenido observado | Uso en el piloto | Límite |
|---|---|---|---|
| `malla_10m_lav_valenciana.csv` | CSV delimitado por punto y coma; columnas `id`, `distancia_geometrica_m`, `latitud`, `longitud`, `referencia`; 10.296 puntos; distancia geométrica final 102.948,59 m. SHA-256: `7e4bcf88dea674c09a87744248eca8276c904050a1d4dceefb7544ab0081cb06`. | Crear `data/processed/tracks/valencian_centerline_<hash>.geojson` y medir la distancia aproximada de cada posición a los puntos muestreados. | La propia referencia dice que es distancia sobre geometría ICV y que no equivale al PK operativo de Adif. Proximidad no confirma ruta ni vía ocupada. |
| `export.geojson` | FeatureCollection de 35.009 `LineString`, 46.633.859 bytes, extensión aproximada `[-8.7836, 36.1209, 3.2031, 43.5903]`, con atributos como `railway`, `ref`, `operator`, `gauge` e IDs `way/...`. SHA-256: `a8bae5ba2d234a1023d4f64ae4cefa2c242df436686ccb6ecb7fa0cb2dc75882`. | Recortar para visualización contextual las entidades cuya caja envolvente cruza una caja con búfer de 2 km alrededor del corredor. En la inspección se seleccionaron 732 de 35.009 features y se guardaron bajo `data/processed/tracks/`. | El archivo no incluye metadatos de fuente, fecha, CRS o licencia. Sus IDs y etiquetas parecen un export con tags tipo OpenStreetMap, pero la procedencia no está verificada; no tratarlo como información oficial u operacional de Adif. El recorte por cajas puede incluir vías que no siguen el corredor y no recorta la geometría de cada feature. |

El CSV tiene coordenadas válidas y el orden de puntos y distancia es creciente. La separación es de 10 m salvo el último tramo, de 8,59 m. La capa se guarda como `LineString` en orden longitud/latitud y conserva el SHA-256 del archivo fuente.

## Cruce con trenes

1. Capturar el feed de posiciones Renfe AV/LD/MD y guardar cada JSON original.
2. Descargar el GTFS estático oficial de Renfe Data y resolver `tripId` → `trips.txt` → `route_id` → `routes.txt`.
3. Clasificar solo las etiquetas GTFS revisadas; las desconocidas permanecen `unknown`.
4. Medir distancia de cada observación a la malla ICV y guardar `corridor_id`, distancia aproximada, radio usado y estado de proximidad.
5. Si se aporta `export.geojson`, generar una capa contextual local filtrada por caja envolvente.

La distancia al corredor se calcula respecto a los puntos muestreados cada 10 m. El estado `within_buffer` solo significa que la observación quedó dentro del radio configurado, que por defecto es 250 m. No significa que el tren circule por esa vía.

## Captura de referencia

Última ejecución comprobada el 15/12/2026 a las 17:20:04 UTC:

- 223 observaciones de Renfe, con `tripId` y coordenadas válidas.
- 222 viajes encontrados en el GTFS; 79 clasificados como AV, 45 como LD y 98 como MD. Una observación quedó desconocida porque su `tripId` no apareció en ese GTFS.
- Ninguna observación quedó dentro del búfer de 250 m; la más cercana estaba a unos 7,3 km de la malla.
- La captura tenía discrepancia temporal: el timestamp GTFS estaba unos 3.608 s detrás de la recepción, mientras que `Last-Modified` estaba unos 8 s detrás. La frescura debe mostrarse como incierta hasta entender qué reloj usa el feed.

El adaptador genera la línea procesada `data/processed/tracks/valencian_centerline_<sha256>.geojson`. El feed estático descargado no incluye `shapes.txt`, así que en esta iteración el GTFS no permite validar la geometría planificada de cada viaje contra la malla. La búsqueda de proximidad no afirma que un tren esté circulando por la vía representada.

## Mapa de la captura más reciente

El mapa interactivo local se genera con:

```bash
python3 -m backend.app.ingestion.train_feed.render_valencian_map
```

El generador toma la captura normalizada y la línea GeoJSON más recientes, y escribe `data/processed/maps/valencia-trains.html`. La vista inicial cubre España; solo dibuja trenes dentro del búfer de 250 m de la malla. Incluye un botón para ampliar el corredor y una capa contextual opcional. Si el búfer está vacío, el tren más cercano se indica en el resumen, pero no se dibuja como si estuviera en la línea.

En la captura usada para el mapa generado el 15/12/2026 a las 17:29:24 UTC no había trenes dentro de 250 m; el más cercano estaba a 21,0 km y no aparece como marcador. La cabecera GTFS estaba unos 3.614 s detrás de la recepción, mientras que `Last-Modified` estaba a unos 14 s. El mapa advierte que la frescura es incierta.

## Cómo reproducir

Desde la raíz del repositorio:

```bash
python3 -m unittest discover -s backend/tests -v

python3 -m backend.app.ingestion.train_feed \
  --download-static-gtfs \
  --corridor-csv "$HOME/Downloads/malla_10m_lav_valenciana.csv" \
  --context-geojson "$HOME/Downloads/export.geojson"
```

Las capturas originales, el GTFS descargado y las capas procesadas viven bajo `data/`, que está ignorado por Git. No se suben archivos fuente ni datasets generados.
