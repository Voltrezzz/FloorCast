import { useEffect, useRef, useState } from "react";
import { useReplaySession } from "./replay";

export const recordedReplay = import.meta.env.MODE === "pages";

export type FloorConfig = {
  number: number;
  purpose: string;
  occupants: number;
  staff_only?: boolean;
};
export type Floor = FloorConfig & {
  waiting: number;
  boarded: number;
  exited: number;
};
export type Entry = {
  seq: number;
  car_id?: string | null;
  reason?: string | null;
  kind: string;
  time_ms: number;
  floor: number;
  target: number | null;
  count: number;
};
export const groups = [
  "passenger",
  "staff",
  "service",
  "express",
  "medical",
  "freight",
  "custom",
] as const;
export type Group = (typeof groups)[number];
export type Role = "passenger" | "staff";
export type Elevator = {
  capacity: number;
  floor_ms: number;
  start: number;
  rated_kg: number;
  roles: Role[];
  group: Group;
  floors: number[] | null;
  available: boolean;
};
export type Learning = {
  version?: "demand-v1" | "demand-v2";
  cold_start: "pure" | "prior";
  half_life_minutes: number;
  prior_calls_hour: number;
  prior_strength: number;
  history: null | { dataset_id: number; version: number; timezone: string };
};
export type Parking = {
  horizon_version?: "horizon-v1" | "horizon-v2";
  policy: "last" | "lobby" | "immediate" | "fixed" | "adaptive" | "horizon";
  idle_seconds: number;
  min_seconds: number;
  max_seconds: number;
  cooldown_seconds: number;
  move_cost: number;
  min_benefit_ms: number;
  hysteresis_ms: number;
};
export type Sensors = {
  enabled: boolean;
  seed: number;
  delay_ms: number;
  miss: number;
  reverse: number;
  false_positive: number;
  outage: number;
  average_kg: number;
  noise_kg: number;
  cargo_kg: number;
  counter: boolean;
  depth: boolean;
  load: boolean;
  lobby: boolean;
  telemetry: boolean;
};
export const categories = {
  residential: "Residential",
  hospital: "Hospital",
  office: "Office",
  mall: "Shopping mall",
  hotel: "Hotel",
  education: "Education",
  custom: "Custom",
} as const;
export type TrafficPeriod = {
  days: "daily" | "weekdays" | "weekends";
  start_hour: number;
  end_hour: number;
  multiplier: number;
  preference: number;
  origin: string | null;
  destination: string | null;
};
export type Scenario = {
  sensors: Sensors;
  parking: Parking;
  learning: Learning;
  schema_version: 1;
  building: {
    category: keyof typeof categories;
    name: string;
    engine?: "legacy" | "collective";
    cars: Elevator[];
    policy: "group" | "nearest" | "directional" | "fcfs";
    floors: FloorConfig[];
    floor_height_cm: number;
    capacity: number;
    floor_ms: number;
    open_ms: number;
    dwell_ms: number;
    close_ms: number;
  };
  demand: {
    periods: TrafficPeriod[];
    off_peak: number;
    staff_share: number;
    medical_share: number;
    urgent_share: number;
    mode: "manual" | "automatic" | "hybrid";
    seed: number;
    starts_at: string;
    minutes: number;
    trips_per_person_hour: number;
    max_party: number;
  };
};

export type FaultSignal =
  | "heartbeat"
  | "travel"
  | "door"
  | "floor"
  | "sensor_link"
  | "occupancy"
  | "inactivity"
  | "load";
export type MaintenanceControl =
  | {
      kind: "withdraw";
      car_id: string;
      reason: string;
      start_ms?: number | null;
      end_ms?: number | null;
      confirm_fault?: boolean;
    }
  | { kind: "restore"; car_id: string }
  | { kind: "diagnostic"; car_id: string; signal: FaultSignal; reading: number }
  | { kind: "coverage"; online: boolean };

export type Cabin = {
  maintenance: {
    status: "in_service" | "scheduled" | "draining" | "offline";
    since_ms: number;
    reason: string | null;
    start_ms: number | null;
    end_ms: number | null;
    confirmed_fault: boolean;
    faults: Partial<Record<FaultSignal, string>>;
  };
  parking: {
    since_ms: number | null;
    deadline_ms: number | null;
    target: number | null;
    reason: string | null;
  };
  id: string;
  group: Group;
  capacity: number;
  motion: { start_ms: number; end_ms: number } | null;
  car: {
    floor: number;
    target: number | null;
    occupancy: number;
    state: string;
    available: boolean;
  };
};

