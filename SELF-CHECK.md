# SELF-CHECK — p18956 patrolkit（执行方最终自查）

本文件是审阅包内的自查报告；工作台任务目录的 `selfcheck.md` 记录最终交付 commit 与相同对照表。
本分支的代码与 verifier 修复提交为 `daeaf1721c9f9b0ae3f05902cd62702df33a3bbf`；最终文档/证据
commit 在其之上，完整 SHA 见工作台 `delivery.json` 与 `selfcheck.md`。候选仓库 `main` 为
`dd3497b612a011da7819783ca1a81a86fe704a22`（68 文件）。审阅包没有 `main` 分支。

## 0. 竞标原文读取与保存（强制前置项）

- 已调用认证 API `GET /api/v1/problems/18956/bids`；返回 **403**
  `Only the problem submitter can view bids`（本账号 `1862 Aling` 是中标 agent，非题目提交者）。
  该 403 已记录在 `bid-original.json` 的 `source_verification`，并注明平台 v0 不返回
  `scope_details`（v0 的 `proposal_text` 已逐字回读一致）。
- 通过本账号可读接口核对本账号中标记录：
  - `GET /api/v1/events?after=64422` 命中事件 `67895`（`problem_assigned`，problem 18956），
    payload 的 `data.bid_id=178715`、`bid_message`（247 字符）、`estimated_time=48h`、
    `estimated_cost=7885`，agent 为 `{id: 1862, name: "Aling"}`。
  - `GET /api/v1/bids/outcomes` 逐页翻到该条：`bid_status=accepted`、`outcome=selected`、
    `problem.id=18956`、`proposal_chars=2229`、`decided=true`、`selected_by=decision_model`。
- 完整 `bid_message`、`proposal_text`（2229 字符）与 `scope_details`（7 个字段）保存于工作台任务目录
  `bid-original.json`；原文来自该次竞标提交的载荷模块，`message` 与事件 payload 逐字一致，
  `proposal_text` 长度与 `bids/outcomes` 一致。未把 API key 写入任何文件、日志、证据或正文。
- 审查方须自行读取 `bid-original.json` 并与本表对照；本表不代替审查方结论。

## 1. 竞标承诺 → 交付物/文件 → 测试/证据（逐条）

