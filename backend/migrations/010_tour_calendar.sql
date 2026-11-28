CREATE TABLE tour_stops (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    stop_code text NOT NULL UNIQUE,
    venue text NOT NULL,
    starts_on date NOT NULL,
    ends_on date NOT NULL,
    CHECK (ends_on - starts_on BETWEEN 0 AND 60)
);

CREATE TABLE wash_days (
    stop_id bigint NOT NULL REFERENCES tour_stops(id),
    work_on date NOT NULL,
    is_open boolean NOT NULL,
    closure_note text,
    received_sleeves integer CHECK (received_sleeves BETWEEN 0 AND 1000),
    CHECK (
        (is_open AND closure_note IS NULL) OR
        (NOT is_open AND nullif(btrim(closure_note), '') IS NOT NULL AND received_sleeves IS NULL)
    ),
    PRIMARY KEY (stop_id, work_on)
);
