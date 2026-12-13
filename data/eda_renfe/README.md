# EDA de los datos limpios de Renfe Cercanías Madrid

Análisis exploratorio de las tablas que genera `../renfe_limpieza_completo.ipynb` (capturas GTFS-RT del 30-nov al 5-dic de 2026).

| Fichero | Contenido |
|---|---|
| `renfe_eda.ipynb` | EDA ejecutado, con gráficos: calidad y cobertura, volumen, retrasos, cancelaciones, etiqueta de incidencia, celdas, avisos y validación de `delay` con el GTFS estático |
| `validacion_gtfs.py` | Script independiente de la validación de `delay` (sección 9 del notebook) |

## Cómo reproducirlo

1. Ejecuta `renfe_limpieza_completo.ipynb` con `GTFS_ZIP` apuntando a `data/raw/gtfs_estatico/fecha_descarga=2026-11-30/fomento_transit.zip`.
   - Las cabeceras y los valores de ese zip llevan espacios de relleno: en la celda B6.1, la función `rd` tiene que aplicar `str.strip()` a los nombres de columna y a los valores, o falla la lectura de `stop_times.txt`.
   - Guarda además los snapshots limpios en Parquet (`tu` → `snapshots_viajes_madrid.parquet`, `stu` → `snapshots_paradas_madrid.parquet`); los usa la sección 9.
2. Copia la carpeta de salida `datos_proyecto/` aquí (está en `.gitignore`).
3. Ejecuta `renfe_eda.ipynb`.

## Conclusiones principales

- La **línea** es lo que más separa los retrasos (C1 y C5 puntuales; C4a, C4b, C10, C2 y C8b con retrasos sistemáticos). La franja añade un pico en la punta de la mañana (7-9 h).
- El `delay` del feed **se mide contra el horario del GTFS estático** (diferencia mediana 0; el 87 % de las lecturas a ±2 min): las diferencias entre líneas son retraso real. El `trip_id` cruza con el GTFS en el ~99 % de los viajes-día.
- **C10** acumula casi la mitad de las cancelaciones (18 % de sus viajes, todos los días).
- La exclusión de cancelaciones «por obras» marca 47 de 52 casos en días en los que las obras anunciadas (5-8 dic) aún no habían empezado.
- C9 ya se excluye como línea suspendida (R15); los otros ~190 viajes `sin_avance` suponen ~9 % de las incidencias y hay que decidir cómo tratarlos.
- Las celdas línea × franja × día tienen pocos viajes: mejor modelar a nivel viaje-día o agregar franjas.