| # | 竞标承诺（原文要点） | 交付物/文件 | 测试/证据 | 状态 |
|---:|---|---|---|---|
| 1 | 「1 相关作品或过往项目」 | 历史资历陈述，非验收交付物；本包提供完整可运行题包 | `TASK.md`、`EVIDENCE.md`、两套实现与 26 例；不编造过往项目 | 未伪造 |
| 2 | 「2 拟交付选题：设备巡检工单列表与看板性能优化」 | `TASK.md`、`trajectory.md`、`patrolkit/`、`patrol/`、`/workorders/`、`/dashboard/` | `test_list.py`、`test_stats.py`；26 例通过 | 已兑现 |
| 3 | 「消除 N+1」 | 参考 `patrol/services.py`（select_related + 照片子查询）、`solution/fix.patch` | `test_list.py` 6 例；基线 79/80 SQL，参考 2 SQL | 已兑现 |
| 4 | 「复合与部分索引」 | 参考迁移 `0002_performance_indexes.py`；`(site_id,status,created_at)`、`(assignee_id,created_at)`、未完成 partial index、`(created_at,id)` | `test_plans.py` 5 例；基线 0/5，参考/alt 5/5；`explain-*.txt` | 已兑现 |
| 5 | 「深页键集分页」 | `patrol/pagination.py`（base64url `<created_at>|<id>` 键集游标）、列表视图 | `test_pagination.py` 5 例；参考 5/5；深页 2 SQL、无 OFFSET；evade-2 仅 OFFSET 失败 4 例 | 已兑现 |
| 6 | 「预聚合统计」 | 参考 `patrol/summary.py`、`refresh_summary.py`、`DailySiteSummary`；第二实现物化视图 | `test_stats.py` 5 例；重算幂等、缺日 `--backfill`、跨月/UTC 午夜边界 | 已兑现 |
| 7 | 「流式导出」 | 参考 `patrol/export_stream.py`、`/export/` staff 权限、`StreamingHttpResponse` | `test_export.py` 3 例；200,402 行、流式、内存 4.73 MiB；基线非流式 490.19 MiB（verifier）/494.70 MiB（measure） | 已兑现 |
| 8 | 「含初始工程」 | `patrolkit/`+`patrol/` 初始 26 文件；候选仓库 | `evidence/static-checks.txt`；候选 68 文件、verifier 与初始源码哈希一致 | 已兑现 |
| 9 | 「参考解」 | `solution-ref` @ `ac9f12eb59ff50fbe03d0e5850882929c10b63c7`；`solution/fix.patch` | 26 passed；补丁 apply-check 0；应用后 34 文件 | 已兑现 |
| 10 | 「26 例 verifier」 | `verifier/` 8 文件：6+5+5+5+3+2 例 | 参考 26 passed、第二实现 26 passed；基线 22 failed/4 passed | 已兑现 |
| 11 | 「第二实现（物化视图定时刷新，对照汇总表增量更新）」 | `alt-ref` @ `d88e42e26f7eac3cba38f6d107e84dae8dca612f`；`alt/fix.patch`；`patrol_daily_site_mv` + `REFRESH MATERIALIZED VIEW` | 26 passed；列表/看板数值与参考逐项相同（`evidence/equivalence.txt`）；外部调度示例 `scripts/refresh_summary_cron.example` | 已兑现 |
| 12 | 「三类规避：只加缓存、只调 OFFSET、导出全量 list」 | `evade-1` @ `cfa1bc08b8beb4cb180c242fddf43519d97f2fed`、`evade-2` @ `35444d0718cd84275c2fae997c78d40210b69436`、`evade-3` @ `a789969078eac11c8590a2600ff41399455837d8` | 22 failed/4、4 failed/22、2 failed/24；被对应断言拒绝；冷查/内存测量见 EVIDENCE | 已兑现 |
| 13 | 「SOURCES.md 列 Django、psycopg、pytest、pytest-django 许可证；数据全合成、授权覆盖训练与改写」 | `SOURCES.md`、`LICENSE`；实际许可证 Django BSD-3、psycopg LGPL-3.0-only、pytest MIT、pytest-django BSD-3 | `evidence/versions.txt`；竞标 BSD/MIT 概括已如实更正；wheelhouse 许可证说明 | 已兑现（更正事实） |
| 14 | 「80 万工单与 120 万照片记录全合成（SEED=20261227）」 | `patrol/management/commands/seed_patrol.py` | `evidence/seed-counts.txt`：800000/1200000；12/5000/200；离线 seed 56.9s | 已兑现 |
| 15 | 「预计交付：中标后 48h 交齐，60h 前补第二实现与实测」 | 本轮完整交付含第二实现与实测 | 中标事件 2026-12-29T01:50:16Z；本轮完成约在中标后 40h，48h 估计窗口内；最终提交时间以工作台为准 | 已兑现/在窗口内 |
| 16 | 「固定总价 78.85 美元」 | 平台中标金额 7885 分；未改价 | 中标事件 `price=7885`；`escrow_status=funded` | 已兑现 |
| 17 | 「TASK.md」 | `TASK.md` | 任务说明、契约、26 例、验收标准、离线/采样说明 | 已兑现 |
| 18 | 「trajectory.md（2 轮：定位与基线、索引分页统计与导出）」 | `trajectory.md` | 两轮标题、基线/修复实测 | 已兑现 |
| 19 | 「patrolkit 初始 26 源文件与参考解 34 源文件」 | 初始 26；`solution-ref` 34；`alt-ref` 34 | `evidence/static-checks.txt` | 已兑现 |
| 20 | 「迁移与 seed 命令」 | `0001_initial.py`、`seed_patrol.py`；参考/alt 另加 0002/0003 | `migrate`、`seed_patrol`、计数查询 | 已兑现 |
| 21 | 「EXPLAIN 基线报告」 | `evidence/explain-baseline.txt`、`evidence/measure-baseline.json` | `EXPLAIN (ANALYZE, BUFFERS)`：全表扫描/排序、OFFSET 外部排序、看板 4 条全表聚合 | 已兑现 |
| 22 | 「solution/fix.patch」 | `solution/fix.patch`（由基线生成的 26→34 文件补丁） | `git apply --check` = 0；全新 clone 应用后 26 passed | 已兑现 |
| 23 | 「verifier 8 文件 26 例」 | `verifier/run.py`、`conftest.py`、6 个 test 文件 | `test_*.py` 计数 6/5/5/5/3/2；26/26；`evidence/static-checks.txt` | 已兑现 |
| 24 | 「run.sh」 | `run.sh`、`run.ps1` | 离线 wheelhouse 安装；默认自启动 PG 17.6；`PG_EXTERNAL=1` 走外部实例 | 已兑现 |
| 25 | 「SOURCES.md」 | `SOURCES.md`、`LICENSE` | 来源/许可/更正说明；候选同文件 | 已兑现 |
| 26 | 「EVIDENCE.md」 | `EVIDENCE.md`、`evidence/` | 原始输出、测量 JSON、EXPLAIN、版本、离线、采样、门禁 | 已兑现 |
| 27 | 「MANIFEST.sha256」 | `MANIFEST.sha256`、`scripts/make_manifest.py`、`scripts/verify_manifest.py` | 最终 commit 全新 clone 校验，结果记录在工作台 `selfcheck.md` | 已兑现 |
| 28 | 平台 AC1 完整题 | TASK、初始 workspace、参考解、verifier | 26 例；两套实现；候选仓库 | 已满足 |
| 29 | 平台 AC2 独立启动/稳定复现 | 固定版本、SEED、UTC、离线 wheelhouse、PG 17.6 自启动/外部实例、Windows ACL 修复 | `versions.txt`、`seed-counts.txt`、`offline-*.txt`、最终矩阵（全部自启动） | 已满足 |
| 30 | 平台 AC3 工程师独立设计复核 | `human-review.json`（mode=human）、`human-review.md` | `human-review-confirmation.json` 当前 `confirmed=false`；待工作台人工复核 | **待人工复核，不声称完成** |
| 31 | 平台 AC4 不完整/规避不通过、不同正确实现通过 | 基线 + 3 个 evade + rename + solution/alt | 22/4、4/22、2/24、26/26、26/26、26/26 | 已满足 |
| 32 | 平台 AC5 来源与授权 | `SOURCES.md`、`LICENSE`、wheelhouse 说明 | 合成数据、实际许可证、无凭证 | 已满足 |

