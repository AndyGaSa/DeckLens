"""Public catalog delivery, including a sync or release during first load."""
import unittest
from unittest.mock import patch

from fastapi import Response

import app


class CatalogCacheTests(unittest.TestCase):
    def setUp(self):
        cards = {"TEST-001": dict(name="Test", kind="Leader", color="Blue", key="TEST-001", cost=0)}
        self.enterContext(patch.object(app.v, "catalog", return_value=cards))
        self.enterContext(patch.object(app, "build_id", return_value="build"))
        self.revision = self.enterContext(patch.object(app.catalog_sync, "revision", return_value=10))

    def test_home_preloads_versioned_catalog_and_live_feed(self):
        first = app.home()
        self.assertIn(b'href="/api/catalog?rev=build-10"', first.body)
        self.assertIn(b'href="/api/feed"', first.body)
        self.assertEqual(first.headers["cache-control"], "no-cache")
        self.revision.return_value = 11
        self.assertIn(b'href="/api/catalog?rev=build-11"', app.home().body)

    def test_current_version_reuses_only_public_data(self):
        response = Response()
        cards = app.catalog(response, "build-10")
        self.assertEqual(cards["TEST-001"]["copyLimit"], 1)
        self.assertIn("immutable", response.headers["cache-control"])

    def test_old_or_unversioned_requests_always_refresh(self):
        for rev in [None, "other-10", "build-9"]:
            response = Response()
            app.catalog(response, rev)
            self.assertEqual(response.headers["cache-control"], "no-store")

    def test_sync_in_progress_is_not_cached(self):
        self.revision.side_effect = [10, 11]
        response = Response()
        app.catalog(response, "build-10")
        self.assertEqual(response.headers["cache-control"], "no-store")
