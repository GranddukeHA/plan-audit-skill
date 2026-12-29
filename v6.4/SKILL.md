---
name: plan-audit
description: 读科学原件，原样核验候选实验方案，计算合法参数、对照、费用与排程，按变化重算并验证交付。Use for generate_and_revise_plan or constrained experimental design.
---

# Plan Audit 6.4

**入口**　先查 /input/case.json、任务书、材料和输出约定。原件与合同优先。常见情形只读本页即可。将 [paired.py](paired.py)、[blocks.py](blocks.py)、[reconcile.py](reconcile.py) 原样放在程序旁，三者只用 Python 3.9+ 标准库。直接按下例调用，避免逐案重写库内算法。

**少写重复代码。** 同类任务共用一份原件映射和紧凑的计算函数，按资料替换科学条件、数量和执行步骤。核验程序从头读文件，用反向算法和独立的数量及权重推导，只构造需要核对的字段。把所有负例放在一次进程里用 probes 运行，原件解析一次即可，最后独立调用一次命令行检查。不要为每个负例重新启动和解析 PDF。按原合同交齐，验证记录只存真实结果和可复现命令。

**先检验题目实际允许的对比。** 有指定公式时，先把技术读数聚合到与假设对应的层次。对每个备选设计，用 isolate 看规定权重能否保留目标并抵消每种加性偏差。例中 A、B 各两次，AABB 在每步加一的线性漂移下，组均值差多出 2。把它当反例演算，不能填成实验观测。其他模型自行推导。

```python
from paired import isolate, batch, scan, repeat, probes
from blocks import scalar, amount
from reconcile import read, review
w = isolate("AABB",[-.5,-.5,.5,.5],{"A":-1,"B":1},{"time":[0,1,2,3]})
# w["valid"] 为 False，w["failures"]["time"]["residual"] 为 2
```

**同长、单机、不可拆批、固定费收一次时**，按原件替换下例参数与排序。数字输入用整数、Decimal 或 Fraction，金额运算先统一到 amount(x)，输出用 json.dump(...,default=scalar,ensure_ascii=False,allow_nan=False)。无需查看模块内部。

```python
# 此例每批固定占用 5 分钟，按批计读数，扣库存后整包采购。另见 paired_test.py
def measure(p,rev):
    # 生产使用时从该情景原条款构造。rev=True 时另从原件复查数量、单位、对照和排序
    return batch(p["runs"], 5, [(2,14),(20,36)], 18.25, 3,
                 {"reading":(p["cycles"],0.75)},   # 每批用量、单价
                 {"strip":(2,2,4,6)},              # 每批耗量、初始库存、包装量、包价
                 {"quality":p["cycles"]>=2}, reverse=rev)
s = scan({"runs":[2,3,4,5],"cycles":[1,2,3]},measure,
         lambda p,b:(-p["runs"],-p["cycles"],b["cost"]),  # 数字元组，越小越好
         proposals=[{"runs":4,"cycles":1}],previous={"runs":5,"cycles":3},reverse=False)
```

- s 有 total、feasible、ties、top（前两名）、original（输入顺序逐版）、held（上轮原点重算）。每行含 point、loss、record。原 ID 和版本按输入顺序接回，原案先查域外情形。若 top 为空须记录无解，ties>1 要说明并列，不把枚举顺序充当优先级。
- record 有 cost、spare、packages[物料]、units[项目]、remaining[物料]、count、duration、occupied、rejected（自定条件名及 cash、window）、extra_money、extra_time（只延长末窗的最小整数格，无窗口为 None）。两个增量只修复资源缺口。正向可排时另有 schedule。用 repeat(record,实际排程,窗口,预算,固定费,费率表,物料表,reverse=rev) 查末批结束再补整批的 deadline、stock_sufficient、new_packs、cumulative、cash_ok、time_ok。区分在库与来得及补购，审批单列。
- 复核端直接读原件，另算数量与科学条件，再用 scan(...,reverse=True) 走整包二分、从右向左装入、反序遍历全排序。日期、金额与科学假设须再核原文。支持至多 5 万种组合、10 万批，超限或中断报告未完成。复杂资源另按题建模。
- 用 review(read(file),case_id,fields,strict=True,expected=复算值子树,required=非空路径列表,tables=[(表路径,复算行,联合键名列表,无需顺序的标签列名列表)],jobs=[(排程路径,窗口,批数,每批时长)],unordered=[(路径,标签列表)]) 返回问题列表。可选项按需删减。路径用 JSON Pointer。只在合同封闭时开 strict。核对全部关键值、每个版本的差额、来源和放行，勿只判非空。排程不写进 expected，合法平移也能通过。 
- 用 probes(检查函数,落盘回读对象,{"/金额":错误值},{"/表":lambda a:a[::-1]}) 实测原件、每个负例、每个合法改动，返回试验记录。检查函数接收对象，返回问题列表，不修改输入。命令行检查另用退出码验证。每项替换都须产生真实变化。

