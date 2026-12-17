-- Team Model Locker schema (contract v1.0, docs/architecture/api-contract.md)
-- Runs once, when the PostgreSQL data directory is empty. Later changes ship as new numbered files.

CREATE TABLE users (
    id          uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    username    text        NOT NULL UNIQUE,
    role        text        NOT NULL CHECK (role IN ('member', 'lead')),
    token_hash  text        NOT NULL UNIQUE,              -- SHA-256 hex of the bearer token, never the token
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE artifacts (
    id          uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    kind        text        NOT NULL CHECK (kind IN ('dataset', 'checkpoint')),
    name        text        NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    UNIQUE (kind, name)
);

CREATE TABLE artifact_versions (
    id                        uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    artifact_id               uuid        NOT NULL REFERENCES artifacts (id),
    version_number            integer     NOT NULL CHECK (version_number > 0),
    filename                  text        NOT NULL,
    s3_key                    text        NOT NULL,
    s3_version_id             text,
    size_bytes                bigint      NOT NULL CHECK (size_bytes >= 0),
    sha256                    text        NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    status                    text        NOT NULL DEFAULT 'pending'
                                          CHECK (status IN ('pending', 'committed', 'failed')),
    failure_reason            text,
    restored_from_version_id  uuid        REFERENCES artifact_versions (id),
    created_by                uuid        REFERENCES users (id),
    created_at                timestamptz NOT NULL DEFAULT now(),
    committed_at              timestamptz,
    UNIQUE (artifact_id, version_number),
    -- A committed version always points at one exact S3 object version.
    CHECK (status <> 'committed' OR (s3_version_id IS NOT NULL AND committed_at IS NOT NULL))
);

CREATE TABLE runs (
    id                     uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    name                   text        NOT NULL CHECK (length(name) BETWEEN 1 AND 100),
    dataset_version_id     uuid        NOT NULL REFERENCES artifact_versions (id),
    checkpoint_version_id  uuid        NOT NULL REFERENCES artifact_versions (id),
    created_by             uuid        REFERENCES users (id),   -- required by the API from APP-00 on
    created_at             timestamptz NOT NULL DEFAULT now(),
    CHECK (dataset_version_id <> checkpoint_version_id)
);

CREATE TABLE run_metrics (
    run_id       uuid             NOT NULL REFERENCES runs (id) ON DELETE CASCADE,
    metric_name  text             NOT NULL CHECK (metric_name ~ '^[a-z][a-z0-9_]{0,31}$'),
    value        double precision NOT NULL CHECK (value <> 'NaN' AND value NOT IN ('Infinity', '-Infinity')),
    PRIMARY KEY (run_id, metric_name)
);

CREATE TABLE releases (
    id                     uuid        PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id                 uuid        NOT NULL REFERENCES runs (id),
    checkpoint_version_id  uuid        NOT NULL REFERENCES artifact_versions (id),
    promoted_by            uuid        NOT NULL REFERENCES users (id),
    note                   text,
    promoted_at            timestamptz NOT NULL DEFAULT now()
);
