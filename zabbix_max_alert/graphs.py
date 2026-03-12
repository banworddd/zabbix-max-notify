# -*- coding: utf-8 -*-
"""
Получение графиков (PNG) из веб-интерфейса Zabbix по itemid.

Выполняет вход в веб-интерфейс по логину/паролю, затем запрашивает изображение
графика через chart.php (Zabbix 5/6) или chart3.php (fallback). Возвращает
только валидный PNG (проверка по сигнатуре файла), чтобы не отправлять в чат
страницу входа или HTML-ошибку.
"""

import logging
import re
from typing import Any, Dict, Optional

import requests

from zabbix_max_alert.models import EventData


def _is_png(data: bytes) -> bool:
    """Проверяет, что данные начинаются с сигнатуры PNG."""
    return len(data) >= 8 and data[:8] == b"\x89PNG\r\n\x1a\n"


class ZabbixGraphFetcher:
    """
    Загрузчик PNG-графиков из Zabbix по данным события и конфигурации.

    Использует веб-интерфейс Zabbix: POST логин (index.php или корень) для
    получения сессии, затем GET chart.php или chart3.php с параметрами
    itemid и периодом. Поддерживает два варианта API графиков для совместимости
    с разными версиями Zabbix.
    """

    CHART_TIMEOUT = 15
    LOGIN_TIMEOUT = 10
    USER_AGENT = "ZabbixMaxAlert/1.0"

    def __init__(self, config: Dict[str, Any]) -> None:
        """
        Args:
            config: Словарь конфигурации с ключами ZABBIX_URL, ZABBIX_USER,
                ZABBIX_PASSWORD, ZABBIX_VERIFY_SSL, ZABBIX_GRAPH_PERIOD, ENABLE_GRAPH.
        """
        self._config = config
        self._log = logging.getLogger("zabbix_max_alert.graphs")

    def fetch_png(self, event: EventData) -> Optional[bytes]:
        """
        Загружает график по первому itemid из event и возвращает байты PNG или None.

        Условия выхода без запроса:
            - ENABLE_GRAPH выключен;
            - у event нет itemid;
            - в конфиге не заданы ZABBIX_URL / ZABBIX_USER / ZABBIX_PASSWORD.

        После входа пробует chart.php (itemids[0]), затем chart3.php (items[0][itemid]).
        Возвращает результат только если ответ имеет сигнатуру PNG.

        Args:
            event: Данные события с полем itemid (один или несколько через пробел).

        Returns:
            Байты PNG-файла или None при ошибке/отключённых графиках.
        """
        self._log.debug(
            "Graph fetch start. enable_graph=%s itemid_field=%r zabbix_url=%r verify_ssl=%s period=%r",
            bool(self._config.get("ENABLE_GRAPH")),
            event.itemid,
            self._config.get("ZABBIX_URL"),
            self._config.get("ZABBIX_VERIFY_SSL"),
            self._config.get("ZABBIX_GRAPH_PERIOD"),
        )
        if not self._config.get("ENABLE_GRAPH"):
            self._log.debug("Graph fetch skipped: ENABLE_GRAPH is false.")
            return None
        if not event.itemid:
            self._log.debug("Graph fetch skipped: event.itemid is empty.")
            return None
        url = (self._config.get("ZABBIX_URL") or "").strip()
        if not url or not self._config.get("ZABBIX_USER") or not self._config.get("ZABBIX_PASSWORD"):
            self._log.debug(
                "Graph fetch skipped: missing ZABBIX_* config. url_set=%s user_set=%s pass_set=%s",
                bool(url),
                bool(self._config.get("ZABBIX_USER")),
                bool(self._config.get("ZABBIX_PASSWORD")),
            )
            return None

        session = self._create_session(url)
        if not session:
            self._log.warning("Graph fetch failed: could not create authenticated session (login failed).")
            return None

        first_item = self._first_item_id(event.itemid)
        if not first_item:
            self._log.warning("Graph fetch skipped: no numeric itemid found in %r", event.itemid)
            return None

        base = url.rstrip("/")
        period = self._config.get("ZABBIX_GRAPH_PERIOD", 10800)
        self._log.debug("Graph fetch prepared. base=%r first_item=%s period=%s", base, first_item, period)

        # 1) chart.php — стандартный endpoint в Zabbix 5/6 (Latest data)
        png = self._get_chart_php(session, base, first_item, period)
        if png:
            self._log.info("Graph fetch success via chart.php. bytes=%s", len(png))
            return png

        # 2) chart3.php — альтернативный формат (items[0][itemid], name)
        png = self._get_chart3_php(session, base, first_item, period, event)
        if png:
            self._log.info("Graph fetch success via chart3.php. bytes=%s", len(png))
        else:
            self._log.warning("Graph fetch failed: chart.php and chart3.php did not return PNG.")
        return png

    def _create_session(self, zabbix_url: str) -> Optional[requests.Session]:
        """
        Выполняет вход в веб-интерфейс Zabbix и возвращает сессию с cookies.

        Пробует POST на index.php, при неудаче — на корень URL.
        """
        session = requests.Session()
        session.verify = self._config.get("ZABBIX_VERIFY_SSL", True)
        session.headers.update({"User-Agent": self.USER_AGENT})
        user = self._config.get("ZABBIX_USER") or ""
        password = self._config.get("ZABBIX_PASSWORD") or ""
        if not user or not password:
            return None
        payload = {"name": user, "password": password, "enter": "Sign in"}
        try:
            login_url = f"{zabbix_url.rstrip('/')}/index.php"
            self._log.debug("Zabbix login attempt #1. url=%s user=%r verify_ssl=%s", login_url, user, session.verify)
            resp = session.post(login_url, data=payload, timeout=self.LOGIN_TIMEOUT, allow_redirects=True)
            self._log.debug(
                "Zabbix login response #1. status=%s cookies=%s final_url=%r",
                getattr(resp, "status_code", None),
                list(session.cookies.keys()),
                getattr(resp, "url", None),
            )
            if any(k in session.cookies for k in ("zbx_session", "zbx_sessionid")):
                self._log.info("Zabbix login success via index.php. cookies=%s", list(session.cookies.keys()))
                return session
            root_url = zabbix_url.rstrip("/")
            self._log.debug("Zabbix login attempt #2 (fallback). url=%s user=%r", root_url, user)
            resp = session.post(
                zabbix_url.rstrip("/"),
                data=payload,
                timeout=self.LOGIN_TIMEOUT,
                allow_redirects=True,
            )
            self._log.debug(
                "Zabbix login response #2. status=%s cookies=%s final_url=%r",
                getattr(resp, "status_code", None),
                list(session.cookies.keys()),
                getattr(resp, "url", None),
            )
            if any(k in session.cookies for k in ("zbx_session", "zbx_sessionid")):
                self._log.info("Zabbix login success via root URL. cookies=%s", list(session.cookies.keys()))
                return session
        except Exception:
            self._log.exception("Zabbix login exception.")
            pass
        self._log.warning("Zabbix login failed: session cookies do not contain zbx_session/zbx_sessionid.")
        return None

    @staticmethod
    def _first_item_id(itemid_field: str) -> Optional[str]:
        """Извлекает первый числовой itemid из строки (пробел-разделённые ID)."""
        return next((x for x in itemid_field.split() if re.fullmatch(r"\d+", x)), None)

    def _get_chart_php(
        self,
        session: requests.Session,
        base: str,
        item_id: str,
        period: int,
    ) -> Optional[bytes]:
        """Запрос chart.php с itemids[0] (Zabbix 5/6)."""
        url = (
            f"{base}/chart.php"
            f"?from=now-{period}&to=now"
            f"&itemids[0]={item_id}"
            "&width=900&height=220"
        )
        try:
            self._log.debug("Request chart.php. url=%s", url)
            resp = session.get(url, timeout=self.CHART_TIMEOUT)
            content_type = resp.headers.get("Content-Type") if hasattr(resp, "headers") else None
            self._log.debug(
                "chart.php response. status=%s ok=%s content_type=%r bytes=%s head=%r",
                getattr(resp, "status_code", None),
                getattr(resp, "ok", None),
                content_type,
                len(resp.content) if getattr(resp, "content", None) else 0,
                (resp.content[:32] if getattr(resp, "content", None) else b""),
            )
            if resp.ok and _is_png(resp.content):
                return resp.content
        except Exception:
            self._log.exception("chart.php request exception.")
            pass
        return None

    def _get_chart3_php(
        self,
        session: requests.Session,
        base: str,
        item_id: str,
        period: int,
        event: EventData,
    ) -> Optional[bytes]:
        """Запрос chart3.php с items[0][itemid] и name (fallback для части версий)."""
        graph_name = f"{event.host or 'Host'} - {event.name or 'Event'}"
        url = (
            f"{base}/chart3.php"
            f"?name={requests.utils.quote(graph_name)}"
            f"&from=now-{period}&to=now"
            "&width=900&height=220"
            f"&items[0][itemid]={item_id}"
            "&legend=1&showtriggers=1&showworkperiod=1"
        )
        try:
            self._log.debug("Request chart3.php. url=%s graph_name=%r", url, graph_name)
            resp = session.get(url, timeout=self.CHART_TIMEOUT)
            content_type = resp.headers.get("Content-Type") if hasattr(resp, "headers") else None
            self._log.debug(
                "chart3.php response. status=%s ok=%s content_type=%r bytes=%s head=%r",
                getattr(resp, "status_code", None),
                getattr(resp, "ok", None),
                content_type,
                len(resp.content) if getattr(resp, "content", None) else 0,
                (resp.content[:32] if getattr(resp, "content", None) else b""),
            )
            if resp.ok and _is_png(resp.content):
                return resp.content
        except Exception:
            self._log.exception("chart3.php request exception.")
            pass
        return None
