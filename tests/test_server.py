import io
import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.request import Request, urlopen
from unittest.mock import patch

import server


class OllamaSuggestionTests(unittest.TestCase):
    def test_logo_asset_is_served_for_the_bundled_ui(self):
        app = ThreadingHTTPServer(("127.0.0.1", 0), server.VoxBridgeHandler)
        thread = threading.Thread(target=app.serve_forever)
        thread.start()
        try:
            with urlopen(
                "http://127.0.0.1:" + str(app.server_port) + "/assets/Logo.png",
                timeout=3,
            ) as response:
                self.assertEqual(response.status, 200)
                self.assertEqual(response.headers["Content-Type"], "image/png")
                self.assertTrue(response.read().startswith(b"\x89PNG\r\n\x1a\n"))
        finally:
            app.shutdown()
            app.server_close()
            thread.join()

    def test_generate_suggestion_uses_local_model_and_returns_bilingual_text(self):
        ollama_response = {
            "message": {
                "content": json.dumps(
                    {
                        "portuguese": "Sugestão em português.",
                        "english": "Suggested answer in English.",
                    }
                )
            }
        }
        with patch(
            "server.urlopen",
            return_value=io.BytesIO(json.dumps(ollama_response).encode("utf-8")),
        ) as urlopen:
            suggestion = server._generate_suggestion("How would you test this API?", "en")

        request = urlopen.call_args.args[0]
        payload = json.loads(request.data.decode("utf-8"))
        self.assertEqual(request.full_url, "http://127.0.0.1:11434/api/chat")
        self.assertEqual(payload["model"], server.OLLAMA_MODEL)
        self.assertEqual(payload["format"]["required"], ["portuguese", "english"])
        self.assertEqual(suggestion["portuguese"], "Sugestão em português.")
        self.assertEqual(suggestion["english"], "Suggested answer in English.")

    def test_status_reports_missing_local_model_with_setup_command(self):
        with patch("server._ollama_request", return_value={"models": []}):
            status = server._ollama_status()

        self.assertFalse(status["ollamaReady"])
        self.assertIn("ollama pull " + server.OLLAMA_MODEL, status["ollamaMessage"])

    def test_status_explains_when_ollama_is_not_running(self):
        with patch(
            "server._ollama_request",
            side_effect=server.LocalAIError(504, "O Ollama demorou demais para responder."),
        ):
            status = server._ollama_status()

        self.assertFalse(status["ollamaReady"])
        self.assertIn("Instale-o e abra o aplicativo", status["ollamaMessage"])

    def test_invalid_model_output_is_reported(self):
        ollama_response = {"message": {"content": '{"portuguese":"Only one language"}'}}
        with patch(
            "server.urlopen",
            return_value=io.BytesIO(json.dumps(ollama_response).encode("utf-8")),
        ):
            with self.assertRaises(server.LocalAIError):
                server._generate_suggestion("How would you test this API?", "en")

    def test_suggestion_endpoint_returns_bilingual_json(self):
        app = ThreadingHTTPServer(("127.0.0.1", 0), server.VoxBridgeHandler)
        thread = threading.Thread(target=app.serve_forever)
        thread.start()
        try:
            request = Request(
                "http://127.0.0.1:"
                + str(app.server_port)
                + "/api/suggest",
                data=json.dumps({"text": "How do you test an API?", "language": "en"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
            )
            suggestion = {
                "portuguese": "Sugestão de teste.",
                "english": "Test suggestion.",
            }
            with patch("server._generate_suggestion", return_value=suggestion):
                with urlopen(request, timeout=3) as response:
                    self.assertEqual(response.status, 200)
                    self.assertEqual(json.loads(response.read()), suggestion)
        finally:
            app.shutdown()
            app.server_close()
            thread.join()


if __name__ == "__main__":
    unittest.main()
