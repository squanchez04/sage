# Database connection pool exhausted
Symptoms: requests time out waiting for a connection, pool shows all connections in use.
The error is the same for two causes, so find the cause first. Read the newest logs of all levels,
not only errors, to see what worked between the last deploy and the first new error.

Bad deploy: it lowered DB_POOL_SIZE and errors started within seconds, with no successful period in between.
Fix: restore DB_POOL_SIZE to its last good value. Never raise it above 80, because Postgres allows 100 connections in total.

Traffic spike: requests still succeeded with the current DB_POOL_SIZE, then errors started when there were more of them.
An older deploy that lowered DB_POOL_SIZE is not the cause then.
Check it by comparing the total orders (failed plus succeeded) in the last log lines before the errors with the lines after.
Leave out older traffic from before the last deploy, because that is a different, earlier event.
Fix: raise DB_POOL_SIZE to the connections needed plus 25% spare. Never raise it above 80, because Postgres allows 100 connections in total.
Connections needed = orders per second x seconds that one order holds a connection (0.4 in checkout).
