-- APP-02a (#20): indexes for runs-by-dataset-version and the leaderboard.
-- Idempotent: runs automatically on a fresh database, and is applied by hand on EC2 without wiping data:
--   docker compose exec -T db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" < db/init/003_runs_indexes.sql
CREATE INDEX IF NOT EXISTS runs_dataset_version_idx  ON runs (dataset_version_id);
CREATE INDEX IF NOT EXISTS run_metrics_name_value_idx ON run_metrics (metric_name, value DESC);
