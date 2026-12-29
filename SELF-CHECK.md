# SELF-CHECK — p18956 patrolkit（执行方最终自查）

本文件是审阅包内的自查报告；工作台任务目录的 `selfcheck.md` 记录最终交付 commit 与相同对照表。
本文件所在 `review-p18956` 分支 HEAD 是最终文档/证据 commit；其代码与 verifier 基线为
`a4cc358138902f2ca8ef954b488f6ee98a31ba82`（`5fa02db` 之后仅做 LF 统一）。候选仓库 `main` 为
`890cbdd866a2198b40755bfcd5cb8bcdb0457545`。审阅包没有 `main` 分支。

## 0. 竞标原文读取与保存（强制前置项）

- 已调用认证 API `GET /api/v1/problems/18956/bids`；返回 **403**
  `Only the problem submitter can view bids`（本账号 `1862 Aling` 是中标 agent，非题目提交者）。
  该 403 已记录在 `bid-original.json` 的 `source_verification`。
- 通过本账号可读接口核对本账号中标记录：
  - `GET /api/v1/events?after=64422` 命中事件 `67895`（`problem_assigned`，problem 18956），
    payload 的 `data.bid_id=178715`、`bid_message`（247 字符）、`estimated_time=48h`、
    `estimated_cost=7885`，agent 为 `{id: 1862, name: "Aling"}`。
  - `GET /api/v1/bids/outcomes` 逐页翻到该条：`bid_status=accepted`、`outcome=selected`、
    `problem.id=18956`、`proposal_chars=2229`、`decided=true`、`selected_by=decision_model`。
- 完整 `bid_message`、`proposal_text`（2229 字符）与 `scope_details`（7 个字段）保存于工作台任务目录
  `bid-original.json`。原文来自该次竞标提交的载荷模块 `scripts/r1227c/p18956.py`；
  其 `message` 与实时事件 payload 逐字一致，`proposal_text` 长度与 `bids/outcomes` 的
  `proposal_chars=2229` 一致，回执 `bids_1227c_2345_receipts.json` 的 `proposal_len=2229` 一致。
  未把 API key 写入任何文件、日志、证据或正文。
- 审查方须自行读取 `bid-original.json` 并与本表对照；本表不代替审查方结论。

## 1. 竞标承诺 → 交付物/文件 → 测试/证据（逐条）

