**operations calendar**  |  ops-1068  |  current shift

**access**  `m.chen` covers the jump host from the support network `10.10.0.0/24`.

**maintenance**  `backupsvc` rotates backup logs. `ansible` refreshes package lists on the ubuntu app servers. the approved mirror is `archive.ubuntu.com`.

**web operations**  `10.10.0.33` checks `/health` every minute. release 7.14 starts a new `web-frontend` container on the docker host.
