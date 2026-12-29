import { useState } from "react";
import { Numeric } from "./Numeric";
import type { Command, FaultSignal, MaintenanceControl, View } from "./session";

const diagnostics: Record<
  FaultSignal,
  [label: string, unit: string, example: number]
> = {
  heartbeat: ["Heartbeat", "Age (ms)", 6000],
  travel: ["Travel duration", "Overrun (ms)", 3000],
  door: ["Door operation", "Overrun (ms)", 1500],
  floor: ["Floor position", "Reported floor", 99],
  sensor_link: [
    "Cabin sensor link",
    "Link value (0 disconnected, 1 connected)",
    0,
  ],
  occupancy: ["Cabin occupancy", "Reported riders", -1],
  inactivity: ["Command progress", "Time since progress (ms)", 11000],
  load: ["Cabin load", "Reported load (kg)", -1],
};

export const maintenanceLabels = {
  in_service: "In service",
  scheduled: "Scheduled",
  draining: "Withdrawing",
  offline: "Offline",
};

export const maintenanceEvents: Record<string, string> = {
  maintenance_scheduled: "Maintenance scheduled",
  maintenance_withdrawal: "Service withdrawal",
  maintenance_started: "Maintenance started",
  maintenance_restore_blocked: "Restoration blocked",
  maintenance_ended: "Returned to service",
  maintenance_cancelled: "Schedule cancelled",
  pickup_released: "Pickup released",
  fault_suspected: "Fault suspected",
  fault_confirmed: "Fault confirmed",
  fault_cleared: "Fault cleared",
  diagnostic_normal: "Diagnostic normal",
  hall_feed_unavailable: "Hall-call feed unavailable",
  hall_feed_restored: "Hall-call feed restored",
};

function stamp(ms: number) {
  return (ms / 1000).toLocaleString("en", { maximumFractionDigits: 3 }) + " s";
}

