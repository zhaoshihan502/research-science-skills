# Series continuity 1.0

适合有科学对象清单、可授权素材与参考样式的系列图。入口 SKILL.md。平台按实际工具说明调用图像模型，脚本只在本地准备请求、装配与检查，不含账号或远程调用。Python 3.10+；渲染用 PyMuPDF（import pymupdf）及 Pillow，外部环境可用 python -m pip install PyMuPDF Pillow。基础 SVG 装配可用标准库和 --svg-only，位图输入仍需 Pillow。不得把缺失的 PNG 标为完成。

## 自备示例
在本目录运行，example 和 replay 须不存在：

    python -B demo.py example
    python -B brief.py prompts brief-example.json
    python -B brief.py sheet example/first
    python -B series.py example/first/replay.json replay

示例输入由 demo.py 写入 example/plan.json，两份几何素材、横竖流程各一张。示意输出 first/panelA.svg、panelB.svg、同名 PNG、assets、style.json、mapping.json、audit.json、replay.json、series.py；second 替换 B 并新增 C。proof.png 仅供并排审阅。brief-example.json 的文件名是占位说明，执行前换成真实参考和允许修改范围。prompts 输出待发送对象，reuse 不发，edit/generate 必须由 Agent 按实际工具接口附图调用。不要把命令输出当生成图。

## 直接修原稿
先运行 python -B refine.py source.svg 获取摘要、前序索引和完整文本。将真实 style.json 按角色映射至 tokens，原规则另存。补丁示例（替换摘要、索引和列名）：

    {"sha256":"原文件摘要","tokens":{"body":{"fill":"#162D45","font-size":14}},"terms":"terms.csv","from":"old","to":"new","changes":[{"index":15,"tag":"text","term":"Sample","token":"body"}]}

运行 python -B refine.py source.svg rules.json patched。无术语替换时去掉 terms、from、to 和 term。输出修改后的 SVG、PNG、changes.json。仅支持可信静态素材、表现属性和完整文本节点；样式表优先级、跨 tspan 术语、复杂命名空间或相对外链先单独处理并检查渲染。保护坐标与路径，复杂稿保留原件，不能用清理 XML 代替视觉验证。

## 组装接口
- case_id、scale（预览倍率，默认 2）、style、figures。相对路径从计划文件所在目录解析。ID 以英文字母起始，仅用字母数字、下划线和短横线。输出必须新目录。
- style.revision 标识批准版本。background 为六位十六进制或 none。assets 每键包含 role、file、source（原图阶段或生成记录）、可选 sha256。支持透明 PNG、JPEG 和带 viewBox 的基础 SVG 几何；不支持嵌套外链、脚本、CSS、渐变或复杂滤镜的直接嵌入。保留原件并改用原稿补丁或独立处理。位图仅可整对象编辑。
- text 按角色指定 font、weight、size、color；lines 按语义给 color、width、head（arrow/bar/none）、length 和可选 dash。所有颜色为 #RRGGBB。素材的固有颜色保存在母版中。实测字体替代和印刷色差需另验。
- 每图 id、size=[宽,高]、orientation=LR/RL/TB/BT/free、count、required（素材键到出现次数）、nodes、edges、labels。节点按阅读顺序给 id、role、asset、box=[左,上,宽,高]，可附 stage、原始定位。边含 from、to、kind、points 折线坐标，起止点放在节点框边界，末段长于箭头。标签含 text、at=[横坐标,基线]、style、可选 anchor。所有坐标以左上为原点。分支用 free 并另验拓扑。
- 复制 replay.json 到同目录新文件，仅新增或替换目标 figures 项，保留其他定义，重跑到新目录。哈希报错先查母版版本，不跳过检查。若获准变更，更新摘要和 revision，列出受影响图。逐图确认 audit 和实际预览；警告数为零不代表语义或排版无误。遇到缺库可用平台原生渲染器从最终 SVG 导出，记录版本和尺寸。
