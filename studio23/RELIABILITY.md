# Tracker 2.4.0 • Collection reliability

[Health report](../reports/coverage.md) · [Workflow](../actions/workflows/pulse.yml)

```mermaid
flowchart TD
 A[Full collector] --> C[Daily snapshot CSV]
 B[GitHub schedule, clock or manual check] --> D{Half hour covered?}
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

## GitHub Actions schedule

Full collection stays at :17 and :47 UTC. Pulse stays at :27 and :57. Both writers read the latest main branch under the same lock. Pages publishes separately so a deployment cannot block sampling.

Scheduled Pulse runs also request one clock job at a time. Each clock uses one hosted runner for up to four hours and requests up to eight checks at :07 and :37 using the temporary GitHub Actions token. It retries a failed dispatch twice. A check only samples an uncovered half-hour and cannot start another clock. A queued clock can take over after the current one ends. GitHub can replace older pending jobs, delay starts or miss schedules entirely. Check the timestamp and missing slots in the health report. Past gaps cannot be reconstructed.

On main, select **Actions → Pulse → Run workflow** and choose a mode.

- **clock** checks now and requests a four-hour clock. Check the separate Pulse runs for actual observations. A running clock alone does not prove coverage.
- **tick** checks the current half-hour once.
- **archive** checks now and exports the DuckDB and Parquet history. CSV remains authoritative for the dashboards. Export failure does not undo observations.

To pause the fallback, disable Pulse and cancel any running or queued clocks. The full collector operates independently.

Run `python -m unittest studio23.test_pulse studio23.test_ledger` from the repository root.
