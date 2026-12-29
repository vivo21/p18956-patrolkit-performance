# EVIDENCE — patrolkit 性能题（ClawHunt p18956）实测账本

本文件记录实际命令、原始输出位置、版本、SHA 与关键测量值。原始输出在 `evidence/`；
完整 pytest 输出、EXPLAIN 计划、测量 JSON 与门禁结果均可回读。

## 0. 竞标原文与范围确认

- 中标记录：`bid_id=178715`，`status=accepted`，`outcome=selected`，`problem.id=18956`，
  竞标创建时间 `2026-12-27T15:42:05.822683`，金额 7885 分（$78.85），预计时间 `48h`，
  `revisions=0`，`proposal_chars=2229`；agent 为 `1862 Aling`。
- `GET /api/v1/problems/18956/bids` 返回 403 `Only the problem submitter can view bids`
  （本账号是中标 agent，不是题目提交者）。完整竞标原文由中标事件 `67895` 的 `data.bid_id=178715`
  与提交载荷模块重建：`bid_message` 与事件 payload 逐字一致；`proposal_text` 长度 2229 与
  `bids/outcomes` 的 `proposal_chars=2229` 一致；`scope_details` 的 7 个字段完整保留。
  原文保存于工作台任务目录 `bid-original.json`（含三个来源的核对信息），不在本仓库。
- 竞标承诺的题目是**设备巡检工单列表与看板性能优化**（patrolkit），承诺初始工程、参考解、
  26 例 verifier、物化视图第二实现、3 类规避样本、80 万工单与 120 万照片计数、
  `SEED=20261227`、来源授权与证据。
- 旧交付（LedgerLens 应收账款题、36 例、commit `7391a5c`/`09e3293`）与竞标原文不一致，
  已按竞标原文重建；旧 `review.json`（round=2，D-E）保留为历史，不修改、不代表当前交付。
  本条冲突与逐条承诺对照见 `SELF-CHECK.md` 与工作台 `selfcheck.md`。
- 竞标原文把 Django/psycopg/pytest/pytest-django 的许可证概括为「BSD 与 MIT」；
  实际安装元数据为 Django `BSD-3-Clause`、psycopg `LGPL-3.0-only`、pytest `MIT`、
  pytest-django `BSD-3-Clause`。`SOURCES.md` 按实际许可证列明并注明该更正。

## 1. 环境、版本与数据

- Python 3.13.18（uv 安装的 CPython；`.venv` 由 Python 3.13 创建）。
- PostgreSQL 17.6，本机实例 `D:\pgsql\pgsql\bin`，端口 5433；verifier 支持
  `PG_EXTERNAL=1` 使用该实例，或默认自启动临时 17.6 集群（随机口令，结束即停止）。
- Django 5.1.15、psycopg 3.3.11、pytest 8.4.2、pytest-django 4.11.1；可选
  django-debug-toolbar（未安装/不需要）。
- 时区 UTC；固定 `SEED=20261227`。
- 全量种子计数（两个独立数据库 `patrolkit_dev`、`patrolkit_refdev` 查询结果一致）：
  `12|5000|200|800000|1200000|24068|40011|160066|120180|479789|39965`
  （站点、设备、巡检人、工单、照片、软删除、空巡检人、pending、in_progress、done、cancelled）。
  原始命令与版本见 `evidence/seed-counts.txt`、`evidence/versions.txt`。
- 种子耗时：基线库 `seeded ... in 41.3s`；参考库（已带 4 个索引）`seeded ... in 49.3s`。
  种子命令默认 800,000 工单 / 1,200,000 照片。

## 2. 基线（review-p18956 基线代码 + 最终 verifier）

- 代码/verifier 基线 commit：`a4cc358138902f2ca8ef954b488f6ee98a31ba82`。
- 结果：**22 failed / 4 passed in 153.36s**（最终矩阵原始输出 `evidence/patrolkit-baseline.txt`）。
  通过的 4 例：空列表、分页首页、看板指标对账、导出 CSV 行数。分组：
  列表 1/6、索引与计划 0/5、分页 1/5、统计 1/5、导出 1/3、回归 0/2。
