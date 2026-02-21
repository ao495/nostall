import time
from http.server import BaseHTTPRequestHandler, HTTPServer

SLEEP_SEC = 1.2  # intentional delay to simulate slow response


class SlowHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        time.sleep(SLEEP_SEC)
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"slow-ok\n")

    def log_message(self, format, *args):
        return  # suppress logging


if __name__ == "__main__":
    HTTPServer(("0.0.0.0", 8766), SlowHandler).serve_forever()
