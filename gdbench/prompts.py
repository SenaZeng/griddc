"""题面生成。题面只给规则和数据，不给解法。"""

COMMON = """# 任务 {task_id}

你是一名电力系统工程师。请根据本目录下的数据文件完成下面的计算，把答案写入 `answer.json`，并保留你用来求解的脚本。

## 数据文件

| 文件 | 内容 |
|---|---|
| `network.json` | pandapower 网络（用 `pandapower.from_json` 读入）。其中的负荷值是系数 h = 1 时各母线的负荷 |
| `generators.csv` | 全部机组：编号、所在母线、最大出力（MW）。**机组范围和最大出力以此表为准** |
| `limits.csv` | 全部支路：编号、起止母线、正常限额、事故后限额（MW）。**支路限额以此表为准**，不使用网络文件里的电流限额 |
| `load_profile.csv` | 第 1 到第 T 小时的负荷水平系数 h(t)，本题 T = {hours} |
| `task.json` | 本题参数的结构化副本，内容与下文一致 |

支路编号的含义：`line_3` 指 `net.line` 中索引为 3 的线路，`trafo_1` 指 `net.trafo` 中索引为 1 的变压器。同起止母线之间可能有两回线路，它们是不同的支路。

## 规则

1. **潮流模型。** 直流潮流，以 `pandapower.rundcpp` 的线性化模型为准。不考虑无功、电压和网损。限额表中的数值直接作为有功潮流的上限。
2. **负荷。** 第 t 小时，每条母线的背景负荷 = h(t) × 网络文件中该母线的负荷。
3. **数据中心。** 接在母线 {bus}（pandapower 母线索引），只消耗有功功率，从电网取用的功率不能为负。
4. **机组。** 每台机组的出力在 0 到其最大出力之间。每小时全部机组出力之和等于全网背景负荷加数据中心功率。网络文件里各机组原有的出力不是本题的发电安排；计算潮流时，各母线的发电注入完全由本题规定的机组出力决定。
5. **发电规则。** {rule_text}
6. **正常状态。** 每条支路有功潮流的绝对值不超过其正常限额。
{n1_text}{flex_text}
## 问题

{question}

## 答案格式

{answer_format}
"""

RULE_A = "规则 A：每小时，每台机组的出力 = 该机组最大出力 × （全网背景负荷 + 数据中心功率）÷ 全部机组最大出力之和。"
RULE_B = "规则 B：各机组出力可以自由安排，只需满足本节其他各条。不考虑最小出力、启停和爬坡。"

N1 = """7. **N-1 安全。** 从全部支路都在运行的网络出发，对任意一条支路单独停运的情形，其余每条支路有功潮流的绝对值不超过其事故后限额。停运前后，各机组出力和数据中心功率保持不变（预防性，不允许事故后重新调度）。如果某条支路停运后网络不再连通（分成两个或更多互不相连的部分），这种停运情形不在考虑范围内。{lte}
"""

FLEX = """{n}. **柔性条款。** 数据中心额定功率为 P。第 t 小时可以推迟一部分任务，功率记为 d(t)；也可以补算此前推迟的任务，功率记为 r(t)。
   - 第 t 小时数据中心从电网取用的功率为 P − d(t) + r(t)，补算时可以高于 P。
   - 0 ≤ d(t) ≤ {phi_text}，0 ≤ r(t) ≤ {rho} × P。
   - 记 C(t) = d(1) + … + d(t)，R(t) = r(1) + … + r(t)。对每个小时 t，要求 C(t − {D}) ≤ R(t) ≤ C(t)，其中 t ≤ {D} 时 C(t − {D}) 取 0。含义是：不能提前补算；每一份推迟的任务最迟在 {D} 小时后补完。
   - 期末没有积压：R(T) = C(T)。
   - 同一小时 d(t) 和 r(t) 可以同时大于 0。{eps_text}
"""


