"""诊断测试工具 CLI。

用法：
  python DiagnosticTester.py run <testcase.yaml> --config <config.yaml>   跑测试用例
  python DiagnosticTester.py chat --config <config.yaml>                  交互模式
  python DiagnosticTester.py probe --config <config.yaml> 22F195          单发一条请求
  python DiagnosticTester.py unlock --config <config.yaml> app             0x27 安全解锁
  python DiagnosticTester.py dem --config <config.yaml>                    故障检测报告（DTC/event/fimfid）
  python DiagnosticTester.py dem-map --config <config.yaml>                手动粘贴响应离线解析 DEM map
  python DiagnosticTester.py sim --config <config.yaml> [--scenario 1]    台架环境模拟（周期发送 CAN 报文）
  python DiagnosticTester.py report plan --questionnaire <q.xlsx> --dir <dir>   阶段1：生成测试项目清单
  python DiagnosticTester.py report gen --dir <dir> [--config <config.yaml>]    阶段2：生成测试用例
  python DiagnosticTester.py report run --dir <dir> --config <config.yaml>      阶段3：跑用例并出三格式报告
  python DiagnosticTester.py report render --dir <dir>                          离线重渲染三格式报告
"""
from __future__ import annotations

import argparse
import sys
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from dem import load_maps, run_dem, run_dem_manual
from flow import ConfigError, load_config, load_testcase, parse_hex_bytes, run_flow
from isotp import IsoTpError, IsoTpTransport
from recorder import Recorder
from report import (
    generate_testcases,
    plan_dem_report,
    plan_from_questionnaire,
    render_reports,
    run_dem_env_sim,
    run_dem_report,
    run_report,
)
from security import UnlockError, perform_unlock
from uds import UdsClient

TOOLS_DIR = Path(__file__).resolve().parent
LOGS_DIR = TOOLS_DIR / "logs"


def make_driver(cfg):
    can_cfg = cfg["can"]
    device = can_cfg["device"]
    if device == "mock":
        tests_dir = str(TOOLS_DIR / "tests")
        if tests_dir not in sys.path:
            sys.path.insert(0, tests_dir)
        from mock_driver import MockCanDriver
        return MockCanDriver()
    from can_driver import CxCanFdDriver, ZlgCanDriver
    common = dict(channel=can_cfg["channel"], baudrate=can_cfg["baudrate"],
                  data_baudrate=can_cfg.get("data_baudrate", 2000000),
                  fd=can_cfg["fd"])
    if device in ZlgCanDriver._DEV_TYPE_CONSTS:
        return ZlgCanDriver(device=device, **common)
    if device in CxCanFdDriver._DEV_TYPE_CONSTS:
        return CxCanFdDriver(device=device, **common)
    raise RuntimeError(
        f"不支持的设备 {device}，可选：mock、"
        f"{'、'.join((*ZlgCanDriver._DEV_TYPE_CONSTS, *CxCanFdDriver._DEV_TYPE_CONSTS))}")


def new_run_dir(base: Path, prefix: str | None = None) -> Path:
    """按时间戳建运行目录；同秒重复运行追加 _1/_2… 后缀，避免互相覆盖。

    prefix 为 None：子目录直接用时间戳（run 命令，base 由调用方给到 logs/<用例名>/）；
    给定 prefix：扁平命名 <prefix>_<时间戳>（probe/chat/unlock/dem，建在 logs/ 下）。
    """
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    for i in range(100):
        name = ts if i == 0 else f"{ts}_{i}"
        d = base / (f"{prefix}_{name}" if prefix else name)
        try:
            d.mkdir(parents=True, exist_ok=False)
            return d
        except FileExistsError:
            continue
    raise RuntimeError(f"运行目录碰撞超过 100 个候选：{base}")


def config_project(config_path) -> str:
    """日志前缀用的项目名：configs/<项目>/x.yaml 取子目录名，
    configs 根下的配置（example 等）取配置文件名。"""
    p = Path(config_path)
    parent = p.parent.name
    if parent in ("", ".", "configs"):
        return p.stem
    return parent


