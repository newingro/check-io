"""Assemble dati_italia.json from the computed tables in calcoli/.

Usage: python3 -I build_json.py <script_dir> <simulatore_dir>"""
import sys, os, json, datetime
from decimal import Decimal, ROUND_HALF_UP
import pandas as pd

sys.path.insert(0, sys.argv[1])
from comuni_lib import load_comuni

BASE = sys.argv[2]
DL = os.path.join(BASE, 'download')
CALC = os.path.join(BASE, 'calcoli')
ANNO_ISTAT = 2024          # last year before the 2025 break in the extra-alberghiero series (see REPORT.md)
MIN_LETTI_COMUNE = 100     # minimum extra-alberghiero bed places for a comune-level ISTAT rate
MIN_ANNUNCI = 30           # minimum qualifying Inside Airbnb listings for any price/occupancy value


def r1(x):
    return float(Decimal(str(x)).quantize(Decimal('0.1'), rounding=ROUND_HALF_UP))


def r0(x):
    return int(Decimal(str(x)).quantize(Decimal('1'), rounding=ROUND_HALF_UP))


com = load_comuni(os.path.join(DL, 'comuni', 'Elenco-comuni-italiani.csv'))
regioni_nomi = com.drop_duplicates('cod_regione').set_index('cod_regione')['regione'].to_dict()
prov = com.drop_duplicates('cod_provincia').set_index('cod_provincia')
com_i = com.set_index('cod_comune')

ut = pd.read_csv(os.path.join(CALC, 'istat_utilizzazione_aree.csv'), dtype={'codice': str})
ut = ut[(ut.tipo_esercizio == 'OTHER') & (ut.anno == ANNO_ISTAT)]
uc = pd.read_csv(os.path.join(CALC, 'istat_utilizzazione_comuni.csv'), dtype={'cod_comune': str})
uc = uc[(uc.anno == ANNO_ISTAT) & (uc.esito == 'ok') & (uc.posti_letto_extra >= MIN_LETTI_COMUNE)
        & uc.cod_comune.isin(com.cod_comune)]
ic = pd.read_csv(os.path.join(CALC, 'iab_comuni.csv'), dtype={'cod_comune': str, 'cod_provincia': str, 'cod_regione': str})
ic = ic[ic.n >= MIN_ANNUNCI]
ia = pd.read_csv(os.path.join(CALC, 'iab_aree.csv'), dtype={'codice': str})
ia = ia[ia.n >= MIN_ANNUNCI]
meta = {m['dataset']: m for m in json.load(open(os.path.join(CALC, 'iab_meta.json')))}

NOMI_IAB = {'bergamo': 'Bergamo (provincia)', 'bologna': 'Bologna', 'florence': 'Firenze', 'milan': 'Milano',
            'naples': 'Napoli', 'puglia': 'Puglia', 'rome': 'Roma', 'sicily': 'Sicilia',
            'trentino': 'Trentino (Provincia autonoma di Trento)', 'venice': 'Venezia'}

