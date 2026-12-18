import logging
import os
from collections import defaultdict
from dataclasses import dataclass
from time import monotonic, sleep

from openai import NotFoundError, OpenAI

NAMESPACE = "optibot-v1"
STORE_NAME = "OptiBot knowledge base"
MAX_FILE_BYTES = 3500
CHUNKING = {
    "type": "static",
    "static": {"max_chunk_size_tokens": 4096, "chunk_overlap_tokens": 0},
}


def openai_client():
    api_key = os.getenv("API_KEY") or os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise ValueError("Set API_KEY or OPENAI_API_KEY")
    return OpenAI(api_key=api_key, timeout=45)


def store_id(client, *, create=False):
    value = os.getenv("VECTOR_STORE_ID")
    if value:
        if not value.startswith("vs_"):
            raise ValueError("Set VECTOR_STORE_ID to your OpenAI vector store ID")
        return value
    matches = [
        store for store in client.vector_stores.list(limit=100)
        if store.name == STORE_NAME and store.status != "expired"
    ]
    if len(matches) == 1:
        return matches[0].id
    if not matches and create:
        return client.vector_stores.create(name=STORE_NAME).id
    raise ValueError(f"No unique active store named {STORE_NAME!r}. Set VECTOR_STORE_ID.")


def chunks(article):
    header = article.header.encode("utf-8")
    limit = MAX_FILE_BYTES - len(header)
    if limit < 4:
        raise ValueError(f"Article {article.id} has an oversized title or URL")
    remaining = article.body.encode("utf-8") + b"\n"
    while len(remaining) > limit:
        boundary = remaining.rfind(b"\n", limit // 2, limit)
        if boundary < 0:
            boundary = remaining.rfind(b" ", limit // 2, limit)
        if boundary >= 0:
            boundary += 1
        else:
            boundary = len(remaining[:limit].decode("utf-8", errors="ignore").encode("utf-8"))
        yield header + remaining[:boundary]
        remaining = remaining[boundary:]
    if remaining:
        yield header + remaining


@dataclass
class SyncCounts:
    added: int = 0
    updated: int = 0
    skipped: int = 0
    embedded_files: int = 0
    embedded_chunks: int = 0


class VectorStore:
    def __init__(self, client, vector_store_id):
        self.client = client
        self.id = vector_store_id
        self.files = client.vector_stores.files

    def _ready(self, file):
        deadline = monotonic() + 180
        while file.status == "in_progress":
            if monotonic() >= deadline:
                raise TimeoutError(f"Indexing timed out for {file.id}")
            sleep(1)
            file = self.files.retrieve(file.id, vector_store_id=self.id)
        return file

    def _upload(self, article, digest, part, content):
        uploaded = self.client.files.create(
            file=(f"{article.id}-{part:03d}.md", content, "text/markdown"),
            purpose="assistants",
        )
        file = self.files.create(
            vector_store_id=self.id,
            file_id=uploaded.id,
            chunking_strategy=CHUNKING,
            attributes={
                "source": NAMESPACE,
                "article_id": article.id,
                "digest": digest,
                "part": part,
            },
        )
        file = self._ready(file)
        if file.status != "completed":
            self._delete(file.id)
            raise RuntimeError(f"Indexing failed for article {article.id}, part {part}: {file.last_error}")
        return file

    def _delete(self, file_id):
        # Each uploaded file belongs exclusively to this job's vector store.
        try:
            self.client.files.delete(file_id)
        except NotFoundError:
            return

    def sync(self, articles, counts):
        indexed = defaultdict(list)
        for file in self.files.list(vector_store_id=self.id, limit=100):
            attributes = file.attributes or {}
            if attributes.get("source") == NAMESPACE:
                indexed[attributes["article_id"]].append(file)

        for article in articles:
            existing = indexed[article.id]
            digest = article.digest
            matching = defaultdict(list)
            for file in existing:
                if file.attributes["digest"] == digest:
                    matching[file.attributes["part"]].append(file)
            had_previous = any(
                file.status == "completed" and file.attributes["digest"] != digest
                for file in existing
            )

            chosen = set()
            changed = False
            for part, content in enumerate(chunks(article), start=1):
                candidates = sorted(matching[part], key=lambda file: file.status != "completed")
                for candidate in candidates:
                    file = self._ready(candidate)
                    if file.status == "completed":
                        break
                else:
                    file = self._upload(article, digest, part, content)
                    counts.embedded_files += 1
                    counts.embedded_chunks += 1
                    changed = True
                chosen.add(file.id)

            for file in existing:
                if file.id not in chosen:
                    self._delete(file.id)
                    changed = True

            if not changed:
                counts.skipped += 1
            elif had_previous:
                counts.updated += 1
            else:
                counts.added += 1
            if changed:
                logging.info("Indexed article_id=%s parts=%d", article.id, len(chosen))
