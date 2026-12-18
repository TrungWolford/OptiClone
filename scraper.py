import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup
from markdownify import MarkdownConverter
from requests.adapters import HTTPAdapter
from urllib3.util import Retry

ORIGIN = "https://support.optisigns.com"
ARTICLES_URL = f"{ORIGIN}/api/v2/help_center/en-us/articles.json?page%5Bsize%5D=100"
YOUTUBE_ARTICLE_ID = "360051014713"
NON_CONTENT = (
    "nav, aside, footer, script, style, noscript, form, button, "
    '[role="navigation"], .advertisement, .adsbygoogle, [data-ad-slot]'
)


class ArticleConverter(MarkdownConverter):
    def convert_pre(self, el, text, parent_tags):
        code = el.find("code")
        content = (code if code is not None else el).get_text()
        marker = "`" * max(3, 1 + max(map(len, re.findall(r"`+", content)), default=0))
        classes = (code.get("class", []) if code is not None else []) + el.get("class", [])
        language = next(
            (name[9:] for name in classes if re.fullmatch(r"language-[\w+-]+", name)),
            "",
        )
        closing_line = "" if content.endswith("\n") else "\n"
        return f"\n\n{marker}{language}\n{content}{closing_line}{marker}\n\n"


@dataclass(frozen=True)
class Article:
    id: str
    title: str
    url: str
    body: str

    @property
    def header(self):
        return f"# {self.title}\n\nArticle URL: {self.url}\n\n"

    @property
    def markdown(self):
        return self.header + self.body + "\n"

    @property
    def digest(self):
        return hashlib.sha256(self.markdown.encode("utf-8")).hexdigest()

    def save(self, directory: Path):
        path = directory / f"{self.id}.md"
        content = self.markdown.encode("utf-8")
        if path.exists() and path.read_bytes() == content:
            return
        with NamedTemporaryFile(dir=directory, delete=False) as file:
            temporary = Path(file.name)
            try:
                file.write(content)
                file.close()
                temporary.replace(path)
            finally:
                temporary.unlink(missing_ok=True)


def normalize(raw):
    if raw.get("draft") or not raw.get("body") or not raw.get("html_url"):
        return None
    url = raw["html_url"]
    if urlsplit(url).netloc != urlsplit(ORIGIN).netloc:
        raise ValueError(f"Unexpected article host for {raw['id']}")

    soup = BeautifulSoup(raw["body"], "html.parser")
    for element in soup.select(NON_CONTENT):
        if element.parent is not None:
            element.decompose()
    for element in soup.select("a[href], img[src], iframe[src]"):
        attribute = "href" if element.name == "a" else "src"
        target = urljoin(url, element[attribute])
        schemes = ("https", "http", "mailto", "tel") if element.name == "a" else ("https", "http")
        if urlsplit(target).scheme not in schemes:
            del element[attribute]
        elif element.name == "iframe":
            link = soup.new_tag("a", href=target)
            link.string = element.get("title") or "Embedded media"
            element.replace_with(link)
        else:
            element[attribute] = target

    body = ArticleConverter(heading_style="ATX", bullets="-").convert_soup(soup).strip()
    if not body:
        return None
    return Article(str(int(raw["id"])), " ".join(raw["title"].split()), url, body)


def scrape(limit=None):
    articles = {}
    with requests.Session() as session:
        retries = Retry(
            total=4,
            backoff_factor=1,
            status_forcelist=(429, 500, 502, 503, 504),
        )
        session.mount(ORIGIN + "/", HTTPAdapter(max_retries=retries))
        url = ARTICLES_URL
        pages = set()
        while url and (limit is None or len(articles) < limit):
            if url in pages or not url.startswith(ORIGIN + "/api/v2/help_center/"):
                raise RuntimeError(f"Invalid Zendesk pagination URL: {url}")
            pages.add(url)
            response = session.get(url, timeout=45)
            response.raise_for_status()
            page = response.json()
            for raw in page["articles"]:
                article = normalize(raw)
                if article is not None:
                    articles[article.id] = article
                if limit is not None and len(articles) == limit:
                    break
            url = page["links"]["next"] if page["meta"]["has_more"] else None
            if page["meta"]["has_more"] and not url:
                raise RuntimeError("Zendesk reported more articles without a next-page URL")

        if limit is not None and YOUTUBE_ARTICLE_ID not in articles:
            response = session.get(
                f"{ORIGIN}/api/v2/help_center/en-us/articles/{YOUTUBE_ARTICLE_ID}.json",
                timeout=45,
            )
            response.raise_for_status()
            article = normalize(response.json()["article"])
            if article is None:
                raise RuntimeError("The YouTube sanity-check article has no usable content")
            articles[article.id] = article
    if len(articles) < 30 or YOUTUBE_ARTICLE_ID not in articles:
        raise RuntimeError("Expected at least 30 articles including the YouTube guide")
    return articles.values()