SDMX = 'https://esploradati.istat.it/SDMXWS/rest/data/122_54_DF_DCSC_TUR_7/A..NI.N.OTHER.551_553.WORLD.ALL.ALL.ALL.TOT'
fonti = [
    {'id': 'istat_%d' % ANNO_ISTAT,
     'nome': 'ISTAT - Tasso di utilizzazione lorda dei posti letto negli esercizi extra-alberghieri (regioni e province), '
             'calcolato come presenze / (posti letto x %d giorni) x 100' % (366 if ANNO_ISTAT % 4 == 0 else 365),
     'url': SDMX,
     'componenti': {
         'presenze': 'ISTAT SDMX dataflow 122_54_DF_DCSC_TUR_7 (Movimento dei clienti negli esercizi ricettivi per tipo di esercizio - annuali), DATA_TYPE=NI, TYPE_ACCOMMODATION=OTHER, COUNTRY_RES_GUESTS=WORLD',
         'posti_letto': 'ISTAT, Capacità degli esercizi ricettivi per comune (https://esploradati.istat.it/databrowser/DWL/Servizi/DCSC%20Capacity%20of%20tourist%20accommodation%20municipal.zip), totale extra-alberghieri, sommato per provincia/regione; somme identiche a SDMX 122_54_DF_DCSC_TUR_1'},
     'licenza': 'CC BY 4.0 (ISTAT)', 'periodo': str(ANNO_ISTAT)},
    {'id': 'istat_com_%d' % ANNO_ISTAT,
     'nome': 'ISTAT - Tasso di utilizzazione lorda dei posti letto negli esercizi extra-alberghieri per comune, '
             'calcolato come presenze / (posti letto x %d giorni) x 100; solo comuni con almeno %d posti letto extra-alberghieri e presenze diffuse da ISTAT'
             % (366 if ANNO_ISTAT % 4 == 0 else 365, MIN_LETTI_COMUNE),
     'url': 'https://esploradati.istat.it/databrowser/DWL/Servizi/DCSC_Occupancy_in_collective_accommodation.zip',
     'componenti': {
         'presenze': 'ISTAT DCSC_Occupancy_in_collective_accommodation.zip, file 2_dati_comunali.xlsx, foglio annuale, Presenze esercizi extra-alberghieri totale',
         'posti_letto': 'ISTAT DCSC Capacity of tourist accommodation municipal.zip, file Capacità comunale 2002-2025.xlsx, totale extra-alberghieri letti'},
     'licenza': 'CC BY 4.0 (ISTAT)', 'periodo': str(ANNO_ISTAT)},
    {'id': 'istat_elenco_comuni', 'nome': 'ISTAT - Elenco comuni italiani (codici e denominazioni)',
     'url': 'https://www.istat.it/storage/codici-unita-amministrative/Elenco-comuni-italiani.csv',
     'licenza': 'CC BY 4.0 (ISTAT)', 'periodo': 'scaricato %s' % datetime.date.today().isoformat()},
    {'id': 'istat_confini_2026', 'nome': 'ISTAT - Confini delle unità amministrative a fini statistici al 1 gennaio 2026 (generalizzati); usati solo per assegnare ai comuni gli annunci del dataset Inside Airbnb Trentino',
     'url': 'https://www.istat.it/storage/cartografia/confini_amministrativi/generalizzati/2026/Limiti01012026_g.zip',
     'licenza': 'CC BY 4.0 (ISTAT)', 'periodo': '2026-01-01'},
]
for ds, m in sorted(meta.items()):
    fonti.append({'id': 'insideairbnb_' + ds, 'nome': 'Inside Airbnb - %s, listings.csv.gz (snapshot %s)' % (NOMI_IAB[ds], m['data_snapshot']),
                  'url': m['url'], 'licenza': 'CC BY 4.0 (Inside Airbnb)', 'periodo': m['data_snapshot']})
FONTE_ISTAT = fonti[0]['id']
FONTE_ISTAT_COM = fonti[1]['id']


def occ_istat(row, fonte):
    return {'valore': r1(row.tasso_lordo_pct), 'tipo': 'lordo', 'fonte': fonte, 'periodo': str(ANNO_ISTAT)}


def iab_price(row, ds):
    return {'valore': r0(row.prezzo_mediano), 'fonte': 'insideairbnb_' + ds,
            'periodo': meta[ds]['data_snapshot'][:7], 'annunci': int(row.n)}


def iab_occ(row, ds):
    return {'valore': r1(row.occ_mediana_pct), 'tipo': 'stima_insideairbnb', 'fonte': 'insideairbnb_' + ds,
            'periodo': '365 giorni al %s' % meta[ds]['data_snapshot'], 'annunci': int(row.n)}


out = {'generato': datetime.date.today().isoformat(), 'fonti': fonti, 'regioni': {}, 'province': {}, 'comuni': {}}

for code in sorted(regioni_nomi):
    e = {'nome': regioni_nomi[code], 'occupazione': None, 'prezzo_notte': None}
    r = ut[(ut.livello == 'regione') & (ut.codice == code)]
    if len(r) == 1 and pd.notna(r.iloc[0].tasso_lordo_pct):
        e['occupazione'] = occ_istat(r.iloc[0], FONTE_ISTAT)
    a = ia[(ia.livello == 'regione') & (ia.codice == code)]
    if len(a) == 1:
        e['prezzo_notte'] = iab_price(a.iloc[0], a.iloc[0].dataset)
        e['occupazione_stima_insideairbnb'] = iab_occ(a.iloc[0], a.iloc[0].dataset)
    out['regioni'][code] = e

