# Academic Slide Revision 4.0

## 复用起始稿到目标母版

只改几个字时走 EDIT.md 的 patch。换母版时才用以下路径。在 /app/work 工作，S=/skills/weekly-skill。先分别运行 deck.py inventory 核实两稿。输出中最左列是形状序号，id 是来源对象编号，ph 是目标占位符号。按任务明确听众、要回答的问题、总时间和页数。逐页先写结论及来源，再确定保留项。封面和过渡页也要交代来源与时长。不要把起始稿本身当作所有科学事实的依据。

    python "$S/migrate.py" draft.json plan.json
    python "$S/stage.py" build /input/case.json plan.json /app/output

draft.json 沿用下方计划结构，mode 为 new，base 指实际目标模板。starting_deck 指实际起始稿，starting_sha256 填原件 sha256sum 值。每页照实填写 from_slides 和核对过的 evidence。以下仅是页内字段片段，完整可运行样例见 migration_test.py。

```json
{
  "from_slides": [{"slide": 2, "reason": "按工单保留对照表和原备注"}],
  "notes_from": 2,
  "blocks": [
    {"slot": "title", "text": "用经原文核实的页级结论替换此示例"},
    {"slot": "table", "take": [2, 4]}
  ]
}
```

take 是原页码和原对象 ID。沿用讲稿时写 notes_from，重写时改填 notes。原生分类图需另给 EDIT.md 的 chart、csv、category、series、format、unit 参数，逐项对照缓存和工作簿。文字采用目标格式，表格保留单元格内容，图片保留原始字节并等比适配。box 指定安全区时无需 slot。检查 plan.json.migration.json 和最终 coverage.json。无法自动处理的裁切图、合并单元格、组合对象、超链接、特殊公式、附件及动画要从原稿逐项迁移和核验，不能静默删掉。若模板太挤，先改放置区或换布局，保留必要对照与误差说明。

先读工单再决定是否删页。汇报时间短时优先删冗余背景，保留关键比较、样本、限制和决策依据。对于每个关键结果，讲稿先说明坐标或分母，再报差值及不确定性，最后说明哪些情形不能外推。将原文定位与限制放在对应页的映射中。验收时从结果倒查源文件，再由来源清单反查漏项。

在空目录依次运行 regression.py、transfer_test.py、migration_test.py。预期分别出现 16、7、8 行 PASS，含故障拒绝。不要将测试文件放入正式交付目录。


## 先读这条执行路径

以下命令在 /app/work 运行，S=/skills/weekly-skill。正式稿由 Agent 按材料和工单撰写。以 example.py 查看最小计划，以 check.py 查看第二页如何插入可编辑图表。一次只选择一个版本目录，旧稿及输入只读。最终路径为 /app/output。

    python "$S/stage.py" build /input/case.json plan.json /app/output
    cp /app/output/pending.json reviewer.json
    # 在实际复核并填写 reviewer.json 后执行
    python "$S/finish.py" /input/case.json plan.json reviewer.json /app/output

已有成稿用 render 替换 build，仅重新导出。由其他软件导出同名 PDF 后用 inspect，只回读。复核后在 reviewer.json 如实填写四项确认和软件版本，文字差异逐项写 review_resolution，排版预警逐项写 typography_resolution。脚本不会代签。若有冲突，以正式契约要求的字段、内联内容、状态和文件名为准。输出中的 pending.json 是未签署草案，签署后归档到工作目录。

### 覆盖与换版

计划顶层 required_sources 是必须引用的来源 ID 到路径的对象，如 {"study":"/input/material.json"}。先读原始工单逐份列入，不能从已用引文反推。每个 evidence 项保留 source、locator 和 quote，另填对应 source_id。JSON 使用 pointer 如 /trials/0/result，指向单个原始值，键名里的斜杠用 ~1。PPTX 用从 1 开始的 page 及 shape_id（对象编号或字符串 notes）。只有工单允许时才以起始稿作证据。图像或缺少文本层时应人工核对、记录定位和未决项。coverage.json 只证明指定路径与文字命中，不能证明推论成立。

换版时另填 starting_deck 为起始稿路径。每个目标页可填 from_slides 数组，如 [{"slide":2,"reason":"保留原表并缩短解说","keep_ids":[4],"keep_notes":false}]。keep_ids 只列必须原样保留内容的对象。比对文本、表格单元格、图片字节或图表分类与系列，不替代对位置、格式、裁切和图意的人工检查。需原样保留备注时设 keep_notes 为 true。旧页拆分可重复引用，合页列出多项。仅在工单允许删页时填写顶层 omit_slides，如 {"3":"工单指定去掉备份页"}。先检查每页的论断和证据，再检查所有来源与旧页均有去向。

