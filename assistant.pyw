#!/usr/bin/env python3
"""
JARVIS 2.0 — Персональный ИИ-помощник для Windows.
- Современный интерфейс с виджетами (часы, погода, нагрузка ПК, мини-плеер, сценарии).
- Автоматический поиск установленных программ и игр на ПК по названию (Telegram, Discord, Steam, игры и др.).
- Умные сценарии в 1 фразу без указания путей.
- Понимание любых формулировок (локальный NLU + ИИ-роутер с учётом установленных программ).
- Голосовой ввод (RU / UK / EN) и автообновление через GitHub.
"""

import collections
import concurrent.futures
import ctypes
import datetime
import difflib
import json
import math
import os
import platform
import queue
import random
import re
import struct
import subprocess
import sys
import threading
import time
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
APP_VERSION = "2.0.0"

FILLER_WORDS = {
    "пожалуйста", "плиз", "можешь", "сможешь", "быстро", "давай", "слушай",
    "мне", "сейчас", "ну", "попробуй", "хочу", "надо", "нужно", "какой",
    "какую", "нибудь", "какой-нибудь", "какую-нибудь", "бы", "ли", "а", "и",
    "вот", "тут", "там", "будь", "ласка", "мені", "зараз", "please", "can",
    "you", "the", "a", "an", "me", "now", "игру", "программу", "приложение",
}

QUESTION_STARTERS = {
    "что", "кто", "почему", "зачем", "как", "когда", "где", "сколько",
    "какой", "какая", "какие", "расскажи", "объясни", "що", "хто", "чому",
    "навіщо", "коли", "де", "скільки", "поясни", "what", "who", "why",
    "how", "when", "where", "explain",
}

ACTION_SYNONYMS = {
    "включи": "открой", "включить": "открой", "включай": "открой",
    "вруби": "открой", "врубай": "открой", "запусти": "открой",
    "запустить": "открой", "запускай": "открой", "открыть": "открой",
    "открывай": "открой", "увімкни": "открой", "ввімкни": "открой",
    "відкрий": "открой", "відкрити": "открой", "увімкнути": "открой",
    "open": "открой", "launch": "открой", "start": "открой", "run": "открой",
    "покажи": "найди", "показать": "найди", "поищи": "найди", "найти": "найди",
    "знайди": "найди", "пошукай": "найди", "find": "найди", "search": "найди",
    "погугли": "загугли", "google": "загугли",
    "выруби": "выключи", "отключи": "выключи", "вимкни": "выключи",
}

APP_ALIASES: Dict[str, List[str]] = {
    "telegram": ["телеграм", "телега", "тг", "telegram"],
    "discord": ["дискорд", "дс", "discord"],
    "steam": ["стим", "steam"],
    "spotify": ["спотифай", "spotify"],
    "chrome": ["хром", "гугл хром", "chrome", "google chrome"],
    "opera": ["опера", "opera", "opera gx"],
    "firefox": ["файрфокс", "лиса", "firefox"],
    "edge": ["эдж", "edge", "microsoft edge"],
    "code": ["вс код", "vscode", "visual studio code", "код"],
    "obs64": ["обс", "obs", "obs studio"],
    "notepad": ["блокнот", "notepad"],
    "calc": ["калькулятор", "calc", "calculator"],
    "explorer": ["проводник", "мой компьютер", "explorer"],
    "taskmgr": ["диспетчер задач", "task manager"],
    "winword": ["ворд", "word", "microsoft word"],
    "excel": ["эксель", "excel", "microsoft excel"],
    "vlc": ["влс", "vlc"],
    "counter-strike 2": ["кс", "кс 2", "кс2", "cs", "cs2", "cs 2", "контра", "counter strike"],
    "dota 2": ["дота", "дота 2", "дотка", "dota", "dota 2"],
    "grand theft auto v": ["гта", "гта 5", "gta", "gta 5", "gta v"],
    "minecraft": ["майнкрафт", "майн", "minecraft"],
    "valorant": ["валорант", "valorant"],
    "epicgameslauncher": ["эпик геймс", "epic games", "эпик"],
}

THEMES = {
    "dark": {
        "label": "Тёмная (Obsidian)",
        "bg": "#0B0F17",
        "sidebar": "#111827",
        "card": "#182235",
        "chat_bg": "#0E1422",
        "fg": "#F3F4F6",
        "muted": "#94A3B8",
        "border": "#26334D",
        "btn_bg": "#1E293B",
        "btn_hover": "#2D3B55",
        "btn_fg": "#F8FAFC",
        "entry_bg": "#162032",
        "user": "#60A5FA",
        "bot": "#34D399",
        "sys": "#94A3B8",
        "accent": "#10B981",
        "voice": "#3B82F6",
    },
    "light": {
        "label": "Светлая (Clean)",
        "bg": "#EEF2F6",
        "sidebar": "#FFFFFF",
        "card": "#F8FAFC",
        "chat_bg": "#FFFFFF",
        "fg": "#0F172A",
        "muted": "#64748B",
        "border": "#CBD5E1",
        "btn_bg": "#E2E8F0",
        "btn_hover": "#CBD5E1",
        "btn_fg": "#0F172A",
        "entry_bg": "#F1F5F9",
        "user": "#2563EB",
        "bot": "#059669",
        "sys": "#64748B",
        "accent": "#10B981",
        "voice": "#2563EB",
    },
    "starry": {
        "label": "Звёздное небо",
        "bg": "#040714",
        "sidebar": "#0A1024",
        "card": "#111B38",
        "chat_bg": "#070C1F",
        "fg": "#E2E8F0",
        "muted": "#94A3B8",
        "border": "#1E2E5C",
        "btn_bg": "#152145",
        "btn_hover": "#22346B",
        "btn_fg": "#F8FAFC",
        "entry_bg": "#0E1733",
        "user": "#38BDF8",
        "bot": "#A78BFA",
        "sys": "#94A3B8",
        "accent": "#6366F1",
        "voice": "#3B82F6",
    },
    "custom": {
        "label": "Свой фон (файл)",
        "bg": "#0B0F17",
        "sidebar": "#111827",
        "card": "#182235",
        "chat_bg": "#0E1422",
        "fg": "#F3F4F6",
        "muted": "#CBD5E1",
        "border": "#26334D",
        "btn_bg": "#1E293B",
        "btn_hover": "#2D3B55",
        "btn_fg": "#F8FAFC",
        "entry_bg": "#162032",
        "user": "#60A5FA",
        "bot": "#34D399",
        "sys": "#CBD5E1",
        "accent": "#10B981",
        "voice": "#3B82F6",
    },
}


