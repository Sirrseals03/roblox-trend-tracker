# Tracker 2.4: owner decisions

Answers to the 2.4 planning questionnaire (147 questions). The five key decisions came from the owner on 2026-12-14;
everything marked *default* is Claude's judgment and can be overridden by editing this file.

## Key decisions (owner)

| Decision | Answer |
| --- | --- |
| Team size | Small team, 2–4 developers |
| Build timeline | Mixed: every idea labeled with its estimate (24–48 h, 3–7 days, 1–2 weeks, 1 month, 2–3 months) |
| Success definition | 200+ CCU. Default reading: held as a daily average for 14+ days; the proposed tiers (Emerging 50–249 … Viral 100k+) are still recorded |
| Monthly operating budget | up to $25 (updated 2026-12-14; was $0) |
| Goal | Personal tool and résumé project, not commercial (for now) |

## Defaults that follow from those

- **Recommendations**: scored for a 2–4 person team; no "solo feasibility" gate. Combinations of proven mechanics with an original twist; explain why each idea might fail; include dev plan, asset list, monetization, names, thumbnail/icon direction, map layout and retention risks (the Idea Lab design doc already covers most). Brainrot, horror, seasonal and meme ideas allowed; no genres excluded until the owner names one. Daily refresh, 10 ideas. Rejections should train preferences.
- **Prediction targets**: P(reach and hold 200+ CCU for 14 days) and P(reach each tier) at 7, 14, 30, 60 and 90 days after a game is first seen. Favor early discovery over precision (accept more false positives), but show calibrated probabilities, pessimistic / expected / optimistic ranges and the top 5 factors. Every prediction is logged append-only and graded later; models retrain weekly and are replaced only when they beat the current one out of sample. Failed games get equal attention (they are the negative labels).
- **Models**: start with logistic regression (baseline) and gradient-boosted trees (LightGBM or XGBoost, whichever installs cleanly on Actions), exponential smoothing for CCU forecasts; HDBSCAN + text embeddings for niches later. Keep the simplest model that holds up.
- **$25 budget**: up to $20 for one AI API for gameplay video analysis (hard spend cap), rest buffer/domain; no paid data providers (RoMonitor, RoTrends only if free and permitted); YouTube via the free API quota; Google Trends, Steam and Reddit only through free, permitted access. Storage stays in the repo (Parquet files instead of CSV for history). Compute stays on free GitHub Actions minutes (public repo).
- **Data**: also track new games below 50 CCU when discovery sees them, and keep tracking games after they decline (both needed for unbiased training labels). Record creator/studio history.
- **Dashboard**: keep both light and dark, desktop first but phone-friendly. Game pages, niche history graphs, comparison of up to 5 games, a Predictions page with the model's track record.
- **Private studio analytics** (Part 8): stored outside the public repo. Needs Creator Analytics exports from the owner.
- **Résumé**: maintain architecture diagram, tests, documentation and a model-performance page.

## Blocking issue before any model work

Collection reliability. The workflow is scheduled for 48 runs a day (`17,47 * * * *`) but GitHub runs it only 1–2 times a day:
snapshot files for 2026-12-07 to 12-14 each hold 1–2 runs. Daily CCU averages are therefore single readings, and the
time of day they land on varies. Fix this first; at $0 the candidate is a self-renewing chain of `workflow_dispatch` runs
(free on a public repo) with the cron kept as a restart.

The full dev-team brief with all answers: https://claude.ai/artifact/87QBcY629f29D6bmQh4cTP
