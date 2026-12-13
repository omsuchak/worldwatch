"use client";

import type { WWEvent } from "@/lib/types";
import { TYPE_META, countryName, flag, localTime, timeAgo } from "@/lib/meta";

export default function EventCard({ event, now, fresh, onLocate }: {
  event: WWEvent;
  now: number;
  fresh?: boolean;
  onLocate?: (e: WWEvent) => void;
}) {
  const meta = TYPE_META[event.type] ?? TYPE_META.nature;
  const boxes = (event.details.boxes as number[][] | undefined) ?? (event.details.box ? [event.details.box] : []);
  return (
    <article
      className={`group overflow-hidden rounded-2xl bg-white/[0.04] ring-1 ring-white/10 transition hover:ring-white/25 ${
        fresh ? "animate-arrive" : ""
      }`}
    >
      <div className="relative aspect-video overflow-hidden bg-black">
        {event.thumb && (
          // eslint-disable-next-line @next/next/no-img-element
          <img src={`/thumbs/${event.thumb}`} alt={event.caption} loading="lazy"
               className="h-full w-full object-cover transition duration-500 group-hover:scale-[1.03]" />
        )}
        {boxes.map((b, i) => (
          <div key={i} className="pointer-events-none absolute rounded-md border-2"
               style={{
                 left: `${b[0] * 100}%`, top: `${b[1] * 100}%`,
                 width: `${(b[2] - b[0]) * 100}%`, height: `${(b[3] - b[1]) * 100}%`,
                 borderColor: i === 0 ? meta.color : `${meta.color}80`,
               }} />
        ))}
        <span className="absolute left-3 top-3 rounded-full bg-black/60 px-2.5 py-1 text-xs font-medium backdrop-blur"
              style={{ color: meta.color }}>
          {meta.icon} {meta.label}
        </span>
        {fresh && (
          <span className="absolute right-3 top-3 rounded-full bg-emerald-500/90 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-black">
            new
          </span>
        )}
      </div>
      <div className="space-y-2 p-4">
        <div className="flex items-baseline justify-between gap-3">
          <h3 className="text-base font-semibold capitalize text-white">{event.label}</h3>
          <time className="shrink-0 text-xs text-white/50" dateTime={event.ts} title={new Date(event.ts).toLocaleString()}>
            {timeAgo(event.ts, now)}
          </time>
        </div>
        <p className="text-sm leading-relaxed text-white/75">{event.caption}</p>
        <div className="flex items-center justify-between gap-2 pt-1 text-xs text-white/50">
          <button onClick={() => onLocate?.(event)} className="truncate text-left hover:text-white"
                  title="Show on map">
            {flag(event.country)} {event.place}, {countryName(event.country)} · {localTime(event.ts, event.lon)}
          </button>
          <a href={event.page_url} target="_blank" rel="noreferrer"
             className="shrink-0 rounded-full px-2 py-0.5 ring-1 ring-white/15 hover:bg-white/10 hover:text-white">
            Watch live ↗
          </a>
        </div>
      </div>
    </article>
  );
}
