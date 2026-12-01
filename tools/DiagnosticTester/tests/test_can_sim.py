"""can_sim 单元测试：信号编码（含 J02 iBRS_01 车速/有效性）、预设加载与周期发送器。"""
import time
from pathlib import Path

from can_driver import CanFrame
from can_sim import (
    CanSimMessage, CanSimSender, CanSimSignal, build_frame, encode_signal,
    load_presets,
)


class _DummyDriver:
    def __init__(self):
        self.sent: list[CanFrame] = []

    def send(self, frame: CanFrame) -> None:
        self.sent.append(frame)


def test_j02_ibrs_01_speed_and_validity_encoding():
    presets = load_presets(
        Path(__file__).resolve().parents[1] / "configs" / "can_sim_presets.yaml",
        project="j02",
    )
    assert presets
    ibrs = presets[0]
    assert ibrs.can_id == 0x0A0
    assert ibrs.length == 16
    assert ibrs.is_fd is True

    # 有效性=1 (bit 12..13 -> byte1 bit4..5 = 0x10), 车速=123.45 km/h (raw=12345=0x3039 -> byte6=0x39, byte7=0x30), byte0=CRC8-H2F(0x39)
    f = build_frame(ibrs, {"iBRS_VehSpdVD": 1, "iBRS_VehSpd": 123.45})
    assert f.can_id == 0x0A0
    assert len(f.data) == 16
    assert f.data[0] == 0x39
    assert f.data[1] == 0x10
    assert f.data[6] == 0x39
    assert f.data[7] == 0x30

    # 有效性=0 (无效), 车速=0, byte0=CRC8-H2F(0x9D)
    f_inv = build_frame(ibrs, {"iBRS_VehSpdVD": 0, "iBRS_VehSpd": 0.0})
    assert f_inv.data == b"\x9d" + b"\x00" * 15


def test_motorola_encoding():
    sig = CanSimSignal(name="s", label="s", start_bit=7, length=16, byte_order="motorola")
    buf = bytearray(8)
    encode_signal(buf, sig, 0x1234)
    assert buf[0] == 0x12 and buf[1] == 0x34


def test_periodic_sender_start_update_stop():
    drv = _DummyDriver()
    sender = CanSimSender(drv)
    f1 = CanFrame(0x0A0, b"\x00" * 16, is_fd=True, bitrate_switch=True)
    f2 = CanFrame(0x0A0, b"\x11" * 16, is_fd=True, bitrate_switch=True)
    sender.start(f1, 10)
    assert sender.running
    time.sleep(0.04)
    sender.update(f2, 10)
    time.sleep(0.04)
    sender.stop()
    assert not sender.running
    assert len(drv.sent) >= 2
    assert drv.sent[0].data == f1.data
    assert drv.sent[-1].data == f2.data
