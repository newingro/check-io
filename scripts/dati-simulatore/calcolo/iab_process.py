"""Inside Airbnb (CC BY 4.0) -> median nightly price and median estimated occupancy
per Italian municipality (ISTAT codes), plus dataset-wide / province medians.

Usage: python3 -I iab_process.py <script_dir> <simulatore_dir>
Reads only downloaded CSV files (never executes them)."""
import sys, os, json, re
import pandas as pd
import numpy as np

sys.path.insert(0, sys.argv[1])
from comuni_lib import load_comuni, norm, norm_drop_nonascii
from geo_lib import assign_points

BASE = sys.argv[2]
DL = os.path.join(BASE, 'download')
OUT = os.path.join(BASE, 'calcoli')
os.makedirs(OUT, exist_ok=True)
MIN_N = 30

# Datasets listed on https://insideairbnb.com/get-the-data/ (Italy), latest snapshot each.
DATASETS = [
    # id, folder, url path, kind, region code, city name (for city datasets), dataset-wide level
    ('bergamo',  'lombardia/bergamo/2026-09-25',  'region', '03', None, ('provincia', '016')),
    ('bologna',  'emilia-romagna/bologna/2026-09-19', 'city', '08', 'Bologna', None),
    ('florence', 'toscana/florence/2026-09-19', 'city', '09', 'Firenze', None),
    ('milan',    'lombardy/milan/2026-09-19', 'city', '03', 'Milano', None),
    ('naples',   'campania/naples/2026-09-19', 'city', '15', 'Napoli', None),
    ('puglia',   'puglia/puglia/2026-09-25', 'region', '16', None, ('regione', '16')),
    ('rome',     'lazio/rome/2026-09-17', 'city', '12', 'Roma', None),
    ('sicily',   'sicilia/sicily/2026-09-25', 'region', '19', None, ('regione', '19')),
    ('trentino', 'trentino-alto-adige-südtirol/trentino/2026-09-28', 'geo', '04', None, ('provincia', '022')),
    ('venice',   'veneto/venice/2026-09-16', 'city', '05', 'Venezia', None),
]

com = load_comuni(os.path.join(DL, 'comuni', 'Elenco-comuni-italiani.csv'))
com_by_code = com.set_index('cod_comune')
sop = pd.read_csv(os.path.join(DL, 'comuni', 'soppressi', 'Elenco comuni soppressi.csv'), sep=';',
                  encoding='latin1', dtype=str)
sop.columns = [c.strip() for c in sop.columns]


def successor(code, seen=None):
    """Follow ISTAT suppression chain to a currently existing comune code (or None)."""
    seen = seen or set()
    if code in com_by_code.index:
        return code
    if code in seen:
        return None
    seen.add(code)
    rows = sop[sop['Codice Comune'] == code]
    rows = rows[rows['Comune soppresso per scorporo'].isna()]
    nxt = set(rows['Codice del Comune associato alla variazione'].dropna())
    if len(nxt) != 1:
        return None
    return successor(nxt.pop(), seen)


def build_keys(reg):
    c = com[com.cod_regione == reg]
    exact, dropped = {}, {}
    for _, r in c.iterrows():
        names = {r.nome, r.nome_full}
        if isinstance(r.nome_altra, str):
            names.add(r.nome_altra)
        for n in names:
            for part in str(n).split('/'):
                exact.setdefault(norm(part), set()).add(r.cod_comune)
                dropped.setdefault(norm_drop_nonascii(part), set()).add(r.cod_comune)
    s = sop[sop['Codice Comune'].str[:3].isin(set(c.cod_provincia))]
    supp = {}
    for _, r in s.iterrows():
        supp.setdefault(norm(r['Denominazione Comune']), set()).add(r['Codice Comune'])
    return exact, dropped, supp


def match_name(name, keys):
    exact, dropped, supp = keys
    k = norm(name)
    if k in exact and len(exact[k]) == 1:
        return next(iter(exact[k])), 'esatto'
    if k in exact:
        return None, 'ambiguo'
    kd = norm_drop_nonascii(name.replace('�', ''))
    if kd in dropped and len(dropped[kd]) == 1:
        return next(iter(dropped[kd])), 'lettere_accentate_perse'
    if k in supp and len(supp[k]) == 1:
        succ = successor(next(iter(supp[k])))
        if succ:
            return succ, 'comune_soppresso->' + succ
    return None, 'non_trovato'


def parse_price(s):
    if pd.isna(s):
        return np.nan
    try:
        return float(str(s).replace('$', '').replace('€', '').replace(',', '').strip())
    except ValueError:
        return np.nan


