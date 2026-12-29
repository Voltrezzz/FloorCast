import { useEffect, useState } from "react";
import { ChartNoAxesCombined } from "lucide-react";
import type { Learning, View } from "./session";
import { Numeric } from "./Numeric";

const status = {
  cold: "Awaiting calls",
  prior: "Prior only",
  learning: "Learning",
  ready: "Ready",
  drift: "Shift detected",
};
const rate = (n: number | null) => (n === null ? "—" : n.toFixed(2));
const percent = (n: number | null) =>
  n === null ? "—" : (100 * n).toFixed(1) + "%";

export function Forecast({ view }: { view: View }) {
  const model = view.forecast;
  const { scores } = model;
  const manual = view.scenario.demand.mode === "manual";
  return (
    <section className="forecast" aria-label="Demand forecast">
      <h2>
        <ChartNoAxesCombined />
        Demand forecast
      </h2>
      <div className="forecast-status">
        <strong data-status={model.status}>{status[model.status]}</strong>
        <span>
          {model.observed_calls} {model.observed_calls === 1 ? "call" : "calls"}
        </span>
      </div>
      <dl>
        <div className="metric">
          <dt>Calls / min</dt>
          <dd>{rate(model.calls_per_minute)}</dd>
        </div>
        <div className="metric">
          <dt>Est. riders / min</dt>
          <dd>{rate(model.passengers_per_minute)}</dd>
        </div>
      </dl>
      <p className="detail">Next pickup · probability</p>
      {model.floors[0].probability === null ? (
        <p className="detail">No origin evidence yet.</p>
      ) : (
        model.floors.toReversed().map((f) => (
          <div className="probability" key={f.number}>
            <span>L{f.number}</span>
            <div>
              <div style={{ width: 100 * f.probability! + "%" }} />
            </div>
            <span>{percent(f.probability)}</span>
          </div>
        ))
      )}
      <details>
        <summary>Model evidence</summary>
        <p className="detail">
          {model.version} ·{" "}
          {model.fallback
            ? "Conventional fallback"
            : ["last", "lobby"].includes(view.scenario.parking.policy)
              ? "Advisory only"
              : "Used for idle parking"}
        </p>
        {manual ? (
          <p className="detail">
            Manual calls update origins. Choose automatic or hybrid demand to
            learn rates.
          </p>
        ) : (
          <p className="detail">
            Rates use complete minutes. Rider estimates use the mean size of
            boarded parties.
          </p>
        )}
        {(!view.maintenance.feed_online ||
          view.maintenance.censored_minutes > 0) && (
          <p className="detail">
            {view.maintenance.feed_online
              ? "Feed restored"
              : "Hall-call feed unavailable"}{" "}
            · {view.maintenance.censored_minutes} incomplete minutes excluded.
          </p>
        )}
        <dl>
          <div className="metric">
            <dt>Observed minutes</dt>
            <dd>{model.minutes}</dd>
          </div>
          <div className="metric">
            <dt>Imported calls</dt>
            <dd>{model.historical_calls}</dd>
          </div>
          <div className="metric">
            <dt>Boarded parties</dt>
            <dd>{model.boarded_parties}</dd>
          </div>
          <div className="metric">
            <dt>Detected shifts</dt>
            <dd>{model.shifts}</dd>
          </div>
          <div className="metric">
            <dt>Next minute · SD</dt>
            <dd>{rate(model.count_sd)}</dd>
          </div>
          <div className="metric">
            <dt>Call MAE</dt>
            <dd>{rate(scores.mae)}</dd>
          </div>
          <div className="metric">
            <dt>Calibration error</dt>
            <dd>{percent(scores.calibration_error)}</dd>
          </div>
        </dl>
        <p className="detail">
          Scored before updates over {scores.minutes} minutes and {scores.calls}{" "}
          calls. Lower error is better.
        </p>
        {model.floors[0].sd !== null && (
          <>
            <p className="detail">
              Origin uncertainty · posterior standard deviation in percentage
              points
            </p>
            <div className="uncertainty">
              {model.floors.map((f) => (
                <span key={f.number}>
                  L{f.number} · {(f.sd! * 100).toFixed(1)}
                </span>
              ))}
            </div>
          </>
        )}
      </details>
    </section>
  );
}

