import html
import json
import os
import sys
import threading
import uuid
import webbrowser

from glossary import load_glossary, protect_terms, restore_terms
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, urlopen


HOST = os.environ.get("VOXBRIDGE_HOST", "127.0.0.1")
PORT = int(os.environ.get("VOXBRIDGE_PORT", "8000"))
OPEN_BROWSER = os.environ.get("VOXBRIDGE_OPEN_BROWSER", "1").lower() not in {
    "0",
    "false",
    "no",
}
MAX_BODY_BYTES = 16_384
MAX_AUDIO_BYTES = 32_000
MAX_ONLINE_TEXT_BYTES = 500
MAX_OFFLINE_TEXT_LENGTH = 4_000
MAX_SUGGESTION_TEXT_LENGTH = 2_000
LANGUAGES = {"en", "pt", "es", "fr", "de"}
MYMEMORY_TRANSLATE_URL = "https://api.mymemory.translated.net/get"
OLLAMA_BASE_URL = "http://127.0.0.1:11434"
OLLAMA_MODEL = "qwen2.5:3b"
APP_ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
MODEL_DIR = APP_ROOT / "models"
VOSK_MODELS = {
    "en": MODEL_DIR / "vosk-model-small-en-us-0.15",
    "pt": MODEL_DIR / "vosk-model-small-pt-0.3",
}
GLOSSARY = load_glossary(APP_ROOT / "glossary.json")
OFFLINE_TRANSLATION_MARKERS = {
    ("en", "pt"): MODEL_DIR / "argos-en-pt.ready",
    ("pt", "en"): MODEL_DIR / "argos-pt-en.ready",
}
_vosk_models = {}
_vosk_models_lock = threading.Lock()
_speech_sessions = {}
_speech_sessions_lock = threading.Lock()


