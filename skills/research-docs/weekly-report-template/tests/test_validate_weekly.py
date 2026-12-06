from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).parent / "fixtures"
SPEC = importlib.util.spec_from_file_location("validate_weekly", ROOT / "scripts" / "validate_weekly.py")
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader
SPEC.loader.exec_module(MODULE)


class PersonalWeeklyValidatorTest(unittest.TestCase):
    report = FIXTURES / "2026-07-07-to-2026-07-13-personal-weekly-summary.md"

    def test_personal_report_is_cli_default(self) -> None:
        with tempfile.TemporaryDirectory(prefix="report-validator-") as outside_dir:
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "validate_weekly.py"), str(self.report)],
                cwd=Path(outside_dir),
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_personal_report_enforces_requested_structure(self) -> None:
        original = self.report.read_text(encoding="utf-8")
        cases = {
            "extra_metric": (
                "待推进 |",
                "待推进 |\n   | 预览容器 | — | — | — |",
                "指标表",
            ),
            "empty_current_value": ("历史抽检 5.00%（10 / 200，示例）", "", "指标表"),
            "invalid_progress_heading": ("**【其他】**", "其他事项", "周进展"),
            "missing_third_tuesday": ("07/21 当周", "备注", "计划表"),
            "wrong_tuesday_date": ("07/14 当周", "07/15 当周", "按每周二递增"),
            "missing_plan_cell": ("回收样本并核对复验结果。", "", "计划表"),
            "filename_period_mismatch": ("至 2026-07-13", "至 2026-07-14", "文件名日期"),
            "rejects_local_path": ("参与相关需求评审。", "见 /Users/zhici/tmp/doc.md", "本地文件路径"),
            "rejects_aone_url": (
                "参与相关需求评审。",
                "修复 https://project.aone.alibaba-inc.com/coco/projects/1/workitems/2",
                "Aone Bug",
            ),
            "rejects_commit_hash": ("参与相关需求评审。", "合入 `a1b2c3d` 提交", "commit hash"),
        }
        with tempfile.TemporaryDirectory(prefix="personal-weekly-") as directory:
            report = Path(directory) / self.report.name
            for name, (before, after, expected) in cases.items():
                with self.subTest(name=name):
                    report.write_text(original.replace(before, after), encoding="utf-8")
                    errors = MODULE.validate(report)
                    self.assertTrue(any(expected in error for error in errors), errors)

    def test_general_report_requires_explicit_format(self) -> None:
        report = FIXTURES / "2026-07-06-to-2026-07-12-weekly-summary.md"
        self.assertTrue(MODULE.validate(report))
        self.assertEqual(MODULE.validate(report, report_format="general"), [])


