# 复算接口与反例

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