def cmd_run(args):
    cfg = load_config(args.config)
    tc = load_testcase(args.testcase, cfg)
    driver = make_driver(cfg)
    # 运行产物按用例名分层，logs/ 建在用例 yaml 所在目录的上一级（与 testcases/ 平级）：
    # <harness>/testcases/<用例>.yaml → <harness>/logs/<用例名>/<时间戳>/
    yaml_path = Path(args.testcase).resolve()
    run_dir = new_run_dir(yaml_path.parent.parent / "logs" / yaml_path.stem)
    print(f"运行目录：{run_dir}")
    try:
        counters = run_flow(cfg, tc, driver, run_dir)
    finally:
        driver.close()
    print(f"PASS {counters['pass']} / FAIL {counters['fail']} "
          f"/ TIMEOUT {counters['timeout']} / 共 {counters['total']}/{len(tc['steps'])}")
    return 0 if counters["fail"] == 0 and counters["timeout"] == 0 else 1


def build_transport(cfg, driver, rec, frame_hook=None):
    diag = cfg["diagnostic"]

    def tap(f, rx):
        rec.frame(f, rx)
        if frame_hook is not None:
            frame_hook(f, rx)

    t = IsoTpTransport(driver, tx_id=diag["request_id"], rx_id=diag["response_id"],
                       is_fd=cfg["can"]["fd"], tap=tap, log=rec.event)
    t.start()
    return t


@contextmanager
def open_session(cfg, project: str, prefix: str):
    """probe/chat/unlock/dem 共用的会话资源：driver → 记录器 → 传输 → UDS 客户端，退出时逆序收尾。

    日志目录 = logs/<项目名>_<命令名>_<时间戳>（扁平）。run 的日志在
    logs/<用例名>/<时间戳>/（cmd_run 自建运行目录，不走此入口）。
    """
    driver = make_driver(cfg)
    rec = Recorder(new_run_dir(LOGS_DIR, prefix=f"{project}_{prefix}"))
    transport = None
    try:
        transport = build_transport(cfg, driver, rec)
        uds = UdsClient(transport, p2_ms=cfg["timing"]["p2_ms"],
                        p2star_ms=cfg["timing"]["p2star_ms"], log=rec.event)
        yield driver, rec, transport, uds
    finally:
        if transport is not None:
            transport.stop()
        rec.close()
        driver.close()


def cmd_probe(args):
    cfg = load_config(args.config)
    request = parse_hex_bytes(args.request, "request")
    with open_session(cfg, config_project(args.config), "probe") as (_driver, _rec, _transport, uds):
        r = uds.request(request)
        print(f"响应：{r.response.hex().upper() if r.response else '超时无响应'}"
              + (f"（NRC 0x{r.nrc:02X}）" if r.nrc is not None else ""))
        if r.timeout:
            return 1  # ECU 无响应（P2 超时）
        if r.nrc is not None:
            return 2  # 收到负响应
        return 0


def cmd_unlock(args):
    cfg = load_config(args.config)
    levels = cfg["security_levels"]
    if args.level not in levels:
        print(f"未知安全等级 {args.level!r}，可选 {sorted(levels)}", file=sys.stderr)
        return 2
    with open_session(cfg, config_project(args.config), "unlock") as (_driver, rec, _transport, uds):
        log = rec.event
        level = levels[args.level]
        log(f"安全解锁（{args.level} 级）")
        try:
            seed, key, result = perform_unlock(uds, level, log=log)
        except UnlockError as e:
            log(f"安全解锁[{args.level}] 失败：{e}")
            print(f"解锁失败：{e}")
            return 1 if e.timeout else 2
        print(f"种子：{seed.hex().upper()}")
        print(f"密钥：{key.hex().upper()}")
        print(f"响应：{result.response.hex().upper() if result.response else '超时无响应'}"
              + (f"（NRC 0x{result.nrc:02X}）" if result.nrc is not None else ""))
        if result.timeout:
            return 1  # ECU 无响应（P2 超时）
        if result.nrc is not None:
            return 2  # 收到负响应
        return 0


def cmd_dem(args):
    cfg = load_config(args.config)
    maps = load_maps(Path(args.config).parent)
    unlock = None
    if args.unlock:
        levels = cfg["security_levels"]
        if args.unlock not in levels:
            print(f"未知安全等级 {args.unlock!r}，可选 {sorted(levels)}", file=sys.stderr)
            return 2
        unlock = levels[args.unlock]
    with open_session(cfg, config_project(args.config), "dem") as (_driver, rec, _transport, uds):
        def emit(msg):
            print(msg)
            if msg:
                rec.event(msg)
            else:
                rec.blank()  # 节间空行：落盘不带时间戳前缀
        return run_dem(uds, maps, emit, unlock=unlock)


