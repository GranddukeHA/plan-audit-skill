# 复算接口与反例

## 独立验收入口

验收端可用 reprice(fixed,rates,goods) 查费用和每种物料的包数，采用数值输入。backwards(windows,count,length) 返回 (是否能排, 需要延长最后一窗多少整数时间格)。要求有序互斥的开放窗口、同长连续作业、无额外切换、只延长末端和至多十万批。明确无开放窗口返回 (False,None)，未知日历须标缺资料。两个搜索均限定非负整数且存在有限可行上界，只在单调条件成立时使用。调用和独立试验见 [dual_test.py](dual_test.py)。

在需要脱离 Skill 运行的交付中将 [reconcile.py](reconcile.py) 与本案检查程序放在一起。脚本只读，不负责生成答案。若要求单文件可合并所用函数。必要值应从输入另算，切勿从被检查结果反推。示意调用如下。

```python
from reconcile import read, review
obj = read(result_path)
errors = review(obj, source_id, contract_fields, strict=True,
    required=["/method","/release"], expected={"choice":{"price":cost,"n":n}},
    tables=[("/records", independently_recomputed, ["item","revision"], ["issues"])],
    jobs=[("/choice/slots", confirmed_windows, n, minutes_per_job)])
if errors:
    raise SystemExit(str(errors))
```

参数按实际键名替换。strict 仅用于封闭顶层。required 要求 JSON Pointer 所指内容非空，零可用。expected 是独立算得的对象子集，数组默认保序等长。tolerance 为绝对误差路径映射，默认精确。tables 逐一查标识、类型、次数和每项参考字段，最后一个列表指定不计顺序的字符串标签字段。jobs 用于整数分钟单机同长任务，按交付排程实查，不要求和搜索器的具体位置相同。unordered 可接受若干 (路径, 预期字符串码列表)。带单位的文本、证据是否支持推断、隐含审批与特殊格式仍要另查。

Python 3.9+ 标准库。把本目录加入 PYTHONPATH，工作区的 solve.py 只需转写**本案**规则。先从原文和合同确认哪些是硬约束。本页的字段用于计算，最终映射回原题。可运行 `python3 example.py` 或 `python3 challenge_test.py` 查看小型合成例子。

## A　哪一个效应真的能测出来

给目标写出通俗的反事实问题。如果处理永远在第二天做，处理差能否由天漂移完全解释？只给组合数或全矩阵秩并不能回答。对线性均值模型 E[y]=Xβ，设 c 为预先规定的系数对比。行用合适的独立单位或区组内汇总，不用技术重复冒充独立数据。列包含合理的批次、日期、位置、顺序和目标项。只加入有物理意义且与随机化结构相符的项。写出行列编码。

```python
from proof import contrast
# 两天分别含基准和处理，列为截距、处理、第二天
z = contrast([[1,0,0],[1,1,0],[1,0,1],[1,1,1]], [0,1,0])
```

- 可估时 weights 满足 Xᵀw=c。把非零权重译成可执行的读数相减或加权步骤，逐项检查混杂是否抵消。iid_variance_factor 为独立同方差行假设下的 ∑w²，乘行方差才是对应方差。相关、配对或层级设计按实际协方差或独立批差分析。可估不保证无偏因果推断或足够功效。
- 不可估时 alias 给出 h，满足 Xh=0 且 cᵀh=1。β 与 β+h 预期读数相同而目标差 1 单位。解释混淆源，换位、配对或加入对照再算。例中若只保留首尾两行，处理和日期无法区分。只用小型有理数矩阵，连续近共线变量还需检查条件数、误差和可辨别尺度。
- 若目标是筛选或非线性验证，改用两个竞争模型在相同输入下的预期判别表。列出各自方向或区间、重叠区、适用边界、区分它们所需的观测和未能区分时的结论。无模型依据不填预测数值。

## B　一次扫描保留原案、最优、次优和最少改动

```python
from planner import item, q, check, book
from proof import compare, threshold, exact
from evidence import schedule, bind, locate
# 从本案构造各维合法值 domains、仅含设计变量的版本映射 originals
def evaluate(p):
    ledger = recalculate(p)   # 自行实现本案每条公式，含不合格版本
    hard = {"cash": check(ledger["cost"], "<=", cap, currency, price_id),
            "slot": ledger["booking"], "control": {"ok": ledger["matched"]}}
    return hard, (-ledger["independent_n"], ledger["cost"]), ledger
report = compare(domains, evaluate, originals)
```

上段示意优先独立样本与成本。排序和硬条件应替换为合同规定。若原版缺字段、非法索引、格式不一致，保留原记录并另审缺项，不要强塞进模型。只将允许变动的量放入域。各版本使用相同字段，不同 ID/版本组合不得覆盖。回调须无副作用，对原候选也要能返回检查结果。原案域外值会被单列。缺条件用 `{"ok":None}` 并附原因。组合间应返回**同一套**命名硬条件，防止短路漏查。