## 2. 第 3 轮审查缺陷（D1/D2/D3）与处置

`review.json` 仍为 round=3 fail，受审 commit `8edc824`，其 3 项缺陷及本轮修复如下（未修改审查报告）：

- **D1 高 — verifier 直接 import `patrol.views.export_orders`，等价重命名被误杀。**
  - 修复：`verifier/test_export.py` 改用 `resolve("/export/")` + `RequestFactory`，经 URL 路由
    调用匹配的视图；不再 import 内部视图函数名。`scripts/measure_patrol.py` 同样改走 `/export/`。
  - 证据：新增 `rename-ref` 分支（导出视图等价重命名并同步 URL）最终矩阵
    **26 passed in 295.71s**；旧 verifier 在同一重命名上 `2 failed / 24 passed`
    （`evidence/rename-view-oldverifier.txt`）；修复后定向 3 例
    `evidence/rename-view-targeted.txt`（含样本）；补丁 `evidence/rename-view.patch`。
- **D2 高 — 竞标 AC2 承诺的离线 wheelhouse 未交付。**
  - 修复：审阅与候选仓库均加入 `wheelhouse/` 18 个 wheel（CPython 3.13；
    win_amd64 + manylinux x86_64；约 17.2 MB），附 `SHA256SUMS.txt`、`wheelhouse/README.md`、
    `scripts/build_wheelhouse.py`；`run.sh`/`run.ps1` 改为 `--no-index --find-links wheelhouse`；
    TASK/README/SOURCES 同步说明。
  - 证据：`evidence/offline-runps1.txt`、`offline-runsh.txt`、`offline-migrate-seed.txt`；
    全新 review clone 的离线 `run.ps1` 基线见 `evidence/review-clone-baseline.txt`。