在空目录依次运行 regression.py 与 transfer_test.py。后者复用前者的两页合成稿，测试结构化材料与迁移，不依赖正式输入。缺少软件时保留 partial。图像相似、同义改写与图中未标出的数值仍需审阅。

适用于真实论文到 .pptx 的制作与同页数改稿。Agent 读论文、审定论点和契约，脚本负责提取、写稿、读回及辅助检查。局部改稿、版本比较与 CSV 原生图表详见 EDIT.md，需 lxml 4.9+（python-pptx 的依赖）。只处理可信文件。依赖 Python 3.10+、PyPI 的 python-pptx 1.0.2、PyMuPDF 1.24+、Pillow 10+，另需系统 LibreOffice Impress 和模板字体。优先使用预装工具。允许联网安装时在隔离环境执行 python -m pip install python-pptx==1.0.2 "PyMuPDF>=1.24" "Pillow>=10"。无渲染器可用 PowerPoint 导出同名 PDF 后运行 verify。缺少库时用环境可用的原生 Office 或 OOXML 等价实现，照样检查，不得假装执行。

## 最小调用（全为合成示例）
在空工作目录运行 python /skills/weekly-skill/example.py。示例输入是无随机分组的等候时间表 A 14 min、B 10 min。脚本生成 base.pptx、example.txt 和可复用的 plan.json，demo/presentation.pptx 为一页原生标题及正文，备注说明不能推断因果。demo/evidence.json 中 quote_hit 应为 true。fault/ 是刻意写错引文且超过时限的反例，预期包括引文和超时告警。不得提交这些示例产物。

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
在工作目录执行 python /skills/weekly-skill/finish.py /input/case.json plan.json reviewer.json /app/output。适用于新建或已将最终版本放入输出目录的改稿。先检查 version.json、差异、引用告警与每页真实渲染，记录结论和实际应用版本。reviewer.json 初始可用 {}。核查后按事实填写 sources_checked、template_checked、visual_checked、scope_checked 四个布尔值和 exceptions 数组。用 sha256sum 记录已核对成稿的 pptx_sha256、pdf_sha256。review_resolution 说明渲染文本差异逐项复核结果，additional_fields 放工单额外字段。脚本重新读取文件并写七项结果及计划和复核记录。未核查项保留 partial，缺 PDF 需记录原因。最后对照真实契约修正类型、文件路径及枚举，不可把脚本返回当评分。

## 第二版规则与复现

在全新空目录执行 python /skills/weekly-skill/regression.py。脚本依次载入 check.py 和 example.py 创建合成材料，使用 two.json 生成两页稿，再用 local.json 验证只改第一页标题。验收标准为 16 项 PASS，local/changes.json 第二页不变，两页 notes_changed 为 false。脚本故意不提供 PDF，检查最终状态保持 partial。示例目录只用于开发。

1. 原件只读。按工单预先填写 mode=edit 各页的 allowed_ids（真实 shape_id 列表，不是 shape 下标）。缺省空列表，代表不允许任何对象变化。仅授权改备注的页写 edit_notes=true。对于只改标题的页面不要重写备注。需要精确文本替换优先用 EDIT.md 的 patch，再把新稿复制到单独输出目录，保留日志。局部修改失败时从原件重新开始。普通 build 不保证二进制部件完全相同。
2. 新建稿先用 python /skills/weekly-skill/template.py resolve draft.json plan.json 匹配槽位，或固定 master、layout 和 ph。edit 每页指定真实 layout 和 master。标题与 claim 不同则按已核实要求写 expected_title。对关键数值逐条填写 bindings，例如 [{"source":"A 14 min","display":"A 14 min"}]。核对来源短语和展示短语的语义与组别，注意舍入、方向、条件和单位。引文为连续原句，扫描图、复杂公式和换算须审图并记录。
3. 已有图表按页内图表顺序写 chart_sources，字段同 EDIT.md 图表块。新图默认从 blocks 读取。integrity.py 支持单工作表、首列分类、首行系列名、从 B 列开始至多 25 个数值系列的标准原生分类图。不同结构、复合图、组合对象、外链或缺工作簿应另行核查并说明。只提供图片时保留原图。不要用猜测值填补数据。
4. 运行 python /skills/weekly-skill/guard.py plan.json /app/output，检查 changes.json（编辑）、integrity.json、geometry.json 和 review.json。后者是自动报告，人工复核输入另用 reviewer.json。默认每分钟 220 汉字或 125 英文词，另加 2 秒切页时间，可由 cpm、wpm、pause 调整。重叠和溢出为矩形和字宽预警，无法证明实际裁切。核实主题字体、页脚、特殊符号、可编辑对象与图例。proof.py 的对比度仅适用白底假设。须在实际导出后核对 PNG 和 PDF。无法复核保留 partial，不能伪造确认。
