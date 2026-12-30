import { Comparison } from "./Comparison";
import { Benchmarks } from "./Benchmarks";
import { categories } from "./session";
import { SensorPanel } from "./Sensors";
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
  Wrench,
  X,
} from "lucide-react";
import {
  MaintenancePanel,
  maintenanceEvents,
  maintenanceLabels,
} from "./Maintenance";
import { Forecast } from "./Forecast";
import { RequestForm } from "./RequestForm";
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
  analyze,
  view,
  selected,
  select,
}: {
  view: View;
  selected: string | number | null;
  select: (id: string) => void;
  analyze: () => void;
}) {
  const active = view.cars.find((c) => c.id === selected) ?? view.cars[0];
  const { car, capacity, parking } = active;
  const policy = view.scenario.parking.policy;
  return (
    <aside className="telemetry">
      <section>
        <h2>
          <Activity />
          Telemetry
        </h2>
        <div className="pair">
          <div>
            <span>{view.sensors ? "Sim. waiting" : "Waiting"}</span>
            <strong>{view.waiting}</strong>
          </div>
          <div>
            <span>Served</span>
            <strong>{view.served}</strong>
          </div>
        </div>
        <dl>
          {(view.scenario.building.cars.length > 0 || view.unserved > 0) && (
            <Metric label="Unserved calls">{view.unserved}</Metric>
          )}
          <Metric label="Average wait">{seconds(view.mean_ms)}</Metric>
          <Metric label="Median wait">{seconds(view.median_ms)}</Metric>
          <Metric label="P95 wait">{seconds(view.p95_ms)}</Metric>
          <Metric label="Empty travel">{view.empty_floors} fl</Metric>
          {policy !== "last" && (
            <Metric label="Parking travel">
              {view.parking_floors} fl · {view.parking_moves}{" "}
              {view.parking_moves === 1 ? "move" : "moves"}
            </Metric>
          )}
        </dl>
        {!recordedReplay && (
          <div className="editor-row">
            <button onClick={analyze}>Benchmarks</button>
          </div>
        )}
      </section>
      <SensorPanel view={view} cabin={active} />
      <Forecast view={view} />
      <section>
        <h2>
          <ArrowUpDown />
          {view.cars.length > 1 ? "Elevators" : "Elevator"}
        </h2>
        {view.cars.map((c) => (
          <button
            key={c.id}
            className="car-row"
            aria-pressed={selected === c.id}
            onClick={() => select(c.id)}
          >
            <b>{c.id}</b>
            {c.group}
            <span>
              {c.maintenance.status === "draining" ||
              c.maintenance.status === "offline"
                ? maintenanceLabels[c.maintenance.status]
                : c.parking.target !== null
                  ? "parking"
                  : c.car.available
                    ? c.car.state
                    : "Offline"}
            </span>
          </button>
        ))}
        {view.cars.length > 1 && (
          <p className="detail">
            {active.id} · {active.group}
          </p>
        )}
        <dl>
          <Metric label="Last landing">L{car.floor}</Metric>
          <Metric label="Target">
            {car.target === null ? "—" : "L" + car.target}
          </Metric>
          <Metric label={view.sensors ? "Simulated riders" : "Occupancy"}>
            {car.occupancy} / {capacity}
          </Metric>
        </dl>
        <div className="capacity">
          <div style={{ width: (100 * car.occupancy) / capacity + "%" }} />
        </div>
        {policy !== "last" &&
          car.available &&
          active.maintenance.status !== "draining" && (
            <div className="standby">
              <dl>
                <Metric label="Idle parking">{policy}</Metric>
                {parking.target !== null && (
                  <Metric label="Parking target">L{parking.target}</Metric>
                )}
                {parking.deadline_ms !== null && (
                  <Metric label="Next check">
                    {Math.ceil((parking.deadline_ms - view.time_ms) / 1000)} s
                  </Metric>
                )}
              </dl>
              {parking.reason && <p className="detail">{parking.reason}</p>}
            </div>
          )}
        {selected === active.id && (
          <p className="detail">
            {active.id} ·{" "}
            {active.maintenance.status === "offline"
              ? "Unavailable"
              : maintenanceLabels[active.maintenance.status]}{" "}
            · {capacity - car.occupancy} free
          </p>
        )}
      </section>
    </aside>
  );
}

