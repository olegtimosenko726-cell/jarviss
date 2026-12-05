#!/usr/bin/env python3
"""
Локальный ИИ-помощник «Джарвис» (настольное приложение Tkinter + голосовой и текстовый режим).
Возможности:
- Адаптивный интерфейс (все кнопки и поля видны при любом размере окна).
- Темы оформления: Чёрная, Белая, Звёздное небо и Свой фон (любое изображение).
- Мгновенный запуск музыки и видео (play_youtube / random_youtube).
- Ответы на любые вопросы через Gemini / Ollama / OpenAI + встроенный поиск по Википедии без ключа.
- Активация только после триггерного слова «Джарвис» (настраивается через require_wake_word).
"""

import datetime
import difflib
import json
import os
import platform
import queue
import random
import re
import subprocess
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


BASE_DIR = (
    Path(sys.executable).resolve().parent
    if getattr(sys, "frozen", False)
    else Path(__file__).resolve().parent
)
CONFIG_PATH = BASE_DIR / "commands.json"
APP_VERSION = "1.2.3"

FILLER_WORDS = {
    "пожалуйста",
    "плиз",
    "можешь",
    "сможешь",
    "быстро",
    "давай",
    "слушай",
    "мне",
    "сейчас",
    "ну",
    "попробуй",
    "хочу",
    "надо",
    "нужно",
    "какой",
    "какую",
    "нибудь",
    "какой-нибудь",
    "какую-нибудь",
    "бы",
    "ли",
    "а",
    "и",
    "вот",
    "тут",
    "там",
    "будь",
    "ласка",
    "мені",
    "зараз",
    "please",
    "can",
    "you",
    "the",
    "a",
    "an",
    "me",
    "now",
}

QUESTION_STARTERS = {
    "что",
    "кто",
    "почему",
    "зачем",
    "как",
    "когда",
    "где",
    "сколько",
    "какой",
    "какая",
    "какие",
    "расскажи",
    "объясни",
    "що",
    "хто",
    "чому",
    "навіщо",
    "коли",
    "де",
    "скільки",
    "поясни",
    "what",
    "who",
    "why",
    "how",
    "when",
    "where",
    "explain",
}

ACTION_SYNONYMS = {
    "включи": "открой",
    "включить": "открой",
    "включай": "открой",
    "вруби": "открой",
    "врубай": "открой",
    "запусти": "открой",
    "запустить": "открой",
    "запускай": "открой",
    "открыть": "открой",
    "открывай": "открой",
    "покажи": "найди",
    "показать": "найди",
    "поищи": "найди",
    "найти": "найди",
    "погугли": "загугли",
    "выруби": "выключи",
    "отключи": "выключи",
    "увімкни": "открой",
    "ввімкни": "открой",
    "відкрий": "открой",
    "відкрити": "открой",
    "увімкнути": "открой",
    "знайди": "найди",
    "пошукай": "найди",
    "вимкни": "выключи",
    "open": "открой",
    "launch": "открой",
    "start": "открой",
    "play": "открой",
    "find": "найди",
    "search": "найди",
    "google": "загугли",
}

THEMES = {
    "dark": {
        "label": "🌑 Чёрная",
        "bg": "#0B0F19",
        "panel": "#141B2D",
        "chat_bg": "#0F1626",
        "fg": "#F3F4F6",
        "muted": "#9CA3AF",
        "btn_bg": "#1F2937",
        "btn_hover": "#374151",
        "btn_fg": "#F9FAFB",
        "entry_bg": "#1F2937",
        "user": "#60A5FA",
        "bot": "#34D399",
        "sys": "#9CA3AF",
        "accent": "#10B981",
        "voice": "#2563EB",
    },
    "light": {
        "label": "☀️ Белая",
        "bg": "#F3F4F6",
        "panel": "#FFFFFF",
        "chat_bg": "#FFFFFF",
        "fg": "#111827",
        "muted": "#6B7280",
        "btn_bg": "#E5E7EB",
        "btn_hover": "#D1D5DB",
        "btn_fg": "#111827",
        "entry_bg": "#F9FAFB",
        "user": "#2563EB",
        "bot": "#059669",
        "sys": "#6B7280",
        "accent": "#10B981",
        "voice": "#2563EB",
    },
    "starry": {
        "label": "🌌 Звёздное небо",
        "bg": "#040714",
        "panel": "#0B1126",
        "chat_bg": "#070B1E",
        "fg": "#E2E8F0",
        "muted": "#94A3B8",
        "btn_bg": "#162044",
        "btn_hover": "#25346B",
        "btn_fg": "#F8FAFC",
        "entry_bg": "#0F1733",
        "user": "#38BDF8",
        "bot": "#A78BFA",
        "sys": "#94A3B8",
        "accent": "#6366F1",
        "voice": "#3B82F6",
    },
    "custom": {
        "label": "🖼️ Свой фон",
        "bg": "#0B0F19",
        "panel": "#141B2D",
        "chat_bg": "#0F1626",
        "fg": "#F3F4F6",
        "muted": "#CBD5E1",
        "btn_bg": "#1F2937",
        "btn_hover": "#374151",
        "btn_fg": "#F9FAFB",
        "entry_bg": "#1F2937",
        "user": "#60A5FA",
        "bot": "#34D399",
        "sys": "#CBD5E1",
        "accent": "#10B981",
        "voice": "#2563EB",
    },
}