def cmd_dem_map(args):
    # 离线手动解析：不触硬件，--config 只用于定位并校验 map 目录
    load_config(args.config)
    maps = load_maps(Path(args.config).parent)
    return run_dem_manual(maps, print)


def cmd_report_plan(args):
    yaml_p, md_p, plan = plan_from_questionnaire(
        args.questionnaire, args.dir, project=args.project
    )
    s = plan["meta"]["summary"]
    print(f"阶段 1 完成（{plan['meta']['project']}）：共 {s['total']} 项"
          f"（启用 {s['enabled']} / 跳过 {s['disabled']}）")
    print(f"  YAML 清单：{yaml_p}")
    print(f"  审阅文档 ：{md_p}")
    return 0


def cmd_report_gen(args):
    tc_p, suite = generate_testcases(args.dir, config_path=args.config)
    m = suite["meta"]
    print(f"阶段 2 完成（{m.get('project', '')}）：共 {m['case_count']} 项"
          f"（启用 {m['enabled_cases']} 项，{m['total_steps']} 个步骤）")
    print(f"  测试用例：{tc_p}")
    return 0


def cmd_report_run(args):
    cfg = load_config(args.config)
    driver = make_driver(cfg)
    mods = [m.strip() for m in args.modules.split(",") if m.strip()] if args.modules else None
    try:
        res_p, data = run_report(
            args.dir, cfg, driver, config_path=args.config,
            modules=mods, sw_version=args.sw_version,
        )
    finally:
        driver.close()
    s = data["summary"]
    out = res_p.parent
    print(f"阶段 3 完成（{data['meta'].get('project', '')}）："
          f"PASS {s['pass']} / FAIL {s['fail']} / TIMEOUT {s['timeout']} / SKIP {s['skip']} "
          f"（通过率 {s['pass_rate']}%）")
    print(f"  运行目录 ：{out}")
    print(f"  HTML 报告：{out / 'report.html'}")
    print(f"  Excel报告：{out / 'report.xlsx'}")
    print(f"  MD   报告：{out / 'report.md'}")
    return 0 if s["fail"] == 0 and s["timeout"] == 0 else 1


def cmd_report_render(args):
    html_p, xlsx_p, md_p = render_reports(args.dir)
    print("报告已重新渲染：")
    print(f"  HTML 报告：{html_p}")
    print(f"  Excel报告：{xlsx_p}")
    print(f"  MD   报告：{md_p}")
    return 0


def cmd_report_dem_plan(args):
    yaml_p, md_p, plan = plan_dem_report(
        args.dem_cfg_dir, args.config, args.dir, project=args.project
    )
    s = plan["meta"]["summary"]
    print(f"DEM 阶段 1 完成（{plan['meta']['project']}）：共 {s['total']} 项")
    print(f"  YAML 清单：{yaml_p}")
    print(f"  审阅文档 ：{md_p}")
    return 0


def cmd_report_dem_run(args):
    cfg = load_config(args.config)
    only_mods = {m.strip() for m in args.modules.split(",") if m.strip()} if args.modules else None
    driver = make_driver(cfg)
    try:
        res_p, data = run_dem_report(
            args.dir, cfg, driver, sw_version=args.sw_version, only_modules=only_mods
        )
    finally:
        driver.close()
    s = data["summary"]
    out = res_p.parent
    print(f"DEM 阶段 3 完成（{data['meta'].get('project', '')}）："
          f"PASS {s['pass']} / FAIL {s['fail']} / TIMEOUT {s['timeout']} / SKIP {s['skip']} "
          f"（通过率 {s['pass_rate']}%）")
    print(f"  运行目录 ：{out}")
    print(f"  HTML 报告：{out / 'report.html'}")
    print(f"  Excel报告：{out / 'report.xlsx'}")
    print(f"  MD   报告：{out / 'report.md'}")
    return 0 if s["fail"] == 0 and s["timeout"] == 0 else 1


def cmd_sim(args):
    cfg = load_config(args.config)
    driver = make_driver(cfg)
    rec = Recorder(new_run_dir(LOGS_DIR, prefix=f"{config_project(args.config)}_sim"))
    try:
        summary = run_dem_env_sim(
            cfg, driver,
            scenario_selector=args.scenario,
            overrides=args.set,
            duration_s=args.duration,
            log=rec.event,
            on_send=lambda f: rec.frame(f, is_rx=False),
        )
    finally:
        rec.close()
        driver.close()
    stats = "，".join(f"{n}={c}" for n, c in summary["frames"].items())
    print(f"台架环境模拟结束（{summary['elapsed_s']:.1f}s）：{stats}")
    print(f"日志目录：{rec.run_dir}")
    return 0


