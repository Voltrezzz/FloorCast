import { useEffect, useState } from "react";
import { categories, type Scenario } from "./session";

import { Inspect, fmt, seconds, type Run } from "./RunDetails";

type Difference = {
  delta: number | null;
  pairs: number;
  ci95: number[] | null;
};
const metricLabels = {
  wait_ms: "Mean wait (ms)",
  p95_ms: "P95 wait (ms)",
  journey_ms: "Mean journey (ms)",
  worst_origin_ms: "Worst origin mean wait (ms)",
  starvation: "People at or above wait threshold",
  unserved_people: "Unserved people",
  waiting_at_cutoff: "Waiting at cutoff",
  onboard_at_cutoff: "On board at cutoff",
  unresolved_at_cutoff: "Unresolved at cutoff",
  window_throughput: "Window exits (people/h)",
  throughput: "Throughput including drain (people/h)",
  empty_floors: "Empty travel (floors)",
  occupied_floors: "Occupied travel (floors)",
  energy_proxy: "Energy proxy (floor equivalents)",
  forecast_mae: "Forecast MAE (calls/min)",
  forecast_rmse: "Forecast RMSE (calls/min)",
};
type Metric = keyof typeof metricLabels;
const metrics = Object.keys(metricLabels) as Metric[];
type Comparison = Record<Metric, Difference>;
type Report = {
  manifest: {
    version: number;
    scenario: Scenario;
    policies: string[];
    seeds: number[];
    withdrawal: unknown;
  };
  runs: Run[];
  healthy: Run[];
  comparisons: (Comparison & { policy: string; changed?: string[] })[];
  maintenance_effect: Comparison | null;
  timing: { mean_dispatch_us: number | null }[];
};
type Entry = { id: number; building: string; recorded_at: string };
const policies = [
  "nearest",
  "fcfs",
  "collective",
  "look",
  "scan",
  "directional",
  "group",
  "lobby",
  "immediate",
  "fixed",
  "adaptive",
  "congestion",
  "horizon",
];
const path = "/api/experiments";
async function request(url: string, body?: unknown) {
  const res = await fetch(
    url,
    body
      ? {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "Idempotency-Key": crypto.randomUUID(),
          },
          body: JSON.stringify(body),
        }
      : undefined,
  );
  const data = await res.json();
  if (!res.ok)
    throw Error(Array.isArray(data.detail) ? data.detail[0].msg : data.detail);
  return data;
}

