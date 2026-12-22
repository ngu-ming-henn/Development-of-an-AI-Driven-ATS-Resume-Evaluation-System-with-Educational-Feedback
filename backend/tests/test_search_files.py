"""Search engine basics: robots.txt, sitemap, link-preview tags and image,
noindex on private pages, and the Google Search Console ownership tag.

The page checks read the source; the file and tag checks call the Flask app.
"""
import importlib
import json
import os
import re
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

with patch.dict(
    os.environ,
    {
        "APP_ENV": "testing",
        "FLASK_SECRET_KEY": "search-files-tests-only-secret-key-value-1234567890",
        "ACCURACY_TESTING_AUTO_EXPORT": "0",
    },
    clear=False,
):
    app_module = importlib.import_module("app")

FRONTEND = BACKEND_DIR.parent / "frontend"
HOME = (FRONTEND / "home_page.html").read_text(encoding="utf-8")
SITE = "https://development-of-an-ai-driven-ats-resume.onrender.com/"


def head_of(source: str) -> str:
    return source[:source.index("</head>")]


class HomePageTagTests(unittest.TestCase):
    def test_title_and_description_name_what_the_site_does(self):
        head = head_of(HOME)
        self.assertIn("<title>Free ATS Resume Checker for CS Students | UTS CS Career Navigator</title>", head)
        description = re.search(r'<meta name="description" content="([^"]+)">', head).group(1)
        self.assertIn("ATS resume checker", description)
        self.assertLessEqual(len(description), 160)

    def test_canonical_and_preview_tags_use_the_live_address(self):
        head = head_of(HOME)
        self.assertIn(f'<link rel="canonical" href="{SITE}">', head)
        self.assertIn(f'<meta property="og:url" content="{SITE}">', head)
        self.assertIn(f'<meta property="og:image" content="{SITE}og-image.png">', head)
        self.assertIn('<meta name="twitter:card" content="summary_large_image">', head)

    def test_structured_data_is_valid_json(self):
        block = re.search(r'<script type="application/ld\+json">(.*?)</script>', head_of(HOME), re.S).group(1)
        data = json.loads(block)
        self.assertEqual(data["@type"], "WebApplication")
        self.assertEqual(data["url"], SITE)
        self.assertEqual(data["offers"]["price"], "0")

    def test_home_page_can_be_indexed(self):
        self.assertNotIn('name="robots"', head_of(HOME))


class PrivatePageTests(unittest.TestCase):
    def test_report_and_admin_pages_stay_out_of_search(self):
        for page in ("analysis_result.html", "job_data_insights.html"):
            source = (FRONTEND / page).read_text(encoding="utf-8")
            with self.subTest(page=page):
                self.assertIn('<meta name="robots" content="noindex">', head_of(source))


class SearchFileRouteTests(unittest.TestCase):
    def setUp(self):
        self.client = app_module.app.test_client()

    def test_robots_allows_crawling_and_names_the_sitemap(self):
        response = self.client.get("/robots.txt")
        self.addCleanup(response.close)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.mimetype.startswith("text/plain"))
        body = response.get_data(as_text=True)
        self.assertIn("Allow: /", body)
        self.assertNotIn("Disallow", body)
        self.assertIn(f"Sitemap: {SITE}sitemap.xml", body)

    def test_sitemap_lists_the_home_page(self):
        response = self.client.get("/sitemap.xml")
        self.addCleanup(response.close)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "application/xml")
        self.assertIn(f"<loc>{SITE}</loc>", response.get_data(as_text=True))

    def test_preview_image_is_a_1200_by_630_png(self):
        response = self.client.get("/og-image.png")
        self.addCleanup(response.close)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.mimetype, "image/png")
        data = response.get_data()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        width, height = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
        self.assertEqual((width, height), (1200, 630))


class GoogleVerificationTests(unittest.TestCase):
    def setUp(self):
        self.client = app_module.app.test_client()

    def test_no_tag_without_the_setting(self):
        with patch.dict(os.environ, {"GOOGLE_SITE_VERIFICATION": ""}):
            for path in ("/", "/home_page.html"):
                with self.subTest(path=path):
                    response = self.client.get(path)
                    self.assertEqual(response.status_code, 200)
                    self.assertNotIn("google-site-verification", response.get_data(as_text=True))

    def test_tag_added_from_the_setting(self):
        token = "Ab3_dE-fGhIjKlMnOpQrStUvWxYz0123456789abcd"
        with patch.dict(os.environ, {"GOOGLE_SITE_VERIFICATION": f"  {token}  "}):
            for path in ("/", "/home_page.html"):
                with self.subTest(path=path):
                    response = self.client.get(path)
                    page = response.get_data(as_text=True)
                    self.assertEqual(response.status_code, 200)
                    self.assertEqual(response.mimetype, "text/html")
                    self.assertIn(f'<meta name="google-site-verification" content="{token}">', head_of(page))
                    self.assertEqual(page.count("google-site-verification"), 1)
                    self.assertIn("no-store", response.headers["Cache-Control"])

    def test_unsafe_setting_is_ignored(self):
        with patch.dict(os.environ, {"GOOGLE_SITE_VERIFICATION": 'abc"><script>alert(1)</script>'}):
            page = self.client.get("/").get_data(as_text=True)
            self.assertNotIn("google-site-verification", page)
            self.assertNotIn("<script>alert(1)</script>", page)


if __name__ == "__main__":
    unittest.main()
