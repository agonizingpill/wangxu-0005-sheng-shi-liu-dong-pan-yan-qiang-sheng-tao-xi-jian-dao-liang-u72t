CREATE TABLE wash_stations (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    stop_id bigint NOT NULL REFERENCES tour_stops(id),
    station_code text NOT NULL,
    sleeve_batch_size integer NOT NULL CHECK (sleeve_batch_size BETWEEN 1 AND 50),
    minutes_per_batch integer NOT NULL CHECK (minutes_per_batch BETWEEN 5 AND 240),
    shift_minutes integer NOT NULL CHECK (shift_minutes BETWEEN minutes_per_batch AND 720),
    UNIQUE (stop_id, station_code),
    UNIQUE (id, stop_id)
);

CREATE TABLE quota_plans (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    estimate_id bigint NOT NULL UNIQUE,
    stop_id bigint NOT NULL,
    target_on date NOT NULL,
    status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','confirmed')),
    created_by bigint NOT NULL REFERENCES users(id),
    confirmed_by bigint REFERENCES users(id),
    confirmed_at timestamptz,
    UNIQUE (id, stop_id),
    CHECK ((status = 'confirmed') = (confirmed_by IS NOT NULL AND confirmed_at IS NOT NULL)),
    FOREIGN KEY (estimate_id, stop_id, target_on) REFERENCES wash_estimates(id, stop_id, target_on)
);

CREATE TABLE station_quotas (
    plan_id bigint NOT NULL,
    station_id bigint NOT NULL,
    stop_id bigint NOT NULL,
    sleeves integer NOT NULL CHECK (sleeves BETWEEN 1 AND 7200),
    FOREIGN KEY (plan_id, stop_id) REFERENCES quota_plans(id, stop_id),
    FOREIGN KEY (station_id, stop_id) REFERENCES wash_stations(id, stop_id),
    PRIMARY KEY (plan_id, station_id)
);
