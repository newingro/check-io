"""ISTAT gross bed-place utilisation for non-hotel accommodation (esercizi extra-alberghieri).

  tasso lordo (%) = presenze / (posti letto x giorni dell'anno) x 100

  presenze  : ISTAT SDMX dataflow 122_54_DF_DCSC_TUR_7 (annual nights, DATA_TYPE=NI,
              COUNTRY_RES_GUESTS=WORLD) for regions/provinces; ISTAT bulk file
              '2_dati_comunali.xlsx' (DCSC_Occupancy_in_collective_accommodation.zip) for comuni
  posti letto: ISTAT bulk file 'Capacità comunale 2002-2025.xlsx'
              (DCSC Capacity of tourist accommodation municipal.zip), summed to province/region;
              the sums are checked against SDMX dataflow 122_54_DF_DCSC_TUR_1 where available.

Usage: python3 -I istat_process.py <script_dir> <simulatore_dir>"""
import sys, os, json
import pandas as pd
import numpy as np

sys.path.insert(0, sys.argv[1])
from comuni_lib import load_comuni, norm

BASE = sys.argv[2]
DL = os.path.join(BASE, 'download')
OUT = os.path.join(BASE, 'calcoli')
os.makedirs(OUT, exist_ok=True)
DAYS = {2019: 365, 2020: 366, 2021: 365, 2022: 365, 2023: 365, 2024: 366, 2025: 365}

com = load_comuni(os.path.join(DL, 'comuni', 'Elenco-comuni-italiani.csv'))
prov_names = com.drop_duplicates('cod_provincia').set_index('cod_provincia')[['provincia', 'cod_regione']]
reg_names = com.drop_duplicates('cod_regione').set_index('cod_regione')['regione']

# --- REF_AREA (CL_ITTER107) -> province / region codes, by name -------------------------
itter = {}
for line in open(os.path.join(DL, 'istat', 'CL_ITTER107.txt'), encoding='utf-8'):
    p = line.rstrip('\n').split(' | ')
    itter[p[0]] = p[1]
nights = pd.read_csv(os.path.join(DL, 'istat', 'presenze_DF7.csv'), dtype={'TIME_PERIOD': int})
areas = sorted(nights.REF_AREA.unique())
pkey = {norm(n.split('/')[0]): c for c, n in prov_names.provincia.items()}
# the only naming difference between CL_ITTER107 and the comuni list (checked by the assert below)
pkey[norm('Reggio di Calabria')] = pkey[norm('Reggio Calabria')]
rkey = {norm(n.split('/')[0]): c for c, n in reg_names.items()}
area_map = {}
for a in areas:
    nm = norm(itter[a].split('/')[0])
    if a == 'IT':
        area_map[a] = ('italia', 'IT')
    elif len(a) == 4 and a not in ('ITD1', 'ITD2') and nm in rkey:          # NUTS2-like region codes
        area_map[a] = ('regione', rkey[nm])
    elif (len(a) == 5) and nm in pkey:                                        # provinces
        area_map[a] = ('provincia', pkey[nm])
    elif a in ('ITD1', 'ITD2'):
        area_map[a] = ('skip', a)   # Bolzano/Trento as NUTS2: duplicates of ITD10/ITD20 provinces
    else:
        area_map[a] = ('non_mappato', a)
nm_missing = [a for a, v in area_map.items() if v[0] == 'non_mappato']
assert not nm_missing, nm_missing
prov_mapped = {v[1] for v in area_map.values() if v[0] == 'provincia'}
reg_mapped = {v[1] for v in area_map.values() if v[0] == 'regione'}
print('province mappate', len(prov_mapped), 'regioni mappate', len(reg_mapped))
assert prov_mapped == set(prov_names.index), set(prov_names.index) ^ prov_mapped
assert reg_mapped == set(reg_names.index)

# --- capacity (bulk, comune level) ---------------------------------------------------------
cap = pd.read_csv(os.path.join(DL, 'istat', 'bulk', 'capacita_comunale_2019_2025.csv'), header=None, dtype=str)
CAPCOLS = {'HOTELLIKE': 33, 'CAMP_VILL': 37, 'DWELLINGS': 39, 'FARMHOUSES': 41, 'HOSTELS': 43,
           'HOMES': 45, 'MNTREF': 47, 'OTHERACCNEC': 49, 'BNB': 51, 'OTHER': 53, 'ALL': 55}
