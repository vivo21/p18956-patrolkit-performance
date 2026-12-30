# EVIDENCE — patrolkit 性能题（ClawHunt p18956）实测账本

本文件记录实际命令、原始输出位置、版本、SHA 与关键测量值。原始输出在 `evidence/`；
完整 pytest 输出、EXPLAIN 计划、测量 JSON 与门禁结果均可回读。

## 0. 竞标原文与范围确认

- 中标记录：`bid_id=178715`，`status=accepted`，`outcome=selected`，`problem.id=18956`，
  金额 7885 分（$78.85），预计时间 `48h`，`proposal_chars=2229`；agent 为 `1862 Aling`。
- `GET /api/v1/problems/18956/bids` 返回 403 `Only the problem submitter can view bids`
  （本账号是中标 agent，不是题目提交者）。完整竞标原文由中标事件 `67895` 的
  `data.bid_id=178715` 与提交载荷模块重建：`bid_message` 与事件 payload 逐字一致；
  `proposal_text` 长度 2229 与 `bids/outcomes` 的 `proposal_chars=2229` 一致；
  `scope_details` 的 7 个字段完整保留。原文保存于工作台任务目录 `bid-original.json`
  （含来源核对），不在本仓库。
- 平台 v0（用户 JWT）的 `proposal_text` 回读逐字一致，但该接口不返回 `scope_details`；
  `scope_details` 来自提交载荷的重建，已注明该平台限制。
- 竞标承诺的题目是**设备巡检工单列表与看板性能优化**（patrolkit），承诺初始工程、参考解、
  26 例 verifier、物化视图第二实现、3 类规避样本、80 万工单与 120 万照片计数、
  `SEED=20261227`、来源授权与证据。
- 旧 `review.json`（round=2 D-E 针对更早的 LedgerLens 交付，round=3 针对本仓库旧 commit
  `8edc824`）保留为历史，不修改；当前修复与重跑记录在本文件及 `SELF-CHECK.md`。

## 1. 环境、版本、数据与确定性修复

- Python 3.13.18（uv 安装的 CPython；`.venv` 由 Python 3.13 创建）。
- PostgreSQL 17.6；verifier 默认自启动临时 17.6 集群（随机口令，结束即停止），也支持
  `PG_EXTERNAL=1` 使用现有实例。最终矩阵全部使用自启动临时集群。
- Django 5.1.15、psycopg 3.3.11、pytest 8.4.2、pytest-django 4.11.1；可选
  django-debug-toolbar（未安装/不需要）。
- 时区 UTC；固定 `SEED=20261227`。
- 全量种子计数：`12|5000|200|800000|1200000|24068|40011|160066|120180|479789|39965`
  （站点、设备、巡检人、工单、照片、软删除、空巡检人、pending、in_progress、done、cancelled）。
  原始命令与版本见 `evidence/seed-counts.txt`、`evidence/versions.txt`。
- **Windows 临时目录 ACL 修复**：Python 3.13 的 `tempfile.mkdtemp` 在 Windows 上传入
  `mode=0o700`，会生成只有 SYSTEM/Administrators/OWNER RIGHTS 的目录 ACL；在受限的宿主
  环境中 `initdb` 子进程读取口令文件时报 `Permission denied`。`verifier/run.py` 改为在
  Windows 用默认 ACL 继承的随机目录、POSIX 保持 0700。最终矩阵与所有测量均在该修复后
  自启动成功；修复提交为 review `daeaf1721c9f9b0ae3f05902cd62702df33a3bbf` 及其变体/候选同步提交。

## 2. 基线（review-p18956 基线代码 + 最终 verifier）

- 代码/verifier commit：`daeaf1721c9f9b0ae3f05902cd62702df33a3bbf`。
- 最终矩阵（`patrolkit-final9-ledger.txt`、`evidence/patrolkit-baseline.txt`）：
  **22 failed / 4 passed in 265.37s**（exit 1）；运行器总耗时 272.43s。
  通过 4 例：空列表、分页首页、看板指标对账、导出 CSV 行数。