def load_config(path: Path = CONFIG_PATH) -> Dict[str, Any]:
    if not path.exists():
        raise FileNotFoundError(f"Файл конфигурации не найден: {path}")
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_config(config: Dict[str, Any], path: Path = CONFIG_PATH) -> None:
    with path.open("w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)


class AppDiscovery:
    """Автоматически находит установленные программы и игры Steam на компьютере."""

    def __init__(self) -> None:
        self.apps: Dict[str, str] = {
            "блокнот": "notepad",
            "калькулятор": "calc",
            "проводник": "explorer",
            "диспетчер задач": "taskmgr",
            "параметры": "start ms-settings:",
            "настройки": "start ms-settings:",
            "telegram": "start telegram:",
            "телеграм": "start telegram:",
        }
        self.display_names: List[str] = []

    def scan(self) -> int:
        if platform.system() != "Windows":
            for canonical, aliases in APP_ALIASES.items():
                if canonical in self.apps:
                    for al in aliases:
                        self.apps.setdefault(al, self.apps[canonical])
            self.display_names = sorted(self.apps.keys())
            return len(self.apps)

        found: Dict[str, str] = dict(self.apps)
        search_dirs = [
            Path(os.environ.get("APPDATA", "")) / "Microsoft/Windows/Start Menu/Programs",
            Path(os.environ.get("PROGRAMDATA", "C:/ProgramData")) / "Microsoft/Windows/Start Menu/Programs",
            Path(os.environ.get("USERPROFILE", "")) / "Desktop",
            Path(os.environ.get("USERPROFILE", "")) / "OneDrive/Desktop",
        ]
        for folder in search_dirs:
            if not folder.exists():
                continue
            try:
                for item in folder.rglob("*.lnk"):
                    stem = item.stem.lower().strip()
                    if stem and not any(bad in stem for bad in ("uninstall", "удалить", "help", "readme")):
                        found.setdefault(stem, str(item))
            except Exception:
                pass

        # Популярные прямые пути (Telegram, Discord, Steam, Spotify, OBS, VS Code)
        local_app = Path(os.environ.get("LOCALAPPDATA", ""))
        roaming_app = Path(os.environ.get("APPDATA", ""))
        direct_candidates = {
            "telegram": [roaming_app / "Telegram Desktop/Telegram.exe"],
            "discord": [local_app / "Discord/Update.exe"],
            "spotify": [roaming_app / "Spotify/Spotify.exe"],
            "steam": [Path("C:/Program Files (x86)/Steam/steam.exe"), Path("C:/Program Files/Steam/steam.exe")],
            "code": [local_app / "Programs/Microsoft VS Code/Code.exe"],
            "obs": [Path("C:/Program Files/obs-studio/bin/64bit/obs64.exe")],
            "chrome": [
                Path("C:/Program Files/Google/Chrome/Application/chrome.exe"),
                Path("C:/Program Files (x86)/Google/Chrome/Application/chrome.exe"),
            ],
        }
        for key, paths in direct_candidates.items():
            for p in paths:
                if p.exists():
                    if key == "discord":
                        found[key] = f'"{p}" --processStart Discord.exe'
                    else:
                        found[key] = str(p)
                    break

        # Игры Steam (из appmanifest_*.acf)
        for steam_root in (Path("C:/Program Files (x86)/Steam"), Path("C:/Program Files/Steam"), Path("D:/SteamLibrary")):
            apps_dir = steam_root / "steamapps"
            if apps_dir.exists():
                for acf in apps_dir.glob("appmanifest_*.acf"):
                    try:
                        txt = acf.read_text(encoding="utf-8", errors="ignore")
                        m_id = re.search(r'"appid"\s+"(\d+)"', txt)
                        m_name = re.search(r'"name"\s+"([^"]+)"', txt)
                        if m_id and m_name:
                            gname = m_name.group(1).lower().strip()
                            found[gname] = f"start steam://rungameid/{m_id.group(1)}"
                    except Exception:
                        pass

        # Привязываем русские и английские алиасы к найденным программам
        for canonical, aliases in APP_ALIASES.items():
            target = found.get(canonical)
            if not target:
                for k, v in list(found.items()):
                    if canonical in k:
                        target = v
                        break
            if target:
                for al in aliases:
                    found.setdefault(al, target)

        self.apps = found
        self.display_names = sorted({k for k in found.keys() if len(k) >= 2})
        return len(self.apps)

    def resolve(self, query: str) -> Optional[Tuple[str, str]]:
        q = re.sub(r"[^\w\s\-\.]", " ", query.lower()).strip()
        q = re.sub(r"\s+", " ", q)
        if not q:
            return None

        if q in self.apps:
            return q, self.apps[q]

        # Проверяем алиасы и вхождения
        for name, target in self.apps.items():
            if q == name or (len(q) >= 3 and (q in name or name in q)):
                return name, target

        matches = difflib.get_close_matches(q, list(self.apps.keys()), n=1, cutoff=0.68)
        if matches:
            return matches[0], self.apps[matches[0]]
        return None


def launch_target(target: str) -> None:
    """Безопасно запускает программу, .lnk ярлык или протокол."""
    if target.startswith("start ") or "--processStart" in target:
        subprocess.Popen(target, shell=True)
        return
    if platform.system() == "Windows":
        os.startfile(target)  # type: ignore[attr-defined]
    elif platform.system() == "Darwin":
        subprocess.Popen(["open", target])
    else:
        subprocess.Popen([target])


def get_system_stats() -> Dict[str, str]:
    """Возвращает базовую статистику ПК (RAM и диск) без сторонних библиотек."""
    stats = {"ram": "—", "disk": "—"}
    try:
        if platform.system() == "Windows":
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_uint32),
                    ("dwMemoryLoad", ctypes.c_uint32),
                    ("ullTotalPhys", ctypes.c_uint64),
                    ("ullAvailPhys", ctypes.c_uint64),
                    ("ullTotalPageFile", ctypes.c_uint64),
                    ("ullAvailPageFile", ctypes.c_uint64),
                    ("ullTotalVirtual", ctypes.c_uint64),
                    ("ullAvailVirtual", ctypes.c_uint64),
                    ("ullAvailExtendedVirtual", ctypes.c_uint64),
                ]

            mem = MEMORYSTATUSEX()
            mem.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem))  # type: ignore[attr-defined]
            stats["ram"] = f"{mem.dwMemoryLoad}%"
        import shutil

        total, used, free = shutil.disk_usage(BASE_DIR.anchor or "/")
        stats["disk"] = f"{free // (1024**3)} ГБ своб."
    except Exception:
        pass
    return stats


def fetch_weather_summary(city: str = "Харків") -> str:
    """Короткая строка погоды для виджета."""
    codes = {
        0: "Ясно", 1: "Малооблачно", 2: "Облачно", 3: "Пасмурно",
        45: "Туман", 51: "Морось", 61: "Дождь", 71: "Снег", 95: "Гроза",
    }
    try:
        geo_url = "https://geocoding-api.open-meteo.com/v1/search?count=1&language=ru&name=" + urllib.parse.quote(city)
        with urllib.request.urlopen(geo_url, timeout=5) as r:
            geo = json.loads(r.read().decode("utf-8"))
        if geo.get("results"):
            lat = geo["results"][0]["latitude"]
            lon = geo["results"][0]["longitude"]
            name = geo["results"][0]["name"]
        else:
            lat, lon, name = 49.9935, 36.2304, city
        w_url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m,weather_code&timezone=auto"
        with urllib.request.urlopen(w_url, timeout=5) as r2:
            w = json.loads(r2.read().decode("utf-8"))
        cur = w["current"]
        cond = codes.get(cur.get("weather_code", 0), "Погода")
        return f"{name}: {cur['temperature_2m']}°C, {cond}"
    except Exception:
        return f"{city}: нет сети"


