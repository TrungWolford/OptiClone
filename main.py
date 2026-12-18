import argparse
import json
import logging
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

from scraper import scrape
from vector_store import SyncCounts, VectorStore, openai_client, store_id


def main():
    parser = argparse.ArgumentParser(description="Scrape and index the OptiSigns knowledge base.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--scrape-only", action="store_true", help="Save Markdown without OpenAI.")
    mode.add_argument("--create-store", action="store_true", help="Ensure a vector store exists and print its ID.")
    parser.add_argument("--limit", type=int, help="Limit the scrape, plus the required YouTube article.")
    parser.add_argument("--output", type=Path, default=Path("articles"))
    parser.add_argument("--summary", type=Path, default=Path("artifacts/summary.json"))
    args = parser.parse_args()
    if args.limit is not None and args.limit < 30:
        parser.error("--limit must be at least 30")

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    load_dotenv()
    counts = SyncCounts()
    summary = {"started_at": datetime.now(timezone.utc).isoformat(), "scraped": 0}
    try:
        store = None
        if not args.scrape_only:
            client = openai_client()
            vector_store_id = store_id(client, create=True)
            if args.create_store:
                print(vector_store_id)
                return 0
            store = VectorStore(client, vector_store_id)
            summary["vector_store_id"] = vector_store_id
        articles = scrape(args.limit)
        args.output.mkdir(parents=True, exist_ok=True)
        for article in articles:
            article.save(args.output)
        summary["scraped"] = len(articles)
        if store is not None:
            store.sync(articles, counts)
        summary["status"] = "ok"
    except Exception:
        logging.exception("Job failed")
        summary["status"] = "error"

    summary.update(asdict(counts), finished_at=datetime.now(timezone.utc).isoformat())
    args.summary.parent.mkdir(parents=True, exist_ok=True)
    args.summary.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    logging.info("Run summary %s", json.dumps(summary))
    return 0 if summary["status"] == "ok" else 1


if __name__ == "__main__":
    raise SystemExit(main())
