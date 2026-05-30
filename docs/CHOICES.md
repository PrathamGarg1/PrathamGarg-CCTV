# Design Choices

## 1. Detection Model: YOLOv8 + DeepSORT

### Options considered
| Option | Pros | Cons |
|--------|------|------|
| YOLOv8 + DeepSORT | Already implemented in repo; strong COCO person detection; Re-ID embeddings | ID switches in crowds |
| YOLOv11 + ByteTrack | Better group handling | New integration work |
| RT-DETR + custom tracker | Good accuracy | Heavier deployment |

### What AI suggested
Claude recommended YOLOv11 + ByteTrack for the billing occlusion edge cases in the challenge footage.

### What I chose and why
**YOLOv8m pretrained (COCO person class) + DeepSORT** — the existing codebase already achieves 0.99 mAP on person detection from mall training data. For the hiring timeline, reusing proven ONNX/Ultralytics inference avoids retraining before the dataset arrives. DeepSORT's `mars-small128` Re-ID encoder supports cross-camera visitor matching. I will fine-tune on challenge clips via Modal only if entry/exit accuracy on held-out footage is below target after the first run.

---

## 2. Event Schema Design

### Options considered
- **Flat events table** — every detection as a row (simple ingest)
- **Session-aggregated events** — pre-compute sessions in pipeline
- **Hybrid (chosen)** — atomic events in schema; session logic in API

### What AI suggested
Pre-aggregate funnel stages in the pipeline to simplify API queries.

### What I chose and why
**Hybrid atomic events** matching the challenge schema exactly. The API computes sessions at query time from ENTRY/EXIT/REENTRY sequences. This keeps the detection layer honest (one row per observable behaviour), supports idempotent ingest by `event_id`, and lets scoring tests replay arbitrary event subsets. `metadata.session_seq` provides ordinal context without coupling pipeline to API internals.

---

## 3. API Architecture: SQLite + Batch Ingest

### Options considered
- **Streaming ingest (Kafka/Redis)** — real-time at scale
- **Batch POST + SQLite (chosen)** — simple, testable
- **Pre-computed materialised views** — faster reads

### What AI suggested
Redis Streams for ingest with materialised metrics tables updated on write.

### What I chose and why
**Batch POST `/events/ingest` + SQLite** — the acceptance gate requires `docker compose up` with no manual infrastructure. Batch ingest (up to 500 events) matches how the pipeline emits JSONL after offline clip processing. Partial success semantics (malformed events rejected individually) are easier to test than stream consumers. At 40 stores, the first bottleneck will be detection throughput, not SQLite reads — documented as the answer to the follow-up scaling question.
