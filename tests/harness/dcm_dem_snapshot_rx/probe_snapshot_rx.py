"""F4CMC-121/120 台架 A/B：DTC 快照 DID 顺序与捕获时机。

F4CMC-121：19 04 快照记录 01 的 DID 排列应为 0x15A0(1B) -> 0x0601(6B) -> 0x15A2(20B)；
           基线 Dem 配置为 0x0601 -> 0x15A2 -> 0x15A0（Dem_Cfg_EnvFreezeFrame.h TypeA）。
F4CMC-120：快照应为"故障第一次发生"的数据（Trigger ON_TEST_FAILED / Update NO）；
           基线为 ON_CONFIRMED / YES，清码重新确认后读到的仍是旧内容。

做法：清 DTC -> 注入 0x101 ENGINE_STATUS=1（CAN0 直接发帧）-> 等 DTC 重新确认 ->
读 19 04 记录 01；再清码 -> 注入 ENGINE_STATUS=3 -> 等确认 -> 再读一次。
判据：
  CHECK-121 记录前 27 字节（快照 TypeA 总长）应为 [15A0][0601][15A2]：
            record[0]==0x00(Event_Priority) 且 record[22:27]==b"V1.0 "，
            基线为 record[0]==0xFF 且 record[21:26]==b"V1.0 "。
  CHECK-120 第二次快照 Engine_Status 应为 3；基线预期仍为第一次的 1（内容不变）。

用法: python probe_snapshot_rx.py [--dtc 0x660487]
"""
import argparse
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "tools" / "DiagnosticTester"))

from can_driver import CxCanFdDriver, CanFrame  # noqa: E402
from isotp import IsoTpTransport  # noqa: E402
from uds import UdsClient  # noqa: E402

LOG_DIR = HERE / "logs"
ENGINE_STATUS_ID = 0x101
SW_VERSION = b"V1.0 "
RECORD_LEN = 27  # TypeA: 1 + 6 + 20
# 期望（需求 CMCRXJ6B-42）顺序下的字段偏移
OFF_15A0_PRIORITY = 0
OFF_0601 = 1
OFF_15A2 = 7
OFF_ENGINE_IN_15A2 = 14
# 19 04 响应中每个 DID 的定长（DID 2 字节头 + 定长数据，无长度字节）
DID_LEN = {0x15A0: 1, 0x0601: 6, 0x15A2: 20}
REQUIRED_ORDER = (0x15A0, 0x0601, 0x15A2)
BASELINE_ORDER = (0x0601, 0x15A2, 0x15A0)
PREFERRED_DTCS = (0x660487, 0x659249)


def log(msg):
    print(msg, flush=True)


def engine_frame(value):
    """0x101 ENGINE_STATUS 注入帧。bit6 起 5bit 大端：两种位序编码同时置位，
    保证无论 Com 按 MSB0 还是 LSB0 解析都得同一值。"""
    if value == 1:
        b0, b1 = 0x40, 0x20
    elif value == 3:
        b0, b1 = 0xC0, 0x60
    else:
        raise ValueError(value)
    return CanFrame(ENGINE_STATUS_ID, bytes([b0, b1, 0, 0, 0, 0, 0, 0]), is_fd=True)


class EnginePump:
    """后台持续注入 ENGINE_STATUS，保证故障触发/快照捕获/读取全程信号在线。"""
    def __init__(self, dev, value, period=0.02):
        self.dev = dev
        self.value = value
        self.period = period
        self._stop = threading.Event()
        self._th = None

    def __enter__(self):
        self._th = threading.Thread(target=self._run, daemon=True)
        self._th.start()
        return self

    def _run(self):
        fr = engine_frame(self.value)
        while not self._stop.is_set():
            self.dev.send(fr)
            time.sleep(self.period)

    def __exit__(self, *exc):
        self._stop.set()
        if self._th is not None:
            self._th.join(timeout=1.0)


def inject_engine(dev, value, duration_s):
    fr = engine_frame(value)
    t0 = time.time()
    n = 0
    while time.time() - t0 < duration_s:
        dev.send(fr)
        n += 1
        time.sleep(0.02)
    return n


