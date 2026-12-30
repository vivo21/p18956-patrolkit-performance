# 设备巡检工单列表与看板性能优化（patrolkit）

## 1. 任务背景

`patrolkit` 是一个设备巡检工单系统。站点、设备、巡检人与工单按常见业务关系建模：
一个站点有多台设备与多名巡检人，一名巡检人可以处理多条工单，一条工单有一条或多条照片记录。

当前实现可以正确展示小数据量下的页面，但在 80 万条工单、120 万条照片记录的生产规模数据上，
列表首屏、深页翻页、看板统计与 CSV 导出都出现明显问题。初始工程的默认行为是：

- 列表页与 JSON 列表接口使用 OFFSET 分页，并在 Python 中逐行读取站点名、设备名、巡检人名与照片数，
  形成 N+1 查询；20 条一页的列表页实测约 79 条 SQL，列表 API 约 80 条 SQL。
- 工单表只有主键与外键自带的单列索引；按站点 + 状态 + 创建时间、按巡检人 + 创建时间筛选时
  没有匹配的复合索引，未完成工单也没有部分索引，大表查询会走全表扫描或并行全表扫描并排序。
- 看板四个指标分别执行一次全表聚合；没有按日按站点的汇总结构，也没有汇总重算/补齐命令。
- 导出接口把 20 万条工单一次性读入内存后拼接 CSV，返回普通 `HttpResponse`；
  实测导出 200,402 行峰值约 494.72 MiB，且响应不是流式的。
- 列表没有过滤 `is_deleted`，同秒创建的工单只按 `created_at` 排序，参数校验与导出权限也不完整。

上述数字来自本机 PostgreSQL 17.6、Python 3.13.18、800,000 工单 / 1,200,000 照片的实测基线；
基线 verifier 为 22 failed / 4 passed（26 例中通过 4 例）。

## 2. 环境与数据

- Python 3.13（本包验证环境为 3.13.18）。
- PostgreSQL 17.6，默认应用端口 5433。没有默认数据库口令；通过 `PGPASSWORD` 环境变量提供。
- Django 5.1.15、psycopg 3.3.11、pytest 8.4.2、pytest-django 4.11.1。
- 可选调试工具：django-debug-toolbar（`requirements-optional.txt`；verifier 不依赖它）。
- 时区固定 UTC（`TIME_ZONE = "UTC"`，`USE_TZ = True`）。
- 数据集：`python manage.py seed_patrol` 默认生成 12 个站点、5000 台设备、200 名巡检人、
  800,000 条工单、1,200,000 条照片记录，固定 `SEED=20261227`，全合成，无真实数据。
  默认时间范围 2025-01-01 00:00:00 UTC 到 2025-12-31 23:59:59 UTC；约 3% 工单软删除，
  约 5% 工单没有巡检人，每条工单有 1 或 2 条照片记录。

常用命令：

```bash
python -m venv .venv
.venv/Scripts/python -m pip install --disable-pip-version-check --no-index --find-links wheelhouse -r requirements.txt   # Windows
# .venv/bin/python -m pip install --disable-pip-version-check --no-index --find-links wheelhouse -r requirements.txt     # POSIX
export PGPASSWORD="$LOCAL_PG_PASSWORD" PGPORT=5433 PGHOST=127.0.0.1 PGUSER=postgres PGDATABASE=patrolkit
python manage.py migrate
python manage.py seed_patrol
python manage.py runserver 0.0.0.0:8209
```

离线依赖：`wheelhouse/` 已包含 CPython 3.13 的 Windows x86_64 与 Linux x86_64 全部
运行/测试依赖（Django 5.1.15、psycopg[binary] 3.3.11、pytest 8.4.2、pytest-django 4.11.1
及 asgiref、sqlparse、tzdata、typing-extensions、tomli、exceptiongroup 等传递依赖），
不需要网络索引；`run.sh`/`run.ps1` 会自动使用 `--no-index --find-links wheelhouse`。
可用 `wheelhouse/SHA256SUMS.txt` 校验文件；`scripts/build_wheelhouse.py` 可在需要时重建。
`requirements-optional.txt` 中的 django-debug-toolbar 是可选工具，不包含在 wheelhouse 中，
verifier 不安装也不依赖它。若 `python3.13` 不是默认解释器，请通过 `PATROLKIT_PYTHON`
指向 CPython 3.13 可执行文件。wheelhouse 的 wheel 是未修改的第三方依赖，许可证见 `SOURCES.md`。

