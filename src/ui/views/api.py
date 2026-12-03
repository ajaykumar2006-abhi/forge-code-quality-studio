"""API lab: compose requests, inspect responses and keep a redacted history."""

from __future__ import annotations

import json
import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from ...core.models import ApiCall
from ...services.api_lab import ApiRequestSpec
from .. import theme
from ..context import ForgeContext
from ..widgets.log_view import ConsoleView
from ..widgets.panels import Card, Chip, StatTile, make_button


def _as_mapping(value) -> dict:
    """History rows store headers as JSON text; normalise both shapes."""

    if isinstance(value, dict):
        return value
    if isinstance(value, str) and value.strip():
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {}
        except json.JSONDecodeError:
            return {}
    return {}


class ApiView(QWidget):
    title = "API lab"
    subtitle = "HTTP requests with header redaction and a searchable history"
    key = "api"

    def __init__(self, ctx: ForgeContext, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self._calls: list[dict] = []
        self._last_call: ApiCall | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        header = QHBoxLayout()
        intro = QVBoxLayout()
        intro.setSpacing(2)
        title = QLabel("API lab")
        title.setObjectName("PageTitle")
        hint = QLabel("Requests run on a worker thread. Authorization, cookie and API-key headers are redacted in history.")
        hint.setObjectName("PageHint")
        hint.setWordWrap(True)
        intro.addWidget(title)
        intro.addWidget(hint)
        header.addLayout(intro, 1)
        self.chip = Chip("idle", "neutral")
        header.addWidget(self.chip)
        layout.addLayout(header)

        stats_row = QHBoxLayout()
        stats_row.setSpacing(8)
        self.total_tile = StatTile("Requests", "0", "this session")
        self.success_tile = StatTile("Successful", "0", "2xx / 3xx")
        self.avg_tile = StatTile("Average latency", "—", "milliseconds")
        for tile in (self.total_tile, self.success_tile, self.avg_tile):
            stats_row.addWidget(tile)
        layout.addLayout(stats_row)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setChildrenCollapsible(False)

        request_card = Card()
        request_card.add_heading("Request")
        url_row = QHBoxLayout()
        self.method_combo = QComboBox()
        self.method_combo.addItems(["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"])
        self.method_combo.setFixedWidth(92)
        self.url_edit = QLineEdit("https://httpbin.org/json")
        self.url_edit.setFont(theme.mono_font(11))
        self.send_button = make_button("Send", primary=True, icon="play")
        url_row.addWidget(self.method_combo)
        url_row.addWidget(self.url_edit, 1)
        url_row.addWidget(self.send_button)
        request_card.layout().addLayout(url_row)

        self.request_tabs = QTabWidget()
        self.request_tabs.setAccessibleName("Request builder")
        self.request_tabs.tabBar().setAccessibleName("Request builder")
        headers_page = QWidget()
        headers_layout = QVBoxLayout(headers_page)
        headers_layout.setContentsMargins(8, 8, 8, 8)
        self.headers_edit = QPlainTextEdit()
        self.headers_edit.setFont(theme.mono_font(11))
        self.headers_edit.setPlaceholderText("Accept: application/json\nAuthorization: Bearer <token>")
        self.headers_edit.setPlainText("Accept: application/json")
        headers_layout.addWidget(self.headers_edit)
        self.request_tabs.addTab(headers_page, "Headers")

        body_page = QWidget()
        body_layout = QVBoxLayout(body_page)
        body_layout.setContentsMargins(8, 8, 8, 8)
        self.body_edit = QPlainTextEdit()
        self.body_edit.setFont(theme.mono_font(11))
        self.body_edit.setPlaceholderText('{"key": "value"}')
        body_layout.addWidget(self.body_edit)
        self.request_tabs.addTab(body_page, "Body")

        options_page = QWidget()
        options_layout = QHBoxLayout(options_page)
        options_layout.setContentsMargins(8, 8, 8, 8)
        options_layout.addWidget(QLabel("Timeout (s)"))
        self.timeout_spin = QDoubleSpinBox()
        self.timeout_spin.setRange(1.0, 120.0)
        self.timeout_spin.setValue(float(self.ctx.settings.get("api_timeout_s", 20)))
        self.timeout_spin.setDecimals(0)
        options_layout.addWidget(self.timeout_spin)
        self.verify_check = QCheckBox("Verify TLS certificates")
        self.verify_check.setChecked(True)
        options_layout.addWidget(self.verify_check)
        options_layout.addStretch(1)
        self.request_tabs.addTab(options_page, "Options")
        request_card.layout().addWidget(self.request_tabs, 1)

        response_row = QHBoxLayout()
        response_heading = QLabel("RESPONSE")
        response_heading.setObjectName("SectionTitle")
        self.response_chip = Chip("no response", "neutral")
        self.response_meta = QLabel("")
        self.response_meta.setObjectName("Small")
        response_row.addWidget(response_heading)
        response_row.addWidget(self.response_chip)
        response_row.addWidget(self.response_meta, 1)
        self.copy_response = make_button("Copy body", quiet=True, icon="copy")
        response_row.addWidget(self.copy_response)
        request_card.layout().addLayout(response_row)

        self.response_tabs = QTabWidget()
        self.response_tabs.setAccessibleName("Response viewer")
        self.response_tabs.tabBar().setAccessibleName("Response viewer")
        self.response_body = ConsoleView(max_lines=4000)
        self.response_headers = ConsoleView(max_lines=400)
        self.response_tabs.addTab(self.response_body, "Body")
        self.response_tabs.addTab(self.response_headers, "Headers")
        request_card.layout().addWidget(self.response_tabs, 1)
        splitter.addWidget(request_card)

        history_card = Card()
        history_heading_row = QHBoxLayout()
        heading = QLabel("HISTORY")
        heading.setObjectName("SectionTitle")
        self.history_search = QLineEdit()
        self.history_search.setPlaceholderText("Search URL…")
        self.history_search.setClearButtonEnabled(True)
        history_heading_row.addWidget(heading)
        history_heading_row.addWidget(self.history_search, 1)
        history_card.layout().addLayout(history_heading_row)

        self.history_table = QTableWidget(0, 4)
        self.history_table.setAccessibleName("API request history")
        self.history_table.setHorizontalHeaderLabels(["Method", "Status", "URL", "ms"])
        self.history_table.verticalHeader().setVisible(False)
        self.history_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.history_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.history_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        self.history_table.setColumnWidth(0, 70)
        self.history_table.setColumnWidth(1, 60)
        self.history_table.setColumnWidth(3, 60)
        history_card.layout().addWidget(self.history_table, 1)

        history_actions = QHBoxLayout()
        self.reuse_button = make_button("Load request", quiet=True)
        self.delete_button = make_button("Delete", quiet=True, danger=True, icon="trash")
        self.clear_button = make_button("Clear all", quiet=True, danger=True)
        history_actions.addWidget(self.reuse_button)
        history_actions.addStretch(1)
        history_actions.addWidget(self.delete_button)
        history_actions.addWidget(self.clear_button)
        history_card.layout().addLayout(history_actions)
        splitter.addWidget(history_card)
        splitter.setSizes([740, 420])
        layout.addWidget(splitter, 1)

        self.send_button.clicked.connect(self._send)
        self.url_edit.returnPressed.connect(self._send)
        self.copy_response.clicked.connect(self._copy_body)
        self.history_search.textChanged.connect(self._refresh_history)
        self.reuse_button.clicked.connect(self._load_selected)
        self.delete_button.clicked.connect(self._delete_selected)
        self.clear_button.clicked.connect(self._clear_history)
        self.history_table.itemSelectionChanged.connect(self._show_history_call)

        service = self.ctx.api
        service.started.connect(self._on_started)
        service.finished.connect(self._on_finished)
        service.failed.connect(self._on_failed)
        self._refresh_history()

    # ------------------------------------------------------------------ request
    def _parse_headers(self) -> dict[str, str]:
        headers: dict[str, str] = {}
        for line in self.headers_edit.toPlainText().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or ":" not in line:
                continue
            name, value = line.split(":", 1)
            if name.strip():
                headers[name.strip()] = value.strip()
        return headers

    def _send(self) -> None:
        body = self.body_edit.toPlainText().strip()
        if body:
            try:
                json.loads(body)
            except json.JSONDecodeError:
                pass  # raw bodies are allowed; JSON is only validated when parseable
        spec = ApiRequestSpec(
            method=self.method_combo.currentText(),
            url=self.url_edit.text().strip(),
            headers=self._parse_headers(),
            body=body,
            timeout=float(self.timeout_spin.value()),
            verify_tls=self.verify_check.isChecked(),
        )
        self.ctx.settings.set("api_timeout_s", self.timeout_spin.value())
        self.ctx.api.send(spec)

    def _on_started(self) -> None:
        self.send_button.setEnabled(False)
        self.chip.set_status("sending", "amber")
        self.response_chip.set_status("waiting", "amber")
        self.response_body.clear()
        self.response_headers.clear()

    def _on_failed(self, message: str) -> None:
        self.send_button.setEnabled(True)
        self.chip.set_status("error", "red")
        self.response_chip.set_status("error", "red")
        self.response_meta.setText(message)
        self.ctx.notify(message, "red")

    def _on_finished(self, call: ApiCall) -> None:
        self.send_button.setEnabled(True)
        self._last_call = call
        call_id = self.ctx.store.add_api_call(call)
        call.id = call_id
        tone = "green" if call.ok else "red"
        self.chip.set_status("idle", "neutral")
        self.response_chip.set_status(
            f"{call.status_code}" if not call.error else "failed", tone
        )
        self.response_meta.setText(f"{call.duration_ms:.0f} ms · {call.method} {call.url}")
        body = call.response_body or (f"Request error: {call.error}" if call.error else "(empty body)")
        self.response_body.setPlainText(body)
        headers_text = "\n".join(f"{name}: {value}" for name, value in call.response_headers.items())
        self.response_headers.setPlainText(headers_text or "(no response headers)")
        self._refresh_history()
        self._refresh_stats()
        self.ctx.notify(f"{call.method} {call.status_code} in {call.duration_ms:.0f} ms", tone)

    def _copy_body(self) -> None:
        from PySide6.QtWidgets import QApplication

        QApplication.clipboard().setText(self.response_body.toPlainText())
        self.ctx.notify("Response body copied", "green")

    # ------------------------------------------------------------------ history
    def _refresh_history(self) -> None:
        query = self.history_search.text().strip()
        self._calls = self.ctx.store.list_api_calls(limit=int(self.ctx.settings.get("api_history_limit", 100)), search=query)
        self.history_table.setRowCount(len(self._calls))
        for index, call in enumerate(self._calls):
            self.history_table.setItem(index, 0, QTableWidgetItem(call["method"]))
            status_item = QTableWidgetItem(str(call["status_code"] or "—"))
            color = theme.GREEN if 200 <= int(call["status_code"] or 0) < 400 else theme.RED
            from PySide6.QtGui import QColor

            status_item.setForeground(QColor(color))
            self.history_table.setItem(index, 1, status_item)
            url_item = QTableWidgetItem(call["url"])
            url_item.setToolTip(call["url"])
            self.history_table.setItem(index, 2, url_item)
            self.history_table.setItem(index, 3, QTableWidgetItem(f"{call['duration_ms']:.0f}"))

    def _refresh_stats(self) -> None:
        calls = self.ctx.store.list_api_calls(limit=200)
        self.total_tile.set_value(str(len(calls)), "recorded")
        ok = sum(1 for call in calls if 200 <= int(call["status_code"] or 0) < 400)
        self.success_tile.set_value(str(ok), "2xx / 3xx")
        durations = [float(call["duration_ms"]) for call in calls if call["duration_ms"]]
        self.avg_tile.set_value(f"{sum(durations) / len(durations):.0f} ms" if durations else "—", "all requests")

    def _selected_call(self) -> dict | None:
        rows = self.history_table.selectionModel().selectedRows() if self.history_table.selectionModel() else []
        if not rows:
            return None
        index = rows[0].row()
        return self._calls[index] if 0 <= index < len(self._calls) else None

    def _show_history_call(self) -> None:
        call = self._selected_call()
        if call is None:
            return
        self.response_chip.set_status(str(call["status_code"] or "error"), "green" if 200 <= int(call["status_code"] or 0) < 400 else "red")
        self.response_meta.setText(
            f"{time.strftime('%d %b %H:%M:%S', time.localtime(call['ts']))} · {call['duration_ms']:.0f} ms · "
            f"{call['method']} {call['url']}"
        )
        self.response_body.setPlainText(call["response_body"] or call["error"] or "(empty body)")
        self.response_headers.setPlainText(
            "\n".join(f"{name}: {value}" for name, value in _as_mapping(call["response_headers"]).items())
        )

    def _load_selected(self) -> None:
        call = self._selected_call()
        if call is None:
            self.ctx.notify("Select a request from history first", "amber")
            return
        self.method_combo.setCurrentText(call["method"])
        self.url_edit.setText(call["url"])
        self.headers_edit.setPlainText(
            "\n".join(f"{name}: {value}" for name, value in _as_mapping(call["request_headers"]).items())
        )
        self.body_edit.setPlainText(call["request_body"])
        self.ctx.notify("Request loaded into the composer", "green")

    def _delete_selected(self) -> None:
        call = self._selected_call()
        if call is None:
            self.ctx.notify("Select a request to delete", "amber")
            return
        self.ctx.store.delete_api_call(int(call["id"]))
        self._refresh_history()
        self._refresh_stats()

    def _clear_history(self) -> None:
        removed = self.ctx.store.clear_api_calls()
        self._refresh_history()
        self._refresh_stats()
        self.ctx.notify(f"Cleared {removed} request(s)", "green")

    def on_show(self) -> None:
        self._refresh_history()
        self._refresh_stats()
