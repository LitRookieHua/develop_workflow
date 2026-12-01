"""模拟 CAN/CAN-FD 报文构造、信号编码与周期发送器（无 Qt 依赖）。"""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import yaml

from can_driver import CanFrame


@dataclass(frozen=True)
class CanSimSignal:
    name: str
    label: str
    start_bit: int
    length: int
    byte_order: str = "intel"  # "intel" (@1+) or "motorola" (@0+)
    factor: float = 1.0
    offset: float = 0.0
    min_val: float = 0.0
    max_val: float = 0.0
    unit: str = ""
    choices: dict[int, str] | None = None
    default: float = 0.0


CRC8_H2F_POLY = 0x2F


def crc8_h2f(data: bytes | bytearray, counter: int, kf: tuple[int, ...] = (), crc_index: int = 0) -> int:
    """AUTOSAR E2E Profile 2 / VW CRC8-H2F (poly 0x2F, init 0xFF, final ~crc)."""
    crc = 0xFF
    for idx, b in enumerate(data):
        if idx == crc_index:
            continue
        crc ^= b
        for _ in range(8):
            crc = ((crc << 1) ^ CRC8_H2F_POLY) & 0xFF if (crc & 0x80) else ((crc << 1) & 0xFF)
    if kf:
        crc ^= kf[counter & 0x0F]
        for _ in range(8):
            crc = ((crc << 1) ^ CRC8_H2F_POLY) & 0xFF if (crc & 0x80) else ((crc << 1) & 0xFF)
    return (~crc) & 0xFF


def apply_e2e_h2f(frame: CanFrame, counter: int, kf: tuple[int, ...],
                  counter_byte: int = 1, crc_index: int = 0) -> CanFrame:
    """将 4-bit 滚动计数与 CRC8-H2F 写入帧副本并返回新 CanFrame。"""
    buf = bytearray(frame.data)
    buf[counter_byte] = (buf[counter_byte] & 0xF0) | (counter & 0x0F)
    buf[crc_index] = crc8_h2f(buf, counter, kf, crc_index=crc_index)
    return CanFrame(
        can_id=frame.can_id,
        data=bytes(buf),
        is_fd=frame.is_fd,
        bitrate_switch=frame.bitrate_switch,
        is_extended=frame.is_extended,
    )


@dataclass(frozen=True)
class CanSimMessage:
    name: str
    can_id: int
    length: int = 8
    cycle_ms: int = 10
    is_fd: bool = True
    bitrate_switch: bool = True
    is_extended: bool = False
    signals: tuple[CanSimSignal, ...] = ()
    base_data: bytes = b""
    project: str = ""
    e2e_kf: tuple[int, ...] = ()


def encode_signal(buf: bytearray, sig: CanSimSignal, phys_value: float | int) -> None:
    """将物理值按 Intel/Motorola 规则编码写入帧缓冲区（原地修改）。"""
    val = float(phys_value)
    if sig.max_val > sig.min_val:
        val = max(sig.min_val, min(sig.max_val, val))
    raw = round((val - sig.offset) / sig.factor)
    mask = (1 << sig.length) - 1
    raw &= mask

    if sig.byte_order == "intel":
        for i in range(sig.length):
            bit_pos = sig.start_bit + i
            byte_idx = bit_pos // 8
            bit_in_byte = bit_pos % 8
            if byte_idx >= len(buf):
                raise ValueError(f"信号 {sig.name} 越界：byte {byte_idx} >= {len(buf)}")
            if (raw >> i) & 1:
                buf[byte_idx] |= 1 << bit_in_byte
            else:
                buf[byte_idx] &= ~(1 << bit_in_byte)
    elif sig.byte_order == "motorola":
        bit_pos = sig.start_bit
        for i in range(sig.length - 1, -1, -1):
            byte_idx = bit_pos // 8
            bit_in_byte = bit_pos % 8
            if byte_idx >= len(buf):
                raise ValueError(f"信号 {sig.name} 越界：byte {byte_idx} >= {len(buf)}")
            if (raw >> i) & 1:
                buf[byte_idx] |= 1 << bit_in_byte
            else:
                buf[byte_idx] &= ~(1 << bit_in_byte)
            if bit_in_byte == 0:
                bit_pos = (byte_idx + 1) * 8 + 7
            else:
                bit_pos -= 1
    else:
        raise ValueError(f"不支持的字节序: {sig.byte_order}")


def build_frame(msg: CanSimMessage, values: dict[str, float | int] | None = None) -> CanFrame:
    """按预设报文与信号物理值字典构造 CanFrame。"""
    vals = values or {}
    buf = bytearray(msg.length)
    if msg.base_data:
        copy_len = min(len(msg.base_data), msg.length)
        buf[:copy_len] = msg.base_data[:copy_len]
    for sig in msg.signals:
        v = vals.get(sig.name, sig.default)
        encode_signal(buf, sig, v)
    frame = CanFrame(
        can_id=msg.can_id,
        data=bytes(buf),
        is_fd=msg.is_fd,
        bitrate_switch=msg.bitrate_switch,
        is_extended=msg.is_extended or msg.can_id > 0x7FF,
    )
    if msg.e2e_kf:
        frame = apply_e2e_h2f(frame, 0, msg.e2e_kf)
    return frame