- choice、runner_up 给出排名前两项，ties_seen 为首位并列数。nearest_feasible 按改变字段数最少再按原偏好，适合回答“原案最少改几项”。这一距离不等于最省钱或变化幅度最小，业务另有定义应直接写进排序。原版不在可调域且不可修改时只给诊断。
- one_bound_only 给出**只违反一项闭区间上限或下限**的最小缺口。相同名称下的界限、单位和口径必须一致，其他条件不得随该界限变化。用新限值重新跑一遍，排除连带影响。failure_patterns 为前十类完整违规组合，频次不是因果归因。未扫全或有未知时，所有最优与最少均限于已验证部分。需要完整表可传 visit 回调，写入 UTF-8 CSV/JSONL。
- 用 `threshold(levels, feasible)` 按升序查找能恢复**指定设计或能力**的第一档，返回上一档及未知中断点。回调要同时复核相关条件，不能用费用松弛代替机时。若仅增资仍不可行，先证明单独增资无效，再算联合边界。离散档不能宣称为任意连续值上的最小量。不要实际更改硬限制。
- 中间审计日志可 `json.dumps(report, default=exact, ensure_ascii=False, allow_nan=False)`。精确分数会显示成字符串，原合同数值字段须单独按规定精度输出。

## C　阻止“自算自验”

1. 对照原件定位。调用 `locate(root, claims)`，每项形如 `{"id":"F1","file":"terms.json","pointer":"/fees/0","value":12}` 或 `{"id":"F2","file":"pages.txt","page":3,"quote":"一段原文短语"}`。使用真实文件名和 JSON Pointer。PDF 先保留分页转换文本，page 从 1 起按换页符分隔。缺页、OCR 和多次匹配要回原件看页图。命中只证明值或文字出现，必须说明适用范围；派生文本的哈希不能代替原 PDF 的标识。
2. 从交付的排期和合同重建作业，`schedule(windows,jobs,plan)` 复核 book 对应的覆盖、时长、先后、窗口及重叠。反向验算整包须独立验证：购买 k 包足量且 k>0 时少一包不足。预算从逐行实际付费数量重加，独立 n 从单位 ID 去重，再比对表和摘要。固定一项最脆弱扰动，展示结果和改判原因。
3. 对最终 JSON 用 `bind(case, result, expected, tolerance)`。expected 是从第二条复算路径得到的 JSON Pointer 到应得值，tolerance 只放合同允许绝对误差的数值路径。也可在工作目录写 `{"expected":{"/summary/n":6},"tolerance":{}}` 作为 evidence.py 的第三个参数，替换为真实路径和值。对比原案、变更、最紧边界各抽一项，保存命令和结果。结构检查只是子集，描述型合同、外部附件、原证据及科学解释仍须核实。

## D　查清哪一组要求不能共存

优先使用 [decision.py](decision.py)。`decide` 接受和 compare 一样的参数，额外支持 retain。可执行小例见 [decision_test.py](decision_test.py) 的 demo4。

```python
from decision import decide, timeline, boundary
# 用原版的独立样本数作为待保留能力。若合法选项已变，先重建 domains。
z = decide(domains, evaluate, originals, retain=lambda p:p["n"] >= old_n)
t = z["target"]
```

retain 只提出一个附加问题，不会删去主优化的任何点。它只能引用明确可由设计值计算的条件。target 的 attainable 有可行见证，empty_domain 表示域内连目标候选都没有，undetermined 表示搜索不全或证据有缺口。若 impossible，先写出目标和完整域，再列 core 以及 first_failure 各项计数。每个点按排序只记命中的第一项，计数之和等于目标子域大小。复查时重算每个点。

core 是删任一成员就不再矛盾的一组条件，可能还有别组，未必条数最少。omit_one 对每项给出通过组内其余条件的点，列出的组外违规仍然有效。这个反例不能当成获准的修复。各项应是原子条件，不能先把不合格点全滤掉再做此诊断。

```python
def trial(d):
    # 另建只允许目标能力的域或加硬条件，重新算所有联动项目
    f = make_rules(cap+d["cash"], end+int(d["minutes"]))
    return decide(target_domain, f)
g = boundary({"cash":[0,3,6,9], "minutes":[0,3,6]}, trial)
```

仅在情景允许或明确标为假设的两个资源轴上，用从零开始递增的**增量**列表。每格都要重新求解目标问题。这里分钟档必须是整数，修改哪一段预约的哪个端点要说清。trial 用 choice 判存在，不能仅靠 retain 限制目标。frontier 列互不支配的已证可行组合、方案及紧邻小一档的复算，grid 为全部已查格。即使非单调，也按整个网格比较。complete 为真才可断言给定档位上边界完整。默认最多 400 格、30 秒，时间在回调间检查，每次搜索须另设上限。

timeline 按字典插入顺序处理，originals 不能用保留名 __prior__。若前一版没有可行点，则下一版 forced 为空。固定域、相同可调量和同一原案集才共用一次调用。原案在某版尚未出现时应另行分开。最少改动按字段计数，若超过解释范围就报告真实改动和影响。

## E　逐版查重与安全替换

```python
from evidence import deliver
rules = [{"path":"/audits", "keys":["/scenario","/id","/version"],
          "required_rows":[[s,i,v] for s in stages for i,v in source_ids]}]
report = deliver(case, result, "/app/output/result.json", expected, tables=rules)
```

示意中仅当合同要求全组合时才取笛卡尔积。source_ids 应从原案清单独立提取，不能用被检查的结果反推。按原类型用整数或字符串键，按出现次数比，行可换序。嵌套数组分表检查，或先在工作区展开后用 coverage。tables 也可放入 evidence.py 的第三个参数文件。deliver 适合完整修订，先序列化、回读检查，通过才替换，written 为假时原交付仍在，修复 errors 后重跑。review 必须另查。它不判断语义、权限和附件，不会替你保存部分结果。