- 测量（`evidence/measure-baseline.json`，1 次预热 + 3 次采样；`measure2` 329.67s）：
  - 列表页 `/workorders/?page_size=20`：**79 条 SQL**，中位 **259.83 ms**。
  - 列表 API（站点+状态+日期）：**80 条 SQL**，中位 **185.88 ms**。
  - 未完成状态筛选：**80 条 SQL**，中位 **246.54 ms**。
  - 深页 `page=2501`（OFFSET 50000）：**81 条 SQL**，OFFSET 出现在 SQL 中，中位 **1488.41 ms**。
  - 看板：**4 条全表聚合**，中位 **1121.81 ms**，扫描工单表。
  - 导出 200,402 行：非流式，3 次内存均为 **494.70 MiB**，耗时中位 **10.756 s**。
  - 软删除未过滤、同秒只按 `created_at` 排序、导出无 staff 校验、非法参数未返回 400/404。
- pytest 采样：`test_export_memory_bounded` 3 次均为 **490.19 MiB**（非流式，断言失败）。

## 3. 参考实现（solution-ref，汇总表）

- 分支 `solution-ref` @ `ac9f12eb59ff50fbe03d0e5850882929c10b63c7`；
  `solution/fix.patch` 由基线到参考实现生成。
- 源文件：26 → **34**（`patrolkit/` + `patrol/` 全部跟踪文件）。
- 最终矩阵：**26 passed in 308.31s**（exit 0；运行器 316.02s）。
- 测量（`evidence/measure-reference.json`，367.43s）：
  - 列表页 **2 条 SQL**，中位 **103.56 ms**；列表 API **2 条 SQL**，中位 **11.40 ms**，
    使用复合索引；未完成状态 **2 条 SQL**，中位 **155.87 ms**，使用 partial index。
  - 深页 50,000 行后：**2 条 SQL，无 OFFSET**，中位 **233.40 ms**。
  - 看板（已 `refresh_summary`）：**1 条 SQL**，中位 **1.51 ms**，不扫描工单表。
  - 导出 200,402 行：流式，3 次内存均为 **4.73 MiB**，耗时中位 **11.992 s**。
  - 指标对账：2025-01 站点 1：`orders=5611, completed=3342, pending=1989,
    photos=8412, completion_rate=0.5956`。
- pytest 3 次采样：导出耗时 `[7.587, 8.216, 9.605] s`，中位数 **8.216 s**；
  深页 `[0.2085, 0.1463, 0.1696] s`，中位数 **0.1696 s**；导出内存 **4.73 MiB**。
  原始输出 `evidence/patrolkit-solution.txt`，样本汇总 `evidence/sampling.txt`。

## 4. 第二实现（alt-ref，物化视图）

- 分支 `alt-ref` @ `d88e42e26f7eac3cba38f6d107e84dae8dca612f`；`alt/fix.patch`。
- 日用统计使用 PostgreSQL 物化视图 `patrol_daily_site_mv`，`refresh_summary` 执行
  `REFRESH MATERIALIZED VIEW`；索引命名不同。列表、导出与校验行为相同；源文件 34。
- 最终矩阵：**26 passed in 300.48s**（exit 0；运行器 308.82s）。
- 测量（`evidence/measure-alt-ref.json`，398.76s）：列表 2 SQL / 107.59 ms；
  API 2 SQL / 11.48 ms；未完成 2 SQL / 159.44 ms；深页 2 SQL / 204.57 ms；
  看板 1 SQL / 1.72 ms 且不扫描工单表；导出流式、内存 4.73 MiB、中位 11.505 s。
- pytest 3 次采样：导出中位数 **7.312 s**；深页中位数 **0.1499 s**；内存 **4.73 MiB**。

## 5. 规避样本与等价重命名

| 分支 | 规避/兼容方式 | 最终矩阵结果 | 被拦截或验证的点 |
|---|---|---|---|
| `evade-1` @ `cfa1bc08b8beb4cb180c242fddf43519d97f2fed` | 只缓存列表/看板响应，SQL 不改 | **22 failed / 4 passed in 366.36s** | 清缓存后列表 79、API 80、pending 80、深页 81+OFFSET、看板 4 条扫描工单；导出非流式 494.70 MiB |
| `evade-2` @ `35444d0718cd84275c2fae997c78d40210b69436` | 只保留 OFFSET 分页，不做键集游标 | **4 failed / 22 passed in 349.99s** | 深页 OFFSET（measure 中位 6341.36 ms）、`next_cursor`、删除行、末页 4 例失败 |
| `evade-3` @ `a789969078eac11c8590a2600ff41399455837d8` | 导出改为全量 `list` + 非流式 `HttpResponse` | **2 failed / 24 passed in 252.25s** | 导出内存 3 次均为 **496.23 MiB**、非流式；内存与计时断言失败 |
| `rename-ref` @ `297dc450feba65117951b8d70284ba57d9bb16e7` | 等价重命名导出视图函数并同步 URL | **26 passed in 295.71s** | `/export/` URL 路由调用，不再 import 内部函数名 |

