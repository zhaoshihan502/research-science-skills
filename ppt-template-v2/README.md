## 本题优先流程
在新的空目录运行 python /skills/weekly-skill/test_template.py 即可生成示例输入 raw.json、两种模板、解析计划 wide.json、wide/presentation.pptx 和 wide/audit.json。示例为合成数据。预期两页正常、故障稿有告警。check.py 调用 example.py 准备合成稿，切勿在正式输出目录执行。依赖与通用命令见下文。

正式任务先按 SKILL.md 建立 raw.json。示例正文块 {"slot":"body","text":"结论与必要条件"}，slot 可选 title、subtitle、body、chart、table、image。可指定从 0 起的 master、layout 和真实 ph 来锁定模板。手工 box 坐标为点。模板缺槽会停止，先检查 inventory。以目标模板作为新建基线。运行顺序如下。

    S=/skills/weekly-skill
    cd /app/work
    O=/app/output
    python "$S/template.py" resolve raw.json plan.json
    python "$S/deck.py" build plan.json "$O"
    python "$S/template.py" audit plan.json "$O/presentation.pptx" "$O/deviations.json"
    python "$S/deck.py" render "$O/presentation.pptx"
    python "$S/proof.py" "$O/presentation.pdf" "$O/typography.json"

完成审阅后再运行下文 finish。edit 模式须明确逐页目标 master 和 layout。验收记录包括槽位相对偏差（默认 tolerance_pt 为 1）、主题字体和部件路径。母版 XML 指纹差异需排查序列化影响；绝对坐标重叠可能是有意叠放。标题与正文估算值 title_pt、body_pt 默认 28 和 18，min_pt 默认 12，仅用于预警。proof 读取 PDF 字形段，白底对比度仅为筛查，深色背景必须另核。审阅和修复后再确认结果字段。原生图表占用槽位几何位置，未保留占位符的对象需单独披露。升级依赖时重跑 test_template.py。
# Academic Template Fit 1.0 使用说明

适用于真实论文到 .pptx 的制作与同页数改稿。Agent 读论文、审定论点和契约，脚本负责提取、写稿、读回及辅助检查。局部改稿、版本比较与 CSV 原生图表详见 EDIT.md，需 lxml 4.9+（python-pptx 的依赖）。只处理可信文件。依赖 Python 3.10+、PyPI 的 python-pptx 1.0.2、PyMuPDF 1.24+、Pillow 10+，另需系统 LibreOffice Impress 和模板字体。优先使用预装工具。允许联网安装时在隔离环境执行 python -m pip install python-pptx==1.0.2 "PyMuPDF>=1.24" "Pillow>=10"。无渲染器可用 PowerPoint 导出同名 PDF 后运行 verify。缺少库时用环境可用的原生 Office 或 OOXML 等价实现，照样检查，不得假装执行。

## 最小调用（全为合成示例）
在空工作目录运行 python /skills/weekly-skill/example.py。示例输入是无随机分组的等候时间表 A 14 min、B 10 min。脚本生成 base.pptx、example.txt 和可复用的 plan.json，demo/presentation.pptx 为一页原生标题及正文，备注说明不能推断因果。demo/evidence.json 中 quote_hit 应为 true。fault/ 是刻意写错引文且超过时限的反例，预期两条告警。不得提交这些示例产物。

## 正式调用示意（按实际路径替换）
    D=/skills/weekly-skill/deck.py
    cd /app/work
    python "$D" inventory /input/template.pptx
    python "$D" extract /input/paper.pdf pages
    python "$D" crop /input/paper.pdf 2 40,90,510,370 fig.png
    python "$D" build plan.json /app/output
    python "$D" render /app/output/presentation.pptx

extract 的页图按 72 dpi 输出，块坐标和 crop 均为 PDF 点，左上为原点，旋转页以实际页图核准。inventory 列出母版、布局、形状序号（从 0 起）、占位符 idx 和几何位置。先看版式再选，不要套用示例编号。

计划字段见 example.py。base 指真实模板或待改稿，new 清空样页保留版式，edit 保留原页，须逐页提供计划，未改页 blocks 置空并保留原 notes。count 为目标总页数，seconds 为上限，filename 默认 presentation.pptx。pages 每页填写 master、layout、claim、seconds、notes、evidence 和 blocks。每项证据填 source、locator、quote、kind、limits，PDF 另填 page。建议附事实编号、原始数值、核对结论及图像裁框。图片证据未命中须人工对照原图。

块定位三选一：ph 为占位符 idx，shape 为当前页原形状序号，box 为 [左,上,宽,高] 点。内容三选一：text 为换行分段的字符串，image 为图片路径，table 为含标题行的二维矩阵。pt 可选。图表块优先使用 box 或空占位符。修改文本会沿用段首样式，混合样式、超链接、动画、复杂组合对象须另行逐项保留并核查。表格换行和形状重叠需查看渲染。

build 输出初稿、证据、版本和待完善 result.json。render 调用独立配置的 LibreOffice 再 verify，生成 PDF、各页 PNG 和 render-check.json。文字比对可能因连字误报，也不能发现全部遮挡。脚本不做语义裁决。版本升级后先在空目录重跑示例，再以真实新模板检查占位符。

## 最后交付
在工作目录执行 python /skills/weekly-skill/finish.py /input/case.json plan.json review.json /app/output。适用于新建或已将最终版本放入输出目录的改稿。先检查 version.json、差异、引用告警与每页真实渲染，记录结论和实际应用版本。review.json 初始可用 {}。核查后按事实填写 sources_checked、template_checked、visual_checked、scope_checked 四个布尔值和 exceptions 数组。用 sha256sum 记录已核对成稿的 pptx_sha256、pdf_sha256。review_resolution 说明渲染文本差异逐项复核结果，additional_fields 放工单额外字段。脚本重新读取文件并写七项结果及计划和复核记录。未核查项保留 partial，缺 PDF 需记录原因。最后对照真实契约修正类型、文件路径及枚举，不可把脚本返回当评分。
## 第二版复核与修复
在空工作目录运行 python /skills/weekly-skill/quality_test.py。它会创建合成稿和故障文件，请勿在原稿目录执行。计划可指定 min_title_pt（默认 20）、background_hex（默认 FFFFFF）、required_footer（固定文字）、tolerance_pt（默认 1）。页面可用 expected_title 区别短标题与完整论点，按 style_group 隔离有意变化。编辑模式默认保留讲稿，获准重写的页面设 edit_notes 为 true。继承字号、主题色、母版页脚和复杂背景需要看实际渲染。
只在确认标题应恢复继承时使用 python /skills/weekly-skill/repair.py plan.json original.pptx candidate.pptx 1:2 2:2。末尾各项是从 1 开始的页号和实际 shape_id，示例仅适用于两页标题 ID 均为 2 的稿件。脚本拒绝已有目标、错误版式和带旋转等属性的变换。对照 changes.json 与 audit.json 两个后缀的报告，复查原文和页面后才采用候选稿。任何异常都应弃用候选稿。
finish 会重新写 deviations.json 和有 PDF 时的 typography.json。先修复问题，重新导出。若确认是误报，在 review.json 的 resolutions 中按报告名、页序和该页告警序号（均从 1 开始）逐条说明，例如 {"deviations/2/1":{"finding":["missing footer","Lab meeting"],"reason":"在导出 PDF 第 2 页底部逐字确认该母版页脚"}}。finding 必须与当次报告一致。实际缺漏不得作为误报处理。
