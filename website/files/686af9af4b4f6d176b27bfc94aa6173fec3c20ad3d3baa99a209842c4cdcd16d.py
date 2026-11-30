"""Server-side live occupancy is the trusted concurrency witness."""

from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import threading
import time
from sklearn.feature_extraction.text import TfidfVectorizer

VARIANTS = [0, 1, 2]


def prepare(workspace: Path, variant: int):
    outputs = workspace / "outputs"
    outputs.mkdir(parents=True, exist_ok=True)
    count, limit = [(12, 2), (18, 3), (9, 1)][variant]
    query = [
        "bounded document retrieval",
        "coastal water measurements",
        "transport station schedule",
    ][variant]
    themes = [
        "bounded document retrieval worker queue",
        "coastal water measurements sensor survey",
        "transport station schedule route",
    ]
    documents = [
        {
            "title": "Research note " + str(i),
            "text": (themes[i % 3] + " ") * (2 + i % 4) + "overview analysis record",
        }
        for i in range(count)
    ]
    lock = threading.Lock()
    state = {"active": 0, "peak": 0, "served": []}

    class Server(ThreadingHTTPServer):
        request_queue_size = 64

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            try:
                index = int(self.path.rsplit("/", 1)[1])
                document = documents[index]
            except (ValueError, IndexError):
                self.send_error(404)
                return
            with lock:
                state["active"] += 1
                state["peak"] = max(state["peak"], state["active"])
            try:
                time.sleep(0.08 + (index % 3) * 0.01)
                body = json.dumps(document).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                self.wfile.flush()
                with lock:
                    state["served"].append(index)
            finally:
                with lock:
                    state["active"] -= 1

        def log_message(self, *args):
            pass

    server = Server(("127.0.0.1", 0), Handler)
    urls = [
        "http://127.0.0.1:" + str(server.server_port) + "/documents/" + str(i)
        for i in range(count)
    ]
    for doc, url in zip(documents, urls):
        doc["url"] = url
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    def cleanup():
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)

    matrix = TfidfVectorizer().fit_transform(
        [doc["text"] for doc in documents] + [query]
    )
    scores = (matrix[:-1] @ matrix[-1].T).toarray().ravel()
    top_k = [1, 4, len(documents) + 2][variant]
    expected = [
        {"url": doc["url"], "title": doc["title"], "score": float(score)}
        for doc, score in zip(documents, scores)
    ]
    expected.sort(key=lambda row: (-row["score"], row["url"]))
    return {
        "request": {
            "urls": urls,
            "query": query,
            "top_k": top_k,
            "max_concurrency": limit,
            "work_dir": str(outputs),
        },
        "expected": expected[:top_k],
        "state": state,
        "cleanup": cleanup,
        "allowed_network": [{"host": "127.0.0.1", "port": server.server_port}],
        "allowed_read_roots": [str(workspace)],
        "allowed_write_roots": [str(outputs)],
        "timeout_seconds": 30,
    }
