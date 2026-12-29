import { useEffect, useState } from "react";

type Run = {
  id: number;
  revision: number;
  state: string;
  time_ms: number;
  event_count: number;
  has_forecast: number;
};
type Dataset = {
  id: number;
  source: string;
  revision: number;
  version: number;
  row_count: number;
  archived_at: string | null;
};
type History = { scenarios: { revision: number; name: string }[]; runs: Run[] };
type Row = Record<string, string | number | null>;
type Preview = {
  token: string;
  added: number;
  duplicates: number;
  error_count: number;
  rows: Row[];
  errors: { row: number; message: string }[];
};

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  if (options?.method === "POST") {
    const headers = new Headers(options.headers);
    headers.set("Idempotency-Key", crypto.randomUUID());
    options = { ...options, headers };
  }
  const response = await fetch(url, options);
  if (!response.ok) {
    const body = await response.json();
    throw new Error(
      typeof body.detail === "string"
        ? body.detail
        : "The archive could not process this request.",
    );
  }
  return response.json();
}

function message(error: unknown) {
  return error instanceof Error ? error.message : "Unable to read the archive.";
}

function Entries({
  rows,
  columns,
  label,
}: {
  rows: Row[];
  columns: [string, string][];
  label: string;
}) {
  if (!rows.length) return <p>No matching entries.</p>;
  return (
    <div
      className="archive-table"
      tabIndex={0}
      role="region"
      aria-label={label}
    >
      <table>
        <thead>
          <tr>
            {columns.map(([key, title]) => (
              <th key={key} scope="col">
                {title}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={row.observation_id ?? row.seq ?? index}>
              {columns.map(([key]) => (
                <td key={key}>{row[key] ?? "—"}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const observations: [string, string][] = [
  ["source_event_id", "Event ID"],
  ["observed_at", "Observed at (UTC)"],
  ["origin", "From"],
  ["destination", "To"],
  ["direction", "Direction"],
  ["count", "Passengers"],
  ["row_number", "File row"],
];
const runEvents: [string, string][] = [
  ["seq", "Sequence"],
  ["time_ms", "Virtual ms"],
  ["kind", "Event"],
  ["car_id", "Car"],
  ["reason", "Details"],
  ["floor", "Floor"],
  ["target", "Target"],
  ["count", "Count"],
  ["source", "Origin"],
];
const pageSize = 30;

function Browse({
  item,
  scenarioName,
  refresh,
}: {
  item: Run | Dataset;
  scenarioName?: string;
  refresh: () => void;
}) {
  const dataset = "row_count" in item;
  const endpoint = dataset
    ? "/api/datasets/" + item.id
    : "/api/archive/runs/" + item.id;
  const [floor, setFloor] = useState("");
  const [filter, setFilter] = useState("");
  const [cursors, setCursors] = useState<number[]>([]);
  const [rows, setRows] = useState<Row[] | null>(null);
  const [error, setError] = useState("");
  const [archiving, setArchiving] = useState(false);
  const [confirmArchive, setConfirmArchive] = useState(false);
  const [pinnedVersion, setPinnedVersion] = useState<number>();
  const version = pinnedVersion ?? (dataset ? item.version : 0);
  const query = new URLSearchParams();
  if (dataset) query.set("version", String(version));
  if (floor !== "" && /^-?\d+$/.test(floor)) query.set("floor", floor);
  if (filter) query.set(dataset ? "direction" : "source", filter);
  const downloadQuery = query.toString();
  query.set("limit", String(pageSize + 1));
  if (cursors.length) query.set("after", String(cursors.at(-1)));
  const url = endpoint + "?" + query;

  useEffect(() => {
    const controller = new AbortController();
    setRows(null);
    setError("");
    request<Row[]>(url, { signal: controller.signal })
      .then(setRows)
      .catch((error) => {
        if (!controller.signal.aborted) setError(message(error));
      });
    return () => controller.abort();
  }, [url, item]);

  async function archive() {
    setArchiving(true);
    try {
      await request(endpoint + "/archive", { method: "POST" });
      setConfirmArchive(false);
      refresh();
    } catch (error) {
      setError(message(error));
    } finally {
      setArchiving(false);
    }
  }

  return (
    <section className="archive-detail">
      <div className="archive-tools">
        {dataset && item.version > 1 && (
          <label>
            Through version
            <select
              value={version}
              onChange={(event) => {
                const selected = Number(event.target.value);
                setPinnedVersion(
                  selected === item.version ? undefined : selected,
                );
                setCursors([]);
              }}
            >
              {Array.from(
                { length: item.version },
                (_, i) => item.version - i,
              ).map((v) => (
                <option key={v} value={v}>
                  {v === item.version ? "Latest · " : ""}v{v}
                </option>
              ))}
            </select>
          </label>
        )}
        <label>
          Floor
          <input
            type="number"
            value={floor}
            placeholder="Any"
            onChange={(event) => {
              setFloor(event.target.value);
              setCursors([]);
            }}
          />
        </label>
        <label>
          {dataset ? "Direction" : "Event origin"}
          <select
            aria-label={dataset ? "Direction" : "Event origin"}
            value={filter}
            onChange={(event) => {
              setFilter(event.target.value);
              setCursors([]);
            }}
          >
            <option value="">All</option>
            {dataset ? (
              <>
                <option value="up">Up</option>
                <option value="down">Down</option>
              </>
            ) : (
              <>
                <option value="manual">Manual</option>
                <option value="synthetic">Synthetic</option>
                <option value="sensor">Sensor</option>
                <option value="parking">Parking</option>
                <option value="maintenance">Maintenance</option>
              </>
            )}
          </select>
        </label>
      </div>
      <div className="editor-row">
        {(dataset ? ["csv", "json", "xlsx"] : ["csv", "json"]).map((format) => (
          <a
            key={format}
            className="archive-action"
            download={`floorcast-${dataset ? "dataset" : "run"}-${item.id}${dataset ? "-v" + version : ""}.${format}`}
            href={
              endpoint +
              "?" +
              new URLSearchParams({
                ...Object.fromEntries(new URLSearchParams(downloadQuery)),
                format,
                limit: dataset ? "10000" : "20000",
              })
            }
          >
            Export {format.toUpperCase()}
          </a>
        ))}
        {dataset ? (
          <a
            className="archive-action"
            href={endpoint + "/imports?version=" + version}
            download={`floorcast-import-history-${item.id}-v${version}.json`}
          >
            Import history
          </a>
        ) : (
          <a
            className="archive-action"
            href={"/api/archive/scenarios/" + item.revision}
            download="floorcast-scenario.json"
          >
            Scenario JSON
          </a>
        )}
        {dataset && (
          <a
            className="archive-action"
            href={endpoint + "/study.zip?version=" + version}
            download
          >
            Study ZIP · all rows
          </a>
        )}
        {"has_forecast" in item && !!item.has_forecast && (
          <a
            className="archive-action"
            href={endpoint + "/forecast"}
            download={"floorcast-forecast-" + item.id + ".json"}
          >
            Forecast JSON
          </a>
        )}
      </div>
      <p>
        {scenarioName ? scenarioName + " · " : ""}Scenario revision{" "}
        {item.revision}
        {dataset
          ? ` · Dataset version ${version}${item.archived_at ? " · Archived" : ""}`
          : ` · ${item.state} · ${item.time_ms} ms`}
      </p>
      {error ? (
        <p role="alert">{error}</p>
      ) : rows ? (
        <Entries
          rows={rows.slice(0, pageSize)}
          columns={dataset ? observations : runEvents}
          label={dataset ? "Dataset observations" : "Recorded run events"}
        />
      ) : (
        <p role="status">Loading entries…</p>
      )}
      {rows && (cursors.length > 0 || rows.length > pageSize) && (
        <div className="editor-row">
          <button
            disabled={!cursors.length}
            onClick={() => setCursors(cursors.slice(0, -1))}
          >
            Previous
          </button>
          <button
            disabled={rows.length <= pageSize}
            onClick={() =>
              setCursors([
                ...cursors,
                Number(rows[pageSize - 1][dataset ? "observation_id" : "seq"]),
              ])
            }
          >
            Next
          </button>
        </div>
      )}
      {dataset && !item.archived_at && (
        <div className="editor-row">
          {confirmArchive ? (
            <>
              <p>
                Archive all versions of this dataset. The next import for this
                source starts a new dataset.
              </p>
              <button disabled={archiving} onClick={archive}>
                Confirm archive
              </button>
              <button
                disabled={archiving}
                onClick={() => setConfirmArchive(false)}
              >
                Cancel
              </button>
            </>
          ) : (
            <button onClick={() => setConfirmArchive(true)}>
              Archive dataset
            </button>
          )}
        </div>
      )}
    </section>
  );
}

function Import({ added }: { added: (id: number | null) => void }) {
  const [source, setSource] = useState("");
  const [timezone, setTimezone] = useState("");
  const [file, setFile] = useState<File>();
  const [preview, setPreview] = useState<Preview>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");
  function change() {
    setPreview(undefined);
    setError("");
    setStatus("");
  }
  async function submit(confirm: boolean) {
    if (!file || busy) return;
    setError("");
    setStatus("");
    setBusy(true);
    try {
      if (file.size > 1_048_576)
        throw new Error("Choose a file no larger than 1 MiB.");
      const url =
        "/api/dataset-import?" +
        new URLSearchParams({ source, filename: file.name, timezone });
      if (confirm && preview) {
        const result = await request<{
          id: number | null;
          added: number;
          duplicates: number;
        }>(url, {
          method: "POST",
          body: file,
          headers: { "X-Import-Preview": preview.token },
        });
        setPreview(undefined);
        setStatus(
          `Imported ${result.added} · ${result.duplicates} duplicates skipped`,
        );
        added(result.id);
      } else {
        setPreview(await request<Preview>(url, { method: "POST", body: file }));
      }
    } catch (error) {
      setError(message(error));
      if (confirm) setPreview(undefined);
    } finally {
      setBusy(false);
    }
  }
  return (
    <form
      className="archive-import"
      onSubmit={(event) => {
        event.preventDefault();
        void submit(false);
      }}
    >
      <fieldset disabled={busy}>
        <legend>Import observations</legend>
        <div className="archive-tools">
          <label>
            Source name
            <input
              value={source}
              required
              maxLength={64}
              onChange={(event) => {
                setSource(event.target.value);
                change();
              }}
            />
          </label>
          <label>
            Timezone for local timestamps
            <input
              value={timezone}
              maxLength={64}
              placeholder="Asia/Kolkata"
              onChange={(event) => {
                setTimezone(event.target.value);
                change();
              }}
            />
          </label>
        </div>
        <label>
          CSV, JSON or Excel
          <input
            type="file"
            required
            accept=".csv,.json,.xlsx"
            onChange={(event) => {
              setFile(event.target.files?.[0]);
              change();
            }}
          />
        </label>
        <div className="editor-row">
          <button>Preview import</button>
          {preview && (
            <button
              className="primary"
              type="button"
              disabled={!!preview.error_count}
              onClick={() => submit(true)}
            >
              Import rows
            </button>
          )}
        </div>
      </fieldset>
      {error && <p role="alert">{error}</p>}
      {status && <p role="status">{status}</p>}
      {preview && (
        <section className="archive-preview" aria-label="Import preview">
          <p>
            {preview.added} new · {preview.duplicates} duplicates ·{" "}
            {preview.error_count} invalid
          </p>
          {preview.errors.length > 0 && (
            <ul>
              {preview.errors.map((error) => (
                <li key={error.row}>
                  Row {error.row} · {error.message}
                </li>
              ))}
            </ul>
          )}
          <Entries
            rows={preview.rows}
            columns={observations}
            label="Normalized preview"
          />
        </section>
      )}
    </form>
  );
}

export function ArchivePanel() {
  const [mode, setMode] = useState<"runs" | "datasets">("runs");
  const [history, setHistory] = useState<History>();
  const [datasets, setDatasets] = useState<Dataset[]>();
  const [selected, setSelected] = useState<number>();
  const [error, setError] = useState("");
  const [reload, setReload] = useState(0);
  const refresh = () => setReload((current) => current + 1);
  useEffect(() => {
    const controller = new AbortController();
    setError("");
    Promise.all([
      request<History>("/api/archive", { signal: controller.signal }),
      request<Dataset[]>("/api/datasets", { signal: controller.signal }),
    ])
      .then(([history, datasets]) => {
        setHistory(history);
        setDatasets(datasets);
      })
      .catch((error) => {
        if (!controller.signal.aborted) setError(message(error));
      });
    return () => controller.abort();
  }, [reload]);
  const items = mode === "runs" ? history?.runs : datasets;
  const item = items?.find((row) => row.id === selected) ?? items?.[0];
  return (
    <div className="archive-panel">
      <div className="editor-row">
        <button
          aria-pressed={mode === "runs"}
          onClick={() => {
            setMode("runs");
            setSelected(undefined);
            refresh();
          }}
        >
          Simulation runs
        </button>
        <button
          aria-pressed={mode === "datasets"}
          onClick={() => {
            setMode("datasets");
            setSelected(undefined);
            refresh();
          }}
        >
          Imported datasets
        </button>
        <button onClick={refresh}>Refresh</button>
      </div>
      {mode === "datasets" && (
        <Import
          added={(id) => {
            if (id !== null) setSelected(id);
            refresh();
          }}
        />
      )}
      {error && <p role="alert">{error}</p>}
      {items?.length ? (
        <label className="archive-select">
          {mode === "runs" ? "Run" : "Dataset"}
          <select
            value={item?.id}
            onChange={(event) => setSelected(Number(event.target.value))}
          >
            {items.map((row) => (
              <option key={row.id} value={row.id}>
                {"source" in row
                  ? `${row.source} · v${row.version} · ${row.row_count} rows${row.archived_at ? " · Archived" : ""}`
                  : `Run ${row.id} · ${row.event_count} events`}
              </option>
            ))}
          </select>
        </label>
      ) : (
        <p>{items ? "No datasets recorded." : "Loading archive…"}</p>
      )}
      {item && (
        <Browse
          key={mode + item.id}
          item={item}
          scenarioName={
            history?.scenarios.find(
              (scenario) => scenario.revision === item.revision,
            )?.name
          }
          refresh={refresh}
        />
      )}
    </div>
  );
}
