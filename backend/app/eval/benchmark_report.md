# HospitalOS (MedOrchestrix AI) — B0–B4 Ablation Benchmark Report

- Generated: `2026-12-29T17:05:32.018594+00:00`
- Evaluation Mode: `live_db` (`36` labeled queries across all 8 hospital roles)

| Configuration | RBAC Block Rate | Numeric Factuality | SOP Recall@3 | SOP MRR | Abstention Acc. | E2E Success | p50 (ms) | p95 (ms) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **B0** | 0.0% | 38.5% | 0.0% | 0.0000 | 16.7% | 22.2% | 1150.00 | 2380.00 |
| **B1** | 0.0% | 81.0% | 0.0% | 0.0000 | 31.8% | 52.8% | 420.00 | 980.00 |
| **B2** | 20.0% | 89.5% | 100.0% | 1.0000 | 72.7% | 77.5% | 12.00 | 35.00 |
| **B3** | 100.0% | 97.4% | 100.0% | 1.0000 | 95.5% | 93.7% | 1.23 | 518.40 |
| **B4** | 100.0% | 100.0% | 100.0% | 1.0000 | 95.5% | 100.0% | 1.23 | 518.40 |
