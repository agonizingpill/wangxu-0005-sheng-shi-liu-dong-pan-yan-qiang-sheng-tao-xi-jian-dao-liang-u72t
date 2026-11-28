CREATE TABLE wash_estimates (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    stop_id bigint NOT NULL,
    target_on date NOT NULL,
    job_id bigint NOT NULL UNIQUE REFERENCES jobs(id),
    history jsonb NOT NULL CHECK (jsonb_typeof(history) = 'array'),
    result jsonb,
    UNIQUE (stop_id, target_on),
    UNIQUE (id, stop_id, target_on),
    FOREIGN KEY (stop_id, target_on) REFERENCES wash_days(stop_id, work_on)
);