verifier 入口：

```bash
./run.sh            # POSIX；自动启动临时 PostgreSQL 17.6 集群并运行 26 例
.\run.ps1           # Windows
```

如果已有 PostgreSQL 17.6 实例，可设置 `PG_EXTERNAL=1`、`PGPORT=5433`、`PGPASSWORD=...`
并使用现有实例；`PGUSER` 默认 `postgres`，`PGDATABASE` 默认 `patrolkit_verify`。
verifier 会创建测试数据库并自动执行 `seed_patrol`，每次首次运行约需几十秒。

## 3. 必须实现的接口与行为

### 3.1 列表页与 JSON 列表接口

- `GET /workorders/`：HTML 列表页。
- `GET /api/workorders/`：JSON 列表接口，响应至少包含
  `{"count": <int>, "results": [...], "next_cursor": <string|null>}`。
- 每条结果字段：

```json
{
  "id": 123,
  "title": "工单012345 例行巡检",
  "status": "pending",
  "priority": 2,
  "created_at": "2025-01-01T12:00:00+00:00",
  "site": {"id": 1, "name": "东城巡检站"},
  "device": {"id": 10, "code": "DEV-00010", "name": "空调机组 0010"},
  "assignee": {"id": 3, "name": "巡检员003"},
  "photo_count": 2
}
```

`assignee` 可以为 `null`；`photo_count` 必须是该工单的照片数。列表必须排除 `is_deleted=True`。

- 查询参数：`site`（站点 id）、`status`（`pending` / `in_progress` / `done` / `cancelled`）、
  `assignee`（巡检人 id）、`date_from`、`date_to`（`YYYY-MM-DD`，UTC 日期，含首尾两天）、
  `q`（匹配工单标题或设备编号，忽略大小写，包含匹配）、`page_size`（1 到 100，默认 20）、
  `cursor`（键集游标）。分页不使用 OFFSET。
- 排序固定为 `created_at DESC, id DESC`：同一秒创建的工单必须按 `id` 降序稳定排序。
- 键集游标格式：URL 安全的 base64（去填充）编码
  `<created_at 的 UTC ISO-8601 字符串>|<id>`；`next_cursor` 在没有下一页时为 `null`。
  客户端重复传入相同筛选参数并附带 `cursor`。游标无效时返回 400。
- 列表页与列表 API 的总 SQL 条数不超过 2 条（包含计数查询）：计数可用 1 条 `COUNT`，
  行查询用 `select_related` 或等价 JOIN 一次取回站点/设备/巡检人，并在同一条 SQL 中完成照片数聚合
  （annotate、子查询或等价 SQL；不得逐行查询照片数）。
- `page_size` 非整数、小于 1、大于 100，`status` 非法，日期格式非法，`date_from > date_to`，
  `cursor` 非法：返回 400；站点或巡检人 id 不存在：返回 404；合法但无结果：返回 200。
- HTML 列表页与 JSON 列表接口都遵守以上过滤、排序、软删除与查询预算；页面下一页链接使用游标。

### 3.2 索引与执行计划

在 `patrol_workorder` 上至少建立：

1. 列为 `(site_id, status, created_at)` 的复合索引（可按 `created_at DESC, id DESC` 排序并可加过滤条件）；
2. 列为 `(assignee_id, created_at)` 的复合索引；
3. 针对未完成状态的 partial index，条件至少覆盖
   `status IN ('pending', 'in_progress')` 与 `is_deleted = false`；
4. 建议同时为不带筛选的深页键集查询建立 `(created_at DESC, id DESC)` 索引（可带 `is_deleted = false` 条件）。

