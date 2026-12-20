"""Release isolation and fail-closed tests for same-origin frontend hosting."""

import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from baijiaan.api import frontend


class FrontendHostingTests(unittest.TestCase):
    def setUp(self):
        self.project = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.site = self.project / "frontend" / "releases" / "rc1"
        self.site.mkdir(parents=True)
        self.index = self.site / "index.html"
        self.index.write_text("<title>百家安</title>", encoding="utf-8")
        self.enterContext(patch.object(frontend, "PROJECT_ROOT", self.project))

    def client(self, folder="frontend/releases/rc1"):
        app = FastAPI()
        with patch.dict(os.environ, {"BAIJIAAN_FRONTEND_DIR": folder}):
            frontend.mount_frontend(app)
        return self.enterContext(TestClient(app, base_url="https://example.org"))

    def test_explicit_opt_in_and_no_catch_all(self):
        dist = self.project / "frontend" / "dist"
        dist.mkdir()
        (dist / "index.html").write_text("legacy")
        (dist / "old.zip").write_bytes(b"private")
        client = self.client("")
        self.assertEqual(client.get("/api/v1/frontend/status").json(), {
            "ready": False, "state": "pending", "entry": "/demo/",
        })
        self.assertIn("在线前端尚未发布", client.get("/demo/").text)
        for path in ("/demo/index.html", "/demo/old.zip", "/", "/api/v1/demo", "/mcp", "/ws"):
            self.assertEqual(client.get(path).status_code, 404, path)

    def test_release_and_module_assets(self):
        assets = self.site / "assets"
        assets.mkdir()
        (assets / "小安.png").write_bytes(b"image")
        (assets / "app.js").write_bytes(b"export default 1")
        client = self.client()
        response = client.get("/demo", follow_redirects=False)
        self.assertEqual(response.status_code, 307)
        self.assertEqual(response.headers["location"], "/demo/")
        self.assertEqual(client.get("/api/v1/frontend/status").json(), {
            "ready": True, "state": "ready", "entry": "/demo/",
        })
        for path in ("/demo/", "/demo/index.html"):
            html = client.get(path)
            self.assertIn("百家安", html.text)
            self.assertEqual(html.headers["x-content-type-options"], "nosniff")
            self.assertIn("microphone=(self)", html.headers["permissions-policy"])
            self.assertEqual(client.post(path).status_code, 405)
        self.assertEqual(client.get("/demo/assets/小安.png").content, b"image")
        head = client.head("/demo/assets/app.js")
        self.assertEqual(head.status_code, 200)
        self.assertTrue(head.headers["content-type"].startswith("text/javascript"))
        self.assertEqual(head.content, b"")
        self.assertEqual(client.get("/demo/no-such-route").status_code, 404)

    def test_invalid_release_cannot_publish_any_file(self):
        for directory in (self.project, self.site.parent.parent, self.project / "other", self.site / ".old"):
            directory.mkdir(exist_ok=True)
            (directory / "index.html").write_text("private")
            client = self.client(str(directory))
            self.assertFalse(client.get("/api/v1/frontend/status").json()["ready"], directory)
            self.assertEqual(client.get("/demo/index.html").status_code, 404)
        client = self.client()
        (self.site / "asset.js").write_text("private")
        self.index.write_bytes(b"")
        self.assertEqual(client.get("/demo/asset.js").status_code, 404)
        self.index.unlink()
        self.assertFalse(client.get("/api/v1/frontend/status").json()["ready"])

    def test_only_reviewable_static_types_and_clean_paths(self):
        (self.site.parent / "private.js").write_text("private")
        (self.site / ".internal").mkdir()
        files = (".env", "old.zip", "app.js.map", ".secret.js", ".internal/app.js",
                 "credentials.json", "backup.py", "foo.html.bak")
        for name in files:
            (self.site / name).write_bytes(b"private")
        client = self.client()
        for path in files + ("%2e%2e/private.js", "%2e%2e%5cprivate.js", "%252e%252e/private.js",
                             "index.html%3Astream.js", "/index.html", "index%00.html"):
            response = client.get("/demo/" + path)
            self.assertEqual(response.status_code, 404, path)
            self.assertNotIn("private", response.text)

    def test_links_blocked_even_when_file_is_inside_release(self):
        client = self.client()
        original = self.site / "original.js"
        original.write_text("private")
        os.link(original, self.site / "mirror.js")
        self.assertEqual(client.get("/demo/mirror.js").status_code, 404)

        # Simulate links in each path component even without Windows symlink privileges.
        lstat = Path.lstat
        for linked in (self.site.parent, self.site, self.index):
            def link_stat(path, linked=linked):
                record = lstat(path)
                if path == linked:
                    return os.stat_result((stat.S_IFLNK,) + tuple(record)[1:])
                return record
            with patch.object(Path, "lstat", link_stat):
                self.assertFalse(client.get("/api/v1/frontend/status").json()["ready"], linked)
                self.assertEqual(client.get("/demo/index.html").status_code, 404)
