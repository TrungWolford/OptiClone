import unittest
from dataclasses import replace
from types import SimpleNamespace

from scraper import Article, normalize
from vector_store import MAX_FILE_BYTES, SyncCounts, VectorStore, chunks


class MemoryFiles:
    def __init__(self):
        self.items = {}
        self.uploads = 0
        self.fail_upload = None

    def upload(self, *, file, purpose):
        self.uploads += 1
        if self.uploads == self.fail_upload:
            raise RuntimeError("simulated upload failure")
        return SimpleNamespace(id=f"file-{self.uploads}")

    def create(self, *, file_id, vector_store_id, chunking_strategy, attributes):
        file = SimpleNamespace(id=file_id, status="completed", attributes=attributes)
        self.items[file.id] = file
        return file

    def list(self, *, vector_store_id, limit):
        return list(self.items.values())

    def delete(self, file_id):
        del self.items[file_id]

    def store(self):
        client = SimpleNamespace(
            files=SimpleNamespace(create=self.upload, delete=self.delete),
            vector_stores=SimpleNamespace(files=self),
        )
        return VectorStore(client, "vs_test")


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.article = Article("1", "Example", "https://support.optisigns.com/hc/en-us/articles/1", "Body.")

    def test_normalization_retains_links_and_code(self):
        article = normalize({
            "id": 1,
            "title": "  Example  ",
            "html_url": self.article.url,
            "body": (
                "<nav>Remove me</nav><h2>Setup</h2>"
                '<a href="../setup">Guide</a>'
                '<pre><code class="language-python">  print("a")\n</code></pre>'
            ),
        })
        self.assertNotIn("Remove me", article.markdown)
        self.assertIn("## Setup", article.markdown)
        self.assertIn("[Guide](https://support.optisigns.com/hc/en-us/setup)", article.markdown)
        self.assertIn('```python\n  print("a")\n```', article.markdown)

    def test_chunks_keep_unicode_and_citation(self):
        article = replace(self.article, body="界🙂" * 2000)
        parts = list(chunks(article))
        self.assertGreater(len(parts), 1)
        for part in parts:
            self.assertLessEqual(len(part), MAX_FILE_BYTES)
            self.assertTrue(part.decode().startswith(article.header))
        self.assertEqual("".join(part.decode()[len(article.header):] for part in parts), article.body + "\n")

    def test_delta_resumes_after_partial_update(self):
        files = MemoryFiles()
        added = SyncCounts()
        files.store().sync([self.article], added)
        self.assertEqual(added, SyncCounts(added=1, embedded_files=1, embedded_chunks=1))

        unchanged = SyncCounts()
        files.store().sync([self.article], unchanged)
        self.assertEqual(unchanged, SyncCounts(skipped=1))

        updated = replace(self.article, body="Updated.\n" * 600)
        files.fail_upload = 3
        with self.assertRaisesRegex(RuntimeError, "simulated upload failure"):
            files.store().sync([updated], SyncCounts())
        self.assertEqual({file.attributes["digest"] for file in files.items.values()}, {
            self.article.digest, updated.digest,
        })

        retried = SyncCounts()
        files.store().sync([updated], retried)
        self.assertEqual(retried, SyncCounts(updated=1, embedded_files=1, embedded_chunks=1))
        self.assertEqual({file.attributes["digest"] for file in files.items.values()}, {updated.digest})