def _parse_int(v) -> int:
    if isinstance(v, int):
        return v
    return int(str(v).strip(), 0)


def load_presets(presets_path: Path, project: str | None = None) -> list[CanSimMessage]:
    """从 YAML 加载模拟报文预设；若给定 project，匹配项目优先排前。"""
    if not presets_path.exists():
        return []
    raw = yaml.safe_load(presets_path.read_text(encoding="utf-8")) or {}
    items = raw.get("messages") or []
    msgs: list[CanSimMessage] = []
    for item in items:
        sigs = []
        for s in item.get("signals") or []:
            raw_choices = s.get("choices")
            choices = ({int(k): str(v) for k, v in raw_choices.items()}
                       if isinstance(raw_choices, dict) else None)
            sigs.append(CanSimSignal(
                name=str(s["name"]),
                label=str(s.get("label") or s["name"]),
                start_bit=int(s["start_bit"]),
                length=int(s["length"]),
                byte_order=str(s.get("byte_order", "intel")),
                factor=float(s.get("factor", 1.0)),
                offset=float(s.get("offset", 0.0)),
                min_val=float(s.get("min", 0.0)),
                max_val=float(s.get("max", 0.0)),
                unit=str(s.get("unit", "")),
                choices=choices,
                default=float(s.get("default", 0.0)),
            ))
        base_hex = str(item.get("base_data", "")).replace(" ", "")
        base_bytes = bytes.fromhex(base_hex) if base_hex else b""
        can_id = _parse_int(item["can_id"])
        raw_kf = item.get("e2e_kf") or []
        e2e_kf = tuple(_parse_int(x) for x in raw_kf)
        msgs.append(CanSimMessage(
            name=str(item["name"]),
            can_id=can_id,
            length=int(item.get("length", 8)),
            cycle_ms=int(item.get("cycle_ms", 10)),
            is_fd=bool(item.get("is_fd", True)),
            bitrate_switch=bool(item.get("bitrate_switch", True)),
            is_extended=bool(item.get("is_extended", can_id > 0x7FF)),
            signals=tuple(sigs),
            base_data=base_bytes,
            project=str(item.get("project", "")),
            e2e_kf=e2e_kf,
        ))
    if project:
        proj_l = project.lower()
        msgs.sort(key=lambda m: (0 if m.project.lower() == proj_l else 1))
    return msgs


class CanSimSender:
    """线程安全的周期 CAN 报文发送器（支持运行中热更新帧内容与周期）。"""

    def __init__(
        self,
        driver,
        on_sent: Callable[[CanFrame], None] | None = None,
        on_error: Callable[[Exception], None] | None = None,
    ):
        self._driver = driver
        self._on_sent = on_sent
        self._on_error = on_error
        self._lock = threading.Lock()
        self._frame: CanFrame | None = None
        self._cycle_s: float = 0.01
        self._e2e_kf: tuple[int, ...] = ()
        self._counter: int = 0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self, frame: CanFrame, cycle_ms: int, e2e_kf: tuple[int, ...] = ()) -> None:
        self.update(frame, cycle_ms, e2e_kf=e2e_kf)
        if self.running:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="can-sim-tx", daemon=True)
        self._thread.start()

    def update(self, frame: CanFrame, cycle_ms: int, e2e_kf: tuple[int, ...] | None = None) -> None:
        with self._lock:
            self._frame = frame
            self._cycle_s = max(0.002, float(cycle_ms) / 1000.0)
            if e2e_kf is not None:
                self._e2e_kf = tuple(e2e_kf)

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
            self._thread = None

    def _loop(self) -> None:
        next_t = time.perf_counter()
        while not self._stop.is_set():
            with self._lock:
                frame = self._frame
                cycle_s = self._cycle_s
                kf = self._e2e_kf
                cnt = self._counter
                if kf:
                    self._counter = (cnt + 1) & 0x0F
            if frame is not None:
                tx_frame = apply_e2e_h2f(frame, cnt, kf) if kf else frame
                try:
                    self._driver.send(tx_frame)
                    if self._on_sent is not None:
                        self._on_sent(tx_frame)
                except Exception as exc:
                    if self._on_error is not None:
                        self._on_error(exc)
                    break
            next_t += cycle_s
            wait_s = next_t - time.perf_counter()
            if wait_s < 0:
                next_t = time.perf_counter()
                wait_s = 0.0
            if self._stop.wait(wait_s):
                break
