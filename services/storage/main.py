"""Simulated distributed storage for inference artifacts and model blobs."""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import hashlib
import json
import os
import uuid
from datetime import datetime, timezone

app = FastAPI(title="DEAI Simulated Storage Node")

STORAGE_ROOT = os.getenv("STORAGE_ROOT", "/data/blobs")
os.makedirs(STORAGE_ROOT, exist_ok=True)


class BlobUpload(BaseModel):
    content: str
    content_type: str = "text/plain"
    owner_id: str = "anonymous"
    tags: list[str] = []


class BlobMeta(BaseModel):
    blob_id: str
    content_hash: str
    content_type: str
    owner_id: str
    size_bytes: int
    tags: list[str]
    created_at: str


def _meta_path(blob_id: str) -> str:
    return os.path.join(STORAGE_ROOT, f"{blob_id}.meta.json")


def _data_path(blob_id: str) -> str:
    return os.path.join(STORAGE_ROOT, f"{blob_id}.dat")


@app.get("/health")
def health():
    blob_count = len([f for f in os.listdir(STORAGE_ROOT) if f.endswith(".meta.json")])
    return {"status": "ok", "service": "storage-node", "blob_count": blob_count}


@app.post("/blobs")
def upload_blob(blob: BlobUpload):
    blob_id = str(uuid.uuid4())
    content_hash = hashlib.sha256(blob.content.encode()).hexdigest()
    created_at = datetime.now(timezone.utc).isoformat()

    with open(_data_path(blob_id), "w", encoding="utf-8") as f:
        f.write(blob.content)

    meta = BlobMeta(
        blob_id=blob_id,
        content_hash=content_hash,
        content_type=blob.content_type,
        owner_id=blob.owner_id,
        size_bytes=len(blob.content.encode()),
        tags=blob.tags,
        created_at=created_at,
    )
    with open(_meta_path(blob_id), "w", encoding="utf-8") as f:
        json.dump(meta.model_dump(), f)

    return {"status": "stored", **meta.model_dump()}


@app.get("/blobs/{blob_id}")
def get_blob(blob_id: str):
    meta_file = _meta_path(blob_id)
    data_file = _data_path(blob_id)
    if not os.path.exists(meta_file):
        raise HTTPException(status_code=404, detail="Blob not found")

    with open(meta_file, "r", encoding="utf-8") as f:
        meta = json.load(f)
    with open(data_file, "r", encoding="utf-8") as f:
        content = f.read()

    return {"meta": meta, "content": content}


@app.get("/blobs/{blob_id}/meta")
def get_blob_meta(blob_id: str):
    meta_file = _meta_path(blob_id)
    if not os.path.exists(meta_file):
        raise HTTPException(status_code=404, detail="Blob not found")
    with open(meta_file, "r", encoding="utf-8") as f:
        return json.load(f)
