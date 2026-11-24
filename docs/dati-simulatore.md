# Dati reali del simulatore di redditività

Il simulatore («Quanto potrebbe rendere il tuo immobile?») chiede il comune e propone **solo dati
pubblici reali**, con fonte e periodo accanto a ogni valore. Nessun numero è stimato o inventato:
dove manca un dato, il simulatore lo dice e il visitatore inserisce il suo.

File usati dal sito (caricati solo quando si tocca il campo del comune):
- `public/dati/comuni-italia.json` — elenco ufficiale ISTAT dei comuni: `[codice, nome, codice provincia, sigla, codice regione]`.
- `public/dati/rendimento-italia.json` — medie per regione, provincia e comune.

Per ogni dato si usa il livello più vicino disponibile: comune → provincia → regione.

## Cosa mostra il simulatore

| Dato | Uso nel simulatore | Fonte | Periodo |
|---|---|---|---|
| Prezzo medio richiesto per notte | **precompila** la tariffa | Inside Airbnb (CC BY 4.0): mediana del prezzo degli annunci «Entire home/apt» con almeno una recensione negli ultimi 12 mesi; pubblicato solo con almeno 30 annunci | rilevazioni di settembre 2026 |
| Indice ISTAT di utilizzo dei posti letto (extra-alberghiero) | **solo informazione**, non precompila l'occupazione | ISTAT (CC BY 4.0): presenze ÷ (posti letto × 366) × 100, esercizi extra-alberghieri | 2024 |

### Perché l'occupazione non viene precompilata
L'indice ISTAT conta **tutti i letti per tutti i giorni dell'anno**, chiusure stagionali e campeggi
compresi: per un appartamento in affitto breve è molto più basso dell'occupazione reale (es.
Firenze 24,7%). ISTAT non pubblica un tasso netto per gli extra-alberghieri. Anche la stima di
Inside Airbnb è un modello prudente (recensioni → prenotazioni, massimo 70%). Usarli come
«occupazione» darebbe ricavi molto più bassi del vero: per questo il simulatore li mostra solo come
confronto, con la spiegazione.

### Perché ISTAT 2024 e non 2025
Dal 2025 ISTAT conta anche gli affitti privati non imprenditoriali: in varie regioni sono entrati i
posti letto ma non le relative presenze (es. Liguria, alloggi in affitto: 34,2% nel 2024, 3,2% nel
2025). Il 2024 è l'ultimo anno con definizioni coerenti.

## Copertura (24/11/2026)
- Indice ISTAT: tutte le 20 regioni, tutte le 107 province, 1.751 comuni (comuni con almeno 100 posti letto extra-alberghieri e dati diffusi da ISTAT).
- Prezzo: 245 comuni, 17 province (Bergamo, Trento, Puglia, Sicilia), 2 regioni (Puglia, Sicilia). Inside Airbnb copre solo 10 aree italiane: Bergamo, Bologna, Firenze, Milano, Napoli, Puglia, Roma, Sicilia, Trentino, Venezia. Altrove il prezzo non viene proposto.

## Fonti
- ISTAT, presenze annuali per tipo di esercizio: SDMX `122_54_DF_DCSC_TUR_7` (esploradati.istat.it).
- ISTAT, presenze per comune: `DCSC_Occupancy_in_collective_accommodation.zip` (file «2_dati_comunali.xlsx»).
- ISTAT, capacità per comune: `DCSC Capacity of tourist accommodation municipal.zip`; somme verificate con SDMX `122_54_DF_DCSC_TUR_1` (33 controlli su 33).
- ISTAT, elenco comuni: https://www.istat.it/storage/codici-unita-amministrative/Elenco-comuni-italiani.csv
- Inside Airbnb: https://insideairbnb.com/get-the-data/ — `listings.csv.gz` più recente di ogni area italiana.

Licenze: ISTAT CC BY 4.0, Inside Airbnb CC BY 4.0 (citazione della fonte nel simulatore).

## Aggiornamento (una volta l'anno)
1. Scaricare i file delle fonti qui sopra in una cartella di lavoro (`download/`), con lo stesso ordine di cartelle usato dagli script.
2. Calcolare le medie con gli script in `scripts/dati-simulatore/calcolo/` (Python con pandas e numpy), nell'ordine:
   `xlsx_to_csv.py`, `istat_process.py`, `iab_process.py`, `build_json.py`, `verifica.py`
   (`python3 -I <script> <cartella script> <cartella di lavoro>`). L'anno ISTAT si cambia in `build_json.py` (`ANNO_ISTAT`).
3. Generare i file del sito:
   `python3 -I scripts/dati-simulatore/genera_file_sito.py <dati_italia.json> <Elenco-comuni-italiani.csv> public/dati`
4. Ricontrollare a campione un valore (es. il prezzo mediano di Firenze dal file `listings.csv.gz`) e aggiornare questa pagina.
