export type EventType = "wildlife" | "birds" | "animals" | "transport" | "weather" | "sky" | "nature";

export interface WWEvent {
  id: number;
  ts: string;
  cam_id: string;
  cam_name: string;
  type: EventType;
  label: string;
  caption: string;
  confidence: number;
  place: string;
  country: string;
  lat: number;
  lon: number;
  thumb: string | null;
  page_url: string;
  details: { box?: [number, number, number, number] | null; [k: string]: unknown };
}

export interface Cam {
  id: string;
  name: string;
  kind: string;
  place: string;
  country: string;
  lat: number;
  lon: number;
  page_url: string;
  online?: number;
  last_checked?: string;
  weather?: string | null;
}

export interface Facets {
  total: number;
  types: Record<string, number>;
  countries: Record<string, number>;
  event_types: EventType[];
}