export type View = {
  sensors: null | {
    queues: Record<number, { waiting: number | null; sample_ms: number }>;
    cabins: Record<
      string,
      {
        current: boolean;
        rated_kg: number;
        sample_ms?: number;
        telemetry?: {
          heartbeat: boolean;
          floor: number | null;
          door: string | null;
        };
        reading?: {
          entered: number | null;
          exited: number | null;
          depth: number | null;
          kg: number | null;
        };
        estimate?: {
          riders: number | null;
          confidence: number;
          reconciled: boolean;
        };
      }
    >;
  };
  maintenance: {
    feed_online: boolean;
    censored_minutes: number;
    events: Entry[];
  };
  forecast: {
    version: string;
    status: "cold" | "prior" | "learning" | "ready" | "drift";
    fallback: boolean;
    calls_per_minute: number | null;
    count_sd: number | null;
    passengers_per_minute: number | null;
    minutes: number;
    observed_calls: number;
    historical_calls: number;
    boarded_parties: number;
    shifts: number;
    scores: {
      minutes: number;
      calls: number;
      mae: number | null;
      log_loss: number | null;
      calibration_error: number | null;
    };
    floors: { number: number; probability: number | null; sd: number | null }[];
  };
  cars: Cabin[];
  unserved: number;
  scenario: Scenario;
  revision: number;
  can_play: boolean;
  cursor: number;
  time_ms: number;
  running: boolean;
  speed: number;
  floors: Floor[];
  events: Entry[];
  motion: Cabin["motion"];
  car: Cabin["car"];
  capacity: number;
  served: number;
  waiting: number;
  empty_floors: number;
  parking_moves: number;
  parking_floors: number;
  mean_ms: number | null;
  median_ms: number | null;
  p95_ms: number | null;
};

export type Command =
  | { action: "play" | "pause" | "reset" }
  | { action: "speed"; speed: number }
  | { action: "maintenance"; maintenance: MaintenanceControl }
  | {
      action: "request";
      origin: number;
      destination: number;
      count: number;
      role: Role;
      group: Group | null;
      urgent: boolean;
      load_kg: number | null;
    };

function useLiveSession() {
  const [view, setView] = useState<View>();
  const [connected, setConnected] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const generation = useRef(0);

  function receive(next: View) {
    setView((current) =>
      !current || next.cursor > current.cursor ? next : current,
    );
  }

  useEffect(() => {
    let disposed = false;
    let socket: WebSocket | undefined;
    let retry: number;
    function reconnect() {
      setConnected(false);
      if (!disposed) retry = window.setTimeout(connect, 1200);
    }
    async function connect() {
      generation.current++;
      try {
        const response = await fetch("/api/view");
        if (!response.ok) throw new Error();
        const snapshot: View = await response.json();
        if (disposed) return;
        setView(snapshot);
        const url = new URL("/api/live", location.href);
        url.protocol = location.protocol === "https:" ? "wss:" : "ws:";
        socket = new WebSocket(url);
        socket.onmessage = (event) => {
          receive(JSON.parse(event.data));
          setConnected(true);
        };
        socket.onclose = reconnect;
      } catch {
        reconnect();
      }
    }
    connect();
    return () => {
      disposed = true;
      clearTimeout(retry);
      socket?.close();
    };
  }, []);

  async function submit(url: string, method: string, payload: unknown) {
    const current = generation.current;
    setError("");
    setBusy(true);
    try {
      const response = await fetch(url, {
        method,
        headers: {
          "Content-Type": "application/json",
          "Idempotency-Key": crypto.randomUUID(),
        },
        body: JSON.stringify(payload),
      });
      const data = await response.json();
      if (!response.ok)
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : data.detail?.[0]?.msg || "Invalid configuration or command",
        );
      if (generation.current === current) receive(data);
      return true;
    } catch (error) {
      setError(error instanceof Error ? error.message : "Command failed");
      return false;
    } finally {
      setBusy(false);
    }
  }
  return {
    view,
    error,
    connected,
    disabled: busy || !connected,
    clearError: () => setError(""),
    send: (command: Command) => submit("/api/control", "POST", command),
    configure: (revision: number, scenario: unknown) =>
      submit("/api/config", "PUT", { revision, scenario }),
  };
}

export const useSession = recordedReplay ? useReplaySession : useLiveSession;

// Both renderers use the same authorized travel interval.
type MotionView = Pick<View, "time_ms" | "motion"> & {
  car: Pick<View["car"], "floor" | "target">;
};
export function position(view: MotionView, time = view.time_ms) {
  const { car, motion } = view;
  if (!motion || car.target === null) return car.floor;
  const fraction = (time - motion.start_ms) / (motion.end_ms - motion.start_ms);
  return (
    car.floor + Math.max(0, Math.min(1, fraction)) * (car.target - car.floor)
  );
}