class VoiceEngine:
    """Голосовой ввод/вывод с непрерывным прослушиванием (RU / UK / EN) без pyaudio."""

    def __init__(self, language: str = "auto", languages: Optional[List[str]] = None) -> None:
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

    def _listen_windows_continuous(self, stop_check: Optional[Any] = None) -> Optional[Any]:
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
        chunk_bytes = 1600 * 2
        wfx = WAVEFORMATEX(1, 1, sample_rate, sample_rate * 2, 2, 16, 0)
        h_wave = wintypes.HANDLE()

        if winmm.waveInOpen(ctypes.byref(h_wave), 0xFFFFFFFF, ctypes.byref(wfx), 0, 0, 0) != 0:
            return None

        raw_bufs = [ctypes.create_string_buffer(chunk_bytes) for _ in range(4)]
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
        threshold = 220.0

        try:
            while True:
                if stop_check is not None and not stop_check():
                    return None
                for hdr, _buf in hdrs:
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
                                    return self._sr.AudioData(b"".join(recorded_chunks), sample_rate, 2)
                            else:
                                silent_chunks = 0
                            if len(recorded_chunks) >= 120:
                                return self._sr.AudioData(b"".join(recorded_chunks), sample_rate, 2)
                time.sleep(0.02)
        finally:
            winmm.waveInReset(h_wave)
            for hdr, _ in hdrs:
                winmm.waveInUnprepareHeader(h_wave, ctypes.byref(hdr), ctypes.sizeof(hdr))
            winmm.waveInClose(h_wave)

    def _recognize_multilang(self, audio: Any) -> Optional[str]:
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

        _best_conf, best_text = max(results, key=lambda x: x[0], default=(0.0, ""))
        if best_text:
            return best_text
        raise self._sr.UnknownValueError()

    def listen(self, phrase_time_limit: int = 12, stop_check: Optional[Any] = None) -> Optional[str]:
        self.last_error_fatal = False
        self.last_status = ""
        if not self.stt_available or self._sr is None or self._recognizer is None:
            return None
        try:
            if self._has_pyaudio:
                with self._sr.Microphone() as source:
                    self._recognizer.adjust_for_ambient_noise(source, duration=0.4)
                    audio = self._recognizer.listen(source, timeout=None, phrase_time_limit=phrase_time_limit)
            elif platform.system() == "Windows":
                audio = self._listen_windows_continuous(stop_check=stop_check)
                if audio is None:
                    return None
            else:
                return None

            return self._recognize_multilang(audio)
        except self._sr.UnknownValueError:
            self.last_status = "Слушаю постоянно..."
            return None
        except self._sr.RequestError as e:
            self.last_status = f"Ошибка распознавания: {e}"
            return None
        except Exception as e:
            self.last_status = f"Ошибка микрофона: {e}"
            return None


class AIBackend:
    """Клиент ИИ + умный роутер с учётом установленных программ и сценариев."""

    def __init__(self, ai_config: Dict[str, Any]) -> None:
        self.provider = ai_config.get("provider", "gemini").lower()
        self.model = ai_config.get("model", "gemini-2.5-flash")
        self.gemini_api_key = str(ai_config.get("gemini_api_key", "")).strip()
        self.smart_routing = bool(ai_config.get("smart_routing", True))
        self.system_prompt = ai_config.get(
            "system_prompt",
            "Ты персональный ИИ-помощник Джарвис. Отвечай кратко, дружелюбно и ТОЛЬКО на русском языке.",
        )
        self.ollama_url = ai_config.get("ollama_url", "http://localhost:11434/api/generate")
        self.openai_base_url = ai_config.get("openai_base_url", "https://api.openai.com/v1").rstrip("/")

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
        clean_q = re.sub(
            r"^(что такое|кто такой|кто такая|расскажи про|объясни|почему|зачем|как работает)\s+",
            "",
            prompt.strip().lower(),
        ).strip(" ?!.") or prompt.strip()
        try:
            search_url = "https://ru.wikipedia.org/w/api.php?action=opensearch&limit=1&format=json&search=" + urllib.parse.quote(clean_q)
            req = urllib.request.Request(search_url, headers={"User-Agent": "JarvisAssistant/2.0"})
            with urllib.request.urlopen(req, timeout=6) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if len(data) >= 2 and data[1]:
                sum_url = "https://ru.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(data[1][0])
                req2 = urllib.request.Request(sum_url, headers={"User-Agent": "JarvisAssistant/2.0"})
                with urllib.request.urlopen(req2, timeout=6) as resp2:
                    extract = json.loads(resp2.read().decode("utf-8")).get("extract", "").strip()
                if extract:
                    return extract
        except Exception:
            pass
        return "Добавь ИИ-ключ (кнопка «ИИ-ключ»), чтобы я отвечал на любые сложные вопросы."

    def route_free_command(
        self,
        query: str,
        known_apps: List[str],
        scenario_names: List[str],
    ) -> Optional[Dict[str, str]]:
        if not self.smart_routing or not self.is_configured():
            return None
        apps_sample = ", ".join(known_apps[:45])
        scen_sample = ", ".join(scenario_names[:20])
        router_prompt = (
            f'Пользователь сказал компьютеру: "{query}".\n'
            f"Доступные программы/игры на ПК: {apps_sample}.\n"
            f"Доступные сценарии: {scen_sample}.\n"
            "Определи, что хочет пользователь, и верни ТОЛЬКО JSON:\n"
            '{"action": "launch_app" | "run_scenario" | "play_youtube" | "play_playlist" | "open_url" | "say", "value": "...", "reply": "..."}\n'
            "Правила:\n"
            "- Если просит открыть программу или игру из списка — action='launch_app', value=точное имя из списка.\n"
            "- Если просит запустить сценарий/режим — action='run_scenario', value=название сценария.\n"
            "- Если просит включить песню/музыку/видео — action='play_youtube', value=запрос.\n"
            "- Если это обычный вопрос — action='say', value='', reply=краткий ответ на русском."
        )
        raw = self.ask(router_prompt)
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if not m:
            return None
        try:
            data = json.loads(m.group(0))
            if data.get("action") in {"launch_app", "run_scenario", "play_youtube", "play_playlist", "open_url", "say"}:
                return {
                    "action": str(data.get("action", "say")),
                    "value": str(data.get("value", "")),
                    "reply": str(data.get("reply", "Готово.")),
                }
        except Exception:
            pass
        return None

    def _post_json(self, url: str, payload: Dict[str, Any], headers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        req_headers = {"Content-Type": "application/json"}
        if headers:
            req_headers.update(headers)
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=req_headers, method="POST")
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
        endpoints = [f"{host}/{m}:generateContent?key={api_key}" for host in hosts for m in models_to_try]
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
                    detail = e.read().decode("utf-8", errors="ignore")[:200]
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
        payload = {"model": self.model, "prompt": f"{self.system_prompt}\n\nЗапрос: {prompt}", "stream": False}
        try:
            res = self._post_json(self.ollama_url, payload)
            return res.get("response", "").strip() or "Пустой ответ от Ollama."
        except Exception as e:
            return f"Не удалось связаться с Ollama: {e}"

    def _ask_openai(self, prompt: str) -> str:
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if not api_key:
            return "Не задан OPENAI_API_KEY."
        url = f"{self.openai_base_url}/chat/completions"
        payload = {"model": self.model, "messages": [{"role": "system", "content": self.system_prompt}, {"role": "user", "content": prompt}]}
        try:
            res = self._post_json(url, payload, headers={"Authorization": f"Bearer {api_key}"})
            return res["choices"][0]["message"]["content"].strip()
        except Exception as e:
            return f"Ошибка OpenAI API: {e}"


