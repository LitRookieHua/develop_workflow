"""F4CMC-185/186 车速条件复现：BS_328h (0x328) 带 E2E 注入 + 1002 会话切换断言。

F4CMC-185（阈值 3->5 km/h）：
  注入 5.0 km/h 后 1002 须正响应 5002（修复后）；5.1 km/h 须 NRC22（7F1022）。
F4CMC-186（丢失后取默认值 0，不修代码、机制验证）：
  注入 5.1 km/h -> 停发 -> 3s Com 超时窗口内 1002 须 NRC22（保持旧值，net 层设计）；
  等待 >3s 超时后 1002 须正响应 5002（ComSignalReset 置 SNA -> GetVehicleSpeed 返回 0）。

BS_328h 帧构造（对照 rx_cx.yaml dem.snapshot_inject 与 NetCom_Callout_Can.cpp）：
  byte5/6 = 车速原始值（motorola 16bit, factor 0.0078125，即 kmh*128）
  byte4 高 4 位 = 滚动计数（每帧 +1）
  byte7 = CRC8-H1D(dataId=0x000, init=0x00) 覆盖 byte4~6

用法（harness 根目录）：
  python batch2_speed_cases.py --config <DiagnosticTester>/configs/rx/rx_cx.yaml
"""
from __future__ import annotations

import argparse
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
HARNESS_LOGS = HERE / "logs"


def _ensure_tool_path(config_path: Path) -> None:
    dt = config_path.resolve().parent.parent.parent
    if str(dt) not in sys.path:
        sys.path.insert(0, str(dt))


def build_bs328h_frame(kmh: float, counter: int, is_fd: bool):
    from can_driver import CanFrame
    from report.dem_cfg import crc8_h1d

    raw = int(round(kmh / 0.0078125)) & 0xFFFF
    buf = bytearray(8)
    buf[4] = (counter & 0x0F) << 4
    buf[5] = (raw >> 8) & 0xFF
    buf[6] = raw & 0xFF
    # crc 覆盖 byte4~6（窗口内偏移 3 为 crc 位占位，跳过）
    buf[7] = crc8_h1d(bytes(buf[4:8]), 0x000, init=0x00, crc_index=3)
    return CanFrame(can_id=0x328, data=bytes(buf), is_fd=is_fd, bitrate_switch=is_fd)


class Bs328hInjector:
    """后台 20ms 周期发 BS_328h（E2E 计数逐帧 +1）。"""

    def __init__(self, driver, is_fd: bool, kmh: float, period_s: float = 0.02):
        self._driver = driver
        self._is_fd = is_fd
        self._kmh = kmh
        self._period_s = period_s
        self._stop = threading.Event()
        self._counter = 1
        self._thread: threading.Thread | None = None

    @property
    def kmh(self) -> float:
        return self._kmh

    @kmh.setter
    def kmh(self, v: float) -> None:
        self._kmh = v

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="Bs328hInjector", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)

    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                self._driver.send(build_bs328h_frame(self._kmh, self._counter, self._is_fd))
            except Exception:
                break
            self._counter = (self._counter + 1) & 0x0F
            self._stop.wait(self._period_s)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", required=True, help="DiagnosticTester rx 配置（rx_cx.yaml）")
    args = ap.parse_args()
    config_path = Path(args.config)
    _ensure_tool_path(config_path)

    from DiagnosticTester import make_driver
    from flow import load_config
    from isotp import IsoTpTransport
    from uds import UdsClient

    cfg = load_config(str(config_path))
    diag = cfg["diagnostic"]
    timing = cfg["timing"]
    run_dir = HARNESS_LOGS / ("speed_cases_" + datetime.now().strftime("%Y%m%d_%H%M%S"))
    run_dir.mkdir(parents=True, exist_ok=True)
    log_path = run_dir / "run.log"

    def log(msg: str) -> None:
        line = f"{datetime.now().strftime('%H:%M:%S.%f')[:-3]} {msg}"
        print(line)
        with log_path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")

    results: list[tuple[str, str, bool]] = []

    def check(name: str, expect_hex: str, resp_hex: str | None) -> None:
        if resp_hex is None:
            ok = False
            actual = "(timeout)"
        else:
            ok = resp_hex.upper().startswith(expect_hex.upper())
            actual = resp_hex.upper()
        results.append((name, expect_hex, ok))
        log(f"{name}: expect {expect_hex}, actual {actual} -> "
            f"{'PASS' if ok else 'FAIL'}")

    driver = make_driver(cfg)
    injector = Bs328hInjector(driver, is_fd=cfg["can"]["fd"], kmh=5.0)
    transport = IsoTpTransport(driver, tx_id=diag["request_id"],
                               rx_id=diag["response_id"],
                               is_fd=cfg["can"]["fd"], tap=None, log=None)
    transport.start()
    try:
        uds = UdsClient(transport, p2_ms=timing["p2_ms"],
                        p2star_ms=timing["p2star_ms"], log=None)

        def req(payload_hex: str):
            log(f"TX {payload_hex}")
            r = uds.request(bytes.fromhex(payload_hex))
            log(f"RX {r.response.hex().upper() if r.response else '(timeout)'}")
            return r.response.hex().upper() if r.response else None

        # --- F4CMC-185: 注入 5.0 km/h（3<5<=5 边界，修复后须正响应） ---
        log("=== F4CMC-185: speed=5.0 km/h ===")
        injector.kmh = 5.0
        injector.start()
        time.sleep(2.0)
        check("185-1003 进扩展会话", "5003", req("1003"))
        check("185-1002 speed=5.0 -> 5002", "5002", req("1002"))

        # --- F4CMC-185 回归: 5.1 km/h 须 NRC22 ---
        log("=== F4CMC-185: speed=5.1 km/h ===")
        injector.kmh = 5.1
        time.sleep(2.0)
        req("1003")
        check("185-1002 speed=5.1 -> 7F1022", "7F1022", req("1002"))

        # --- F4CMC-186: 停发 -> 3s 内保持旧值（NRC22），>3s 置 SNA（5002） ---
        log("=== F4CMC-186: stop BS_328h ===")
        injector.stop()
        check("186-1002 停发即时(3s窗口内旧值) -> 7F1022", "7F1022", req("1002"))
        log("wait 4s for Com timeout (3s) ...")
        time.sleep(4.0)
        check("186-1002 停发>3s(SNA->0) -> 5002", "5002", req("1002"))
    finally:
        injector.stop()
        transport.stop()

    n_pass = sum(1 for _, _, ok in results if ok)
    log(f"Summary: PASS {n_pass} / FAIL {len(results) - n_pass} / total {len(results)}")
    return 0 if n_pass == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
