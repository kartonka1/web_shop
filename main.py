"""Учебный HTTP-сервер без сторонних библиотек."""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

TEMPLATES = Path(__file__).resolve().parent / "templates"
PAGES = {"/": "index.html", **{f"/{name}.html": f"{name}.html" for name in ("index", "catalog", "category", "contacts")}}
MAX_BODY = 1024 * 1024


class ShopHandler(BaseHTTPRequestHandler):
    """В обычном режиме любой GET возвращает страницу контактов."""

    preview = False

    def send_html(self, content: str, status: int = 200) -> None:
        body = content.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def render(self, filename: str, status: int = 200, success: bool = False) -> None:
        try:
            with open(TEMPLATES / filename, encoding="utf-8") as file:
                content = file.read()
        except (OSError, UnicodeError) as error:
            print(f"Ошибка чтения шаблона: {error}", flush=True)
            status = 500
            try:
                with open(TEMPLATES / "500.html", encoding="utf-8") as file:
                    content = file.read()
            except (OSError, UnicodeError):
                content = "<!doctype html><html lang='ru'><meta charset='utf-8'><h1>500 — Ошибка сервера</h1></html>"
        if success and status == 200:
            content = content.replace(
                '<div class="row g-5 mx-auto"',
                '<div class="alert alert-success mx-auto" style="max-width: 1000px" role="alert">Сообщение получено сервером.</div>\n'
                '<div class="row g-5 mx-auto"',
                1,
            )
        self.send_html(content, status)

    def do_GET(self) -> None:
        if not self.preview:
            self.render("contacts.html")
            return
        # Дополнительный режим: переход между всеми макетами и страница 404.
        filename = PAGES.get(urlsplit(self.path).path)
        if filename is None:
            self.render("404.html", 404)
        else:
            self.render(filename)

    def do_POST(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 0 or length > MAX_BODY:
                raise ValueError("Недопустимый размер запроса")
            raw = self.rfile.read(length).decode("utf-8")
        except (ValueError, UnicodeError):
            self.send_html("<h1>400 — Некорректный запрос</h1>", 400)
            return
        if self.headers.get_content_type() == "application/x-www-form-urlencoded":
            data = parse_qs(raw, keep_blank_values=True)
            print("Получены данные формы:", flush=True)
            for field, values in data.items():
                for value in values:
                    print(f"{field}: {value}", flush=True)
        else:
            print(f"Получены данные POST: {raw}", flush=True)
        self.render("contacts.html", success=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Учебный интернет-магазин")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--preview", action="store_true", help="Включить навигацию между макетами")
    args = parser.parse_args()
    ShopHandler.preview = args.preview
    with ThreadingHTTPServer(("127.0.0.1", args.port), ShopHandler) as server:
        print(f"Сервер запущен: http://127.0.0.1:{args.port}", flush=True)
        print("Режим: " + ("просмотр всех страниц" if args.preview else "любой GET возвращает контакты"), flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("\nСервер остановлен.")


if __name__ == "__main__":
    main()