class PersonalAssistant:
    """Ядро Джарвиса: сценарии, автопоиск программ, команды, голос и ИИ."""

    def __init__(self, config_path: Path = CONFIG_PATH) -> None:
        self.config_path = config_path
        self.config = load_config(config_path)
        self.apps = AppDiscovery()
        self._apply_config()
        self.voice = VoiceEngine(
            self.config.get("voice_language", "auto"),
            self.config.get("voice_languages", ["ru-RU", "uk-UA", "en-US"]),
        )

    def _apply_config(self) -> None:
        self.name = self.config.get("assistant_name", "Джарвис")
        self.wake_words = [w.lower().strip() for w in self.config.get("wake_words", []) if w.strip()]
        self.require_wake_word = bool(self.config.get("require_wake_word", True))
        self.fuzzy_threshold = float(self.config.get("fuzzy_threshold", 0.60))
        self.voice_output = bool(self.config.get("voice_output", True))
        self.ai = AIBackend(self.config.get("ai", {}))

    def reload(self) -> str:
        self.config = load_config(self.config_path)
        self._apply_config()
        return f"Обновлено: {len(self.config.get('commands', []))} команд, {len(self.config.get('scenarios', {}))} сценариев."

    @staticmethod
    def _normalize(text: str) -> str:
        text = text.lower().strip().replace("ё", "е")
        text = re.sub(r"[,.!?;:\"'()]+", " ", text)
        return re.sub(r"\s+", " ", text).strip()

    @classmethod
    def _canonicalize(cls, text: str) -> str:
        tokens = cls._normalize(text).split()
        return " ".join(ACTION_SYNONYMS.get(tok, tok) for tok in tokens if tok not in FILLER_WORDS)

    def _strip_wake_word(self, text: str) -> Tuple[bool, str]:
        norm = self._normalize(text)
        for wake in sorted(self.wake_words, key=len, reverse=True):
            w_norm = self._normalize(wake)
            if norm == w_norm:
                return True, ""
            if norm.startswith(w_norm + " "):
                return True, norm[len(w_norm) :].strip()
        return False, norm

    def match_scenario(self, query: str) -> Optional[Tuple[str, List[str]]]:
        scenarios: Dict[str, List[str]] = self.config.get("scenarios", {})
        q_norm = self._normalize(query)
        q_canon = self._canonicalize(query)
        q_clean = re.sub(r"^(?:открой|включи|запусти|сценарий|режим)\s+", "", q_norm).strip()
        for name, steps in scenarios.items():
            n_norm = self._normalize(name)
            if q_norm == n_norm or q_canon == n_norm or q_clean == n_norm:
                return name, steps
            if n_norm in q_norm and len(n_norm) >= 4:
                return name, steps
        return None

    def run_scenario(self, name: str, steps: List[str]) -> str:
        results = []
        for step in steps:
            res = self.handle_input(step, bypass_wake=True)
            if res:
                results.append(f"• {step}: {res}")
        return f"Сценарий «{name}» выполнен:\n" + "\n".join(results)

    def match_command(self, query: str) -> Optional[Tuple[Dict[str, Any], str]]:
        norm_query = self._normalize(query)
        canon_query = self._canonicalize(query)
        query_words = norm_query.split()
        query_word_set = set(query_words) | set(canon_query.split())
        commands = self.config.get("commands", [])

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
                            return cmd, q_variant[len(t_variant) :].strip()

        if query_words and query_words[0] in QUESTION_STARTERS and len(query_words) >= 3:
            return None

        best_kw_cmd, best_kw_hits = None, 0
        for cmd in commands:
            if "{arg}" in cmd.get("value", ""):
                continue
            keywords = {self._normalize(k) for k in cmd.get("keywords", []) if k.strip()}
            hits = len(query_word_set & keywords)
            if hits > best_kw_hits:
                best_kw_hits, best_kw_cmd = hits, cmd
        if best_kw_cmd is not None and best_kw_hits >= 1:
            return best_kw_cmd, ""

        best_cmd, best_score = None, 0.0
        for cmd in commands:
            for trigger in cmd.get("triggers", []):
                t_canon = self._canonicalize(trigger)
                if not t_canon:
                    continue
                score = difflib.SequenceMatcher(None, canon_query, t_canon).ratio()
                if score > best_score:
                    best_score, best_cmd = score, cmd
        if best_cmd is not None and best_score >= self.fuzzy_threshold:
            return best_cmd, ""
        return None

    def _fetch_youtube_ids(self, query: str) -> List[str]:
        search_url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(query)
        req = urllib.request.Request(search_url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            html = resp.read().decode("utf-8", errors="ignore")
        return list(dict.fromkeys(re.findall(r'"videoId":"([a-zA-Z0-9_-]{11})"', html)))

    def execute_command(self, cmd: Dict[str, Any], arg: str = "") -> str:
        action = cmd.get("action", "say")
        value = cmd.get("value", "")
        reply = cmd.get("reply", "Готово.")

        if action == "say":
            return reply or value
        if action == "run_scenario":
            scen = self.match_scenario(value or arg)
            if scen:
                return self.run_scenario(scen[0], scen[1])
            return f"Сценарий «{value or arg}» не найден."
        if action == "launch_app":
            target_name = value.replace("{arg}", arg).strip()
            resolved = self.apps.resolve(target_name)
            if resolved:
                app_name, app_path = resolved
                try:
                    launch_target(app_path)
                    return f"Запускаю {app_name}."
                except Exception as e:
                    return f"Не удалось запустить {app_name}: {e}"
            return f"Программа «{target_name}» не найдена на компьютере."
        if action == "open_url":
            url = value.replace("{arg}", urllib.parse.quote(arg) if arg else "")
            webbrowser.open(url)
            return reply.replace("{arg}", arg).strip()
        if action == "play_playlist":
            raw_q = value.replace("{arg}", arg).strip()
            saved = self.config.get("playlists", {})
            q_norm = self._normalize(raw_q)
            for pl_name, pl_url in saved.items():
                if pl_url and self._normalize(pl_name) in q_norm:
                    webbrowser.open(pl_url)
                    return f"Включаю твой плейлист «{pl_name}»."
            if re.search(r"\b(?:спотифай|spotify)\b", q_norm):
                clean_q = re.sub(r"\b(?:в|на)?\s*(?:спотифай|spotify)\b", "", raw_q, flags=re.I).strip()
                url = "https://open.spotify.com/search/" + urllib.parse.quote(clean_q) + "/playlists" if clean_q else "https://open.spotify.com/collection/playlists"
                webbrowser.open(url)
                return f"Открываю плейлисты в Spotify{': ' + clean_q if clean_q else ''}."
            if re.search(r"\b(?:ютуб\s*мьюзик|youtube\s*music)\b", q_norm):
                clean_q = re.sub(r"\b(?:в|на)?\s*(?:ютуб\s*мьюзик|youtube\s*music)\b", "", raw_q, flags=re.I).strip()
                url = "https://music.youtube.com/search?q=" + urllib.parse.quote(clean_q) if clean_q else "https://music.youtube.com/library/playlists"
                webbrowser.open(url)
                return f"Открываю плейлисты в YouTube Music{': ' + clean_q if clean_q else ''}."
            if not q_norm:
                webbrowser.open("https://www.youtube.com/feed/playlists")
                return "Открываю твои плейлисты на YouTube."
            search_url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(raw_q) + "&sp=EgIQAw%3D%3D"
            try:
                req = urllib.request.Request(search_url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
                with urllib.request.urlopen(req, timeout=8) as resp:
                    html = resp.read().decode("utf-8", errors="ignore")
                pl_ids = list(dict.fromkeys(re.findall(r'"playlistId":"([a-zA-Z0-9_-]{12,})"', html)))
                if pl_ids:
                    webbrowser.open(f"https://www.youtube.com/playlist?list={pl_ids[0]}")
                    return f"Открываю плейлист «{raw_q}»."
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
                    base = "https://music.youtube.com/watch?v=" if platform_target == "yt_music" else "https://www.youtube.com/watch?v="
                    webbrowser.open(base + video_ids[0])
                    place_name = "YouTube Music" if platform_target == "yt_music" else "YouTube"
                    return f"Включаю «{query}» на {place_name}."
            except Exception:
                pass
            webbrowser.open("https://www.youtube.com/results?search_query=" + urllib.parse.quote(query))
            return f"Открываю результаты по запросу «{query}»."
        if action == "random_youtube":
            topics = ["интересные факты", "космос документальный", "технологии будущего", "смешные животные", "наука простыми словами"]
            query = arg.strip() if arg.strip() else random.choice(topics)
            try:
                video_ids = self._fetch_youtube_ids(query)
                if video_ids:
                    webbrowser.open(f"https://www.youtube.com/watch?v={random.choice(video_ids[:15])}")
                    return f"Включаю случайное видео по теме «{query}»."
            except Exception:
                pass
            webbrowser.open("https://www.youtube.com/results?search_query=" + urllib.parse.quote(query))
            return f"Открываю подборку по теме «{query}»."
        if action == "shell":
            command_str = value.replace("{arg}", arg)
            try:
                if cmd.get("background", False):
                    subprocess.Popen(command_str, shell=True)
                    return reply.replace("{arg}", arg)
                result = subprocess.run(command_str, shell=True, capture_output=True, text=True, timeout=15)
                output = (result.stdout or result.stderr or "").strip()
                return f"{reply}\n{output}" if output and cmd.get("show_output", True) else reply.replace("{arg}", arg)
            except Exception as e:
                return f"Ошибка выполнения: {e}"
        if action == "open_app":
            try:
                launch_target(value)
                return reply
            except Exception as e:
                return f"Не удалось открыть '{value}': {e}"
        if action == "datetime":
            return datetime.datetime.now().strftime("Сейчас %d.%m.%Y, %H:%M:%S.")
        if action == "ai_prompt":
            return self.ai.ask(value.replace("{arg}", arg).strip())
        return f"Неизвестное действие: {action}"

    def add_scenario(self, name: str, steps_list: List[str]) -> str:
        self.config.setdefault("scenarios", {})[name.strip()] = steps_list
        save_config(self.config, self.config_path)
        return f"Сценарий «{name.strip()}» сохранён ({len(steps_list)} шагов)!"

    def add_command(self, triggers: List[str], action: str, value: str, reply: str = "Готово.") -> str:
        new_cmd = {
            "name": triggers[0].capitalize() if triggers else "Команда",
            "triggers": triggers,
            "action": action,
            "value": value,
            "reply": reply or "Готово.",
        }
        self.config.setdefault("commands", []).append(new_cmd)
        save_config(self.config, self.config_path)
        return f"Команда «{new_cmd['name']}» добавлена!"

    def get_commands_summary(self) -> str:
        lines = ["=== СЦЕНАРИИ ==="]
        for s_name, steps in self.config.get("scenarios", {}).items():
            lines.append(f"• {s_name}: {', '.join(steps)}")
        lines.append("\n=== КОМАНДЫ ===")
        for idx, cmd in enumerate(self.config.get("commands", []), 1):
            lines.append(f"{idx}. {cmd.get('name') or cmd.get('action')}: {', '.join(cmd.get('triggers', [])[:3])}")
        return "\n".join(lines)

    def handle_input(self, raw_text: str, bypass_wake: bool = False) -> Optional[str]:
        text = raw_text.strip()
        if not text:
            return None
        if text == "/list":
            return self.get_commands_summary()
        if text == "/reload":
            return self.reload()

        has_wake, cleaned = self._strip_wake_word(text)
        if self.require_wake_word and not bypass_wake and not has_wake:
            return None
        query = cleaned if has_wake else self._normalize(text)
        if not query:
            return "Да, слушаю! Чем помочь?"

        # 1. Проверяем сценарии ("игровой режим", "доброе утро", ...)
        scen = self.match_scenario(query)
        if scen:
            return self.run_scenario(scen[0], scen[1])

        # 2. Проверяем явные команды из commands.json
        matched = self.match_command(query)
        if matched:
            return self.execute_command(matched[0], matched[1])

        # 3. Автоматический запуск установленных программ и игр по названию ("открой телеграм", "запусти кс 2", "включи дискорд")
        m_open = re.match(
            r"^(?:открой|открыть|запусти|запустить|включи|включить|вруби|open|launch|start)\s+(.+)$",
            self._normalize(query),
        )
        if m_open:
            app_candidate = m_open.group(1).strip()
            resolved = self.apps.resolve(app_candidate)
            if resolved:
                return self.execute_command({"action": "launch_app", "value": resolved[0]})
        else:
            # Или просто название установленной программы/игры целиком
            resolved = self.apps.resolve(query)
            if resolved and len(query) >= 3:
                return self.execute_command({"action": "launch_app", "value": resolved[0]})

        # 4. Умный ИИ-роутер для любых нестандартных формулировок
        routed = self.ai.route_free_command(query, self.apps.display_names, list(self.config.get("scenarios", {}).keys()))
        if routed:
            return self.execute_command(routed)

        return self.ai.ask(query)


def normalize_update_url(raw_url: str) -> str:
    url = raw_url.strip().rstrip("/")
    if not url:
        return ""
    m = re.match(r"https?://github\.com/([^/]+)/([^/]+?)(?:\.git)?/?$", url)
    if m:
        return f"https://raw.githubusercontent.com/{m.group(1)}/{m.group(2)}/main/"
    return url + "/"


def check_and_apply_update(assistant: PersonalAssistant) -> Tuple[bool, str]:
    raw_url = str(assistant.config.get("update_url", "")).strip()
    base_url = normalize_update_url(raw_url)
    if not base_url:
        return False, "Не указана ссылка update_url."
    try:
        req = urllib.request.Request(f"{base_url}version.json?t={int(time.time())}", headers={"User-Agent": "JarvisUpdater/2.0"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            info = json.loads(resp.read().decode("utf-8"))
        remote_ver = str(info.get("version", "")).strip()
        if not remote_ver or remote_ver == APP_VERSION:
            return False, f"Установлена актуальная версия ({APP_VERSION})."

        for remote_name in ("assistant.pyw", "assistant.py", "tg_bot.pyw", "tg_bot.py"):
            try:
                code = urllib.request.urlopen(f"{base_url}{remote_name}?t={int(time.time())}", timeout=10).read()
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

        try:
            remote_cfg = json.loads(urllib.request.urlopen(f"{base_url}commands.json?t={int(time.time())}", timeout=10).read().decode("utf-8"))
            existing_names = {c.get("name") for c in assistant.config.get("commands", [])}
            for cmd in remote_cfg.get("commands", []):
                if cmd.get("name") not in existing_names:
                    assistant.config.setdefault("commands", []).append(cmd)
            for s_name, s_steps in remote_cfg.get("scenarios", {}).items():
                assistant.config.setdefault("scenarios", {}).setdefault(s_name, s_steps)
            assistant.config["version"] = remote_ver
            save_config(assistant.config, assistant.config_path)
        except Exception:
            pass

        notes = str(info.get("notes", "")).strip()
        return True, f"Обновлено до {remote_ver}!" + (f"\n{notes}" if notes else "")
    except Exception as e:
        return False, f"Ошибка проверки обновлений: {e}"


def run_gui(assistant: PersonalAssistant) -> None:
    """Современный интерфейс JARVIS 2.0 с виджетами, боковой панелью и темами."""
    import tkinter as tk
    from tkinter import filedialog, messagebox, simpledialog

    root = tk.Tk()
    root.title(f"{assistant.name} {APP_VERSION}")
    root.geometry("920x640")
    root.minsize(380, 360)

    ui_queue: queue.Queue[Tuple[str, str]] = queue.Queue()
    voice_active = False
    current_theme = assistant.config.get("theme", "dark")
    if current_theme not in THEMES:
        current_theme = "dark"
    custom_bg_path = str(assistant.config.get("custom_bg_path", ""))
    bg_photo_ref: Optional[Any] = None

    bg_canvas = tk.Canvas(root, highlightthickness=0, bd=0)
    bg_canvas.place(x=0, y=0, relwidth=1, relheight=1)

    # Главный контейнер: слева виджеты, справа чат
    main_wrap = tk.Frame(root)
    main_wrap.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

    sidebar = tk.Frame(main_wrap, width=230, padx=10, pady=10)
    sidebar.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8))
    sidebar.pack_propagate(False)

    content = tk.Frame(main_wrap)
    content.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    # --- ВИДЖЕТЫ БОКОВОЙ ПАНЕЛИ ---
    clock_card = tk.Frame(sidebar, padx=10, pady=10, highlightthickness=1)
    clock_card.pack(fill=tk.X, pady=(0, 8))
    clock_lbl = tk.Label(clock_card, text="00:00:00", font=("Segoe UI", 20, "bold"))
    clock_lbl.pack(anchor="w")
    date_lbl = tk.Label(clock_card, text="", font=("Segoe UI", 9))
    date_lbl.pack(anchor="w")

    info_card = tk.Frame(sidebar, padx=10, pady=8, highlightthickness=1)
    info_card.pack(fill=tk.X, pady=(0, 8))
    weather_lbl = tk.Label(info_card, text="Погода: загрузка...", font=("Segoe UI", 9), justify=tk.LEFT, wraplength=190)
    weather_lbl.pack(anchor="w", pady=(0, 4))
    sys_lbl = tk.Label(info_card, text="ПК: проверка...", font=("Segoe UI", 9), justify=tk.LEFT)
    sys_lbl.pack(anchor="w")

    # Виджет мини-плеера
    media_card = tk.Frame(sidebar, padx=8, pady=8, highlightthickness=1)
    media_card.pack(fill=tk.X, pady=(0, 8))
    media_title = tk.Label(media_card, text="МЕДИА И ЗВУК", font=("Segoe UI", 8, "bold"))
    media_title.pack(anchor="w", pady=(0, 6))
    media_row = tk.Frame(media_card)
    media_row.pack(fill=tk.X)

    # Виджет сценариев
    scen_card = tk.Frame(sidebar, padx=8, pady=8, highlightthickness=1)
    scen_card.pack(fill=tk.BOTH, expand=True)
    scen_title = tk.Label(scen_card, text="СЦЕНАРИИ", font=("Segoe UI", 8, "bold"))
    scen_title.pack(anchor="w", pady=(0, 6))
    scen_list_frame = tk.Frame(scen_card)
    scen_list_frame.pack(fill=tk.BOTH, expand=True)

    # --- ПРАВАЯ ОСНОВНАЯ ОБЛАСТЬ ---
    header = tk.Frame(content, padx=12, pady=10, highlightthickness=1)
    header.pack(fill=tk.X, pady=(0, 6))

    dot_lbl = tk.Label(header, text="●", font=("Segoe UI", 12))
    dot_lbl.pack(side=tk.LEFT, padx=(0, 6))
    title_lbl = tk.Label(header, text=f"{assistant.name.upper()}", font=("Segoe UI", 13, "bold"))
    title_lbl.pack(side=tk.LEFT)
    status_lbl = tk.Label(header, text="Готов к работе", font=("Segoe UI", 9))
    status_lbl.pack(side=tk.RIGHT)

    toolbar = tk.Frame(content)
    toolbar.pack(fill=tk.X, pady=(0, 6))
    toolbar_buttons: List[tk.Button] = []

    chat_frame = tk.Frame(content, highlightthickness=1)
    chat_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 6))

    chat_box = tk.Text(
        chat_frame,
        wrap=tk.WORD,
        font=("Segoe UI", 11),
        relief=tk.FLAT,
        padx=14,
        pady=12,
        state=tk.DISABLED,
    )
    scrollbar = tk.Scrollbar(chat_frame, command=chat_box.yview)
    chat_box.configure(yscrollcommand=scrollbar.set)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    chat_box.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    # Нижняя панель ввода (кнопки всегда видны справа)
    bottom = tk.Frame(content, padx=8, pady=8, highlightthickness=1)
    bottom.pack(fill=tk.X)

    voice_btn = tk.Button(bottom, text="Голос", relief=tk.FLAT, padx=12, pady=6, font=("Segoe UI", 10, "bold"), cursor="hand2")
    voice_btn.pack(side=tk.RIGHT)

    send_btn = tk.Button(bottom, text="Отправить", relief=tk.FLAT, padx=12, pady=6, font=("Segoe UI", 10, "bold"), cursor="hand2")
    send_btn.pack(side=tk.RIGHT, padx=(6, 6))

    entry = tk.Entry(bottom, font=("Segoe UI", 11), relief=tk.FLAT)
    entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=6)

    styled_buttons: List[tk.Button] = []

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
        status_lbl.configure(text="Обрабатываю...", fg="#FBBF24")

        def worker() -> None:
            norm_q = assistant._normalize(clean)
            if any(w in norm_q for w in ("темная тема", "черная тема", "темную тему", "черную тему")):
                ui_queue.put(("theme", "dark"))
                ui_queue.put(("bot", "Включаю тёмную тему."))
                ui_queue.put(("status", "Готов к работе"))
                return
            if any(w in norm_q for w in ("светлая тема", "белая тема", "светлую тему", "белую тему")):
                ui_queue.put(("theme", "light"))
                ui_queue.put(("bot", "Включаю светлую тему."))
                ui_queue.put(("status", "Готов к работе"))
                return
            if any(w in norm_q for w in ("звездное небо", "тема космос")):
                ui_queue.put(("theme", "starry"))
                ui_queue.put(("bot", "Включаю тему «Звёздное небо»."))
                ui_queue.put(("status", "Готов к работе"))
                return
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
            ui_queue.put(("status", f"Слушаю (скажите «{assistant.name} ...»)"))
            spoken = assistant.voice.listen(stop_check=lambda: voice_active)
            if not voice_active:
                break
            if spoken:
                norm = assistant._normalize(spoken)
                if norm in {"стоп голос", "выключи голос", "текстовый режим", "отключи голос"}:
                    ui_queue.put(("voice_off", "Переключаюсь на клавиатуру."))
                    break
                ui_queue.put(("voice_cmd", spoken))
            elif assistant.voice.last_error_fatal:
                ui_queue.put(("voice_off", assistant.voice.last_status or "Ошибка микрофона."))
                break

    def toggle_voice() -> None:
        nonlocal voice_active
        if not assistant.voice.stt_available:
            messagebox.showinfo("Голос", "Установите: python -m pip install SpeechRecognition pyttsx3")
            return
        voice_active = not voice_active
        t = THEMES[current_theme]
        if voice_active:
            voice_btn.configure(text="Стоп", bg="#DC2626")
            dot_lbl.configure(fg="#EF4444")
            append_msg("Система", f"Голос активен. Начинайте фразу со слова «{assistant.name}».", "sys")
            threading.Thread(target=voice_loop, daemon=True).start()
        else:
            voice_btn.configure(text="Голос", bg=t["voice"])
            dot_lbl.configure(fg=t["accent"])
            status_lbl.configure(text="Готов к работе", fg=t["muted"])
            append_msg("Система", "Голосовой режим выключен.", "sys")

    def rebuild_scenarios_widget() -> None:
        for w in scen_list_frame.winfo_children():
            w.destroy()
        t = THEMES[current_theme]
        for s_name in list(assistant.config.get("scenarios", {}).keys()):
            b = tk.Button(
                scen_list_frame,
                text=f"▸  {s_name}",
                anchor="w",
                relief=tk.FLAT,
                padx=8,
                pady=5,
                font=("Segoe UI", 9, "bold"),
                bg=t["btn_bg"],
                fg=t["btn_fg"],
                activebackground=t["btn_hover"],
                cursor="hand2",
                command=lambda n=s_name: process_command(n, bypass_wake=True),
            )
            b.pack(fill=tk.X, pady=2)

    def add_scenario_dialog() -> None:
        name = simpledialog.askstring("Новый сценарий", "Название сценария (например: Стрим):", parent=root)
        if not name:
            return
        steps_raw = simpledialog.askstring(
            "Шаги сценария",
            "Напишите команды через запятую простыми словами\n(например: открой обс, открой дискорд, включи лоу фай):",
            parent=root,
        )
        if not steps_raw:
            return
        steps = [s.strip() for s in steps_raw.split(",") if s.strip()]
        msg = assistant.add_scenario(name, steps)
        rebuild_scenarios_widget()
        append_msg("Система", msg, "sys")

    def show_apps_popup() -> None:
        win = tk.Toplevel(root)
        win.title("Найденные программы и игры")
        win.geometry("460x480")
        t = THEMES[current_theme]
        win.configure(bg=t["bg"])
        tk.Label(win, text="Кликните по программе или игре для запуска:", font=("Segoe UI", 10, "bold"), bg=t["bg"], fg=t["fg"]).pack(pady=8)
        lb = tk.Listbox(win, bg=t["chat_bg"], fg=t["fg"], font=("Segoe UI", 10), relief=tk.FLAT)
        lb.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))
        for app_name in assistant.apps.display_names:
            lb.insert(tk.END, app_name)

        def on_dbl(_e: Any) -> None:
            sel = lb.curselection()
            if sel:
                chosen = lb.get(sel[0])
                process_command(f"открой {chosen}", bypass_wake=True)
                win.destroy()

        lb.bind("<Double-Button-1>", on_dbl)

    def show_commands_popup() -> None:
        win = tk.Toplevel(root)
        win.title("Команды и сценарии")
        win.geometry("540x460")
        t = THEMES[current_theme]
        win.configure(bg=t["bg"])
        txt = tk.Text(win, wrap=tk.WORD, bg=t["chat_bg"], fg=t["fg"], font=("Segoe UI", 10), padx=12, pady=10, relief=tk.FLAT)
        txt.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        txt.insert(tk.END, assistant.get_commands_summary())
        txt.configure(state=tk.DISABLED)

    def add_command_dialog() -> None:
        trig = simpledialog.askstring("Новая команда", "Фразы через запятую:", parent=root)
        if not trig:
            return
        act = simpledialog.askstring("Действие", "Тип (launch_app / play_youtube / play_playlist / open_url / shell / say / ai_prompt):", initialvalue="launch_app", parent=root)
        if not act:
            return
        val = simpledialog.askstring("Значение", "Название программы/игры, ссылка или команда:", parent=root)
        if val is None:
            return
        msg = assistant.add_command([x.strip() for x in trig.split(",") if x.strip()], act.strip(), val.strip())
        append_msg("Система", msg, "sys")

    def set_ai_key_dialog() -> None:
        key = simpledialog.askstring("ИИ-ключ Gemini", "Вставьте ключ Gemini API:", parent=root)
        if key is not None:
            assistant.config.setdefault("ai", {})["gemini_api_key"] = key.strip()
            save_config(assistant.config, assistant.config_path)
            assistant.reload()
            append_msg("Система", "ИИ-ключ сохранён.", "sys")

    def redraw_background() -> None:
        nonlocal bg_photo_ref
        w = max(root.winfo_width(), 400)
        h = max(root.winfo_height(), 300)
        t = THEMES[current_theme]
        bg_canvas.delete("all")
        bg_canvas.configure(bg=t["bg"])
        if current_theme == "starry":
            rng = random.Random(42)
            for _ in range(110):
                x = rng.randint(0, max(w, 1600))
                y = rng.randint(0, max(h, 1000))
                r = rng.choice([1, 1, 2, 2])
                col = rng.choice(["#FFFFFF", "#BAE6FD", "#C7D2FE", "#FDE68A"])
                bg_canvas.create_oval(x, y, x + r, y + r, fill=col, outline="")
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
        main_wrap.configure(bg=t["bg"])
        sidebar.configure(bg=t["sidebar"])
        content.configure(bg=t["bg"])
        toolbar.configure(bg=t["bg"])

        for card in (clock_card, info_card, media_card, scen_card, header, chat_frame, bottom):
            card.configure(bg=t["card"], highlightbackground=t["border"], highlightcolor=t["border"])

        for frame in (media_row, scen_list_frame):
            frame.configure(bg=t["card"])

        for lbl in (clock_lbl, title_lbl):
            lbl.configure(bg=t["card"], fg=t["fg"])
        for lbl in (date_lbl, weather_lbl, sys_lbl, media_title, scen_title, status_lbl):
            lbl.configure(bg=t["card"], fg=t["muted"])

        dot_lbl.configure(bg=t["card"], fg="#EF4444" if voice_active else t["accent"])
        chat_box.configure(bg=t["chat_bg"], fg=t["fg"])
        entry.configure(bg=t["entry_bg"], fg=t["fg"], insertbackground=t["fg"])
        send_btn.configure(bg=t["accent"], fg="#FFFFFF")
        voice_btn.configure(bg="#DC2626" if voice_active else t["voice"], fg="#FFFFFF")

        chat_box.tag_configure("user", foreground=t["user"], font=("Segoe UI", 11, "bold"))
        chat_box.tag_configure("bot", foreground=t["bot"], font=("Segoe UI", 11, "bold"))
        chat_box.tag_configure("sys", foreground=t["sys"], font=("Segoe UI", 10, "italic"))

        for b in styled_buttons:
            b.configure(bg=t["btn_bg"], fg=t["btn_fg"], activebackground=t["btn_hover"], activeforeground=t["btn_fg"])

        rebuild_scenarios_widget()
        assistant.config["theme"] = current_theme
        assistant.config["custom_bg_path"] = custom_bg_path
        save_config(assistant.config, assistant.config_path)
        redraw_background()

    def choose_theme_popup() -> None:
        win = tk.Toplevel(root)
        win.title("Оформление")
        win.geometry("280x230")
        t = THEMES[current_theme]
        win.configure(bg=t["card"])
        tk.Label(win, text="Тема приложения:", font=("Segoe UI", 11, "bold"), bg=t["card"], fg=t["fg"]).pack(pady=10)
        for key in ("dark", "light", "starry"):
            tk.Button(
                win, text=THEMES[key]["label"], width=22, pady=5, relief=tk.FLAT,
                bg=t["btn_bg"], fg=t["btn_fg"],
                command=lambda k=key: (apply_theme(k), win.destroy()),
            ).pack(pady=4)

        def pick_file() -> None:
            nonlocal custom_bg_path
            path = filedialog.askopenfilename(parent=win, title="Выберите фон", filetypes=[("Изображения", "*.png *.gif *.jpg *.jpeg *.bmp")])
            if path:
                custom_bg_path = path
                apply_theme("custom")
                win.destroy()

        tk.Button(win, text="Выбрать свой файл...", width=22, pady=5, relief=tk.FLAT, bg=t["accent"], fg="#FFFFFF", command=pick_file).pack(pady=6)

    def check_updates_click() -> None:
        if not str(assistant.config.get("update_url", "")).strip():
            url = simpledialog.askstring("Автообновление", "Ссылка на GitHub-репозиторий:", parent=root)
            if not url:
                return
            assistant.config["update_url"] = url.strip()
            save_config(assistant.config, assistant.config_path)
        status_lbl.configure(text="Проверяю обновления...", fg="#FBBF24")

        def worker() -> None:
            updated, msg = check_and_apply_update(assistant)
            if updated:
                ui_queue.put(("bot", msg + " Перезапускаю..."))
                def _restart() -> None:
                    if getattr(sys, "frozen", False):
                        clean_env = {k: v for k, v in os.environ.items() if k != "_MEIPASS2"}
                        subprocess.Popen([sys.executable], env=clean_env)
                        root.destroy()
                    else:
                        os.execl(sys.executable, sys.executable, *sys.argv)
                root.after(1200, _restart)
            else:
                ui_queue.put(("sys", msg))
            ui_queue.put(("status", "Готов к работе"))

        threading.Thread(target=worker, daemon=True).start()

    def make_btn(parent: Any, text: str, cb: Any, padx: int = 10, pady: int = 5) -> tk.Button:
        b = tk.Button(parent, text=text, command=cb, relief=tk.FLAT, padx=padx, pady=pady, font=("Segoe UI", 9, "bold"), cursor="hand2")
        b.bind("<Enter>", lambda _e: b.configure(bg=THEMES[current_theme]["btn_hover"]))
        b.bind("<Leave>", lambda _e: b.configure(bg=THEMES[current_theme]["btn_bg"]))
        styled_buttons.append(b)
        return b

    # Кнопки мини-плеера в сайдбаре
    for lbl, cmd_str in [
        ("⏮", "предыдущий трек"),
        ("⏯", "пауза"),
        ("⏭", "следующий трек"),
        ("🔉", "тише"),
        ("🔊", "громче"),
    ]:
        mb = make_btn(media_row, lbl, lambda c=cmd_str: process_command(c, bypass_wake=True), padx=7, pady=4)
        mb.pack(side=tk.LEFT, expand=True, fill=tk.X, padx=2)

    # Кнопки панели инструментов сверху (без мусорных значков)
    lang_labels = {"auto": "Язык: Авто", "ru-RU": "Язык: RU", "uk-UA": "Язык: UK", "en-US": "Язык: EN"}

    def cycle_voice_lang() -> None:
        modes = [("auto", "Язык: Авто"), ("ru-RU", "Язык: RU"), ("uk-UA", "Язык: UK"), ("en-US", "Язык: EN")]
        cur = assistant.voice.language
        idx = next((i for i, (k, _) in enumerate(modes) if k == cur), 0)
        nxt_key, nxt_label = modes[(idx + 1) % len(modes)]
        assistant.voice.language = nxt_key
        assistant.config["voice_language"] = nxt_key
        save_config(assistant.config, assistant.config_path)
        lang_btn.configure(text=nxt_label)
        append_msg("Система", f"Распознавание речи: {nxt_label}", "sys")

    for text_lbl, cb in [
        ("Программы", show_apps_popup),
        ("+ Сценарий", add_scenario_dialog),
        ("+ Команда", add_command_dialog),
        ("Команды", show_commands_popup),
        ("Тема", choose_theme_popup),
        ("ИИ-ключ", set_ai_key_dialog),
        ("Обновить", check_updates_click),
    ]:
        toolbar_buttons.append(make_btn(toolbar, text_lbl, cb, padx=9, pady=4))

    lang_btn = make_btn(toolbar, lang_labels.get(assistant.voice.language, "Язык: Авто"), cycle_voice_lang, padx=9, pady=4)
    toolbar_buttons.append(lang_btn)

    def relayout(_event: Any = None) -> None:
        w = root.winfo_width()
        # На узком окне прячем боковую панель, чтобы чат и кнопки ввода всегда были видны целиком
        if w < 620 and sidebar.winfo_ismapped():
            sidebar.pack_forget()
        elif w >= 620 and not sidebar.winfo_ismapped():
            sidebar.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8), before=content)

        avail = max(toolbar.winfo_width(), content.winfo_width() - 10, 260)
        for b in toolbar_buttons:
            b.grid_forget()
        row, col, cur_x = 0, 0, 0
        for b in toolbar_buttons:
            bw = b.winfo_reqwidth() + 6
            if col > 0 and cur_x + bw > avail:
                row += 1
                col, cur_x = 0, 0
            b.grid(row=row, column=col, padx=(0, 5), pady=2, sticky="w")
            cur_x += bw
            col += 1

    root.bind("<Configure>", lambda e: (relayout(), redraw_background() if current_theme in {"starry", "custom"} else None) if e.widget is root else None)

    def on_send(_e: Any = None) -> None:
        val = entry.get()
        entry.delete(0, tk.END)
        process_command(val, bypass_wake=False)

    entry.bind("<Return>", on_send)
    send_btn.configure(command=on_send)
    voice_btn.configure(command=toggle_voice)

    def tick_widgets() -> None:
        now = datetime.datetime.now()
        clock_lbl.configure(text=now.strftime("%H:%M:%S"))
        date_lbl.configure(text=now.strftime("%d.%m.%Y"))
        st = get_system_stats()
        sys_lbl.configure(text=f"ОЗУ: {st['ram']}  |  {st['disk']}")
        root.after(1000, tick_widgets)

    def bg_init_worker() -> None:
        count = assistant.apps.scan()
        w_text = fetch_weather_summary(str(assistant.config.get("city", "Харків")))
        ui_queue.put(("weather", w_text))
        ui_queue.put(("sys", f"Найдено программ и игр на ПК: {count}."))
        if str(assistant.config.get("update_url", "")).strip():
            updated, msg = check_and_apply_update(assistant)
            if updated:
                ui_queue.put(("sys", msg))

    def poll_queue() -> None:
        nonlocal voice_active
        while not ui_queue.empty():
            kind, payload = ui_queue.get_nowait()
            if kind == "bot":
                append_msg(assistant.name, payload, "bot")
            elif kind == "sys":
                append_msg("Система", payload, "sys")
            elif kind == "theme":
                apply_theme(payload)
            elif kind == "weather":
                weather_lbl.configure(text=payload)
            elif kind == "status":
                status_lbl.configure(text=payload, fg=THEMES[current_theme]["muted"])
            elif kind == "voice_cmd":
                process_command(payload, bypass_wake=False)
            elif kind == "voice_off":
                voice_active = False
                voice_btn.configure(text="Голос", bg=THEMES[current_theme]["voice"])
                dot_lbl.configure(fg=THEMES[current_theme]["accent"])
                status_lbl.configure(text="Готов к работе", fg=THEMES[current_theme]["muted"])
                append_msg("Система", payload, "sys")
        root.after(120, poll_queue)

    apply_theme(current_theme)
    root.after(60, relayout)
    tick_widgets()
    threading.Thread(target=bg_init_worker, daemon=True).start()
    append_msg(assistant.name, f"Готов к работе. Обращайтесь со слова «{assistant.name}» или используйте виджеты слева.", "bot")
    if bool(assistant.config.get("start_in_voice_mode", False)) and assistant.voice.stt_available:
        root.after(400, toggle_voice)
    root.after(120, poll_queue)
    entry.focus_set()
    root.mainloop()


if __name__ == "__main__":
    bot = PersonalAssistant()
    run_gui(bot)