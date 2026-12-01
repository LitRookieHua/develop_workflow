"""模拟报文 Tab：信号级预设（如 J02 iBRS_01 车速/有效性）+ 原始 CAN/CAN-FD 帧单次/周期发送。"""
from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QGroupBox,
    QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea,
    QSpinBox, QVBoxLayout, QWidget,
)

from can_driver import CanFrame
from can_sim import CanSimMessage, CanSimSignal, build_frame


class CanSimTab(QWidget):
    send_once_requested = Signal(object)              # CanFrame
    start_periodic_requested = Signal(object, int, object)  # (CanFrame, cycle_ms, e2e_kf)
    update_periodic_requested = Signal(object, int, object) # (CanFrame, cycle_ms, e2e_kf)
    stop_periodic_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._presets: list[CanSimMessage] = []
        self._sig_widgets: dict[str, QWidget] = {}
        self._connected = False
        self._running = False
        self._syncing = False

        # 1. 预设选择
        self._combo_preset = QComboBox()
        self._combo_preset.addItem("自定义原始帧", None)
        preset_row = QHBoxLayout()
        preset_row.addWidget(QLabel("预设报文:"))
        preset_row.addWidget(self._combo_preset, 1)

        # 2. 动态信号区
        self._sig_box = QGroupBox("信号参数")
        self._sig_form = QFormLayout(self._sig_box)
        self._sig_form.setContentsMargins(8, 6, 8, 6)
        self._sig_form.setVerticalSpacing(4)

        # 3. 帧参数区（实时同步，也可手工编辑）
        self._edit_id = QLineEdit("0A0")
        self._edit_id.setFont(QFont("Consolas"))
        self._edit_id.setMaximumWidth(90)
        self._chk_fd = QCheckBox("FD")
        self._chk_fd.setChecked(True)
        self._chk_brs = QCheckBox("BRS")
        self._chk_brs.setChecked(True)
        self._spin_cycle = QSpinBox()
        self._spin_cycle.setRange(2, 60000)
        self._spin_cycle.setValue(10)
        self._spin_cycle.setSuffix(" ms")
        self._edit_data = QLineEdit("00" * 16)
        self._edit_data.setFont(QFont("Consolas"))

        frame_top = QHBoxLayout()
        frame_top.addWidget(QLabel("ID(hex):"))
        frame_top.addWidget(self._edit_id)
        frame_top.addWidget(self._chk_fd)
        frame_top.addWidget(self._chk_brs)
        frame_top.addWidget(QLabel("周期:"))
        frame_top.addWidget(self._spin_cycle)
        frame_top.addStretch(1)

        frame_data = QHBoxLayout()
        frame_data.addWidget(QLabel("Data(hex):"))
        frame_data.addWidget(self._edit_data, 1)

        # 4. 控制按钮
        self._btn_once = QPushButton("单次发送")
        self._btn_start = QPushButton("开始周期发送")
        self._btn_stop = QPushButton("停止")
        self._label_status = QLabel("（未连接）")
        btn_row = QHBoxLayout()
        btn_row.addWidget(self._btn_once)
        btn_row.addWidget(self._btn_start)
        btn_row.addWidget(self._btn_stop)
        btn_row.addWidget(self._label_status, 1)

        inner = QWidget()
        inner_lay = QVBoxLayout(inner)
        inner_lay.setContentsMargins(4, 4, 4, 4)
        inner_lay.setSpacing(6)
        inner_lay.addLayout(preset_row)
        inner_lay.addWidget(self._sig_box)
        inner_lay.addLayout(frame_top)
        inner_lay.addLayout(frame_data)
        inner_lay.addLayout(btn_row)
        inner_lay.addStretch(1)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(inner)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(scroll)

        # 信号接线
        self._combo_preset.currentIndexChanged.connect(self._on_preset_changed)
        self._btn_once.clicked.connect(self._on_send_once)
        self._btn_start.clicked.connect(self._on_start_periodic)
        self._btn_stop.clicked.connect(self.stop_periodic_requested.emit)
        self._edit_id.editingFinished.connect(self._maybe_hot_update)
        self._edit_data.editingFinished.connect(self._maybe_hot_update)
        self._chk_fd.toggled.connect(self._maybe_hot_update)
        self._chk_brs.toggled.connect(self._maybe_hot_update)
        self._spin_cycle.valueChanged.connect(self._maybe_hot_update)

        self._sig_box.setVisible(False)
        self._refresh_buttons()

    def set_presets(self, presets: list[CanSimMessage]) -> None:
        self._presets = list(presets)
        self._combo_preset.blockSignals(True)
        self._combo_preset.clear()
        self._combo_preset.addItem("自定义原始帧", None)
        for p in self._presets:
            self._combo_preset.addItem(p.name, p)
        if self._presets:
            self._combo_preset.setCurrentIndex(1)
        self._combo_preset.blockSignals(False)
        self._on_preset_changed(self._combo_preset.currentIndex())

    def set_connected(self, connected: bool) -> None:
        self._connected = connected
        if not connected:
            self._running = False
            self._label_status.setText("（未连接）")
        else:
            self._label_status.setText("就绪")
        self._refresh_buttons()

    def set_running(self, running: bool, status: str | None = None) -> None:
        self._running = running
        if status is not None:
            self._label_status.setText(status)
        self._refresh_buttons()

    def _refresh_buttons(self) -> None:
        self._btn_once.setEnabled(self._connected)
        self._btn_start.setEnabled(self._connected and not self._running)
        self._btn_stop.setEnabled(self._connected and self._running)

    def _clear_signal_widgets(self) -> None:
        while self._sig_form.rowCount():
            self._sig_form.removeRow(0)
        self._sig_widgets.clear()

    def _on_preset_changed(self, _index: int) -> None:
        msg: CanSimMessage | None = self._combo_preset.currentData()
        self._clear_signal_widgets()
        if msg is None:
            self._sig_box.setVisible(False)
            return

        self._syncing = True
        try:
            self._edit_id.setText(f"{msg.can_id:03X}")
            self._chk_fd.setChecked(msg.is_fd)
            self._chk_brs.setChecked(msg.bitrate_switch)
            self._spin_cycle.setValue(msg.cycle_ms)
            for sig in msg.signals:
                w = self._make_signal_widget(sig)
                self._sig_widgets[sig.name] = w
                self._sig_form.addRow(sig.label + ":", w)
            self._sig_box.setVisible(bool(msg.signals))
        finally:
            self._syncing = False
        self._rebuild_from_signals()

    def _make_signal_widget(self, sig: CanSimSignal) -> QWidget:
        if sig.choices:
            cb = QComboBox()
            for k, text in sorted(sig.choices.items()):
                cb.addItem(text, k)
            idx = cb.findData(int(sig.default))
            if idx >= 0:
                cb.setCurrentIndex(idx)
            cb.currentIndexChanged.connect(self._rebuild_from_signals)
            return cb

        sp = QDoubleSpinBox()
        decimals = 2 if sig.factor < 0.1 else (1 if sig.factor < 1 else 0)
        sp.setDecimals(decimals)
        lo = sig.min_val if sig.max_val > sig.min_val else 0.0
        hi = sig.max_val if sig.max_val > sig.min_val else 1e6
        sp.setRange(lo, hi)
        sp.setSingleStep(1.0 if sig.factor <= 1.0 else sig.factor)
        sp.setValue(sig.default)
        if sig.unit:
            sp.setSuffix(f" {sig.unit}")
        sp.valueChanged.connect(self._rebuild_from_signals)
        return sp

    def current_signal_values(self) -> dict[str, float | int]:
        vals: dict[str, float | int] = {}
        for name, w in self._sig_widgets.items():
            if isinstance(w, QComboBox):
                vals[name] = int(w.currentData())
            elif isinstance(w, QDoubleSpinBox):
                vals[name] = float(w.value())
        return vals

    def _rebuild_from_signals(self) -> None:
        if self._syncing:
            return
        msg: CanSimMessage | None = self._combo_preset.currentData()
        if msg is None:
            return
        frame = build_frame(msg, self.current_signal_values())
        self._edit_data.setText(frame.data.hex().upper())
        self._maybe_hot_update()

    def build_current_frame(self) -> CanFrame:
        id_str = self._edit_id.text().strip().lower().replace("0x", "")
        if not id_str:
            raise ValueError("CAN ID 不能为空")
        can_id = int(id_str, 16)
        if not 0x001 <= can_id <= 0x1FFFFFFF:
            raise ValueError(f"CAN ID 超出范围: 0x{can_id:X}")
        data_str = self._edit_data.text().replace(" ", "").strip()
        if not data_str or len(data_str) % 2:
            raise ValueError("Data(hex) 必须为偶数位十六进制字节串")
        data = bytes.fromhex(data_str)
        is_fd = self._chk_fd.isChecked()
        max_len = 64 if is_fd else 8
        if len(data) > max_len:
            raise ValueError(f"帧长 {len(data)} 超过上限 {max_len} 字节")
        return CanFrame(
            can_id=can_id,
            data=data,
            is_fd=is_fd,
            bitrate_switch=is_fd and self._chk_brs.isChecked(),
            is_extended=can_id > 0x7FF,
        )

    def _current_e2e_kf(self) -> tuple[int, ...]:
        msg: CanSimMessage | None = self._combo_preset.currentData()
        return msg.e2e_kf if msg is not None else ()

    def _maybe_hot_update(self) -> None:
        if self._syncing or not self._running:
            return
        try:
            frame = self.build_current_frame()
        except ValueError:
            return
        self.update_periodic_requested.emit(frame, self._spin_cycle.value(), self._current_e2e_kf())

    def _on_send_once(self) -> None:
        try:
            frame = self.build_current_frame()
        except ValueError as e:
            self._label_status.setText(f"参数错误：{e}")
            return
        self.send_once_requested.emit(frame)

    def _on_start_periodic(self) -> None:
        try:
            frame = self.build_current_frame()
        except ValueError as e:
            self._label_status.setText(f"参数错误：{e}")
            return
        self.start_periodic_requested.emit(frame, self._spin_cycle.value(), self._current_e2e_kf())