def load_config(path: Path = CONFIG_PATH) -> Dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(
            f"Файл конфигурации не найден: {path}\n"
            "Положите commands.json рядом с assistant.py."
        )
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_config(config: Dict[str, Any], path: Path = CONFIG_PATH) -> None:
    with path.open("w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)


class VoiceEngine:
    """Голосовой ввод/вывод с непрерывным прослушиванием (фулл-тайм) без pyaudio."""

    def __init__(self, language: str = "ru-RU", languages: Optional[List[str]] = None) -> None:
        self.language = language
        self.languages = languages or ["ru-RU", "uk-UA", "en-US"]
        self.stt_available = False
        self.tts_available = False
        self._has_pyaudio = False
        self._recognizer = None
        self._sr = None
        self._tts = None
        self.last_error_fatal = False
        self.last_status = ""

        try:
            import speech_recognition as sr  # type: ignore

            self._sr = sr
            self._recognizer = sr.Recognizer()
            self._recognizer.pause_threshold = 0.8
            self.stt_available = True
            try:
                import pyaudio  # type: ignore  # noqa: F401

                self._has_pyaudio = True
            except ImportError:
                self._has_pyaudio = False
        except ImportError:
            pass

        try:
            import pyttsx3  # type: ignore

            self._tts = pyttsx3.init()
            self._tts.setProperty("rate", 175)
            self.tts_available = True
        except Exception:
            pass

    def speak(self, text: str) -> None:
        if not self.tts_available or self._tts is None:
            return
        try:
            self._tts.say(text)
            self._tts.runAndWait()
        except Exception:
            pass

    def _listen_windows_continuous(
        self, stop_check: Optional[Any] = None
    ) -> Optional[Any]:
        import collections
        import ctypes
        import math
        import struct
        import time
        from ctypes import wintypes

        winmm = ctypes.windll.winmm  # type: ignore[attr-defined]

        class WAVEFORMATEX(ctypes.Structure):
            _fields_ = [
                ("wFormatTag", wintypes.WORD),
                ("nChannels", wintypes.WORD),
                ("nSamplesPerSec", wintypes.DWORD),
                ("nAvgBytesPerSec", wintypes.DWORD),
                ("nBlockAlign", wintypes.WORD),
                ("wBitsPerSample", wintypes.WORD),
                ("cbSize", wintypes.WORD),
            ]

        class WAVEHDR(ctypes.Structure):
            _fields_ = [
                ("lpData", ctypes.c_void_p),
                ("dwBufferLength", wintypes.DWORD),
                ("dwBytesRecorded", wintypes.DWORD),
                ("dwUser", ctypes.c_size_t),
                ("dwFlags", wintypes.DWORD),
                ("dwLoops", wintypes.DWORD),
                ("lpNext", ctypes.c_void_p),
                ("reserved", ctypes.c_size_t),
            ]

        sample_rate = 16000
        chunk_samples = 1600
        chunk_bytes = chunk_samples * 2

        wfx = WAVEFORMATEX(1, 1, sample_rate, sample_rate * 2, 2, 16, 0)
        h_wave = wintypes.HANDLE()

        res = winmm.waveInOpen(
            ctypes.byref(h_wave),
            0xFFFFFFFF,
            ctypes.byref(wfx),
            0,
            0,
            0,
        )
        if res != 0:
            return None

        num_bufs = 4
        raw_bufs = [ctypes.create_string_buffer(chunk_bytes) for _ in range(num_bufs)]
        hdrs = []
        for buf in raw_bufs:
            hdr = WAVEHDR()
            hdr.lpData = ctypes.addressof(buf)
            hdr.dwBufferLength = chunk_bytes
            winmm.waveInPrepareHeader(h_wave, ctypes.byref(hdr), ctypes.sizeof(hdr))
            winmm.waveInAddBuffer(h_wave, ctypes.byref(hdr), ctypes.sizeof(hdr))
            hdrs.append((hdr, buf))

        winmm.waveInStart(h_wave)

        pre_roll: collections.deque[bytes] = collections.deque(maxlen=5)
        recorded_chunks: List[bytes] = []
        speaking = False
        silent_chunks = 0
        noise_samples: List[float] = []
        threshold = 450.0

        try:
            while True:
                if stop_check is not None and not stop_check():
                    return None
                for hdr, buf in hdrs:
                    if hdr.dwFlags & 0x00000001:
                        data = ctypes.string_at(hdr.lpData, hdr.dwBytesRecorded or chunk_bytes)
                        hdr.dwFlags &= ~0x00000001
                        winmm.waveInAddBuffer(h_wave, ctypes.byref(hdr), ctypes.sizeof(hdr))

                        if len(data) < 2:
                            continue
                        samples = struct.unpack(f"<{len(data) // 2}h", data)
                        rms = math.sqrt(sum(s * s for s in samples) / len(samples))

                        if len(noise_samples) < 5:
                            noise_samples.append(rms)
                            if len(noise_samples) == 5:
                                avg_noise = sum(noise_samples) / 5.0
                                threshold = min(max(90.0, avg_noise * 1.4), 650.0)
                            pre_roll.append(data)
                            continue

                        if not speaking:
                            pre_roll.append(data)
                            if rms > threshold:
                                speaking = True
                                silent_chunks = 0
                                recorded_chunks.extend(pre_roll)
                        else:
                            recorded_chunks.append(data)
                            if rms <= threshold:
                                silent_chunks += 1
                                if silent_chunks >= 7:
                                    pcm = b"".join(recorded_chunks)
                                    return self._sr.AudioData(pcm, sample_rate, 2)
                            else:
                                silent_chunks = 0
                            if len(recorded_chunks) >= 120:
                                pcm = b"".join(recorded_chunks)
                                return self._sr.AudioData(pcm, sample_rate, 2)
                time.sleep(0.02)
        finally:
            winmm.waveInReset(h_wave)
            for hdr, _ in hdrs:
                winmm.waveInUnprepareHeader(h_wave, ctypes.byref(hdr), ctypes.sizeof(hdr))
            winmm.waveInClose(h_wave)

    def _record_windows_wav(self, seconds: int = 5) -> Optional[Path]:
        import ctypes
        import tempfile
        import time

        winmm = ctypes.windll.winmm  # type: ignore[attr-defined]
        winmm.mciSendStringW.argtypes = [
            ctypes.c_wchar_p,
            ctypes.c_wchar_p,
            ctypes.c_uint,
            ctypes.c_void_p,
        ]
        winmm.mciSendStringW.restype = ctypes.c_uint

        tmp_path = Path(tempfile.gettempdir()) / "assistant_mic.wav"
        alias = "assistant_mic"

        def mci(cmd: str) -> int:
            return int(winmm.mciSendStringW(cmd, None, 0, None))

        try:
            tmp_path.unlink(missing_ok=True)
            mci(f"close {alias}")
            err = mci(f"open new Type waveaudio Alias {alias}")
            if err != 0:
                self.last_error_fatal = True
                self.last_status = f"Не удалось открыть микрофон (MCI код {err})."
                return None

            err = mci(f"record {alias}")
            if err == 322:
                mci(
                    f"set {alias} bitspersample 16 channels 2 "
                    "samplespersec 44100 alignment 4 bytespersec 176400"
                )
                err = mci(f"record {alias}")
            if err != 0:
                self.last_error_fatal = True
                self.last_status = f"Ошибка старта записи (MCI код {err})."
                mci(f"close {alias}")
                return None

            time.sleep(seconds)
            mci(f"stop {alias}")
            err = mci(f'save {alias} "{tmp_path}" wait')
            mci(f"close {alias}")
            if err != 0 or not tmp_path.exists():
                self.last_status = f"Не удалось сохранить запись (MCI код {err})."
                return None
            return tmp_path
        except Exception as e:
            self.last_status = f"Ошибка записи с микрофона: {e}"
            mci(f"close {alias}")
            return None

    def _recognize_multilang(self, audio: Any) -> Optional[str]:
        """Распознаёт речь параллельно на русском, украинском и английском, выбирая лучший вариант."""
        import concurrent.futures

        langs = self.languages if self.language == "auto" else [self.language]
        if len(langs) == 1:
            return self._recognizer.recognize_google(audio, language=langs[0])

        def try_lang(lang: str) -> Tuple[float, str]:
            try:
                res = self._recognizer.recognize_google(audio, language=lang, show_all=True)
                if isinstance(res, dict) and res.get("alternative"):
                    best = res["alternative"][0]
                    conf = float(best.get("confidence", 0.75))
                    transcript = str(best.get("transcript", "")).strip()
                    if transcript:
                        return conf, transcript
            except Exception:
                pass
            return 0.0, ""

        with concurrent.futures.ThreadPoolExecutor(max_workers=len(langs)) as pool:
            results = list(pool.map(try_lang, langs))

        best_conf, best_text = max(results, key=lambda x: x[0], default=(0.0, ""))
        if best_text:
            return best_text
        raise self._sr.UnknownValueError()

    def listen(
        self,
        timeout: int = 5,
        phrase_time_limit: int = 12,
        stop_check: Optional[Any] = None,
    ) -> Optional[str]:
        self.last_error_fatal = False
        self.last_status = ""
        if not self.stt_available or self._sr is None or self._recognizer is None:
            return None
        try:
            if self._has_pyaudio:
                with self._sr.Microphone() as source:
                    self._recognizer.adjust_for_ambient_noise(source, duration=0.4)
                    audio = self._recognizer.listen(
                        source, timeout=None, phrase_time_limit=phrase_time_limit
                    )
            elif platform.system() == "Windows":
                audio = self._listen_windows_continuous(stop_check=stop_check)
                if audio is None:
                    if stop_check is not None and not stop_check():
                        return None
                    wav_path = self._record_windows_wav(seconds=timeout)
                    if wav_path is None:
                        return None
                    with self._sr.AudioFile(str(wav_path)) as source:
                        audio = self._recognizer.record(source)
            else:
                return None

            return self._recognize_multilang(audio)
        except self._sr.UnknownValueError:
            self.last_status = "Слушаю постоянно..."
            return None
        except self._sr.RequestError as e:
            self.last_status = f"Ошибка сервиса распознавания: {e}"
            return None
        except Exception as e:
            self.last_status = f"Ошибка голосового ввода: {e}"
            return None


class AIBackend:
    """Клиент для ИИ-ответов (Gemini / Ollama / OpenAI) + бесплатный ответ из Википедии без ключа."""

    def __init__(self, ai_config: Dict[str, Any]) -> None:
        self.provider = ai_config.get("provider", "gemini").lower()
        self.model = ai_config.get("model", "gemini-2.5-flash")
        self.gemini_api_key = str(ai_config.get("gemini_api_key", "")).strip()
        self.smart_routing = bool(ai_config.get("smart_routing", True))
        self.system_prompt = ai_config.get(
            "system_prompt",
            "Ты полезный персональный ИИ-помощник Джарвис. Отвечай кратко и по делу на русском языке.",
        )
        self.ollama_url = ai_config.get(
            "ollama_url", "http://localhost:11434/api/generate"
        )
        self.openai_base_url = ai_config.get(
            "openai_base_url", "https://api.openai.com/v1"
        ).rstrip("/")

    def _get_gemini_key(self) -> str:
        return self.gemini_api_key or os.getenv("GEMINI_API_KEY", "").strip()

    def is_configured(self) -> bool:
        if self.provider == "none":
            return False
        if self.provider == "gemini":
            return bool(self._get_gemini_key())
        if self.provider == "openai":
            return bool(os.getenv("OPENAI_API_KEY", "").strip())
        return self.provider == "ollama"

    def ask(self, prompt: str) -> str:
        if self.provider == "ollama":
            return self._ask_ollama(prompt)
        if self.provider == "openai" and os.getenv("OPENAI_API_KEY", "").strip():
            return self._ask_openai(prompt)
        if self.provider == "gemini" and self._get_gemini_key():
            return self._ask_gemini(prompt)
        return self._fallback_knowledge_answer(prompt)

    def _fallback_knowledge_answer(self, prompt: str) -> str:
        """Бесплатный поиск ответа в Википедии и DuckDuckGo, если ИИ-ключ ещё не указан."""
        clean_q = re.sub(
            r"^(что такое|кто такой|кто такая|расскажи про|объясни|почему|зачем|как работает)\s+",
            "",
            prompt.strip().lower(),
        ).strip(" ?!.")
        if not clean_q:
            clean_q = prompt.strip()

        # 1. Пробуем поиск по русской Википедии
        try:
            search_url = (
                "https://ru.wikipedia.org/w/api.php?action=opensearch&limit=1"
                f"&format=json&search={urllib.parse.quote(clean_q)}"
            )
            req = urllib.request.Request(
                search_url, headers={"User-Agent": "JarvisAssistant/1.0"}
            )
            with urllib.request.urlopen(req, timeout=6) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if len(data) >= 2 and data[1]:
                title = data[1][0]
                sum_url = (
                    "https://ru.wikipedia.org/api/rest_v1/page/summary/"
                    + urllib.parse.quote(title)
                )
                req2 = urllib.request.Request(
                    sum_url, headers={"User-Agent": "JarvisAssistant/1.0"}
                )
                with urllib.request.urlopen(req2, timeout=6) as resp2:
                    summary_data = json.loads(resp2.read().decode("utf-8"))
                extract = summary_data.get("extract", "").strip()
                if extract:
                    return f"{extract}\n\n(Источник: Википедия — для полноценного диалога добавьте бесплатный ИИ-ключ кнопкой «🔑 ИИ-ключ»)"
        except Exception:
            pass

        return (
            "Я пока не нашёл готового ответа в базе. Чтобы я отвечал на любые сложные вопросы "
            "как полноценная нейросеть, нажми «🔑 ИИ-ключ» и вставь бесплатный ключ Gemini "
            "(или переключи provider на 'ollama' в commands.json)."
        )

    def route_free_command(self, query: str) -> Optional[Dict[str, str]]:
        if not self.smart_routing or not self.is_configured():
            return None
        router_prompt = (
            "Пользователь дал команду компьютеру: "
            f'"{query}".\n'
            "Если это просьба включить музыку/видео, открыть сайт, найти что-то или просто ответить на вопрос — "
            "верни ТОЛЬКО валидный JSON:\n"
            '{"action": "play_youtube" | "open_url" | "open_app" | "say", "value": "...", "reply": "..."}\n'
            "Примеры:\n"
            '- "хочу послушать queen" -> '
            '{"action":"play_youtube","value":"queen","reply":"Включаю Queen."}\n'
            '- "сколько планет в солнечной системе" -> '
            '{"action":"say","value":"","reply":"В Солнечной системе 8 планет."}'
        )
        raw = self.ask(router_prompt)
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if not match:
            return None
        try:
            data = json.loads(match.group(0))
            if isinstance(data, dict) and data.get("action") in {
                "play_youtube",
                "open_url",
                "open_app",
                "say",
            }:
                return {
                    "action": str(data.get("action", "say")),
                    "value": str(data.get("value", "")),
                    "reply": str(data.get("reply", "Готово.")),
                }
        except Exception:
            pass
        return None

    def _post_json(
        self, url: str, payload: Dict[str, Any], headers: Optional[Dict[str, str]] = None
    ) -> Dict[str, Any]:
        req_headers = {"Content-Type": "application/json"}
        if headers:
            req_headers.update(headers)
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers=req_headers, method="POST")
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def _ask_gemini(self, prompt: str) -> str:
        api_key = self._get_gemini_key()
        if not api_key:
            return self._fallback_knowledge_answer(prompt)

        models_to_try = list(dict.fromkeys([self.model, "gemini-2.5-flash", "gemini-2.0-flash"]))
        hosts = ["https://generativelanguage.googleapis.com/v1beta/models"]
        if api_key.startswith("AQ."):
            hosts.append("https://aiplatform.googleapis.com/v1/publishers/google/models")

        endpoints = [
            f"{host}/{m}:generateContent?key={api_key}"
            for host in hosts
            for m in models_to_try
        ]
        payload = {
            "system_instruction": {"parts": [{"text": self.system_prompt}]},
            "contents": [{"parts": [{"text": prompt}]}],
        }
        last_err = ""
        for idx, url in enumerate(endpoints):
            try:
                res = self._post_json(url, payload)
                return res["candidates"][0]["content"]["parts"][0]["text"].strip()
            except urllib.error.HTTPError as e:
                detail = ""
                try:
                    detail = e.read().decode("utf-8", errors="ignore")[:220]
                except Exception:
                    pass
                last_err = f"Ошибка Gemini API ({e.code}): {e.reason} {detail}".strip()
                if e.code in (400, 401, 403, 404) and idx + 1 < len(endpoints):
                    continue
                return last_err
            except Exception as e:
                return f"Не удалось связаться с Gemini API: {e}"
        return last_err

    def _ask_ollama(self, prompt: str) -> str:
        payload = {
            "model": self.model,
            "prompt": f"{self.system_prompt}\n\nЗапрос: {prompt}",
            "stream": False,
        }
        try:
            res = self._post_json(self.ollama_url, payload)
            return res.get("response", "").strip() or "Пустой ответ от Ollama."
        except Exception as e:
            return f"Не удалось связаться с Ollama ({self.ollama_url}): {e}"

    def _ask_openai(self, prompt: str) -> str:
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if not api_key:
            return "Не задан OPENAI_API_KEY в переменных окружения."
        url = f"{self.openai_base_url}/chat/completions"
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": prompt},
            ],
        }
        try:
            res = self._post_json(
                url, payload, headers={"Authorization": f"Bearer {api_key}"}
            )
            return res["choices"][0]["message"]["content"].strip()
        except Exception as e:
            return f"Ошибка OpenAI-совместимого API: {e}"