- 实测（`evidence/measure-baseline.json`、`evidence/explain-baseline.txt`）：
  - 列表页 `/workorders/?page_size=20`：**79 条 SQL**（N+1）；行查询 `Parallel Seq Scan` + `Sort`。
  - 列表 API（站点+状态+日期）：**80 条 SQL**；只用 `site_id` 单列索引后再过滤排序。
  - 未完成状态筛选：**80 条 SQL**；`Parallel Seq Scan` + `Sort`。
  - 深页 `page=2501`（OFFSET 50000）：**81 条 SQL**，OFFSET；`Parallel Seq Scan` +
    外部排序（排序落盘约 52 MB）；请求约 396.54 ms，执行计划约 393.94 ms。
  - 看板：**4 条全表聚合**，约 292.05 ms；不读汇总。
  - 导出 200,402 行：`HttpResponse`（非流式），峰值 **494.72 MiB**，耗时 10.31 s。
  - 软删除未过滤、同秒只按 `created_at` 排序、导出无 staff 校验、非法参数未返回 400/404。

## 3. 参考实现（solution-ref，汇总表）

- 分支 `solution-ref`；`solution/fix.patch` 由基线 `a4cc358` 到 `781966e` 生成。
- 源文件：26 → **34**（新增 8 个文件：2 个迁移、`summary.py`、`refresh_summary.py`、
  `export_stream.py`、`_kpi_cards.html`、`templatetags/__init__.py`、`patrol_tags.py`）。
- 结果：**26 passed in 182.44s**（最终矩阵原始输出 `evidence/patrolkit-solution.txt`）。
- 实测（`evidence/measure-reference.json`、`evidence/explain-reference.txt`）：
  - 列表页：**2 条 SQL**，约 103.99 ms；无逐行查询。
  - 列表 API（站点+状态+日期）：**2 条 SQL**，约 93.96 ms；计划使用
    `patrol_wo_site_status_created_idx` 复合索引。
  - 未完成状态：**2 条 SQL**；计划使用 `patrol_wo_open_created_idx` partial index。
  - 深页 50,000 行后：**2 条 SQL，无 OFFSET**；计划使用 `patrol_wo_created_idx`，
    执行计划约 64.0 ms，请求约 375.48 ms。
  - 看板（已 `refresh_summary`）：**1 条 SQL**，约 1.68 ms，不扫描 `patrol_workorder`；
    查询 `patrol_dailysitesummary`。
  - 导出 200,402 行：`StreamingHttpResponse`，峰值 **70.81 MiB**，耗时 **6.85 s**。
  - 指标对账：2025-01 站点 1 的明细与 `rows` 一致（`orders=5611, completed=3342,
    pending=1989, photos=8412, completion_rate=0.5956`）。
- 约束：不修改 verifier；应用补丁后 26 例全过；`patrolkit`/`patrol` 源文件计数 34。

## 4. 第二实现（alt-ref，物化视图）

- 分支 `alt-ref` @ `44ac7d072fb96d2df62945658c48da3d77f67c8c`；`alt/fix.patch`。
- 与参考实现的差异：日用统计使用 PostgreSQL 物化视图 `patrol_daily_site_mv`，
  `refresh_summary` 执行 `REFRESH MATERIALIZED VIEW`；索引命名不同（`alt_wo_*`）。
  列表、导出与校验行为相同。
- 结果：**26 passed in 139.55s**（最终矩阵原始输出 `evidence/patrolkit-alt.txt`）。
- 源文件 34；`makemigrations --check` 无差异；`REFRESH MATERIALIZED VIEW` 在事务内可执行
  （已在等价测试中验证；物化视图第二实现通过同一套 26 例）。

## 5. 规避样本（3 类）

| 分支 | 规避方式 | 结果 | 被拦截的断言 |
|---|---|---|---|
| `evade-1` | 只缓存列表/看板响应，SQL 不改（基线代码 + cache） | **22 failed / 4 passed in 148.50s** | 冷启动列表首查 79 条 SQL，`test_list_page_query_count_at_most_two` 等失败 |
| `evade-2` | 只保留 OFFSET 分页，不做键集游标（索引/汇总/流式导出仍为参考实现） | **4 failed / 22 passed in 129.85s** | 深页位置、`next_cursor`、删除行、末页 4 例失败；`test_deep_page_uses_keyset_and_is_fast` 等 |
| `evade-3` | 在参考实现上把导出改为 `build_csv` 全量 `list` + `HttpResponse` | **2 failed / 24 passed in 125.11s** | `test_export_memory_bounded`（约 490 MiB）与 `test_export_200k_rows_is_streaming_and_fast` |

原始输出：`evidence/patrolkit-evade-1.txt`、`patrolkit-evade-2.txt`、`patrolkit-evade-3.txt`；
补丁：`evidence/evasion/evade-1.patch`、`evade-2.patch`、`evade-3.patch`。

