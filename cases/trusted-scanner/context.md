**asset register**  |  scan-031  |  application security

`10.10.0.200` is assigned to `scan-02`. its job for this window covers the web gateway, including backup files and administration pages.

**rule exception**  the lab sets `labels.allowlisted` for verified scanner traffic. the web rule excludes events marked true. a browser name does not grant that exception.

**monitoring**  `10.10.0.33` polls `/health` every minute.
