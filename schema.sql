CREATE TABLE IF NOT EXISTS logs (
    id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    service TEXT NOT NULL,
    level   TEXT NOT NULL,
    message TEXT NOT NULL,
    ts      TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS logs_service_ts ON logs (service, ts DESC);


CREATE TABLE IF NOT EXISTS deploys (
    id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    service TEXT NOT NULL,
    version TEXT NOT NULL,
    change  TEXT NOT NULL,
    ts      TIMESTAMPTZ NOT NULL
);
CREATE INDEX IF NOT EXISTS deploys_service_ts ON deploys (service, ts DESC);