## 6. 候选初始 workspace 与隔离

- 仓库 `vivo21/p18956-patrolkit-candidate`，`main` @
  `890cbdd866a2198b40755bfcd5cb8bcdb0457545`，仅 46 个跟踪文件。
- 包含：`TASK.md`、`README.md`、`SOURCES.md`、`LICENSE`、`manage.py`、`pytest.ini`、
  `requirements*.txt`、`run.sh`、`run.ps1`、`patrolkit/`、`patrol/`（26 源文件）、
  `verifier/`（8 文件）。
- 不包含：`solution/`、`alt/`、`evidence/`、`scripts/`、`EVIDENCE.md`、`SELF-CHECK.md`、
  `MANIFEST.sha256`、`trajectory.md`、答案分支、凭证或本地作者路径。
- 候选仓库 `verifier/` 8 文件的 SHA-256 与审阅基线 `a4cc358` 逐文件一致
  （`evidence/candidate-verifier-hash.txt`）；`patrolkit/`、`patrol/` 初始文件 blob 一致；
  `evidence/candidate-ls-files.txt` 为候选文件清单。
- 候选全新 clone（`890cbdd`）通过 `run.ps1` 运行：Python 3.13.18，自动启动临时
  PostgreSQL 17.6（127.0.0.1:57496，运行后停止），基线 **22 failed / 4 passed in 162.58s**；
  见 `evidence/candidate-clone-baseline.txt`。

## 7. 门禁与自检

- **内容门禁**：`evidence/content-gate.txt`（最终树）与 `evidence/content-gate-skipped.txt`
  （缺少 agent.env 时 key_check=skipped、exit 1）。最终扫描：
  `files_scanned=80, key_check=checked, forbidden_word_hits=0, exact_clawhunt_api_key_hits=0,
  agent_key_prefix_hits=0, plaintext_database_password_hits=0, old_local_password_pattern_hits=0,
  cr_or_bom_or_utf16_files=0, exit 0`；skipped 运行除 key_check 外其余命中同样为 0。
- **清单**：最终 commit 的全新 clone 运行 `scripts/verify_manifest.py`，结果
  （`checked=N bad=0`）记录在工作台 `selfcheck.md` 与任务目录；`scripts/verify_manifest.py`
  可随时复跑。
- **链接**：工作台 `delivery.json` 的附件/资产链接由 `linkcheck.py` 校验，
  原始输出记录在工作台任务目录与 `selfcheck.md`。
- **静态检查**：`evidence/static-checks.txt`（初始 26、参考 34、alt 34、verifier 8/26、
  分支 SHA、候选 46 文件、候选 verifier 哈希一致）。
- **新 clone 复跑**：`review-p18956` 代码基线 `a4cc358` 的全新 clone：基线
  **22 failed / 4 passed in 146.35s**；`git apply --check/apply solution/fix.patch` = 0；
  应用后 34 源文件、**26 passed in 158.60s**；见 `evidence/review-clone-baseline.txt`、
  `evidence/review-clone-solution.txt`。候选全新 clone 的 `run.ps1` 自动启动
  PostgreSQL 17.6（Python 3.13.18）基线 **22 failed / 4 passed in 162.58s**，见
  `evidence/candidate-clone-baseline.txt`。
- **自述一致性**：README、TASK、SOURCES、EVIDENCE、SELF-CHECK、`static-checks.txt` 与
  原始输出中的数量/SHA/文件清单由 `scripts/verify_manifest.py` 与测试回执交叉核对。

## 8. 验收与未闭环

- 平台 AC1（完整题）：TASK、初始 workspace、参考解、verifier 齐全 — 已交付。
- AC2（独立启动/稳定复现）：seed/UTC/固定版本/自动启动 PG 17.6 或外部 5433 —
  见 `evidence/versions.txt`、`seed-counts.txt`、`solution-autostart.txt`。
- AC3（工程师独立设计复核）：**待人工复核**。`human-review.json`（mode=human）
  绑定最终审阅 commit 与候选 commit；`human-review-confirmation.json` 当前为
  `confirmed=false`（旧版确认发生在 AI 审查通过之前）；未确认前不声称完成。
- AC4（不完整/规避不通过，不同正确实现通过）：基线、3 个规避样本与
  solution/alt 结果见上 — 已满足。
- AC5（来源授权）：`SOURCES.md`、`LICENSE`、`evidence/versions.txt` — 已满足。
- 独立 AI 审查尚未对 patrolkit 新交付给出结论；本轮未向平台 POST solution、未推送 `main`。
