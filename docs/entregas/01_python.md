# Actividad 1 · Python: fuentes de datos, EDA y limpieza

**Proyecto:** Previsión de incidencias en Cercanías Madrid
**Equipo:** Alejandro Ronda Navazo ([@arondax](https://github.com/arondax)) · Susana Portela García de Blas ([@Sportelagdb](https://github.com/Sportelagdb)) · Sergio Carrasco Espinosa ([@Sergiobit96](https://github.com/Sergiobit96))
**Muestra analizada:** capturas GTFS-RT del 30-nov al 5-dic de 2026 · **Versión del documento:** 13-dic-2026

| Pieza | Fichero |
|---|---|
| Adquisición: exploración inicial de las fuentes | [`src/actividad_1.ipynb`](../../src/actividad_1.ipynb) |
| Adquisición: colector continuo y GTFS estático | [`src/ingesta/colector_gtfsrt.py`](../../src/ingesta/colector_gtfsrt.py), [`src/ingesta/descargar_gtfs_estatico.py`](../../src/ingesta/descargar_gtfs_estatico.py) |
| Guía de la capa raw | [`data/README.md`](../../data/README.md) |
| Limpieza (documento + código, reglas R1–R15) | [`data/renfe_limpieza_completo.ipynb`](../../data/renfe_limpieza_completo.ipynb) |
| EDA sobre los datos limpios | [`data/eda_renfe/renfe_eda.ipynb`](../../data/eda_renfe/renfe_eda.ipynb) · [`README`](../../data/eda_renfe/README.md) |
| Validación de `delay` contra el GTFS estático | [`data/eda_renfe/validacion_gtfs.py`](../../data/eda_renfe/validacion_gtfs.py) |
| Dependencias | [`requirements.txt`](../../requirements.txt) |

---

## 1. Resumen

- **La idea es viable con datos reales.** El feed público de Renfe publica retrasos y cancelaciones de los trenes de Madrid con valores distintos de 0: 12 líneas y unos 1.250 viajes por día laborable, frente a los 1.291 que programa el GTFS estático para un jueves tipo.
- **El `delay` del feed se mide contra el horario publicado.** Al compararlo con el GTFS estático, la diferencia mediana es de 0 s y el 87 % de las lecturas coincide a ±2 min. Las diferencias entre líneas son retraso real y no un artefacto de medida.
- **La etiqueta de 5 minutos propuesta en la actividad 0 no sirve.** Sobre el retraso máximo del viaje marcaría como incidencia el 93 % de los viajes. La etiqueta provisional (percentil 90 del retraso ≥ 15 min, o cancelación) marca el 26,6 %.
- **El histórico es todavía corto.** Hay 4 días completos, todos de martes a viernes, sin fines de semana ni festivos. Cualquier conclusión de calendario queda fuera de alcance hasta tener más capturas.
- **Silver:** 8 tablas de Madrid, con `viajes_dia` (una fila por viaje y día de servicio) como tabla principal para SQL.

---

## 2. Idea candidata y datos necesarios

**Idea elegida:** la propuesta 3 de la [actividad 0](00_ideas.md), *Incidencias en Cercanías Madrid*. El usuario es el viajero habitual de Cercanías Madrid. El producto le dirá, para su línea y franja horaria, qué probabilidad hay de que su tren sufra una incidencia (retraso relevante o cancelación), para que pueda decidir si sale antes o cambia de medio.

Esta actividad tenía que responder tres preguntas de viabilidad de la ficha de la idea: si el feed trae trenes de Madrid, si trae retrasos y cancelaciones reales y si se puede cruzar con el horario programado.

| Información | Para qué | Fuente | Estado |
|---|---|---|---|
| Retraso y estado (circula, cancelado, añadido) de cada tren | Etiqueta de incidencia | GTFS-RT `trip_updates` | ✅ Obtenido (30-nov a 5-dic) |
| Línea, sentido y hora programada de salida | Variables y unidad de análisis | GTFS estático (`trips`, `routes`, `stop_times`) | ✅ Obtenido (versión del 30-nov) |
| Avisos de servicio (obras, averías, suspensiones) | Contexto, días atípicos, exclusión de líneas suspendidas | GTFS-RT `alerts` | ✅ Obtenido |
| Meteorología horaria | Variable explicativa | Open-Meteo | ⏳ Se incorporará en una fase posterior (ver 3.3) |
| Calendario laboral (festivos) | Variable de calendario | Festivos nacionales, autonómicos y locales | ⏳ Solo 8-dic y 25-dic; faltan los autonómicos y locales |
| Histórico de varias semanas, con fines de semana | Entrenar y validar con estacionalidad semanal | Colector propio | ⏳ En curso |

---

## 3. Fichas de las fuentes

### 3.1 GTFS-RT de Renfe: `trip_updates` y `alerts`

| Apartado | Descripción |
|---|---|
| **Proveedor** | Renfe Viajeros, portal [data.renfe.com](https://data.renfe.com/dataset) |
| **Acceso** | Descarga HTTP sin autenticación: `https://gtfsrt.renfe.com/trip_updates.pb` y `https://gtfsrt.renfe.com/alerts.pb` |
| **Formato** | Protobuf según el estándar [GTFS Realtime](https://gtfs.org/documentation/realtime/reference/). Se lee con `gtfs-realtime-bindings` |
| **Método de obtención** | Colector propio ([`colector_gtfsrt.py`](../../src/ingesta/colector_gtfsrt.py)) desplegado en Railway. Pide los dos feeds cada 20 s, guarda cada respuesta que cambia (comprimida con gzip) y registra todos los intentos en un log diario. Para esta muestra, las capturas se exportaron a JSON y se empaquetaron en `json.zip` |
| **Fecha de acceso** | Capturas del 30-nov-2026 (tarde) al 5-dic-2026 (madrugada) |
| **Condiciones de uso** | CC BY 4.0: permite reutilizar, transformar y redistribuir citando a Renfe. Evidencias: [ficha de avisos en data.renfe.com](https://data.renfe.com/dataset/incidencias-avisos), [condiciones generales](http://data.renfe.com/legal) y el catálogo [Transitland](https://www.transit.land/feeds/f-cercan%C3%ADas~renfe~rt), que identifica el feed como CC-BY-4.0 |
| **Privacidad** | Datos operativos de la red. No contienen información personal ni identificadores de personas |
| **Qué se comparte** | El código y las instrucciones. Los datos no se versionan por volumen (`json.zip` ocupa 272 MB comprimido y 4,5 GB descomprimido; la capa raw crece ~2,5 GB/mes), aunque la licencia lo permitiría con atribución |
| **Frecuencia** | Renfe regenera el feed cada ~20 s. El hecho (un retraso) aparece con un desfase de segundos |
| **Cobertura** | Todos los núcleos de Cercanías. La limpieza se queda con Madrid (prefijo `10`, confirmado con el GTFS estático) |
| **Granularidad** | `trip_updates`: una entidad por tren en circulación y captura. Un mismo viaje aparece en cientos de capturas. `alerts`: una entidad por aviso activo y captura |
| **Variables principales** | `trip_id`, `schedule_relationship` (programado, cancelado, añadido), `delay` (s, negativo = adelanto), `stop_time_update` (siguiente parada, llegada prevista, paradas omitidas), `header.timestamp`. En `alerts`: `active_period`, `informed_entity` (rutas, paradas), texto |
| **Limitaciones** | No trae fecha de servicio, sentido ni hora programada; `route_id` viene vacío en el 99,9 % de los viajes. Todo ello se reconstruye o se toma del GTFS estático |

Detalle de campos y trampas de lectura: [`data/README.md`](../../data/README.md), secciones 4 y 5.

### 3.2 GTFS estático de Renfe Cercanías

| Apartado | Descripción |
|---|---|
| **Proveedor** | Renfe Viajeros, conjunto [*Horarios cercanías*](https://data.renfe.com/dataset/horarios-cercanias) |
| **Acceso** | Descarga directa sin autenticación: `https://ssl.renfe.com/ftransit/Fichero_CER_FOMENTO/fomento_transit.zip` |
| **Formato** | ZIP con CSV (`.txt`) según [GTFS Schedule](https://gtfs.org/documentation/schedule/reference/), ~15,6 MB |
| **Método de obtención** | [`descargar_gtfs_estatico.py`](../../src/ingesta/descargar_gtfs_estatico.py), una vez al día. Solo guarda una versión nueva si cambia el hash del ZIP |
| **Versión usada** | Descargada el 30-nov-2026 (`data/raw/gtfs_estatico/fecha_descarga=2026-11-30/fomento_transit.zip`) |
| **Condiciones de uso** | ⚠️ **Pendiente de confirmar** en la [ficha del conjunto](https://data.renfe.com/dataset/horarios-cercanias). Hasta confirmarlo, no se publican extractos en el repositorio |
| **Privacidad** | Sin datos personales |
| **Frecuencia y cobertura** | Vigencia aproximada de un mes; todos los núcleos. Los `trip_id` cambian entre versiones, así que cada captura debe cruzarse con la versión vigente ese día |
| **Granularidad** | `trips.txt`: un viaje programado. `stop_times.txt`: una parada de un viaje |
| **Uso en el proyecto** | Línea, sentido, hora de salida del origen y horario por parada, para validar `delay` |
| **Limitación detectada** | Las cabeceras y los valores llevan espacios de relleno: hay que aplicar `str.strip()` al leerlo |

### 3.3 Open-Meteo (pendiente para una fase posterior)

> **Decisión del equipo:** la meteorología queda fuera del alcance de esta actividad y se incorporará más adelante. En esta entrega nos centramos en validar la fuente principal (GTFS-RT) y la definición de incidencia. Hasta entonces, el retraso y las incidencias se analizan sin variables meteorológicas.

| Apartado | Descripción |
|---|---|
| **Acceso** | API sin clave: `archive-api.open-meteo.com` (histórico) y `api.open-meteo.com/v1/forecast` |
| **Estado** | El paso de unión con las celdas ya existe en la limpieza (`DESCARGAR_METEO`), pero está **desactivado** y solo se ha probado con una respuesta simulada. No forma parte de la salida actual |
| **Qué falta** | Descargar el histórico real del periodo capturado, validar la unión por hora local y revisar las condiciones de uso |
| **Condiciones de uso** | ⚠️ **Pendiente de revisar** |
| **Limitaciones** | Un único punto para una red de ~100 km; las horas pasadas son salida de modelo, no observaciones. Alternativa con datos observados: AEMET OpenData (requiere clave) |

---

## 4. Datos de partida

| Concepto | Valor |
|---|---|
| Fichero | `json.zip`: 38.111 JSON (19.004 `trip_updates` y 19.107 `alerts`) |
| Periodo | 30-nov a 5-dic de 2026. El primer y el último día son parciales |
| Días completos | 1 a 4 de diciembre (martes a viernes) |
| Frecuencia de captura | Mediana de 20 s; ningún intervalo entre ficheros mayor de ~101 s |
| Zona horaria | Todo en UTC; en diciembre, Madrid es UTC+1 |
| Integridad | Todos los JSON se leen y ninguno repite contenido (comparación por CRC) |

El diagnóstico de esquema y valores se hizo sobre muestras (300 ficheros de cada tipo para el esquema; 150 snapshots, unas 48.600 entidades, para los valores) y la limpieza se ejecutó sobre el zip completo.

---

## 5. Diagnóstico de calidad

Hallazgos sobre los datos brutos y regla de limpieza que los trata (detalle en la parte A del [notebook de limpieza](../../data/renfe_limpieza_completo.ipynb)):

| # | Problema | Magnitud | ¿Error o valor válido? | Regla |
|---|---|---|---|---|
| H1 | Snapshots de `trip_updates` vacíos (solo cabecera) | 1.490 (7,8 %) | Fallo del feed: no hay información | R1 |
| H2 | `header.timestamp` va por detrás de la hora del fichero | Mediana 15 s (0-80 s) | Normal: es hora de generación frente a hora de captura | R2 |
| H3 | Tiempos como texto de segundos Unix | Todas las columnas `time` | Formato | R2 |
| H4 | Retrasos desfasados ~24 h | 7.777 lecturas, alrededor de la medianoche de Madrid | Error de cambio de día de servicio (hipótesis) | R5 |
| H5 | Retrasos imposibles (< −30 min o > 6 h) | 1.369 lecturas | Error | R5 |
| H6 | `route_id` vacío | 99,9 % | Campo no informado | Cruce con GTFS |
| H7 | Cancelados sin paradas ni horas | 254 viajes-día | Válido: el campo no aplica | R12 |
| H8 | Viajes añadidos con `trip_id` `SPECIAL_10_…` | 60 viajes-día | Válido; se perdían con el filtro por prefijo | R4 |
| H10 | Misma parada dos veces en un viaje | 15.734 filas | Válido (una con hora y otra omitida): no es duplicado | R7 |
| H12 | Llegadas previstas a más de 48 h o ya pasadas | 2.793 / 5.814 | Dudoso: se marca, no se borra | R8 |
| H13 | Paradas omitidas (`SKIPPED`) | 100.650 filas | Válido: servicio recortado | R8, R13 |
| H14 | Sin fecha de servicio | Todos los viajes | Falta de dato | R12 |
| H15 | Cada aviso se repite en ~58 snapshots seguidos | Todos | Redundancia | R9 |
| H17 | Avisos sin fecha de fin ni `effect` | `effect` ausente en el 99,6 % | Campo no informado | R9 |
| H20 | Línea suspendida publicada como programada, con retraso que crece 1 min por minuto | C9: 42 de 43 viajes; 232 viajes-día `sin_avance` en total | Error de interpretación: el tren no circula | R15 |

**Controles sin incidencias:** no hay JSON corruptos, ni ficheros con contenido repetido, ni snapshots con cabecera repetida. Tras la limpieza, las claves de `viajes_dia` (`fecha_servicio`, `trip_id`) y de las celdas (`fecha_servicio`, `linea`, `franja`) son únicas.

---

## 6. Decisiones de limpieza

| Regla | Decisión | Justificación |
|---|---|---|
| R1 | Descartar snapshots vacíos y repetidos, contándolos | No aportan información; se cuentan como hueco de cobertura |
| R2 | `header.timestamp` como hora del snapshot; la del fichero se guarda como `ingest_ts` | La del feed es la del contenido |
| R4 | Madrid = prefijo `10` en `trip_id` o `route_id`, o `SPECIAL_10_` | Sin la segunda condición se perdían los 60 viajes añadidos |
| R5 | Retraso válido entre −30 min y +6 h. Los valores de ~±24 h se corrigen; el resto fuera de rango se anula. Se conserva `delay_raw` y una marca | Una primera versión con ±12 h dejaba pasar adelantos de −4 a −6 h. Los valores corregidos son plausibles (−4 a +225 min, mediana ~9 min). La corrección es una hipótesis y se puede desactivar (`CORREGIR_WRAP_24H`) |
| R6, R7 | Quitar solo duplicados exactos; las paradas repetidas se distinguen con `stop_idx` | La primera deduplicación borraba la fila con datos reales |
| R8 | Marcar llegadas pasadas (> 10 min) o lejanas (> 48 h), sin borrarlas | Pueden ser válidas; se decide al usarlas |
| R9–R11 | Una fila por aviso (última versión, primera y última captura); etiquetas de línea sin distinguir mayúsculas; categoría por palabras clave | Los avisos se repiten en cada snapshot y su texto cambia |
| R12 | Día de servicio con corte a las 03:00 de Madrid; franja = hora programada (del GTFS si cruza). Cancelados: hora habitual del mismo `trip_id` en otros días | El feed no trae fecha; la franja de un cancelado no puede salir de cuándo se vio la cancelación |
| R13 | Resumir cada viaje-día con retraso máximo, p90, mediana y última lectura; mínimo 3 observaciones para entrar en las tasas | Un viaje aparece en cientos de capturas: contar filas inflaría las incidencias |
| R15 | Excluir del modelado las líneas-día suspendidas (≥ 80 % de viajes sin avance, o ≥ 50 % con aviso de suspensión). Los viajes `sin_avance` sueltos solo se marcan | Sin esta regla, C9 salía con el 100 % de incidencias. Un tren averiado también se queda parado, así que no se excluye cada viaje |

**Etiqueta provisional de incidencia:** `delay_p90_s ≥ 15 min` o cancelación sin aviso de obras de su línea ese día. Se elige el p90 porque es más robusto que el máximo ante lecturas aisladas, y el umbral de 15 min porque deja un 20-40 % de positivos (sección 7.4). Se revisará en las fases de Estadística y ML.

---

## 7. EDA

Notebook: [`data/eda_renfe/renfe_eda.ipynb`](../../data/eda_renfe/renfe_eda.ipynb) (13 gráficos). Lo que revela cada bloque y qué decisión sugiere:

### 7.1 Cobertura del colector

| Día | Viajes-día | Franjas con cobertura ≥ 80 % | Cobertura del día |
|---|---|---|---|
| 30-nov (parcial) | 292 | 4 de 6 | 21,0 % |
| 1-dic | 1.253 | 21 de 23 | 86,9 % |
| 2-dic | 1.255 | 20 de 24 | 88,8 % |
| 3-dic | 1.256 | 21 de 24 | 89,9 % |
| 4-dic | 1.234 | 21 de 24 | 92,1 % |
| 5-dic (parcial) | 486 | 3 de 9 | 26,8 % |

Lo que falta en los días completos son los snapshots vacíos del propio feed, no caídas del colector. Los huecos largos sin datos útiles (hasta ~1 h 55 min) caen entre la 01:30 y las 03:00, sin servicio. **Decisión:** los análisis comparativos usan solo los días completos, y las celdas con cobertura < 80 % se marcan (`cobertura_ok`).

### 7.2 Volumen

C5 es la línea con más servicio (~250 viajes/día), seguida de C1, C10, C2, C4a y C4b. C9 y C4 tienen 10-15 viajes/día, así que sus tasas serán muy ruidosas. El perfil horario es el típico de cercanías: arranque a las 5 h, meseta de 6 a 21 h y caída desde las 22 h. Un viaje aparece de mediana en 284 capturas (~1,5 h); el filtro de 3 observaciones apenas descarta viajes.

### 7.3 Retrasos

Base: 5.393 viajes-día no cancelados, con observaciones suficientes, fuera de líneas suspendidas y con retraso válido.

| Métrica (min) | p25 | Mediana | p75 | p90 | p99 | Máx. |
|---|---|---|---|---|---|---|
| Máximo | 8 | 13 | 19 | 32 | 58 | 283 |
| Percentil 90 | 4 | 8 | 14 | 25,5 | 45,6 | 198,8 |
| Mediana | 0 | 2 | 6 | 14 | 28 | 110 |
| Última lectura | 3 | 7 | 15 | 28 | 52 | 283 |

- La distribución es **muy asimétrica**, con cola de horas. El máximo queda inflado por lecturas aisladas (mediana de 13 min frente a 8 del p90); las métricas están muy correlacionadas (Spearman máximo-p90: 0,93).
- **La línea es lo que más separa:** C1, C5 y C3 son puntuales (p90 mediano de 3-5 min) y C4a, C4b, C10, C2 y C8b tienen retrasos sistemáticos, con medianas cerca o por encima de 10 min.
- **La franja añade un patrón:** el retraso sube en la punta de mañana (7-9 h), baja a mediodía y vuelve a subir por la tarde.
- Entre días completos las diferencias son moderadas (p90 medio de 10,5 a 12,7 min).

### 7.4 Cancelaciones, viajes añadidos y paradas omitidas

| | Total | Observación |
|---|---|---|
| Cancelados | 254 viajes-día (4,4 %) | **C10 tiene 121 (el 18 % de sus viajes)**, todos los días y en todas las franjas. El resto de líneas, entre el 0 y el 5 % |
| Añadidos | 60 | Sin correspondencia en el GTFS estático |
| Con paradas omitidas | 179 (3,1 %) | 1.867 paradas omitidas en total |

### 7.5 Etiqueta de incidencia

Porcentaje de viajes-día que serían incidencia según métrica y umbral (sin cancelaciones, 5.470 viajes-día):

| Umbral | Máximo | Percentil 90 | Mediana | Última lectura |
|---|---|---|---|---|
| ≥ 5 min | 93,3 % | 69,7 % | 32,3 % | 64,1 % |
| ≥ 10 min | 64,4 % | 40,2 % | 16,5 % | 38,5 % |
| **≥ 15 min** | 42,9 % | **23,9 %** | 8,8 % | 26,0 % |
| ≥ 20 min | 24,2 % | 16,2 % | 4,0 % | 17,8 % |
| ≥ 30 min | 11,7 % | 7,5 % | 0,8 % | 9,1 % |

Con la etiqueta provisional (que añade las cancelaciones), la tasa global es del **26,6 %** sobre 5.721 viajes-día. Por línea, en los días completos, va del ~7 % de C1 y C5 al ~48 % de C4b. La línea explica más que la hora; dentro de cada línea, la punta de mañana es la franja más castigada.

### 7.6 Tabla de celdas línea × franja × día

796 celdas en los días completos: mediana de 6 viajes por celda, el 26 % con 3 viajes o menos y el 34 % con tasa 0. La correlación de la tasa de una misma línea-franja entre días es de 0,36-0,50. Hay señal persistente, pero con mucho ruido diario. **Decisión:** para modelar conviene trabajar a nivel viaje-día (con línea, franja y día como variables) o agregar franjas de 2-3 h.

### 7.7 Avisos

Solo 48 de los 515 avisos únicos son de Madrid: 16 de accesibilidad, 13 de incidencia, 12 «otros», 6 de obras y 1 de prueba. Casi ninguno trae fecha de fin ni `effect`. **No sirven como etiqueta**, pero sí como contexto: dos avisos de C9 confirman que su servicio está suspendido por obras y sustituido por autobús, lo que justifica R15. La clasificación por palabras clave tiene falsos positivos en «obras» (un ascensor en mantenimiento, los aseos de una estación).

### 7.8 Validación de `delay` con el GTFS estático

Se calculó el retraso implícito de cada lectura de parada (llegada prevista del feed − llegada programada en `stop_times.txt`) y se comparó con el `delay` que publica Renfe, sobre 1.471.344 lecturas comparables.

| Resultado | Valor |
|---|---|
| Viajes-día que cruzan con el GTFS por `trip_id` | 98,9 % (no cruzan los 60 añadidos y 1 programado) |
| Diferencia mediana `delay` − implícito | 0 s en todas las líneas, salvo C8b (+60 s) y C9 (−120 s) |
| Lecturas que coinciden exactamente / a ±2 min / con más de 5 min de diferencia | 53,7 % / 86,7 % / 1,4 % |
| Coincidencia a ±1 min con el tren a ≤ 2 min de la parada / a más de 10 min | 44 % / > 90 % |

**Conclusión:** `delay` se mide contra el horario publicado, y las diferencias entre líneas son retraso real. El cruce del 99 % confirma además que el prefijo `10` identifica a Madrid. Queda un ruido de 1-2 min cuando el tren está a punto de llegar, que puede mover viajes cerca del umbral.

---

## 8. Resultado: antes y después

| | Datos brutos | Silver |
|---|---|---|
| Snapshots `trip_updates` | 19.004 | 17.514 válidos (1.490 vacíos descartados) |
| Snapshots `alerts` | 19.107 | 515 avisos únicos → 48 de Madrid |
| Filas viaje × snapshot (Madrid) | 1.519.388 | Se conservan como `snapshots_viajes_madrid` |
| Filas parada × snapshot (Madrid) | 1.623.585 | Se conservan como `snapshots_paradas_madrid` |
| Lecturas de retraso | — | 7.777 corregidas (±24 h) y 1.369 anuladas, con el valor original en `delay_raw` |
| Unidad principal | Entidad por captura | **5.776 viajes-día** (5.613 `trip_id`); 5.721 válidos para modelar (sin líneas-día suspendidas ni viajes con menos de 3 observaciones) |
| Celdas línea × franja × día | — | 929 |
| Campos derivados | Sin fecha de servicio, línea, sentido ni franja | Fecha de servicio, franja, línea, sentido (GTFS), métricas de retraso, marcas de calidad, etiqueta y calendario |

**Tablas silver** (generadas en `datos_proyecto/`, en CSV y Parquet):

| Tabla | Una fila por |
|---|---|
| `viajes_dia` | Viaje y día de servicio (**tabla principal para SQL**) |
| `celdas_linea_franja_dia` | Línea × franja de 1 h × día |
| `alertas_madrid` / `alertas_madrid_informadas` | Aviso / aviso y entidad afectada |
| `cobertura_colector` / `huecos_colector` | Franja y día / hueco > 60 s entre capturas |
| `lineas_dias` | Línea y día (viajes sin avance, suspensión) |
| `barrido_umbrales` | Umbral de la etiqueta |
| `snapshots_viajes_madrid` / `snapshots_paradas_madrid` | Viaje por captura / parada por captura |

El diccionario de datos está en la sección C1 del [notebook de limpieza](../../data/renfe_limpieza_completo.ipynb).

---

## 9. Cómo reproducirlo

1. Instalar dependencias: `pip install -r requirements.txt`.
2. Obtener los datos brutos:
   - **Tiempo real:** el colector ([`colector_gtfsrt.py`](../../src/ingesta/colector_gtfsrt.py)) guarda las capturas en `data/raw/gtfsrt/`. La muestra de esta entrega es `json.zip` (capturas del 30-nov al 5-dic en JSON), que no se versiona por tamaño; se facilita al profesorado por la vía acordada.
   - **GTFS estático:** `python -m src.ingesta.descargar_gtfs_estatico` lo guarda en `data/raw/gtfs_estatico/fecha_descarga=AAAA-MM-DD/`. Para reproducir exactamente esta entrega hace falta la versión del 30-nov-2026.
3. Limpieza: en [`renfe_limpieza_completo.ipynb`](../../data/renfe_limpieza_completo.ipynb), ajustar `ZIP_PATH` y `GTFS_ZIP` en la celda B1 y ejecutar de principio a fin (~3 min la primera vez; después usa la caché `cache_renfe/`). La salida va a `datos_proyecto/`.
4. EDA: copiar `datos_proyecto/` a `data/eda_renfe/` y ejecutar [`renfe_eda.ipynb`](../../data/eda_renfe/renfe_eda.ipynb). La validación de la sección 9 también se puede lanzar sola con [`validacion_gtfs.py`](../../data/eda_renfe/validacion_gtfs.py).

---

## 10. Conclusiones sobre la viabilidad

**Lo que queda demostrado**

- El feed de Renfe permite construir una etiqueta de incidencia por viaje con datos reales, y el `delay` es coherente con el horario publicado.
- Hay señal aprovechable para el producto: la línea separa claramente viajes puntuales y retrasados, y la franja añade un patrón de punta de mañana.
- La etiqueta provisional da un balance razonable para clasificar (~27 % de positivos).

**Limitaciones y posibles sesgos**

- **Histórico corto y sesgado en calendario:** 4 días completos, todos laborables de martes a viernes. No se puede hablar aún de fines de semana, festivos ni estacionalidad.
- **Celdas pequeñas:** con una mediana de 6 viajes, la tasa por línea-franja-día es muy ruidosa.
- **Días atípicos:** el periodo coincide con obras anunciadas en C3, C4a y C5 (5-8 dic) y con la suspensión de C9. No se ha capturado todavía una semana «normal» completa.
- **Exclusión de cancelaciones por obras mal acotada:** 47 de las 52 cancelaciones excluidas son del 1 al 4 de diciembre, antes de que empezaran las obras anunciadas. La regla usa la ventana en la que se ve el aviso y no las fechas de su texto.
- **Viajes `sin_avance`:** 190 viajes fuera de C9 que no avanzan durante 30 min o más. El 72 % cuenta como incidencia y suponen el 9 % de todas las incidencias. Desde el feed no se distingue un tren averiado de uno publicado que nunca sale.
- **Ruido de medida de 1-2 min** cerca de la parada, que puede cambiar la etiqueta de viajes próximos al umbral.
- **Licencias del GTFS estático y de Open-Meteo pendientes de confirmar.**

**Decisiones para la siguiente fase**

1. Seguir capturando hasta tener al menos varias semanas, con fines de semana, antes de entrenar.
2. Llevar a SQL la tabla `viajes_dia` como base de la capa gold; las celdas se recalcularán en SQL con la granularidad que se decida.
3. Revisar la exclusión de cancelaciones por obras usando las fechas del texto del aviso, o dejar de aplicarla.
4. Decidir en equipo si los viajes `sin_avance` cuentan como incidencia o como dato no fiable.
5. Incorporar la meteorología (aplazada a una fase posterior, ver 3.3) y el calendario completo de festivos.
