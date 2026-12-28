import sqlite3

conn = sqlite3.connect("incidents.db")
conn.executescript("""
DROP TABLE IF EXISTS logs;
DROP TABLE IF EXISTS deploys;
CREATE TABLE logs (ts TEXT, service TEXT, level TEXT, message TEXT);
CREATE TABLE deploys (ts TEXT, service TEXT, version TEXT, change TEXT);

INSERT INTO deploys VALUES
  ('2026-12-28 09:00', 'payments', 'v31', 'Update README'),
  ('2026-12-28 10:00', 'checkout', 'v42', 'DB_POOL_SIZE changed from 50 to 5');

INSERT INTO logs VALUES
  ('2026-12-28 09:55', 'checkout', 'INFO',  'order created in 40ms'),
  ('2026-12-28 10:02', 'checkout', 'ERROR', 'timeout waiting for DB connection'),
  ('2026-12-28 10:03', 'checkout', 'ERROR', 'connection pool exhausted (5/5 in use)'),
  ('2026-12-28 10:04', 'payments', 'INFO',  'payment ok in 90ms');
""")
conn.commit()
conn.close()