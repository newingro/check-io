/**
 * Medie reali per zona (solo Italia) per precompilare il simulatore.
 *
 * Ogni valore arriva da una fonte pubblica dichiarata (ISTAT, Inside Airbnb…), con periodo di
 * riferimento. Per ogni dato si usa il livello più vicino disponibile: comune → provincia → regione.
 * Se un dato non c'è per nessun livello non si propone nulla: il visitatore inserisce il suo valore.
 */

export type AreaLevel = "comune" | "provincia" | "regione";

export interface SourcedValue {
  valore: number;
  fonte: string;
  periodo: string;
  tipo?: string;
  annunci?: number;
}

export interface AreaValues {
  nome: string;
  occupazione: SourcedValue | null;
  prezzo_notte: SourcedValue | null;
}

export interface Source {
  id: string;
  nome: string;
  url: string;
  licenza: string;
  periodo?: string;
}

export interface LocalData {
  generato: string;
  fonti: Source[];
  regioni: Record<string, AreaValues>;
  province: Record<string, AreaValues & { regione: string }>;
  comuni: Record<string, AreaValues & { provincia: string; regione: string }>;
}

/** Elenco dei comuni: [codice ISTAT, nome, codice provincia, sigla provincia, codice regione]. */
export type ComuneEntry = [string, string, string, string, string];

export interface LocalAverage extends SourcedValue {
  level: AreaLevel;
  area: string;
  source: Source | null;
}

export interface LocalAverages {
  comune: ComuneEntry;
  nightlyRate: LocalAverage | null;
  occupancy: LocalAverage | null;
}

export function normalizePlace(text: string): string {
  return text
    .normalize("NFKD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

/** Comuni che iniziano (o contengono) il testo cercato: prima chi inizia, poi alfabetico. */
export function searchComuni(index: ComuneEntry[], query: string, limit = 8): ComuneEntry[] {
  const q = normalizePlace(query);
  if (q.length < 2) return [];
  const starts: ComuneEntry[] = [];
  const contains: ComuneEntry[] = [];
  for (const entry of index) {
    const name = normalizePlace(entry[1]);
    if (name.startsWith(q)) starts.push(entry);
    else if (name.includes(` ${q}`) || (q.length >= 4 && name.includes(q))) contains.push(entry);
  }
  const byName = (a: ComuneEntry, b: ComuneEntry) => a[1].localeCompare(b[1], "it");
  return [...starts.sort(byName), ...contains.sort(byName)].slice(0, limit);
}

export function comuneLabel(entry: ComuneEntry): string {
  return `${entry[1]} (${entry[3]})`;
}

function pick(
  data: LocalData,
  comune: ComuneEntry,
  field: "occupazione" | "prezzo_notte",
): LocalAverage | null {
  const [code, name, provinceCode, , regionCode] = comune;
  const levels: [AreaLevel, AreaValues | undefined, string][] = [
    ["comune", data.comuni[code], name],
    ["provincia", data.province[provinceCode], data.province[provinceCode]?.nome ?? ""],
    ["regione", data.regioni[regionCode], data.regioni[regionCode]?.nome ?? ""],
  ];
  for (const [level, values, area] of levels) {
    const value = values?.[field];
    if (value && Number.isFinite(value.valore)) {
      return { ...value, level, area, source: data.fonti.find((s) => s.id === value.fonte) ?? null };
    }
  }
  return null;
}

export function resolveAverages(data: LocalData, comune: ComuneEntry): LocalAverages {
  return {
    comune,
    nightlyRate: pick(data, comune, "prezzo_notte"),
    occupancy: pick(data, comune, "occupazione"),
  };
}

const LEVEL_LABEL: Record<AreaLevel, string> = { comune: "comune di", provincia: "provincia di", regione: "regione" };

/** «media del comune di Firenze», «media della provincia di Pistoia», «media della regione Toscana». */
export function areaLabel(value: LocalAverage): string {
  const article = value.level === "comune" ? "del" : "della";
  return `media ${article} ${LEVEL_LABEL[value.level]} ${value.area}`;
}
