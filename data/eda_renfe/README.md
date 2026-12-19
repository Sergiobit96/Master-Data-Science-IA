# EDA de los datos limpios de Renfe Cercanías Madrid

Análisis exploratorio de las tablas que genera `../renfe_limpieza_completo.ipynb` con 19 días de capturas GTFS-RT (30-nov a 18-dic de 2026; 16 días completos).

| Fichero | Contenido |
|---|---|
| `renfe_eda.ipynb` | EDA ejecutado, con gráficos: calidad y cobertura, volumen, evolución diaria y semanal, retrasos, cancelaciones, etiqueta de incidencia, celdas, avisos y validación de `delay` con el GTFS estático |
| `unir_gtfs.py` | Une todas las descargas diarias del GTFS estático en un solo zip de viajes de Madrid (`gtfs_madrid_union.zip`) |
| `validacion_gtfs.py` | Script independiente de la validación de `delay` (sección 10 del notebook) |

## Cómo reproducirlo

1. Construye el GTFS unido (los `trip_id` cambian con cada publicación; con un solo día de GTFS el cruce cae al ~66 % a partir del 15-dic):
   `python unir_gtfs.py ../raw/gtfs_estatico ../gtfs_madrid_union.zip`
2. Ejecuta `renfe_limpieza_completo.ipynb` con `GTFS_ZIP` apuntando a `data/gtfs_madrid_union.zip`.
   - Las cabeceras y los valores del GTFS de Renfe llevan espacios de relleno: en la celda B6.1, la función `rd` tiene que aplicar `str.strip()` a los nombres de columna y a los valores.
   - Guarda además los snapshots limpios en Parquet (`tu` → `snapshots_viajes_madrid.parquet`, `stu` → `snapshots_paradas_madrid.parquet`); los usa la validación.
3. Copia la carpeta de salida `datos_proyecto/` aquí (está en `.gitignore`).
4. Ejecuta `renfe_eda.ipynb`.

## Conclusiones principales

- 22.738 viajes-día; incidencia del 24,4 % (laborables 27,5 %, fin de semana 20,1 %, festivo 8-dic 11,7 %). El `trip_id` cruza con el GTFS unido en el 99,1 %.
- El 7-dic (lunes puente) se opera con horario de festivo: conviene añadirlo a `FESTIVOS`.
- La **línea** es lo que más separa la incidencia y su orden es estable entre semanas (C1 5,6 % … C4b 40,1 %). C5 empeora semana a semana y C3 mejora.
- El `delay` del feed **se mide contra el horario del GTFS estático** (diferencia mediana 0; el 86 % de las lecturas a ±2 min).
- **C10** acumula la mitad de las cancelaciones (451 de 899; 17,6 % de sus viajes, todos los días).
- La exclusión de cancelaciones «por obras» marca 183 casos, pero solo 52 caen en fechas citadas por los avisos.
- Viajes fantasma que R15 no detecta: C5 (~455 viajes/día) durante las obras del 5-8 dic y C8a el 12-13 dic (64 % `sin_avance`). Quitar `sin_avance` baja la incidencia al 22,8 %.
- Las celdas línea × franja × día tienen pocos viajes (mediana 6) y se parecen poco entre laborables (correlación 0,38): mejor modelar a nivel viaje-día o agregar franjas.