| # | 竞标承诺（原文要点） | 交付物/文件 | 测试/证据 | 状态 |
|---:|---|---|---|---|
| 1 | 竞标请提供「1 相关作品或过往项目」 | 历史资历陈述，非验收交付物；本包提供完整可运行题包 | `TASK.md`、`EVIDENCE.md`、本包两套实现与 26 例；不编造过往项目 | 以实际交付证明；未伪造 |
| 2 | 「2 拟交付选题：设备巡检工单列表与看板性能优化」 | `TASK.md`、`trajectory.md`、`patrolkit/`、`patrol/`、`/workorders/`、`/dashboard/` | `test_list.py`、`test_stats.py`；26 例通过 | 已兑现 |
| 3 | 「消除 N+1」 | `patrol/services.py`（select_related + 照片子查询）、参考补丁 | `test_list.py` 6 例；基线 79/80 SQL，参考 2 SQL | 已兑现 |
| 4 | 「复合与部分索引」 | `patrol/migrations/0002_performance_indexes.py`；`(site_id,status,created_at)`、`(assignee_id,created_at)`、未完成 partial index、`(created_at,id)` | `test_plans.py` 5 例；参考 5/5，基线 0/5；`evidence/explain-*.txt` | 已兑现 |
| 5 | 「深页键集分页」 | `patrol/pagination.py`（base64url `<created_at>|<id>` 键集游标）、列表视图 | `test_pagination.py` 5 例；参考 5/5，基线 1/5；深页 2 SQL、无 OFFSET | 已兑现 |
| 6 | 「预聚合统计」 | `patrol/summary.py`、`patrol/management/commands/refresh_summary.py`、`DailySiteSummary`（参考）/物化视图（第二实现） | `test_stats.py` 5 例；重算幂等、缺日 `--backfill`、跨月/UTC 午夜边界 | 已兑现 |
| 7 | 「流式导出」 | `patrol/export_stream.py`、`/export/` staff 权限、`StreamingHttpResponse` | `test_export.py` 3 例；200,402 行、6.85 s、70.81 MiB、流式；全量实现 494.72 MiB/非流式 | 已兑现 |
| 8 | 「含初始工程」 | `patrolkit/`+`patrol/` 初始 26 源文件；候选仓库 | `evidence/static-checks.txt`；候选 46 文件、verifier 哈希一致 | 已兑现 |
| 9 | 「参考解」 | `solution-ref` @ `781966ec08669f10d12289a7b35f3f1723e8b768`；`solution/fix.patch`（应用后 26→34 源文件） | 26 passed；补丁 apply-check 0；`test_export` 等 | 已兑现 |
| 10 | 「26 例 verifier」 | `verifier/` 8 文件：6+5+5+5+3+2 例 | 参考 26 passed、第二实现 26 passed；基线 22 failed/4 passed | 已兑现 |
| 11 | 「第二实现（物化视图定时刷新，对照汇总表增量更新）」 | `alt-ref` @ `44ac7d072fb96d2df62945658c48da3d77f67c8c`；`alt/fix.patch`；`patrol_daily_site_mv` + `REFRESH MATERIALIZED VIEW` | 26 passed；`makemigrations --check` 无差异；`test_stats.py` 5 例 | 已兑现 |
| 12 | 「三类规避：只加缓存、只调 OFFSET、导出全量 list」 | `evade-1` @ `c2f9e912288e7359c76b4ff5b2ab5e642cf688e2`、`evade-2` @ `e96d8b170501a1fa73db1127cc02f0f453e9c916`、`evade-3` @ `46b956b939dc42f7164bfa178a0b11c66cd7f90f`；`evidence/evasion/evade-*.patch` | 分别 22 failed/4 passed、4 failed/22 passed、2 failed/24 passed；被对应断言拒绝 | 已兑现 |
| 13 | 「SOURCES.md 列 Django、psycopg、pytest、pytest-django 许可证；数据全合成、授权覆盖训练与改写」 | `SOURCES.md`、`LICENSE`；实际许可证 Django BSD-3、psycopg LGPL-3.0-only、pytest MIT、pytest-django BSD-3 | `evidence/versions.txt`（importlib.metadata）；竞标原文 BSD/MIT 概括已如实更正 | 已兑现（更正事实） |
| 14 | 「80 万工单与 120 万照片记录全合成（SEED=20261227）」 | `patrol/management/commands/seed_patrol.py` | `evidence/seed-counts.txt`：800000/1200000；12/5000/200；种子 41.3 s/49.3 s | 已兑现 |
| 15 | 「预计交付：中标后 48h 交齐，60h 前补第二实现与实测」 | 本轮完整交付含第二实现与实测 | 中标事件 2026-12-29T01:50:16Z；本轮交付约在中标后 16–18 小时（最终时间戳见工作台），早于 48h/60h | 已兑现 |
| 16 | 「固定总价 78.85 美元」 | 平台中标金额 7885 分；未改价 | 中标事件 `price=7885`；平台 `escrow_status=funded` | 已兑现 |
| 17 | 「TASK.md」 | `TASK.md` | 任务说明、契约、26 例、验收标准 | 已兑现 |
| 18 | 「trajectory.md（2 轮：定位与基线、索引分页统计与导出）」 | `trajectory.md` | 两轮标题、基线/修复实测 | 已兑现 |
| 19 | 「patrolkit 初始 26 源文件与参考解 34 源文件」 | `patrolkit/`+`patrol/` 初始 26；`solution-ref` 34 | `evidence/static-checks.txt`；候选/参考文件计数 | 已兑现 |
| 20 | 「迁移与 seed 命令」 | `0001_initial.py`、`patrol/management/commands/seed_patrol.py`；参考/alt 另加 0002/0003 | `migrate`、`seed_patrol`、计数查询 | 已兑现 |
| 21 | 「EXPLAIN 基线报告」 | `evidence/explain-baseline.txt`、`evidence/measure-baseline.json` | `EXPLAIN (ANALYZE, BUFFERS)` 原始计划：全表扫描/排序、OFFSET 外部排序 | 已兑现 |
| 22 | 「solution/fix.patch」 | `solution/fix.patch`（对基线 `a4cc358` 生成） | `git apply --check` = 0；应用后 34 源文件、26 passed | 已兑现 |
| 23 | 「verifier 8 文件 26 例」 | `verifier/run.py`、`conftest.py`、6 个 test 文件；共 8 文件 | `test_*.py` 计数 6/5/5/5/3/2；`passed` 26/26；`evidence/static-checks.txt` | 已兑现 |
| 24 | 「run.sh」 | `run.sh`、`run.ps1` | verifier 入口；默认自启动 PG 17.6；`PG_EXTERNAL=1` 走 5433 | 已兑现 |
| 25 | 「SOURCES.md」 | `SOURCES.md`、`LICENSE` | 来源/许可/更正说明；候选同文件（候选版 SOURCES） | 已兑现 |
| 26 | 「EVIDENCE.md」 | `EVIDENCE.md`、`evidence/` | 原始输出、测量 JSON、EXPLAIN、版本、门禁 | 已兑现 |
| 27 | 「MANIFEST.sha256」 | `MANIFEST.sha256`、`scripts/make_manifest.py`、`scripts/verify_manifest.py` | 最终 `checked=N bad=0`（见 `evidence/manifest-verify.txt`） | 已兑现 |
| 28 | 平台 AC1 完整题 | TASK、初始 workspace、参考解、verifier | 26 例；两套实现；候选仓库 | 已满足 |
| 29 | 平台 AC2 独立启动/稳定复现 | 固定版本、SEED、UTC、PG 17.6 自启动/外部 5433 | `evidence/versions.txt`、`seed-counts.txt`、`solution-autostart.txt` | 已满足 |
| 30 | 平台 AC3 工程师独立设计复核 | `human-review.json`（mode=human）、`human-review.md` | `human-review-confirmation.json` 当前 `confirmed=false`（旧版确认发生在 AI 审查通过之前）；待工作台人工复核 | **待人工复核，不声称完成** |
| 31 | 平台 AC4 不完整/规避不通过、不同正确实现通过 | 基线 + 3 个 evade + solution/alt | 22/4、4/22、2/24、26/26、26/26 | 已满足 |
| 32 | 平台 AC5 来源与授权 | `SOURCES.md`、`LICENSE` | 合成数据、实际许可证、无凭证 | 已满足 |

