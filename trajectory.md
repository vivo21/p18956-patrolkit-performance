# patrolkit 性能优化：两轮用户轨迹

本文件记录题包对应的两轮真实工作轨迹，供题目说明与审阅使用。两轮分别为
「定位与基线」和「索引、分页、统计与导出」。数据全部为 `SEED=20261227` 的合成数据。

## 第 1 轮：定位与基线

### 用户反馈

> 巡检工单系统在 80 万条工单上越来越慢：列表首页要两秒多，往后翻到几万行以后接近十秒；
> 按站点、状态、巡检人和日期筛选也慢。看板四个数字每次打开都卡，导出 20 万行会吃掉几百 MB 内存。
> 先定位问题并建立可重复的基线，不要先改代码。

### 定位过程

1. 启动环境并灌入固定种子数据：

```text
python manage.py migrate
python manage.py seed_patrol
seeded 800000 work orders and 1200000 photos with seed=20261227 in 41.3s
```

核对计数：12 个站点、5000 台设备、200 名巡检人、800000 条工单、1200000 条照片；
约 3% 工单软删除、约 5% 工单没有巡检人。环境为 Python 3.13.18、PostgreSQL 17.6（5433）、
Django 5.1.15、psycopg 3.3.11、pytest 8.4.2、pytest-django 4.11.1，时区 UTC。

2. 运行基线 verifier：

```text
python verifier/run.py
22 failed, 4 passed
```

基线的 4 个通过用例是空列表、分页首页、看板指标与明细 SQL 对账、导出 CSV 行数；
其余 22 个用例失败。

3. 逐条抓取基线 SQL 与执行计划（本机实测）：

| 场景 | SQL 条数 | 关键计划/结果 |
|---|---:|---|
| 列表页 `/workorders/?page_size=20` | 79 | `Parallel Seq Scan` + `Sort`；逐行查询站点、设备、巡检人与照片数 |
| 列表 API `/api/workorders/?site=3&status=done&...` | 80 | 只用 `site_id` 单列索引后再过滤排序，且逐行查询 |
| 未完成状态筛选 | 80 | `Parallel Seq Scan` + `Sort`，没有 partial index |
| 深页 `page=2501`（OFFSET 50000） | 81 | `Parallel Seq Scan` + `Sort`，排序落盘约 52 MB，耗时约 396 ms |
| 看板 `/api/dashboard/?...` | 4 | 四次独立 `COUNT(*)` 聚合；其中照片数走子查询 |
| 导出 200,402 行 | — | `HttpResponse`，峰值 **494.72 MiB**，非流式，耗时约 10.31 s |

4. 归因：

- 列表 N+1：站点、设备、巡检人、照片数在 Python 中逐行取。
- OFFSET 分页在 80 万行上需要扫描并排序前 5 万行；深页执行计划出现并行全表扫描与外部排序。
- 工单表只有主键与外键单列索引，没有 `(site_id, status, created_at)` 与
  `(assignee_id, created_at)` 复合索引，也没有未完成状态的 partial index。
- 看板每次打开执行四次全表聚合，没有按日按站点汇总。
- 导出一次性读取全部行并在 Python 中拼接 CSV，返回普通 `HttpResponse`。
- 列表没有过滤 `is_deleted`，同秒创建只按 `created_at` 排序，导出权限与参数校验缺失。

### 第一轮结论

先把基线固定下来：基线 26 例中 22 例失败；所有性能问题都能用查询数、执行计划、
SQL 预算、导出内存峰值复现。下一步按「索引 → 键集分页 → 日汇总 → 流式导出」顺序修复，
并保持接口语义与现有功能不变。

## 第 2 轮：索引、分页、统计与导出

### 用户要求

> 在不改变列表、看板和导出接口语义的前提下完成优化：列表查询数降下来，深页不要再用 OFFSET；
> 筛选和排序走索引；看板四个指标与明细对账一致，按日按站点可重算、可补齐；
> 导出 20 万行流式完成且内存有界。补上软删除过滤、稳定排序、参数校验和导出权限，
> 并给出一套不同实现与几类规避样本，证明 verifier 不是只对一种写法有效。

### 实施内容

1. **复合索引与 partial index**：在迁移中建立 `(site_id, status, created_at, id)`、
   `(assignee_id, created_at, id)`、`(created_at, id)` 以及条件为
   `status IN ('pending','in_progress') AND is_deleted = false` 的 partial index。
2. **列表**：查询集过滤 `is_deleted=False`，使用 `select_related('site','device','assignee')`
   与照片数子查询聚合；排序固定 `created_at DESC, id DESC`；分页改为键集游标
   `base64url("<created_at>|<id>")`，条件为 `(created_at, id) < (cursor)`。
3. **看板与汇总**：建立按日按站点汇总（参考实现用汇总表，第二实现用 PostgreSQL 物化视图）；
   `refresh_summary --start --end [--site] [--backfill]` 支持重算、补齐与幂等；
   看板读取汇总，首次无汇总时回退到明细聚合。
4. **导出**：staff 权限校验；查询集 `iterator(chunk_size=2000)` 配合
   `StreamingHttpResponse` 逐行写出 CSV；支持与列表相同的过滤参数。
5. **边界**：`page_size` 1–100、非法状态/日期/游标返回 400、站点或巡检人不存在返回 404、
   空结果返回 200；空巡检人在列表与 CSV 中正确输出；按 UTC 日切分，处理跨月与午夜边界。

### 第二轮结果

参考实现（汇总表）与第二实现（物化视图）运行同一套 26 例：

```text
reference solution: 26 passed
second implementation (materialized view): 26 passed
```

参考实现的关键实测：

| 场景 | 结果 |
|---|---|
| 列表页 `/workorders/?page_size=20` | **2 条 SQL**，无逐行查询 |
| 列表 API（站点+状态+日期） | **2 条 SQL**，计划使用 `(site_id, status, created_at)` 复合索引 |
| 未完成状态筛选 | **2 条 SQL**，计划使用未完成 partial index |
| 深页 50,000 行后 | **2 条 SQL，无 OFFSET**，计划使用 `(created_at, id)` 索引；执行计划约 64 ms |
| 看板（已刷新汇总） | **1 条 SQL**，不扫描 `patrol_workorder`，约 1.7 ms |
| 导出 200,402 行 | 流式 `StreamingHttpResponse`，**6.85 s**，峰值 **70.81 MiB** |

三类规避样本均被对应断言拒绝：

- 只加响应缓存、SQL 不改：冷启动列表首查仍是 N+1，列表查询预算例失败（22 failed / 4 passed）；
- 只保留 OFFSET 分页、不做键集游标：深页、全页遍历、删除行与末页 4 例失败（4 failed / 22 passed）；
- 导出先 `list` 全量再写 CSV：200k 行内存峰值 **494.72 MiB** 且非流式（2 failed / 24 passed）。

### 第二轮结论

两套正确实现都通过 26 例；基线 22 例失败、三类规避样本分别被查询预算、游标与内存/流式断言拒绝。
完整命令、原始输出、EXPLAIN、版本与文件哈希见 `EVIDENCE.md` 与 `evidence/`。
