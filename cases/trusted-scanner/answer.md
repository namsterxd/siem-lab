**close as scheduled scanning.**

both requests from `10.10.0.200` returned `404`. the source, target and paths match scan-031. the backup path matches part of the web rule, but `labels.allowlisted` is true. the rule excludes that event. you can still find it in the logs.

the `200` belongs to the monitor at `10.10.0.33`. it received a response to its own health check.

**example note**

two unsuccessful requests from scan-02 match scan-031. verified the source and rule exception. the successful health check came from the monitor. close.
