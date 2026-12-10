"""Run this file, then open http://127.0.0.1:8000."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
from catalog import ROOT, products, metadata, sync_catalog
from chatbot import showroom_reply, MODEL_PATH

class Handler(BaseHTTPRequestHandler):
    def send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == '/':
            body = (ROOT / 'web' / 'index.html').read_bytes()
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path == '/api/catalog':
            self.send_json({'products': products(), 'meta': metadata()})
        elif path == '/api/status':
            self.send_json({'model_ready': MODEL_PATH.exists(), 'default_method': 'showroom'})
        else:
            self.send_json({'error': 'Не е пронајдено.'}, 404)

    def do_POST(self):
        if self.path != '/api/chat':
            return self.send_json({'error': 'Не е пронајдено.'}, 404)
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if not 0 < size <= 10000:
                raise ValueError()
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError()
            message = data.get('message')
            if not isinstance(message, str) or not 0 < len(message.strip()) <= 1000:
                raise ValueError()
            answer = showroom_reply(message.strip(), data.get('context'))
            self.send_json(answer)
        except (ValueError, KeyError, TypeError):
            self.send_json({'error': 'Внесете кратко текстуално прашање.'}, 400)
        except Exception as error:
            print('Chat error:', error)
            self.send_json({'error': 'Настана проблем. Обидете се повторно.'}, 500)

def refresh_catalog():
    # Keep the saved prices if the shop is unavailable.
    while True:
        try:
            info = sync_catalog()
            print(f"Updated {info['count']} products")
        except Exception as error:
            print('Using saved catalog:', error)
        time.sleep(900)

if __name__ == '__main__':
    # First run trains the small FAQ model for me.
    if not MODEL_PATH.exists():
        from train import main
        main()
    server = ThreadingHTTPServer(('127.0.0.1', 8000), Handler)
    threading.Thread(target=refresh_catalog, daemon=True).start()
    print('Open http://127.0.0.1:8000 — Ctrl+C to stop')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