索引名字不限制。要求代表性查询（站点 + 状态 + 日期、按巡检人 + 日期、未完成状态 + 日期、
深页键集）使用索引而不是对 `patrol_workorder` 的全表扫描；执行 `ANALYZE` 之后仍保持该计划。
可参考 `verifier/test_plans.py` 的 5 个用例。

### 3.3 看板与日汇总

- `GET /dashboard/`：HTML 看板；`GET /api/dashboard/`：JSON 看板。
- JSON 形状：

```json
{
  "start": "2025-01-01",
  "end": "2025-01-31",
  "site": 1,
  "metrics": {
    "orders": 5611,
    "completed": 3342,
    "pending": 1989,
    "photos": 8412,
    "completion_rate": 0.5956
  },
  "rows": [
    {
      "day": "2025-01-01",
      "site_id": 1,
      "site_name": "东城巡检站",
      "orders": 12,
      "completed": 7,
      "pending": 5,
      "photos": 18
    }
  ]
}
```

- 四个计数指标：`orders` = 区间内未删除工单数；`completed` = `status=done`；
  `pending` = `status in (pending, in_progress)`；`photos` = 这些工单的照片记录数。
  `completion_rate = round(completed / orders, 4)`（没有工单时为 `0.0`）。
- 必须提供按日按站点的汇总能力（汇总表或物化视图均可），并由管理命令维护：

```bash
python manage.py refresh_summary --start 2025-01-01 --end 2025-01-31 --site 1
python manage.py refresh_summary --start 2026-02-01 --end 2026-02-28 --site 1 --backfill
```

  `--backfill` 必须使区间内缺失的日期/站点可见，并且不能产生重复的日期/站点行；
  重复执行同一范围必须幂等，结果与明细 SQL 一致。汇总表实现只补缺失日期，物化视图实现
  可以做整视图刷新，只要行为满足上述断言。
- 物化视图实现的“定时刷新”由外部调度器（cron / Windows Task Scheduler）周期调用
  `refresh_summary`；应用进程内不要求内置调度器。示例见 `scripts/refresh_summary_cron.example`。
- 当区间内还没有任何汇总数据时，看板可回退到明细聚合（用于首次运行）；
  一旦汇总存在，看板查询不得再扫描或聚合计 `patrol_workorder`（必须读取汇总表/物化视图）。
- 日期范围与汇总必须按 UTC 日期切分，正确处理跨月（例如 1 月 31 日与 2 月 1 日）、
  缺失日期与午夜边界。

### 3.4 导出

- `GET /export/`：CSV，必须要求 `request.user.is_staff`；匿名用户或非 staff 用户返回 403。
- 支持与列表相同的过滤参数（`site`、`status`、`assignee`、`date_from`、`date_to`、`q`），
  排除 `is_deleted=True`，按 `created_at DESC, id DESC` 排序。
- CSV 表头与列顺序：

```text
id,title,status,priority,site,device_code,device_name,assignee,photo_count,created_at
```

  巡检人为 `null` 时写空字符串。行数必须与同一过滤条件下的明细行数一致。
- 必须流式输出（`StreamingHttpResponse` + 查询集 `iterator` 或等价分批写入）；
  20 万行导出（例如 2025-01-01 至 2025-04-04 全部站点，共 200,402 行）
  要求峰值内存低于 160 MiB，并在 30 秒内完成。不得先把全部行读入 Python 列表或整段 CSV 字符串。

### 3.5 权限与错误路径

- 列表页、JSON 列表、看板和 JSON 看板不要求登录。
- 导出仅 staff 可访问（403）；测试会创建 `is_staff=False` 与 `is_staff=True` 用户分别验证。
- 参数校验、404、空结果按 3.1 与 3.3 的约定处理；`q` 不匹配时返回空结果而不是 404。

## 4. verifier（8 个文件，26 例）

`verifier/` 目录固定为 8 个文件、26 个用例，覆盖：

