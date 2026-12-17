-- Synthetic seed for the Milestone B demo. Fixed IDs come from the contract.
-- S3 fields are placeholders (SIMULATED-...) until Workflow 1 writes real S3 versions.
-- Demo users are NOT created here: their tokens come from .env and are stored hashed by the API (APP-00).

INSERT INTO artifacts (id, kind, name) VALUES
    ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', 'dataset',    'sentiment-reviews'),
    ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb', 'checkpoint', 'distilbert-sentiment');

INSERT INTO artifact_versions
    (id, artifact_id, version_number, filename, s3_key, s3_version_id, size_bytes, sha256, status, committed_at)
VALUES
    ('11111111-1111-1111-1111-111111111111', 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', 1, 'reviews.csv',
     'artifacts/dataset/aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa/reviews.csv', 'SIMULATED-dataset-v1', 20480,
     repeat('a', 64), 'committed', now()),
    ('22222222-2222-2222-2222-222222222222', 'bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb', 1, 'best.ckpt',
     'artifacts/checkpoint/bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb/best.ckpt', 'SIMULATED-checkpoint-v1', 1048576,
     repeat('b', 64), 'committed', now());
