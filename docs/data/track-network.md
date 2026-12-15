# Flujo de datos de infraestructura ferroviaria

## Fuentes candidatas

- IDEAdif: <https://ideadif.adif.es/> — catálogo, segmentación común y servicios WFS.
- IGN/IDEE railway links: <https://api-features.idee.es/collections/railwaylink>
- Nodos ferroviarios: <https://api-features.idee.es/collections/railwaynode>
- Estaciones ferroviarias: <https://api-features.idee.es/collections/railwaystationnode>
- Catálogo nacional: <https://datos.gob.es/es/catalogo/e0dat0002-redes-de-transporte-de-espana1>

Preferir formatos vectoriales descargables (WFS/API Features/GeoPackage) para análisis. WMS/WMTS es una imagen de mapa y no reemplaza geometrías consultables.

## Tareas del flujo

1. Seleccionar un corredor inicial y limitar la consulta espacial.
2. Guardar fuente, versión/fecha, licencia, CRS, URL y parámetros de descarga.
3. Inspeccionar propiedades y conectividad antes de diseñar el esquema.
4. Validar geometrías, conectividad, segmentos duplicados y vías paralelas.
5. Normalizar a `TrackSegment` conservando IDs fuente.

## Limitaciones

La geometría pública puede aportar líneas, nodos, estaciones, gauge/número de vías u otros atributos. No asumir que contiene IDs de cantón/circuito, ocupación en vivo, aspecto de señales, enclavamientos, agujas bloqueadas, autorizaciones de movimiento o estado LZB/ETCS. Documentar explícitamente cada atributo ausente.
