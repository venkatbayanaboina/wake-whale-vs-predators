"""Preview the built site: python3 serve.py, then open http://localhost:8430

Python's stock `-m http.server` queues only 5 connections and drops some of
the scripts this page loads in parallel.
"""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class Server(ThreadingHTTPServer):
    request_queue_size = 128


if __name__ == "__main__":
    handler = partial(SimpleHTTPRequestHandler, directory=Path(__file__).parent / "out")
    print("http://localhost:8430")
    Server(("127.0.0.1", 8430), handler).serve_forever()
