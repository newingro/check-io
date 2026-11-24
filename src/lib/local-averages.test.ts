import { test } from "node:test";
import assert from "node:assert/strict";
import {
  areaLabel,
  comuneLabel,
  normalizePlace,
  resolveAverages,
  searchComuni,
  type ComuneEntry,
  type LocalData,
} from "./local-averages.ts";

const INDEX: ComuneEntry[] = [
  ["048017", "Firenze", "048", "FI", "09"],
  ["048014", "Fiesole", "048", "FI", "09"],
  ["047001", "Abetone Cutigliano", "047", "PT", "09"],
  ["047014", "Pistoia", "047", "PT", "09"],
  ["075035", "Lecce", "075", "LE", "16"],
  ["072006", "Bari", "072", "BA", "16"],
];

const DATA: LocalData = {
  generato: "2026-11-24",
  fonti: [
    { id: "istat", nome: "ISTAT", url: "https://esploradati.istat.it", licenza: "CC BY 4.0", periodo: "2024" },
    { id: "iab_fi", nome: "Inside Airbnb Firenze", url: "https://insideairbnb.com", licenza: "CC BY 4.0" },
  ],
  regioni: {
    "09": { nome: "Toscana", occupazione: { valore: 28.4, fonte: "istat", periodo: "2024" }, prezzo_notte: null },
    "16": { nome: "Puglia", occupazione: null, prezzo_notte: null },
  },
  province: {
    "048": { nome: "Firenze", regione: "09", occupazione: { valore: 35.1, fonte: "istat", periodo: "2024" }, prezzo_notte: null },
    "047": { nome: "Pistoia", regione: "09", occupazione: null, prezzo_notte: null },
  },
  comuni: {
    "048017": {
      nome: "Firenze",
      provincia: "048",
      regione: "09",
      occupazione: null,
      prezzo_notte: { valore: 142, fonte: "iab_fi", periodo: "2025-09", annunci: 9000 },
    },
  },
};

test("cerca i comuni ignorando accenti e maiuscole, prima quelli che iniziano col testo", () => {
  assert.deepEqual(
    searchComuni(INDEX, "fi").map((c) => c[1]),
    ["Fiesole", "Firenze"],
  );
  assert.deepEqual(searchComuni(INDEX, "cutig").map((c) => c[1]), ["Abetone Cutigliano"]);
  assert.deepEqual(searchComuni(INDEX, "f"), []);
  assert.equal(normalizePlace("Forlì-Cesena"), "forli cesena");
  assert.equal(comuneLabel(INDEX[0]), "Firenze (FI)");
});

test("ogni dato usa il livello più vicino: comune, poi provincia, poi regione", () => {
  const firenze = resolveAverages(DATA, INDEX[0]);
  assert.equal(firenze.nightlyRate?.valore, 142);
  assert.equal(firenze.nightlyRate?.level, "comune");
  assert.equal(firenze.nightlyRate?.source?.nome, "Inside Airbnb Firenze");
  assert.equal(firenze.occupancy?.valore, 35.1);
  assert.equal(firenze.occupancy?.level, "provincia");
  assert.equal(areaLabel(firenze.occupancy!), "media della provincia di Firenze");

  const pistoia = resolveAverages(DATA, INDEX[3]);
  assert.equal(pistoia.occupancy?.level, "regione");
  assert.equal(areaLabel(pistoia.occupancy!), "media della regione Toscana");
  assert.equal(pistoia.nightlyRate, null); // nessun dato reale: niente valore proposto
});

test("senza dati per la zona non propone nulla", () => {
  const lecce = resolveAverages(DATA, INDEX[4]);
  assert.equal(lecce.occupancy, null);
  assert.equal(lecce.nightlyRate, null);
});
