# 从约束表到可复算交付

## 同长作业快速路径

```python
from blocks import amount, arrange, invoice, shortlist, rescue, scalar
# 核对本案取值后，组织单机连续作业
t = arrange(windows, count, minutes_each)
b = invoice(fixed_fee, {"read":(total_reads,per_read)}, {"pad":(need,stock,pack,package_price)})
# 仅在原案材料已经购入、已付款、其余作业已占用或已完成时
retry = rescue(b,b["total"],unreserved_windows,detected_at,minutes_each,
               {"read":(extra_reads,per_read)},{"pad":extra_need})
```

用整数时间格。arrange 的 intervals 对不可排方案只保留装得下的部分，missing 是欠排数，capacity 按窗给整批上界，extend_last 只改变最后窗口的终点。无开放窗时无法定义延长量。invoice 按 SKU 合并一次，items 中含购入包数 packs、结余 remaining 和小计 subtotal。可单独加入其他费项。rescue 用原账单的结余及同一计价，保留所有沉没支出，返回 additional、total、future、job。重买价格、固定费、耗材共享或预约约束改变时需改模型。

shortlist(domains,evaluate) 返回 total、checked、feasible、decisive 和 top（前两项各含 point、loss、details）。硬条件值 True、False、None 表示通过、失败、未知，排序为最小化的数值序列。原提案须另调用 evaluate 并查域。用 json.dumps(data,default=scalar,allow_nan=False) 保留 JSON 数值，需舍入时按合同先明确定义。整个 blocks.py 不依赖本目录其他模块。

## 在实际目录调用

随包 Python 3.9+ 标准库，不联网。设 `S=/skills/weekly-skill` 或实际安装根目录。先读源，写本案的 `solve.py`，以下命令在工作目录运行。若已知其他路径，替换为实际值。例程只演示接口。

```sh
python3 "$S/example.py"
PYTHONPATH="$S" python3 solve.py
python3 "$S/verify.py" /input/case.json /app/output/result.json
```

```python
import json
from decimal import Decimal
from pathlib import Path
from planner import q, item, check, book, search, evaluate_row
case = json.loads(Path("/input/case.json").read_text(encoding="utf-8-sig"), parse_float=Decimal)
```

1. 把每个硬条件抄成 `编号 / 文件定位 / 单位基准 / 比较符 / 原始限值或离散集 / 作用层级 / 生效版本`，同一量分清总量、每组、每批、每孔或每次。先做单位换算，再比较。核对百分数与百分点、总时长与占机时、设置和实际可读范围。因素的单独允许值还要经过联合兼容性、对照完整性、最小有效 n 和科学适用性判定。
2. 以运行行作计数基础。独立 n、技术次数、样本制备、空白/标准/质控、废弃、失败补测分别计数。按合同确定是否逐批重置、是否已含对照、预留是否硬性。按 SKU 和可共享范围聚合再扣一次库存、算整包。固定费、最低消费、分时计费、容量跨批、税、损耗和取整时点完全按题。分开现金支出与已有库存价值。总和再由逐行明细反算。
3. 对每个版本写纯函数 `evaluate(point)` 返回 `(具名硬约束字典, 数值排序元组, 复算明细)`。字典每项含 `ok` 取 True、False 或 None（未知）。`evaluate_row(point,evaluate)` 可直接审原版，不经过域过滤，在回调中显式检查域。原版缺项只计算仍有依据的部分，不能补零。用闭包分别绑定原合同和修订合同，勿在多次评估间消耗同一库存对象。
4. `search(domains,evaluate,seconds=15,limit=200000,visit=None)` 的 domains 是参数到非空、不重复的标量列表、元组或 range 的映射。固定设计用空字典。复杂选项以 ID 映射到实际记录。按题目目标顺序**最小化**数值元组，最大化项取负号。并列数 ties_seen 与第一项一并保留，不虚构唯一最优。必要时用 visit 回调收集所有可行项、并列项或流式保存淘汰记录。显式限制规模，巨大空间先分层剪枝，给剪枝依据和剩余界，不能将抽样称穷举。单次回调也要限时。
5. `total/checked/feasible/unresolved` 对应域大小、已查、有证可行、未证伪且缺信息。某硬约束已违反时即淘汰，其他未知仍见该行。failure_counts 逐条件计数，可重叠。first_failure 存各条件首个反例，fewest_failed 是已知违规条数最少的一个反例，不证明最小物理放宽量。只有模型涵盖全部硬条件、域完整且 decisive 为真才可宣称全域判定。若需证明最少增资，在其他约束全满足的点上最小化正缺口，再以新上限回代。不要用高频违规代替无解证据。
6. 给赢家、最接近的可行替代或不可行反例各一行 `参数 → 数量 → 分项 → 瓶颈余量 → 对结论的影响`。按需检查刚好等于边界、上/下一个合法值、去掉一个关键资源或对照的后果。合同有验证算法、特定模拟或单位要求时实际实现并记录结果，以下工具只作辅助。

## 算术与排程接口

- `q("0.12")` 为精确有理数。十进制从字符串/Decimal 转入，避免先用浮点做运算。`item(need,price,pack=1,stock=0)` 按整包价算数量、使用库存、余量和金额。散装连续计费直接乘。成本未知用未知检查，不送入 item。`check(actual,op,limit,unit,source)` 支持 <=、>=、<、>、==、in，缺任一端返回未知。数值比较先统一单位与类型；相等和集合按 Python 原值比。正余量为宽裕，严格不等式余量为零仍失败。
- `book(windows,jobs,max_nodes=10000)` 对小型、独占、非抢占任务在整数时间格上枚举可用顺序并尽早开工。格式见 example.py。各资源开放区间 [起,止) 有序不重叠，每个任务须在所有指定资源上同时连续装入各自一个窗口。相邻可跨的窗口须先合并；停机先扣除。空窗口代表明确不可用，未知排期须另标。只表示前置完成后才能开始，返回首个可行排程，不保证最短。并行看最长完成时间，机时按各资源占用累计。检查逐任务窗口包含、前置关系、交叠与跨日时区。多容量、可拆分、切换开销、最大间隔、精确工期优化等按合同另建模。节点耗尽 ok=None。
- 错误、缺参数或不能表示的公式应显式补模型或报告受影响项。将中间 Fraction 转换为合同要求的数值，保留分子/分母或公式作旁证。按约定精度最后舍入，JSON 用 `allow_nan=False`，不把所有数字转为字符串。
- verify.py 检查 UTF-8 JSON、重复键、非有限数、原 case_id，以及简单字段列表或常见 JSON Schema 子集的必填、类型、枚举、长度、边界。额外必填顶层键可作为命令尾部参数。描述型合同、嵌套引用、复杂模式、附件和语义需另查。若有标准 schema 与可用的完整验证器，优先同时运行。零退出只说明未发现所查结构错误。
