import { useEffect, useState } from "react";
import type { Command, View } from "./session";

const interval = 100;

export function useReplaySession() {
  const [frames, setFrames] = useState<View[]>([]);
  const [time, setTime] = useState(0);
  const [speed, setSpeed] = useState(1);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const end = frames.at(-1)?.time_ms ?? 0;
  const finished = time >= end;

  useEffect(() => {
    const controller = new AbortController();
    fetch(import.meta.env.BASE_URL + "replay.json", {
      signal: controller.signal,
    })
      .then(async (response) => {
        if (!response.ok) throw new Error("The replay could not be loaded.");
        const data = (await response.json()) as View[];
        if (data.length < 2) throw new Error("The replay is incomplete.");
        setFrames(data);
      })
      .catch((error: Error) => {
        if (!controller.signal.aborted) setError(error.message);
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!running || finished) return;
    let lastTick = performance.now();
    const timer = window.setInterval(() => {
      const now = performance.now();
      const elapsed = now - lastTick;
      lastTick = now;
      setTime((previous) => Math.min(end, previous + elapsed * speed));
    }, 50);
    return () => window.clearInterval(timer);
  }, [running, finished, speed, end]);

  const current =
    frames[Math.min(frames.length - 1, Math.floor(time / interval))];
  const view = current && {
    ...current,
    time_ms: time,
    can_play: !finished,
    running: running && !finished,
    speed,
  };

  async function send(command: Command) {
    switch (command.action) {
      case "play":
        setRunning(true);
        break;
      case "pause":
        setRunning(false);
        break;
      case "reset":
        setRunning(false);
        setTime(0);
        setSpeed(1);
        break;
      case "speed":
        setSpeed(command.speed);
        break;
      default:
        return false;
    }
    return true;
  }

  return {
    view,
    connected: !!view,
    send,
    configure: async () => false,
    disabled: !view,
    clearError: () => setError(""),
    error,
  };
}
