import io
import threading
import unittest
from contextlib import redirect_stdout, redirect_stderr
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from unittest.mock import patch
from urllib.parse import urlencode

from main import ShopHandler


class ServerTests(unittest.TestCase):
    def setUp(self):
        ShopHandler.preview = False
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), ShopHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.addCleanup(setattr, ShopHandler, "preview", False)

    def request(self, method, path, body=None, headers=None):
        conn = HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        try:
            with redirect_stderr(io.StringIO()):
                conn.request(method, path, body, headers or {})
                response = conn.getresponse()
                return response.status, response.getheader("Content-Type"), response.read().decode("utf-8")
        finally:
            conn.close()

    def test_any_get_returns_contacts(self):
        for path in ("/", "/catalog.html", "/unknown?x=1"):
            status, content_type, html = self.request("GET", path)
            self.assertEqual(status, 200)
            self.assertEqual(content_type, "text/html; charset=utf-8")
            self.assertIn("<title>Контакты", html)

    def test_post_prints_all_fields(self):
        data = {"name": "Тест", "email": "test@example.com", "message": "Привет"}
        output = io.StringIO()
        with redirect_stdout(output):
            status, _, html = self.request("POST", "/contacts.html", urlencode(data), {"Content-Type": "application/x-www-form-urlencoded"})
        self.assertEqual(status, 200)
        self.assertIn("Сообщение получено сервером", html)
        for name, value in data.items():
            self.assertIn(f"{name}: {value}", output.getvalue())

    def test_preview_pages(self):
        ShopHandler.preview = True
        for path, title in (("/", "Главная"), ("/catalog.html", "Каталог"), ("/category.html", "Категория 1"), ("/contacts.html", "Контакты")):
            status, _, html = self.request("GET", path)
            self.assertEqual(status, 200)
            self.assertIn(f"<title>{title}", html)

    def test_preview_404(self):
        ShopHandler.preview = True
        status, _, html = self.request("GET", "/missing")
        self.assertEqual(status, 404)
        self.assertIn("Страница не найдена", html)

    def test_500(self):
        original_open = open
        def fail_contacts(path, *args, **kwargs):
            if str(path).endswith("contacts.html"):
                raise OSError("test error")
            return original_open(path, *args, **kwargs)
        with patch("main.open", side_effect=fail_contacts), redirect_stdout(io.StringIO()):
            status, _, html = self.request("GET", "/")
        self.assertEqual(status, 500)
        self.assertIn("Ошибка сервера", html)


if __name__ == "__main__":
    unittest.main()
