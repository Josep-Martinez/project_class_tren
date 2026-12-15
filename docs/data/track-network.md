# Flujo de datos de infraestructura ferroviaria

## Fuentes candidatas

- IDEAdif: <https://ideadif.adif.es/> — catálogo, segmentación común y servicios WFS.
- IGN/IDEE railway links: <https://api-features.idee.es/collections/railwaylink>
- Nodos ferroviarios: <https://api-features.idee.es/collections/railwaynode>
- Estaciones ferroviarias: <https://api-features.idee.es/collections/railwaystationnode>
- Catálogo nacional: <https://datos.gob.es/es/catalogo/e0dat0002-redes-de-transporte-de-espana1>

## Mapa nacional implementado

El mapa nacional consulta la colección OGC API Features del IGN/IDEE `railwaylink` (<https://api-features.idee.es/collections/railwaylink>). La colección se describe como enlaces geométricos y de conectividad de la red ferroviaria. La respuesta comprobada el 15/12/2026 anunció 60.018 elementos; el descargador pagina la colección, conserva cada respuesta original en `data/raw/tracks/` y escribe una GeoJSON ligera bajo `data/processed/tracks/` con IDs y atributos ferroviarios publicados.

Para iniciar el mapa con posiciones AV actualizadas periódicamente:

```bash
python3 -m backend.app.live_map
```

El servidor escucha solo en `127.0.0.1:8765`, obtiene posiciones del feed público de Renfe cada 15 segundos, resuelve los viajes contra el GTFS estático y muestra únicamente las etiquetas exactas clasificadas como AV. La línea se obtiene de la colección nacional del IGN/IDEE; `numberoftracks`, ancho y electrificación se muestran solo si la fuente los proporciona. El mapa no infiere una vía física a partir de proximidad GPS.

La cobertura y los atributos dependen de la versión publicada por el IGN/IDEE. La capa es cartografía nacional y no una representación de ocupación, permisos de circulación o estado operacional. Los feeds recientes pueden llegar con timestamp antiguo; el mapa muestra la antigüedad y conserva el último snapshot cuando una consulta falla. Las capturas dinámicas y geometrías descargadas se guardan bajo `data/`, que está ignorado por Git.

Preferir formatos vectoriales descargables (WFS/API Features/GeoPackage) para análisis. WMS/WMTS es una imagen de mapa y no reemplaza geometrías consultables.

## Tareas del flujo

1. Seleccionar un corredor inicial y limitar la consulta espacial.
2. Guardar fuente, versión/fecha, licencia, CRS, URL y parámetros de descarga.
3. Inspeccionar propiedades y conectividad antes de diseñar el esquema.
4. Validar geometrías, conectividad, segmentos duplicados y vías paralelas.
5. Normalizar a `TrackSegment` conservando IDs fuente.

## Limitaciones

La geometría pública puede aportar líneas, nodos, estaciones, gauge/número de vías u otros atributos. No asumir que contiene IDs de cantón/circuito, ocupación en vivo, aspecto de señales, enclavamientos, agujas bloqueadas, autorizaciones de movimiento o estado LZB/ETCS. Documentar explícitamente cada atributo ausente.
