#!/usr/bin/env python3
"""
Telegram-бот для удалённого управления помощником «Джарвис» с телефона:
- Погода в Харькове (актуальная температура, ветер, осадки через Open-Meteo).
- Интерактивное меню Харьковского метрополитена (3 линии -> 30 станций кнопками ->
  актуальное время отправления ближайших поездов в каждую сторону с официального сайта metro.kharkiv.ua).
- Быстрые кнопки управления ПК, музыкой, YouTube и ответами на вопросы.
"""

import datetime
import html as html_lib
import importlib.util
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


BASE_DIR = Path(__file__).resolve().parent


def load_assistant_module():
    for filename in ("assistant.py", "assistant.pyw"):
        target = BASE_DIR / filename
        if target.exists():
            spec = importlib.util.spec_from_file_location("assistant", target)
            if spec and spec.loader:
                mod = importlib.util.module_from_spec(spec)
                sys.modules["assistant"] = mod
                spec.loader.exec_module(mod)
                return mod
    raise FileNotFoundError(
        "Не найден файл assistant.py или assistant.pyw рядом с tg_bot.py."
    )


assistant_mod = load_assistant_module()
PersonalAssistant = assistant_mod.PersonalAssistant


# Актуальный список линий и станций Харківського метрополітену (30 станций)
KHARKIV_METRO_LINES: Dict[str, Dict[str, Any]] = {
    "red": {
        "title": "🔴 Холодногірсько-заводська",
        "stations": [
            "Холодна гора",
            "Вокзальна",
            "Центральний ринок",
            "Майдан Конституції",
            "Левада",
            "Спортивна",
            "Заводська",
            "Турбоатом",
            "Палац спорту",
            "Армійська",
            "Ім. О.С. Масельського",
            "Тракторний завод",
            "Індустріальна",
        ],
    },
    "blue": {
        "title": "🔵 Салтівська",
        "stations": [
            "Історичний музей",
            "Університет",
            "Ярослава Мудрого",
            "Київська",
            "Академіка Барабашова",
            "Академіка Павлова",
            "Студентська",
            "Салтівська",
        ],
    },
    "green": {
        "title": "🟢 Олексіївська",
        "stations": [
            "Метробудівників",
            "Захисників України",
            "Архітектора Бекетова",
            "Держпром",
            "Наукова",
            "Ботанічний сад",
            "23 Серпня",
            "Олексіївська",
            "Перемога",
        ],
    },
}

STATION_ALIASES = {
    "ім. о.с. масельського": ["масельського", "о.с. масельського"],
    "23 серпня": ["23 серпня"],
    "ярослава мудрого": ["ярослава мудрого"],
}