rows_comuni, rows_aree, meta, unmatched, match_log = [], [], [], [], []
for ds_id, path, kind, reg, city, wide in DATASETS:
    f = os.path.join(DL, 'iab', ds_id, 'listings.csv.gz')
    df = pd.read_csv(f, compression='gzip', low_memory=False,
                     usecols=['id', 'last_scraped', 'neighbourhood_cleansed', 'neighbourhood_group_cleansed',
                              'latitude', 'longitude', 'room_type', 'price', 'number_of_reviews_ltm',
                              'estimated_occupancy_l365d'])
    n_all = len(df)
    df['price_num'] = df['price'].map(parse_price)
    q = df[(df.room_type == 'Entire home/apt') & (df.price_num > 0) & (df.number_of_reviews_ltm >= 1)].copy()
    q['occ_pct'] = q['estimated_occupancy_l365d'] / 365 * 100

    if kind == 'city':
        c = com[(com.cod_regione == reg) & (com.nome.map(norm) == norm(city))]
        assert len(c) == 1, city
        q['cod_comune'] = c.cod_comune.iloc[0]
        q['match'] = 'dataset_citta'
    elif kind == 'region':
        keys = build_keys(reg)
        names = df['neighbourhood_cleansed'].dropna().unique()
        mp = {}
        for n in names:
            code, how = match_name(n, keys)
            mp[n] = code
            cnt_all = int((df.neighbourhood_cleansed == n).sum())
            if code is None:
                unmatched.append({'dataset': ds_id, 'nome': n, 'annunci_totali': cnt_all, 'motivo': how})
            elif how != 'esatto':
                match_log.append({'dataset': ds_id, 'nome_dataset': n, 'cod_comune': code,
                                  'nome_istat': com_by_code.loc[code, 'nome'], 'metodo': how,
                                  'annunci_totali': cnt_all})
        q['cod_comune'] = q.neighbourhood_cleansed.map(mp)
        q['match'] = 'neighbourhood_cleansed'
    else:  # geo: point in polygon with ISTAT 2026 municipal boundaries
        conf = os.path.join(DL, 'confini')
        q['cod_comune'] = assign_points(q.latitude.values, q.longitude.values,
                                        os.path.join(conf, 'Com01012026_g_WGS84.shp'),
                                        os.path.join(conf, 'Com01012026_g_WGS84.dbf'), 'PRO_COM_T')
        q.loc[q.cod_comune == '', 'cod_comune'] = None
        q['match'] = 'coordinate_confini_istat_2026'

    scr = pd.to_datetime(df.last_scraped)
    m = {'dataset': ds_id, 'url': 'https://data.insideairbnb.com/italy/%s/data/listings.csv.gz' % path,
         'data_snapshot': path.split('/')[-1], 'last_scraped_min': str(scr.min().date()),
         'last_scraped_max': str(scr.max().date()), 'annunci_totali': n_all,
         'annunci_entire_home': int((df.room_type == 'Entire home/apt').sum()),
         'annunci_qualificati': len(q), 'qualificati_senza_comune': int(q.cod_comune.isna().sum()),
         'occ_mancante': int(q.occ_pct.isna().sum())}
    meta.append(m)

    g = q.dropna(subset=['cod_comune']).groupby('cod_comune')
    for code, grp in g:
        rows_comuni.append({'dataset': ds_id, 'cod_comune': code, 'nome': com_by_code.loc[code, 'nome'],
                            'cod_provincia': com_by_code.loc[code, 'cod_provincia'],
                            'cod_regione': com_by_code.loc[code, 'cod_regione'],
                            'n': len(grp), 'prezzo_mediano': grp.price_num.median(),
                            'occ_mediana_pct': grp.occ_pct.median(), 'n_occ': int(grp.occ_pct.notna().sum())})
    if wide is not None:
        lvl, code = wide
        if lvl == 'regione':
            # dataset-wide (all qualifying listings) and per-province
            rows_aree.append({'dataset': ds_id, 'livello': 'regione', 'codice': code, 'n': len(q),
                              'prezzo_mediano': q.price_num.median(), 'occ_mediana_pct': q.occ_pct.median(),
                              'note': 'mediana su tutto il dataset'})
            qq = q.dropna(subset=['cod_comune']).copy()
            qq['prov'] = qq.cod_comune.str[:3]
            for p, grp in qq.groupby('prov'):
                rows_aree.append({'dataset': ds_id, 'livello': 'provincia', 'codice': p, 'n': len(grp),
                                  'prezzo_mediano': grp.price_num.median(), 'occ_mediana_pct': grp.occ_pct.median(),
                                  'note': 'annunci del dataset regionale assegnati ai comuni della provincia'})
        else:
            provs = set(q.dropna(subset=['cod_comune']).cod_comune.str[:3])
            rows_aree.append({'dataset': ds_id, 'livello': 'provincia', 'codice': code, 'n': len(q),
                              'prezzo_mediano': q.price_num.median(), 'occ_mediana_pct': q.occ_pct.median(),
                              'note': 'mediana su tutto il dataset; province dei comuni assegnati: %s' % sorted(provs)})

pc = pd.DataFrame(rows_comuni)
pc['pubblicabile'] = pc.n >= MIN_N
pc.to_csv(os.path.join(OUT, 'iab_comuni.csv'), index=False)
pd.DataFrame(rows_aree).to_csv(os.path.join(OUT, 'iab_aree.csv'), index=False)
pd.DataFrame(unmatched).to_csv(os.path.join(OUT, 'iab_nomi_non_abbinati.csv'), index=False)
pd.DataFrame(match_log).to_csv(os.path.join(OUT, 'iab_abbinamenti_non_esatti.csv'), index=False)
json.dump(meta, open(os.path.join(OUT, 'iab_meta.json'), 'w'), indent=1, ensure_ascii=False)

print(pd.DataFrame(meta).to_string())
print('comuni con valore (n>=30):', int(pc.pubblicabile.sum()), 'su', len(pc))
print(pc[pc.pubblicabile].groupby('dataset').size().to_dict())
print(pd.DataFrame(rows_aree).to_string())
print('non abbinati:', unmatched)
print(pd.DataFrame(match_log).to_string())
