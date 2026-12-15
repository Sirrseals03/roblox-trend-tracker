# Tracker 2.4.0 • Collection reliability

[Health report](../reports/coverage.md) · [Workflow](../actions/workflows/pulse.yml)

```mermaid
flowchart TD
 A[Full collector] --> C[Daily snapshot CSV]
 B[Backup schedule or manual dispatch] --> D{Half hour covered?}
 D -->|No| E[Query active game details]
 E -->|At least 90 percent returned| C
 D -->|Yes| F[Coverage audit]
 C --> F
 C --> G[Original rollups and dashboards]
 C --> H[DuckDB and Parquet export]
 G --> H
 F --> I[Seven complete UTC days with 40 slots each]
```

A slot starts at minute 00 or 30 UTC. Only one poll per slot counts for coverage. Distinct game IDs with numeric CCU must cover at least 90% of the current active roster, a conservative check that can change as the roster changes. Duplicate full-collector observations remain in the raw files. The backup does not backfill gaps, impute votes or alter discovery, activity status or the existing schedule.

A game meets the studio target at 200 or more average CCU each day for seven consecutive days. Supply seven ordered calendar days to pulse.success, with missing dates represented by None. Days with fewer than 40 distinct samples are unknown. This release trains no models.

Use the Pulse workflow on main for a manual check or an authenticated external dispatch. The two GitHub schedules share infrastructure and the collect concurrency group. Neither guarantees punctual execution. Compare the report timestamp with UTC to detect a stopped schedule. Review failed runs and partial response counts before retrying. A skipped slot cannot be recreated later.

Manual dispatch also builds a downloadable DuckDB and Parquet snapshot of raw readings and daily rollups. The daily_ccu view exposes numeric measures. CSV remains authoritative for the live dashboards. Compare the manifest before switching readers. Export failure does not undo saved observations.

Run python -m unittest studio23.test_pulse from the repository root.