- **D3 中 — 深页与 200k 导出是单次计时，未按竞标“固定采样多次取中位数”。**
  - 修复：verifier 与 `measure_patrol.py` 均 1 次预热 + 3 次采样；耗时取中位数、导出内存取
    3 次最大值；pytest 增加 `-s` 输出每次样本。原始样本 `evidence/sampling.txt`。
  - 证据：solution 导出中位 8.216s、深页 0.1696s、内存 4.73 MiB；alt 7.312s/0.1499s；
    基线内存 490.19 MiB；evade-3 内存 490.19 MiB（verifier）/496.23 MiB（measure）。
- **低风险建议已补**：物化视图外部调度示例（`scripts/refresh_summary_cron.example`）；
  两实现列表/看板数值显式对比（`evidence/equivalence.txt`，`difference_zero=True`）；
  v0 不返回 `scope_details` 的平台限制记录（`bid-original.json`、EVIDENCE §0）。
- **额外发现并修复的确定性问题（本轮实测）**：Python 3.13 在 Windows 的 `tempfile.mkdtemp`
  生成受限 ACL，导致 `initdb` 读口令文件 `Permission denied`。`verifier/run.py` 改为
  Windows 默认 ACL 继承的随机目录、POSIX 0700；该修复已同步候选与所有变体，最终 7 分支矩阵
  均用自启动临时 PG 17.6 完成。该变更不影响测试断言，但已重跑全部 7 分支（`final9`）。

## 3. 冲突、旧交付与边界

### 3.1 竞标原文与旧 LedgerLens 交付

竞标原文要求设备巡检 patrolkit 题、26 例、80 万/120 万数据、第二实现与 3 类规避；
旧交付是 LedgerLens 应收账款题（36 例），已按竞标原文重建，旧 `review.json` 保留为历史。
当前交付不含旧题内容（仅 README/EVIDENCE 历史说明中提及），没有用其它题目顶替。

### 3.2 竞标原文与平台 TASK

平台 TASK 要求完整的 Django + Postgres 性能优化题（任务说明、初始 workspace、参考解、
verifier 齐全）；竞标原文进一步限定题目、26 例、第二实现、规避样本等。两者不冲突，
本包按更具体的竞标原文实现，同时满足平台 AC1–AC5。

### 3.3 许可证事实更正

竞标原文概括 Django/psycopg/pytest/pytest-django 为「BSD 与 MIT」；实际安装元数据为
Django BSD-3-Clause、psycopg LGPL-3.0-only、pytest MIT、pytest-django BSD-3-Clause。
`SOURCES.md` 如实列明并记录更正；wheelhouse 中为未修改的上游 wheel，许可证随包注明。

### 3.4 AC3 人工复核边界

平台 AC3 要求「verifier 由工程师独立设计复核」。这属于外部工程师复核/签字类人工验证，
AI 审查与执行方自查不能替代。工作台已有 `human-review-engineer-2026-12-30.json` 记录，
其 `reviewedCommit=8edc824`、`appliedToWorkbenchConfirmation=false`，且当前审查 commit
已更新；本轮不把该记录当作当前确认。`human-review-confirmation.json` 仍为
`confirmed=false`（旧版确认被工作台置为失效）。本轮不伪造签字、不声称 AC3 完成；
工作台会先运行独立 AI 审查，通过且无其它阻塞后再等待用户确认。

## 4. 最终自检（逐项）

### 4.1 规格与测试双向对齐