class WeeklyValidatorTest(unittest.TestCase):
    def test_preview_performance_requires_both_groups_and_all_percentiles(self) -> None:
        text = (FIXTURES / "2026-07-06-to-2026-07-12-weekly-summary.md").read_text(encoding="utf-8")
        header = (
            "| 模块 | 目标值 | 当前达成（上期 → 本期） | 环比变化 | 分析 |\n"
            "| --- | --- | --- | --- | --- |\n"
            "| 产物链路 - 流量 | — | 100 → 110 UV | +10% | 规模变化 |\n"
        )
        general = "| 预览性能（一般文件） | 内部预算 | P50 190 → 180ms；P90 900 → 850ms；P98 2.5 → 2.4s；P99 4 → 3.9s | -10ms / -50ms / -0.1s / -0.1s | 同组日均分位 |\n"
        heavy = "| 预览性能（Office / 网页） | 内部预算 | P50 1.1 → 1s；P90 3.1 → 3s；P98 7.5 → 7s；P99 11 → 10s | -0.1s / -0.1s / -0.5s / -1s | 合并组直接查询 |\n"
        cases = {
            "split": (general + heavy, True),
            "case_and_space": (general + heavy.replace("Office / 网页", "office/网页"), True),
            "pooled_only": (general.replace("（一般文件）", ""), False),
            "missing_heavy": (general, False),
            "missing_general": (heavy, False),
            "duplicate_group": (general + general + heavy, False),
            "missing_p98": (general.replace("P98 2.5 → 2.4s；", "") + heavy, False),
            "missing_analysis": (general + heavy.replace("合并组直接查询", ""), False),
            "explicit_gap": (general + heavy.replace("P50 1.1 → 1s；P90 3.1 → 3s；P98 7.5 → 7s；P99 11 → 10s", "数据暂缺，等待同组基线"), True),
            "separate_table": (general + "\n说明\n\n" + header + heavy, False),
        }
        with tempfile.TemporaryDirectory(prefix="report-performance-") as directory:
            report = Path(directory) / "2026-07-06-to-2026-07-12-weekly-summary.md"
            for name, (rows, valid) in cases.items():
                with self.subTest(name=name):
                    report.write_text(text.replace("3. 周进展：", header + rows + "\n3. 周进展："), encoding="utf-8")
                    errors = MODULE.validate(report, report_format="general")
                    if valid:
                        self.assertEqual(errors, [])
                    else:
                        self.assertTrue(any("预览性能主表" in error for error in errors), errors)

    def test_combined_metrics_stay_in_main_table_with_comparison_and_analysis(self) -> None:
        text = (FIXTURES / "2026-07-06-to-2026-07-12-weekly-summary.md").read_text(encoding="utf-8")
        text = text.replace("- 范围：产物预览与反馈体验", "- 范围：产物链路与商业会员")
        table = (
            "| 模块 | 目标值 | 当前达成（上期 → 本期） | 环比变化 | 分析 |\n"
            "| --- | --- | --- | --- | --- |\n"
            "| 产物链路 - 流量 | — | 示例上期 → 本期 | +1% | 示例分析 |\n"
            "| 商业会员 - 流量 | — | 示例上期 → 本期 | +1% | 示例分析 |\n"
            "| 商业会员 - 转换率 | — | 示例上期 → 本期 | +0.1pt | 阶段 UV 比值 |"
        )
        cases = {
            "complete": (table, True),
            "prose_only": (table.split("| 商业会员 - 流量")[0] + "\n\n  b. 商业会员流量与转换率见说明。", False),
            "separate_table": (table.replace("| 商业会员 - 流量", "\n\n" + "\n".join(table.splitlines()[:2]) + "\n| 商业会员 - 流量"), False),
            "missing_conversion": ("\n".join(table.splitlines()[:-1]), False),
            "missing_change": (table.replace("+0.1pt", ""), False),
            "missing_analysis": (table.replace("阶段 UV 比值", ""), False),
            "explicit_gap": (table.replace("示例上期 → 本期", "数据暂缺，等待补取").replace("+1%", "基线暂缺"), True),
        }
        with tempfile.TemporaryDirectory(prefix="report-main-table-") as directory:
            report = Path(directory) / "2026-07-06-to-2026-07-12-weekly-summary.md"
            for name, (content, valid) in cases.items():
                with self.subTest(name=name):
                    report.write_text(text.replace("3. 周进展：", "\n" + content + "\n\n3. 周进展："), encoding="utf-8")
                    errors = MODULE.validate(report, report_format="general")
                    if valid:
                        self.assertEqual(errors, [])
                    else:
                        self.assertTrue(any("主表" in error for error in errors), errors)

    def test_valid_report(self) -> None:
        report = FIXTURES / "2026-07-06-to-2026-07-12-weekly-summary.md"
        self.assertEqual(MODULE.validate(report, report_format="general"), [])

    def test_completion_claim_accepts_trace_evidence_and_rejects_missing_evidence(self) -> None:
        text = (FIXTURES / "2026-07-06-to-2026-07-12-weekly-summary.md").read_text(encoding="utf-8")
        original = "通过 Git 提交和日志验证整理预览路径与反馈体验的证据。"
        with tempfile.TemporaryDirectory(prefix="report-evidence-") as directory:
            report = Path(directory) / "2026-07-06-to-2026-07-12-weekly-summary.md"
            for evidence in ("OpenTrace", "通用观测", ""):
                with self.subTest(evidence=evidence):
                    claim = f"已完成示例草稿，依据 {evidence} 记录。" if evidence else "已完成示例草稿。"
                    report.write_text(text.replace(original, claim), encoding="utf-8")
                    errors = MODULE.validate(report, report_format="general")
                    if evidence:
                        self.assertEqual(errors, [])
                    else:
                        self.assertTrue(any("完成性措辞" in error for error in errors))

    def test_rejects_report_repository_and_ambiguous_author_scope(self) -> None:
        report = FIXTURES / "2026-07-06-to-2026-07-12-daily-report-weekly-summary.md"
        errors = MODULE.validate(report, report_format="general")
        self.assertTrue(any("daily-report" in error for error in errors))
        self.assertTrue(any("他人提交" in error for error in errors))

    def test_rejects_hyphen_only_filename_suffix(self) -> None:
        report = FIXTURES / "2026-07-06-to-2026-07-12----weekly-summary.md"
        errors = MODULE.validate(report, report_format="general")
        self.assertTrue(any("文件名" in error for error in errors))

    def test_rejects_legacy_four_section_format(self) -> None:
        report = FIXTURES / "2026-07-06-to-2026-07-12-legacy-weekly-summary.md"
        errors = MODULE.validate(report, report_format="general")
        self.assertTrue(any("四段式" in error or "1. 到 5." in error for error in errors))

    def test_rejects_period_filename_mismatch(self) -> None:
        report = FIXTURES / "2026-07-06-to-2026-07-13-weekly-summary.md"
        errors = MODULE.validate(report, report_format="general")
        self.assertTrue(any("文件名日期" in error for error in errors))

    def test_cli_works_outside_skill_directory(self) -> None:
        report = FIXTURES / "2026-07-06-to-2026-07-12-weekly-summary.md"
        with tempfile.TemporaryDirectory(prefix="report-validator-") as outside_dir:
            result = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / "validate_weekly.py"), "--format", "general", str(report)],
                cwd=Path(outside_dir),
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_rejects_empty_workflow_and_noncontinuous_markers(self) -> None:
        report = FIXTURES / "2026-07-06-to-2026-07-12-broken-weekly-summary.md"
        errors = MODULE.validate(report, report_format="general")
        self.assertTrue(any("字母列表" in error for error in errors))
        self.assertTrue(any("不能为空" in error for error in errors))
        self.assertTrue(any("Unicode" in error for error in errors))
        self.assertTrue(any("完成性措辞" in error for error in errors))

    def test_skill_requires_author_filter_and_hash_deduplication(self) -> None:
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("--author=", skill)
        self.assertIn("deduplicate by commit hash", skill)
        self.assertIn("Do not treat commits from other authors", skill)
        self.assertIn("Never select the `daily-report` repository", skill)

    def test_skill_separates_metrics_from_delivered_and_planned_work(self) -> None:
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        weekly_format = (ROOT / "references" / "weekly-format.md").read_text(encoding="utf-8")
        self.assertIn("A metric movement, log-query result, or problem discovery is not a delivered work item", skill)
        self.assertIn("Every item must contain an object, an action, and a verifiable result", skill)
        self.assertIn("上周具体做成了什么", weekly_format)
        self.assertIn("本周具体要做什么", weekly_format)


if __name__ == "__main__":
    unittest.main()
