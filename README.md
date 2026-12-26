# Research Flow 2.0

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
- mirror 是另一快照的 file、可选 table、fields 等覆盖设置，必须另给 file。按标准化 ID、组、数值、排除原因及重数比较；同时比较无效数值原词，不验证未映射列。异构关联另做。levels 可指定全部组字符串顺序。图最多 30 组，长标签须缩写附对照。
- method 默认 describe。welch 需 independent 为 true 与非空 assumptions，至少两组、每组至少三个非恒定观测，最多 66 对。各对双侧 Welch t，Holm 校正 p，Bonferroni 同时区间。数值门槛不保证设计成立。多终点、配对和重复测量须另行处理。

## 复核与恢复
只使用独立目录，计划及原始输入在目录外。先查 status.json，失败时仅查 stage、error 和 log，不能使用旧文件。改正后重跑同一命令。前三阶段的 .cache 对照代码、环境、输入依赖和产物哈希，损坏则重建，绘图和报告始终重做。禁止并发共用目录。缓存用于发现意外变化，不防恶意改写。
raw.json 为原始值快照，clean.json 的 record 是从 1 开始的记录号，stats.json 的 records 回指原行。figure.svg 的 m0、q0 对应 levels 第一组中位数与四分位段。manifest.json 记录来源、线性轴端点和产物摘要；横坐标为 300+560×(值−下限)/(上限−下限)。report.md 由统计表直接生成。发布前按 SKILL.md 检查图件、隐私、结果合同、来源和解释。

## 联合计划与发布检查（2.0）
在全新目录运行 python -B test_panel.py trial。脚本会生成合成表、数据库和多种故障，gold 是首个示例。最小联合计划如下，保存到 trial/panel.json。

    {"case_id":"tiny","basis":"Synthetic specimens","source":{"file":"tiny.csv","columns":{"X":"x","Y":"y"},"group":"g"},"metrics":{"X":{"unit":"cm"},"Y":{"unit":"g"}},"pairs":[["X","Y"]]}

在计划同目录保存 tiny.csv，运行 python -B panel.py trial/panel.json trial/new。

    g,x,y
    A,1,3
    A,2,2
    A,3,1

示例应得到 n=3、两种相关均为 −1，样本小，仅作算术检查。实际运行按字典替换。source 可加 table、delimiter、id、missing（分组与 ID 缺失码）、factors（按 X、Y 等指标名指定正换算系数）。可选 mirror 与 source 独立填写同结构，如 {"file":"other.db","table":"obs","group":"class","columns":{"X":"length","Y":"mass"}}。两侧 group、id 角色必须相同，按规范化行向量与重数核对，允许乱序。仅比较声明列，缺失码合并，有限数值按转换后的浮点精确比较。重复策略 duplicates 置顶，默认保留。metrics 每项可加 missing 字符串数组及换算后 bounds。pairs 为预先选定的指标对，最多 30 个指标，短标签便于绘图。无分组则省略 group。

panel_status.json 记录输入摘要、SQL、字段、阶段和文件哈希。source.json 与 mirror.json 为快照，differences.json 为差异及双方一基记录序号。summary.json 的 metrics 含分母、排除流向和分布，pairs 的 group=null 为合并值。每对只取两列同时合格的同行数据，Spearman 使用平均秩，少于三对或常数返回 null。pair*.svg 展示合并散点，悬停定位原行。m00 等子目录保存单指标结果。只做描述，缺失与重复可能导致偏差。按数据许可发布，若不得发布快照请留在工作区，另交允许的汇总与重跑脚本。重放时保留原输入与原计划相对结构，指定新目录。单项恢复可直接使用 m00.json 与 flow.py，迁移机器须改绝对路径，不能混用旧总报告。禁止并发写入。异常阶段先查看 panel_status，再按字典核对映射、静态库和编码，修复后换新目录。

release.py 接收 case.json、发布目录和清单。以下仅示意合同要求 n、plot 时的写法，实际须逐字段重编。path 用数组表示嵌套键或数组下标。类型支持 string、number、integer、object、array、boolean、null。enum 限定枚举，artifact 核查相对文件非空，from 对照来源 JSON，可指定绝对容差 atol。panels 验证原封发布的子目录，部分结果需审核后显式 allow_partial。清单不自动解释自然语言或验证科研判断。

    {"fields":[{"path":["n"],"type":"integer","from":["run/summary.json",["pairs",0,"n"]]},{"path":["plot"],"type":"string","artifact":true}],"files":["run/report.md"],"panels":["run"]}

维护时执行 demo.py 和 test_panel.py，保留解释器与可选依赖版本。只读静态库，输入规模受内存及每指标一份快照的磁盘占用限制。若 SQLite 接口失败，先确认库路径、表名和只读权限。无法复核的数据源单列为缺口。