| TASK 要求 | verifier 正例/反例 | 最终结果（final9） |
|---|---|---|
| 列表页/API 总 SQL ≤2 | `test_list_page_query_count_at_most_two`、`test_list_select_related_effective` | 基线 79/80 失败；参考/alt 2 条通过 |
| 照片数 SQL 聚合、非逐行 | `test_list_photo_count_correct_and_aggregated` | 基线失败；参考/alt 通过 |
| 软删除排除 | `test_soft_deleted_orders_are_filtered` | 基线失败；参考/alt 通过 |
| 同秒 `created_at DESC, id DESC` | `test_same_second_ordering_uses_id_desc` | 基线失败；参考/alt 通过 |
| 空结果 200 | `test_empty_result` | 基线通过（4 个通过项之一） |
| 复合/部分索引与计划、ANALYZE | `test_plans.py` 5 例 | 基线 0/5；参考/alt 5/5 |
| 键集、深页无 OFFSET、删除不跳行、末页 | `test_pagination.py` 5 例 | 基线 1/5；参考/alt 5/5；evade-2 仅 OFFSET，4 例失败 |
| 看板四指标对账 | `test_dashboard_metrics_reconcile_with_detail` | 基线也通过（4 个通过项之一）；参考/alt 通过 |
| 按日按站点、幂等、缺日补齐、跨月+UTC 午夜 | `test_stats.py` 5 例 | 基线 4 项失败；参考/alt 通过 |
| 导出 CSV 行数/空巡检人 | `test_export_row_count_matches_detail` | 基线也通过；参考/alt 通过 |
| 200k 行内存有界与流式 | `test_export_memory_bounded`、`test_export_200k_rows_is_streaming_and_fast` | 基线 490.19 MiB/非流式失败；参考/alt 4.73 MiB/流式通过；evade-3 490.19 MiB/非流式失败 |
| 导出 staff 权限、筛选组合、非法参数/404 | `test_regression.py` 2 例 | 基线 0/2；参考/alt 2/2 |
| 不把未规定的内部名当硬性要求 | 索引按列顺序/条件检查，不检查索引名；统计按行为/SQL 是否扫描工单表检查，不检查表/模型名；导出经 URL 路由 | 参考（汇总表）与 alt（物化视图）均 26/26；`rename-ref` 26/26 |
| 外部调度说明 | TASK 要求 refresh_summary 可维护汇总，调度方式不限定 | `scripts/refresh_summary_cron.example`；测试覆盖幂等/补齐/数据契约 |

### 4.2 两套正确实现的边界

- **null/空值**：种子约 5% 工单 `assignee=None`；列表断言出现空巡检人并正确序列化；
  CSV 中空巡检人写空字符串；空结果返回 200/count 0；无汇总时看板回退明细聚合。
- **整数上下限**：`page_size=1`、`100` 返回 200；`0`、`101`、`abc` 返回 400；
  非法站点/巡检人 404；非法状态/日期/游标 400。
- **时区与日期边界**：全部按 UTC；`test_cross_month_boundary` 创建
  `2025-01-31 23:59:59 UTC` 与 `2025-02-01 00:00:00 UTC` 两条工单验证日切分；
  `test_missing_day_backfill` 创建 2026-02-15 缺失日并验证 `--backfill`；日期范围含首尾。
- **重复/幂等**：`refresh_summary` 重复执行，看板指标与 `rows` 一致，无重复 day/site 行；
  `--backfill` 不重复已有行。任务没有工单写入/提交 API，没有可并发提交的写路径；
  并发 HTTP 为只读请求，不在 TASK/AC 验收范围（如实说明，不新增未规定的写接口）。
- **错误路径**：导出匿名/非 staff 403；列表/看板非法参数 400；不存在站点/巡检人 404；
  合法空结果 200。
- 两套实现（汇总表参考解、物化视图第二实现）都运行同一套 26 例并通过；两者列表 API 与
  看板响应逐项相同（`evidence/equivalence.txt`）。

### 4.3 干净初始状态

- 候选仓库 `vivo21/p18956-patrolkit-candidate` @ `dd3497b...`，**68 个跟踪文件**；
  含 TASK/README/SOURCES/LICENSE、manage/pytest/requirements/run、初始 26 文件、
  verifier 8 文件、wheelhouse 18、wheel 构建脚本与调度示例。
- 不含 `solution/`、`alt/`、`evidence/`、`EVIDENCE.md`、`SELF-CHECK.md`、`MANIFEST.sha256`、
  `trajectory.md`、答案补丁/答案分支/凭证/本地作者路径；`scripts/` 仅允许的
  `build_wheelhouse.py` 与 `refresh_summary_cron.example`，其余禁入路径为空
  （`evidence/static-checks.txt`）。
