# p18956 patrolkit — 审阅包（Django 5.1 + PostgreSQL 17.6 性能优化）

本仓库是 ClawHunt 任务 `p18956` 的**审阅包**，对应当前中标竞标原文承诺的题目：
**设备巡检工单列表与看板性能优化（patrolkit）**。竞标原文保存在工作台任务目录的
`bid-original.json`（`bid_id=178715`，`status=accepted`，`outcome=selected`），
逐条「竞标承诺 → 交付物/文件 → 测试/证据」对照表见 `SELF-CHECK.md` 与工作台 `selfcheck.md`。

> 说明：本任务此前的交付（LedgerLens 应收账款题、36 例、commit `7391a5c`/`09e3293`）
> 是另一道题，与中标竞标原文的设备巡检题、26 例 verifier 不一致。本轮已按竞标原文重建为
> patrolkit 题包；`review.json` 第 2 轮对旧 commit 的 D-E 记录保留为历史，不再代表当前交付。

## 仓库与分支

审阅分支为 `review-p18956`（本仓库没有 `main`）。变体分支：

| 分支 | 代码/verifier commit | 结果 |
|---|---|---|
| `review-p18956` | 基线代码 + 最终 verifier：`a4cc358138902f2ca8ef954b488f6ee98a31ba82` | 基线 22 failed / 4 passed（153.36s） |
| `solution-ref` | `781966ec08669f10d12289a7b35f3f1723e8b768` | 26 passed（182.44s） |
| `alt-ref` | `44ac7d072fb96d2df62945658c48da3d77f67c8c` | 26 passed（139.55s，物化视图第二实现） |
| `evade-1` | `c2f9e912288e7359c76b4ff5b2ab5e642cf688e2` | 22 failed / 4 passed（148.50s，只加缓存，冷查仍 N+1） |
| `evade-2` | `e96d8b170501a1fa73db1127cc02f0f453e9c916` | 4 failed / 22 passed（129.85s，只有 OFFSET，无键集游标） |
| `evade-3` | `46b956b939dc42f7164bfa178a0b11c66cd7f90f` | 2 failed / 24 passed（125.11s，导出全量 list 后再写） |