cap['anno'] = cap[0].astype(int)
n_tot = int((~cap[7].str.fullmatch(r'\d{6}', na=False)).sum())
print('righe capacità di totale (TOTALE provincia/regione/Italia) escluse:', n_tot)
cap = cap[cap[7].str.fullmatch(r'\d{6}', na=False)].copy()   # keep comune rows only
cap['cod_comune'] = cap[7]
cap['prov'] = cap['cod_comune'].str[:3]
for t, c in CAPCOLS.items():
    cap[t] = pd.to_numeric(cap[c], errors='coerce')
cap['est_OTHER'] = pd.to_numeric(cap[52], errors='coerce')
bad = cap[~cap.prov.isin(prov_names.index)]
print('righe capacità con provincia non valida:', len(bad))
cap['reg'] = cap.prov.map(prov_names.cod_regione)
cap_prov = cap.groupby(['anno', 'prov'])[list(CAPCOLS)].sum()
cap_reg = cap.groupby(['anno', 'reg'])[list(CAPCOLS)].sum()
cap_it = cap.groupby('anno')[list(CAPCOLS)].sum()

# check against SDMX DF1 values downloaded for IT, ITC1 (Piemonte), IT108 (Monza e Brianza)
chk = []
for f in ['test_cap_IT.csv', 'test_cap_one.csv']:
    d = pd.read_csv(os.path.join(DL, 'istat', f), dtype={'TIME_PERIOD': int})
    d = d[(d.DATA_TYPE == 'BEDS') & d.TYPE_ACCOMMODATION.isin(['OTHER', 'ALL', 'DWELLINGS', 'BNB', 'HOTELLIKE'])
          & (d.SIZE_BY_NUMBER_ROOMS == 'TOT')]
    for _, r in d.iterrows():
        lvl, code = area_map.get(r.REF_AREA, ('', ''))
        if r.REF_AREA == 'IT':
            mine = cap_it.loc[r.TIME_PERIOD, r.TYPE_ACCOMMODATION]
        elif lvl == 'regione':
            mine = cap_reg.loc[(r.TIME_PERIOD, code), r.TYPE_ACCOMMODATION]
        elif lvl == 'provincia':
            mine = cap_prov.loc[(r.TIME_PERIOD, code), r.TYPE_ACCOMMODATION]
        else:
            continue
        chk.append({'REF_AREA': r.REF_AREA, 'tipo': r.TYPE_ACCOMMODATION, 'anno': r.TIME_PERIOD,
                    'sdmx_DF1': r.OBS_VALUE, 'somma_bulk': mine, 'uguale': int(mine) == int(r.OBS_VALUE)})
chk = pd.DataFrame(chk)
chk.to_csv(os.path.join(OUT, 'istat_verifica_capacita.csv'), index=False)
print('verifica capacità bulk vs SDMX: %d/%d uguali' % (chk.uguale.sum(), len(chk)))
print(chk[~chk.uguale].to_string())

# --- utilisation for regions / provinces / Italy --------------------------------------------
n = nights[(nights.DATA_TYPE == 'NI') & (nights.COUNTRY_RES_GUESTS == 'WORLD')].copy()
rows = []
for _, r in n.iterrows():
    lvl, code = area_map[r.REF_AREA]
    if lvl == 'skip':
        continue
    t, y = r.TYPE_ACCOMMODATION, int(r.TIME_PERIOD)
    if t not in CAPCOLS:
        continue
    if lvl == 'italia':
        beds = cap_it.loc[y, t]
    elif lvl == 'regione':
        beds = cap_reg.loc[(y, code), t] if (y, code) in cap_reg.index else np.nan
    else:
        beds = cap_prov.loc[(y, code), t] if (y, code) in cap_prov.index else np.nan
    ok = pd.notna(r.OBS_VALUE) and pd.isna(r.OBS_STATUS) and beds > 0
    rate = r.OBS_VALUE / (beds * DAYS[y]) * 100 if ok else np.nan
    rows.append({'livello': lvl, 'codice': code, 'ref_area_istat': r.REF_AREA, 'nome': itter[r.REF_AREA],
                 'tipo_esercizio': t, 'anno': y, 'presenze': r.OBS_VALUE, 'obs_status': r.OBS_STATUS,
                 'posti_letto': beds, 'giorni': DAYS[y], 'tasso_lordo_pct': rate})
