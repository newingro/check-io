"use client";

import { useId, useState, type KeyboardEvent } from "react";
import { MapPin } from "lucide-react";
import {
  comuneLabel,
  resolveAverages,
  searchComuni,
  type ComuneEntry,
  type LocalAverages,
  type LocalData,
} from "@/lib/local-averages";
import { cn } from "@/lib/cn";

interface Loaded {
  index: ComuneEntry[];
  data: LocalData;
}

let cache: Promise<Loaded> | null = null;

async function getJson<T>(url: string): Promise<T> {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`${url}: ${response.status}`);
  return (await response.json()) as T;
}

/** I dati si scaricano solo quando serve (al primo tocco del campo), una volta sola. */
function loadData(): Promise<Loaded> {
  cache ??= Promise.all([
    getJson<ComuneEntry[]>("/dati/comuni-italia.json"),
    getJson<LocalData>("/dati/rendimento-italia.json"),
  ])
    .then(([index, data]) => ({ index, data }))
    .catch((error: unknown) => {
      cache = null;
      throw error;
    });
  return cache;
}

export function LocationPicker({ onSelect }: { onSelect: (result: LocalAverages) => void }) {
  const uid = useId();
  const inputId = `${uid}-comune`;
  const listId = `${uid}-lista`;
  const hintId = `${uid}-hint`;
  const [query, setQuery] = useState("");
  const [loaded, setLoaded] = useState<Loaded | null>(null);
  const [status, setStatus] = useState<"idle" | "loading" | "error">("idle");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);

  const results = loaded && open ? searchComuni(loaded.index, query) : [];
  const expanded = results.length > 0;

  const ensureLoaded = () => {
    if (loaded || status === "loading") return;
    setStatus("loading");
    loadData()
      .then((value) => {
        setLoaded(value);
        setStatus("idle");
      })
      .catch(() => setStatus("error"));
  };

  const choose = (entry: ComuneEntry) => {
    if (!loaded) return;
    setQuery(comuneLabel(entry));
    setOpen(false);
    onSelect(resolveAverages(loaded.data, entry));
  };

  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (!expanded) return;
    if (event.key === "ArrowDown") {
      event.preventDefault();
      setActive((i) => (i + 1) % results.length);
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActive((i) => (i - 1 + results.length) % results.length);
    } else if (event.key === "Enter") {
      event.preventDefault();
      choose(results[Math.min(active, results.length - 1)]);
    } else if (event.key === "Escape") {
      setOpen(false);
    }
  };

  return (
    <div className="relative">
      <label htmlFor={inputId} className="block font-display text-[0.9375rem] font-semibold text-white">
        Dove si trova l&apos;immobile?
      </label>
      <p id={hintId} className="mt-1 text-sm text-white/55">
        Scrivi il comune (solo Italia): dove ci sono dati pubblici affidabili ti proponiamo il prezzo medio della zona.
      </p>
      <div className="relative mt-4">
        <MapPin aria-hidden="true" className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-white/50" strokeWidth={1.75} />
        <input
          id={inputId}
          type="text"
          role="combobox"
          aria-expanded={expanded}
          aria-controls={listId}
          aria-autocomplete="list"
          aria-describedby={hintId}
          aria-activedescendant={expanded ? `${listId}-${Math.min(active, results.length - 1)}` : undefined}
          autoComplete="off"
          placeholder="Es. Firenze"
          value={query}
          onFocus={ensureLoaded}
          onChange={(event) => {
            ensureLoaded();
            setQuery(event.target.value);
            setActive(0);
            setOpen(true);
          }}
          onBlur={() => setOpen(false)}
          onKeyDown={onKeyDown}
          className="h-12 w-full rounded-[3px] border border-white/15 bg-navy-950 pr-3 pl-9 text-white transition-colors placeholder:text-white/35 hover:border-white/30 focus:border-turq-400 focus:outline-none"
        />
        <ul
          id={listId}
          role="listbox"
          aria-label="Comuni"
          className={cn(
            "absolute top-full right-0 left-0 z-20 mt-1 max-h-72 overflow-y-auto rounded-[3px] border border-white/15 bg-navy-900 py-1 shadow-xl",
            !expanded && "hidden",
          )}
        >
          {results.map((entry, i) => (
            <li
              key={entry[0]}
              id={`${listId}-${i}`}
              role="option"
              aria-selected={i === active}
              onMouseDown={(event) => {
                event.preventDefault();
                choose(entry);
              }}
              onMouseEnter={() => setActive(i)}
              className={cn("cursor-pointer px-3 py-2.5 text-sm text-white/85", i === active && "bg-white/10 text-white")}
            >
              {comuneLabel(entry)}
            </li>
          ))}
        </ul>
      </div>
      {status === "loading" ? (
        <p className="mt-2 text-sm text-white/55" role="status">
          Carico i comuni…
        </p>
      ) : null}
      {status === "error" ? (
        <p className="mt-2 text-sm text-[#fda29b]" role="status">
          Dati della zona non disponibili in questo momento: inserisci i tuoi valori qui sotto.
        </p>
      ) : null}
      {loaded && open && query.trim().length >= 2 && results.length === 0 ? (
        <p className="mt-2 text-sm text-white/55" role="status">
          Nessun comune trovato: controlla come l&apos;hai scritto.
        </p>
      ) : null}
    </div>
  );
}
