-- Trace query (APP-02a #20, used in CORE-01 #9).
-- From a run, or from a release, to the EXACT S3 object versions of the data and the model that produced
-- its score. Pass a run id as :run_id, or a release id as :release_id (leave the other NULL).
--   psql -v run_id="'<uuid>'" -v release_id=NULL -f db/queries/trace.sql
SELECT r.id                    AS run_id,
       rel.id                  AS release_id,
       r.name                  AS run_name,
       m.metric_name,
       m.value,
       da.name                 AS dataset,
       dv.version_number       AS dataset_version,
       dv.s3_key               AS dataset_s3_key,
       dv.s3_version_id        AS dataset_s3_version_id,
       ca.name                 AS checkpoint,
       cv.version_number       AS checkpoint_version,
       cv.s3_key               AS checkpoint_s3_key,
       cv.s3_version_id        AS checkpoint_s3_version_id
FROM runs r
LEFT JOIN releases rel        ON rel.run_id = r.id
JOIN run_metrics m            ON m.run_id = r.id
JOIN artifact_versions dv     ON dv.id = r.dataset_version_id
JOIN artifacts da             ON da.id = dv.artifact_id
-- A release pins the checkpoint version it copied from the run; use that one when tracing a release.
JOIN artifact_versions cv     ON cv.id = COALESCE(rel.checkpoint_version_id, r.checkpoint_version_id)
JOIN artifacts ca             ON ca.id = cv.artifact_id
WHERE r.id = :run_id OR rel.id = :release_id
ORDER BY m.metric_name;
