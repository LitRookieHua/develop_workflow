"""诊断测试报告三阶段引擎（plan → gen → run/render）。

同一目录下落盘全部产物：
  01_test_items.yaml / 01_test_items.md   阶段 1：测试项目清单
  02_testcases.yaml                       阶段 2：可执行测试用例
  run.log / result.csv / trace.blf        阶段 3：原始总线与 UDS 日志
  03_results.json                         阶段 3：结构化执行结果（支持离线重渲染）
  report.html / report.xlsx / report.md   阶段 3：三格式诊断测试报告
"""
from .questionnaire import QuestionnaireData, load_questionnaire
from .planner import plan_from_questionnaire
from .generator import generate_testcases
from .runner import run_report
from .renderer import render_reports
from .dem_planner import plan_dem_report
from .dem_runner import run_dem_report
from .dem_sim import run_dem_env_sim

__all__ = [
    "QuestionnaireData",
    "load_questionnaire",
    "plan_from_questionnaire",
    "generate_testcases",
    "run_report",
    "render_reports",
    "plan_dem_report",
    "run_dem_report",
    "run_dem_env_sim",
]
