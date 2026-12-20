# Scientific label proofing 1.0

适用已给准确文本、目标框与对象关系的科研图。按 SKILL.md 执行模型调用及人工复核，本地工具只负责测量、合成和核对。Python 3.10+、Pillow 10+，SVG 还需要可导入 pymupdf 的 PyMuPDF 1.24+。环境已有依赖时直接使用；独立环境可用 python -m pip install Pillow PyMuPDF。字体来自实际案例或获准的系统字体，不随包分发。

## 最小示例
在本目录，指定两份本机字体路径。第一份覆盖中文，第二份覆盖 Na⁺、CO₂、μ 等。Windows 示例：

    python -B demo.py example C:/Windows/Fonts/msyh.ttc C:/Windows/Fonts/segoeui.ttf
    python -B labels.py example/zh-en.json replay
    python -B proof.py example/zh-en.json replay

example 和 replay 为新目录。其他系统替换为实际字体文件，找不到时查 fc-list :lang=zh 和 fc-list，检查字符覆盖后再运行。demo.py 创建自备 SVG、CSV、位图、无字背景与四份计划，演示将 Concentraion 等错字换为给定文本。示例应得到 figure.svg（矢量输入）、figure.png、labels.json 和两个左右对比裁片 proof-0.png、proof-1.png。示例仅验接口。完整流程可参照 demo.py。

## 计划字段
UTF-8 JSON。每份计划对应一张原图的一个要求版本。文件路径相对计划，字体用实际绝对路径。sha256 从原始文件字节计算，可用 Python hashlib.sha256(Path(path).read_bytes()).hexdigest()。
- case_id、source、sha256、count、labels 必填。languages 取 ["en"]、["zh"]、["zh","en"] 或 ["en","zh"]。两个单语版本请分别运行。可选 table 为 UTF-8 CSV，列 id,old,zh,en，只要求目标语言列。每个目标实例一行，与计划完全配对，禁止默认机器翻译。
- labels 每项 id、object、old、target、erase、boxes、font、preferred、minimum、color。id 需唯一，SVG 对应原 text 元素 ID；old 为其完整原文，位图由外部证据确认。无 CSV 时 target 如 {"zh":"温度","en":"Temperature"}。旧文本和目标文本不能带无意首尾空白。color 为授权的 CSS 实色。字体字号单位为像素。fonts 可按语言覆盖路径，index 为字体集合序号，ratio 如 {"en":0.92}。locks 如 {"en":["CO₂ (kPa)"]} 禁止内部换行。padding 默认 3，max_lines 每种语言默认 4，align 为 left/center/right。
- 坐标均为整数 [左,上,右,下]，原点左上，右下不含。erase 是允许移除原字的最小框；boxes 为按偏好排列的授权放字框列表；protected 为图级禁占矩形列表。仅用确认无图形的候选区，不会自动发现所有障碍物。自动测宽、优化换行、整体回溯避碰，冲突报错时修改授权框或行数，不能降低硬性下限。行末分隔空格保存在 fragment，visible 只省去换行处空格。
- 位图须有经审查且配准的 clean_plate，建议另给 mask 灰度图，白为擦除、黑为保护。无 mask 时允许覆盖整个 erase，须先确认；纯色空白区可设 confirmed_flat=true 和 background。只运行可信静态图，无脚本或外链。SVG 限水平普通文字、白底渲染校样、无 CSS/变换且 viewBox 与渲染像素一致。路径字和复杂公式走 SKILL.md 专门流程。

## 核验与限制
PNG 整项删除必须有 action 为 delete、authorization 为任务依据、old 和 erase，target 为空对象。不能把空译文自动当作删除。术语 JSON 按实际层级逐实例转为 target，保留原键。运行 python -B deliver.py case.json plan.json replay stage，在空目录 stage 生成四个公开合同所用的三个文件。核对图像和实际任务的专属字段后再交付，草稿默认 partial。
labels.json 记录原图摘要、原词、对象、目标、分行和实际墨迹框。proof.py 重读源表、SVG 和 PNG，检查授权区域、非目标 XML 结构、语言与字面值，并放大前后裁片。它不做 OCR；字形掩膜异常检测是启发式，必须打开预览。SVG 重排依赖目标字体安装情况，PNG 由 Pillow 按相同基线单独合成。更换规则后重跑示例并针对实际材料做新检查。

## 局部复验
对单色不透明底，默认检查文字对背景的相对亮度对比度至少 3 比 1。小字建议在单项设置 min_contrast 为 4.5，按实际字体要求复核。渐变、纹理和透明背景必须另外目视。常见连续量如 10 µg/mL 自动保持同一行，特殊表达式仍请用 locks。删除区若有保留线段，用精确掩膜配合 clean_plate。proof 在相同字体环境下从源图重排，再比较每个像素及对象记录，可检出交付前误改；它无法证明输入词表、位置和原稿匹配。请逐条记录肉眼读到的文本以及对应对象。删除项的可见文字应为空，并复查相邻关系。
