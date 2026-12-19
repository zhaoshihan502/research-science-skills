# Research Flow 1.0

一个计划分析一个连续响应，可选分类分组与 SQLite 镜像。Python 3.10+ 标准库即可执行描述分析。独立组推断可选 NumPy 和 SciPy 1.11+（采用平台预装兼容版本，外部环境可用 python -m pip install numpy "scipy>=1.11"）。仅处理可信本地表与计划，不联网，不运行输入中的 SQL。更新规则后重跑下列回归测试并记录版本。

## 可运行的合成示例
在本目录执行，example 必须尚不存在：

    python -B demo.py example
    python -B flow.py example/plan.json example/replay
    python -B flow.py example/plan.json example/replay

如有扩展依赖，另运行 python -B demo.py example2 --welch。示例脚本会在新建的示例目录内注入和修复错误。它不会修改正式数据。最小手工输入 data.csv：

    batch,score
    A,1
    A,3
    B,5
    B,ND

同目录 plan.json：

    {"case_id":"toy","file":"data.csv","fields":{"group":"batch","value":"score"},"unit":"mg","measure":"Mass","basis":"synthetic independent samples; one row per measurement","missing":{"value":["ND"]}}

运行 python -B flow.py plan.json run。示意输出：4 条记录中纳入 3 条，A 中位数 2 mg，B 单例 5 mg，B 的样本标准差为 null。单例区间退化为一点，不能据此推断差异。

## 字段与规则
- file 相对计划解析，CSV 为 UTF-8 可带 BOM，首行为唯一列名，delimiter 默认逗号。指定 table 则读取 SQLite 普通表。适用于可装入内存的静态快照（先关闭写入并合并 WAL）。仅支持文本、有限数值和空值。库表记录序号为本次读取顺序，逐行复查依据 raw 快照。
- fields 以 value、可选 group 和 id 映射原列名。缺 group 列按 All 汇总。指定的 id 必填，按去外围空格后的文本匹配。missing 按逻辑字段列出字符串码，空白和 NULL 总为缺失。数值乘正 factor（默认 1）后按 unit 及可选闭区间 bounds 核查。只允许单一输入单位。
- duplicates 默认 keep。exact_first 仅供经确认唯一的 id，相同 ID 且整行相同保留首次，冲突停止。重复归因优先，其他排除按字段缺失、无效数字、字典越界顺序。flags 可重叠；flow 互斥。组内 n≥4 用线性分位数和 1.5 IQR 标记，保留在主分析中。敏感性均值仅作诊断。
- mirror 是另一快照的 file、可选 table、fields 等覆盖设置，必须另给 file。按标准化 ID、组、数值、排除原因及重数比较；不验证其他列或不同无效字符串间的差别。异构关联另做。levels 可指定全部组字符串顺序。图最多 30 组，长标签须缩写附对照。
- method 默认 describe。welch 需 independent 为 true 与非空 assumptions，至少两组、每组至少三个非恒定观测，最多 66 对。各对双侧 Welch t，Holm 校正 p，Bonferroni 同时区间。数值门槛不保证设计成立。多终点、配对和重复测量须另行处理。

## 复核与恢复
只使用独立目录，计划及原始输入在目录外。先查 status.json，失败时仅查 stage、error 和 log，不能使用旧文件。改正后重跑同一命令。前三阶段的 .cache 对照代码、环境、输入依赖和产物哈希，损坏则重建，绘图和报告始终重做。禁止并发共用目录。缓存用于发现意外变化，不防恶意改写。
raw.json 为原始值快照，clean.json 的 record 是从 1 开始的记录号，stats.json 的 records 回指原行。figure.svg 的 m0、q0 对应 levels 第一组中位数与四分位段。manifest.json 记录来源、线性轴端点和产物摘要；横坐标为 300+560×(值−下限)/(上限−下限)。report.md 由统计表直接生成。发布前按 SKILL.md 检查图件、隐私、结果合同、来源和解释。
