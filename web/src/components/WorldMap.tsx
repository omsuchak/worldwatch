"use client";

import "leaflet/dist/leaflet.css";
import { useEffect } from "react";
import { CircleMarker, MapContainer, Popup, TileLayer, Tooltip, useMap } from "react-leaflet";
import type { Cam, WWEvent } from "@/lib/types";
import { TYPE_META, timeAgo } from "@/lib/meta";

function FlyTo({ target }: { target: [number, number] | null }) {
  const map = useMap();
  useEffect(() => {
    if (target) map.flyTo(target, 6, { duration: 1.2 });
  }, [target, map]);
  return null;
}

export default function WorldMap({ events, cams, target, now, onCam }: {
  events: WWEvent[];
  cams: Cam[];
  target: [number, number] | null;
  now: number;
  onCam?: (cam: Cam) => void;
}) {
  const latestByCam = new Map<string, WWEvent>();
  for (const e of events) if (!latestByCam.has(e.cam_id)) latestByCam.set(e.cam_id, e);

  return (
    <MapContainer center={[30, 0]} zoom={2} minZoom={2} worldCopyJump scrollWheelZoom
                  className="h-full w-full rounded-2xl" style={{ background: "#0b1220" }}>
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        className="ww-dark-tiles"
      />
      {cams.map((c) => {
        const e = latestByCam.get(c.id);
        const color = e ? TYPE_META[e.type]?.color ?? "#fff" : "#64748b";
        return (
          <CircleMarker key={c.id} center={[c.lat, c.lon]} radius={e ? 7 : 4}
                        pathOptions={{ color, fillColor: color, fillOpacity: e ? 0.8 : 0.3, weight: e ? 2 : 1 }}
                        eventHandlers={{ click: () => onCam?.(c) }}>
            <Tooltip direction="top" offset={[0, -6]}>{c.name}</Tooltip>
            <Popup>
              <div className="space-y-1 text-sm">
                <div className="font-semibold">{c.name}</div>
                <div className="text-xs opacity-70">{c.place}</div>
                {e ? (
                  <div className="text-xs">{TYPE_META[e.type]?.icon} {e.label} · {timeAgo(e.ts, now)}</div>
                ) : (
                  <div className="text-xs opacity-70">Watching… nothing yet</div>
                )}
                <a href={c.page_url} target="_blank" rel="noreferrer" className="text-xs underline">Watch live ↗</a>
              </div>
            </Popup>
          </CircleMarker>
        );
      })}
      <FlyTo target={target} />
    </MapContainer>
  );
}