候选初始 workspace 仓库：
[`vivo21/p18956-patrolkit-candidate`](https://github.com/vivo21/p18956-patrolkit-candidate)
（`main` @ `890cbdd866a2198b40755bfcd5cb8bcdb0457545`，仅初始工程、verifier 与题面/来源文档）。

最终文档/证据 commit 的完整 SHA 记录在工作台 `delivery.json` 与 `selfcheck.md`；
本分支 HEAD 就是该最终交付 commit，`a4cc358` 是它的代码与 verifier 基线提交（文档/证据/修复提交在其之上）。

`review-p18956` 含参考解/第二实现/规避补丁/证据；候选仓库不含参考解、答案补丁、答案分支、
证据文件、本机凭据或本地作者路径。候选仓库与审阅仓库共用的初始工程和 `verifier/`
逐文件哈希一致（见 `evidence/candidate-verifier-hash.txt`）。

## 环境与数据

- Python 3.13.18（uv 安装的 CPython 3.13）。
- PostgreSQL 17.6（本机实例端口 5433；verifier 也可自启动临时 17.6 集群）。
- Django 5.1.15、psycopg 3.3.11、pytest 8.4.2、pytest-django 4.11.1。
- 数据集：`SEED=20261227`，12 站点、5000 设备、200 巡检人、800,000 工单、
  1,200,000 照片记录；全部合成；UTC；时间范围 2025-01-01 至 2025-12-31。
- 离线依赖：`wheelhouse/` 含 CPython 3.13 的 Windows x86_64 与 Linux x86_64 全部运行/测试 wheel（直接依赖与传递依赖），`wheelhouse/SHA256SUMS.txt` 可校验；`scripts/build_wheelhouse.py` 可重建。可选 django-debug-toolbar 不在 wheelhouse 中，verifier 不需要。
- 版本与许可证原始记录见 `evidence/versions.txt`；来源与授权见 `SOURCES.md`。

## 运行

```bash
# 审阅包：默认自动启动临时 PostgreSQL 17.6 集群
./run.sh            # POSIX / Git Bash；自动用 wheelhouse 离线安装
.\run.ps1           # Windows；自动用 wheelhouse 离线安装

# 手动离线安装（不使用网络索引）
python -m pip install --disable-pip-version-check --no-index --find-links wheelhouse -r requirements.txt

# 或使用已有 PostgreSQL 17.6（例如 5433）
export PG_EXTERNAL=1 PGPORT=5433 PGHOST=127.0.0.1 PGUSER=postgres PGPASSWORD="$LOCAL_PG_PASSWORD"
export PGDATABASE=patrolkit_verify
.venv/Scripts/python verifier/run.py     # Windows；POSIX 用 .venv/bin/python
```

verifier 运行前会向测试库写入全量 800,000 工单 / 1,200,000 照片（约 40–50 秒），
然后运行 8 个文件中的 26 例。初始基线 22 failed / 4 passed；正确实现 26 passed。
性能类断言固定 3 次采样（一次预热）：深页与 200k 导出耗时取中位数、导出内存取 3 次最大值；verifier 以 `pytest -s` 输出每次样本与中位数。导出测试通过 `/export/` 的 URL 路由请求，不依赖内部视图函数名；另保留一个等价重命名视图的兼容样本。

## verifier（8 文件，26 例）

| 文件 | 用例数 | 覆盖 |
|---|---:|---|
| `test_list.py` | 6 | 列表查询预算、select_related、照片 SQL 聚合、软删除、同秒排序、空结果 |
| `test_plans.py` | 5 | 站点+状态+日期索引、未完成 partial index、巡检人索引、索引列顺序、ANALYZE 后计划 |
| `test_pagination.py` | 5 | 首页、深页 50,000 行后键集耗时、全页无重复无遗漏、删除行不跳行、末页游标 |
| `test_stats.py` | 5 | 四指标对账、按日按站点、重算幂等、缺日补齐、跨月与 UTC 午夜边界 |
| `test_export.py` | 3 | CSV 行数（含空巡检人）、200k 行内存峰值（3 次最大值）、200k 行流式与时限（3 次中位数）；经 `/export/` URL 路由 |
| `test_regression.py` | 2 | 导出 staff 权限与筛选组合、非法参数 400/404 |

## 关键实测（800,000 工单 / 1,200,000 照片）

| 场景 | 基线 | 参考实现 |
|---|---|---|
| 列表页 `/workorders/?page_size=20` | 79 条 SQL，逐行查询 | 2 条 SQL |
| 列表 API（站点+状态+日期） | 80 条 SQL | 2 条 SQL，使用 `(site_id,status,created_at)` 复合索引 |
| 未完成状态筛选 | 80 条 SQL，全表扫描/排序 | 2 条 SQL，使用未完成 partial index |
| 深页 50,000 行后 | 81 条 SQL，OFFSET 50000，外部排序 | 2 条 SQL，无 OFFSET，键集索引约 64 ms |
| 看板（已刷新汇总） | 4 条全表聚合，约 292 ms | 1 条 SQL 读汇总，约 1.7 ms，不扫描工单表 |
| 导出 200,402 行 | 非流式，峰值 494.72 MiB | 流式，峰值 70.81 MiB，6.85 s |

原始 pytest 输出、测量 JSON（含 EXPLAIN (ANALYZE, BUFFERS)）与基线报告见 `EVIDENCE.md`
和 `evidence/`。

## 第 3 轮审查缺陷的修复（本轮）

- **导出测试内部函数依赖**：`test_export.py` 改为 `resolve("/export/")` + `RequestFactory`
  通过 URL 路由请求；`scripts/measure_patrol.py` 同步改走 `/export/`；不再 import
  `patrol.views` 或调用 `views.export_orders`。新增 `rename-ref` 分支（把
  `export_orders` 等价重命名为 `export_csv` 并同步 URL）作为兼容回归样本。
- **离线 wheelhouse**：交付 `wheelhouse/` 18 个 wheel（Django 5.1.15、psycopg[binary] 3.3.11、
  pytest 8.4.2、pytest-django 4.11.1 与传递依赖；CPython 3.13 win_amd64 + manylinux x86_64），
  以及 `wheelhouse/SHA256SUMS.txt`、`scripts/build_wheelhouse.py`；`run.sh`/`run.ps1`
  改为 `--no-index --find-links wheelhouse`，TASK/README/候选包同步。
- **多次采样取中位数**：深页与 200k 导出计时各 3 次采样取中位数，导出内存取 3 次最大值；
  verifier 与测量脚本同一方法，原始样本与中位数输出到 `evidence/`。
- 同时补充：物化视图的外部定时调度示例（`scripts/refresh_summary_cron.example`）、
  两实现列表/看板数值显式对比（`evidence/equivalence.txt`）、平台 v0 bids 不返回
  `scope_details` 的接口限制记录。

上述修复的最终矩阵、离线安装/运行、采样与等价性原始证据见 `EVIDENCE.md` 与 `evidence/`。

## 竞标 AC2 追加交付物（不改变 12 项清单）

- `wheelhouse/`：18 个 wheel（CPython 3.13；Windows x86_64 + Linux x86_64；17.2 MB）；
  `wheelhouse/SHA256SUMS.txt`、`wheelhouse/README.md`；
- `scripts/build_wheelhouse.py`：可复现的离线构建脚本；
- `run.sh`/`run.ps1`、`TASK.md`、候选包：离线安装与验证说明；
- `evidence/offline-*.txt`：断网/无索引全新 venv 的 pip install、migrate、seed_patrol、
  run.ps1/run.sh 原始输出。

## 竞标承诺的 12 项交付物

| # | 竞标承诺 | 文件/位置 |
|---:|---|---|
| 1 | TASK.md | `TASK.md` |
| 2 | trajectory.md（2 轮：定位与基线、索引分页统计与导出） | `trajectory.md` |
| 3 | patrolkit 初始 26 源文件 | `patrolkit/` + `patrol/`（初始，26 文件） |
| 4 | 参考解 34 源文件 | `solution-ref` 分支 / `solution/fix.patch`（26+8） |
| 5 | 迁移与 seed 命令 | `patrol/migrations/0001_initial.py`、`patrol/management/commands/seed_patrol.py` |
| 6 | EXPLAIN 基线报告 | `evidence/explain-baseline.txt`、`evidence/measure-baseline.json` |
| 7 | solution/fix.patch | `solution/fix.patch`（apply-check 0；应用后 26 文件→34 文件） |
| 8 | verifier 8 文件 26 例 | `verifier/`（见上表） |
| 9 | run.sh | `run.sh` / `run.ps1` |
| 10 | SOURCES.md | `SOURCES.md`、`LICENSE` |
| 11 | EVIDENCE.md | `EVIDENCE.md`、`evidence/` |
| 12 | MANIFEST.sha256 | `MANIFEST.sha256`、`scripts/verify_manifest.py` |

另有第二实现 `alt/fix.patch`（物化视图）、规避补丁 `evidence/evasion/evade-*.patch`、
`evidence/` 下的原始运行输出。

## 人工复核与验收边界

平台 AC3 明确要求「verifier 由工程师独立设计复核」。本包提供可自动核验的代码、测试、
EXPLAIN、内存/耗时与证据，但**不伪造工程师复核或签字**。`human-review.json`（mode=human）
绑定最终审阅 commit 与候选 commit，等待工作台流程；当前 `human-review-confirmation.json`
为 `confirmed=false`（原因：旧版人工确认发生在 AI 审查通过之前）。独立 AI 审查尚未对本次
patrolkit 新交付给出结论，本包不声称 AC3 已完成，也不向平台提交 solution。

## 许可说明

本包原创代码与文档使用 MIT（`LICENSE`）。第三方许可证如实列在 `SOURCES.md`：
Django BSD-3-Clause、pytest MIT、pytest-django BSD-3-Clause、psycopg **LGPL-3.0-only**
（竞标原文概括为 BSD/MIT，实际安装元数据为 LGPL-3.0-only，已如实更正）。
