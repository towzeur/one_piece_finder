# 🏴‍☠️ One Piece Finder

**Interactive map application to locate the optimal submerged zone at 651m depth in the Sea of Japan** — inspired by the legendary treasure of Gol D. Roger.

🔗 **Live Demo:** https://towzeur.github.io/one_piece_finder/

---

## 🌊 Overview

One Piece Finder is a geospatial analysis tool that processes GEBCO bathymetric data to identify candidate locations matching specific criteria for a hypothetical underwater discovery at **651 meters depth**.

The application combines:
- **Python preprocessing** (data extraction from GEBCO netCDF files)
- **Client-side scoring engine** (fully interactive in-browser analysis)
- **Leaflet-based map visualization** with heatmaps and ranking

---

## ✨ Features

### 🗺️ Interactive Map
- **Candidate markers** color-coded by score (green ≥80 → red <35)
- **Heatmap overlay** showing density of high-scoring locations
- **Multiple base maps** (satellite, terrain, dark mode, etc.)
- **Click any marker** to view detailed score breakdown

### ⚖️ Customizable Scoring System

Adjust weights for each criterion in real-time:

| Criterion | Description | Default Weight |
|-----------|-------------|----------------|
| 🟦 Depth match | Proximity to target 651m depth | 30% |
| 🟩 Slope stability | Seafloor gradient (flatter = better) | 20% |
| 🟪 Clay sediment | Smooth sediment (argile) detection | 20% |
| 🟧 SW visibility | Southwest approach visibility check | 15% |
| 🟦 Port reach | Distance to departure ports | 8% |
| 🟦 JAMSTEC proximity | Distance to research bases | 7% |
| 🟪 Coastal distance | Distance from coastline | 5% |

### 🎯 Filters

- **Minimum score threshold** — hide low-scoring candidates
- **Depth tolerance** — acceptable range around 651m (±10–100m)
- **Max slope** — exclude steep terrain (>1°–45°)
- **SW visibility filter** — mandatory clear southwest approach

### 🚢 Port & Base Management

**Departure Ports** (default 7 ports including Yokosuka, Tokyo, Osaka):
- Toggle individual ports on/off
- Add custom ports with name + coordinates
- Three scoring modes:
  - **Best match** — closest active port determines score
  - **Average** — mean score across all active ports
  - **All reachable** — must be within range of every port

**JAMSTEC Research Bases** (5 default locations):
- Toggle bases on/off
- Add custom research facilities
- Configurable influence radius (50–800 km)

### ⏱️ Isochrone Analysis

- **Travel time slider** (1–48 hours)
- **Boat speed adjustment** (5–50 km/h)
- Visual reach rings showing scoring cutoff distance
- 6h and 12h isochrone overlays

### 📋 Ranking Panel

- **Sortable list** of all candidates by score
- **Search filter** by port name, coordinates, or metadata
- **Quick actions** per candidate:
  - Fly to location on map
  - Copy coordinates to clipboard
  - Open in Google Maps

### 📊 Real-time Statistics

Top bar displays:
- Total candidates matching current filters
- Highest score found
- Number of locations displayed on map

---

## 🚀 Usage

### For End Users

1. **Open the app** in your browser (no installation required)
2. **Explore the map** — pan/zoom to navigate the Sea of Japan
3. **Adjust scoring weights** in the ⚖️ Scoring panel
4. **Filter results** by minimum score, depth tolerance, or slope
5. **Click markers** to see detailed score breakdowns
6. **Use the ranking panel** to browse top candidates
7. **Toggle layers** for ports, military zones, JAMSTEC bases, isochrones

### For Developers (Data Regeneration)

If you need to regenerate the data with different parameters:

```bash
# Requirements
pip install xarray numpy pandas scipy dask netCDF4

# Run extraction
python one_piece_extract.py
```

This will:
1. Load GEBCO bathymetric data
2. Extract candidates at 651m ± tolerance
3. Calculate slope, sediment, SW visibility, distances
4. Generate `one_piece_data.json` + `index.html`

---

## 📁 Project Structure

```
one_piece_finder/
├── index.html              # Main application (standalone)
├── one_piece_data.json     # Pre-computed candidate data
├── one_piece_extract.py    # Python extraction script
├── gebco_*.nc              # GEBCO bathymetric source data
└── README.md               # This file
```

---

## 🎨 UI Layout

```
┌─────────────────────────────────────────────────────────────┐
│ 🏴‍☠️ ONE PIECE FINDER │ ⚖️ Scoring │ 📊 Details │ 📋 Ranking │
├──────────┬──────────────────────────────────────┬───────────┤
│ Scoring  │                                      │  Ranking  │
│ (slide)  │           INTERACTIVE MAP            │   List    │
│          │         (Leaflet + Heatmap)          │           │
│ Details  │                                      │           │
│ (panel)  │                                      │           │
└──────────┴──────────────────────────────────────┴───────────┘
```

---

## 🛠️ Technologies

- **Frontend:** Vanilla JavaScript, Leaflet, Leaflet.heat
- **Styling:** Custom CSS with CSS variables (dark theme)
- **Data Processing:** Python (xarray, numpy, scipy, pandas)
- **Source Data:** GEBCO 2025 Bathymetry (netCDF format)

---

## 📝 Notes

- **SW Visibility Check:** Ensures clear southwest approach (5 azimuths: 195°–255°) over 50km radius
- **Sediment Proxy:** Low roughness = smooth clay deposits (favorable)
- **Military Zones:** Pre-loaded restricted areas shown as red overlays
- **Performance:** Subsampling stride of 4 (~1.8km/pixel) for responsive rendering

---

## 📄 License

This project is for educational and entertainment purposes. GEBCO data is subject to [GEBCO licensing terms](https://www.gebco.net/data_and_products/gridded_bathymetry_data/#terms).

---

## 🙏 Acknowledgments

- **GEBCO** for global bathymetric data
- **Leaflet** for the mapping library
- **JAMSTEC** for real research base locations
- Eiichiro Oda for the inspiration 🏴‍☠️
