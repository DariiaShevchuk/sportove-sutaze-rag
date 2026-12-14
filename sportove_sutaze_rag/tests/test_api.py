from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import unittest
from sport_rag.config import Settings
from sport_rag.ollama_client import OllamaClient, document_input, query_input


class ApiContractTests(unittest.TestCase):
    """Testuje HTTP protokol so simulovaným serverom; nespúšťa skutočný LLM."""
    def test_embed_and_chat_http_contract(self):
        requests = []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass
            def send_json(self, data):
                body = json.dumps(data).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            def do_GET(self):
                self.send_json({"models": [{"name": "embeddinggemma:latest", "digest": "fixture-digest"}]})
            def do_POST(self):
                data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                requests.append((self.path, data))
                if self.path == "/api/embed":
                    self.send_json({"embeddings": [[1, 2, 3] for text in data["input"]]})
                else:
                    self.send_json({"message": {"thinking": "SEPARATE_INTERNAL_FIELD",
                                                "content": "<think>INLINE_INTERNAL_FIELD [S99]</think>test-response"}})
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            client = OllamaClient(f"http://127.0.0.1:{server.server_address[1]}")
            self.assertEqual(client.model_digest("embeddinggemma"), "fixture-digest")
            self.assertEqual(client.embed("embeddinggemma", ["test"]).shape, (1, 3))
            self.assertEqual(client.chat("qwen3:1.7b", [], {"type": "object"}, Settings()), "test-response")
            self.assertEqual(client.chat("qwen3:4b", [], None, Settings()), "test-response")
            self.assertEqual(client.chat("custom-model", [], None, Settings()), "test-response")
            self.assertFalse(requests[0][1]["truncate"])
            self.assertFalse(requests[1][1]["stream"])
            self.assertFalse(requests[1][1]["think"])
            self.assertEqual(requests[1][1]["model"], "qwen3:1.7b")
            self.assertEqual(requests[1][1]["format"], {"type": "object"})
            self.assertNotIn("format", requests[2][1])
            self.assertEqual(requests[2][1]["options"]["temperature"], 0.7)
            self.assertEqual(requests[2][1]["options"]["top_p"], 0.8)
            self.assertEqual(requests[2][1]["options"]["top_k"], 20)
            self.assertEqual(requests[2][1]["options"]["min_p"], 0)
            self.assertNotIn("think", requests[3][1])
            self.assertEqual(requests[3][1]["options"]["temperature"], 0.1)
            self.assertEqual(query_input("embeddinggemma", "q"), "task: search result | query: q")
            self.assertEqual(document_input("embeddinggemma", {"title": "t", "text": "d"}), "title: t | text: d")
        finally:
            server.shutdown()
            server.server_close()
            worker.join()


if __name__ == "__main__":
    unittest.main()