export function MaintenancePanel({
  view,
  send,
  disabled,
  error,
}: {
  view: View;
  send: (command: Command) => Promise<boolean>;
  disabled: boolean;
  error: string;
}) {
  const [selected, setSelected] = useState(view.cars[0].id);
  const [reason, setReason] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [signal, setSignal] = useState<FaultSignal>("heartbeat");
  const [reading, setReading] = useState(diagnostics.heartbeat[2]);
  const [reference, setReference] = useState("");
  const cabin = view.cars.find((car) => car.id === selected) ?? view.cars[0];
  const state = cabin.maintenance;
  const faults = Object.entries(state.faults);
  const unit = diagnostics[signal][1];
  const submit = (maintenance: MaintenanceControl) =>
    send({ action: "maintenance", maintenance });
  const restoreDisabled =
    disabled || (state.confirmed_fault && faults.length > 0);

  return (
    <div className="scenario-editor maintenance-panel">
      <fieldset>
        <legend>Elevator availability</legend>
        <div className="editor-grid">
          <label>
            Service elevator
            <select
              value={cabin.id}
              onChange={(event) => setSelected(event.target.value)}
            >
              {view.cars.map((car) => (
                <option key={car.id} value={car.id}>
                  {car.id} · {maintenanceLabels[car.maintenance.status]}
                </option>
              ))}
            </select>
          </label>
          <div className="maintenance-state" aria-live="polite">
            <strong>{maintenanceLabels[state.status]}</strong>
            <p className="detail">
              Since {stamp(state.since_ms)}
              {state.reason && " · " + state.reason}
            </p>
            {state.status === "scheduled" && state.start_ms !== null && (
              <p className="detail">Starts at {stamp(state.start_ms)}</p>
            )}
            {state.end_ms !== null && (
              <p className="detail">Ends at {stamp(state.end_ms)}</p>
            )}
          </div>
        </div>
        {state.status === "in_service" && (
          <form
            onSubmit={(event) => {
              event.preventDefault();
              void submit({
                kind: "withdraw",
                car_id: cabin.id,
                reason,
                start_ms: start.trim()
                  ? Math.round(Number(start) * 1000)
                  : null,
                end_ms: end.trim() ? Math.round(Number(end) * 1000) : null,
              });
            }}
          >
            <div className="editor-grid">
              <label>
                Maintenance reason
                <input
                  required
                  maxLength={120}
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                />
              </label>
              <label>
                Start at simulated second
                <input
                  type="number"
                  min={0}
                  step={0.001}
                  placeholder="Now"
                  value={start}
                  onChange={(e) => setStart(e.target.value)}
                />
              </label>
              <label>
                End at simulated second
                <input
                  type="number"
                  min={0}
                  step={0.001}
                  placeholder="Until restored"
                  value={end}
                  onChange={(e) => setEnd(e.target.value)}
                />
              </label>
            </div>
            <div className="editor-row">
              <button type="submit" disabled={disabled || !reason.trim()}>
                {start.trim() ? "Schedule maintenance" : "Withdraw elevator"}
              </button>
              {faults.length > 0 && (
                <button
                  type="button"
                  disabled={disabled}
                  onClick={() =>
                    void submit({
                      kind: "withdraw",
                      car_id: cabin.id,
                      confirm_fault: true,
                      reason:
                        reason.trim() || "Operator confirmed diagnostic alert",
                    })
                  }
                >
                  Confirm fault and withdraw
                </button>
              )}
            </div>
          </form>
        )}
        {state.status === "draining" && (
          <p className="detail">
            Finishing committed travel and door operations.
          </p>
        )}
        {(state.status === "scheduled" || state.status === "offline") && (
          <div className="editor-row">
            <button
              type="button"
              disabled={restoreDisabled}
              onClick={() => void submit({ kind: "restore", car_id: cabin.id })}
            >
              {state.status === "scheduled"
                ? "Cancel maintenance schedule"
                : "Restore elevator"}
            </button>
            {state.confirmed_fault && faults.length > 0 && (
              <p className="detail">
                Clear the diagnostic alerts before restoring service.
              </p>
            )}
          </div>
        )}
      </fieldset>
      <fieldset>
        <legend>Simulated diagnostics</legend>
        {!!faults.length && (
          <ul aria-label="Active diagnostic alerts">
            {faults.map(([kind, detail]) => (
              <li key={kind}>
                {diagnostics[kind as FaultSignal][0]} · {detail}
              </li>
            ))}
          </ul>
        )}
        <form
          onSubmit={(event) => {
            event.preventDefault();
            void submit({
              kind: "diagnostic",
              car_id: cabin.id,
              signal,
              reading,
              ...(signal === "occupancy" && reference !== ""
                ? { reference_count: Number(reference) }
                : {}),
            });
          }}
        >
          <div className="editor-grid">
            <label>
              Diagnostic signal
              <select
                value={signal}
                onChange={(event) => {
                  const next = event.target.value as FaultSignal;
                  setSignal(next);
                  setReading(diagnostics[next][2]);
                }}
              >
                {Object.entries(diagnostics).map(([key, [label]]) => (
                  <option key={key} value={key}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
            <Numeric
              label={unit}
              value={reading}
              change={setReading}
              min={-3600000}
              max={3600000}
              step={0.001}
            />
            {signal === "occupancy" && (
              <label>
                Reference rider count
                <input
                  type="number"
                  min={0}
                  max={cabin.capacity}
                  step={1}
                  placeholder="Optional"
                  value={reference}
                  onChange={(e) => setReference(e.target.value)}
                />
              </label>
            )}
          </div>
          <div className="editor-row">
            <button type="submit" disabled={disabled}>
              Submit reading
            </button>
          </div>
        </form>
      </fieldset>
      <fieldset>
        <legend>Hall-call observation</legend>
        <p className="detail">
          {view.maintenance.feed_online ? "Feed available" : "Feed unavailable"}{" "}
          · {view.maintenance.censored_minutes} incomplete minutes excluded
        </p>
        <div className="editor-row">
          <button
            disabled={disabled}
            onClick={() =>
              void submit({
                kind: "coverage",
                online: !view.maintenance.feed_online,
              })
            }
          >
            {view.maintenance.feed_online
              ? "Simulate feed outage"
              : "Restore hall-call feed"}
          </button>
        </div>
      </fieldset>
      {!!view.maintenance.events.length && (
        <section aria-label="Maintenance history">
          <h3>Maintenance history</h3>
          <ol className="maintenance-history">
            {view.maintenance.events.toReversed().map((event) => (
              <li key={event.seq}>
                <time>{stamp(event.time_ms)}</time>
                <span>
                  {event.car_id && event.car_id + " · "}
                  {maintenanceEvents[event.kind]}
                  {event.reason && <small>{event.reason}</small>}
                </span>
              </li>
            ))}
          </ol>
        </section>
      )}
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
