# OptiClone

OptiBot mini-clone for the OptiSigns take-home. A one-shot Python job converts public English Zendesk articles to Markdown and synchronizes them with an OpenAI Vector Store. The OpenAI Responses Playground uses File Search and [the required instructions](assistant_prompt.txt).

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

## Docker and daily job

```sh
docker build -t knowledge-index .
docker run --rm --env-file .env knowledge-index
```

GitHub Actions is configured for 20:23 UTC daily and manual dispatch. Set the repository secret `OPENAI_API_KEY` and variable `OPENAI_VECTOR_STORE_ID`. Each completed run writes an `index-summary` artifact. [Workflow logs once deployed](https://github.com/TrungWolford/OptiClone/actions/workflows/daily-index.yml)

## Playground evidence

Ask **How do I add a YouTube video?** in the Responses Playground with the indexed store attached via File Search. The screenshot is pending project access. [Account and screenshot setup](SETUP_ACCESS.md) · [Expected source article](https://support.optisigns.com/hc/en-us/articles/360051014713-How-to-Use-YouTube-with-OptiSigns)
