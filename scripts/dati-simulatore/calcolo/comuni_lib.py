"""Helpers to load the ISTAT 'Elenco comuni italiani' and normalise names."""
import re, unicodedata
import pandas as pd

def norm(s):
    s = unicodedata.normalize('NFKD', str(s))
    s = ''.join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower().replace('’', "'").replace('`', "'")
    s = re.sub(r"[^a-z0-9]+", ' ', s)
    return re.sub(r'\s+', ' ', s).strip()

def norm_drop_nonascii(s):
    """Key used to detect names whose accented letters were dropped (e.g. 'Nardò' -> 'Nard')."""
    s = unicodedata.normalize('NFC', str(s))
    s = ''.join(ch for ch in s if ord(ch) < 128)
    return norm(s)

def load_comuni(path):
    df = pd.read_csv(path, sep=';', encoding='latin1', dtype=str)
    df.columns = [re.sub(r'\s+', ' ', c.replace('\n', ' ')).strip() for c in df.columns]
    out = pd.DataFrame({
        'cod_comune': df['Codice Comune formato alfanumerico'],
        'cod_regione': df['Codice Regione'],
        'cod_provincia': df['Codice Provincia (Storico)(1)'],
        'cod_uts': df["Codice dell'Unità territoriale sovracomunale (valida a fini statistici)"],
        'nome': df['Denominazione in italiano'],
        'nome_full': df['Denominazione (Italiana e straniera)'],
        'nome_altra': df['Denominazione altra lingua'],
        'regione': df['Denominazione Regione'],
        'provincia': df["Denominazione dell'Unità territoriale sovracomunale (valida a fini statistici)"],
        'sigla': df['Sigla automobilistica'],
        'nuts3_2021': df['Codice NUTS3 2021'],
        'nuts3_2024': df['Codice NUTS3 2024'],
        'nuts2_2021': df['Codice NUTS2 2021 (3)'],
        'nuts2_2024': df['Codice NUTS2 2024 (3)'],
    })
    return out
