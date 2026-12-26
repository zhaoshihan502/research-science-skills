# 迭代接口与验收

## 选择路径
先列任务明确允许的页、对象、字段以及不得更改的内容。给每一页记录 role、听众问题、核心主张、图表来源、允许的推断、禁用的说法和预计秒数。对照初稿标记 keep、edit、move、split、merge。严守指定页数。向导师说明方法边界，向评审说明决策依据和风险，向同行说明可复现条件。压缩时先删修饰和次要例子，保留方向、分母、区间、单位和条件。翻译前锁定符号及术语表，改后逐个比对。

## 只改局部文字
在 /app/work 建立只读基线副本 base.pptx，版本另存，不覆盖。R=/skills/weekly-skill/revise.py。执行 python "$R" list base.pptx 获取从 1 起的页码、真实 shape id、边界、文本和图表系列。id 不是 inventory 的顺序号。用 sha256sum base.pptx 取得指纹。合成示例 patch.json 如下，实际使用替换所有值。
    
    {"sha256":"实际文件哈希","edits":[{"page":1,"id":2,"old":"Group B had a shorter median wait","new":"Median wait was lower in B","reason":"缩短标题且保留统计量"}]}

执行 python "$R" patch base.pptx patch.json v2.pptx。仅替换同段内唯一命中的连续文字，允许跨相同样式的相邻 run，保留其他文字格式。字段、换行和不同样式为边界。若旧串跨样式、重复或不在目标框内，停止并检查 XML 的段落和 run，在副本中按逐段精确条件修改，禁止全局替换。图表、备注、表格修改走专门对象接口。不得以改标题为由重写所有备注。
核对 v2.pptx.log.json 的范围和未触及部件一致性，以及 v2.pptx.diff.json 的新旧值、版式、备注变化。失败回到 base 原件，从新基线重新生成补丁。再导出两版并比较非目标页渲染，记录实际差异及原因。补齐 evidence 和 result，路径改为最终稿，对修改页重新核对讲稿和引用。

## 图表与结构调整
build 的原生图表块示例（数据仅为示意）：

    {"ph":1,"chart":"column","csv":"values.csv","category":"Group","series":["Median"],"unit":"Wait (min)","format":"0"}

仅使用原表明确给出的数值，附数据行列到原论文表号的映射。首行列名，UTF-8，每行一个唯一类别。支持 column、bar、line。无序类别不连线，连续数轴不用类别折线冒充散点。缺失值不补零，若误差线或对数轴是论证关键且无法准确重建，引用原图并说明。按原精度设 format，百分数先确认原表是比例还是百分点。查看嵌入工作簿与 chart.series、categories，按行核对方向及标签。改已有同类型分类图可用 shape.chart.replace_data(chart_data(block))，保留样式，再查关联数据和轴。图注、来源、必要限定单独放入可编辑文字框。不要挤占母版页脚。

重排或换模板时先保留原件，按新页序 build，每页写 source_pages 列表。执行 python "$R" diff base.pptx v2.pptx changes.json。diff 按位置比较，重排须另按 source_pages 区分迁移与改写。复杂 SmartArt、宏、密码保护、媒体和外链不保证往返无损，优先原生应用，不能验证时标 partial。输出日志记录真实命令、版本、每轮修改页及原因、未解决问题、返工页数和导出轮次。对照只使用同输入同环境数据，不推测节省比例。

## 可复跑的示例
在全新空目录运行 python /skills/weekly-skill/check.py，内含 example.py 单页示例。查看 two.json 作为双页骨架，pair/presentation.pptx 为基线，v2.pptx 为改稿。验收值为第一页标题改写，第二页柱图 A=14、B=10 min，未改部件保持相同，重放旧补丁被拒绝。另在可渲染环境按 README 导出并检查两版。