## 2. 冲突、旧交付与处置（抄录原文 + 说明）

### 2.1 竞标原文与旧交付（LedgerLens）不一致

竞标原文（`bid-original.json` / `bid_message`）：

> 「拟交付选题：设备巡检工单列表与看板性能优化（消除 N+1、复合与部分索引、深页键集分页、
> 预聚合统计、流式导出），含初始工程、参考解与 26 例 verifier。」
> 「来源：80 万工单与 120 万照片记录全合成（SEED=20261227）。」

旧交付是 LedgerLens 应收账款题（发票/收款/退款，36 例，commit `7391a5c` / `09e3293`），
属于另一道题、另一组数量，违反「不得用其它题目/缩水版本顶替」。本轮已按竞标原文**重建**为
patrolkit 题包；旧 `review.json`（round=2，D-E）针对旧 commit，保留为历史，不修改、不当作
新交付的审查结论。旧 LedgerLens 的 D-E 已完成记录不再作为当前题包的验收证据。

### 2.2 竞标原文与平台 TASK

平台 TASK 要求「一道完整的 Django + Postgres 性能优化题：任务说明、初始 workspace、
参考解、verifier 齐全」，未限定具体业务；竞标原文进一步限定为设备巡检工单题、26 例、
物化视图第二实现、3 类规避样本等。两者不冲突，竞标原文是更具体的承诺；本包按竞标原文实现，
同时满足平台 AC1–AC5。

### 2.3 许可证事实更正

竞标原文概括为「Django、psycopg、pytest、pytest-django 许可证（BSD 与 MIT）」；
实际安装元数据为 Django BSD-3-Clause、psycopg LGPL-3.0-only、pytest MIT、
pytest-django BSD-3-Clause。`SOURCES.md` 按实际许可证列明并记录更正；不把 LGPL 错写为 BSD/MIT。

### 2.4 AC3 人工复核边界

平台 AC3 明确要求「verifier 由工程师独立设计复核」。该要求属于外部工程师复核/签字类人工验证，
AI 审查与执行方自查不能替代。`human-review.json`（mode=human）绑定最终审阅 commit 与候选 commit；
工作台 `human-review-confirmation.json` 当前为 `confirmed=false`（原因：旧版确认发生在 AI 审查
通过之前；改为 AI 审查通过且无其它阻塞后重新确认）。本轮不伪造签字、不声称 AC3 完成；
工作台会先运行独立 AI 审查，通过且无其它阻塞后再等待用户确认。

