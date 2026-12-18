import argparse
import os
import re
from pathlib import Path

from dotenv import load_dotenv

from scraper import YOUTUBE_ARTICLE_ID
from vector_store import openai_client, store_id

QUESTION = "How do I add a YouTube video?"


def main():
    parser = argparse.ArgumentParser(description="Ask OptiBot a question using OpenAI File Search.")
    parser.add_argument("question", nargs="?", default=QUESTION)
    parser.add_argument("--check-youtube", action="store_true", help="Require citations for the test question.")
    args = parser.parse_args()
    if args.check_youtube and args.question != QUESTION:
        parser.error("--check-youtube requires the default question")
    load_dotenv()
    client = openai_client()
    response = client.responses.create(
        model=os.getenv("OPENAI_MODEL") or "gpt-5.4-mini",
        instructions=Path(__file__).with_name("assistant_prompt.txt").read_text(encoding="utf-8").strip(),
        input=args.question,
        tools=[{"type": "file_search", "vector_store_ids": [store_id(client)], "max_num_results": 8}],
        tool_choice="required",
        store=False,
    )
    print(response.output_text)
    if args.check_youtube:
        citations = [
            annotation
            for item in response.output if item.type == "message"
            for content in item.content if content.type == "output_text"
            for annotation in content.annotations if annotation.type == "file_citation"
        ]
        url_lines = [line for line in response.output_text.splitlines() if "Article URL:" in line]
        urls = re.findall(r"https?://[^\s>\])]+", "\n".join(url_lines))
        cited_youtube_file = any(citation.filename.startswith(f"{YOUTUBE_ARTICLE_ID}-") for citation in citations)
        cited_youtube_url = any(
            re.match(rf"https://support\.optisigns\.com/hc/en-us/articles/{YOUTUBE_ARTICLE_ID}(?:-|$)", url)
            for url in urls
        )
        if not (cited_youtube_file and cited_youtube_url and len(urls) <= 3):
            parser.exit(1, "\nYouTube check failed: expected the guide's file citation and its source URL.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