type Dataset = {
  id: number;
  version: number;
  source: string;
  archived_at: string | null;
};

export function LearningEditor({
  settings,
  change,
}: {
  settings: Learning;
  change: (patch: Partial<Learning>) => void;
}) {
  const [datasets, setDatasets] = useState<Dataset[]>([]);
  const [error, setError] = useState(false);
  const { history } = settings;
  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/datasets", { signal: controller.signal })
      .then((response) => {
        if (!response.ok) throw new Error();
        return response.json();
      })
      .then(setDatasets)
      .catch(() => {
        if (!controller.signal.aborted) setError(true);
      });
    return () => controller.abort();
  }, []);
  const selected = history ? history.dataset_id + "-" + history.version : "";
  const options = datasets.filter((d) => !d.archived_at);
  return (
    <fieldset>
      <legend>Demand learning</legend>
      <div className="editor-grid">
        <label>
          Forecast method
          <select
            value={settings.version ?? "demand-v1"}
            onChange={(e) => {
              const version = e.target.value as Learning["version"];
              change({
                version,
                half_life_minutes: version === "demand-v2" ? 40320 : 30,
              });
            }}
          >
            <option value="demand-v1">Original · hourly</option>
            <option value="demand-v2">Recurring · 5 minutes</option>
          </select>
        </label>
        <label>
          Cold start
          <select
            value={settings.cold_start}
            onChange={(e) =>
              change({ cold_start: e.target.value as Learning["cold_start"] })
            }
          >
            <option value="pure">Pure · no building prior</option>
            <option value="prior">Building category prior</option>
          </select>
        </label>
        <Numeric
          label="Half-life (min)"
          min={1}
          max={settings.version === "demand-v2" ? 40320 : 1440}
          value={settings.half_life_minutes}
          change={(half_life_minutes) => change({ half_life_minutes })}
        />
        {settings.cold_start === "prior" && (
          <>
            <Numeric
              label="Prior calls per hour"
              min={0.1}
              max={6000}
              step="any"
              value={settings.prior_calls_hour}
              change={(prior_calls_hour) => change({ prior_calls_hour })}
            />
            <Numeric
              label="Prior strength (calls)"
              min={0.1}
              max={100}
              step="any"
              value={settings.prior_strength}
              change={(prior_strength) => change({ prior_strength })}
            />
          </>
        )}
      </div>
      <p>
        Prior strength sets how many calls the initial assumptions represent.
        After one half-life, earlier observations carry half their weight.
      </p>
      <div className="editor-grid">
        <label>
          Historical origins
          <select
            value={selected}
            onChange={(e) => {
              const [id, version] = e.target.value.split("-").map(Number);
              change({
                history: id
                  ? {
                      dataset_id: id,
                      version,
                      timezone: history?.timezone ?? "UTC",
                    }
                  : null,
              });
            }}
          >
            <option value="">No import</option>
            {history &&
              !options.some(
                (d) =>
                  d.id === history.dataset_id && d.version === history.version,
              ) && (
                <option value={selected}>
                  Saved dataset {history.dataset_id} · v{history.version}
                </option>
              )}
            {options.map((d) => (
              <option key={d.id} value={d.id + "-" + d.version}>
                {d.source} · v{d.version}
              </option>
            ))}
          </select>
        </label>
        {history && (
          <label>
            Building time zone
            <input
              required
              maxLength={48}
              value={history.timezone}
              onChange={(e) =>
                change({ history: { ...history, timezone: e.target.value } })
              }
            />
          </label>
        )}
      </div>
      {error && <p role="alert">Could not list imported datasets.</p>}
      {history && (
        <p>
          Use the same building and floors. Only calls before the start time in
          this time zone inform pickup locations. Gaps in imports never count as
          idle minutes.
        </p>
      )}
    </fieldset>
  );
}