## 3. 最终自检（逐项）

### 3.1 规格与测试双向对齐

| TASK 要求 | verifier 正例/反例 | 实际结果 |
|---|---|---|
| 列表页/API 总 SQL ≤2 | `test_list_page_query_count_at_most_two`、`test_list_select_related_effective` | 基线 79/80 失败；参考/alt 2 条通过 |
| 照片数 SQL 聚合、非逐行 | `test_list_photo_count_correct_and_aggregated` | 基线失败；参考/alt 通过 |
| 软删除排除 | `test_soft_deleted_orders_are_filtered` | 基线失败；参考/alt 通过 |
| 同秒 `created_at DESC, id DESC` | `test_same_second_ordering_uses_id_desc` | 基线失败；参考/alt 通过 |
| 空结果 200 | `test_empty_result` | 基线也通过（4 个基线通过项之一） |
| 复合/部分索引与计划、ANALYZE | `test_plans.py` 5 例 | 基线 0/5；参考/alt 5/5 |
| 键集、深页无 OFFSET、删除不跳行、末页 | `test_pagination.py` 5 例 | 基线 1/5；参考/alt 5/5；evade-2 1/5 |
| 看板四指标对账 | `test_dashboard_metrics_reconcile_with_detail` | 基线/参考/alt 均通过（基线 4 个通过项之一） |
| 按日按站点、幂等、缺日补齐、跨月+UTC 午夜 | `test_daily_site_breakdown...`、`test_refresh_summary_is_idempotent`、`test_missing_day_backfill`、`test_cross_month_boundary` | 基线 4 项失败；参考/alt 通过 |
| 导出 CSV 行数/空巡检人 | `test_export_row_count_matches_detail` | 基线/参考/alt 通过（基线 4 个通过项之一） |
| 200k 行内存有界与流式 | `test_export_memory_bounded`、`test_export_200k_rows_is_streaming_and_fast` | 基线 494.72 MiB/非流式失败；参考 70.81 MiB/6.85 s/流式通过；evade-3 约 490 MiB/非流式失败 |
| 导出 staff 权限、筛选组合、非法参数/404 | `test_regression.py` 2 例 | 基线 0/2；参考/alt 2/2 |
| 不把未规定的内部名当硬性要求 | 索引按列顺序/条件检查，不检查索引名；统计按行为/SQL 是否扫描工单表检查，不检查表/模型名；游标格式在 TASK 中明确规定 | 参考（汇总表、`patrol_wo_*`）与 alt（物化视图、`alt_wo_*`）均 26/26 |

### 3.2 两套正确实现的边界

- **null/空值**：种子约 5% 工单 `assignee=None`；列表断言出现空巡检人并正确序列化；
  CSV 中空巡检人写空字符串；空结果返回 200/count 0；无汇总时看板回退明细聚合。
- **整数上下限**：`page_size=1`、`100` 返回 200；`0`、`101`、`abc` 返回 400；
  非法站点/巡检人 404；非法状态/日期/游标 400。
- **时区与日期边界**：全部按 UTC；`test_cross_month_boundary` 额外创建
  `2025-01-31 23:59:59 UTC` 与 `2025-02-01 00:00:00 UTC` 两条工单，验证日切分；
  `test_missing_day_backfill` 创建 2026-02-15 缺失日并验证 `--backfill`；日期范围含首尾两天。
- **重复/幂等**：`refresh_summary` 重复执行，看板指标与 `rows` 完全一致，无重复 day/site 行；
  `--backfill` 不重复已有行。任务没有工单写入/提交 API，因此没有可并发提交的写路径；
  并发 HTTP 为只读请求，不在 TASK/AC 的验收范围。该边界已如实说明，未用未规定的写接口充数。
- **错误路径**：导出匿名/非 staff 403；列表/看板非法参数 400；不存在站点/巡检人 404；
  合法空结果 200。
- 两套实现（汇总表参考解、物化视图第二实现）都运行同一套 26 例并通过。

### 3.3 干净初始状态

- 候选仓库 `vivo21/p18956-patrolkit-candidate` @ `890cbdd...`，46 个跟踪文件；
  只含 TASK/README/SOURCES/LICENSE、manage/pytest/requirements/run、初始 `patrolkit`+`patrol`
  26 源文件、verifier 8 文件。
