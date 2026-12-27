import { useEffect, useRef, useState, type ReactNode } from "react";
import { createRoot } from "react-dom/client";
import {
  Activity,
  ArrowDown,
  ArrowUp,
  ArrowUpDown,
  Check,
  Building2,
  Database,
  ChevronDown,
  Clock3,
  DoorOpen,
  Gauge,
  History,
  Layers,
  ListOrdered,
  MapPin,
  Pause,
  Play,
  Plus,
  RotateCcw,
  Settings2,
  UserRound,
  UsersRound,
  X,
} from "lucide-react";
import { recordedReplay, useSession, type Entry, type View } from "./session";
import "@fontsource-variable/inter";
import "@fontsource/ibm-plex-mono/500.css";
import "./style.css";

import Blueprint from "./Blueprint";
import { ScenarioEditor } from "./ScenarioEditor";
import { ArchivePanel } from "./Archive";
const clock = (ms: number) =>
  [
    Math.floor(ms / 3600000),
    Math.floor(ms / 60000) % 60,
    Math.floor(ms / 1000) % 60,
  ]
    .map((n) => String(n).padStart(2, "0"))
    .join(":");
const seconds = (ms: number | null) =>
  ms === null ? "—" : (ms / 1000).toFixed(1) + " s";

function calendarTime(start: string, elapsed: number) {
  return new Date(Date.parse(start + ":00Z") + elapsed)
    .toISOString()
    .slice(0, 16)
    .replace("T", " ");
}

