import { useState } from "react";

type Call = {
  id: string;
  time_ms: number;
  origin: number;
  destination: number;
  count: number;
  car: string | null;
  group: string | null;
  role: string;
  wait_ms: number | null;
  reason: string;
  urgent: boolean;
  portions?: {
    car: string;
    group: string;
    count: number;
    wait_ms: number;
    reason?: string;
  }[];
  unserved_people?: number;
};
type Stats = Record<string, number | null>;
export type Run = {
  effective?: {
    dispatch: string;
    engine: string;
    sweep_to_terminal: boolean;
    parking: string;
    sensors: boolean;
    lobby: boolean;
  };
  seed: number;
  policy: string;
  events: string;
  metrics: Stats;
  cars: Record<string, Stats>;
  calls: Call[];
  peak_queue: Record<string, number>;
  minutes: {
    minute: number;
    split: string;
    rate: number | null;
    calls: number;
    status: string;
  }[];
  parking: { time_ms: number; car: string; reason: string }[];
};
export const fmt = (v: number | null) =>
  v === null ? "—" : v.toLocaleString("en-US", { maximumFractionDigits: 2 });
export const seconds = (v: number | null) => fmt(v === null ? null : v / 1000);

function Bars({ values }: { values: Record<string, number> }) {
  const max = Math.max(1, ...Object.values(values));
  return (
    <div className="bars">
      {Object.entries(values).map(([k, n]) => (
        <div key={k} title={k + " · " + fmt(n)}>
          <span>{k}</span>
          <meter min={0} max={max} value={n} aria-label={k} />
          {fmt(n)}
        </div>
      ))}
    </div>
  );
}