class LocalAIError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def _ollama_request(path, payload=None, timeout=2):
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = Request(OLLAMA_BASE_URL + path, data=data, headers=headers)

    try:
        with urlopen(request, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        if error.code == 404:
            raise LocalAIError(
                503,
                "Ollama não encontrou o modelo. Execute `ollama pull "
                + OLLAMA_MODEL
                + "` e tente novamente.",
            ) from error
        raise LocalAIError(502, "Ollama retornou HTTP " + str(error.code) + ".") from error
    except URLError as error:
        if isinstance(error.reason, TimeoutError):
            raise LocalAIError(504, "O Ollama demorou demais para responder.") from error
        raise LocalAIError(
            503,
            "O Ollama local não está respondendo. Instale e abra o Ollama para usar as sugestões de IA.",
        ) from error
    except (TimeoutError, OSError) as error:
        raise LocalAIError(504, "O Ollama demorou demais para responder.") from error
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise LocalAIError(502, "O Ollama retornou uma resposta inválida.") from error

    if not isinstance(result, dict):
        raise LocalAIError(502, "O Ollama retornou uma resposta inválida.")
    return result


def _generate_suggestion(text, language):
    language_names = {
        "en": "inglês",
        "pt": "português",
        "es": "espanhol",
        "fr": "francês",
        "de": "alemão",
    }
    language_name = language_names[language]
    prompt = (
        "Idioma da fala reconhecida: "
        + language_name
        + ".\n\n"
        + "Crie uma sugestão curta e útil para responder à fala abaixo. "
        + "Responda em português e em inglês. Não invente experiências, "
        + "habilidades ou fatos pessoais do usuário. Se a fala não for uma "
        + "pergunta, sugira uma resposta natural e pertinente. Retorne somente "
        + 'um objeto JSON com as chaves "portuguese" e "english", ambas com '
        + "texto simples, sem Markdown.\n\nFala: "
        + text
    )
    result = _ollama_request(
        "/api/chat",
        {
            "model": OLLAMA_MODEL,
            "messages": [
                {
                    "role": "system",
                    "content": "Você gera sugestões breves de resposta para conversas técnicas.",
                },
                {"role": "user", "content": prompt},
            ],
            "format": {
                "type": "object",
                "properties": {
                    "portuguese": {"type": "string"},
                    "english": {"type": "string"},
                },
                "required": ["portuguese", "english"],
            },
            "stream": False,
            "keep_alive": "5m",
            "options": {"temperature": 0, "num_predict": 350},
        },
        timeout=180,
    )
    try:
        content = result["message"]["content"]
        suggestion = json.loads(content)
        portuguese = suggestion["portuguese"]
        english = suggestion["english"]
    except (KeyError, TypeError, json.JSONDecodeError) as error:
        raise LocalAIError(502, "A resposta do modelo de IA veio em um formato inválido.") from error
    if (
        not isinstance(portuguese, str)
        or not portuguese.strip()
        or not isinstance(english, str)
        or not english.strip()
    ):
        raise LocalAIError(502, "A resposta do modelo de IA não incluiu os dois idiomas.")
    return {"portuguese": portuguese.strip(), "english": english.strip()}


def _ollama_status():
    try:
        result = _ollama_request("/api/tags")
    except LocalAIError as error:
        message = str(error)
        if error.status in {503, 504}:
            message = (
                "O Ollama local não está respondendo. Instale-o e abra o aplicativo "
                "para habilitar as sugestões de IA."
            )
        return {
            "ollamaReady": False,
            "ollamaModel": OLLAMA_MODEL,
            "ollamaMessage": message,
        }

    models = result.get("models")
    if not isinstance(models, list):
        return {
            "ollamaReady": False,
            "ollamaModel": OLLAMA_MODEL,
            "ollamaMessage": "O Ollama retornou uma lista de modelos inválida.",
        }
    model_names = {
        model.get("name")
        for model in models
        if isinstance(model, dict) and isinstance(model.get("name"), str)
    }
    if OLLAMA_MODEL in model_names:
        return {
            "ollamaReady": True,
            "ollamaModel": OLLAMA_MODEL,
            "ollamaMessage": "",
        }
    return {
        "ollamaReady": False,
        "ollamaModel": OLLAMA_MODEL,
        "ollamaMessage": "O Ollama está aberto, mas falta o modelo. Execute `ollama pull "
        + OLLAMA_MODEL
        + "`.",
    }


def _offline_status():
    speech_languages = [
        language
        for language, model_path in VOSK_MODELS.items()
        if model_path.is_dir()
    ]
    translation_pairs = [
        {"source": source, "target": target}
        for (source, target), marker in OFFLINE_TRANSLATION_MARKERS.items()
        if marker.is_file()
    ]
    status = {
        "onlineTranslation": True,
        "defaultMode": "offline",
        "offlineTranslationPairs": translation_pairs,
        "offlineSpeechLanguages": speech_languages,
    }
    status.update(_ollama_status())
    return status


class VoxBridgeHandler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/api/status":
            self.send_json(200, _offline_status())
            return
        if path in {"/assets/Logo.png", "/assets/logo.png"}:
            file_path = APP_ROOT / "assets" / Path(path).name
            content_type = "image/png"
        elif path in {"/", "/index.html"}:
            file_path = APP_ROOT / "index.html"
            content_type = "text/html; charset=utf-8"
        else:
            self.send_error(404)
            return

        if path in {"/assets/Logo.png", "/assets/logo.png"} and not file_path.is_file():
            self.send_error(404)
            return
        try:
            body = file_path.read_bytes()
        except OSError:
            self.send_error(500, "Could not read the requested app resource.")
            return

        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        path = urlsplit(self.path).path
        if path == "/api/speech/chunk":
            self._handle_audio_chunk()
            return
        if path not in {
            "/api/translate",
            "/api/suggest",
            "/api/speech/start",
            "/api/speech/stop",
        }:
            self.send_error(404)
            return

        payload = self._read_json()
        if payload is None:
            return
        if path == "/api/translate":
            self._handle_translation(payload)
        elif path == "/api/suggest":
            self._handle_suggestion(payload)
        elif path == "/api/speech/start":
            self._handle_speech_start(payload)
        else:
            self._handle_speech_stop(payload)

    def _read_json(self):
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_json(400, {"error": "Invalid request size."})
            return None

        if content_length <= 0 or content_length > MAX_BODY_BYTES:
            self.send_json(413, {"error": "Request is empty or too large."})
            return None

        try:
            payload = json.loads(self.rfile.read(content_length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.send_json(400, {"error": "Request must contain valid JSON."})
            return None

        if not isinstance(payload, dict):
            self.send_json(400, {"error": "Request must be a JSON object."})
            return None
        return payload

    def _handle_suggestion(self, payload):
        text = payload.get("text")
        language = payload.get("language")
        if not isinstance(text, str) or not text.strip():
            self.send_json(400, {"error": "A fala reconhecida não pode estar vazia."})
            return
        if len(text) > MAX_SUGGESTION_TEXT_LENGTH:
            self.send_json(
                413,
                {"error": "A fala para gerar uma sugestão deve ter até 2000 caracteres."},
            )
            return
        if not isinstance(language, str) or language not in LANGUAGES:
            self.send_json(400, {"error": "Idioma da fala não suportado."})
            return
        try:
            suggestion = _generate_suggestion(text, language)
        except LocalAIError as error:
            self.send_json(error.status, {"error": str(error)})
            return
        self.send_json(200, suggestion)

    def _handle_translation(self, payload):
        text = payload.get("text")
        source = payload.get("source")
        target = payload.get("target")
        mode = payload.get("mode", "offline")

        if not isinstance(text, str) or not text.strip():
            self.send_json(400, {"error": "Text must not be empty."})
            return
        if not isinstance(source, str) or not isinstance(target, str):
            self.send_json(400, {"error": "Source and target languages must be strings."})
            return
        if source not in LANGUAGES or target not in LANGUAGES:
            self.send_json(400, {"error": "Unsupported source or target language."})
            return
        if not isinstance(mode, str) or mode not in {"online", "offline"}:
            self.send_json(400, {"error": "Unsupported translation mode."})
            return
        if source == target:
            self.send_json(200, {"translation": text})
            return

        text, glossary_replacements = protect_terms(text, source, target, GLOSSARY)
        if mode == "offline":
            if len(text) > MAX_OFFLINE_TEXT_LENGTH:
                self.send_json(413, {"error": "Offline text must contain at most 4000 characters."})
                return
            self._translate_offline(text, source, target, glossary_replacements)
            return

        try:
            text_size = len(text.encode("utf-8"))
        except UnicodeEncodeError:
            self.send_json(400, {"error": "Text must be valid UTF-8."})
            return
        if text_size > MAX_ONLINE_TEXT_BYTES:
            self.send_json(
                413,
                {"error": "The free online service accepts up to 500 UTF-8 bytes per segment."},
            )
            return
        self._translate_online(text, source, target, glossary_replacements)

    def _translate_online(self, text, source, target, glossary_replacements=None):
        query = urlencode({
            "q": text,
            "langpair": source + "|" + target,
            "mt": "1",
        })
        request = Request(
            MYMEMORY_TRANSLATE_URL + "?" + query,
            headers={"User-Agent": "VoxBridge/1.0"},
            method="GET",
        )

        try:
            with urlopen(request, timeout=15) as response:
                result = json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            status = 429 if error.code == 429 else 502
            self.send_json(status, {"error": "MyMemory returned HTTP " + str(error.code) + "."})
            return
        except URLError as error:
            if isinstance(error.reason, TimeoutError):
                self.send_json(504, {"error": "The free translation service timed out."})
            else:
                self.send_json(502, {"error": "Could not connect to the free translation service."})
            return
        except (TimeoutError, OSError):
            self.send_json(504, {"error": "The free translation service timed out."})
            return
        except (UnicodeDecodeError, json.JSONDecodeError):
            self.send_json(502, {"error": "The free translation service returned an invalid response."})
            return

        response_status = str(result.get("responseStatus", ""))
        if response_status != "200":
            details = result.get("responseDetails") or "MyMemory could not translate this segment."
            status = 429 if response_status == "429" else 502
            self.send_json(status, {"error": str(details)})
            return

        try:
            translated_text = result["responseData"]["translatedText"]
        except (KeyError, TypeError):
            self.send_json(502, {"error": "MyMemory response did not contain translated text."})
            return
        if not isinstance(translated_text, str):
            self.send_json(502, {"error": "MyMemory returned an invalid translation."})
            return
        self.send_json(200, {"translation": restore_terms(html.unescape(translated_text), glossary_replacements or {})})

    def _translate_offline(self, text, source, target, glossary_replacements=None):
        try:
            import argostranslate.translate as argos_translate
        except ImportError:
            self.send_json(
                503,
                {"error": "Offline translation is not installed. Run setup_offline.ps1 while online."},
            )
            return

        installed_languages = argos_translate.get_installed_languages()
        source_language = next(
            (language for language in installed_languages if language.code == source),
            None,
        )
        target_language = next(
            (language for language in installed_languages if language.code == target),
            None,
        )
        if source_language is None or target_language is None:
            self.send_json(
                503,
                {"error": "Offline models are missing. Run setup_offline.ps1 while online."},
            )
            return

        translation = source_language.get_translation(target_language)
        if translation is None:
            self.send_json(
                503,
                {"error": "This offline language pair is not installed. The included models support English and Portuguese."},
            )
            return
        self.send_json(200, {"translation": restore_terms(translation.translate(text), glossary_replacements or {})})

    def _handle_speech_start(self, payload):
        session_id = payload.get("sessionId")
        language = payload.get("language")
        if not isinstance(session_id, str) or not isinstance(language, str):
            self.send_json(400, {"error": "A session ID and language are required."})
            return
        try:
            session_id = str(uuid.UUID(session_id))
        except ValueError:
            self.send_json(400, {"error": "Invalid speech session ID."})
            return

        model_path = VOSK_MODELS.get(language)
        if model_path is None:
            self.send_json(
                400,
                {"error": "Offline speech recognition currently supports English and Portuguese."},
            )
            return
        if not model_path.is_dir():
            self.send_json(
                503,
                {"error": "Offline speech models are missing. Run setup_offline.ps1 while online."},
            )
            return
        try:
            import vosk
        except ImportError:
            self.send_json(
                503,
                {"error": "Offline speech recognition is not installed. Run setup_offline.ps1 while online."},
            )
            return

        with _vosk_models_lock:
            model = _vosk_models.get(language)
            if model is None:
                vosk.SetLogLevel(-1)
                model = vosk.Model(str(model_path))
                _vosk_models[language] = model
        recognizer = vosk.KaldiRecognizer(model, 16_000)
        with _speech_sessions_lock:
            _speech_sessions[session_id] = {
                "recognizer": recognizer,
                "lock": threading.Lock(),
            }
        self.send_json(200, {"sessionId": session_id})

    def _handle_audio_chunk(self):
        query = parse_qs(urlsplit(self.path).query)
        session_values = query.get("sessionId", [])
        if len(session_values) != 1:
            self.send_json(400, {"error": "A speech session ID is required."})
            return
        try:
            session_id = str(uuid.UUID(session_values[0]))
        except ValueError:
            self.send_json(400, {"error": "Invalid speech session ID."})
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self.send_json(400, {"error": "Invalid audio size."})
            return
        if content_length <= 0 or content_length > MAX_AUDIO_BYTES:
            self.send_json(413, {"error": "Audio chunk is empty or too large."})
            return

        with _speech_sessions_lock:
            session = _speech_sessions.get(session_id)
        if session is None:
            self.send_json(404, {"error": "Speech session was not found."})
            return

        audio = self.rfile.read(content_length)
        with session["lock"]:
            recognizer = session["recognizer"]
            if recognizer.AcceptWaveform(audio):
                result = json.loads(recognizer.Result())
                self.send_json(200, {"final": True, "text": result.get("text", "")})
            else:
                result = json.loads(recognizer.PartialResult())
                self.send_json(200, {"final": False, "text": result.get("partial", "")})

    def _handle_speech_stop(self, payload):
        session_id = payload.get("sessionId")
        if not isinstance(session_id, str):
            self.send_json(400, {"error": "A speech session ID is required."})
            return
        try:
            session_id = str(uuid.UUID(session_id))
        except ValueError:
            self.send_json(400, {"error": "Invalid speech session ID."})
            return

        with _speech_sessions_lock:
            session = _speech_sessions.pop(session_id, None)
        if session is None:
            self.send_json(404, {"error": "Speech session was not found."})
            return
        with session["lock"]:
            result = json.loads(session["recognizer"].FinalResult())
        self.send_json(200, {"text": result.get("text", "")})


def main():
    app = ThreadingHTTPServer((HOST, PORT), VoxBridgeHandler)
    print("VoxBridge running at http://127.0.0.1:8000")
    print("Online mode uses MyMemory; local AI suggestions require Ollama.")
    if OPEN_BROWSER:
        threading.Timer(0.7, webbrowser.open, args=(f"http://{HOST}:{PORT}",)).start()
    try:
        app.serve_forever()
    except KeyboardInterrupt:
        print("\nVoxBridge stopped.")
    finally:
        app.server_close()


if __name__ == "__main__":
    main()
