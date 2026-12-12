"""Parcelle Nord-Rif A1 reference geometry (approximate).

Single source of truth shared by ingestion pipeline and API.
To be replaced by the official cadastral polygon when provided.
"""

PARCEL_CENTER = (-5.30, 35.22)
PARCEL_BBOX = (-5.36, 35.18, -5.24, 35.26)  # minx, miny, maxx, maxy (lon, lat)

PARCEL_POLYGON = [
    [-5.345, 35.195],
    [-5.295, 35.19],
    [-5.26, 35.205],
    [-5.255, 35.235],
    [-5.28, 35.255],
    [-5.315, 35.26],
    [-5.345, 35.24],
    [-5.352, 35.215],
    [-5.345, 35.195],
]

GRID_N = 6  # 6x6 analysis meshes inside the parcel
