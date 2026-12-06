---
name: weekly-report-template
description: Generate evidence-based weekly reports for 周报、上周进展、周进展 and repo-scoped weekly summaries. Defaults to 之瓷's OKR-based weekly report. Use a biweekly workflow for 双周报、最近两周 or biweekly requests.
---

# Weekly Report Template

## 1. Select the report format and scope

- For 之瓷's weekly report, including an unqualified “生成上周周报” / “整理本周周报” from this user, use the [personal weekly format](references/personal-weekly-format.md) by default. Use the three metrics in [personal weekly metrics](references/personal-weekly-metrics.md). Group 周进展 and 周目标与计划 dynamically by the active core workstreams of the period (plus 其他 when needed). The plan has three Tuesday-dated columns: current period review (`MM/DD 当周`) plus the next two Tuesdays.
- For a different owner or an explicitly requested general report, use [the general format](references/weekly-format.md). Read [general metric analysis](references/weekly-metric-analysis.md) when that report includes metrics. Respect a user-specified format or scope for the individual report.
- Use an explicit date range when supplied. Otherwise resolve 上周 as the most recent completed Tuesday–Monday interval in Asia/Shanghai. For comparisons use the immediately preceding equal-length interval with the same filters. Use inclusive dates in the report and half-open query intervals in iTrace. Date the personal report's three plan columns by the Tuesday of the reported week and the following two Tuesdays (`MM/DD 当周`).
- Use the business repositories the user names. Otherwise start with the latest relevant report and established scope, then inspect recent owner activity to identify candidate repositories. Ask a focused scope question only if a material ambiguity remains. Never select the `daily-report` repository as the default business scope. Its reports and OKRs can serve as sources.

## 2. Collect the owner's evidence

Use the requested owner or confirm the current user's Git identity against the relevant repository history. Do not treat commits from other authors as the owner's work. Inspect ordinary business refs as needed to recover merged or rebased work. Treat stash and refs named `backup`, `archive`, or `before-squash` as attribution clues unless the commits also exist on an ordinary business ref.

Filter by verified author and deduplicate by commit hash across branches and worktrees:

```bash
git -C <repo> log --all --no-merges --author='<escaped owner email or name>' \
  --since='YYYY-MM-DD 00:00:00 +0800' --until='YYYY-MM-DD 23:59:59 +0800' \
  --pretty=format:'%H%x09%aI%x09%an%x09%ae%x09%D%x09%s'
```

Check the author timestamps in Asia/Shanghai after collection. Include relevant user-provided or approved task, telemetry, review and acceptance records. Git can establish what changed. Release, adoption and effect claims need their own evidence. A worktree diff can support a corroborated in-progress item or future plan.

## 3. Write the report

For 之瓷, read the current formal OKR before taking metrics. Verify numbers strictly during collection, but write the report concisely for team-weekly reading—focus only on **(1) 事情进展情况, (2) 目标达成情况, and (3) 围绕事情或目标的相关子事项**.

- Keep the personal report crisp and scannable: do **not** put commit hashes, branch names, CR/PR numbers, Aone Bug IDs/URLs, unit test counts, file/function implementation details, local file paths, screenshot placeholders, or lengthy methodology/disclaimer paragraphs into the report body. The user adds design docs, architecture diagrams, and demo screenshots separately.
- In the main metric table cover only **Agent 任务交付成功率、Query 分析与问题治理、无效工具调用比例** using concise `目标 / 当前值 / 变化与分析` cells. Keep all three rows when results are missing (write `暂无` or `待推进` briefly).
- A metric movement, log-query result, or problem discovery is not a delivered work item by itself. In 周进展, give each active workstream a clear status tag and concise sub-items describing what progressed or what problem was resolved. Do not repeat last week's examples as this week's work.
- Use current user commitments or task documents for the three Tuesday plan columns (review of the reported week + plans for the next two weeks). If those are incomplete, use prior commitments, unresolved items or corroborated worktree evidence. Every item must contain an object, an action, and a verifiable result. Write `待确认` if the plan for a cell is unknown. A plan to publish or review does not authorize the external action.

## 4. Render and validate

Read the selected format reference before rendering. For a saved report follow the target repository's `AGENTS.md` and use the format reference's filename rules. Use the actual absolute skill directory for the validator:

```bash
SKILL_DIR="<absolute directory containing this SKILL.md>"
python3 "$SKILL_DIR/scripts/validate_weekly.py" <report-file>
```

The default validator checks 之瓷's seven sections, three concise metric rows, dynamic progress groups, three-Tuesday plan table, and absence of implementation noise (commit hashes, Aone/CR URLs, local file paths). For the general format use `--format general`. When the user supplies a different structure, check it against that structure. Independently verify the metric definitions, values, sources and actual work status. Fix any reported structural errors before delivering the selected format.