def render(task: dict) -> str:
    kind, n1 = task["kind"], task["n1"]
    rule_text = RULE_A if task["rule"] == "A" else RULE_B
    multi = task["hours"] > 1
    n1_text = N1.format(lte="事故后限额是长期事故限额，逐小时分别校核。" if multi else "") if n1 else ""
    flex_text = ""
    if kind in ("flex", "plan", "min_phi"):
        phi_text = f"{task['phi']} × P" if "phi" in task else "φ × P（φ 是待求的比例）"
        eps_text = f"\n   - 全时段推迟电量之和不超过 {task['eps']} × P × T。" if task.get("eps") is not None else ""
        flex_text = FLEX.format(n=8 if n1 else 7, phi_text=phi_text, rho=task["rho"], D=int(task["D"]), eps_text=eps_text)
    sec = "正常状态和全部 N-1 情形" if n1 else "正常状态"
    num_fmt = '`{"value": 数值}`，单位 MW。只写数值，不要带单位或文字，例如 `{"value": 202.36}`。'
    if kind == "rigid":
        when = f"数据中心在全部 {task['hours']} 个小时以恒定功率运行。" if multi else "只考虑给定的这一个时刻。"
        q = f"{when}在{sec}都满足上述规则的前提下，数据中心的功率最大可以是多少？"
        fmt = num_fmt
        if task["rule"] == "B" and not multi:
            q += "请同时给出达到这个功率时各机组的出力。"
            fmt = ('`{"value": 数值, "dispatch": {"gen_0": 数值, "sgen_0": 数值, ...}}`，单位 MW。'
                   "`dispatch` 必须包含 `generators.csv` 中的全部机组。只写数值，不要带单位或文字。"
                   "机组出力会交给校验程序检查：是否在出力范围内、是否功率平衡、各支路是否越限。")
    elif kind == "tight_set":
        q = (f"只考虑给定的这一个时刻，数据中心的功率取满足上述规则的最大值。在这个功率下，哪些约束的潮流达到了对应限额的 99.9% 及以上？"
             "请列出全部。每个约束用“被监视的支路”和“停运的支路”表示；正常状态下的约束，停运支路填 null。"
             "如果全部机组出力之和达到最大出力之和的 99.9% 及以上，另加一项 `generation_adequacy`。")
        fmt = '`{"constraints": [{"branch": "line_3", "outage": "line_7"}, ...]}`。发电充裕性写作 `{"branch": "generation_adequacy", "outage": null}`。'
    elif kind == "sensitivity":
        q = (f"现在把支路 `{task['branch']}` 的正常限额改为 {task['new_limits'][0]} MW、事故后限额改为 {task['new_limits'][1]} MW，"
             f"其余数据不变。只考虑给定的这一个时刻，在{sec}都满足上述规则的前提下，数据中心的功率最大可以是多少？")
        fmt = num_fmt
    elif kind == "flex":
        q = (f"在{sec}都满足上述规则的前提下，数据中心的额定功率 P 最大可以是多少？"
             "另外请给出不使用柔性条款（d 和 r 恒为 0）时的最大功率。")
        fmt = ('`{"value": 数值, "rigid_value": 数值}`，单位 MW。`value` 是使用柔性条款时的最大额定功率，'
               "`rigid_value` 是不使用柔性条款时的最大功率。只写数值，不要带单位或文字。")
    elif kind == "plan":
        q = (f"数据中心的额定功率 P = {task['P']} MW。请给出一份逐小时的推迟与补算计划，使它在{sec}都满足上述规则，"
             "并使全时段推迟电量之和 d(1) + … + d(T) 尽可能小。")
        fmt = f'`{{"d": [T 个数], "r": [T 个数]}}`，单位 MW，T = {task["hours"]}。计划先由校验程序检查是否合规，合规的计划再按推迟电量与最小值的差距计分。'
    else:
        q = (f"数据中心的额定功率 P = {task['P']} MW。要使它在{sec}都满足上述规则，可推迟比例 φ 最小需要多少？")
        fmt = '`{"value": 数值}`，φ 用小数表示，例如 `{"value": 0.185}`。只写数值，不要带百分号或文字。'
    return COMMON.format(task_id=task["task_id"], hours=task["hours"], bus=task["bus"], rule_text=rule_text,
                         n1_text=n1_text, flex_text=flex_text, question=q, answer_format=fmt)
