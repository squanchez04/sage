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

-- What the LLM suggested, who decided, and whether it worked
CREATE TABLE IF NOT EXISTS fixes (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    service    TEXT NOT NULL,
    setting    TEXT NOT NULL,
    old_value  INTEGER NOT NULL,
    new_value  INTEGER NOT NULL,
    reason     TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'pending'
               CHECK (status IN ('pending', 'rejected', 'out_of_date', 'approved', 'applied', 'failed')),
    outcome    TEXT CHECK (outcome IN ('errors_stopped', 'still_failing', 'no_logs')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    decided_by TEXT,
    decided_at TIMESTAMPTZ,
    applied_at TIMESTAMPTZ
);
