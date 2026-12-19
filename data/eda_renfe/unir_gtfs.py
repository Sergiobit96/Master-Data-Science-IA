"""Une todas las versiones descargadas del GTFS estático en un solo zip, solo con los viajes de Madrid.

Para cada trip_id se queda con la versión más reciente que lo contiene. Así cruzan los viajes
de cualquier día capturado, aunque Renfe renueve los trip_id con cada publicación.

    python unir_gtfs.py <carpeta gtfs_estatico> <zip de salida> [prefijo=10]
"""
import io, sys, zipfile
from pathlib import Path
import pandas as pd

origen, salida = Path(sys.argv[1]), Path(sys.argv[2])
prefijo = sys.argv[3] if len(sys.argv) > 3 else "10"

def leer(z, nombre, **kw):
    df = pd.read_csv(z.open(nombre), dtype=str, **kw)
    df.columns = df.columns.str.strip()
    return df.apply(lambda c: c.str.strip())

trips, routes, stop_times = [], [], []
versiones = sorted(origen.glob("fecha_descarga=*/fomento_transit.zip"))
for i, f in enumerate(versiones):
    z = zipfile.ZipFile(f)
    t = leer(z, "trips.txt")
    t = t[t.trip_id.str.startswith(prefijo) | t.route_id.str.startswith(prefijo)].assign(_v=i)
    ids = set(t.trip_id)
    r = leer(z, "routes.txt"); r = r[r.route_id.str.startswith(prefijo)].assign(_v=i)
    st = []
    for ch in pd.read_csv(z.open("stop_times.txt"), dtype=str, chunksize=500_000):
        ch.columns = ch.columns.str.strip(); ch["trip_id"] = ch.trip_id.str.strip()
        st.append(ch[ch.trip_id.isin(ids)])
    st = pd.concat(st).apply(lambda c: c.str.strip()).assign(_v=i)
    trips.append(t); routes.append(r); stop_times.append(st)
    print(f"{f.parent.name}: {len(ids):,} viajes de Madrid", flush=True)

trips = pd.concat(trips); ultima = trips.groupby("trip_id")._v.max()
trips = trips.sort_values("_v").drop_duplicates("trip_id", keep="last")
routes = pd.concat(routes).sort_values("_v").drop_duplicates("route_id", keep="last")
stop_times = pd.concat(stop_times)
stop_times = stop_times[stop_times._v.values == stop_times.trip_id.map(ultima).values]

salida.parent.mkdir(parents=True, exist_ok=True)
with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
    for nombre, df in [("trips.txt", trips), ("routes.txt", routes), ("stop_times.txt", stop_times)]:
        z.writestr(nombre, df.drop(columns="_v").to_csv(index=False))
print(f"{len(trips):,} viajes únicos de {len(versiones)} versiones -> {salida}")