def uds_req(uds, payload, timeout_ms=None):
    r = uds.request(payload, timeout_ms=timeout_ms)
    hexs = r.response.hex(" ").upper() if r.response else "(none)"
    log(f"  UDS {payload.hex().upper()} -> {hexs}"
        + (f" NRC(sid)={r.nrc:02X}" if r.nrc is not None else ""))
    return r


def read_confirmed_dtcs(uds):
    r = uds_req(uds, bytes([0x19, 0x02, 0xFF]))
    if not r.response or len(r.response) < 3 or r.response[1] != 0x02:
        return {}
    body = r.response[3:]
    out = {}
    for i in range(0, len(body) - 3, 4):
        dtc = int.from_bytes(body[i:i + 3], "big")
        out[dtc] = body[i + 3]
    return out


def wait_dtc(uds, dev, dtc, status_bit, engine_value, timeout_s=12.0):
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        inject_engine(dev, engine_value, 0.5)
        dtcs = read_confirmed_dtcs(uds)
        st = dtcs.get(dtc)
        if st is not None and (st & status_bit):
            return st
    return None


def read_snapshot(uds, dtc, record=0x01):
    r = uds_req(uds, bytes([0x19, 0x04]) + dtc.to_bytes(3, "big") + bytes([record]))
    if not r.response or r.response[1] != 0x04:
        return None
    return bytes(r.response)


def parse_snapshot(resp):
    """解析 19 04 响应：59 04 DTC(3) status(1) RecNum(1) NumDIDs(1) [DID(2)+Data]*.
    返回 [(did, data_bytes), ...]（保持响应中的 DID 顺序），失败返回 None。"""
    if not resp or len(resp) < 8 or resp[0] != 0x59 or resp[1] != 0x04:
        return None
    nids = resp[7]
    i = 8
    dids = []
    for _ in range(nids):
        if i + 2 > len(resp):
            return None
        did = int.from_bytes(resp[i:i + 2], "big")
        i += 2
        dlen = DID_LEN.get(did)
        if dlen is None or i + dlen > len(resp):
            return None
        dids.append((did, resp[i:i + dlen]))
        i += dlen
    return dids


