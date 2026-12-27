# 科研数据清洗与处理 1.2

面向已发表汇总表的逐格清洗、跨表去重和独立复算。入口见 [SKILL.md](SKILL.md)，合成案例见 [demo.py](demo.py)，验证说明见 [SUBMISSION.md](SUBMISSION.md)。

若字典确认数学负号与 ASCII 负号等价，可在数值列 normalize 中加入 minus。它也会规范化科学计数法指数中的数学负号；缺失码应按规范化后写法配置。unit_changed 只统计结果有值且单位字符串改变的记录，清空无效值不计为成功换算。

适用于同构或可按列名映射的已发表汇总表，支持长表按指标选择规则、宽表逐列设置规则。自编 Python 3.9+ 标准库，无需安装、随机数、网络或外部服务。输入根目录只放获准材料。在可写工作目录执行，下列 demo 使用虚构数据。

    S=/skills/weekly-skill
    python3 -B "$S/demo.py" example
    python3 -B "$S/stress.py"
    python3 -B "$S/clean.py" example example/plan.json cleaned
    python3 -B "$S/audit.py" cleaned
    python3 -B cleaned/clean.py cleaned cleaned/replay.json rerun

本地将 S 换成工具目录。输出目录必须尚不存在，父目录可写。示例输入包括 lab.csv 的 “ a ,C,1.00,mg/L” 和 other.tsv 的 A、C、1000、µg/L。合成字典指定 ID 忽略大小写，后者乘 0.001 等于前者。示意输出保留第一个 1.00，第二个标 duplicate 回指 1.1。共18条输入、14条保留、2条冲突、1条重复和1条缺键。demo.py 含精确参考值、空值原因计数与篡改测试。无参数运行只用临时目录。

## 配置

参考 example/plan.json 完整样本。以下最小规则适用于输入表头 id,value,unit。所有数值规则建议使用十进制字符串，字典来源换为实际位置。

    {"case_id":"sample","files":[{"path":"data.csv"}],"key":["id"],"duplicates":"review","fields":{
      "id":{"type":"text","source":"demo §1","normalize":["trim"]},
      "value":{"type":"number","source":"demo §2","unit":"unit","units":{"mg/L":["1","0"],"µg/L":["0.001","0"]},"target":"mg/L","min":"0","missing":{"ND":"not_detected","-999":"missing"}}
    }}

files 依次指定 path（相对输入根）、encoding（默认 utf-8-sig）、delimiter（默认逗号）、map（源表头到规范名）。列须恰好覆盖 fields 和独立单位列，不可静默丢列。无变化的列也声明 text、normalize 为空数组。字段默认 trim；可按顺序用 trim、spaces、nfkc、casefold。规范化之后判 missing 字符串映射，再用 aliases 精确改写；文本可选 allowed 列表。空串默认为 missing。勿把不同含义的缺失码合并。date 必填 Python strptime 的 format，偏移时间转 UTC，纯日期不增时刻。含时区名称、夏令时歧义或混合格式请先适配。

number 可设 decimal 为逗号、integer 为 true。units 将源单位映射到 [乘数,偏移]，先换算再核验 min/max 闭区间、warn_min/warn_max 软阈值。unit_ops 规范化单位，勿对 SI 前缀全局变换大小写。by 指向已定义的指标列，metrics 以规范化后指标值覆盖字段规则，嵌套 missing、units 等为整项替换。未知指标、非法值、未知单位、检出限和硬越界留空并保留原值，flag 保留。若要求不同处理，必须按工单适配。字段旁共用单位列、推导单位、单格复合量须先拆分。严格解析不支持千位符，绝对指数上限500，数值文本上限150字符。

key 为复合键数组，编号应使用 text。默认 review 隔离所有同键组，first_equivalent 仅在全字段状态、值和单位等价时按文件及记录顺序留首条；空值还要求原记号一致。不同值整组隔离。不要将行级出处当业务键；源文件与记录序号已保留。未分组的缺键行独立隔离。对未指定的近似别名需证据决定。所有行驻内存，超大表需外部排序或数据库分组，不能分块独立去重。

## 输出与复跑

clean.csv 用 UTF-8，_row_id 是文件序号.逻辑记录序号，从1起。按文本导入防止表格软件改变编号或执行公式。ledger.jsonl 包含原行、源结束行、规范键、状态、同组首行、原值、新值、前后单位及规则来源。quality.json 的 input_profile 包括隔离行，output_profile 只计算 keep 行。blank 是结果为空的数量，不能把全部空值解释为未测。changed 是原字符串或单位发生变化的格数。单位列附在测量字段下。manifest.json 记录依赖、摘要和顺序，input-*.bin 是原字节副本，rules.json 为原计划。replay.json 仅更改输入路径。audit.py 核对哈希、原行、清洗行、字段统计和行数守恒，不能证明字典本身正确。日志和快照仅在授权范围保存。

所有检查通过后才将临时目录改名。格式损坏、权限不足、规则错误等失败时保留原件，记录 stderr 和文件位置，纠正后换目录重跑。增量更新需把历史快照与新增表按原顺序一起重跑，按主键比较前后差异。升级时保留版本、修改原因与示例回归结果。

## 1.2 同格单位及核算

字典明确允许数值附带单位时，在数字字段或对应指标中加 `"inline_unit": true`，同时声明 unit 列、units 映射、target。仅有内嵌单位的表先用适配脚本添加空单位列，保留原件。后缀严格区分大小写，按最长匹配，前缀须为完整数字或受限值。列与后缀均有单位且不一致时标 unit_conflict，数值留空。未知后缀保留在原文，按 invalid_number 复核，未知独立单位标 unknown_unit。不要拆解复合统计量或从文本猜测维度。缺失码在剥离合法后缀后匹配。

review.jsonl 每行一个改动、非正常状态或重复组相关单元格，按 id 和 field 回查 ledger.jsonl。proof 中 unit_column 是原单位列，inline 是匹配后缀，unit_in 是用于判断的来源单位。成功换算的值按 operand × scale + offset 用有理数复算。复算检验算术，因子与物理维度仍应回查字典。涉及冲突时只看原文，不使用候选单位作统计。复核项数不等于受影响记录数。

运行 python -B units_test.py 验证混合单位、软硬阈值与复跑。可追加旧版 clean.py 的可信本地路径做对照。所有样例均为合成数据。
