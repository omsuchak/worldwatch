"use client";

import dynamic from "next/dynamic";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import EventCard from "@/components/EventCard";
import type { Cam, EventType, Facets, WWEvent } from "@/lib/types";
import { TYPE_META, countryName, flag } from "@/lib/meta";

const WorldMap = dynamic(() => import("@/components/WorldMap"), {
  ssr: false,
  loading: () => <div className="h-full w-full animate-pulse rounded-2xl bg-white/5" />,
});

const POLL_MS = 10_000;

function buildQuery(params: Record<string, string | number | undefined>) {
  const sp = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== "") sp.set(k, String(v));
  return sp.toString();
}

export default function Home() {
  const [events, setEvents] = useState<WWEvent[]>([]);
  const [cams, setCams] = useState<Cam[]>([]);
  const [facets, setFacets] = useState<Facets | null>(null);
  const [types, setTypes] = useState<EventType[]>([]);
  const [q, setQ] = useState("");
  const [debouncedQ, setDebouncedQ] = useState("");
  const [country, setCountry] = useState("");
  const [camFilter, setCamFilter] = useState<Cam | null>(null);
  const [freshIds, setFreshIds] = useState<Set<number>>(new Set());
  const [target, setTarget] = useState<[number, number] | null>(null);
  const [now, setNow] = useState(() => Date.now());
  const [online, setOnline] = useState(true);
  const [loading, setLoading] = useState(true);
  const [hasMore, setHasMore] = useState(true);
  const lastId = useRef(0);

  const filters = useMemo(
    () => ({ type: types.join(","), q: debouncedQ, country, cam: camFilter?.id }),
    [types, debouncedQ, country, camFilter],
  );

  useEffect(() => {
    const t = setTimeout(() => setDebouncedQ(q.trim()), 300);
    return () => clearTimeout(t);
  }, [q]);

  useEffect(() => {
    const t = setInterval(() => setNow(Date.now()), 30_000);
    return () => clearInterval(t);
  }, []);

  const refreshMeta = useCallback(async () => {
    try {
      const [f, c] = await Promise.all([
        fetch("/api/facets").then((r) => r.json()),
        fetch("/api/cams").then((r) => r.json()),
      ]);
      setFacets(f);
      setCams(c.cams);
      setOnline(true);
    } catch {
      setOnline(false);
    }
  }, []);

  // Initial load whenever filters change.
  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    fetch(`/api/events?${buildQuery({ ...filters, limit: 30 })}`)
      .then((r) => r.json())
      .then((d) => {
        if (cancelled) return;
        setEvents(d.events);
        setHasMore(d.events.length === 30);
        lastId.current = d.events[0]?.id ?? lastId.current;
        setOnline(true);
      })
      .catch(() => !cancelled && setOnline(false))
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [filters]);

  // Live updates: poll for anything newer than the newest card we have.
  useEffect(() => {
    refreshMeta();
    const t = setInterval(async () => {
      try {
        const d = await fetch(`/api/events?${buildQuery({ ...filters, after_id: lastId.current, limit: 50 })}`)
          .then((r) => r.json());
        setOnline(true);
        if (d.events.length) {
          lastId.current = d.events[0].id;
          setEvents((prev) => [...d.events, ...prev.filter((p) => !d.events.some((n: WWEvent) => n.id === p.id))]);
          setFreshIds((prev) => new Set([...prev, ...d.events.map((e: WWEvent) => e.id)]));
          refreshMeta();
        }
      } catch {
        setOnline(false);
      }
    }, POLL_MS);
    return () => clearInterval(t);
  }, [filters, refreshMeta]);

  const loadMore = async () => {
    const oldest = events[events.length - 1];
    if (!oldest) return;
    const d = await fetch(`/api/events?${buildQuery({ ...filters, before_id: oldest.id, limit: 30 })}`).then((r) => r.json());
    setEvents((prev) => [...prev, ...d.events]);
    setHasMore(d.events.length === 30);
  };

  const toggleType = (t: EventType) =>
    setTypes((prev) => (prev.includes(t) ? prev.filter((x) => x !== t) : [...prev, t]));

  const onlineCams = cams.filter((c) => c.online).length;
  const countries = Object.entries(facets?.countries ?? {});
  const eventTypes = (facets?.event_types ?? (Object.keys(TYPE_META) as EventType[]));
  const anyFilter = types.length || debouncedQ || country || camFilter;

  return (
    <main className="mx-auto flex min-h-screen max-w-[1600px] flex-col gap-6 px-4 py-6 lg:px-8">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="flex items-center gap-3 text-3xl font-bold tracking-tight text-white">
            <span className="text-4xl">🌍</span> Worldwatch
          </h1>
          <p className="mt-1 text-sm text-white/60">
            AI watching public webcams for interesting, non-identifying moments around the world.
          </p>
        </div>
        <div className="flex items-center gap-4 text-xs text-white/60">
          <span className="flex items-center gap-2">
            <span className={`relative flex h-2.5 w-2.5`}>
              {online && <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-75" />}
              <span className={`relative inline-flex h-2.5 w-2.5 rounded-full ${online ? "bg-emerald-400" : "bg-red-500"}`} />
            </span>
            {online ? "Live" : "Watcher offline"}
          </span>
          <span>{onlineCams}/{cams.length} cameras online</span>
          <span>{facets?.total ?? 0} moments spotted</span>
        </div>
      </header>

      <section className="flex flex-wrap items-center gap-2">
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Search: fox, eagle, sunset, Alaska…"
          className="w-full rounded-full bg-white/5 px-4 py-2 text-sm text-white placeholder-white/40 outline-none ring-1 ring-white/10 focus:ring-white/30 sm:w-72"
        />
        {eventTypes.map((t) => {
          const m = TYPE_META[t];
          const active = types.includes(t);
          return (
            <button key={t} onClick={() => toggleType(t)}
                    className={`rounded-full px-3 py-1.5 text-sm ring-1 transition ${
                      active ? "bg-white text-black ring-white" : "bg-white/5 text-white/80 ring-white/10 hover:ring-white/30"
                    }`}>
              {m.icon} {m.label}
              <span className={`ml-1.5 text-xs ${active ? "text-black/60" : "text-white/40"}`}>{facets?.types[t] ?? 0}</span>
            </button>
          );
        })}
        <select value={country} onChange={(e) => setCountry(e.target.value)}
                className="rounded-full bg-white/5 px-3 py-1.5 text-sm text-white/80 outline-none ring-1 ring-white/10">
          <option value="">🌐 All countries</option>
          {countries.map(([c, n]) => (
            <option key={c} value={c}>{flag(c)} {countryName(c)} ({n})</option>
          ))}
        </select>
        {camFilter && (
          <button onClick={() => setCamFilter(null)}
                  className="rounded-full bg-white/10 px-3 py-1.5 text-sm text-white ring-1 ring-white/20">
            📷 {camFilter.name} ✕
          </button>
        )}
        {anyFilter ? (
          <button onClick={() => { setTypes([]); setQ(""); setCountry(""); setCamFilter(null); }}
                  className="text-sm text-white/50 underline hover:text-white">
            Clear
          </button>
        ) : null}
      </section>

      <div className="grid flex-1 gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,0.9fr)]">
        <section className="order-2 lg:order-1">
          {loading && !events.length ? (
            <div className="grid gap-4 sm:grid-cols-2">
              {Array.from({ length: 4 }).map((_, i) => (
                <div key={i} className="aspect-[4/3] animate-pulse rounded-2xl bg-white/5" />
              ))}
            </div>
          ) : events.length === 0 ? (
            <div className="rounded-2xl p-10 text-center text-white/50 ring-1 ring-white/10">
              {anyFilter ? "No moments match these filters yet." : "Watching the world… the first moments will appear here within a few minutes."}
            </div>
          ) : (
            <>
              <div className="grid gap-4 sm:grid-cols-2">
                {events.map((e) => (
                  <EventCard key={e.id} event={e} now={now} fresh={freshIds.has(e.id)}
                             onLocate={(ev) => setTarget([ev.lat, ev.lon])} />
                ))}
              </div>
              {hasMore && (
                <div className="mt-6 text-center">
                  <button onClick={loadMore}
                          className="rounded-full bg-white/5 px-5 py-2 text-sm text-white/80 ring-1 ring-white/10 hover:ring-white/30">
                    Load older moments
                  </button>
                </div>
              )}
            </>
          )}
        </section>
        <aside className="order-1 lg:order-2">
          <div className="h-[340px] lg:sticky lg:top-6 lg:h-[calc(100vh-3rem)]">
            <WorldMap events={events} cams={cams} target={target} now={now}
                      onCam={(c) => { setCamFilter(c); setTarget([c.lat, c.lon]); }} />
          </div>
        </aside>
      </div>

      <footer className="pb-2 text-center text-xs text-white/40">
        Frames come from public webcams (YouTube live streams, foto-webcam.eu, NPS, USGS). People and vehicles are
        blurred and never become events. Detection runs locally with YOLO and CLIP.
      </footer>
    </main>
  );
}
