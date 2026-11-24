"""Check: share of qualifying listings of each city dataset whose coordinates fall inside the comune (ISTAT 2026 boundaries)."""
import sys, pandas as pd, numpy as np
sys.path.insert(0, sys.argv[1])
from geo_lib import assign_points
S = sys.argv[2]
conf = S + '/download/confini'
CITY = {'bologna': '037006', 'florence': '048017', 'milan': '015146', 'naples': '063049', 'rome': '058091', 'venice': '027042'}
for ds, code in CITY.items():
    df = pd.read_csv(S + '/download/iab/%s/listings.csv.gz' % ds, compression='gzip', low_memory=False,
                     usecols=['latitude', 'longitude', 'room_type', 'price', 'number_of_reviews_ltm'])
    p = pd.to_numeric(df.price.str.replace('$', '').str.replace(',', ''), errors='coerce')
    q = df[(df.room_type == 'Entire home/apt') & (p > 0) & (df.number_of_reviews_ltm >= 1)]
    g = assign_points(q.latitude.values, q.longitude.values, conf + '/Com01012026_g_WGS84.shp', conf + '/Com01012026_g_WGS84.dbf', 'PRO_COM_T')
    print(ds, len(q), 'dentro il comune %s: %.2f%%' % (code, (g == code).mean() * 100))
