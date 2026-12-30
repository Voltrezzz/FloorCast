import { useEffect, useState } from "react";
import {
  Activity,
  Box,
  ChartNoAxesCombined,
  MoveVertical,
  Pause,
  Play,
  RotateCcw,
  UsersRound,
} from "lucide-react";
import "./comparison.css";

type Cabin = [number, number, number, string, number | null];
type Track = {
  cars: Record<string, Cabin[]>;
  stats: [number, number, number, number | null, number][];
  moves: [number, string, string][];
};
type Recording = {
  baseline: Track;
  boosted: Track;
  duration: number;
  end: number;
  start: string;
  calls: [number, number, number, number][];
  forecasts: [number, number, number[]][];
};

function clock(data: Recording, ms: number) {
  return new Date(Date.parse(data.start + "Z") + ms)
    .toISOString()
    .slice(11, 19);
}

const levels = Array.from({ length: 10 }, (_, i) => 9 - i);
const y = (floor: number) => 338 - 34 * floor;
function Tower({
  track,
  now,
  title,
  predictive = false,
}: {
  track: Track;
  now: number;
  title: string;
  predictive?: boolean;
}) {
  const [, waiting, served, wait, empty] = track.stats.findLast(
    (row) => row[0] <= now,
  )!;
  const cars = Object.entries(track.cars).map(([name, rows], i) => {
    const index = rows.findLastIndex((r) => r[0] <= now);
    const [time, from, load, state, target] = rows[index];
    const landing = rows[index + 1];
    const floor =
      target === null
        ? from
        : from + ((target - from) * (now - time)) / (landing[0] - time);
    return { name, load, state, target, from, x: 140 + i * 98, floor };
  });
  return (
    <section
      className={predictive ? "rc-tower rc-ml" : "rc-tower"}
      aria-label={title}
    >
      <div className="rc-label">
        <i />
        {title}
      </div>
      <div className="rc-kpis">
        <div>
          Avg wait
          <strong>
            {wait === null ? "—" : wait.toFixed(2)} <small>s</small>
          </strong>
        </div>
        <div>
          Empty floors<strong>{empty}</strong>
        </div>
      </div>
      <svg
        className="rc-drawing"
        viewBox="0 0 372 380"
        role="img"
        aria-label={cars
          .map(
            (c) => c.name + " " + c.state + " at level " + c.floor.toFixed(1),
          )
          .join(", ")}
      >
        <g fill="none" stroke="#33475a" strokeWidth="1">
          {[66, 85, 287, 306].map((x) => (
            <path key={x} d={`M${x} 21v336`} />
          ))}
          {cars.map(({ x }) => (
            <g key={x}>
              <rect
                x={x - 32}
                y="24"
                width="64"
                height="330"
                fill="var(--tint)"
              />
              <path
                d={`M${x - 26} 24v330M${x + 26} 24v330`}
                stroke="var(--tone)"
                opacity=".32"
              />
              <path d={`M${x} 25v330`} strokeDasharray="3 5" />
            </g>
          ))}
          {levels.map((n) => (
            <g key={n} transform={`translate(0 ${y(n) + 15})`}>
              <path d="M45 0H311l17 -9H62Z" fill="#263746" fillOpacity=".47" />
              <path d="M45 0v4H311l17 -9v-4M311 0v4" stroke="#516275" />
              <path d="M37 0H48M328 -9h8" />
              <text
                x="28"
                y="1"
                textAnchor="end"
                fill="#b2c6d8"
                stroke="none"
                fontSize="13"
              >
                L{n}
              </text>
            </g>
          ))}
        </g>
        {cars.map(({ name, x, load, floor, state }) => (
          <g key={name}>
            <text
              x={x}
              y="16"
              textAnchor="middle"
              fontSize="14"
              fill="var(--tone)"
            >
              {name}
            </text>
            <path
              d={`M${x - 3} 23V${y(floor)} M${x + 3} 23V${y(floor)}`}
              stroke="var(--tone)"
              opacity=".75"
            />
            <g transform={`translate(${x - 22} ${y(floor) - 13})`}>
              <path
                d="M0 0l8 -5h44l-8 5v26l8 -5V-5"
                fill="var(--tone)"
                opacity=".55"
              />
              <rect width="44" height="26" rx="2" fill="var(--tone)" />
              <path
                d="M4 23V4H40V23M22 4V23"
                stroke="#10202c"
                fill="none"
                opacity=".65"
              />
              {state === "open" && (
                <rect x="10" y="4" width="24" height="22" fill="#10202c" />
              )}
              <rect x="10" y="6" width="24" height="15" fill="#10202c" rx="2" />
              <text
                x="22"
                y="18"
                textAnchor="middle"
                fill="white"
                fontSize="13"
              >
                {load}
              </text>
            </g>
          </g>
        ))}
      </svg>
      <div className="rc-cars">
        {cars.map((c) => (
          <div key={c.name}>
            <b>{c.name}</b> {c.state}{" "}
            {c.target === null ? "· L" + c.from : "→ L" + c.target}
          </div>
        ))}
      </div>
      <div className="rc-totals">
        <UsersRound /> {waiting} waiting <span>{served} served</span>
      </div>
    </section>
  );
}

