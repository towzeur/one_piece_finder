#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════════════╗
║   ONE PIECE EXTRACT  v3.0 — Extracteur minimal GEBCO           ║
╠══════════════════════════════════════════════════════════════════╣
║  Ce script fait UNE seule chose :                               ║
║    • Filtrer le fichier GEBCO à ~651m                           ║
║    • Calculer les métriques qui nécessitent la grille complète  ║
║      (pente, distance côte, rugosité, check SW)                 ║
║    • Exporter un JSON léger + générer one_piece_app.html        ║
║                                                                  ║
║  Tout le reste (scoring, poids, filtrage, UI) → HTML/JS         ║
╚══════════════════════════════════════════════════════════════════╝
"""

import xarray as xr
import numpy as np
import pandas as pd
import json, os, re
from pathlib import Path

try:
    from scipy.ndimage import uniform_filter, distance_transform_edt

    SCIPY = True
    print("[OK] scipy")
except ImportError:
    SCIPY = False
    print("[!] scipy absent — pip install scipy (fallback activé)")

try:
    import dask

    DASK = True
    print("[OK] dask")
except ImportError:
    DASK = False
    print("[!] dask absent")


# ══════════════════════════════════════════════════════
#   CONFIG — uniquement ce qui est NÉCESSAIRE côté Python
# ══════════════════════════════════════════════════════

FILE_PATH = "gebco_2025_n50.0_s25.0_w126.0_e150.0.nc"
TARGET_DEPTH = 651
TOLERANCE = 60  # Légèrement élargi pour ne rien rater
STRIDE = 4  # Sous-échantillonnage (4 ≈ 1.8km/pixel)
SW_VISIBILITY_KM = 50  # Rayon check visibilité SW (grille nécessaire)
SW_BEARINGS = [195, 210, 225, 240, 255]  # Azimuts cône SW

OUTPUT_JSON = "one_piece_data.json"
OUTPUT_HTML = "one_piece_app.html"

DEPARTURE_PORTS = [
    {"name": "Yokosuka (JAMSTEC)", "lat": 35.3202, "lon": 139.6493},
    {"name": "Shimoda", "lat": 34.6733, "lon": 138.9455},
    {"name": "Ito Port", "lat": 34.9644, "lon": 139.1017},
    {"name": "Shueisha/Jump Tokyo", "lat": 35.6961, "lon": 139.7527},
    {"name": "Kochi (JAMSTEC)", "lat": 33.6268, "lon": 133.6770},
    {"name": "Nagoya Port", "lat": 35.0777, "lon": 136.8978},
    {"name": "Osaka Port", "lat": 34.6495, "lon": 135.4350},
]


# ══════════════════════════════════════════════════════
#   CHARGEMENT GEBCO (lazy)
# ══════════════════════════════════════════════════════

if not os.path.exists(FILE_PATH):
    print(f"[ERREUR] Fichier introuvable: '{FILE_PATH}'")
    exit(1)

stem = Path(FILE_PATH).stem.split("_")
try:
    lat_min, lat_max = float(stem[3][1:]), float(stem[2][1:])
    lon_min, lon_max = float(stem[4][1:]), float(stem[5][1:])
except Exception:
    lat_min, lat_max = 25.0, 50.0
    lon_min, lon_max = 126.0, 150.0

print(f"\nZone : {lat_min}–{lat_max}°N | {lon_min}–{lon_max}°E")
chunks = {"lat": 500, "lon": 500} if DASK else None
ds = xr.open_dataset(FILE_PATH, chunks=chunks)
region = ds["elevation"].sel(lat=slice(lat_min, lat_max), lon=slice(lon_min, lon_max))

print(f"Lecture x{STRIDE}...")
reg_sub = region.isel(lat=slice(0, None, STRIDE), lon=slice(0, None, STRIDE))
lats = reg_sub.lat.values
lons = reg_sub.lon.values
elev = reg_sub.values.astype(np.float32)
nlat, nlon = elev.shape
print(
    f"  Grille : {nlat}×{nlon} = {nlat * nlon:,} cellules — {elev.nbytes / 1e6:.0f} Mo"
)

LON_GRID, LAT_GRID = np.meshgrid(lons, lats)
ocean = elev < 0
land = ~ocean
lat_m = float(np.abs(np.diff(lats).mean())) * 111320
lon_m = (
    float(np.abs(np.diff(lons).mean()))
    * 111320
    * np.cos(np.radians(float(np.mean(lats))))
)
cell_km = ((lat_m + lon_m) / 2) / 1000

# Masque profondeur cible
depth_band = (
    ocean
    & (np.abs(elev) >= TARGET_DEPTH - TOLERANCE)
    & (np.abs(elev) <= TARGET_DEPTH + TOLERANCE)
)
n_band = int(depth_band.sum())
print(f"  Bande {TARGET_DEPTH}±{TOLERANCE}m : {n_band:,} cellules")
if not n_band:
    print("Aucune cellule — augmentez TOLERANCE")
    exit(0)


# ══════════════════════════════════════════════════════
#   CALCULS GRILLE (nécessitent les voisins → Python)
# ══════════════════════════════════════════════════════

# 1. Pente
print("Calcul pente...")
dy, dx = np.gradient(elev, lat_m, lon_m)
slope = np.degrees(np.arctan(np.sqrt(dx**2 + dy**2))).astype(np.float32)
del dx, dy

# 2. Distance côtière
print("Distance côtière...")
if SCIPY:
    dist_coast = (distance_transform_edt(~land) * cell_km).astype(np.float32)
else:
    dist_coast = np.full_like(elev, 80.0, dtype=np.float32)

# 3. Rugosité (proxy sédiment argile)
print("Proxy sédimentaire...")
if SCIPY:
    smooth = uniform_filter(elev, size=7)
    roughness = np.abs(elev - smooth).astype(np.float32)
    del smooth
    oc = roughness[ocean]
    p5, p95 = float(np.percentile(oc, 5)), float(np.percentile(oc, 95))
    roughness_n = np.clip((roughness - p5) / max(p95 - p5, 1.0), 0, 1).astype(
        np.float32
    )
    del roughness
else:
    roughness_n = np.clip(slope / 30.0, 0, 1).astype(np.float32)
# roughness_n=0 → fond lisse (argile), roughness_n=1 → fond irrégulier

# 4. Check visibilité SW (nécessite la grille entière)
print(f"Check SW {SW_VISIBILITY_KM}km ({len(SW_BEARINGS)} azimuts)...")
sw_blocked = np.zeros((nlat, nlon), dtype=bool)
n_steps = 6
step_km = SW_VISIBILITY_KM / n_steps

for bearing in SW_BEARINGS:
    for step in range(1, n_steps + 1):
        d = step * step_km
        for i in range(nlat):
            if not ocean[i, :].any():
                continue
            dlat = d * np.cos(np.radians(bearing)) / 111.32
            dlon = (
                d * np.sin(np.radians(bearing)) / (111.32 * np.cos(np.radians(lats[i])))
            )
            ti = int(np.clip(np.searchsorted(lats, lats[i] + dlat), 0, nlat - 1))
            tj = np.clip(np.searchsorted(lons, lons + dlon), 0, nlon - 1)
            for j in range(nlon):
                if elev[ti, tj[j]] >= 0:
                    sw_blocked[i, j] = True

sw_clear = (~sw_blocked) & ocean
print(
    f"  Cellules SW dégagé dans la bande : {int(sw_clear[depth_band].sum()):,}/{n_band:,}"
)

# 5. Distance à chaque port (peut être fait par candidat mais profite de la vectorisation)
print("Distances ports...")
port_dists_grid = {}
for p in DEPARTURE_PORTS:
    dlat = (LAT_GRID - p["lat"]) * 111.32
    dlon = (LON_GRID - p["lon"]) * 111.32 * np.cos(np.radians(p["lat"]))
    port_dists_grid[p["name"]] = np.sqrt(dlat**2 + dlon**2).astype(np.float32)


# ══════════════════════════════════════════════════════
#   EXTRACTION DES CANDIDATS
# ══════════════════════════════════════════════════════

print("Extraction candidats...")
ri, ci = np.where(depth_band)

records = []
for k in range(len(ri)):
    i, j = ri[k], ci[k]
    rec = {
        "lat": round(float(lats[i]), 4),
        "lon": round(float(lons[j]), 4),
        "depth": round(float(-elev[i, j]), 1),  # profondeur positive
        "slope": round(float(slope[i, j]), 2),
        "dist_coast": round(float(dist_coast[i, j]), 1),
        "roughness": round(float(roughness_n[i, j]), 3),  # 0=lisse,1=rugueux
        "sw_clear": bool(sw_clear[i, j]),
        "ports": {
            p["name"]: round(float(port_dists_grid[p["name"]][i, j]), 1)
            for p in DEPARTURE_PORTS
        },
    }
    records.append(rec)

print(f"  {len(records):,} candidats exportés")

# Sauvegarder JSON
meta = {
    "target_depth": TARGET_DEPTH,
    "tolerance": TOLERANCE,
    "stride": STRIDE,
    "lat_min": lat_min,
    "lat_max": lat_max,
    "lon_min": lon_min,
    "lon_max": lon_max,
    "cell_km": round(cell_km, 2),
    "sw_visibility_km": SW_VISIBILITY_KM,
    "total_candidates": len(records),
    "ports": [
        {"name": p["name"], "lat": p["lat"], "lon": p["lon"]} for p in DEPARTURE_PORTS
    ],
}
with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
    json.dump({"meta": meta, "points": records}, f, ensure_ascii=False)
print(f"JSON : {OUTPUT_JSON} ({os.path.getsize(OUTPUT_JSON) / 1e6:.1f} Mo)")


# ══════════════════════════════════════════════════════
#   GÉNÉRATION HTML (injection des données)
# ══════════════════════════════════════════════════════

print(f"\nGénération {OUTPUT_HTML}...")

# Lire le template HTML
template_path = "one_piece_app_template.html"
if os.path.exists(template_path):
    with open(template_path, "r", encoding="utf-8") as f:
        html_template = f.read()
    html_out = html_template.replace(
        "/*INJECT_DATA*/",
        f"var OP_DATA={json.dumps({'meta': meta, 'points': records}, ensure_ascii=False)};",
    )
else:
    # Fallback : juste un message si le template n'existe pas
    html_out = f"<script>var OP_DATA={json.dumps({'meta': meta, 'points': records}, ensure_ascii=False)};</script><p>Template manquant : one_piece_app_template.html</p>"

with open(OUTPUT_HTML, "w", encoding="utf-8") as f:
    f.write(html_out)

print(f"HTML : {OUTPUT_HTML} ({os.path.getsize(OUTPUT_HTML) / 1e6:.1f} Mo)")
print("\n✅ Extraction terminée !")
print(f"   → Ouvrez {OUTPUT_HTML} dans votre navigateur")
