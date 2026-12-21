# 统计分析与结果解读 2.0

从表格或 SQLite 的同一观测单位出发，保留从排除记录到统计结论的对应关系。由 Agent 按 SKILL.md 阅读设计和解释结果，脚本承担计算。仅依赖 Python 3.10+、NumPy 1.24+ 和兼容的 SciPy 1.11+，SQLite 为 Python 标准库。开发测试版本 Python 3.11.9、NumPy 2.2.6、SciPy 1.17.1。优先使用环境预装版本，无网络依赖。缺库时记录失败，在可用环境另行复算并声明算法。不要在正式运行临时更换数据或安装未经允许的软件。

## 快速复跑（合成示例）

在可写目录执行。S 是安装目录，Windows 可直接使用脚本完整路径。目录名须尚未存在。

    S=/skills/weekly-skill
    python3 -B "$S/demo.py" practice
    python3 -B "$S/run.py" practice/plan.json practice/check

示例以 3 组各 5 个合成对象生成 CSV 与反序 SQLite。A 的分数为 1 至 5，B、C 分别整体加 1、2。另加一条同 ID 完全重复和一条未检出。示意输出：17 行中保留 15，组间平方和10，组内30，F(2,12)=2，p≈0.178，η²=0.25。该演示在未校正的 0.05 水平下不足以排除总体均值相等，不是等效性证据。多种方法仅供测试，不根据最小 p 挑选。demo.py 内有参考值、重跑和异常断言；不带参数可临时运行。

## 最小计划

下例是接口示意。将 study.csv 与 plan.json 放同一目录，实际字段与口径按案例替换。文件名为计划目录内相对路径。运行 python3 -B run.py plan.json out。

    {
      "case_id":"example","input":{"file":"study.csv"},
      "units":{"height":"cm"},"key":["id"],"dedup":"exact_first",
      "missing":{"height":{"ND":"not_detected"}},
      "bounds":{"height":[0,null]},"alpha":0.05,"seed":17,"B":3000,
      "jobs":[{"mode":"welch","columns":["height"],"group":"arm",
        "levels":["treated","control"],"family":"growth",
        "basis":"一人一行，独立组，目标是比较均值","independent_units":true}]
    }

- input 可指定 encoding、delimiter、map（原列名到统一列名）。读取 SQLite 用 {"file":"data.db","table":"observations"}。可增加同结构 mirror，并用 compare 列出应核对的全部字段，numeric 仅列允许十进制等值的字段。按多重集保留重复次数，NULL 与空串默认不同。不一致先停；只有查明依据才提供 authority_reason 并以 input 为准。只支持单表；连接另存 SQL、连接键基数和导出映射。
- key 为真实复合键。只有确认重复录入才用 exact_first；同键不同原值会停止该项。没有键时需 row_basis，存在完全相同行还需 duplicates_reason。非数值键按原值区分，预处理须留原始映射。单位先统一，明确无量纲可写 1。missing 按列列出去空格后的特殊字符串及原因，空值自动排除。bounds 是经过字典确认的闭区间。非有限数和数值解析失败记录原因。filter 为列名到允许字符串数组的映射。levels 必须是字符串，按实际存储标签填写。配对输入先对齐为一行一对，相关及配对均用两列完整观测，第一列减第二列。分组字段缺失、额外组和过滤行均有记录。
- describe 用一列，可分组。welch、anova、rank 用一列与 group、levels；paired、pearson、spearman 用两列。推断需填写 basis 并核实 independent_units，配对指不同对之间独立。job 顺序固定；同 family 的主检验 Holm 校正，失败位置按1占位而不报告虚构检验。各组间比较另在同一任务内 Holm 校正。独立组对比均为 Welch，即使总体为经典 ANOVA。多组均值差提供 Bonferroni 同时区间，其余区间为逐项区间。
- report.json 的 records 为从1开始的逻辑记录序号、组别、纳入值或排除原因；summary 用样本标准差和线性分位数，IQR 围栏只标记。非正态、方差差异、聚类需读者审查。η² 为原始组间平方和除总平方和，非 Welch 加权统计量。d 使用合并样本标准差，dz 使用差值标准差。Cliff’s δ 为第一组较大概率减较小概率。重采样区间为百分位法，组内保持样本量，成对资料按整对抽样。有效率低于95%不提供区间。Spearman 在 n≤500 用 B 次双侧置换及加一修正，较大样本标明渐近近似。随机流由 seed 和从0开始的任务位置确定。
- 程序返回2表示存在未完成项，先看 error、warnings 和 flow。无输出时查路径、权限和 JSON。保留原计划与输入的相对布局、脚本、日志和运行版本。报告不自动生成最终案例合同。大表、超过12组的全对比、复杂抽样、分类检验、回归和绘图需按 SKILL.md 单独实现。维护时更新示例、核对公式、记录依赖并重跑验证。

## 2.0 复核步骤

运行 python -B validate.py 验证来源、选择与样本数，再运行 python -B crosscheck.py 独立核验数值。后者的 Welch 参照使用 SciPy 1.16+。对新数据先看 report.json 的 records.raw（分析字段原值，记录序号从 1 开始）、flow、summary 与 warnings。完整原始行由快照和序号定位。不同单位配对须先由明确的换算脚本统一。filter 的值必须是字符串数组。部分分组、非数值排除和有限字段核对只有在依据明确时才分别提供任务级 scope_reason、invalid_reason 和计划级 mirror_scope_reason。优先补全映射或缺失码，不靠填写理由跳过错误。

interpret.py 生成 findings.md。用下列对象替换示例计划的一个 job 即可试运行。仅适用于确有独立观测与线性关系依据的连续资料。

    {"mode":"linear","columns":["score","pre"],"question":"基线与后测的线性关联","basis":"合成独立受试者，按行对齐","independent_units":true,"plot":true}

第一列为结局，第二列为主要暴露，后续为预先指定的数值协变量。含截距，QR 估计并用 SVD 复算，HC3 用残差除以 1−杠杆值计算稳健协方差。双侧 t 近似自由度 n−参数数。仅主斜率进入任务族 Holm，其他系数是探索性估计。leverage_positions_1based 指纳入后的行序。小样本、极端杠杆、非线性或簇相关需另行建模。默认不预测、不选变量。

plot.py 对 plot=true 生成 SVG。单变量显示各组观测和中位数，双变量显示散点，回归显示原始关系。横向扰动只用于分组图。图中每个点的 title 对应记录号。检查长标签或非拉丁字符渲染，按案例要求补充调整后效应图或配对连线。复核时把临时目录和含敏感原值的报告留在受控环境。