function describe(event: Entry) {
  const level = "L" + event.floor;
  const messages: Record<string, string> = {
    ...maintenanceEvents,
    arrival: "Request at " + level,
    parking_started: "Parking from " + level,
    parking_decision: "Holding at " + level,
    parking_departed: "Empty run to L" + event.target,
    parking_landed: "Empty arrival at " + level,
    parking_cancelled: "Parking cancelled",
    assigned: event.car_id ? "assigned" : "E1 assigned",
    unserved: "Unserved at " + level,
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
    idle: (event.car_id ? "idle at " : "E1 idle at ") + level,
  };
  return (event.car_id ? event.car_id + " · " : "") + messages[event.kind];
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
          const Icon = event.kind.endsWith("departed")
            ? event.target! > event.floor
              ? ArrowUp
              : ArrowDown
            : event.kind.endsWith("landed")
              ? MapPin
              : event.kind.startsWith("parking_")
                ? ArrowUpDown
                : event.kind === "assigned"
                  ? Check
                  : ["boarded", "exited", "arrival"].includes(event.kind)
                    ? UserRound
                    : DoorOpen;
          return (
            <li key={event.seq}>
              <Icon />
              <span>
                {describe(event)}
                {event.reason && <small>{event.reason}</small>}
              </span>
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
    const opener = document.activeElement;
    ref.current?.showModal();
    return () => {
      if (opener instanceof HTMLElement && opener.isConnected) opener.focus();
    };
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
  const [selected, setSelected] = useState<number | string | null>(null);
  const [dialog, setDialog] = useState<
    | "request"
    | "settings"
    | "scenario"
    | "archive"
    | "maintenance"
    | "benchmarks"
    | null
  >(null);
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
  const fleet = view.scenario.building.cars.length > 0;
  const complete = !view.can_play;
  const mode = view.scenario.demand.mode;
  const openDialog = (kind: typeof dialog) => {
    clearError();
    setDialog(kind);
  };
  const close = () => openDialog(null);
  return (
    <main>
      <header>
        <div className="logo" aria-hidden="true">
          <i />
          <i />
          <i />
        </div>
        <h1>FloorCast</h1>
        {recordedReplay && (
          <a href="./" style={{ color: "var(--mint)" }}>
            Compare
          </a>
        )}
        <span className="workspace">
          {recordedReplay
            ? view.scenario.building.name + " · " + view.cars.length + " cars"
            : categories[view.scenario.building.category] + " · " + mode}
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
            <button
              aria-label="Maintenance"
              title="Maintenance"
              onClick={() => openDialog("maintenance")}
            >
              <Wrench />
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
          analyze={() => openDialog("benchmarks")}
          view={view}
          selected={selected}
          select={select}
        />

        <Blueprint {...{ view, selected, select, reduced, orbitSpeed }} />

        <aside className="directory">
          <section>
            <h2>
              <Layers />
              {view.sensors ? "Queue estimates" : "Floors"}
              <span className="floor-total">{view.floors.length}</span>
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
                  {f.staff_only ? " · Staff" : ""}
                  <span
                    className={
                      (
                        view.sensors
                          ? view.sensors.queues[f.number]?.waiting
                          : f.waiting
                      )
                        ? "waiting"
                        : ""
                    }
                    aria-label={
                      view.sensors
                        ? (view.sensors.queues[f.number]?.waiting ??
                            "Unknown") + " estimated waiting"
                        : f.waiting + " waiting"
                    }
                  >
                    <UsersRound />
                    {view.sensors
                      ? (view.sensors.queues[f.number]?.waiting ?? "—")
                      : f.waiting}
                  </span>
                </button>
                {selected === f.number && (
                  <p className="detail">
                    {fleet ? "Fleet" : "E1"} · {f.boarded} boarded · {f.exited}{" "}
                    exited · {f.occupants} estimated occupants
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
        <div className="policy">
          <ListOrdered />
          {fleet ? view.scenario.building.policy : "FCFS"}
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
            onClick={() => openDialog("request")}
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
          <RequestForm
            key={view.revision}
            {...{ view, selected, send, close, disabled, error }}
          />
        </Dialog>
      )}
      {dialog === "benchmarks" && (
        <Dialog title="Benchmarks" wide close={close}>
          <Benchmarks scenario={view.scenario} />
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
      {dialog === "maintenance" && (
        <Dialog title="Maintenance" wide close={close}>
          <MaintenancePanel {...{ view, send, disabled, error }} />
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

createRoot(document.getElementById("root")!).render(
  recordedReplay && !new URLSearchParams(location.search).has("classic") ? (
    <Comparison />
  ) : (
    <App />
  ),
);
