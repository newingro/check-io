"""Independent spot checks of dati_italia.json against the raw downloads (different code path)."""
import sys, csv, gzip, json, statistics, io
S = sys.argv[1]
d = json.load(open(S + '/dati_italia.json', encoding='utf-8'))
# 1) ISTAT comune Firenze 2024 from raw bulk CSVs
n = [r for r in csv.reader(open(S + '/download/istat/bulk/presenze_comunali_2019_2025.csv', encoding='utf-8')) if r[0] == '2024' and r[6].strip() == '048017'][0]
c = [r for r in csv.reader(open(S + '/download/istat/bulk/capacita_comunale_2019_2025.csv', encoding='utf-8')) if r[0] == '2024' and r[7] == '048017'][0]
v = float(n[25]) / (float(c[53]) * 366) * 100
print('Firenze 2024: presenze extra', n[25], 'letti extra', c[53], '->', round(v, 2), '| json', d['comuni']['048017']['occupazione'])
# 2) ISTAT region Puglia (ITF4) 2024 nights from SDMX CSV, beds = sum of comuni of region 16 (codes 071-075,110)
nights = [r for r in csv.DictReader(open(S + '/download/istat/presenze_DF7.csv', encoding='utf-8'))
          if r['REF_AREA'] == 'ITF4' and r['TYPE_ACCOMMODATION'] == 'OTHER' and r['TIME_PERIOD'] == '2024'][0]
beds = sum(float(r[53]) for r in csv.reader(open(S + '/download/istat/bulk/capacita_comunale_2019_2025.csv', encoding='utf-8'))
           if r[0] == '2024' and len(r[7]) == 6 and r[7][:3] in ('071', '072', '073', '074', '075', '110'))
print('Puglia 2024: presenze', nights['OBS_VALUE'], 'letti', beds, '->', round(float(nights['OBS_VALUE']) / (beds * 366) * 100, 2), '| json', d['regioni']['16']['occupazione'])
# 3) Inside Airbnb Florence median price / occupancy with csv + statistics
def q(path, filt=None):
    rows = csv.DictReader(io.TextIOWrapper(gzip.open(path), encoding='utf-8'))
    p, o = [], []
    for r in rows:
        if r['room_type'] != 'Entire home/apt' or not r['price']:
            continue
        pr = float(r['price'].replace('$', '').replace(',', ''))
        if pr <= 0 or int(r['number_of_reviews_ltm'] or 0) < 1:
            continue
        if filt and r['neighbourhood_cleansed'] != filt:
            continue
        p.append(pr); o.append(float(r['estimated_occupancy_l365d']) / 365 * 100)
    return len(p), statistics.median(p), statistics.median(o)
print('Firenze IAB:', q(S + '/download/iab/florence/listings.csv.gz'), '| json', d['comuni']['048017']['prezzo_notte'], d['comuni']['048017'].get('occupazione_stima_insideairbnb'))
print('Ostuni IAB:', q(S + '/download/iab/puglia/listings.csv.gz', 'Ostuni'), '| json', d['comuni']['074012']['prezzo_notte'])
print('Puglia IAB all:', q(S + '/download/iab/puglia/listings.csv.gz'), '| json', d['regioni']['16']['prezzo_notte'])
# 4) structure
assert len(d['regioni']) == 20 and len(d['province']) == 107
for k, v in d['comuni'].items():
    assert k[:3] == v['provincia'] and v['regione'] == d['province'][v['provincia']]['regione'], k
    assert v['occupazione'] or v['prezzo_notte']
    for f in ('occupazione', 'occupazione_stima_insideairbnb'):
        if v.get(f):
            assert 0 < v[f]['valore'] <= 100
print('struttura ok; comuni', len(d['comuni']))