class PersonalAssistant:
    """Ядро помощника: триггер «Джарвис», умный поиск команд, автозапуск медиа и ИИ."""

    def __init__(self, config_path: Path = CONFIG_PATH) -> None:
        self.config_path = config_path
        self.config = load_config(config_path)
        self._apply_config()
        self.voice = VoiceEngine(self.config.get("voice_language", "auto"), self.config.get("voice_languages", ["ru-RU", "uk-UA", "en-US"]))

    def _apply_config(self) -> None:
        self.name = self.config.get("assistant_name", "Джарвис")
        self.wake_words = [
            w.lower().strip() for w in self.config.get("wake_words", []) if w.strip()
        ]
        self.require_wake_word = bool(self.config.get("require_wake_word", True))
        self.fuzzy_threshold = float(self.config.get("fuzzy_threshold", 0.72))
        self.voice_output = bool(self.config.get("voice_output", True))
        self.ai = AIBackend(self.config.get("ai", {}))

    def reload(self) -> str:
        self.config = load_config(self.config_path)
        self._apply_config()
        return f"Конфигурация обновлена ({len(self.config.get('commands', []))} команд)."

    @staticmethod
    def _normalize(text: str) -> str:
        text = text.lower().strip().replace("ё", "е")
        text = re.sub(r"[,.!?;:\"'()]+", " ", text)
        return re.sub(r"\s+", " ", text).strip()

    @classmethod
    def _canonicalize(cls, text: str) -> str:
        tokens = cls._normalize(text).split()
        cleaned = []
        for tok in tokens:
            if tok in FILLER_WORDS:
                continue
            cleaned.append(ACTION_SYNONYMS.get(tok, tok))
        return " ".join(cleaned)

    def _strip_wake_word(self, text: str) -> Tuple[bool, str]:
        norm = self._normalize(text)
        for wake in sorted(self.wake_words, key=len, reverse=True):
            w_norm = self._normalize(wake)
            if norm == w_norm:
                return True, ""
            if norm.startswith(w_norm + " "):
                return True, norm[len(w_norm) :].strip()
        return False, norm

    def match_command(self, query: str) -> Optional[Tuple[Dict[str, Any], str]]:
        norm_query = self._normalize(query)
        canon_query = self._canonicalize(query)
        query_words = norm_query.split()
        query_word_set = set(query_words) | set(canon_query.split())
        commands = self.config.get("commands", [])

        # 1. Точное или префиксное совпадение
        for q_variant in (norm_query, canon_query):
            if not q_variant:
                continue
            for cmd in commands:
                for trigger in cmd.get("triggers", []):
                    for t_variant in (self._normalize(trigger), self._canonicalize(trigger)):
                        if not t_variant:
                            continue
                        if q_variant == t_variant:
                            return cmd, ""
                        if q_variant.startswith(t_variant + " "):
                            arg = q_variant[len(t_variant) :].strip()
                            return cmd, arg

        # Если фраза похожа на обычный вопрос ("что такое...", "почему...") — отдаём в ИИ
        if query_words and query_words[0] in QUESTION_STARTERS and len(query_words) >= 3:
            return None

        # 2. Совпадение по ключевым словам
        best_kw_cmd = None
        best_kw_hits = 0
        for cmd in commands:
            if "{arg}" in cmd.get("value", ""):
                continue
            keywords = {self._normalize(k) for k in cmd.get("keywords", []) if k.strip()}
            if not keywords:
                continue
            hits = len(query_word_set & keywords)
            if hits > best_kw_hits:
                best_kw_hits = hits
                best_kw_cmd = cmd
        if best_kw_cmd is not None and best_kw_hits >= 1:
            return best_kw_cmd, ""

        # 3. Нечёткое совпадение
        best_cmd = None
        best_score = 0.0
        for cmd in commands:
            for trigger in cmd.get("triggers", []):
                t_canon = self._canonicalize(trigger)
                if not t_canon:
                    continue
                score = difflib.SequenceMatcher(None, canon_query, t_canon).ratio()
                if score > best_score:
                    best_score = score
                    best_cmd = cmd
        if best_cmd is not None and best_score >= self.fuzzy_threshold:
            return best_cmd, ""

        return None

    def _fetch_youtube_ids(self, query: str) -> List[str]:
        search_url = (
            "https://www.youtube.com/results?search_query=" + urllib.parse.quote(query)
        )
        req = urllib.request.Request(
            search_url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            html = resp.read().decode("utf-8", errors="ignore")
        return list(dict.fromkeys(re.findall(r'"videoId":"([a-zA-Z0-9_-]{11})"', html)))

    def execute_command(self, cmd: Dict[str, Any], arg: str = "") -> str:
        action = cmd.get("action", "say")
        value = cmd.get("value", "")
        reply = cmd.get("reply", "Готово.")

        if action == "say":
            return reply or value

        if action == "open_url":
            url = value.replace("{arg}", urllib.parse.quote(arg) if arg else "")
            webbrowser.open(url)
            return reply.replace("{arg}", arg).strip()

        if action == "play_playlist":
            raw_q = value.replace("{arg}", arg).strip()
            saved = self.config.get("playlists", {})
            q_norm = self._normalize(raw_q)

            # 1) Проверяем личные сохранённые плейлисты из commands.json -> "playlists"
            for pl_name, pl_url in saved.items():
                if pl_url and self._normalize(pl_name) in q_norm:
                    webbrowser.open(pl_url)
                    return f"Включаю твой плейлист «{pl_name}»."

            # 2) Определяем площадку, если указана
            if re.search(r"\b(?:спотифай|spotify)\b", q_norm):
                clean_q = re.sub(r"\b(?:в|на)?\s*(?:спотифай|spotify)\b", "", raw_q, flags=re.I).strip()
                url = (
                    "https://open.spotify.com/search/" + urllib.parse.quote(clean_q) + "/playlists"
                    if clean_q
                    else "https://open.spotify.com/collection/playlists"
                )
                webbrowser.open(url)
                return f"Открываю плейлисты в Spotify{': ' + clean_q if clean_q else ''}."

            if re.search(r"\b(?:ютуб\s*мьюзик|youtube\s*music)\b", q_norm):
                clean_q = re.sub(r"\b(?:в|на)?\s*(?:ютуб\s*мьюзик|youtube\s*music)\b", "", raw_q, flags=re.I).strip()
                url = (
                    "https://music.youtube.com/search?q=" + urllib.parse.quote(clean_q)
                    if clean_q
                    else "https://music.youtube.com/library/playlists"
                )
                webbrowser.open(url)
                return f"Открываю плейлисты в YouTube Music{': ' + clean_q if clean_q else ''}."

            if not q_norm:
                webbrowser.open("https://www.youtube.com/feed/playlists")
                return "Открываю твои плейлисты на YouTube."

            # 3) Ищем и сразу запускаем первый найденный плейлист на YouTube (фильтр sp=EgIQAw%3D%3D)
            search_url = (
                "https://www.youtube.com/results?search_query="
                + urllib.parse.quote(raw_q)
                + "&sp=EgIQAw%3D%3D"
            )
            try:
                req = urllib.request.Request(
                    search_url,
                    headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
                )
                with urllib.request.urlopen(req, timeout=8) as resp:
                    html = resp.read().decode("utf-8", errors="ignore")
                pl_ids = list(dict.fromkeys(re.findall(r'"playlistId":"([a-zA-Z0-9_-]{12,})"', html)))
                if pl_ids:
                    webbrowser.open(f"https://www.youtube.com/playlist?list={pl_ids[0]}")
                    return f"Открываю плейлист по запросу «{raw_q}»."
            except Exception:
                pass
            webbrowser.open(search_url)
            return f"Ищу плейлисты на YouTube: «{raw_q}»."

        if action == "play_youtube":
            raw_q = value.replace("{arg}", arg).strip() or "музыка микс"
            platform_target = "youtube"
            platform_rules = [
                (r"\b(?:в|на)?\s*(?:спотифай|spotify)\b", "spotify"),
                (r"\b(?:в|на)?\s*(?:ютуб\s*мьюзик|youtube\s*music)\b", "yt_music"),
                (r"\b(?:в|на)?\s*(?:саундклауд|soundcloud)\b", "soundcloud"),
                (r"\b(?:в|на)?\s*(?:ютубе?|youtube)\b", "youtube"),
            ]
            query = raw_q
            for pat, target in platform_rules:
                if re.search(pat, query, flags=re.IGNORECASE):
                    platform_target = target
                    query = re.sub(pat, "", query, flags=re.IGNORECASE).strip(" ,.-")
                    break
            query = query or "музыка микс"

            if platform_target == "spotify":
                webbrowser.open("https://open.spotify.com/search/" + urllib.parse.quote(query))
                return f"Открываю «{query}» в Spotify."
            if platform_target == "soundcloud":
                webbrowser.open("https://soundcloud.com/search?q=" + urllib.parse.quote(query))
                return f"Ищу «{query}» на SoundCloud."

            try:
                video_ids = self._fetch_youtube_ids(query)
                if video_ids:
                    base = (
                        "https://music.youtube.com/watch?v="
                        if platform_target == "yt_music"
                        else "https://www.youtube.com/watch?v="
                    )
                    webbrowser.open(base + video_ids[0])
                    place_name = "YouTube Music" if platform_target == "yt_music" else "YouTube"
                    return f"Включаю «{query}» на {place_name}."
            except Exception:
                pass
            webbrowser.open(
                "https://www.youtube.com/results?search_query=" + urllib.parse.quote(query)
            )
            return f"Открываю результаты по запросу «{query}»."

        if action == "random_youtube":
            topics = [
                "интересные факты",
                "космос документальный",
                "технологии будущего",
                "смешные животные",
                "наука простыми словами",
                "путешествия 4k",
                "лайфхаки",
            ]
            query = arg.strip() if arg.strip() else random.choice(topics)
            try:
                video_ids = self._fetch_youtube_ids(query)
                if video_ids:
                    chosen = random.choice(video_ids[:15])
                    webbrowser.open(f"https://www.youtube.com/watch?v={chosen}")
                    return f"Включаю случайное видео по теме «{query}»."
            except Exception:
                pass
            webbrowser.open(
                "https://www.youtube.com/results?search_query=" + urllib.parse.quote(query)
            )
            return f"Открываю подборку видео по теме «{query}»."

        if action == "shell":
            command_str = value.replace("{arg}", arg)
            try:
                if cmd.get("background", False):
                    subprocess.Popen(command_str, shell=True)
                    return reply.replace("{arg}", arg)
                result = subprocess.run(
                    command_str,
                    shell=True,
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                output = (result.stdout or result.stderr or "").strip()
                if output and cmd.get("show_output", True):
                    return f"{reply}\n{output}"
                return reply.replace("{arg}", arg)
            except Exception as e:
                return f"Ошибка выполнения команды: {e}"

        if action == "open_app":
            app = value
            system = platform.system()
            try:
                if system == "Windows":
                    os.startfile(app)  # type: ignore[attr-defined]
                elif system == "Darwin":
                    subprocess.Popen(["open", "-a", app])
                else:
                    subprocess.Popen([app])
                return reply
            except Exception as e:
                return f"Не удалось открыть '{app}': {e}"

        if action == "datetime":
            now = datetime.datetime.now()
            return now.strftime("Сейчас %d.%m.%Y, %H:%M:%S.")

        if action == "ai_prompt":
            prompt_text = value.replace("{arg}", arg).strip()
            return self.ai.ask(prompt_text)

        return f"Неизвестный тип действия: {action}"

    def add_command(
        self, triggers: List[str], action: str, value: str, reply: str = "Готово."
    ) -> str:
        new_cmd = {
            "name": triggers[0].capitalize() if triggers else "Команда",
            "triggers": triggers,
            "action": action,
            "value": value,
            "reply": reply or "Готово.",
        }
        self.config.setdefault("commands", []).append(new_cmd)
        save_config(self.config, self.config_path)
        return f"Команда «{new_cmd['name']}» добавлена в {self.config_path.name}!"

    def get_commands_summary(self) -> str:
        lines = []
        for idx, cmd in enumerate(self.config.get("commands", []), 1):
            title = cmd.get("name") or cmd.get("action")
            triggers = ", ".join(cmd.get("triggers", [])[:3])
            lines.append(f"{idx}. {title}: {triggers}")
        return "\n".join(lines)

    def handle_input(self, raw_text: str, bypass_wake: bool = False) -> Optional[str]:
        text = raw_text.strip()
        if not text:
            return None

        if text == "/list":
            return "Доступные команды:\n" + self.get_commands_summary()
        if text == "/reload":
            return self.reload()

        has_wake, cleaned = self._strip_wake_word(text)
        if self.require_wake_word and not bypass_wake and not has_wake:
            return None
        query = cleaned if has_wake else self._normalize(text)
        if not query:
            return "Да, слушаю! Чем помочь?"

        matched = self.match_command(query)
        if matched:
            cmd, arg = matched
            return self.execute_command(cmd, arg)

        routed = self.ai.route_free_command(query)
        if routed:
            return self.execute_command(routed)

        return self.ai.ask(query)




def normalize_update_url(raw_url: str) -> str:
    """Превращает обычную ссылку на GitHub-репозиторий в raw-ссылку для скачивания."""
    url = raw_url.strip().rstrip("/")
    if not url:
        return ""
    m = re.match(r"https?://github\.com/([^/]+)/([^/]+?)(?:\.git)?/?$", url)
    if m:
        user, repo = m.group(1), m.group(2)
        return f"https://raw.githubusercontent.com/{user}/{repo}/main/"
    return url + "/"


def check_and_apply_update(assistant: "PersonalAssistant") -> Tuple[bool, str]:
    """Проверяет version.json по update_url и обновляет файлы без потери личных настроек."""
    raw_url = str(assistant.config.get("update_url", "")).strip()
    base_url = normalize_update_url(raw_url)
    if not base_url:
        return False, "Не указана ссылка update_url."

    try:
        req = urllib.request.Request(
            base_url + "version.json",
            headers={"User-Agent": "JarvisUpdater/1.0"},
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            info = json.loads(resp.read().decode("utf-8"))
        remote_ver = str(info.get("version", "")).strip()
        if not remote_ver or remote_ver == APP_VERSION:
            return False, f"У вас уже установлена последняя версия ({APP_VERSION})."

        # 1. Скачиваем обновлённые скрипты (если они есть в репозитории)
        for remote_name in ("assistant.pyw", "assistant.py", "tg_bot.pyw", "tg_bot.py"):
            try:
                r = urllib.request.urlopen(base_url + remote_name, timeout=10)
                code = r.read()
                if len(code) > 500:
                    local_name = remote_name
                    if remote_name.startswith("assistant") and (BASE_DIR / "assistant.pyw").exists():
                        local_name = "assistant.pyw"
                    elif remote_name.startswith("assistant") and (BASE_DIR / "assistant.py").exists():
                        local_name = "assistant.py"
                    elif remote_name.startswith("tg_bot") and (BASE_DIR / "tg_bot.pyw").exists():
                        local_name = "tg_bot.pyw"
                    elif remote_name.startswith("tg_bot") and (BASE_DIR / "tg_bot.py").exists():
                        local_name = "tg_bot.py"
                    (BASE_DIR / local_name).write_bytes(code)
            except Exception:
                pass

        # 2. Аккуратно добавляем новые команды из удалённого commands.json, сохраняя личные ключи
        try:
            r_cfg = urllib.request.urlopen(base_url + "commands.json", timeout=10)
            remote_cfg = json.loads(r_cfg.read().decode("utf-8"))
            existing_names = {c.get("name") for c in assistant.config.get("commands", [])}
            added = 0
            for cmd in remote_cfg.get("commands", []):
                if cmd.get("name") not in existing_names:
                    assistant.config.setdefault("commands", []).append(cmd)
                    added += 1
            assistant.config["version"] = remote_ver
            save_config(assistant.config, assistant.config_path)
        except Exception:
            pass

        notes = str(info.get("notes", "")).strip()
        msg = f"Обновлено до версии {remote_ver}!"
        if notes:
            msg += f"\n{notes}"
        return True, msg
    except Exception as e:
        return False, f"Не удалось проверить обновления: {e}"


def run_gui(assistant: PersonalAssistant) -> None:
    """Адаптивное окно приложения с темами (Чёрная, Белая, Звёздное небо, Свой фон)."""
    import tkinter as tk
    from tkinter import filedialog, messagebox, simpledialog

    root = tk.Tk()
    root.title(f"🤖 {assistant.name} — ИИ-помощник")
    root.geometry("760x600")
    root.minsize(340, 320)

    ui_queue: queue.Queue[Tuple[str, str]] = queue.Queue()
    voice_active = False
    current_theme = assistant.config.get("theme", "dark")
    if current_theme not in THEMES:
        current_theme = "dark"
    custom_bg_path = str(assistant.config.get("custom_bg_path", ""))
    bg_photo_ref: Optional[Any] = None
    star_items: List[Tuple[int, int, int, int]] = []

    # Фоновый холст (для звёздного неба или пользовательской картинки)
    bg_canvas = tk.Canvas(root, highlightthickness=0, bd=0)
    bg_canvas.place(x=0, y=0, relwidth=1, relheight=1)

    # Верхняя панель
    header = tk.Frame(root, padx=10, pady=8)
    header.pack(fill=tk.X, padx=8, pady=(8, 4))

    title_lbl = tk.Label(header, text=f"✦ {assistant.name}", font=("Segoe UI", 14, "bold"))
    title_lbl.pack(side=tk.LEFT)

    status_lbl = tk.Label(header, text="Готов к работе", font=("Segoe UI", 10))
    status_lbl.pack(side=tk.RIGHT)

    # Адаптивная панель кнопок (переносится на новые строки при сужении окна)
    quick_bar = tk.Frame(root)
    quick_bar.pack(fill=tk.X, padx=8, pady=2)

    quick_buttons: List[tk.Button] = []

    # Область чата
    chat_frame = tk.Frame(root)
    chat_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

    chat_box = tk.Text(
        chat_frame,
        wrap=tk.WORD,
        font=("Segoe UI", 11),
        relief=tk.FLAT,
        padx=12,
        pady=10,
        state=tk.DISABLED,
    )
    scrollbar = tk.Scrollbar(chat_frame, command=chat_box.yview)
    chat_box.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    chat_box.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    # Нижняя панель ввода (кнопки упакованы справа первыми, чтобы не пропадали!)
    bottom = tk.Frame(root, padx=8, pady=8)
    bottom.pack(fill=tk.X, padx=8, pady=(0, 8))

    voice_btn = tk.Button(
        bottom,
        text="🎙️ Голос",
        relief=tk.FLAT,
        padx=12,
        pady=7,
        font=("Segoe UI", 10, "bold"),
        cursor="hand2",
    )
    voice_btn.pack(side=tk.RIGHT)

    send_btn = tk.Button(
        bottom,
        text="➤",
        relief=tk.FLAT,
        padx=14,
        pady=7,
        font=("Segoe UI", 11, "bold"),
        cursor="hand2",
    )
    send_btn.pack(side=tk.RIGHT, padx=(6, 6))

    entry = tk.Entry(bottom, font=("Segoe UI", 11), relief=tk.FLAT)
    entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=7)

    def redraw_background() -> None:
        nonlocal bg_photo_ref
        w = max(root.winfo_width(), 400)
        h = max(root.winfo_height(), 300)
        t = THEMES[current_theme]
        bg_canvas.delete("all")
        bg_canvas.configure(bg=t["bg"])
        star_items.clear()

        if current_theme == "starry":
            rng = random.Random(42)
            for _ in range(95):
                x = rng.randint(0, max(w, 1600))
                y = rng.randint(0, max(h, 1000))
                r = rng.choice([1, 1, 2, 2, 3])
                col = rng.choice(["#FFFFFF", "#BAE6FD", "#C7D2FE", "#FDE68A"])
                item = bg_canvas.create_oval(x, y, x + r, y + r, fill=col, outline="")
                star_items.append((item, x, y, r))
        elif current_theme == "custom" and custom_bg_path and Path(custom_bg_path).exists():
            try:
                from PIL import Image, ImageTk  # type: ignore

                img = Image.open(custom_bg_path).resize((w, h))
                bg_photo_ref = ImageTk.PhotoImage(img)
                bg_canvas.create_image(0, 0, image=bg_photo_ref, anchor="nw")
            except Exception:
                try:
                    bg_photo_ref = tk.PhotoImage(file=custom_bg_path)
                    bg_canvas.create_image(0, 0, image=bg_photo_ref, anchor="nw")
                except Exception:
                    pass

    def apply_theme(theme_key: str) -> None:
        nonlocal current_theme
        current_theme = theme_key if theme_key in THEMES else "dark"
        t = THEMES[current_theme]

        root.configure(bg=t["bg"])
        header.configure(bg=t["panel"])
        title_lbl.configure(bg=t["panel"], fg=t["fg"])
        status_lbl.configure(bg=t["panel"], fg=t["muted"])
        quick_bar.configure(bg=t["bg"])
        chat_frame.configure(bg=t["bg"])
        chat_box.configure(bg=t["chat_bg"], fg=t["fg"])
        bottom.configure(bg=t["panel"])
        entry.configure(bg=t["entry_bg"], fg=t["fg"], insertbackground=t["fg"])
        send_btn.configure(bg=t["accent"], fg="#FFFFFF")
        voice_btn.configure(
            bg="#DC2626" if voice_active else t["voice"],
            fg="#FFFFFF",
        )

        chat_box.tag_configure("user", foreground=t["user"], font=("Segoe UI", 11, "bold"))
        chat_box.tag_configure("bot", foreground=t["bot"], font=("Segoe UI", 11, "bold"))
        chat_box.tag_configure("sys", foreground=t["sys"], font=("Segoe UI", 10, "italic"))

        for btn in quick_buttons:
            btn.configure(
                bg=t["btn_bg"],
                fg=t["btn_fg"],
                activebackground=t["btn_hover"],
                activeforeground=t["btn_fg"],
            )

        assistant.config["theme"] = current_theme
        assistant.config["custom_bg_path"] = custom_bg_path
        save_config(assistant.config, assistant.config_path)
        redraw_background()

    def choose_theme_popup() -> None:
        win = tk.Toplevel(root)
        win.title("Выбор темы")
        win.geometry("280x230")
        win.configure(bg=THEMES[current_theme]["panel"])
        tk.Label(
            win,
            text="Выберите тему оформления:",
            font=("Segoe UI", 11, "bold"),
            bg=THEMES[current_theme]["panel"],
            fg=THEMES[current_theme]["fg"],
        ).pack(pady=10)

        for key in ("dark", "light", "starry"):
            tk.Button(
                win,
                text=THEMES[key]["label"],
                width=22,
                pady=5,
                relief=tk.FLAT,
                bg=THEMES[current_theme]["btn_bg"],
                fg=THEMES[current_theme]["btn_fg"],
                command=lambda k=key: (apply_theme(k), win.destroy()),
            ).pack(pady=4)

        def pick_file() -> None:
            nonlocal custom_bg_path
            path = filedialog.askopenfilename(
                parent=win,
                title="Выберите изображение для фона",
                filetypes=[("Изображения", "*.png *.gif *.jpg *.jpeg *.bmp"), ("Все файлы", "*.*")],
            )
            if path:
                custom_bg_path = path
                apply_theme("custom")
                win.destroy()

        tk.Button(
            win,
            text="🖼️ Выбрать файл с ПК...",
            width=22,
            pady=5,
            relief=tk.FLAT,
            bg=THEMES[current_theme]["accent"],
            fg="#FFFFFF",
            command=pick_file,
        ).pack(pady=6)

    def append_msg(sender: str, text: str, tag: str = "bot") -> None:
        chat_box.configure(state=tk.NORMAL)
        if tag == "sys":
            chat_box.insert(tk.END, f"• {text}\n\n", "sys")
        else:
            chat_box.insert(tk.END, f"{sender}: ", tag)
            chat_box.insert(tk.END, f"{text}\n\n")
        chat_box.configure(state=tk.DISABLED)
        chat_box.see(tk.END)

    def process_command(text: str, bypass_wake: bool = False) -> None:
        nonlocal voice_active
        clean = text.strip()
        if not clean:
            return
        norm = assistant._normalize(clean)

        if norm in {"голос", "включи голос", "голосовой режим", "слушай меня", "/voice"}:
            if not voice_active:
                toggle_voice()
            return
        if norm in {"стоп голос", "выключи голос", "текстовый режим", "отключи голос"}:
            if voice_active:
                toggle_voice()
            return

        append_msg("Вы", clean, "user")
        status_lbl.configure(text="Думаю...", fg="#FBBF24")

        def worker() -> None:
            reply = assistant.handle_input(clean, bypass_wake=bypass_wake)
            if reply:
                ui_queue.put(("bot", reply))
                if assistant.voice_output:
                    assistant.voice.speak(reply)
            elif assistant.require_wake_word and not bypass_wake:
                ui_queue.put(("status", f"Услышал «{clean}» (нужно слово «{assistant.name}»)"))
                return
            ui_queue.put(("status", "Готов к работе"))

        threading.Thread(target=worker, daemon=True).start()

    def voice_loop() -> None:
        nonlocal voice_active
        while voice_active:
            ui_queue.put(("status", f"🎙️ Слушаю (скажите «{assistant.name} ...»)"))
            spoken = assistant.voice.listen(stop_check=lambda: voice_active)
            if not voice_active:
                break
            if spoken:
                norm = assistant._normalize(spoken)
                if norm in {"стоп голос", "выключи голос", "текстовый режим", "отключи голос"}:
                    ui_queue.put(("voice_off", "Переключаюсь обратно на клавиатуру."))
                    break
                ui_queue.put(("voice_cmd", spoken))
            else:
                if assistant.voice.last_error_fatal:
                    ui_queue.put(("voice_off", assistant.voice.last_status or "Ошибка микрофона."))
                    break

    def toggle_voice() -> None:
        nonlocal voice_active
        if not assistant.voice.stt_available:
            messagebox.showinfo(
                "Голосовой режим",
                "Установите библиотеки в PowerShell:\npython -m pip install SpeechRecognition pyttsx3",
            )
            return
        voice_active = not voice_active
        t = THEMES[current_theme]
        if voice_active:
            voice_btn.configure(text="⏹️ Стоп", bg="#DC2626")
            append_msg("Система", f"Голосовой режим включён. Начинайте фразу со слова «{assistant.name}»!", "sys")
            threading.Thread(target=voice_loop, daemon=True).start()
        else:
            voice_btn.configure(text="🎙️ Голос", bg=t["voice"])
            status_lbl.configure(text="Готов к работе", fg=t["muted"])
            append_msg("Система", "Голосовой режим выключен.", "sys")

    def show_commands_popup() -> None:
        win = tk.Toplevel(root)
        win.title("Список команд")
        win.geometry("540x440")
        t = THEMES[current_theme]
        win.configure(bg=t["bg"])
        txt = tk.Text(
            win,
            wrap=tk.WORD,
            bg=t["chat_bg"],
            fg=t["fg"],
            font=("Segoe UI", 10),
            padx=12,
            pady=10,
        )
        txt.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        txt.insert(tk.END, assistant.get_commands_summary())
        txt.configure(state=tk.DISABLED)

    def add_command_dialog() -> None:
        trig = simpledialog.askstring("Новая команда", "Фразы-триггеры (через запятую):", parent=root)
        if not trig:
            return
        act = simpledialog.askstring(
            "Тип действия",
            "Введите тип (play_youtube / open_url / open_app / shell / say / ai_prompt):",
            initialvalue="play_youtube",
            parent=root,
        )
        if not act:
            return
        val = simpledialog.askstring("Значение", "Запрос, ссылка, программа или команда:", parent=root)
        if val is None:
            return
        rep = simpledialog.askstring("Ответ", "Что ответит помощник:", initialvalue="Готово.", parent=root)
        msg = assistant.add_command(
            [t.strip() for t in trig.split(",") if t.strip()],
            act.strip(),
            val.strip(),
            (rep or "Готово.").strip(),
        )
        append_msg("Система", msg, "sys")

    def set_ai_key_dialog() -> None:
        key = simpledialog.askstring(
            "ИИ-ключ Gemini",
            "Вставьте бесплатный Gemini API Key (с aistudio.google.com):",
            parent=root,
        )
        if key is not None:
            assistant.config.setdefault("ai", {})["gemini_api_key"] = key.strip()
            save_config(assistant.config, assistant.config_path)
            assistant.reload()
            append_msg("Система", "ИИ-ключ сохранён! Теперь можно задавать любые вопросы.", "sys")

    def make_quick_btn(text: str, cmd_cb: Any) -> tk.Button:
        btn = tk.Button(
            quick_bar,
            text=text,
            command=cmd_cb,
            relief=tk.FLAT,
            padx=10,
            pady=5,
            font=("Segoe UI", 9, "bold"),
            cursor="hand2",
        )
        btn.bind("<Enter>", lambda _e: btn.configure(bg=THEMES[current_theme]["btn_hover"]))
        btn.bind("<Leave>", lambda _e: btn.configure(bg=THEMES[current_theme]["btn_bg"]))
        quick_buttons.append(btn)
        return btn

    make_quick_btn("🎵 Музыка", lambda: process_command("включи музыку", bypass_wake=True))
    make_quick_btn("🎲 Рандом видео", lambda: process_command("включи рандомное видео", bypass_wake=True))
    make_quick_btn("📺 YouTube", lambda: process_command("открой ютуб", bypass_wake=True))
    make_quick_btn("📸 Скриншот", lambda: process_command("скриншот", bypass_wake=True))
    make_quick_btn("📖 Команды", show_commands_popup)
    make_quick_btn("➕ Добавить", add_command_dialog)
    make_quick_btn("🎨 Тема", choose_theme_popup)
    def check_updates_click() -> None:
        if not str(assistant.config.get("update_url", "")).strip():
            url = simpledialog.askstring(
                "Автообновление (GitHub)",
                "Вставьте ссылку на ваш GitHub-репозиторий (например, https://github.com/user/jarvis):",
                parent=root,
            )
            if not url:
                return
            assistant.config["update_url"] = url.strip()
            save_config(assistant.config, assistant.config_path)

        status_lbl.configure(text="Проверяю обновления...", fg="#FBBF24")

        def worker() -> None:
            updated, msg = check_and_apply_update(assistant)
            if updated:
                ui_queue.put(("bot", msg + " Перезапускаю приложение..."))
                def _restart_app() -> None:
                    if getattr(sys, "frozen", False):
                        clean_env = {k: v for k, v in os.environ.items() if k != "_MEIPASS2"}
                        subprocess.Popen([sys.executable], env=clean_env)
                        root.destroy()
                    else:
                        os.execl(sys.executable, sys.executable, *sys.argv)
                root.after(1200, _restart_app)
            else:
                ui_queue.put(("sys", msg))
            ui_queue.put(("status", "Готов к работе"))

        threading.Thread(target=worker, daemon=True).start()

    make_quick_btn("🔑 ИИ-ключ", set_ai_key_dialog)
    def cycle_voice_lang() -> None:
        modes = [
            ("auto", "🌐 Авто (RU/UK/EN)"),
            ("ru-RU", "🌐 Язык: RU"),
            ("uk-UA", "🌐 Язык: UK"),
            ("en-US", "🌐 Язык: EN"),
        ]
        cur = assistant.voice.language
        idx = next((i for i, (k, _) in enumerate(modes) if k == cur), 0)
        nxt_key, nxt_label = modes[(idx + 1) % len(modes)]
        assistant.voice.language = nxt_key
        assistant.config["voice_language"] = nxt_key
        save_config(assistant.config, assistant.config_path)
        lang_btn.configure(text=nxt_label)
        append_msg("Система", f"Язык распознавания речи: {nxt_label}", "sys")

    lang_labels = {
        "auto": "🌐 Авто (RU/UK/EN)",
        "ru-RU": "🌐 Язык: RU",
        "uk-UA": "🌐 Язык: UK",
        "en-US": "🌐 Язык: EN",
    }
    lang_btn = make_quick_btn(
        lang_labels.get(assistant.voice.language, "🌐 Авто (RU/UK/EN)"),
        cycle_voice_lang,
    )
    make_quick_btn("⬆️ Обновить", check_updates_click)

    def relayout_quick_bar(_event: Any = None) -> None:
        avail = max(quick_bar.winfo_width(), root.winfo_width() - 24, 300)
        for b in quick_buttons:
            b.grid_forget()
        row = 0
        col = 0
        cur_x = 0
        for b in quick_buttons:
            bw = b.winfo_reqwidth() + 8
            if col > 0 and cur_x + bw > avail:
                row += 1
                col = 0
                cur_x = 0
            b.grid(row=row, column=col, padx=3, pady=3, sticky="w")
            cur_x += bw
            col += 1

    def on_root_resize(event: Any) -> None:
        if event.widget is root:
            relayout_quick_bar()
            if current_theme in {"starry", "custom"}:
                redraw_background()

    root.bind("<Configure>", on_root_resize)

    def on_send(_event: Any = None) -> None:
        val = entry.get()
        entry.delete(0, tk.END)
        # При вводе текста в окно чата считаем, что пользователь обращается к Джарвису,
        # либо требует слово "джарвис" если оно задано — по просьбе пользователя:
        # требуем триггерное слово "Джарвис" на ввод и голос!
        process_command(val, bypass_wake=False)

    entry.bind("<Return>", on_send)
    send_btn.configure(command=on_send)
    voice_btn.configure(command=toggle_voice)

    def poll_queue() -> None:
        nonlocal voice_active
        while not ui_queue.empty():
            kind, payload = ui_queue.get_nowait()
            if kind == "bot":
                append_msg(assistant.name, payload, "bot")
            elif kind == "sys":
                append_msg("Система", payload, "sys")
            elif kind == "status":
                status_lbl.configure(text=payload, fg=THEMES[current_theme]["muted"])
            elif kind == "voice_cmd":
                process_command(payload, bypass_wake=False)
            elif kind == "voice_off":
                voice_active = False
                voice_btn.configure(text="🎙️ Голос", bg=THEMES[current_theme]["voice"])
                status_lbl.configure(text="Готов к работе", fg=THEMES[current_theme]["muted"])
                append_msg("Система", payload, "sys")
        root.after(120, poll_queue)

    apply_theme(current_theme)
    root.after(50, relayout_quick_bar)
    append_msg(
        assistant.name,
        f"Привет! Я отзываюсь на слово «{assistant.name}» (например: «Джарвис включи музыку» или «Джарвис что такое фотосинтез»). Кнопки сверху работают в 1 клик.",
        "bot",
    )
    if bool(assistant.config.get("start_in_voice_mode", False)) and assistant.voice.stt_available:
        root.after(400, toggle_voice)

    def silent_startup_update() -> None:
        if str(assistant.config.get("update_url", "")).strip():
            updated, msg = check_and_apply_update(assistant)
            if updated:
                ui_queue.put(("sys", msg + " Перезапустите окно или дождитесь перезагрузки."))
                if not getattr(sys, "frozen", False):
                    root.after(1500, lambda: os.execl(sys.executable, sys.executable, *sys.argv))

    threading.Thread(target=silent_startup_update, daemon=True).start()
    root.after(120, poll_queue)
    entry.focus_set()
    root.mainloop()


def run_cli(assistant: PersonalAssistant) -> None:
    print("=" * 55)
    print(f"🤖 ИИ-помощник «{assistant.name}» запущен (консоль)!")
    print("Команды: /list, /reload, /voice, /exit")
    print("=" * 55)

    voice_mode = bool(assistant.config.get("start_in_voice_mode", False)) and assistant.voice.stt_available
    voice_on_cmds = {"/voice", "голос", "включи голос", "голосовой режим", "слушай меня"}
    voice_off_cmds = {"стоп голос", "выключи голос", "текстовый режим", "отключи голос"}

    while True:
        try:
            if voice_mode:
                print(f"🎙️  Слушаю (скажите «{assistant.name} ...»)...")
                user_text = assistant.voice.listen()
                if user_text is None:
                    if assistant.voice.last_error_fatal:
                        voice_mode = False
                        print(f"\n🤖 {assistant.name}: {assistant.voice.last_status}\n")
                    continue
                print(f"Вы (голос): {user_text}")
                if assistant._normalize(user_text) in voice_off_cmds:
                    voice_mode = False
                    print(f"\n🤖 {assistant.name}: Переключаюсь на клавиатуру.\n")
                    continue
            else:
                user_text = input("Вы: ").strip()

            norm_text = assistant._normalize(user_text)
            if user_text.lower() in {"/exit", "/quit"} or norm_text in {"выход", "пока"}:
                print(f"\n🤖 {assistant.name}: До связи!\n")
                break

            if user_text.strip().lower() == "/voice" or norm_text in voice_on_cmds:
                if not assistant.voice.stt_available:
                    print("Установите: python -m pip install SpeechRecognition pyttsx3")
                else:
                    voice_mode = True
                    print(f"\n🤖 {assistant.name}: Голосовой режим включён.\n")
                continue

            answer = assistant.handle_input(user_text)
            if answer:
                print(f"\n🤖 {assistant.name}: {answer}\n")
                if assistant.voice_output:
                    assistant.voice.speak(answer)
        except KeyboardInterrupt:
            print("\nВыход.")
            break


if __name__ == "__main__":
    bot = PersonalAssistant()
    if "--cli" in sys.argv:
        run_cli(bot)
    else:
        run_gui(bot)