for code in sorted(prov.index):
    p = prov.loc[code]
    e = {'nome': p.provincia, 'regione': p.cod_regione, 'occupazione': None, 'prezzo_notte': None}
    r = ut[(ut.livello == 'provincia') & (ut.codice == code)]
    if len(r) == 1 and pd.notna(r.iloc[0].tasso_lordo_pct):
        e['occupazione'] = occ_istat(r.iloc[0], FONTE_ISTAT)
    a = ia[(ia.livello == 'provincia') & (ia.codice == code)]
    assert len(a) <= 1
    if len(a) == 1:
        e['prezzo_notte'] = iab_price(a.iloc[0], a.iloc[0].dataset)
        e['occupazione_stima_insideairbnb'] = iab_occ(a.iloc[0], a.iloc[0].dataset)
    out['province'][code] = e

codes = sorted(set(uc.cod_comune) | set(ic.cod_comune))
for code in codes:
    c = com_i.loc[code]
    e = {'nome': c.nome, 'provincia': c.cod_provincia, 'regione': c.cod_regione, 'occupazione': None, 'prezzo_notte': None}
    r = uc[uc.cod_comune == code]
    a = ic[ic.cod_comune == code]
    assert len(r) <= 1 and len(a) <= 1, code
    if len(r) == 1:
        e['occupazione'] = occ_istat(r.iloc[0], FONTE_ISTAT_COM)
    if len(a) == 1:
        e['prezzo_notte'] = iab_price(a.iloc[0], a.iloc[0].dataset)
        if e['occupazione'] is None:      # no official comune value: the estimate becomes the prefill value
            e['occupazione'] = iab_occ(a.iloc[0], a.iloc[0].dataset)
        else:                             # official value kept as prefill, estimate given alongside
            e['occupazione_stima_insideairbnb'] = iab_occ(a.iloc[0], a.iloc[0].dataset)
    out['comuni'][code] = e

dst = os.path.join(BASE, 'dati_italia.json')
s = json.dumps(out, ensure_ascii=False, separators=(',', ':'))
open(dst, 'w', encoding='utf-8').write(s)

# coverage
def cnt(d, k, tipo=None):
    return sum(1 for v in d.values() if v.get(k) and (tipo is None or v[k].get('tipo') == tipo))
cov = {'bytes': len(s.encode('utf-8')),
       'regioni': {'totale': len(out['regioni']), 'occupazione_istat': cnt(out['regioni'], 'occupazione', 'lordo'),
                   'prezzo': cnt(out['regioni'], 'prezzo_notte'), 'stima_iab': cnt(out['regioni'], 'occupazione_stima_insideairbnb')},
       'province': {'totale': len(out['province']), 'occupazione_istat': cnt(out['province'], 'occupazione', 'lordo'),
                    'prezzo': cnt(out['province'], 'prezzo_notte'), 'stima_iab': cnt(out['province'], 'occupazione_stima_insideairbnb')},
       'comuni': {'totale': len(out['comuni']), 'occupazione_istat': cnt(out['comuni'], 'occupazione', 'lordo'),
                  'occupazione_solo_stima_iab': cnt(out['comuni'], 'occupazione', 'stima_insideairbnb'),
                  'prezzo': cnt(out['comuni'], 'prezzo_notte'),
                  'stima_iab_totale': cnt(out['comuni'], 'occupazione_stima_insideairbnb') + cnt(out['comuni'], 'occupazione', 'stima_insideairbnb'),
                  'prezzo_e_occupazione_istat': sum(1 for v in out['comuni'].values() if v['prezzo_notte'] and v['occupazione'] and v['occupazione']['tipo'] == 'lordo')}}
json.dump(cov, open(os.path.join(CALC, 'copertura.json'), 'w'), indent=1)
print(json.dumps(cov, indent=1))
