"""
Deploy Store Intelligence API to Modal (cloud — no local Docker/GPU).

  modal deploy intelligence/modal_serve.py

Your API URL will be printed, e.g.:
  https://<workspace>--store-intelligence-api.modal.run
"""

from pathlib import Path

import modal

app = modal.App("store-intelligence-api")

_REPO = Path(__file__).resolve().parent.parent

image = (
    modal.Image.debian_slim(python_version="3.11")
    .pip_install(
        "fastapi>=0.100.0",
        "uvicorn>=0.22.0",
        "pydantic>=2.0.0",
        "sqlalchemy>=2.0.0",
        "python-multipart>=0.0.6",
        "httpx>=0.24.0",
    )
    .add_local_dir(_REPO / "intelligence", remote_path="/app/intelligence")
    .add_local_dir(_REPO / "fixtures", remote_path="/app/fixtures")
    .add_local_dir(_REPO / "data", remote_path="/app/data")
)

volume = modal.Volume.from_name("store-intel-db", create_if_missing=True)


@app.function(
    image=image,
    volumes={"/data": volume},
    timeout=600,
    allow_concurrent_inputs=100,
)
@modal.asgi_app()
def fastapi_app():
    import os

    os.environ.setdefault("DATABASE_URL", "sqlite:////data/db/store_intel.db")
    os.environ.setdefault("DATASET_PATH", "/app/fixtures")
    os.environ.setdefault("POS_FILE", "/app/fixtures/pos_transactions.csv")
    os.environ.setdefault("LAYOUT_FILE", "/app/fixtures/store_layout.json")
    os.environ["PYTHONPATH"] = "/app"

    from intelligence.main import app as fastapi_application

    return fastapi_application


@app.local_entrypoint()
def main():
    print("Deploy with: modal deploy intelligence/modal_serve.py")
    print("Then open the URL shown for /docs and /health")