function Metric({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="metric">
      <dt>{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}

function Telemetry({
  view,
  selected,
  select,
}: {
  view: View;
  selected: boolean;
  select: () => void;
}) {
  const { car } = view;
  return (
    <aside className="telemetry">
      <section>
        <h2>
          <Activity />
          Telemetry
        </h2>
        <div className="pair">
          <div>
            <span>Waiting</span>
            <strong>{view.waiting}</strong>
          </div>
          <div>
            <span>Served</span>
            <strong>{view.served}</strong>
          </div>
        </div>
        <dl>
          <Metric label="Average wait">{seconds(view.mean_ms)}</Metric>
          <Metric label="Median wait">{seconds(view.median_ms)}</Metric>
          <Metric label="P95 wait">{seconds(view.p95_ms)}</Metric>
          <Metric label="Empty travel">{view.empty_floors} fl</Metric>
        </dl>
      </section>
      <section>
        <h2>
          <ArrowUpDown />
          Elevator
        </h2>
        <button className="car-row" aria-pressed={selected} onClick={select}>
          <b>E1</b>Passenger<span>{car.state}</span>
        </button>
        <dl>
          <Metric label="Last landing">L{car.floor}</Metric>
          <Metric label="Target">
            {car.target === null ? "—" : "L" + car.target}
          </Metric>
          <Metric label="Occupancy">
            {car.occupancy} / {view.capacity}
          </Metric>
        </dl>
        <div className="capacity">
          <div style={{ width: (100 * car.occupancy) / view.capacity + "%" }} />
        </div>
        {selected && (
          <p className="detail">
            E1 · {car.available ? "In service" : "Unavailable"} ·{" "}
            {view.capacity - car.occupancy} free
          </p>
        )}
      </section>
    </aside>
  );
}

function describe(event: Entry) {
  const level = "L" + event.floor;
  const messages: Record<string, string> = {
    arrival: "Request at " + level,
    assigned: "E1 assigned",
    opening: "Doors opening",
    open: "Doors open",
    boarded:
      event.count > 1
        ? event.count + " passengers boarded"
        : "Passenger boarded",
    closing: "Doors closing",
    closed: "Doors closed",
    departed: "Departed for L" + event.target,
    landed: "Arrived at " + level,
    exited:
      event.count > 1 ? event.count + " passengers exited" : "Passenger exited",
    idle: "E1 idle at " + level,
  };
  return messages[event.kind];
}

function EventLog({ events }: { events: Entry[] }) {
  return (
    <section className="event-log">
      <h2>
        <History />
        Event log
      </h2>
      <ol tabIndex={0} aria-label="Latest events">
        {events.toReversed().map((event) => {
          const Icon =
            event.kind === "departed"
              ? event.target! > event.floor
                ? ArrowUp
                : ArrowDown
              : event.kind === "landed"
                ? MapPin
                : event.kind === "assigned"
                  ? Check
                  : ["boarded", "exited", "arrival"].includes(event.kind)
                    ? UserRound
                    : DoorOpen;
          return (
            <li key={event.seq}>
              <Icon />
              <span>{describe(event)}</span>
              <time>{clock(event.time_ms).slice(3)}</time>
            </li>
          );
        })}
      </ol>
    </section>
  );
}

export function Dialog({
  title,
  wide,
  close,
  children,
}: {
  title: string;
  wide?: boolean;
  close: () => void;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current?.showModal();
  }, []);
  return (
    <dialog
      className={wide ? "scenario-dialog" : undefined}
      ref={ref}
      onCancel={close}
      aria-label={title}
    >
      <div className="dialog-heading">
        <h2>{title}</h2>
        <button aria-label="Close" onClick={close}>
          <X />
        </button>
      </div>
      {children}
    </dialog>
  );
}

function App() {
  const { view, connected, send, configure, clearError, error, disabled } =
    useSession();
  const [selected, setSelected] = useState<number | "car" | null>(null);
  const [dialog, setDialog] = useState<
    "request" | "settings" | "scenario" | "archive" | null
  >(null);
  const [origin, setOrigin] = useState(0);
  const [destination, setDestination] = useState(2);
  const [count, setCount] = useState(1);
  const [reduced, setReduced] = useState(
    () => matchMedia("(prefers-reduced-motion: reduce)").matches,
  );
  const [orbitSpeed, setOrbitSpeed] = useState(0.45);
  if (!view)
    return (
      <main className="loading" role="status">
        {error ||
          (recordedReplay
            ? "Loading simulation replay…"
            : "Connecting to FloorCast…")}
      </main>
    );
  const select = (level: typeof selected) =>
    setSelected(level === selected ? null : level);
  const complete = !view.can_play;
  const mode = view.scenario.demand.mode;
  const openDialog = (kind: typeof dialog) => {
    clearError();
    setDialog(kind);
  };
  const close = () => openDialog(null);
  function floorSelect(
    label: string,
    value: number,
    change: (n: number) => void,
  ) {
    return (
      <label>
        {label}
        <select
          aria-label={label}
          value={value}
          onChange={(event) => change(Number(event.target.value))}
        >
          {view!.floors.map((f) => (
            <option key={f.number} value={f.number}>
              L{f.number} · {f.purpose}
            </option>
          ))}
        </select>
      </label>
    );
  }
  return (
    <main>
      <header>
        <div className="logo" aria-hidden="true">
          <i />
          <i />
          <i />
        </div>
        <h1>FloorCast</h1>
        <span className="workspace">
          {recordedReplay
            ? "Residential scenario"
            : mode[0].toUpperCase() + mode.slice(1) + " simulation"}
        </span>
        <span
          role="status"
          className={connected ? "connection online" : "connection"}
        >
          {recordedReplay
            ? "Recorded replay"
            : connected
              ? "Connected"
              : "Reconnecting"}
        </span>
        {!recordedReplay && (
          <>
            <button
              aria-label="Building and demand"
              title="Building and demand"
              onClick={() => openDialog("scenario")}
            >
              <Building2 />
            </button>
            <button
              aria-label="Data archive"
              title="Data archive"
              onClick={() => openDialog("archive")}
            >
              <Database />
            </button>
          </>
        )}
        <button
          aria-label="View settings"
          title="View settings"
          onClick={() => openDialog("settings")}
        >
          <Settings2 />
        </button>
      </header>
      <div className="dashboard">
        <Telemetry
          view={view}
          selected={selected === "car"}
          select={() => select("car")}
        />

        <Blueprint {...{ view, selected, select, reduced, orbitSpeed }} />

        <aside className="directory">
          <section>
            <h2>
              <Layers />
              Floors<span className="floor-total">{view.floors.length}</span>
            </h2>
            {view.floors.toReversed().map((f) => (
              <div key={f.number}>
                <button
                  className="floor"
                  aria-pressed={selected === f.number}
                  onClick={() => select(f.number)}
                >
                  <b>L{f.number}</b>
                  {f.purpose}
                  <span
                    className={f.waiting ? "waiting" : ""}
                    aria-label={f.waiting + " waiting"}
                  >
                    <UsersRound />
                    {f.waiting}
                  </span>
                </button>
                {selected === f.number && (
                  <p className="detail">
                    E1 · {f.boarded} boarded · {f.exited} exited · {f.occupants}{" "}
                    estimated occupants
                  </p>
                )}
              </div>
            ))}
          </section>
          <EventLog events={view.events} />
        </aside>
      </div>
      <footer>
        <div className="transport">
          <button
            className="play"
            title={view.running ? "Pause" : "Play"}
            aria-label={view.running ? "Pause" : "Play"}
            disabled={disabled || complete}
            onClick={() => send({ action: view.running ? "pause" : "play" })}
          >
            {view.running ? <Pause /> : <Play />}
          </button>
          <button
            disabled={disabled}
            aria-label="Reset simulation"
            title="Reset simulation"
            onClick={() => send({ action: "reset" })}
          >
            <RotateCcw />
          </button>
          <div className="speed">
            <Gauge />
            <select
              aria-label="Simulation speed"
              disabled={disabled}
              value={view.speed}
              onChange={(event) =>
                send({ action: "speed", speed: Number(event.target.value) })
              }
            >
              {[1, 2, 5, 10, 60, 360].map((s) => (
                <option key={s} value={s}>
                  {s}×
                </option>
              ))}
            </select>
            <ChevronDown />
          </div>
        </div>
        <div className="clock">
          <Clock3 />
          <time>{clock(view.time_ms)}</time>
          {mode !== "manual" && (
            <time className="calendar">
              {calendarTime(view.scenario.demand.starts_at, view.time_ms)}
            </time>
          )}
          <span className={view.running ? "running" : ""}>
            {view.running ? "Running" : complete ? "Complete" : "Paused"}
          </span>
        </div>
        <div className="policy" title="First come, first served">
          <ListOrdered />
          FCFS
        </div>
        {!recordedReplay && (
          <button
            className="primary"
            disabled={disabled || mode === "automatic"}
            title={
              mode === "automatic"
                ? "Switch to hybrid or manual to add requests"
                : undefined
            }
            onClick={() => {
              const level =
                typeof selected === "number" &&
                view.floors.some((floor) => floor.number === selected)
                  ? selected
                  : view.car.floor;
              setOrigin(level);
              setDestination(
                level === 0
                  ? view.floors
                      .toReversed()
                      .find((floor) => floor.number !== 0)!.number
                  : 0,
              );
              setCount(1);
              openDialog("request");
            }}
          >
            <Plus />
            Add request
          </button>
        )}
      </footer>
      {error && !dialog && (
        <p role="alert" className="toast">
          {error}
        </p>
      )}
      {dialog === "request" && (
        <Dialog title="Add request" close={close}>
          <form
            onSubmit={async (event) => {
              event.preventDefault();
              if (await send({ action: "request", origin, destination, count }))
                close();
            }}
          >
            {floorSelect("From", origin, setOrigin)}
            {floorSelect("To", destination, setDestination)}
            {view.capacity > 1 && (
              <label>
                Passengers
                <input
                  type="number"
                  min="1"
                  max={view.capacity}
                  required
                  value={count}
                  onChange={(event) => setCount(event.target.valueAsNumber)}
                />
              </label>
            )}
            {origin === destination && (
              <p role="alert">Choose two different floors.</p>
            )}
            {error && <p role="alert">{error}</p>}
            <button
              className="primary"
              disabled={disabled || origin === destination}
            >
              Add request
            </button>
          </form>
        </Dialog>
      )}
      {dialog === "scenario" && (
        <Dialog title="Building and demand" wide close={close}>
          <ScenarioEditor
            view={view}
            error={error}
            disabled={disabled}
            apply={async (revision, scenario) => {
              if (await configure(revision, scenario)) {
                setSelected(null);
                close();
              }
            }}
          />
        </Dialog>
      )}
      {dialog === "archive" && (
        <Dialog title="Data archive" wide close={close}>
          <ArchivePanel />
        </Dialog>
      )}
      {dialog === "settings" && (
        <Dialog title="View settings" close={close}>
          <label>
            <input
              type="checkbox"
              checked={reduced}
              onChange={(e) => setReduced(e.target.checked)}
            />
            Reduce motion
          </label>
          <label>
            Orbit speed
            <input
              type="range"
              min=".1"
              max="1.5"
              step=".05"
              disabled={reduced}
              value={orbitSpeed}
              onChange={(e) => setOrbitSpeed(Number(e.target.value))}
            />
          </label>
          <p>
            Drag to orbit. Scroll or pinch to zoom. Right-drag or use two
            fingers to pan.
          </p>
        </Dialog>
      )}
    </main>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
