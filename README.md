# PROBLEMÁTICA TRENES ADIF ALTA DISTANCIA

**OBJETIVO**: 
Crear un sistema de aviso para prevenir y alertar la colisión de trenes de alta distancia. El sistema detecta cuando un tren A se encuentra a una distancia por debajo de una DS (Distance Security). 

**SOLUCIÓN PROPUESTA**:

## Fuentes de datos y alcance

| Necesidad | Dataset o fuente | Para qué sirve | Qué no aporta |
|---|---|---|---|
| Posiciones de trenes AV, larga y media distancia | [Renfe: posiciones AV, LD y MD](https://data.renfe.com/es/dataset/posicion-vehiculos-av-ld-md) | Posiciones GPS en tiempo real; Renfe indica una actualización cada 15 segundos. | No equivale al estado de señales, agujas ni tramos ocupados del sistema de protección. |
| Recorridos y horarios | [NAP: GTFS de Renfe AV, LD y MD](https://nap.transportes.gob.es/ConjuntoDato/Detail/897) | Conocer viajes, rutas, paradas y geometría planificada. | El horario y la ruta prevista no confirman la vía física que ocupa el tren en cada momento. |
| Geometría ferroviaria de Adif | [IDEAdif](https://ideadif.adif.es/) y [mapa de la red de Adif](https://www.adif.es/sobre-adif/red-ferroviaria/mapa) | Construir el mapa de tramos y consultar características de la red. Adif indica que su mapa distingue, entre otras cosas, vías únicas y dobles. | No es un mapa en tiempo real de ocupación o autorizaciones. |
| Geometría nacional alternativa | [IGN: colección de tramos ferroviarios](https://api-features.idee.es/collections/railwaylink) | Contrastar o completar la geometría de la red. | No sustituye a la topología operativa de Adif. |