def decode(dids):
    """按 DID 解出各字段；顺序判定看响应里 DID 的排列（与偏移无关）。"""
    v = {}
    if not dids:
        return v, None
    dd = dict(dids)
    # 按需求顺序重组 27 字节（用于字段偏移解码，与响应实际顺序无关）
    req = dd.get(0x15A0, b"") + dd.get(0x0601, b"") + dd.get(0x15A2, b"")
    order = tuple(d for d, _ in dids)
    if len(req) >= RECORD_LEN:
        v["priority"] = req[OFF_15A0_PRIORITY]
        v["odo_scale"] = req[OFF_0601]
        odo_upper = req[OFF_0601 + 1]
        odo_lower = int.from_bytes(req[OFF_0601 + 2:OFF_0601 + 4], "big")
        v["odo_k10"] = (odo_upper << 16) | odo_lower
        v["odo_count"] = int.from_bytes(req[OFF_0601 + 4:OFF_0601 + 6], "big")
        t = req[OFF_15A2:]
        v["tmon1"] = int.from_bytes(t[0:2], "big")
        v["tmon2"] = int.from_bytes(t[2:4], "big")
        v["outside"] = t[4]
        v["speed"] = int.from_bytes(t[5:7], "big")
        v["runtime"] = (t[7] << 16) | int.from_bytes(t[8:10], "big")
        v["battery"] = t[10]
        v["error_name"] = int.from_bytes(t[11:13], "big")
        v["system_state"] = t[13]
        v["engine"] = t[OFF_ENGINE_IN_15A2]
        v["sw_version"] = t[15:20]
    if order == REQUIRED_ORDER:
        v["order"] = "REQUIRED(15A0->0601->15A2)"
    elif order == BASELINE_ORDER:
        v["order"] = "BASELINE(0601->15A2->15A0)"
    else:
        v["order"] = "UNKNOWN(order=%s)" % ",".join("0x%04X" % d for d in order)
    return v, v["order"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dtc", default=None, help="目标 DTC，如 0x660487；缺省自动挑已确认 DTC")
    ap.add_argument("--channel", type=int, default=0)
    args = ap.parse_args()

    LOG_DIR.mkdir(exist_ok=True)
    dev = CxCanFdDriver(device="CX-USBCANFD", channel=args.channel,
                        baudrate=500000, data_baudrate=2000000, fd=True)
    transport = IsoTpTransport(dev, tx_id=0x712, rx_id=0x713, is_fd=True)
    transport.start()
    uds = UdsClient(transport, p2_ms=200, p2star_ms=5000)
    try:
        log("== 进入扩展会话 ==")
        uds_req(uds, bytes([0x10, 0x03]))

        dtcs = read_confirmed_dtcs(uds)
        log("已确认 DTC: " + ", ".join(
            f"0x{k:06X}(st={v:02X})" for k, v in sorted(dtcs.items())))

        if args.dtc:
            dtc = int(args.dtc, 0)
        else:
            dtc = next((d for d in PREFERRED_DTCS if dtcs.get(d, 0) & 0x08), None)
            if dtc is None:
                dtc = next((d for d, s in dtcs.items() if s & 0x08), None)
        if dtc is None:
            log("!! 无已确认 DTC，无法读取快照")
            return 1
        log(f"目标 DTC = 0x{dtc:06X}")

        # ---- 第一轮：ENGINE_STATUS=1 全程在线 -> 清码 -> 等确认 -> 读快照 ----
        log("== 第一轮：清码 + ENGINE_STATUS=1 ==")
        with EnginePump(dev, 1):
            uds_req(uds, bytes([0x14, 0xFF, 0xFF, 0xFF]))
            st = wait_dtc(uds, dev, dtc, 0x08, 1)
            log(f"  DTC 重新确认: {('st=0x%02X' % st) if st is not None else 'TIMEOUT'}")
            time.sleep(2.0)  # 信号稳定后让快照捕获
            snap1 = read_snapshot(uds, dtc)
        if snap1 is None:
            log("!! 第一轮快照读取失败")
            return 1
        dids1 = parse_snapshot(snap1)
        v1, order1 = decode(dids1)
        log(f"  DID: {[(('0x%04X' % d), dat.hex()) for d, dat in (dids1 or [])]}")
        log(f"  顺序: {order1}")
        log(f"  解码: {v1}")

        # ---- 第二轮：ENGINE_STATUS=3 全程在线 -> 清码 -> 等确认 -> 读快照 ----
        log("== 第二轮：清码 + ENGINE_STATUS=3 ==")
        with EnginePump(dev, 3):
            uds_req(uds, bytes([0x14, 0xFF, 0xFF, 0xFF]))
            st = wait_dtc(uds, dev, dtc, 0x08, 3)
            log(f"  DTC 重新确认: {('st=0x%02X' % st) if st is not None else 'TIMEOUT'}")
            time.sleep(2.0)  # 信号稳定后让快照捕获
            snap2 = read_snapshot(uds, dtc)
        if snap2 is None:
            log("!! 第二轮快照读取失败")
            return 1
        dids2 = parse_snapshot(snap2)
        v2, order2 = decode(dids2)
        log(f"  DID: {[(('0x%04X' % d), dat.hex()) for d, dat in (dids2 or [])]}")
        log(f"  顺序: {order2}")
        log(f"  解码: {v2}")

        # ---- 判定 ----
        log("== 判定 ==")
        ok121 = order1 == order2 == "REQUIRED(15A0->0601->15A2)"
        eng1 = v1.get("engine", v1.get("engine_actual"))
        eng2 = v2.get("engine", v2.get("engine_actual"))
        ok120 = eng2 == 3 and eng1 == 1
        log(f"  CHECK-121 快照 DID 顺序: {'PASS' if ok121 else 'FAIL'} "
            f"(1:{order1} 2:{order2})")
        log(f"  CHECK-120 快照随新首故障更新: {'PASS' if ok120 else 'FAIL'} "
            f"(engine 1->{eng1}, 3->{eng2})")
        return 0 if (ok121 and ok120) else 2
    finally:
        transport.stop()
        dev.close()


if __name__ == "__main__":
    sys.exit(main())