ut = pd.DataFrame(rows).sort_values(['tipo_esercizio', 'anno', 'livello', 'codice'])
ut.to_csv(os.path.join(OUT, 'istat_utilizzazione_aree.csv'), index=False)
sel = ut[(ut.tipo_esercizio == 'OTHER') & (ut.anno == 2025)]
print(sel.groupby('livello').tasso_lordo_pct.agg(['count', 'min', 'median', 'max']))
print('Italia OTHER 2024/2025:', ut[(ut.livello == 'italia') & (ut.tipo_esercizio == 'OTHER')][['anno', 'presenze', 'posti_letto', 'tasso_lordo_pct']].to_string())

# --- comuni (bulk nights x bulk capacity, same year) ----------------------------------------
pc = pd.read_csv(os.path.join(DL, 'istat', 'bulk', 'presenze_comunali_2019_2025.csv'), header=None, dtype=str)
pc['anno'] = pc[0].astype(int)
pc['cod_comune'] = pc[6].str.strip().str.zfill(6)
pc['flag'] = pc[7]
pc['raw_extra'] = pc[25].str.strip()
pc['presenze_extra'] = pd.to_numeric(pc['raw_extra'], errors='coerce')
rows = []
for y in (2024, 2025):
    a = pc[pc.anno == y][['cod_comune', 'flag', 'raw_extra', 'presenze_extra']]
    b = cap[cap.anno == y][['cod_comune', 'OTHER', 'est_OTHER']]
    m = a.merge(b, on='cod_comune', how='left')
    m['anno'] = y
    m['giorni'] = DAYS[y]
    m['tasso_lordo_pct'] = m.presenze_extra / (m.OTHER * DAYS[y]) * 100
    m['esito'] = 'ok'
    m.loc[m.presenze_extra.isna(), 'esito'] = 'presenze_non_diffuse(' + m.raw_extra.fillna('') + ')'
    m.loc[m.presenze_extra.notna() & (m.presenze_extra <= 0), 'esito'] = 'presenze_zero'
    m.loc[m.esito.eq('ok') & ~(m.OTHER > 0), 'esito'] = 'posti_letto_assenti'
    m.loc[m.esito.eq('ok') & (m.tasso_lordo_pct > 100), 'esito'] = 'tasso_oltre_100_incoerente'
    # ISTAT flags: (d) = value of an earlier year (not the same year) and (e) = estimated data are excluded.
    # (a) break in series / (b) new comune / (c) 2016 earthquake area / (f) 2025 inclusion of non-business
    # rentals concern comparability over time, not the single-year value: kept (flag column retained).
    fl = m.flag.fillna('').str.strip()
    m.loc[m.esito.eq('ok') & fl.isin(['(d)', '(e)']), 'esito'] = 'escluso_flag_' + fl
    m.loc[m.esito.ne('ok'), 'tasso_lordo_pct'] = np.nan
    m['in_elenco_attuale'] = m.cod_comune.isin(com.cod_comune)
    rows.append(m)
cm = pd.concat(rows)
cm = cm.rename(columns={'OTHER': 'posti_letto_extra', 'est_OTHER': 'esercizi_extra'})
cm.to_csv(os.path.join(OUT, 'istat_utilizzazione_comuni.csv'), index=False)
c25 = cm[cm.anno == 2025]
print('comuni 2025 nel file presenze:', len(c25), c25.esito.str.replace(r'\(.*', '', regex=True).value_counts().to_dict())
ok = c25[c25.esito == 'ok']
print('comuni 2025 con tasso:', len(ok), 'non in elenco attuale:', int((~ok.in_elenco_attuale).sum()))
print(ok.tasso_lordo_pct.describe())
print(ok.posti_letto_extra.describe())
for th in (0, 50, 100, 200, 500):
    print('posti letto extra >=', th, ':', int((ok.posti_letto_extra >= th).sum()))
