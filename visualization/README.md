# Research Figure Audit · 1.0

用于把科研表格绘成可复核的图。输入须是已识别单位、每行一个观测的长表，或对应 SQLite 表。先按 SKILL.md 确认问题与字典。仅运行方式、输出兼容性或统计含义改变时升级版本；修改后重跑示例与边界检查。

## 从空目录开始的合成示例
进入本目录，Python 3.10+，基础路径仅用标准库。以下目录必须尚不存在：

    python demo.py example
    python vector.py example/plan.json example/independent

第一条生成示例 CSV、逆序 SQLite、计划并做回归检查。第二条独立复现。示例期望 6 行、5 个有效标记，其中两点重合；第 6 行 ND 不绘制。示例输出 independent/figure.svg、caption.txt、audit.json 和代码。不随提交携带数据或答案。

计划示例（JSON，路径相对计划所在目录）：

    {"case_id":"demo","file":"points.csv","mirror":{"file":"s.db","table":"sample"},"x":"time","y":"signal","group":"batch","xlabel":"Time (s)","ylabel":"Signal (mV)","title":"Sensor response by batch","missing":{"signal":["ND"]}}

主源为库时设置 table；无镜像删除 mirror。CSV 默认 UTF-8、逗号，可指定 delimiter。列名精确匹配，group 可省。missing 为各列去首尾空格后的字符串列表，空值总是排除。数值须有限、单位一致。记录号为读出序号，数据库不承诺行序；严格重放应先按唯一键排序导出 CSV 并保存 SQL。拒绝行与重复行标识见 source，rows 保留有效原值，marks 保存标记映射。注意原始记录只在获准范围内交付。

## 两种绘制路径
vector.py 支持 170×105 mm 线性散点，最多四组，SVG 使用系统字体。图中 rowN 与第 N 个记录对应，marks 为 ID 与画布坐标。按 limits 可反算原值，程序重读 XML 后核对位置。文本宽度为估计，仍须打开检查。

扩展环境可用 PyPI 依赖（平台优先用预装包）：

    python -m pip install "matplotlib>=3.7,<4" "numpy>=1.24" "Pillow>=9" "scipy>=1.10"
    python demo.py example2 --mpl
    python plot.py example2/plan.json example2/publish

plot.py 支持最多六组。默认 mode=scatter，mm=[170,105]，dpi=360；font 填本机字体族，默认 DejaVu Sans，中文可用已装的 Noto Sans CJK SC。可设 xlog/ylog 为 true 使用 10 底对数；date=true 将 ISO 日期转为公历序号。trend 需 connect_basis 解释连线，先查缺口与并列。interval 需 independent_replicates=true，按组与 x 求算术均值和逐点 95% t 区间，至少两条独立测量；仅此模式需要 SciPy。导出 PDF、SVG、PNG、灰度预览和记录。灰度图只供检查。扩展 marks 为数据坐标与记录号，日期可经 date.fromordinal 转回。不同环境应记录实际字体、版本及运行命令。

## 验收
核对读出行数、排除原因、观测单位、重复及每组统计，检查图与图注一致。过长文字或类别过多时缩短标签并附全称或分面；禁止无说明删除数据。镜像差异先核查版本和精度。已有目录、权限、字体、非正对数、无法输出等错误保留现场并换新目录重跑，不将残缺文件当成功。定制多面板、宽表转换、推断模型、显著性和特殊印刷要求按 SKILL.md 另写代码。
