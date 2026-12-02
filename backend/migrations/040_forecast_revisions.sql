-- Re-stating an observed intake must be explicit, auditable and idempotent.
CREATE TABLE wash_corrections (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    stop_id bigint NOT NULL,
    work_on date NOT NULL,
    correction_code text NOT NULL,
    previous_sleeves integer NOT NULL CHECK (previous_sleeves BETWEEN 0 AND 1000),
    corrected_sleeves integer NOT NULL CHECK (corrected_sleeves BETWEEN 0 AND 1000),
    ledger_revision bigint NOT NULL,
    created_by bigint REFERENCES users(id),
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (stop_id, work_on) REFERENCES wash_days(stop_id, work_on)
);
-- Replaying the same correction slip, even concurrently, lands on one row.
CREATE UNIQUE INDEX wash_corrections_once
    ON wash_corrections(stop_id, correction_code, work_on);

-- A monotonic ledger stamp per stop; every accepted restatement consumes one.
ALTER TABLE tour_stops ADD COLUMN ledger_seq bigint NOT NULL DEFAULT 0;

-- Each ledger day remembers the stamp that last changed its observed count.
ALTER TABLE wash_days ADD COLUMN revision bigint NOT NULL DEFAULT 0;

-- Forecasts are versioned by the sample that produced them instead of overwritten.
ALTER TABLE wash_estimates
    ADD COLUMN sample_revision bigint NOT NULL DEFAULT 0,
    ADD COLUMN created_at timestamptz NOT NULL DEFAULT now();
ALTER TABLE wash_estimates DROP CONSTRAINT wash_estimates_stop_id_target_on_key;
ALTER TABLE wash_estimates
    ADD CONSTRAINT wash_estimates_revision_key UNIQUE (stop_id, target_on, sample_revision);
UPDATE wash_estimates SET sample_revision = (
    SELECT coalesce(max(d.revision), 0) FROM wash_days d
    WHERE d.stop_id = wash_estimates.stop_id AND d.work_on < wash_estimates.target_on
);

-- A calculation overtaken by a newer sample ends as superseded, not as a result.
ALTER TABLE jobs DROP CONSTRAINT jobs_status_check;
ALTER TABLE jobs ADD CONSTRAINT jobs_status_check
    CHECK (status IN ('queued', 'succeeded', 'failed', 'superseded'));