export function Inspect({ run: r, start }: { run: Run; start: string }) {
  const [filters, set] = useState<Record<string, string>>({});
  const [by, group] = useState("Origin");
  const date = (ms: number) =>
    new Date(Date.parse(start + "Z") + ms).toISOString();
  const fields = (c: Call): Record<string, string> => ({
    Elevator: c.car ?? "Unserved",
    Group: c.car === null ? "Unserved" : (c.group ?? "Any"),
    Origin: String(c.origin),
    Role: c.role,
    Date: date(c.time_ms).slice(0, 10),
  });
  const rows = r.calls.flatMap((call) => {
    if (!call.portions) return [{ ...call, part: 0 }];
    const served = call.portions.map((portion, index) => ({
      ...call,
      ...portion,
      part: index,
      reason:
        portion.reason ??
        (call.portions?.length === 1 && !call.unserved_people
          ? call.reason
          : "Assignment detail unavailable in this report"),
    }));
    return call.unserved_people
      ? [
          ...served,
          {
            ...call,
            part: served.length,
            car: null,
            wait_ms: null,
            count: call.unserved_people,
          },
        ]
      : served;
  });
  const calls = rows.filter((c) => {
    const time = date(c.time_ms).slice(11, 16);
    return Object.entries(filters).every(
      ([k, v]) =>
        !v ||
        (k === "From"
          ? time >= v
          : k === "Through"
            ? time <= v
            : fields(c)[k] === v),
    );
  });
  const parents = new Set(calls.map((c) => c.id)).size;
  const people = calls.reduce((sum, c) => sum + c.count, 0);
  const portions = calls.filter((c) => c.car !== null).length;
  const unserved = calls.reduce(
    (sum, c) => sum + (c.car === null ? c.count : 0),
    0,
  );
  const values: Record<string, number> = {};
  for (const c of calls) {
    const d = date(c.time_ms);
    const monday = new Date(d);
    monday.setUTCDate(monday.getUTCDate() - ((monday.getUTCDay() + 6) % 7));
    const key = (
      {
        ...fields(c),
        Hour: d.slice(0, 13).replace("T", " ") + ":00",
        Week: monday.toISOString().slice(0, 10),
        Route: c.origin + " → " + c.destination,
        Wait:
          c.wait_ms === null
            ? "Unserved"
            : Math.floor(c.wait_ms / 10000) * 10 +
              "–<" +
              (Math.floor(c.wait_ms / 10000) * 10 + 10) +
              " s",
      } as Record<string, string>
    )[by];
    values[key] = (values[key] ?? 0) + c.count;
  }
  const destinations = [...new Set(calls.map((c) => c.destination))].sort(
    (a, b) => a - b,
  );
  let total = 0;
  return (
    <>
      <details open>
        <summary>
          Passenger demand · {parents} test call{parents === 1 ? "" : "s"} ·{" "}
          {people} {people === 1 ? "person" : "people"} · {portions} served
          portion{portions === 1 ? "" : "s"} · {unserved} unserved
        </summary>
        <div className="editor-grid">
          {[
            "Elevator",
            "Group",
            "Origin",
            "Role",
            "Date",
            "From",
            "Through",
            "Breakdown",
          ].map((k) => (
            <label key={k}>
              {k}
              {k === "From" || k === "Through" ? (
                <input
                  type="time"
                  onChange={(e) => set({ ...filters, [k]: e.target.value })}
                />
              ) : k === "Breakdown" ? (
                <select value={by} onChange={(e) => group(e.target.value)}>
                  {[
                    "Origin",
                    "Route",
                    "Hour",
                    "Date",
                    "Week",
                    "Role",
                    "Group",
                    "Wait",
                  ].map((v) => (
                    <option key={v}>{v}</option>
                  ))}
                </select>
              ) : (
                <select
                  onChange={(e) => set({ ...filters, [k]: e.target.value })}
                >
                  <option value="">All</option>
                  {[...new Set(rows.map((c) => fields(c)[k]))].map((v) => (
                    <option key={v}>{v}</option>
                  ))}
                </select>
              )}
            </label>
          ))}
        </div>
        <p>People by {by.toLowerCase()} · simulation local time</p>
        <Bars values={values} />
        {by === "Route" && (
          <div className="scroll">
            <table>
              <caption>Origin ↓ / destination →</caption>
              <thead>
                <tr>
                  <th>Floor</th>
                  {destinations.map((n) => (
                    <th key={n}>{n}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {[...new Set(calls.map((c) => c.origin))]
                  .sort((a, b) => a - b)
                  .map((n) => (
                    <tr key={n}>
                      <th>{n}</th>
                      {destinations.map((m) => (
                        <td key={m}>{values[n + " → " + m] ?? 0}</td>
                      ))}
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
        )}
        <div className="scroll">
          {calls.map((c) => (
            <p key={c.id + ":" + c.part}>
              <b>
                {c.id} · {date(c.time_ms).slice(11, 19)} · {c.count} × {c.role}{" "}
                {c.urgent ? "· urgent" : ""} · L{c.origin} → L{c.destination} ·{" "}
                {c.car ?? "Unserved"} · {seconds(c.wait_ms)} s
              </b>
              <br />
              {c.reason}
            </p>
          ))}
        </div>
      </details>
      <details>
        <summary>Fleet & peak queues · entire test window</summary>
        {Object.entries(r.cars).map(([id, c]) => (
          <p key={id}>
            {id} · {fmt(100 * Number(c.utilization))}% busy ·{" "}
            {fmt(100 * Number(c.rider_utilization))}% capacity used ·{" "}
            {seconds(c.downtime_ms)} s offline · {c.travel_floors} floors
          </p>
        ))}
        <Bars values={r.peak_queue} />
      </details>
      <details>
        <summary>Forecast & learning · calls per minute</summary>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {[
                  "Min",
                  "Split",
                  "Model",
                  "Predicted",
                  "Actual",
                  "Error",
                  "Total calls",
                ].map((k) => (
                  <th key={k}>{k}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {r.minutes.map((m) => (
                <tr key={m.minute}>
                  <td>{m.minute}</td>
                  <td>{m.split}</td>
                  <td>{m.status}</td>
                  <td>{fmt(m.rate)}</td>
                  <td>{m.calls}</td>
                  <td>{m.rate === null ? "—" : fmt(m.rate - m.calls)}</td>
                  <td>{(total += m.calls)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
      <details>
        <summary>Parking decisions · {r.parking.length}</summary>
        <div className="scroll">
          {r.parking.map((p, i) => (
            <p key={i}>
              {seconds(p.time_ms)} s · {p.car} · {p.reason}
            </p>
          ))}
        </div>
      </details>
      <details>
        <summary>All run metrics</summary>
        <dl>
          {Object.entries(r.metrics).map(([k, v]) => (
            <div key={k}>
              <dt>{k.replaceAll("_", " ")}</dt>
              <dd>{fmt(v)}</dd>
            </div>
          ))}
        </dl>
      </details>
    </>
  );
}
