# Dataset Integration Guide

When the challenge ZIP arrives, follow these steps without changing architecture.

## 1. Extract dataset

```bash
unzip apex-retail-dataset.zip -d ~/apex-dataset
export DATASET_PATH=~/apex-dataset
```

Expected contents:
- CCTV clips per `store_layout.json` paths
- `store_layout.json`
- `pos_transactions.csv`
- `sample_events.jsonl`
- `assertions.py`

## 2. Replace fixtures (optional validation)

```bash
cp $DATASET_PATH/sample_events.jsonl fixtures/
cp $DATASET_PATH/assertions.py fixtures/
cp $DATASET_PATH/pos_transactions.csv fixtures/
cp $DATASET_PATH/store_layout.json fixtures/
```

## 3. Upload to Modal Volume

```bash
modal volume put store-data $DATASET_PATH /
```

## 4. Run GPU pipeline

```bash
# Expose local API via tunnel if needed
modal run pipeline/modal_app.py --api-url http://your-host:8080 --store-id STORE_BLR_002
```

## 5. Tune detection

- **`pipeline/staff.py`** — adjust HSV ranges after reviewing staff uniforms in clips
- **`store_layout.json`** — verify zone polygons align with camera perspective
- **Entry line** — confirm `entry_line` coordinates in layout match door threshold

## 6. Validate

```bash
pytest tests/
python fixtures/assertions.py  # when wired with httpx client
```

Compare entry/exit counts against post-submission ground truth.
