# Database connection pool exhausted
Symptoms: requests time out waiting for a connection, pool shows all connections in use.
Fix: restore DB_POOL_SIZE to its last good value, then restart the service.
Never raise it above 80, because Postgres allows 100 connections in total.