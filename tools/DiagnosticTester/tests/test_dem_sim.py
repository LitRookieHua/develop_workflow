"""report/dem_sim：台架环境模拟（周期发送 dem.snapshot_inject 报文）。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mock_driver import MockCanDriver
from report.dem_sim import _coerce, pick_scenario, run_dem_env_sim


def _cfg() -> dict:
    return {
        "can": {"device": "mock", "channel": 0, "fd": True,
                "baudrate": 500000, "data_baudrate": 2000000},
        "diagnostic": {"request_id": 0x712, "response_id": 0x713},
        "timing": {"p2_ms": 200, "p2star_ms": 5000, "step_delay_ms": 100},
        "dem": {
            "snapshot_inject": {
                "messages": [
                    {
                        "name": "METER_OUT_04", "can_id": "0x311", "period_ms": 40,
                        "length": 8, "is_fd": True,
                        "signals": [
                            {"name": "AMB_TEMP_MET", "role": "amb_temp", "start_bit": 47,
                             "length": 8, "byte_order": "motorola", "factor": 0.5,
                             "offset": -40, "min": -40, "max": 85},
                        ],
                    },
                    {
                        "name": "BS_328h", "can_id": 0x328, "period_ms": 20,
                        "length": 8, "is_fd": True,
                        "e2e": {"type": "crc8_h1d", "data_id": 0x000, "init": 0x00,
                                "crc_index": 7, "data_offset": 4, "data_length": 4,
                                "counter_offset": 4, "counter_mask": 0xF0,
                                "counter_shift": 4, "counter_start": 1},
                        "signals": [
                            {"name": "VEH_SPEED_S_PR", "role": "speed", "start_bit": 47,
                             "length": 16, "byte_order": "motorola", "factor": 0.0078125,
                             "min": 0, "max": 511.98},
                        ],
                    },
                ],
                "scenarios": [
                    {"name": "场景A：常温常速", "amb_temp_c": 25.5, "speed_kmh": 100.0},
                    {"name": "场景B：低温极速", "amb_temp_c": -12.5, "speed_kmh": 511.98},
                ],
            }
        },
    }


def test_coerce():
    assert _coerce(" 42 ") == 42
    assert _coerce("25.5") == 25.5
    assert _coerce("10:20:30") == "10:20:30"


def test_pick_scenario():
    scenarios = _cfg()["dem"]["snapshot_inject"]["scenarios"]
    assert pick_scenario(scenarios)["name"].startswith("场景A")
    assert pick_scenario(scenarios, None)["amb_temp_c"] == 25.5
    assert pick_scenario(scenarios, "2")["amb_temp_c"] == -12.5
    assert pick_scenario(scenarios, "低温")["speed_kmh"] == 511.98
    with pytest.raises(ValueError):
        pick_scenario(scenarios, "3")
    with pytest.raises(ValueError):
        pick_scenario(scenarios, "不存在的场景")
    assert pick_scenario([], "1") == {}


def test_env_sim_periodic_frames_and_e2e_counter():
    drv = MockCanDriver()
    summary = run_dem_env_sim(_cfg(), drv, duration_s=0.25, status_s=999.0)
    # 20ms / 40ms 周期 × 0.25s：帧数按周期比例，0x328 约为 0x311 两倍
    n328 = summary["frames"]["BS_328h"]
    n311 = summary["frames"]["METER_OUT_04"]
    assert n328 >= 8 and n311 >= 4
    assert n328 > n311

    frames_328 = [f for f in drv.sent if f.can_id == 0x328]
    frames_311 = [f for f in drv.sent if f.can_id == 0x311]
    # 车速 100 km/h -> raw 12800 = 0x3200（motorola 47|16 -> byte5=0x32, byte6=0x00）
    assert all(f.data[5] == 0x32 and f.data[6] == 0x00 for f in frames_328)
    # 车外温度 25.5 degC -> raw (25.5+40)/0.5 = 131 = 0x83（byte5）
    assert all(f.data[5] == 0x83 for f in frames_311)
    # E2E：滚动计数 byte4 高 4 位逐帧 +1（1,2,3,…），CRC 字节随计数变化
    counters = [f.data[4] >> 4 for f in frames_328]
    assert counters == [(1 + i) & 0x0F for i in range(len(counters))]
    crcs = {f.data[7] for f in frames_328}
    assert len(crcs) > 1
    # 非 E2E 报文帧间完全一致
    assert len({f.data for f in frames_311}) == 1


def test_env_sim_scenario_and_overrides():
    drv = MockCanDriver()
    run_dem_env_sim(_cfg(), drv, scenario_selector="低温",
                    overrides=["speed_kmh=200"], duration_s=0.1, status_s=999.0)
    frames_328 = [f for f in drv.sent if f.can_id == 0x328]
    frames_311 = [f for f in drv.sent if f.can_id == 0x311]
    # 场景B 温度 -12.5 degC，覆盖车速 200 km/h -> raw 25600 = 0x6400
    assert all(f.data[5] == 0x37 for f in frames_311)
    assert all(f.data[5] == 0x64 and f.data[6] == 0x00 for f in frames_328)
    # 非法 --set 格式
    with pytest.raises(ValueError):
        run_dem_env_sim(_cfg(), MockCanDriver(), overrides=["speed_kmh"], duration_s=0.05)


def test_env_sim_requires_inject_config():
    with pytest.raises(ValueError):
        run_dem_env_sim({"dem": {}}, MockCanDriver(), duration_s=0.05)


def test_cli_sim_end_to_end_mock(tmp_path: Path, capsys, monkeypatch):
    import yaml
    import DiagnosticTester as dt

    monkeypatch.chdir(tmp_path)
    cfg_path = tmp_path / "cfg.yaml"
    cfg_path.write_text(yaml.safe_dump(_cfg()), encoding="utf-8")
    rc = dt.main(["sim", "--config", str(cfg_path), "--duration", "0.15"])
    assert rc == 0
    out = capsys.readouterr().out
    assert "台架环境模拟结束" in out and "BS_328h" in out