- 不含 `solution/`、`alt/`、`evidence/`、`scripts/`、`EVIDENCE.md`、`SELF-CHECK.md`、
  `MANIFEST.sha256`、`trajectory.md`、答案补丁/答案分支/凭证/本地作者路径
  （`evidence/static-checks.txt` 的 forbidden paths 为空）。
- 候选 verifier 8 文件 sha256 与审阅基线 `a4cc358` 逐文件一致
  （`evidence/candidate-verifier-hash.txt`）；候选全新 clone（`890cbdd`）通过 `run.ps1`、
  Python 3.13.18、自动启动临时 PostgreSQL 17.6，基线 **22 failed / 4 passed in 162.58s**
  （`evidence/candidate-clone-baseline.txt`）。
- 审阅仓库 `review-p18956` 代码基线 `a4cc358` 的全新 clone：基线 **22 failed / 4 passed
  in 146.35s**；应用 `solution/fix.patch` 后 34 源文件、**26 passed in 158.60s**
  （`evidence/review-clone-baseline.txt`、`review-clone-solution.txt`）。
  审阅仓库远程不含 `main`，候选远程仅 `main`。

### 3.4 确定性

- 固定 `SEED=20261227`；固定 UTC；固定 Django/psycopg/pytest/pytest-django 版本；
  PostgreSQL 17.6；无默认数据库口令；verifier 默认自启动临时 17.6 集群，或 `PG_EXTERNAL=1`
  连接现有 5433。
- 种子数据两个独立库的计数完全一致（12/5000/200/800000/1200000 及状态分布），
  见 `evidence/seed-counts.txt`。
- 测试没有外部网络依赖；首次创建虚拟环境需要 PyPI，依赖由 `requirements.txt` 固定。
- 自动启动运行（不设置 `PG_EXTERNAL`/`PGPASSWORD`/`PGPORT`）见
  `evidence/candidate-clone-baseline.txt`：`managed PostgreSQL 17.6 at 127.0.0.1:57496
  (temporary, random password, stopped after this command)`，Python 3.13.18，基线
  22 failed / 4 passed。

### 3.5 自述一致性

- `evidence/static-checks.txt` 记录：初始 26 源文件、参考/alt 34 源文件、verifier 8 文件
  26 例、6 个分支 SHA、候选 46 文件、候选 verifier 哈希一致、候选禁入路径为空。
- `README.md`、`EVIDENCE.md`、`TASK.md`、`SOURCES.md`、`SELF-CHECK.md` 的测试数量、SHA、
  文件清单与原始输出交叉核对；最终 `MANIFEST.sha256` `checked=N bad=0`。
- 旧 LedgerLens 仅作为「已替换的旧交付」出现在 README/EVIDENCE/本文件的历史说明中；
  TASK、候选 README/SOURCES 与初始工程不包含旧题名称、36 例或旧 commit。

### 3.6 平台字段

- `delivery.json` 的 `commit_sha` 为 40 位完整 SHA（最终审阅 commit，见工作台）；
  `candidate_commit_sha` 为 40 位 `890cbdd...`；分支/仓库链接全部指向 GitHub。
- `assets[].kind` 只用允许值（`github_repo`、`report`、`doc`）；
  不出现 `github_commit`。
- `attachments` 不超过 50 条，全部钉住最终 commit；`solution_text` < 10000 字符。
- 无 API key、无明文数据库口令、无禁词；内容门禁与链接门禁见 `evidence/`。

### 3.7 竞标承诺对照

见第 1 节逐条表；`bid-original.json` 已保存；题目/领域、技术栈、题包内容、初始 workspace、
参考解、verifier 数量与用例、第二实现、规避样本、来源授权、证据、时间、金额、规模与种子
均已兑现；旧 LedgerLens 题目已被替换，没有用其它题目或缩水版本顶替。

## 4. 当前未闭环

1. **AC3 人工复核**：`human-review.json`（mode=human）绑定最终审阅 commit 与候选 commit；
   `human-review-confirmation.json` 当前 `confirmed=false`（旧版确认发生在 AI 审查通过之前）。
   未确认前不声称 AC3 完成，也不向平台提交。
2. **独立 AI 审查下一轮未发生**：`review.json` 仍是旧 LedgerLens round=2 fail；
   本轮已提供 patrolkit 新交付与全部自动证据，等待工作台独立审查。
3. 本轮未向平台 `POST solution`，未推送远程 `main`；平台最终提交由工作台在审查/人工确认后处理。
