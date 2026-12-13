import type { EventType } from "./types";

export const TYPE_META: Record<EventType, { label: string; icon: string; color: string; ring: string }> = {
  wildlife: { label: "Wildlife", icon: "🦊", color: "#f97316", ring: "ring-orange-400/60" },
  birds: { label: "Birds", icon: "🐦", color: "#38bdf8", ring: "ring-sky-400/60" },
  animals: { label: "Animals", icon: "🐾", color: "#a3a3a3", ring: "ring-neutral-400/60" },
  transport: { label: "Trains", icon: "🚆", color: "#a78bfa", ring: "ring-violet-400/60" },
  weather: { label: "Weather", icon: "🌦️", color: "#22d3ee", ring: "ring-cyan-400/60" },
  sky: { label: "Sky", icon: "🌅", color: "#f472b6", ring: "ring-pink-400/60" },
  nature: { label: "Nature", icon: "🌋", color: "#ef4444", ring: "ring-red-400/60" },
};

export function flag(country: string): string {
  if (!country || country.length !== 2) return "🌐";
  return String.fromCodePoint(...[...country.toUpperCase()].map((c) => 0x1f1e6 + c.charCodeAt(0) - 65));
}

const regionNames = typeof Intl !== "undefined" && "DisplayNames" in Intl
  ? new Intl.DisplayNames(["en"], { type: "region" })
  : null;

export function countryName(code: string): string {
  try {
    return regionNames?.of(code.toUpperCase()) ?? code;
  } catch {
    return code;
  }
}

export function timeAgo(iso: string, now: number): string {
  const s = Math.max(0, Math.round((now - new Date(iso).getTime()) / 1000));
  if (s < 45) return "just now";
  const m = Math.round(s / 60);
  if (m < 60) return `${m} min ago`;
  const h = Math.round(m / 60);
  if (h < 24) return `${h} h ago`;
  return `${Math.round(h / 24)} d ago`;
}

export function localTime(iso: string, lon: number): string {
  const d = new Date(new Date(iso).getTime() + (lon / 15) * 3600 * 1000);
  return `${String(d.getUTCHours()).padStart(2, "0")}:${String(d.getUTCMinutes()).padStart(2, "0")} local`;
}
