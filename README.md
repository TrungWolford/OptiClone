# OptiClone

OptiBot mini-clone for the OptiSigns take-home. A one-shot Python job converts public English Zendesk articles to Markdown and synchronizes them with an OpenAI Vector Store. The OpenAI Responses Playground uses File Search and [the required instructions](assistant_prompt.txt).

![End-to-end pipeline from Zendesk articles to cited OptiBot answers through OpenAI File Search](docs/pipeline-e2e.png)

## Local run

Use Python 3.13. Copy `.env.example` to `.env` and set `API_KEY`. Set `VECTOR_STORE_ID` to target an existing store explicitly. With only the key configured, the job reuses or creates the store named **OptiBot knowledge base**. Run `python main.py --create-store` to print its ID without scraping.

```sh
python -m pip install -r requirements.txt
python main.py --scrape-only --limit 30
python main.py
python ask.py --check-youtube
python -m unittest -v
```

Markdown is saved in `articles/` using Zendesk IDs. Links resolve against the original article, and headings, fenced code and source URLs are retained. The default run scans all public English articles. `--limit` is for smaller checks and always includes the YouTube guide.

The store tracks SHA-256 hashes of normalized Markdown and chunk numbers. This lets fresh runners skip unchanged articles and resume partial uploads. Previous files remain indexed until their replacement is ready. Uploads have at most 3,500 UTF-8 bytes, repeat the title and URL, and split at line breaks or spaces where possible. OpenAI indexes each upload as one chunk with a 4,096-token limit and zero overlap. Each run logs `added`, `updated`, `skipped`, `embedded_files`, and `embedded_chunks`.

The first API upload added **31 source articles**. Python split them into **137 Markdown files**, one chunk per file, and counted each new chunk after OpenAI reported the file as `completed`. The job printed `embedded_files=137` and `embedded_chunks=137` in its run summary. [Original upload summary](docs/initial-upload.json)

## Docker and daily job

```sh
docker build -t knowledge-index .
docker run --rm --env-file .env knowledge-index
```

One Fly Machine runs the full index on a `daily` schedule in Singapore and stops when Python exits. Fly Secrets supply the API key and vector store ID. Check the schedule with `fly machine status 2862707b5615e8 -a cedar-index-7c91 --json` and read the logs with `fly logs -a cedar-index-7c91`. GitHub Actions supports manual runs. [Fly Machine](https://fly.io/apps/cedar-index-7c91/machines/2862707b5615e8)

The cloud demo on December 18, 2026 checked 31 articles, skipped all 31 and exited with code 0. [Run log](docs/fly-demo.log) · [Video of the log and schedule check](docs/fly-demo.webm)

[Screenshot of the Fly run and daily schedule](docs/fly-demo.png)

## Playground evidence

The Playground answer to **How do I add a YouTube video?** cites the [OptiSigns YouTube guide](https://support.optisigns.com/hc/en-us/articles/360051014713-How-to-Use-YouTube-with-OptiSigns).

[![Playground answer with File Search citations](docs/Playground-UI.jpg)](docs/Playground-UI.jpg)