def cmd_chat(args):
    cfg = load_config(args.config)
    levels = cfg["security_levels"]
    with open_session(cfg, config_project(args.config), "chat") as (_driver, rec, _transport, uds):
        print(f"交互模式（日志：{rec.run_dir}）。输入十六进制请求如 22F195，"
              f"unlock <{'/'.join(sorted(levels))}> 解锁，:q 退出")
        while True:
            try:
                line = input("diag> ").strip()
            except EOFError:
                break
            if not line:
                continue
            if line.lower() in (":q", ":quit", "exit"):
                break
            parts = line.split()
            if parts[0].lower() == "unlock":
                level = parts[1] if len(parts) > 1 else ""
                if level not in levels:
                    print(f"未知等级 {level!r}，可选 {sorted(levels)}")
                    continue
                rec.event(f"手动解锁（{level} 级）")
                try:
                    seed, key, result = perform_unlock(uds, levels[level],
                                                       log=rec.event)
                except UnlockError as e:
                    print(f"解锁失败：{e}")
                    continue
                except (TimeoutError, IsoTpError, RuntimeError, ValueError) as e:
                    print(f"请求失败：{e}")
                    continue
                if result.timeout:
                    print("超时无响应")
                else:
                    print(f"种子 {seed.hex().upper()} 密钥 {key.hex().upper()}")
                    print(f"{result.response.hex().upper()}"
                          + (f"（NRC 0x{result.nrc:02X}）" if result.nrc is not None else "")
                          + f"  {result.elapsed_ms:.0f}ms")
                continue
            try:
                request = parse_hex_bytes(line, "request")
            except ConfigError as e:
                print(f"输入错误：{e}")
                continue
            rec.event(f"手动请求 {request.hex().upper()}")
            try:
                r = uds.request(request)
            except (TimeoutError, IsoTpError, RuntimeError, ValueError) as e:
                # 单条请求失败（如等流控帧超时）不结束会话，可继续输入
                print(f"请求失败：{e}")
                continue
            if r.timeout:
                print("超时无响应")
            else:
                print(f"{r.response.hex().upper()}"
                      + (f"（NRC 0x{r.nrc:02X}）" if r.nrc is not None else "")
                      + f"  {r.elapsed_ms:.0f}ms")
        return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description="UDS 诊断测试工具")
    sub = parser.add_subparsers(dest="command", required=True)

    p_run = sub.add_parser("run", help="跑测试用例")
    p_run.add_argument("testcase")
    p_run.add_argument("--config", required=True, help="项目配置 yaml")
    p_run.set_defaults(func=cmd_run)

    p_chat = sub.add_parser("chat", help="交互模式")
    p_chat.add_argument("--config", required=True)
    p_chat.set_defaults(func=cmd_chat)

    p_probe = sub.add_parser("probe", help="单发一条请求")
    p_probe.add_argument("--config", required=True)
    p_probe.add_argument("request", help="十六进制请求，如 22F195")
    p_probe.set_defaults(func=cmd_probe)

    p_unlock = sub.add_parser("unlock", help="0x27 安全解锁")
    p_unlock.add_argument("--config", required=True)
    p_unlock.add_argument("level", help="安全等级（来自配置 security 节，"
                                        "develop 内置）")
    p_unlock.set_defaults(func=cmd_unlock)

    p_dem = sub.add_parser("dem", help="拉取 DTC/event/fimfid/enable_condition 故障报告")
    p_dem.add_argument("--config", required=True)
    p_dem.add_argument("--unlock", default=None,
                       help="可选安全解锁等级（如 develop），用于读取需解锁的 DID")
    p_dem.set_defaults(func=cmd_dem)

    p_demmap = sub.add_parser("dem-map", help="手动粘贴响应离线解析 DEM map（不连 ECU）")
    p_demmap.add_argument("--config", required=True)
    p_demmap.set_defaults(func=cmd_dem_map)

    p_sim = sub.add_parser(
        "sim", help="台架环境模拟：按 dem.snapshot_inject 配置周期发送 CAN 报文"
                    "（扮演缺失/失效的节点，如 0x311/0x328）")
    p_sim.add_argument("--config", required=True, help="项目配置 yaml")
    p_sim.add_argument("--scenario", default=None,
                       help="场景序号（1 起）或名称关键字，默认第 1 个场景")
    p_sim.add_argument("--set", action="append", default=None, metavar="KEY=VALUE",
                       help="覆盖场景参数（可多次，如 --set speed_kmh=100 --set amb_temp_c=25.5）")
    p_sim.add_argument("--duration", type=float, default=None, metavar="SEC",
                       help="运行秒数；缺省持续发送直到 Ctrl+C")
    p_sim.set_defaults(func=cmd_sim)

    p_rep = sub.add_parser("report", help="诊断测试报告三阶段工作流（plan / gen / run / render）")
    rep_sub = p_rep.add_subparsers(dest="report_cmd", required=True)

    p_rp = rep_sub.add_parser("plan", help="阶段1：从诊断问卷生成待测项目清单（01_test_items.yaml/.md）")
    p_rp.add_argument("--questionnaire", required=True, help="诊断问卷 Excel 路径")
    p_rp.add_argument("--dir", required=True, help="输出目录（三阶段所有产物同目录存放）")
    p_rp.add_argument("--project", default=None, help="项目名（可选，默认从问卷文件名推断）")
    p_rp.set_defaults(func=cmd_report_plan)

    p_rg = rep_sub.add_parser("gen", help="阶段2：根据 01_test_items.yaml 生成 02_testcases.yaml")
    p_rg.add_argument("--dir", required=True, help="报告工作目录（含 01_test_items.yaml）")
    p_rg.add_argument("--config", default=None, help="项目配置 yaml（可选，记录进元信息）")
    p_rg.set_defaults(func=cmd_report_gen)

    p_rr = rep_sub.add_parser("run", help="阶段3：执行 02_testcases.yaml 并输出 HTML/Excel/MD 报告")
    p_rr.add_argument("--dir", required=True, help="报告工作目录（含 02_testcases.yaml）")
    p_rr.add_argument("--config", required=True, help="项目配置 yaml")
    p_rr.add_argument("--modules", default=None, help="仅执行指定模块，逗号分隔（如 0x10,0x22）")
    p_rr.add_argument("--sw-version", default=None, help="可选：手动补充软件版本号/分支/构建号，与 ECU 版本 DID 一并写入报告头")
    p_rr.set_defaults(func=cmd_report_run)

    p_rnd = rep_sub.add_parser("render", help="离线重新渲染 HTML/Excel/MD 报告（读取 03_results.json）")
    p_rnd.add_argument("--dir", required=True, help="报告工作目录（含 03_results.json）")
    p_rnd.set_defaults(func=cmd_report_render)

    p_dp = rep_sub.add_parser("dem-plan", help="DEM 阶段1：解析 Dem_Cfg 头文件与 dtc_map 生成 01_dem_items.yaml/.md")
    p_dp.add_argument("--dem-cfg-dir", required=True, help="BswRta/src/bsw/Dem 目录路径")
    p_dp.add_argument("--config", required=True, help="项目配置 yaml（同目录需含 dtc_map.yaml）")
    p_dp.add_argument("--dir", required=True, help="DEM 报告输出目录")
    p_dp.add_argument("--project", default="J02", help="项目名")
    p_dp.set_defaults(func=cmd_report_dem_plan)

    p_dr = rep_sub.add_parser("dem-run", help="DEM 阶段3：通过 Dem Debug Mode 执行 01_dem_items.yaml 并出三格式报告")
    p_dr.add_argument("--dir", required=True, help="DEM 报告目录（含 01_dem_items.yaml）")
    p_dr.add_argument("--config", required=True, help="项目配置 yaml")
    p_dr.add_argument("--modules", default=None, help="仅执行指定 DEM 模块，逗号分隔（如 dem_snapshot,dem_fim）")
    p_dr.add_argument("--sw-version", default=None, help="可选：手动补充软件版本号")
    p_dr.set_defaults(func=cmd_report_dem_run)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (ConfigError, FileNotFoundError) as e:
        print(f"配置错误：{e}", file=sys.stderr)
        return 2
    except (TimeoutError, RuntimeError, IsoTpError) as e:
        # 运行期异常（驱动/传输失败等），与步骤 FAIL 的退出码 1 区分
        print(f"错误：{e}", file=sys.stderr)
        return 3
    except KeyboardInterrupt:
        print("\n已中断。已完成的记录见 logs/ 下对应运行目录的 run.log")
        return 130


if __name__ == "__main__":
    sys.exit(main())
