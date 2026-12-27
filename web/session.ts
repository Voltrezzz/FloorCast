import { useEffect, useRef, useState } from "react";

export type Floor = {
  number: number;
  purpose: string;
  waiting: number;
  boarded: number;
  exited: number;
};
export type Entry = {
  seq: number;
  kind: string;
  time_ms: number;
  floor: number;
  target: number | null;
};
export type View = {
  cursor: number;
  time_ms: number;
  running: boolean;
  speed: number;
  floors: Floor[];
  events: Entry[];
  motion: { start_ms: number; end_ms: number } | null;
  car: {
    floor: number;
    target: number | null;
    occupancy: number;
    state: string;
    available: boolean;
  };
  capacity: number;
  served: number;
  waiting: number;
  empty_floors: number;
  mean_ms: number | null;
  median_ms: number | null;
  p95_ms: number | null;
};

type Command =
  | { action: "play" | "pause" | "reset" }
  | { action: "speed"; speed: number }
  | { action: "request"; origin: number; destination: number };

export function useSession() {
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

  async function send(command: Command) {
    const current = generation.current;
    setError("");
    setBusy(true);
    try {
      const response = await fetch("/api/control", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(command),
      });
      const data = await response.json();
      if (!response.ok)
        throw new Error(
          typeof data.detail === "string" ? data.detail : "Invalid command",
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
  return { view, send, error, connected, disabled: busy || !connected };
}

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