function Results({ data: d }: { data: Report }) {
  const [index, select] = useState(0);
  const [metric, choose] = useState<Metric>("wait_ms");
  const runs = [...d.runs, ...d.healthy];
  const r = runs[index];
  const label = (i: number) =>
    runs[i].policy +
    " · " +
    runs[i].seed +
    (i >= d.runs.length ? " · healthy" : "");
  function difference(name: string, stats: Comparison, changed?: string[]) {
    const m = stats[metric];
    return (
      <tr key={name}>
        <th>
          {name}
          {changed && (
            <div className="detail">
              {changed.length
                ? "Changed · " +
                  changed.map((key) => key.replaceAll("_", " ")).join(", ")
                : "Same settings"}
            </div>
          )}
        </th>
        <td>{fmt(m.delta)}</td>
        <td>{m.ci95?.map(fmt).join(" to ") ?? "—"}</td>
        <td>
          {m.pairs} / {d.manifest.seeds.length}
        </td>
      </tr>
    );
  }
  return (
    <>
      <h3>{d.manifest.scenario.building.name} · simulated results</h3>
      <label>
        Paired change from {d.manifest.policies[0]}
        <select
          value={metric}
          onChange={(e) => choose(e.target.value as Metric)}
        >
          {metrics
            .filter(
              (k) =>
                k in d.comparisons[0] &&
                (k !== "starvation" || d.manifest.version >= 5),
            )
            .map((k) => (
              <option key={k} value={k}>
                {metricLabels[k]}
              </option>
            ))}
        </select>
      </label>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Policy</th>
              <th>Mean Δ</th>
              <th>95% interval</th>
              <th>Pairs</th>
            </tr>
          </thead>
          <tbody>
            {d.comparisons.map((c) => difference(c.policy, c, c.changed))}
            {d.maintenance_effect &&
              difference(
                "Withdrawal vs healthy · " + d.manifest.policies.at(-1),
                d.maintenance_effect,
              )}
          </tbody>
        </table>
      </div>
      <p>
        Positive means higher. Wait, journey and long-wait comparisons require
        equal served counts for each call. Pairs show usable seeds out of all
        seeds. A parking-only comparison changes just parking. Intervals need at
        least two seeds. Energy is a travel proxy.
      </p>
      <div className="scroll">
        <table>
          <thead>
            <tr>
              {[
                "Run · seed",
                "Wait (s)",
                "P95 (s)",
                "Unserved people",
                "Empty floors",
                "Energy proxy",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {runs.map(({ metrics: m }, i) => (
              <tr key={i}>
                <th>
                  <button aria-pressed={i === index} onClick={() => select(i)}>
                    {label(i)}
                  </button>
                </th>
                <td>{seconds(m.wait_ms)}</td>
                <td>{seconds(m.p95_ms)}</td>
                <td>{m.unserved_people}</td>
                <td>{m.empty_floors}</td>
                <td>{fmt(m.energy_proxy)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <h3>{label(index)}</h3>
      {d.manifest.version >= 5 && (
        <p>
          At cutoff · {r.metrics.waiting_at_cutoff} waiting ·{" "}
          {r.metrics.onboard_at_cutoff} on board. Occupied travel ·{" "}
          {r.metrics.occupied_floors} floors including drain.
        </p>
      )}
      {r.effective && (
        <p>
          Configured dispatch · {r.effective.dispatch} ·{" "}
          {r.effective.engine === "collective"
            ? "Shared cabin"
            : "One party per trip"}
          {r.effective.sweep_to_terminal && " · Terminal sweep"} · Parking ·{" "}
          {r.effective.parking} · Sensors ·{" "}
          {r.effective.sensors
            ? r.effective.lobby
              ? "On with lobby"
              : "On without lobby"
            : "Off"}
          {r.effective.sensors &&
            " · Missing telemetry can trigger priority and car ID fallback."}
        </p>
      )}
      <p>
        Mean dispatch time · {fmt(d.timing[index].mean_dispatch_us)} μs on this
        host
      </p>
      <Inspect
        key={index}
        run={r}
        start={d.manifest.scenario.demand.starts_at}
      />
    </>
  );
}

export function Benchmarks({ scenario }: { scenario: Scenario }) {
  const [building, setBuilding] = useState("hospital");
  const [engine, setEngine] = useState("");
  const [seeds, setSeeds] = useState("17,42,91");
  const [selected, setSelected] = useState(["nearest", "group", "adaptive"]);
  const [train, setTrain] = useState(5),
    [validation, setValidation] = useState(5);
  const [maintenance, setMaintenance] = useState(false);
  const [history, setHistory] = useState<Entry[]>([]);
  const [study, setStudy] = useState<(Report & { id: number }) | null>(null);
  const [busy, setBusy] = useState(false),
    [message, setMessage] = useState("");
  useEffect(() => {
    request(path)
      .then(setHistory)
      .catch((e) => setMessage(String(e)));
  }, []);
  async function load(id?: number, replay = false) {
    setBusy(true);
    setMessage("");
    try {
      if (id) {
        setStudy({ ...(await request(path + "/" + id)), id });
        return;
      }
      let body;
      if (replay) body = study?.manifest;
      else {
        if (!/^\d+(,\s*\d+)*$/.test(seeds.trim()))
          throw Error("Enter comma-separated integer seeds");
        const s =
          building === "current"
            ? scenario
            : await request("/api/presets/" + building);
        const third = s.demand.minutes * 20000;
        body = {
          version: 5,
          scenario: engine ? { ...s, building: { ...s.building, engine } } : s,
          seeds: seeds.split(",").map(Number),
          policies: selected,
          train_minutes: train,
          validation_minutes: validation,
          withdrawal: maintenance
            ? {
                car_id: "E1",
                start_ms: third,
                end_ms: third * 2,
                reason: "Benchmark service",
              }
            : null,
        };
      }
      const result = await request(path, body);
      if (replay && study) {
        const matches = [
          "runs",
          "healthy",
          "comparisons",
          "maintenance_effect",
        ].every(
          (k) =>
            JSON.stringify(result[k]) ===
            JSON.stringify(study[k as keyof Report]),
        );
        setMessage(
          matches ? "Replay verified" : "Replay differs from the saved report",
        );
      }
      setStudy(result);
      setHistory(await request(path));
    } catch (e) {
      setMessage(String(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="scenario-editor studies">
      <fieldset disabled={busy}>
        <legend>Paired simulation</legend>
        <div className="editor-grid">
          <label>
            Building
            <select
              value={building}
              onChange={(e) => setBuilding(e.target.value)}
            >
              <option value="current">Current configuration</option>
              {Object.entries(categories).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </label>
          <label>
            Group and parking cabin service
            <select value={engine} onChange={(e) => setEngine(e.target.value)}>
              <option value="">Use building setting</option>
              <option value="legacy">One party per trip</option>
              <option value="collective">Shared cabin</option>
            </select>
          </label>
          <label>
            Seeds
            <input value={seeds} onChange={(e) => setSeeds(e.target.value)} />
          </label>
          <label>
            Train (min)
            <input
              type="number"
              min={0}
              value={train}
              onChange={(e) => setTrain(+e.target.value)}
            />
          </label>
          <label>
            Validate (min)
            <input
              type="number"
              min={0}
              value={validation}
              onChange={(e) => setValidation(+e.target.value)}
            />
          </label>
        </div>
        <div className="editor-row checks">
          {policies.map((p) => (
            <label key={p}>
              <input
                type="checkbox"
                checked={selected.includes(p)}
                onChange={(e) =>
                  setSelected(
                    e.target.checked
                      ? [...selected, p]
                      : selected.filter((k) => k !== p),
                  )
                }
              />
              {p}
            </label>
          ))}
        </div>
        <label className="editor-row">
          <input
            type="checkbox"
            checked={maintenance}
            onChange={(e) => setMaintenance(e.target.checked)}
          />{" "}
          Withdraw E1 during the middle third
        </label>
        <p>
          Baseline · {selected[0] ?? "Choose policies"}. Use fresh automatic or
          hybrid demand. Congestion enables sensors for all runs. Collective,
          LOOK and SCAN use shared cabins. FCFS, nearest and directional serve
          one party per trip.
        </p>
        <div className="editor-row">
          <button disabled={selected.length < 2} onClick={() => load()}>
            Run comparison
          </button>
        </div>
        <label>
          Saved experiments
          <select
            value={study?.id ?? ""}
            onChange={(e) => load(+e.target.value)}
          >
            <option disabled value="">
              Choose a report
            </option>
            {history.map((h) => (
              <option key={h.id} value={h.id}>
                #{h.id} · {h.building} · {h.recorded_at}
              </option>
            ))}
          </select>
        </label>
      </fieldset>
      {busy ? <p role="status">Simulating…</p> : <p role="status">{message}</p>}
      {study && (
        <>
          <div className="editor-row">
            <button disabled={busy} onClick={() => load(undefined, true)}>
              Replay manifest
            </button>
            <a
              href={path + "/" + study.id}
              download={"experiment-" + study.id + ".json"}
            >
              Report & manifest JSON
            </a>
            <a href={path + "/" + study.id + "?format=csv"}>Metrics CSV</a>
          </div>
          <Results key={study.id} data={study} />
        </>
      )}
    </div>
  );
}