function Player({ data }: { data: Recording }) {
  const [now, setNow] = useState(0);
  const [running, setRunning] = useState(false);
  const [speed, setSpeed] = useState(20);
  useEffect(() => {
    if (!running) return;
    let previous = performance.now(),
      frame: number;
    const tick = (stamp: number) => {
      const dt = Math.min(150, Math.max(0, stamp - previous)) * speed;
      previous = stamp;
      setNow((t) => Math.min(data.end, t + dt));
      frame = requestAnimationFrame(tick);
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [running, speed, data.end]);
  useEffect(() => {
    if (now >= data.end) setRunning(false);
  }, [now, data.end]);
  function seek(ms: number) {
    setRunning(false);
    setNow(ms);
  }
  const [at, count, probs] = data.forecasts.findLast((f) => f[0] <= now)!;
  const moves = data.boosted.moves.filter((m) => m[0] <= now).reverse();
  const calls = data.calls.filter((c) => c[0] <= now);
  const last = calls.at(-1);
  const finish = now === data.end;
  return (
    <div className="rc">
      <div className="rc-nav">
        <div className="logo">
          <i />
          <i />
          <i />
        </div>
        <b>FloorCast</b>
        <span>Simulated replay</span>
        <a href="?classic">
          <Box />
          3D replay
        </a>
      </div>
      <div className="rc-body">
        <div className="rc-title">
          <div>
            <h1>Evening rush</h1>
            <p>
              Same office, same {data.calls.length} calls. Only the idle parking
              strategy changes.
            </p>
          </div>
          <div className="rc-call">
            <Activity />{" "}
            {last
              ? `L${last[1]} → L${last[2]} · ${last[3]} rider${last[3] === 1 ? "" : "s"}`
              : "Awaiting first call"}
            <b>
              {calls.length} / {data.calls.length}
            </b>
          </div>
        </div>
        <div className="rc-controls">
          <button
            className="rc-play"
            onClick={() => {
              if (finish) setNow(0);
              setRunning(!running);
            }}
          >
            {running ? <Pause /> : <Play />}
            {running ? "Pause" : finish ? "Replay" : "Play"}
          </button>
          <button aria-label="Reset comparison" onClick={() => seek(0)}>
            <RotateCcw />
          </button>
          <time>{clock(data, now)}</time>
          <div className="rc-track">
            <input
              aria-label="Replay time"
              aria-valuetext={clock(data, now)}
              type="range"
              min="0"
              max={data.end}
              step="100"
              value={now}
              onChange={(e) => seek(+e.target.value)}
            />
            <div>
              {[0, 1, 2, 3].map((n) => (
                <button key={n} onClick={() => seek((data.duration * n) / 3)}>
                  {clock(data, (data.duration * n) / 3).slice(0, 5)}
                  {n === 3 ? " · Results" : ""}
                </button>
              ))}
            </div>
          </div>
          <select
            aria-label="Playback speed"
            value={speed}
            onChange={(e) => setSpeed(+e.target.value)}
          >
            {[1, 5, 10, 20, 60].map((n) => (
              <option key={n} value={n}>
                {n}×
              </option>
            ))}
          </select>
        </div>
        <div className="rc-grid">
          <Tower track={data.baseline} now={now} title="Stay at last floor" />
          <Tower
            track={data.boosted}
            now={now}
            title="Predictive parking"
            predictive
          />
          <div className="rc-panel">
            <section aria-label="Demand forecast">
              <h2>
                <ChartNoAxesCombined />
                Demand forecast
              </h2>
              <p>
                {clock(data, at).slice(0, 5)}–
                {clock(data, at + 300000).slice(0, 5)} · {count.toFixed(1)}{" "}
                expected calls
              </p>
              <p>Predicted pickup share by floor</p>
              {levels.map((n) => (
                <div key={n} className="rc-bar">
                  <span>L{n}</span>
                  <div>
                    <i style={{ width: probs[n] * 100 + "%" }} />
                  </div>
                  <span>{(probs[n] * 100).toFixed(1)}%</span>
                </div>
              ))}
            </section>
            <section aria-label="Idle moves">
              <h2>
                <MoveVertical />
                Predictive moves <small>{moves.length}</small>
              </h2>
              <div className="rc-log">
                {moves.map(([t, id, reason]) => (
                  <button key={t + id} onClick={() => seek(t)}>
                    <b>
                      {clock(data, t)} · {id} forecast
                    </b>
                    {reason
                      .replace(/^.*Fleet median /, "Cover ")
                      .replace(
                        "calls expected",
                        "calls expected building-wide",
                      )}
                  </button>
                ))}
              </div>
            </section>
          </div>
        </div>
        <p className="rc-note">
          Cabin numbers show riders aboard. Predictive cars spread out to reduce
          expected pickup distance. Wait is averaged over passengers who have
          boarded. Empty floors include pickup and parking travel. Select a move
          to revisit its departure forecast. The chart refreshes every five
          minutes.
        </p>
      </div>
    </div>
  );
}

export function Comparison() {
  const [data, setData] = useState<Recording>();
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    fetch(import.meta.env.BASE_URL + "comparison.json")
      .then((response) => {
        if (!response.ok) throw new Error();
        return response.json();
      })
      .then(setData)
      .catch(() => setFailed(true));
  }, []);
  if (failed)
    return (
      <p role="alert">
        Comparison unavailable. <a href="?classic">Open the 3D replay</a>
      </p>
    );
  return data ? (
    <Player data={data} />
  ) : (
    <p role="status">Loading comparison…</p>
  );
}