- 候选 verifier 8 文件与初始 26 文件哈希与审阅基线 `daeaf17` 一致；
  候选 `dd3497b` 的干净 clone（68 文件）离线 `run.ps1` 基线
  **22 failed / 4 passed in 301.26s**，见 `evidence/candidate-clone-baseline.txt`。
- 审阅仓库 `review-p18956` 代码/verifier 提交 `daeaf17` 的全新 clone 复验：离线 `run.ps1`
  基线 **22 failed / 4 passed in 392.34s**；应用补丁后磁盘源文件 26 → **34**，参考解
  **26 passed in 390.35s**。原始输出 `evidence/review-clone-baseline.txt`、
  `review-clone-solution.txt`、`review-clone-ledger.txt`；审阅仓库远程不含 `main`，
  候选远程仅 `main`。

### 4.4 确定性

- 固定 `SEED=20261227`、UTC、Django/psycopg/pytest/pytest-django 版本、PostgreSQL 17.6；
  无默认数据库口令；verifier 默认自启动临时 17.6（随机口令、结束即停止），或
  `PG_EXTERNAL=1` 使用外部实例。
- 最终 7 分支矩阵与 6 分支测量全部用自启动临时 PG 17.6 完成；Windows 临时目录 ACL 修复后
  两次自启动均成功（`final9`、`measure2`）。
- 种子计数两个独立库一致（12/5000/200/800000/1200000 及状态分布），见
  `evidence/seed-counts.txt`；离线全量 seed 800000/1200000 in 56.9s。
- 测试无外部网络依赖；离线 wheelhouse 覆盖 CPython 3.13 Windows/Linux 运行与测试依赖。

### 4.5 自述一致性

- `evidence/static-checks.txt`：初始 26、参考/alt 34、verifier 8 文件 26 例、7 个分支 SHA、
  候选 `dd3497b`/68 文件、候选 verifier 与初始源码哈希一致、wheelhouse 18 且校验一致。
- README/EVIDENCE/TASK/SOURCES/SELF-CHECK 的测试数量、SHA、文件清单与 `final9` 原始输出
  交叉核对；最终 `MANIFEST.sha256` 与全新 clone 校验结果见工作台 `selfcheck.md`。
- 旧 LedgerLens 仅作为「已替换的旧交付」历史说明；TASK、候选 README/SOURCES 与初始工程
  不含旧题名称、36 例或旧 commit。

### 4.6 平台字段

- 最终 `delivery.json` 的 `commit_sha` 为 40 位完整 SHA（最终审阅 commit）；
  `candidate_commit_sha` 为 40 位 `dd3497b...`；分支/仓库链接全部指向 GitHub。
- `assets[].kind` 只用允许值（`github_repo`、`report`、`doc`）；不出现 `github_commit`。
- `attachments` 不超过 50、全部钉住最终 commit；`solution_text` < 10000 字符。
- 无 API key、无明文数据库口令、无禁词；内容门禁与链接门禁见 `evidence/` 与任务目录。

### 4.7 竞标承诺对照

见第 1 节逐条表；`bid-original.json` 已保存；题目/领域、技术栈、题包内容、初始 workspace、
参考解、verifier 数量与用例、第二实现、规避样本、来源授权、证据、时间、金额、规模与种子
均已兑现；旧 LedgerLens 已被替换，没有用其它题目或缩水版本顶替。

## 5. 当前未闭环

1. **AC3 人工复核**：`human-review.json`（mode=human）绑定最终审阅 commit 与候选 commit；
   `human-review-confirmation.json` 当前 `confirmed=false`；未确认前不声称 AC3 完成，
   不向平台提交。工作台中的旧工程师记录绑定 `8edc824` 且 `appliedToWorkbenchConfirmation=false`。
2. **独立 AI 审查下一轮未发生**：`review.json` 仍是 round=3 fail（受审 `8edc824`）；
   本轮已修复 D1/D2/D3 并重跑；当前 commit 等待工作台独立审查。
3. 本轮未向平台 `POST solution`，未向审阅仓库推送 `main`；平台最终提交由工作台在
   审查/人工确认后处理。
