"""CanSimTab 无头 UI 单测。"""
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from can_sim import load_presets
from ui.can_sim_tab import CanSimTab


def _app():
    return QApplication.instance() or QApplication([])


def test_can_sim_tab_preset_and_signal_update():
    _app()
    tab = CanSimTab()
    presets = load_presets(
        Path(__file__).resolve().parents[1] / "configs" / "can_sim_presets.yaml",
        project="j02",
    )
    tab.set_presets(presets)
    tab.set_connected(True)

    # 默认有效性=1, 车速=60.0 -> raw=6000=0x1770 -> byte1=0x10, byte6=0x70, byte7=0x17
    frame = tab.build_current_frame()
    assert frame.can_id == 0x0A0
    assert frame.data[1] == 0x10
    assert frame.data[6] == 0x70
    assert frame.data[7] == 0x17

    # 修改车速与有效性后，Data 同步刷新
    tab._sig_widgets["iBRS_VehSpdVD"].setCurrentIndex(0)  # 0: Invalid
    tab._sig_widgets["iBRS_VehSpd"].setValue(100.0)
    frame2 = tab.build_current_frame()
    assert frame2.data[1] == 0x00
    raw_spd = int.from_bytes(frame2.data[6:8], "little")
    assert raw_spd == 10000

    # 触发发送信号
    sent = []
    tab.send_once_requested.connect(sent.append)
    tab._btn_once.click()
    assert len(sent) == 1
    assert sent[0].can_id == 0x0A0