**回到实际案例。** PDF 逐页查表头、图例、脚注、上下标与单位，文本不可靠时核对渲染页，缺原件要指出影响。历史响应、方案自报、组织方资源假设和未来读数分列。量化目标有多种解释时列出临界结果差别，注明待确认的解释。只处理低风险规划，审批与危险操作停在确认点。

在 /app/work 写可复跑的 solve.py，由一张执行台账生成各份交付。先做“原要求 → 原字段/类型 → 证据 → 验证动作”的逐项清单。按原合同把可信的部分结果和未完成范围尽早写入 /app/output/result.json，保留原类型 case_id、全部 output_contract、原语言与文件名。附件按要求交付到同一输出根目录。

1. 先定可证伪的主比较、单位/时点、变量的操作定义、实际意义界值与判读，给失败与不确定区。找一个能伪造相同结果的解释，给能区分它的对照。按独立实验单位分配和分析，列区组、随机盲法、技术聚合、缺失、方差与功效边界。检查指定估计量是否真能抵消混杂，不能擅自改估计量。用 [design.md](design.md) 补全执行行。
2. 逐个情景×原 ID×原版本原样算完再修正，保留自报、实算、差额和全部失败原因。域外或缺证据分列。科学硬条件和每个资源阈值分别核对。枚举允许的离散组合，按原题明确的优先级和破平规则选最优及次选，记录规模、淘汰证据和最近边界。搜索中断只给已证范围。
3. 在新条件下先原样重算上一推荐，再优化。给变更影响、保留能力和推断代价。恢复原设计要在全条件下回代，并展示相邻失败档。未开工按合同重规划，已开工冻结已用资源、不可移动时段与已付费用。
4. 展开对象/数量、前置、步骤、起止、材料规格、替代性、型号/量程、参数域和来源、输出、质控和允许范围。拒绝把未给的型号、阈值或安全条件编成事实。针对最关键异常给触发、隔离、复核与止损，从发现时刻扣除过期预约、消耗和沉没支出后再决定能否补救。安全、伦理、设备、专家逐一列责任与放行证据。
5. 实际执行原题全部验证，换一条路径从交付记录反算数量、账单、时间与主比较。用错版本、跨窗等负例测试，并保留独立复算命令、输入锚点、实得/预期、容差、纠错历史和局限。结果文件、可编辑附件与真实渲染预览均要回读。材料缺失、证据不足、确认无解和执行失败分开报告。

## 复杂情况按需查阅

设 S 为实际安装根目录（平台 /skills/weekly-skill）。`PYTHONPATH="$S" python3 -B solve.py`。需要独立离线复跑时随程序保留实际导入的模块及其来源。内部字段按需求映射，不能直接倾倒到最终 JSON。

- 重测从剩余库存和未来窗口计算，见 [compute.md](compute.md) 的 rescue。验收示例见 [reconcile_test.py](reconcile_test.py)。检查全部决策字段和逐版数值，禁止只比生成文件或候选行数。
- 混杂反例、多资源排程、不可同时满足的条件和联合恢复见 [proofs.md](proofs.md)。不适配时自行按题建模。最后用 `python3 -B "$S/evidence.py" /input/case.json /app/output/result.json` 检查部分结构，仍要独立检查语义、证据与附件。

每案预算 64 次请求、900 秒、单次含推理 16384 tokens。按需查一份对应参考，前四分之一完成原件与验收表，过半前保存初案，最后五分之一留给落盘核查。
