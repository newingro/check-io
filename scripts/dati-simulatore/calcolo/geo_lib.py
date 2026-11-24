"""Minimal pure-Python/numpy helpers: read ISTAT polygon shapefiles (UTM 32N, WGS84)
and assign lat/lon points to polygons (even-odd rule, holes handled).
No third-party GIS library needed; nothing downloaded is executed."""
import struct
import numpy as np


def read_dbf(path):
    f = open(path, 'rb').read()
    n = struct.unpack('<I', f[4:8])[0]
    hl = struct.unpack('<H', f[8:10])[0]
    rl = struct.unpack('<H', f[10:12])[0]
    fields = []
    k = 32
    while f[k] != 0x0D:
        d = f[k:k + 32]
        fields.append((d[:11].split(b'\0')[0].decode('ascii'), chr(d[11]), d[16]))
        k += 32
    rows = []
    for i in range(n):
        rec = f[hl + i * rl: hl + (i + 1) * rl]
        if rec[:1] == b'*':
            rows.append(None)
            continue
        pos = 1
        row = {}
        for name, typ, ln in fields:
            raw = rec[pos:pos + ln]
            pos += ln
            try:
                txt = raw.decode('utf-8').strip()
            except UnicodeDecodeError:
                txt = raw.decode('latin1').strip()
            row[name] = txt
        rows.append(row)
    return rows


def read_shp_polygons(path):
    """Return list of (bbox, [ring arrays Nx2]) in file order."""
    f = open(path, 'rb').read()
    pos = 100
    out = []
    while pos < len(f):
        _, clen = struct.unpack('>ii', f[pos:pos + 8])
        pos += 8
        content = f[pos:pos + clen * 2]
        pos += clen * 2
        stype = struct.unpack('<i', content[:4])[0]
        if stype == 0:
            out.append((None, []))
            continue
        if stype not in (5, 15, 25):
            raise ValueError('unsupported shape type %d' % stype)
        bbox = struct.unpack('<4d', content[4:36])
        nparts, npts = struct.unpack('<ii', content[36:44])
        parts = list(struct.unpack('<%di' % nparts, content[44:44 + 4 * nparts]))
        off = 44 + 4 * nparts
        pts = np.frombuffer(content[off:off + 16 * npts], dtype='<f8').reshape(npts, 2)
        rings = []
        for j, s in enumerate(parts):
            e = parts[j + 1] if j + 1 < nparts else npts
            rings.append(pts[s:e])
        out.append((bbox, rings))
    return out


def latlon_to_utm32n(lat, lon):
    """WGS84 geographic -> UTM zone 32N (EPSG:32632), standard series (Snyder 1987)."""
    lat = np.radians(np.asarray(lat, dtype=float))
    lon = np.radians(np.asarray(lon, dtype=float))
    a = 6378137.0
    f = 1 / 298.257223563
    e2 = f * (2 - f)
    ep2 = e2 / (1 - e2)
    k0 = 0.9996
    lon0 = np.radians(9.0)
    N = a / np.sqrt(1 - e2 * np.sin(lat) ** 2)
    T = np.tan(lat) ** 2
    C = ep2 * np.cos(lat) ** 2
    A = np.cos(lat) * (lon - lon0)
    M = a * ((1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256) * lat
             - (3 * e2 / 8 + 3 * e2 ** 2 / 32 + 45 * e2 ** 3 / 1024) * np.sin(2 * lat)
             + (15 * e2 ** 2 / 256 + 45 * e2 ** 3 / 1024) * np.sin(4 * lat)
             - (35 * e2 ** 3 / 3072) * np.sin(6 * lat))
    x = k0 * N * (A + (1 - T + C) * A ** 3 / 6 + (5 - 18 * T + T ** 2 + 72 * C - 58 * ep2) * A ** 5 / 120) + 500000.0
    y = k0 * (M + N * np.tan(lat) * (A ** 2 / 2 + (5 - T + 9 * C + 4 * C ** 2) * A ** 4 / 24
                                     + (61 - 58 * T + T ** 2 + 600 * C - 330 * ep2) * A ** 6 / 720))
    return x, y


def points_in_rings(px, py, rings):
    inside = np.zeros(px.shape, dtype=bool)
    for r in rings:
        x1 = r[:-1, 0][None, :]
        y1 = r[:-1, 1][None, :]
        x2 = r[1:, 0][None, :]
        y2 = r[1:, 1][None, :]
        P = px[:, None]
        Q = py[:, None]
        with np.errstate(divide='ignore', invalid='ignore'):
            cross = ((y1 > Q) != (y2 > Q)) & (P < (x2 - x1) * (Q - y1) / (y2 - y1) + x1)
        inside ^= (np.count_nonzero(cross, axis=1) % 2 == 1)
    return inside


def assign_points(lat, lon, shp_path, dbf_path, code_field, filter_fn=None):
    """Return array of polygon codes (str) for each point, '' if none."""
    polys = read_shp_polygons(shp_path)
    attrs = read_dbf(dbf_path)
    x, y = latlon_to_utm32n(lat, lon)
    res = np.array([''] * len(x), dtype=object)
    for (bbox, rings), at in zip(polys, attrs):
        if bbox is None or at is None:
            continue
        if filter_fn is not None and not filter_fn(at):
            continue
        m = (x >= bbox[0]) & (x <= bbox[2]) & (y >= bbox[1]) & (y <= bbox[3]) & (res == '')
        idx = np.nonzero(m)[0]
        if len(idx) == 0:
            continue
        for s in range(0, len(idx), 500):
            sub = idx[s:s + 500]
            ins = points_in_rings(x[sub], y[sub], rings)
            res[sub[ins]] = at[code_field]
    return res
