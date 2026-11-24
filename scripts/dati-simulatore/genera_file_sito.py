"""Genera i due file del simulatore (public/dati/) dai dati reali già calcolati.

Uso (una volta l'anno, quando escono i nuovi dati):
    python3 -I genera_file_sito.py <dati_italia.json> <Elenco-comuni-italiani.csv> <cartella public/dati>

- dati_italia.json: medie calcolate da ISTAT e Inside Airbnb (vedi docs/dati-simulatore.md).
- Elenco-comuni-italiani.csv: elenco ufficiale ISTAT dei comuni (codici, nomi, sigle).
Nel sito vanno solo: prezzo medio per notte (Inside Airbnb) e indice ISTAT di utilizzo dei posti letto.
"""

import csv
import io
import json
import sys
from pathlib import Path

MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre",
        "ottobre", "novembre", "dicembre"]


def periodo(value: str) -> str:
    """«2026-09» → «settembre 2026»; gli anni restano come sono."""
    if len(value) == 7 and value[4] == "-":
        return f"{MESI[int(value[5:7]) - 1]} {value[:4]}"
    return value


def valore(entry: dict | None, field: str) -> dict | None:
    item = (entry or {}).get(field)
    if not item:
        return None
    if field == "occupazione" and item.get("tipo") != "lordo":
        return None  # nel sito solo l'indicatore ufficiale ISTAT, mai mescolato con le stime
    out = {"valore": item["valore"], "fonte": item["fonte"], "periodo": periodo(str(item["periodo"]))}
    if item.get("tipo"):
        out["tipo"] = item["tipo"]
    if item.get("annunci"):
        out["annunci"] = item["annunci"]
    return out


def area(entry: dict, extra: dict) -> dict:
    return {"nome": entry["nome"], **extra, "occupazione": valore(entry, "occupazione"),
            "prezzo_notte": valore(entry, "prezzo_notte")}


def main(source: Path, elenco: Path, out_dir: Path) -> None:
    data = json.loads(source.read_text(encoding="utf-8"))
    fonti = []
    for f in data["fonti"]:
        nome = "ISTAT" if f["id"].startswith("istat") else "Inside Airbnb" if f["id"].startswith("insideairbnb") else f["nome"]
        fonti.append({"id": f["id"], "nome": nome, "url": f["url"], "licenza": f["licenza"], "periodo": f.get("periodo", "")})
    regioni = {k: area(v, {}) for k, v in data["regioni"].items()}
    province = {k: area(v, {"regione": v["regione"]}) for k, v in data["province"].items()}
    comuni = {}
    for k, v in data["comuni"].items():
        item = area(v, {"provincia": v["provincia"], "regione": v["regione"]})
        if item["occupazione"] or item["prezzo_notte"]:
            comuni[k] = item
    out = {"generato": data["generato"], "fonti": fonti, "regioni": regioni, "province": province, "comuni": comuni}

    text = elenco.read_bytes().decode("cp1252")
    rows = list(csv.reader(io.StringIO(text), delimiter=";"))
    header = [h.replace("\n", " ") for h in rows[0]]
    col = {name: i for i, name in enumerate(header)}

    def find(prefix: str) -> int:
        return next(i for name, i in col.items() if name.startswith(prefix))

    i_reg, i_prov, i_code = find("Codice Regione"), find("Codice Provincia (Storico)"), find("Codice Comune formato alfanumerico")
    i_name, i_sigla = find("Denominazione in italiano"), find("Sigla automobilistica")
    index = sorted(
        ([r[i_code].strip(), r[i_name].strip(), r[i_prov].strip().zfill(3), r[i_sigla].strip(), r[i_reg].strip().zfill(2)]
         for r in rows[1:] if len(r) > i_sigla and r[i_code].strip()),
        key=lambda e: e[1],
    )
    missing = [k for k in comuni if k not in {e[0] for e in index}]
    if missing:
        raise SystemExit(f"Comuni con dati ma non nell'elenco ISTAT: {missing[:10]}")

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "rendimento-italia.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (out_dir / "comuni-italia.json").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    prezzi = sum(1 for v in comuni.values() if v["prezzo_notte"])
    print(f"comuni nell'elenco {len(index)} · comuni con dati {len(comuni)} (con prezzo {prezzi})")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
