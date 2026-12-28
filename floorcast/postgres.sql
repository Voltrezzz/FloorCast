-- FloorCast PostgreSQL 1. Use a dedicated empty database.
CREATE TABLE scenario_versions (
    owner TEXT NOT NULL, revision BIGINT NOT NULL,
    scenario TEXT NOT NULL, recorded_at TEXT NOT NULL,
    PRIMARY KEY(owner, revision)
);
CREATE TABLE runs (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    owner TEXT NOT NULL, revision BIGINT NOT NULL,
    time_ms BIGINT NOT NULL, cursor BIGINT NOT NULL, speed BIGINT NOT NULL,
    state TEXT NOT NULL, recorded_at TEXT NOT NULL,
    FOREIGN KEY(owner, revision) REFERENCES scenario_versions(owner, revision)
);
CREATE INDEX runs_owner ON runs(owner, id);
CREATE TABLE run_inputs (
    run_id BIGINT REFERENCES runs(id), request_id TEXT NOT NULL,
    time_ms BIGINT NOT NULL, origin BIGINT NOT NULL,
    destination BIGINT NOT NULL, count BIGINT NOT NULL, role TEXT NOT NULL DEFAULT 'passenger', service_group TEXT, urgent BIGINT NOT NULL DEFAULT 0, load_kg BIGINT,
    PRIMARY KEY(run_id, request_id)
);
CREATE TABLE run_events (
    run_id BIGINT REFERENCES runs(id), seq BIGINT NOT NULL,
    time_ms BIGINT NOT NULL, family TEXT NOT NULL, kind TEXT NOT NULL,
    source TEXT NOT NULL, floor BIGINT NOT NULL,
    observed TEXT NOT NULL, private TEXT NOT NULL, recorded_at TEXT NOT NULL,
    PRIMARY KEY(run_id, seq)
);
CREATE TABLE datasets (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY, owner TEXT NOT NULL, source TEXT NOT NULL,
    revision BIGINT NOT NULL, version BIGINT NOT NULL,
    created_at TEXT NOT NULL, archived_at TEXT,
    FOREIGN KEY(owner, revision) REFERENCES scenario_versions(owner, revision)
);
CREATE UNIQUE INDEX datasets_active ON datasets(owner, source) WHERE archived_at IS NULL;
CREATE TABLE imports (
    dataset_id BIGINT REFERENCES datasets(id), version BIGINT NOT NULL,
    filename TEXT NOT NULL, timezone TEXT, sha256 TEXT NOT NULL,
    column_mapping TEXT NOT NULL, added BIGINT NOT NULL, recorded_at TEXT NOT NULL,
    PRIMARY KEY (dataset_id, version)
);
CREATE TABLE observations (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY, dataset_id BIGINT REFERENCES datasets(id),
    version BIGINT NOT NULL, row_number BIGINT NOT NULL,
    source_event_id TEXT NOT NULL, observed_at TEXT NOT NULL, origin BIGINT NOT NULL,
    destination BIGINT, direction TEXT NOT NULL, count BIGINT,
    UNIQUE (dataset_id, source_event_id),
    FOREIGN KEY(dataset_id, version) REFERENCES imports(dataset_id, version)
);
CREATE INDEX observations_time ON observations(dataset_id, observed_at, id);
CREATE TABLE demand_models (
                    run_id BIGINT PRIMARY KEY REFERENCES runs(id),
                    parameters TEXT NOT NULL,
                    forecast TEXT NOT NULL
                );
CREATE TABLE run_controls (
                    run_id BIGINT REFERENCES runs(id), seq BIGINT NOT NULL,
                    time_ms BIGINT NOT NULL, after_requests BIGINT NOT NULL,
                    command TEXT NOT NULL, PRIMARY KEY(run_id, seq)
                );
CREATE TABLE experiments (
                id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY, owner TEXT NOT NULL, recorded_at TEXT NOT NULL,
                building TEXT NOT NULL, report TEXT NOT NULL
            );
CREATE INDEX experiments_owner ON experiments(owner,id);