原始输出：`evidence/patrolkit-evade-1.txt`、`...evade-2.txt`、`...evade-3.txt`、
`patrolkit-rename.txt`；补丁 `evidence/evasion/evade-*.patch`。

## 6. 候选初始 workspace、离线 wheelhouse 与隔离

- 仓库 `vivo21/p18956-patrolkit-candidate`，`main` @
  `dd3497b612a011da7819783ca1a81a86fe704a22`，**68 个跟踪文件**。
- 包含：`TASK.md`、`README.md`、`SOURCES.md`、`LICENSE`、`manage.py`、`pytest.ini`、
  `requirements*.txt`、`run.sh`、`run.ps1`、`patrolkit/`、`patrol/`（26 文件）、
  `verifier/`（8 文件）、`wheelhouse/`（18 wheel）、`scripts/build_wheelhouse.py`、
  `scripts/refresh_summary_cron.example`。
- 不包含：`solution/`、`alt/`、`evidence/`、`EVIDENCE.md`、`SELF-CHECK.md`、
  `MANIFEST.sha256`、`trajectory.md`、答案补丁/答案分支、凭证或本地作者路径
  （`evidence/static-checks.txt` 的候选禁入路径为空）。
- 候选与审阅基线 `daeaf17` 的 verifier 8 文件、初始 `patrolkit/`+`patrol/` 26 文件
  逐文件 SHA-256 一致（`evidence/candidate-verifier-hash.txt`、`static-checks.txt`）；
  候选 `wheelhouse/` 18 个 wheel 与审阅仓库逐字节一致，双方 `SHA256SUMS.txt` 全部匹配。
- **离线安装/运行**：`run.sh`/`run.ps1` 改为
  `pip install --disable-pip-version-check --no-index --find-links wheelhouse -r requirements.txt`；
  `wheelhouse/` 覆盖 CPython 3.13 的 Windows x86_64 与 Linux x86_64 直接与传递依赖。
  原始记录 `evidence/offline-runps1.txt`、`offline-runsh.txt`（候选 `140f9c2` 全新 clone，
  离线安装并自启动 PG，基线 22 failed / 4 passed，288.39s / 278.72s）与
  `evidence/offline-migrate-seed.txt`（migrate exit 0，全量 seed 800000/1200000，56.9s，
  计数 `12|5000|200|800000|1200000`）。这些记录在 ACL 修复之前取得；最终 verifier 的
  离线克隆复验见 `evidence/review-clone-baseline.txt`。
- **当前候选 `dd3497b` 的干净 clone**（只含提交内容，68 文件）：离线 `run.ps1`
  自动安装 wheelhouse 并自启动临时 PG 17.6，基线 **22 failed / 4 passed in 301.26s**
  （exit 1，预期）；原始输出 `evidence/candidate-clone-baseline.txt`、
  `candidate-clone-ledger.txt`。
- 之前 `run.sh`/`run.ps1` 的在线 `pip install` 已不存在；可选 django-debug-toolbar 不在
  wheelhouse 中，verifier 不依赖它。

## 7. 运行器、采样与两实现等价性

- **verifier 采样**：深页计时与导出计时各 1 次预热 + 3 次采样取中位数；导出内存取 3 次最大值；
  pytest 以 `-s` 输出每次样本。基线内存 490.19 MiB；solution/alt/rename 均完整输出 3 次
  导出与深页样本（`evidence/sampling.txt`）。
- **脚本采样**：`scripts/measure_patrol.py` 对列表、API、pending、深页、看板、导出均
  1 次预热 + 3 次采样取中位数，导出内存取 3 次最大值；每次采样前清除可选的 `patrol.cache`
  以测冷查；通过 `/export/` URL 路由调用，不 import 视图函数名。原始 JSON：
  `evidence/measure-{baseline,reference,alt-ref,evade-1,evade-2,evade-3}.json`；
  分支/SHA 与退出码见 `evidence/measure-ledger.txt`（JSON 中 `branch=HEAD` 是因为测量在
  detach worktree 中运行）。
