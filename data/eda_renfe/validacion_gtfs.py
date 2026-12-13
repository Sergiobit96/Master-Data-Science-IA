# Uso: python validacion_gtfs.py salida_lineas.json salida_distancia.json  (desde data/eda_renfe/)
# Compara el delay del feed GTFS-RT con el retraso implícito frente al horario del GTFS estático.
# retraso implícito = llegada prevista (feed) - llegada programada (stop_times.txt, en la fecha de servicio)
import json, sys, zipfile
from pathlib import Path
import pandas as pd

DATOS = Path("datos_proyecto")
GTFS_ZIP = "../raw/gtfs_estatico/fecha_descarga=2026-11-30/fomento_transit.zip"   # relativo a data/eda_renfe/
TZ = "Europe/Madrid"

snap_v = pd.read_parquet(DATOS / "snapshots_viajes_madrid.parquet", columns=["h", "trip_id", "fecha_servicio", "linea", "delay_s"])
snap_p = pd.read_parquet(DATOS / "snapshots_paradas_madrid.parquet")
ids = set(snap_v.trip_id)
partes = []
for ch in pd.read_csv(zipfile.ZipFile(GTFS_ZIP).open("stop_times.txt"), dtype=str, chunksize=500_000):
    ch.columns = ch.columns.str.strip(); ch["trip_id"] = ch.trip_id.str.strip()
    partes.append(ch[ch.trip_id.isin(ids)])
st = pd.concat(partes).apply(lambda c: c.str.strip())
hms = st.arrival_time.str.split(":", expand=True).astype(int)
st["prog_s"] = hms[0] * 3600 + hms[1] * 60 + hms[2]
st = st[~st.duplicated(["trip_id", "stop_id"], keep=False)][["trip_id", "stop_id", "prog_s"]]

x = (snap_p[(snap_p.stop_status != "SKIPPED") & snap_p.arrival_ts.notna() & (snap_p.arrival_flag == "")]
     .merge(snap_v, on=["h", "trip_id"]).merge(st, on=["trip_id", "stop_id"]))
x["prog_ts"] = (pd.to_datetime(x.fecha_servicio).dt.tz_localize(TZ) + pd.to_timedelta(x.prog_s, unit="s")).dt.tz_convert("UTC")
x["implicito_s"] = (x.arrival_ts - x.prog_ts).dt.total_seconds()
x["dif_s"] = x.delay_s - x.implicito_s
x = x[x.dif_s.notna()]

def resumen(g):
    return pd.Series({"lecturas": len(g), "delay_feed_mediana_min": g.delay_s.median() / 60,
                      "implicito_mediana_min": g.implicito_s.median() / 60, "dif_mediana_s": g.dif_s.median(),
                      "pct_igual": (g.dif_s == 0).mean(), "pct_dif_le_2min": (g.dif_s.abs() <= 120).mean(),
                      "pct_dif_gt_5min": (g.dif_s.abs() > 300).mean()})
orden = sorted(x.linea.unique(), key=lambda l: (int("".join(c for c in l if c.isdigit())), l))
t = x.groupby("linea").apply(resumen, include_groups=False).reindex(orden)
t.loc["Total"] = resumen(x)
t = t.reset_index().rename(columns={"index": "linea"}).round(4)
t["lecturas"] = t.lecturas.astype(int)
codigo = Path(__file__).read_text(encoding="utf-8")
meta = [{"label": "validacion_gtfs.py", "value": codigo, "type": "code", "lang": "python"},
        {"label": "Input", "value": "snapshots_viajes_madrid.parquet, snapshots_paradas_madrid.parquet (salida de renfe_limpieza_completo.ipynb) y stop_times.txt del GTFS estático descargado el 30-nov-2026"}]
Path(sys.argv[1]).write_text(json.dumps({"rows": t.to_dict("records"), "meta": meta}, ensure_ascii=False), encoding="utf-8")

x["min_hasta"] = pd.cut((x.arrival_ts - x.snapshot_ts).dt.total_seconds() / 60, [-11, 2, 5, 10, 20, 40, 2880],
                        labels=["≤ 2", "2-5", "5-10", "10-20", "20-40", "> 40"])
b = x.groupby("min_hasta", observed=True).dif_s.agg(lecturas="size", dif_mediana_s="median",
                                                    pct_dif_le_1min=lambda s: (s.abs() <= 60).mean()).reset_index()
b["min_hasta"] = b.min_hasta.astype(str); b = b.round(4)
Path(sys.argv[2]).write_text(json.dumps({"rows": b.to_dict("records"), "meta": meta}, ensure_ascii=False), encoding="utf-8")
print(t.to_string()); print(b)