| 文件 | 用例数 | 覆盖 |
|---|---:|---|
| `test_list.py` | 6 | 列表查询预算、select_related、照片聚合、软删除、同秒排序、空结果 |
| `test_plans.py` | 5 | 站点+状态+日期索引、未完成 partial index、巡检人索引、索引列顺序、ANALYZE 后计划 |
| `test_pagination.py` | 5 | 首页、深页 50,000 行后键集耗时、全页无重复无遗漏、删除行不跳行、末页游标 |
| `test_stats.py` | 5 | 四个指标对账、按日按站点、重算幂等、缺日补齐、跨月与 UTC 边界 |
| `test_export.py` | 3 | CSV 行数、200k 行内存峰值、200k 行流式与时限 |
| `test_regression.py` | 2 | 导出权限与筛选组合、非法参数与 404 |

运行：

```bash
./run.sh
# 或 .\run.ps1
```

初始 workspace 在 26 例上为 22 failed / 4 passed（通过：空列表、分页首页、看板指标对账、
导出 CSV 行数）。正确实现必须 26 passed；汇总表实现与物化视图实现都必须通过；
不完整实现与规避样本必须被对应行为断言拒绝，例如：

- 只加缓存不改 SQL：冷启动首查仍然 N+1，列表查询预算例失败；
- 只把 OFFSET 调大不加 keyset：深页与游标例失败；
- 导出先 `list` 全量再写 CSV：200k 行内存峰值例与流式例失败。

不要修改 `verifier/` 中的断言来让实现通过；评测会使用同一套 8 文件 26 例。
verifier 的 fixtures 会向测试库写入 800,000 工单与 1,200,000 照片，并使用 `SEED=20261227`。

性能类断言使用固定采样：深页键集耗时与 200k 导出耗时各做一次预热后采样 3 次并取**中位数**；
导出内存峰值取 3 次采样中的**最大值**；导出计时与内存测量均通过 `/export/` 的 URL 路由
（不依赖内部视图函数名）。verifier 以 `pytest -s` 输出每次样本与中位数，
测量脚本 `scripts/measure_patrol.py` 使用同一套固定采样方法；数据库状态为全量
800,000 工单 / 1,200,000 照片、`SEED=20261227`。

## 5. 交付与验收

本任务对应的交付包包含：

- `TASK.md`（本文件）与 `trajectory.md`（2 轮：定位与基线、索引分页统计与导出）；
- `patrolkit/` 与 `patrol/` 的初始工程（26 个源文件，含迁移与 `seed_patrol`）；
- 参考实现（34 个源文件，补丁 `solution/fix.patch`；另有一套物化视图第二实现）；
- `verifier/` 8 个文件 26 例，`run.sh`/`run.ps1`，离线 `wheelhouse/` 与
  `scripts/build_wheelhouse.py`；
- 来源与授权说明 `SOURCES.md`、`LICENSE`，证据 `EVIDENCE.md`、`MANIFEST.sha256`；
- 规避样本（缓存、OFFSET、全量导出）与原始运行证据。

验收标准（对应平台 AC）：

1. 一道完整的「Django + Postgres·性能优化」题：任务说明、初始 workspace、参考解、verifier 齐全。
2. 环境能独立启动并稳定复现：PostgreSQL 17.6 由 verifier 自启动或由 `PG_EXTERNAL=1` 提供；
   固定 SEED、UTC、精确依赖版本，无默认口令；run 脚本使用离线 wheelhouse，
   全新环境无需访问 PyPI 索引。性能用例固定 3 次采样：耗时取中位数、内存取最大值。
3. verifier 覆盖功能、回归、正确性与性能，并由工程师独立设计复核（该人工复核由工作台单独记录）。
4. 不完整实现与规避样本不通过；两套正确实现均通过，且同一查询参数下列表与看板数值逐项一致。
5. 来源与授权说明随交付提供；数据全部合成，许可证如实列出。

初始 workspace 不包含参考解、答案补丁、答案分支、证据文件、本机凭据或本地作者路径；
参考解、第二实现、规避样本与证据只在审阅仓库中提供。