class KharkivMetroClient:
    """Получает реальное расписание с официального сайта metro.kharkiv.ua."""

    BASE_URL = "https://www.metro.kharkiv.ua"
    WEEKDAY_LINE_URLS = {
        "red": "https://www.metro.kharkiv.ua/hkrafiky-krukhu-kholodnohirsko-zavodska-liniia/",
        "blue": "https://www.metro.kharkiv.ua/hkrafiky-krukhu-saltivska-liniia/",
        "green": "https://www.metro.kharkiv.ua/hkrafiky-krukhu-oleksiivska-liniia/",
    }
    WEEKEND_LINE_URLS = {
        "red": "https://www.metro.kharkiv.ua/kholodnohikrsko-zavodska-liniia-vykhidni-dni/",
        "blue": "https://www.metro.kharkiv.ua/saltivska-liniia-vykhidni-dni/",
        "green": "https://www.metro.kharkiv.ua/oleksiivska-liniia-vykhidni-dni/",
    }

    def __init__(self) -> None:
        self._link_cache: Dict[Tuple[str, bool], Dict[str, str]] = {}

    def _fetch(self, url: str) -> str:
        req = urllib.request.Request(
            url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.read().decode("utf-8", errors="ignore")

    @staticmethod
    def _norm(s: str) -> str:
        s = html_lib.unescape(s).lower().replace("«", "").replace("»", "").replace('"', "")
        return re.sub(r"\s+", " ", s).strip()

    def _get_station_links(self, line_key: str, is_weekend: bool) -> Dict[str, str]:
        cache_key = (line_key, is_weekend)
        if cache_key in self._link_cache:
            return self._link_cache[cache_key]

        links: Dict[str, str] = {}
        try:
            # 1. Пробуем сначала индексную страницу расписания, чтобы найти актуальные ссылки на линии
            index_html = self._fetch(f"{self.BASE_URL}/hkrafiky-krukhu-poizdiv/")
            sub_urls = re.findall(r'href="([^"]+)"', index_html)
            line_url = (self.WEEKEND_LINE_URLS if is_weekend else self.WEEKDAY_LINE_URLS)[line_key]
            # Ищем более точную ссылку со страницы, если она там есть
            target_kw = {"red": "kholodno", "blue": "saltivska", "green": "oleksiivska"}[line_key]
            for u in sub_urls:
                if target_kw in u.lower():
                    if is_weekend and "vykhidni" in u.lower():
                        line_url = urllib.parse.urljoin(self.BASE_URL, u)
                        break
                    if not is_weekend and "vykhidni" not in u.lower():
                        line_url = urllib.parse.urljoin(self.BASE_URL, u)
                        break

            line_html = self._fetch(line_url)
            for href, label in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', line_html, re.DOTALL):
                clean_label = self._norm(re.sub(r"<[^>]+>", " ", label))
                if clean_label and ("stantsiia" in href or "vykhidni" in href or "hkrafiky" in href):
                    links[clean_label] = urllib.parse.urljoin(self.BASE_URL, href)
        except Exception:
            pass

        if links:
            self._link_cache[cache_key] = links
        return links

    LINE_TERMINALS: Dict[str, Tuple[str, str]] = {
        "red": ("Індустріальна", "Холодна гора"),
        "blue": ("Салтівська", "Історичний музей"),
        "green": ("Метробудівників", "Перемога"),
    }

    def _parse_station_schedule(
        self, page_html: str, line_key: str = "red"
    ) -> List[Tuple[str, List[str]]]:
        """Возвращает [(конечная_станция, ['05:34', '05:43', ...]), ...]."""
        clean = re.sub(r"<script.*?</script>|<style.*?</style>", " ", page_html, flags=re.DOTALL)
        clean = html_lib.unescape(re.sub(r"<[^>]+>", "\n", clean))
        lines = [ln.strip() for ln in clean.splitlines() if ln.strip()]

        directions: List[Tuple[str, List[str]]] = []
        current_dir: Optional[str] = None
        current_hour: Optional[int] = None
        times: List[str] = []
        waiting_dir_name = False

        for ln in lines:
            upper_ln = ln.upper()
            if waiting_dir_name:
                m_q = re.search(r'[«"]([^»"]+)[»"]', ln)
                current_dir = m_q.group(1).strip() if m_q else ln.strip(" .«»\"")
                waiting_dir_name = False
                continue

            if "В НАПРЯМКУ" in upper_ln:
                if current_dir and times:
                    directions.append((current_dir, times))
                m_dir = re.search(r'[«"]([^»"]+)[»"]', ln)
                if m_dir:
                    current_dir = m_dir.group(1).strip()
                else:
                    # Пробуем вытащить название после слова "СТАНЦІЇ" или ждём следующую строку
                    after = re.split(r"СТАНЦІЇ|НАПРЯМКУ", ln, flags=re.IGNORECASE)[-1].strip(" .:-«»\"")
                    if after:
                        current_dir = after
                    else:
                        current_dir = ""
                        waiting_dir_name = True
                current_hour = None
                times = []
                continue

            if current_dir is None:
                continue

            if "ВЕСТИБЮЛІ" in upper_ln or "ЧАС ВІДПРАВЛЕННЯ" in upper_ln:
                if current_dir or times:
                    directions.append((current_dir, times))
                current_dir = None
                current_hour = None
                times = []
                continue

            m_hour = re.fullmatch(r"(\d{1,2}):", ln)
            if m_hour:
                current_hour = int(m_hour.group(1))
                continue

            if current_hour is not None:
                m_min = re.fullmatch(r"(\d{2})\*?", ln)
                if m_min:
                    times.append(f"{current_hour:02d}:{m_min.group(1)}")

        if (current_dir or times) and times:
            directions.append((current_dir or "", times))

        # Если вдруг название конечной не вытащилось из HTML — подставляем известные конечные ветки
        terminals = self.LINE_TERMINALS.get(line_key, ("Напрямок 1", "Напрямок 2"))
        fixed: List[Tuple[str, List[str]]] = []
        for idx, (d_name, d_times) in enumerate(directions):
            label = d_name.strip() if d_name and len(d_name.strip()) >= 3 else terminals[min(idx, 1)]
            fixed.append((label, d_times))
        return fixed

    def get_next_trains(self, line_key: str, station_name: str) -> str:
        now = datetime.datetime.now()
        is_weekend = now.weekday() >= 5
        day_label = "вихідний день" if is_weekend else "будній день"
        now_mins = now.hour * 60 + now.minute

        links = self._get_station_links(line_key, is_weekend)
        st_norm = self._norm(station_name)
        target_url = links.get(st_norm)

        if not target_url:
            candidates = [st_norm] + STATION_ALIASES.get(st_norm, [])
            for k, u in links.items():
                if any(c in k for c in candidates):
                    target_url = u
                    break

        if target_url:
            try:
                page_html = self._fetch(target_url)
                directions = self._parse_station_schedule(page_html, line_key)
                if directions:
                    out = [
                        f"🚇 Станція «{station_name}» ({day_label}, зараз {now.strftime('%H:%M')}):",
                        "",
                    ]
                    for dir_name, times in directions:
                        upcoming: List[str] = []
                        for t_str in times:
                            hh, mm = map(int, t_str.split(":"))
                            t_mins = hh * 60 + mm
                            if t_mins >= now_mins:
                                diff = t_mins - now_mins
                                upcoming.append(f"{t_str} (через {diff} хв)")
                                if len(upcoming) >= 3:
                                    break
                        if upcoming:
                            out.append(f"➡️ В сторону конечной «{dir_name}»:")
                            out.append("   " + "  •  ".join(upcoming))
                        else:
                            first_train = times[0] if times else "05:30"
                            out.append(f"➡️ В сторону конечной «{dir_name}»:")
                            out.append(f"   Рух завершено. Перший поїзд о {first_train}")
                        out.append("")
                    out.append("ℹ️ Вестибюлі зачиняються о 22:00 (metro.kharkiv.ua)")
                    return "\n".join(out)
            except Exception:
                pass

        # Резервный ответ, если сайт временно недоступен
        return (
            f"🚇 Станція «{station_name}» ({day_label}, {now.strftime('%H:%M')}):\n"
            "Не вдалося завантажити точну таблицю з metro.kharkiv.ua.\n"
            "• Графік роботи: 05:30 – 22:00\n"
            "• Інтервали: 8–12 хв у пік, 12–15 хв вдень, 15–25 хв ввечері та у вихідні."
        )


def get_kharkiv_weather(city: str = "Харків") -> str:
    """Получает текущую погоду через бесплатный Open-Meteo API."""
    weather_codes = {
        0: "☀️ Ясно",
        1: "🌤 Переважно ясно",
        2: "⛅ Мінлива хмарність",
        3: "☁️ Хмарно",
        45: "🌫 Туман",
        48: "🌫 Паморозь",
        51: "🌦 Легка мряка",
        53: "🌦 Мряка",
        61: "🌧 Невеликий дощ",
        63: "🌧 Дощ",
        65: "🌧 Сильний дощ",
        71: "❄️ Невеликий сніг",
        73: "❄️ Сніг",
        75: "❄️ Сильний сніг",
        80: "🌦 Злива",
        95: "⛈ Гроза",
    }
    try:
        geo_url = (
            "https://geocoding-api.open-meteo.com/v1/search?count=1&language=ru&name="
            + urllib.parse.quote(city)
        )
        with urllib.request.urlopen(geo_url, timeout=6) as r:
            geo = json.loads(r.read().decode("utf-8"))
        if geo.get("results"):
            lat = geo["results"][0]["latitude"]
            lon = geo["results"][0]["longitude"]
            place = geo["results"][0]["name"]
        else:
            lat, lon, place = 49.9935, 36.2304, "Харків"

        w_url = (
            f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
            "&current=temperature_2m,apparent_temperature,relative_humidity_2m,wind_speed_10m,weather_code"
            "&daily=temperature_2m_max,temperature_2m_min&timezone=auto&forecast_days=1"
        )
        with urllib.request.urlopen(w_url, timeout=6) as r2:
            w = json.loads(r2.read().decode("utf-8"))
        cur = w["current"]
        daily = w["daily"]
        cond = weather_codes.get(cur.get("weather_code", 0), "🌤 Погода")
        return (
            f"{cond} у м. {place}\n"
            f"🌡 Температура: {cur['temperature_2m']}°C (відчувається як {cur['apparent_temperature']}°C)\n"
            f"📊 Сьогодні: від {daily['temperature_2m_min'][0]}°C до {daily['temperature_2m_max'][0]}°C\n"
            f"💧 Вологість: {cur['relative_humidity_2m']}%  •  💨 Вітер: {cur['wind_speed_10m']} км/год"
        )
    except Exception as e:
        return f"Не удалось получить погоду: {e}"


class TelegramBot:
    """Клиент Telegram Bot API с inline-меню для Харьковского метро и управлением ПК."""

    def __init__(self, token: str, allowed_ids: List[int], assistant: Any) -> None:
        self.token = token.strip()
        self.base_url = f"https://api.telegram.org/bot{self.token}"
        self.allowed_ids = set(allowed_ids)
        self.assistant = assistant
        self.metro = KharkivMetroClient()
        self.offset = 0

    def _api(self, method: str, payload: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        url = f"{self.base_url}/{method}"
        data = json.dumps(payload or {}).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=40) as resp:
            return json.loads(resp.read().decode("utf-8"))

    @staticmethod
    def main_keyboard() -> Dict[str, Any]:
        return {
            "keyboard": [
                [{"text": "🌤 Погода"}, {"text": "🚇 Метро"}, {"text": "🎵 Музыка"}],
                [{"text": "🎲 Рандом видео"}, {"text": "📺 YouTube"}, {"text": "📋 Подписки"}],
                [{"text": "🔊 Громче"}, {"text": "🔉 Тише"}, {"text": "⏯️ Пауза"}],
                [{"text": "📸 Скриншот"}, {"text": "📖 Команды"}, {"text": "🔒 Блокировка"}],
            ],
            "resize_keyboard": True,
        }

    @staticmethod
    def metro_lines_keyboard() -> Dict[str, Any]:
        return {
            "inline_keyboard": [
                [{"text": info["title"], "callback_data": f"ml:{key}"}]
                for key, info in KHARKIV_METRO_LINES.items()
            ]
        }

    @staticmethod
    def metro_stations_keyboard(line_key: str) -> Dict[str, Any]:
        stations = KHARKIV_METRO_LINES[line_key]["stations"]
        rows = []
        for idx in range(0, len(stations), 2):
            row = []
            for j in (idx, idx + 1):
                if j < len(stations):
                    row.append({"text": stations[j], "callback_data": f"ms:{line_key}:{j}"})
            rows.append(row)
        rows.append([{"text": "⬅️ Назад к линиям", "callback_data": "ml_back"}])
        return {"inline_keyboard": rows}

    def send_message(
        self,
        chat_id: int,
        text: str,
        reply_markup: Optional[Dict[str, Any]] = None,
        with_keyboard: bool = True,
    ) -> None:
        chunks = [text[i : i + 4000] for i in range(0, len(text), 4000)] or ["Готово."]
        for idx, chunk in enumerate(chunks):
            payload: Dict[str, Any] = {"chat_id": chat_id, "text": chunk}
            if idx == len(chunks) - 1:
                if reply_markup is not None:
                    payload["reply_markup"] = reply_markup
                elif with_keyboard:
                    payload["reply_markup"] = self.main_keyboard()
            try:
                self._api("sendMessage", payload)
            except Exception as e:
                print(f"Ошибка отправки сообщения: {e}")

    def _map_button_text(self, text: str) -> str:
        mapping = {
            "🎵 Музыка": "включи музыку",
            "📺 YouTube": "открой ютуб",
            "🎲 Рандом видео": "включи рандомное видео",
            "🔊 Громче": "громче",
            "🔉 Тише": "тише",
            "⏯️ Пауза": "пауза",
            "📸 Скриншот": "скриншот",
            "📋 Подписки": "мои подписки",
            "📖 Команды": "/list",
            "🔒 Блокировка": "заблокируй экран",
        }
        return mapping.get(text, text)

    def handle_callback(self, cb: Dict[str, Any]) -> None:
        cb_id = cb.get("id")
        data = cb.get("data", "")
        msg = cb.get("message") or {}
        chat_id = (msg.get("chat") or {}).get("id")
        msg_id = msg.get("message_id")
        user_id = (cb.get("from") or {}).get("id")

        if cb_id:
            try:
                self._api("answerCallbackQuery", {"callback_query_id": cb_id})
            except Exception:
                pass

        if not chat_id or (self.allowed_ids and user_id not in self.allowed_ids):
            return

        if data == "ml_back":
            self._api(
                "editMessageText",
                {
                    "chat_id": chat_id,
                    "message_id": msg_id,
                    "text": "🚇 Выберите линию Харьковского метрополитена:",
                    "reply_markup": self.metro_lines_keyboard(),
                },
            )
            return

        if data.startswith("ml:"):
            line_key = data.split(":", 1)[1]
            if line_key in KHARKIV_METRO_LINES:
                title = KHARKIV_METRO_LINES[line_key]["title"]
                self._api(
                    "editMessageText",
                    {
                        "chat_id": chat_id,
                        "message_id": msg_id,
                        "text": f"{title}\nВыберите станцию:",
                        "reply_markup": self.metro_stations_keyboard(line_key),
                    },
                )
            return

        if data.startswith("ms:"):
            _, line_key, idx_str = data.split(":", 2)
            stations = KHARKIV_METRO_LINES.get(line_key, {}).get("stations", [])
            idx = int(idx_str)
            if 0 <= idx < len(stations):
                st_name = stations[idx]
                schedule_text = self.metro.get_next_trains(line_key, st_name)
                self.send_message(chat_id, schedule_text)

    def handle_update(self, upd: Dict[str, Any]) -> None:
        if "callback_query" in upd:
            self.handle_callback(upd["callback_query"])
            return

        msg = upd.get("message") or {}
        chat = msg.get("chat") or {}
        user = msg.get("from") or {}
        chat_id = chat.get("id")
        user_id = user.get("id")
        text = (msg.get("text") or "").strip()

        if not chat_id or not user_id or not text:
            return

        if self.allowed_ids and user_id not in self.allowed_ids:
            self.send_message(
                chat_id,
                f"⛔ Доступ запрещён.\nТвой Telegram ID: {user_id}",
                with_keyboard=False,
            )
            return

        if not self.allowed_ids:
            self.send_message(
                chat_id,
                f"👋 Твой Telegram ID: {user_id}. Добавь его в commands.json -> allowed_user_ids.",
                with_keyboard=False,
            )
            return

        if text in {"/start", "/help"}:
            self.send_message(
                chat_id,
                f"🤖 {self.assistant.name} на связи!\n"
                "Нажимай кнопки ниже (Метро Харькова, Погода, Музыка, Управление ПК) или пиши команды словами.",
            )
            return

        if text == "🌤 Погода" or text.lower().startswith("погода"):
            city = text[6:].strip() if text.lower().startswith("погода") else ""
            city = city or str(self.assistant.config.get("city", "Харків"))
            self.send_message(chat_id, get_kharkiv_weather(city))
            return

        if text == "🚇 Метро" or text.lower() in {"метро", "/metro"}:
            self.send_message(
                chat_id,
                "🚇 Выберите линию Харьковского метрополитена:",
                reply_markup=self.metro_lines_keyboard(),
            )
            return

        mapped = self._map_button_text(text)
        bypass = mapped != text  # Нажатие кнопок работает без триггерного слова
        print(f"[TG {user_id}] {mapped}")
        reply = self.assistant.handle_input(mapped, bypass_wake=bypass)
        if reply:
            self.send_message(chat_id, reply)
        else:
            self.send_message(
                chat_id,
                f"Начни команду со слова «{self.assistant.name}» (или используй кнопки ниже).",
            )

    def run(self) -> None:
        print("=" * 55)
        print(f"📱 Telegram-бот для «{self.assistant.name}» запущен!")
        print(f"Разрешённые Telegram ID: {sorted(self.allowed_ids)}")
        print("=" * 55)

        while True:
            try:
                res = self._api(
                    "getUpdates",
                    {
                        "offset": self.offset,
                        "timeout": 30,
                        "allowed_updates": ["message", "callback_query"],
                    },
                )
                for upd in res.get("result", []):
                    self.offset = upd["update_id"] + 1
                    self.handle_update(upd)
            except urllib.error.HTTPError as e:
                print(f"Ошибка Telegram API ({e.code}): {e.reason}")
                time.sleep(5)
            except KeyboardInterrupt:
                print("\nБот остановлен.")
                break
            except Exception as e:
                print(f"Сетевая ошибка: {e}")
                time.sleep(5)


def main() -> None:
    bot_assistant = PersonalAssistant()
    tg_cfg = bot_assistant.config.get("telegram", {})
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip() or str(
        tg_cfg.get("bot_token", "")
    ).strip()

    if not token:
        print("Не задан токен Telegram-бота в commands.json!")
        return

    raw_ids = tg_cfg.get("allowed_user_ids", [])
    allowed_ids = [int(x) for x in raw_ids if str(x).strip().isdigit()]

    tg_bot = TelegramBot(token, allowed_ids, bot_assistant)
    tg_bot.run()


if __name__ == "__main__":
    main()