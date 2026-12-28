import { useState } from "react";
import {
  groups,
  type Role,
  type Group,
  type Command,
  type View,
} from "./session";

export function RequestForm({
  view,
  selected,
  send,
  close,
  disabled,
  error,
}: {
  view: View;
  selected: string | number | null;
  send: (command: Command) => Promise<boolean>;
  close: () => void;
  disabled: boolean;
  error: string;
}) {
  const fleet = view.scenario.building.cars.length > 0;
  const capacity = Math.max(...view.cars.map((c) => c.capacity));
  const level =
    typeof selected === "number" &&
    view.floors.some((f) => f.number === selected)
      ? selected
      : view.car.floor;
  const [origin, setOrigin] = useState(level);
  const [destination, setDestination] = useState(() =>
    level === 0
      ? view.floors.toReversed().find((f) => f.number !== 0)!.number
      : 0,
  );
  const [role, setRole] = useState<Role>("passenger");
  const [group, setGroup] = useState<Group | null>(null);
  const [urgent, setUrgent] = useState(false);
  const [load, setLoad] = useState("");
  const [count, setCount] = useState(1);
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
          {view.floors.map((f) => (
            <option key={f.number} value={f.number}>
              L{f.number} · {f.purpose}
              {f.staff_only ? " · Staff" : ""}
            </option>
          ))}
        </select>
      </label>
    );
  }
  return (
    <form
      onSubmit={async (event) => {
        event.preventDefault();
        if (
          await send({
            action: "request",
            origin,
            destination,
            count,
            role,
            group,
            urgent,
            load_kg: load ? Number(load) : null,
          })
        )
          close();
      }}
    >
      {floorSelect("From", origin, setOrigin)}
      {floorSelect("To", destination, setDestination)}
      {capacity > 1 && (
        <label>
          Passengers
          <input
            type="number"
            min="1"
            max={capacity}
            required
            value={Number.isNaN(count) ? "" : count}
            onChange={(event) => setCount(event.target.valueAsNumber)}
          />
        </label>
      )}
      {fleet && (
        <>
          <label>
            Rider
            <select
              value={role}
              onChange={(e) => setRole(e.target.value as Role)}
            >
              <option value="passenger">Passenger</option>
              <option value="staff">Staff</option>
            </select>
          </label>
          <label>
            Group
            <select
              value={group ?? ""}
              onChange={(e) =>
                setGroup((e.target.value || null) as Group | null)
              }
            >
              <option value="">Any eligible</option>
              {groups.map((g) => (
                <option key={g}>{g}</option>
              ))}
            </select>
          </label>
          <label>
            Load (kg)
            <input
              type="number"
              min={1}
              max={10000}
              value={load}
              placeholder={Number.isNaN(count) ? "" : 75 * count + " estimated"}
              onChange={(e) => setLoad(e.target.value)}
            />
          </label>
          <label>
            Urgent pickup
            <input
              type="checkbox"
              checked={urgent}
              onChange={(e) => setUrgent(e.target.checked)}
            />
          </label>
        </>
      )}
      {origin === destination && (
        <p role="alert">Choose two different floors.</p>
      )}
      {error && <p role="alert">{error}</p>}
      <button className="primary" disabled={disabled || origin === destination}>
        Add request
      </button>
    </form>
  );
}
