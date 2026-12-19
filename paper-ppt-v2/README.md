# PaperTalk 2.0

面向论文和可编辑 PPTX 模板。Agent 读原件、写论证、审图和确认交付；脚本负责机械操作。只在可信输入和新建工作目录运行。Python 3.10+，PyPI 的 python-pptx 1.0.2、PyMuPDF 1.24+、Pillow 10+、lxml 4.9+。优先预装，允许时在隔离环境 pip install python-pptx==1.0.2 "PyMuPDF>=1.24" "Pillow>=10" "lxml>=4.9"。另需系统字体和 LibreOffice Impress。如缺库，按 SKILL.md 用可用原生或 OOXML 工具完成等价操作，明示限制。

## 合成示例
在空目录运行 python /skills/weekly-skill/regression.py。以无随机分组的合成等待时间表 A 14 min、B 10 min 为输入。baseline.json 是完整计划样板，baseline/presentation.pptx 的标题说明 B 中位等待时间较短，讲稿解释不能推断因果，review.json 应无告警。wrong-id 指向 Table 999，应触发 locator。脚本也构造两页 PDF，输出 draft.json、resolved.json 和故障样例。仅供开发验证，正式任务不要运行或提交示例产物。

## 正式调用（替换路径）
    cd /app/work
    S=/skills/weekly-skill
    O=/app/output
    python "$S/deck.py" extract paper.pdf pages
    python "$S/deck.py" crop paper.pdf 2 30,30,530,100 figure.png
    python "$S/deck.py" inventory target-template.pptx
    python "$S/template.py" resolve draft.json plan.json
    python "$S/deck.py" build plan.json "$O"
    python "$S/guard.py" plan.json "$O"
    python "$S/deck.py" render "$O/presentation.pptx"
    python "$S/proof.py" "$O/presentation.pdf" "$O/typography.json"
    python "$S/finish.py" /input/case.json plan.json "$O" signoff.json

extract 生成一页一组 UTF-8 文本、块坐标和 72 dpi PNG。crop 按实际物理页（1 起）及左上原点的 PDF 点坐标裁图。旋转页看页图校准。render 使用独立 LibreOffice 配置；若使用其他软件导出同名 PDF，运行 deck.py verify 文件.pptx 获取 PNG。字体和颜色检查只作提示，白底对比值不适用于深色背景。

## 计划字段
工作目录相对路径。根字段 case_id、base、mode、count、seconds、changes、pages，filename 默认 presentation.pptx。new 以模板复制后清空样页，edit 逐页处理同页数起始稿，保留页用空 blocks 和原备注，按工单要求保护原注。template 可另指定审计目标。页含 role、claim、seconds、notes、evidence、blocks、bindings。claim 原样写入标题。证据项示例 {"source":"paper.pdf","page":2,"locator":"Table 1","quote":"A 14 min, B 10 min","limits":"nonrandomized"}。每组重要数值单独绑定，例如 {"source":"A 14 min","display":"A 14 min"}。原文与显示短语应由独立复核确认等义。
inventory 提供索引与点坐标。指定 master、layout（0 起）和 ph（实际 idx），或用 slot 为 title、subtitle、body、image、table 让 resolve 初选。检查实际槽位后再 build。edit 必须指定实际 layout，shape 为原形状列表从 0 起的索引。无槽位时用 box 数组 [左,上,宽,高]（点）。内容选 text、image 路径、table 二维矩阵之一，pt 可选。图片等比放入容器，表格为原生对象。复杂混合样式、动画、超链接及组合对象需另行核验。

## 交付检查
build 生成源稿、evidence、version、geometry、review 和初步 result。guard 可单独重查修改后的源稿。默认每分钟 220 汉字或 125 英文词，每页 2 秒停顿，根参数 cpm、wpm、pause 可调。数字检查针对已绑定原句及常见单位。年份、换算、公式、跨页表头和断行可能误报，未覆盖单位或组别也可能漏报。几何相交并非一定遮挡。额外复核图片文字、原始统计意义与全来源覆盖。
signoff.json 初始为 {}。检查终版后用 sha256sum 记录 pptx_sha256 和 pdf_sha256。分别填 science、template、timing、render、coverage 布尔值，resolutions 逐项列告警及处理依据，exceptions 列未解决项，extra 补任务字段。finish 会重查文件并生成结果草稿，必须人工或 Agent 独立核对真实契约、是否解决每个告警及文件对应关系。默认输出七类核心信息并附记录，不保证任意契约自动适配。更新依赖或更换模板后重新跑回归并检查实际渲染。