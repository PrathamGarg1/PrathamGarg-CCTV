# ps.pdf Test Results (verified locally)

Run anytime: `./scripts/full_ps_test.sh`

## Summary

| Check | Result |
|-------|--------|
| pytest (34 tests) | **PASS** |
| Coverage `intelligence/` | **83%** (required >70%) |
| §5.2 Acceptance gate (live API) | **PASS** |
| `fixtures/assertions.py` (10 assertions) | **10/10 PASS** |
| Part C edge cases | **PASS** |

## §5.2 Acceptance Gate

| # | Requirement | Status |
|---|-------------|--------|
| 1 | `docker compose up` starts API | CI green on GitHub Actions |
| 2 | README explains pipeline → events | `README.md` + `pipeline/run.sh` |
| 3 | `POST /events/ingest` no 5xx | HTTP 200 |
| 4 | `GET /stores/STORE_BLR_002/metrics` JSON | 40 visitors, 72.5% conversion |
| 5 | DESIGN.md + CHOICES.md >250 words | 518 + 398 words |

## Part C Edge Cases (ps.pdf)

| Edge case | Test |
|-----------|------|
| Empty store / zero traffic | `test_metrics_zero_traffic`, `assert_zero_traffic_metrics` |
| All-staff clip | `test_all_staff_store_zero_customer_visitors` |
| Zero POS purchases | `test_zero_purchases_store` |
| Re-entry in funnel | `test_reentry_does_not_duplicate_entry_count` |
| Idempotent ingest | `test_ingest_idempotent`, `assert_ingest_idempotent` |
| Partial malformed batch | `test_ingest_partial_malformed`, `assert_ingest_rejects_invalid` |
| Batch max 500 | `test_batch_size_limit`, `assert_batch_limit` |
| 503 DB unavailable | `test_metrics_503_when_database_unavailable` |
| Health STALE_FEED (batch data) | `test_health_healthy_for_batch_fixtures` |
| Heatmap low confidence | `test_heatmap_low_confidence_for_empty_store` |

## API sample (STORE_BLR_002)

```json
{
  "unique_visitors": 40,
  "conversion_rate": 0.725,
  "total_pos_transactions": 8,
  "total_events_today": 431
}
```

## Footage edge cases (Part A — pipeline)

Handled in `pipeline/detect.py`, `pipeline/staff.py`, `pipeline/zones.py`:

- Group entry (per-person tracking)
- Staff exclusion (`is_staff`)
- Re-entry events
- Low confidence threshold
- Billing queue / abandonment
- Empty periods (zero metrics, no crash)