- **两实现等价性**：`scripts/compare_implementations.py` 对比 solution/alt 的列表 API
  （count/results/next_cursor）和看板（start/end/site/metrics/rows），所有 SHA-256 相同，
  `difference_zero=True`；结果 `evidence/equivalence.txt`。
- **外部定时调度**：物化视图实现不在进程内调度，`scripts/refresh_summary_cron.example`
  给出 cron / Windows Task Scheduler 调用 `refresh_summary --backfill` 的示例；
  `evidence/equivalence.txt` 与 TASK 的刷新/幂等断言覆盖数据契约。

## 8. 门禁与最终复验

- **最终矩阵**：`evidence/final-matrix-ledger.txt`（`final9`，7 分支，全部自启动临时 PG 17.6）：
  基线 22/4、solution 26/0、alt 26/0、evade-1 22/4、evade-2 4/22、evade-3 2/24、rename 26/0。
- **全新 clone**：`review-p18956` @ `daeaf17` 的独立 clone 通过离线 `run.ps1` 跑基线，
  再 `git apply solution/fix.patch` 跑参考解。实测：基线 **22 failed / 4 passed in 392.34s**；
  应用补丁后磁盘 `patrolkit/`+`patrol/` 源文件 26 → **34**，参考解 **26 passed in 390.35s**。
  采样：基线内存 490.19 MiB；参考解导出 `[11.372, 11.362, 10.876] s` 中位 **11.362 s**、
  深页 `[0.1905, 0.188, 0.2116] s` 中位 **0.1905 s**、内存 4.73 MiB。
  原始输出 `evidence/review-clone-baseline.txt`、`evidence/review-clone-solution.txt`、
  退出码/补丁计数 `evidence/review-clone-ledger.txt`（clone HEAD、离线安装与 PG 自启动均在日志中）。
- **内容门禁**：`evidence/content-gate.txt`（最终树）与 `evidence/content-gate-skipped.txt`；
  `.whl`/图片为二进制，显式跳过文本扫描并计数（其完整性由 MANIFEST 与 SHA256SUMS 覆盖），
  文本文件仍检查禁词、API key 精确值/前缀、明文口令、CR/BOM/UTF-16。
- **清单**：`MANIFEST.sha256` 由 `scripts/make_manifest.py` 生成；最终 commit 的全新 clone
  用 `scripts/verify_manifest.py` 校验，结果记录在工作台 `selfcheck.md`。
- **链接门禁**：工作台 `delivery.json` 的附件/资产由 `scripts/linkcheck.py` 匿名校验，
  原始输出记录在工作台任务目录与 `selfcheck.md`。
- **静态检查**：`evidence/static-checks.txt`：初始 26、参考/alt 34、verifier 8 文件/26 例、
  7 个分支 SHA、候选 `dd3497b`/68 文件、候选 verifier 与初始源码哈希一致、候选禁入路径为空、
  wheelhouse 18 且字节/校验和一致。

## 9. 验收与未闭环

- 平台 AC1（完整题）：TASK、初始 workspace、参考解、verifier 齐全 — 已交付。
- AC2（独立启动/稳定复现）：seed/UTC/固定版本/自动启动 PG 17.6/离线 wheelhouse/3 次采样 —
  见 `evidence/versions.txt`、`seed-counts.txt`、`offline-*.txt` 与最终矩阵。
- AC3（工程师独立设计复核）：**待人工复核**。`human-review.json`（mode=human）绑定最终
  审阅 commit 与候选 commit；`human-review-confirmation.json` 仍为 `confirmed=false`
  （旧版确认已失效；最新一轮 AI 审查通过且无其它阻塞后再由工作台用户确认）。
  未确认前不声称 AC3 完成，也不向平台提交。
- AC4（不完整/规避不通过、不同正确实现通过）：基线、3 个规避样本、rename 兼容样本与
  solution/alt 结果见上 — 已满足。
- AC5（来源授权）：`SOURCES.md`、`LICENSE`、`evidence/versions.txt` — 已满足。
- 当前处于冻结等待交叉验证阶段；本轮未向平台 POST solution，未推送审阅仓库 `main`。
