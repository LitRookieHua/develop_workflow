"""CAN 周期报文激励器（用于 DCM NRC 0x22 车速超限等前提条件测试）。"""
from __future__ import annotations

import threading
import time
from typing import Any, Sequence

from can_driver import CanFrame

# J02 iBRS_01 (0xA0, DLC=16, 10ms) 默认 Kennungsfolge
DEFAULT_J02_IBRS01_KF: tuple[int, ...] = (
    0x6B, 0x74, 0xD7, 0x6F, 0x96, 0x66, 0xF6, 0x07,
    0x5B, 0x97, 0xF0, 0xF4, 0x1C, 0x23, 0x8B, 0x51,
)


def _make_crc8_h2f_table() -> tuple[int, ...]:
    table = []
    for i in range(256):
        c = i
        for _ in range(8):
            c = ((c << 1) ^ 0x2F) & 0xFF if (c & 0x80) else ((c << 1) & 0xFF)
        table.append(c)
    return tuple(table)


_CRC8_H2F_TABLE = _make_crc8_h2f_table()


def crc8_h2f(
    data: bytes | bytearray,
    bz: int,
    crc_index: int = 0,
    kf: Sequence[int] | None = None,
) -> int:
    """AUTOSAR E2E CRC8-H2F（对照 J02 NetCom_CRC.cpp get_crc_calculatecrc8h2f）。"""
    crc = 0xFF
    for i, b in enumerate(data):
        if i == crc_index:
            continue
        crc = _CRC8_H2F_TABLE[crc ^ b]
    kf_byte = (kf[bz & 0x0F] & 0xFF) if kf else 0x00
    crc = _CRC8_H2F_TABLE[crc ^ kf_byte]
    return (~crc) & 0xFF


def build_j02_ibrs_01_frame(
    kmh: float,
    counter: int,
    kf: Sequence[int] = DEFAULT_J02_IBRS01_KF,
    valid: bool = True,
) -> bytes:
    """构造 J02 CAN0 0xA0 (iBRS_01, 16B CAN FD, 10ms) 帧。

    信号布局（cpj_fawvw_j02.csv）：
      - Byte 0 (0|8)      : iBRS_SpdInfo1CRC8Checksum (CRC8-H2F)
      - Byte 1 (8|4)      : iBRS_SpdInfo1MsgCounter (0..15)
      - Byte 1 (12|2)     : iBRS_VehSpdVD (0=NotInit, 1=Valid, 2=Invalid)
      - Bytes 6..7 (48|15): iBRS_VehSpd (Intel, scale=0.01 km/h, 0..327.67)
    """
    buf = bytearray(16)
    cnt = counter & 0x0F
    vd = 1 if valid else 2
    buf[1] = cnt | ((vd & 0x03) << 4)
    raw_spd = max(0, min(32767, int(round(max(0.0, kmh) * 100.0))))
    buf[6] = raw_spd & 0xFF
    buf[7] = (raw_spd >> 8) & 0x7F
    buf[0] = crc8_h2f(buf, cnt, crc_index=0, kf=kf)
    return bytes(buf)


class SpeedInjector:
    """上下文管理器：后台按周期持续发车速帧，退出时先回零再停发。"""

    def __init__(
        self,
        driver: Any,
        cfg: dict[str, Any],
        kmh: float = 50.0,
        settle_s: float = 0.2,
    ):
        self._driver = driver
        self._can_fd = bool(cfg.get("can", {}).get("fd", True))
        sim_spd = (cfg.get("can_sim") or {}).get("speed") or {}
        self._can_id = int(sim_spd.get("can_id", 0xA0))
        self._period_s = max(0.005, float(sim_spd.get("period_ms", 10)) / 1000.0)
        self._kf = tuple(int(x) for x in sim_spd.get("kf", DEFAULT_J02_IBRS01_KF))
        self._kmh = float(kmh)
        self._settle_s = settle_s
        self._stop = threading.Event()
        self._counter = 0
        self._thread: threading.Thread | None = None

    def _send_once(self, kmh: float) -> None:
        payload = build_j02_ibrs_01_frame(kmh, self._counter, self._kf, valid=True)
        self._counter = (self._counter + 1) & 0x0F
        frame = CanFrame(
            can_id=self._can_id,
            data=payload,
            is_fd=self._can_fd,
            bitrate_switch=self._can_fd,
        )
        self._driver.send(frame)

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                self._send_once(self._kmh)
            except Exception:
                break
            self._stop.wait(self._period_s)

    def __enter__(self) -> "SpeedInjector":
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="SpeedInjector", daemon=True)
        self._thread.start()
        time.sleep(self._settle_s)
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.0)
        # 退出前连发 5 帧 0 km/h，确保 ECU 侧车速立即回零不污染后续用例
        for _ in range(5):
            try:
                self._send_once(0.0)
            except Exception:
                break
            time.sleep(self._period_s)
        time.sleep(0.05)
