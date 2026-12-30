# SOURCES — 数据来源、依赖与许可证

## 1. 数据来源与授权

本任务的数据集为**全合成数据**，由 `patrol/management/commands/seed_patrol.py` 生成，
不包含真实生产数据、真实设备、真实人员、个人隐私、有效凭证或无权对外交付的第三方内容。

- 固定种子：`SEED=20261227`。
- 规模：12 个站点、5000 台设备、200 名巡检人、800,000 条工单、1,200,000 条照片记录。
- 时间：2025-01-01 00:00:00 UTC 至 2025-12-31 23:59:59 UTC（UTC）。
- 分布：约 3% 工单软删除、约 5% 工单没有巡检人；状态按固定权重生成。
- 照片记录只包含合成路径（`https://photos.invalid/...`）与合成时间，不含真实图片或真实拍摄信息。
- 站点名、设备编号、巡检人姓名、工单标题与描述均由固定种子的伪随机序列生成，纯属虚构。

上述合成数据与生成代码由本包作者原创，授权随本包 MIT 许可证（见 `LICENSE`）提供，
覆盖 AI 模型训练、评测与改写加工。数据可重建：执行 `python manage.py seed_patrol`。

## 2. 本包原创内容

`TASK.md`、`trajectory.md`、`patrolkit/` 与 `patrol/` 的初始工程、参考实现、
物化视图第二实现、3 个规避样本、verifier、文档与证据均为本包原创（MIT）。
题面只保留订单的任务要求（Django + PostgreSQL 性能优化、验收标准），未复制客户提供的
专有资料；本包不包含客户名称、真实项目代码或客户内部接口。

## 3. 第三方依赖与许可证

版本由 `requirements.txt` 固定；安装元数据由 `importlib.metadata` 读取，
原始记录见 `evidence/versions.txt`。直接依赖：

| 组件 | 版本 | 许可证 | 用途 |
|---|---|---|---|
| Python | 3.13.18 | PSF License | 运行时 |
| PostgreSQL | 17.6 | PostgreSQL License | 数据库服务端 |
| Django | 5.1.15 | BSD-3-Clause | Web 框架 |
| psycopg / psycopg-binary | 3.3.11 | LGPL-3.0-only | PostgreSQL 驱动 |
| pytest | 8.4.2 | MIT | 测试运行器 |
| pytest-django | 4.11.1 | BSD-3-Clause | pytest 的 Django 集成 |

传递依赖（安装元数据）：

| 组件 | 版本 | 许可证 |
|---|---|---|
| sqlparse | 0.6.1 | BSD-3-Clause |
| tzdata | 2026.6 | Apache-2.0 |
| pluggy | 1.7.0 | MIT |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause |
| iniconfig | 2.3.1 | MIT |
| pygments | 2.21.1 | BSD-2-Clause |
| colorama | 0.4.6 | BSD-3-Clause |

可选开发工具：`django-debug-toolbar`（`requirements-optional.txt`，BSD-3-Clause）。
verifier 不安装、不依赖它；交付包的固定验证环境未使用它。

### 关于 psycopg 许可证的说明

竞标原文将 Django、psycopg、pytest、pytest-django 的许可证概括为「BSD 与 MIT」。
实际安装元数据为：Django `BSD-3-Clause`、psycopg `LGPL-3.0-only`、pytest `MIT`、
pytest-django `BSD-3-Clause`。本文件按实际许可证列明，避免把 LGPL 错写为 BSD/MIT；
psycopg 以未修改的依赖形式使用，许可证与版权声明随依赖分发，源码可从上游获取
（https://github.com/psycopg/psycopg）。该更正不改变「随交付附来源与授权说明」的要求。

### 许可证文本与来源

- Django：https://github.com/django/django/blob/main/LICENSE
- psycopg：https://github.com/psycopg/psycopg/blob/master/LICENSE.txt
- pytest：https://github.com/pytest-dev/pytest/blob/main/LICENSE
- pytest-django：https://github.com/pytest-dev/pytest-django/blob/main/LICENSE
- PostgreSQL：https://www.postgresql.org/about/licence/
- Python：https://docs.python.org/3/license.html

实际许可证文本可从已安装包的 `*.dist-info` 目录读取；`evidence/versions.txt` 记录了
`importlib.metadata` 的版本/许可证输出。所有第三方组件均从 PyPI 或官方发布渠道获取，
未修改其源代码。

## 离线 wheelhouse

`wheelhouse/` 包含 18 个未修改的上游 wheel，覆盖 CPython 3.13 的 Windows x86_64 与
Linux x86_64 运行/测试依赖：Django 5.1.15、psycopg[binary] 3.3.11、pytest 8.4.2、
pytest-django 4.11.1 及 asgiref、colorama、exceptiongroup、iniconfig、packaging、pluggy、
pygments、sqlparse、tomli、typing_extensions、tzdata 等传递依赖。许可证见上表；
`wheelhouse/SHA256SUMS.txt` 记录每个 wheel 的 SHA-256；`scripts/build_wheelhouse.py`
可按相同版本重建。`requirements-optional.txt` 中的 django-debug-toolbar 是可选工具，
不在 wheelhouse 中，verifier 不安装也不依赖它。wheel 中不包含项目代码或凭证。

## 4. 凭证与隐私

- 交付包不包含 ClawHunt API key、GitHub token、数据库口令或任何有效凭证。
- 本机数据库口令仅通过环境变量提供给测试进程，不写入仓库、证据、日志或聊天。
- 合成数据不包含真实个人或生产信息。
- 内容门禁扫描结果见 `evidence/content-gate.txt`（API key 精确值与前缀命中均为 0，
  无明文数据库口令、旧本地口令、禁用词、CR/BOM/UTF-16）。
