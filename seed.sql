INSERT INTO deploys (ts, service, version, change)
SELECT * FROM (VALUES
    ('2026-12-28 09:00+00'::timestamptz, 'payments', 'v31', 'Update README'),
    ('2026-12-28 10:00+00', 'checkout', 'v42', 'DB_POOL_SIZE changed from 50 to 5')
) AS sample
EXCEPT SELECT ts, service, version, change FROM deploys;

INSERT INTO logs (ts, service, level, message)
SELECT * FROM (VALUES
    ('2026-12-28 09:55+00'::timestamptz, 'checkout', 'INFO', 'order created in 40ms'),
    ('2026-12-28 10:02+00', 'checkout', 'ERROR', 'timeout waiting for DB connection'),
    ('2026-12-28 10:03+00', 'checkout', 'ERROR', 'connection pool exhausted (5/5 in use)'),
    ('2026-12-28 10:04+00', 'payments', 'INFO', 'payment ok in 90ms')
) AS sample
EXCEPT SELECT ts, service, level, message FROM logs;