**close as approved maintenance.**

`Accepted publickey` triggered the root login rule. the session opened under the same ssh process, `18462`. the disconnect has the same source port, `52918`.

**ticket 42** covers this host, source and database check. the sudo record shows the command one minute after login. it does not show the result of the check.

**example note**

root connected to prod-db-01 from 10.10.0.5. matched port 52918 to bastion session b-9021 and the postgres check to ticket 42. disconnected after 64 seconds. close.
