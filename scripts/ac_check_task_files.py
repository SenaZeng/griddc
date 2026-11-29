"""基础审计 1.7、1.8：题目文件核对。

1.7  题目目录里的文件与 key 里冻结时记下的哈希是否一致；与按代码重新生成的是否一致。
1.8  network.json 在不同 pandapower 版本下文件哈希可能不同（文件格式带版本信息），这不等于物理数据不同。
     所以另外算一个"物理数据摘要"：只取潮流用到的数值列，按固定顺序和固定精度写成文本再取哈希。两台机器上的摘要相同，说明纳入摘要的字段相同；摘要覆盖潮流用到的全部字段，并另外检查不支持的元件表为空。
     某一列在一个版本里不存在、在另一个版本里存在时，摘要会不同，这时要人工看差在哪一列。

用法：python scripts/ac_check_task_files.py [bench_out_ac/tasks/AC01] [bench_out_ac/keys/AC01.json]
没有参数时只打印按当前代码生成的母线 27 题目的摘要（用于和另一台机器比）。
"""
import hashlib
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pandapower as pp                                  # noqa: E402
from gdbench.ac_instance import write_ac_instance       # noqa: E402

# 摘要覆盖潮流计算实际用到的全部字段（数值列按 10 位有效数字，文字列原样）。
COLS = dict(bus=["vn_kv", "in_service"],
            load=["bus", "p_mw", "q_mvar", "scaling", "in_service", "const_z_p_percent", "const_z_q_percent", "const_i_p_percent", "const_i_q_percent"],
            gen=["bus", "p_mw", "vm_pu", "min_p_mw", "max_p_mw", "min_q_mvar", "max_q_mvar", "scaling", "in_service", "slack"],
            ext_grid=["bus", "vm_pu", "va_degree", "min_p_mw", "max_p_mw", "min_q_mvar", "max_q_mvar", "in_service"],
            line=["from_bus", "to_bus", "length_km", "r_ohm_per_km", "x_ohm_per_km", "c_nf_per_km", "g_us_per_km", "max_i_ka", "df", "parallel", "in_service"],
            trafo=["hv_bus", "lv_bus", "sn_mva", "vn_hv_kv", "vn_lv_kv", "vk_percent", "vkr_percent", "pfe_kw", "i0_percent", "shift_degree",
                   "tap_side", "tap_pos", "tap_neutral", "tap_step_percent", "tap_step_degree", "df", "parallel", "in_service"])
# 两套校验器和参考解程序都不支持、因此必须为空的元件表（网络文件里没有这张表也算空）
MUST_BE_EMPTY = ["shunt", "sgen", "switch", "impedance", "ward", "xward", "trafo3w", "dcline", "storage", "motor", "asymmetric_load",
                 "asymmetric_sgen", "svc", "tcsc", "ssc", "vsc", "line_dc", "bus_dc", "b2b_vsc", "source_dc", "load_dc"]
KNOWN = set(COLS) | set(MUST_BE_EMPTY)


# 不同版本的 pandapower 列名和缺省值写法不同。某一列不存在或为空值时按下面的缺省值计，使摘要只反映物理数据。
DEFAULTS = dict(const_z_p_percent=0.0, const_z_q_percent=0.0, const_i_p_percent=0.0, const_i_q_percent=0.0, g_us_per_km=0.0, df=1.0, scaling=1.0,
                va_degree=0.0, tap_step_degree=0.0, slack=0.0, in_service=1.0, parallel=1.0, shift_degree=0.0, pfe_kw=0.0, i0_percent=0.0)
OLD_NAMES = dict(const_z_p_percent="const_z_percent", const_z_q_percent="const_z_percent", const_i_p_percent="const_i_percent", const_i_q_percent="const_i_percent")


def _cell(df, i, c):
    src = c if c in df.columns else OLD_NAMES.get(c)
    v = df.at[i, src] if src in df.columns else None
    if v is None or (isinstance(v, float) and v != v):
        v = DEFAULTS.get(c)
        if v is None:
            return f"{c}=nan"
    if isinstance(v, str):
        return f"{c}={v}"
    try:
        return f"{c}={float(v):.10g}"
    except (TypeError, ValueError):
        return f"{c}={v}"


def unsupported(network_json) -> list:
    """返回不支持的内容清单；空清单表示网络里只有摘要覆盖到的六类元件。"""
    import pandas as pd
    n = pp.from_json(str(network_json))
    bad = [f"元件表 {t} 不为空（{len(n[t])} 行）" for t in MUST_BE_EMPTY if t in n and len(n[t])]
    if "tap_changer_type" in n.trafo.columns:
        bad += [f"变压器 {i} 的分接头类型为 {v}" for i, v in n.trafo.tap_changer_type.items() if str(v) not in ("Ratio", "None", "nan")]
    for k in n.keys():                                     # 清单之外、本程序不认识的非空元件表也报出来
        if isinstance(n[k], pd.DataFrame) and len(n[k]) and not k.startswith(("res_", "_")) and k not in KNOWN \
                and not k.endswith(("_cost", "_geodata", "_characteristic", "_characteristic_table", "_temperature_table")) and k not in ("measurement", "group", "controller", "characteristic"):
            bad.append(f"不认识的非空表 {k}（{len(n[k])} 行）")
    if "controller" in n and len(n["controller"]):
        bad.append("网络里带有控制器")
    return bad


def physical_digest(network_json, detail=False):
    n = pp.from_json(str(network_json))
    parts = {"base": [f"sn_mva={float(n.sn_mva):.10g};f_hz={float(n.f_hz):.10g}"]}
    for tab, cols in COLS.items():
        df = n[tab]
        parts[tab] = [str(int(i)) + ";" + ";".join(_cell(df, i, c) for c in cols) for i in df.index]
    h = lambda rows: hashlib.sha256("\n".join(rows).encode()).hexdigest()[:16]
    total = h([f"{k}:{h(v)}" for k, v in parts.items()])
    return (total, {k: h(v) for k, v in parts.items()}) if detail else total


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    print("pandapower", pp.__version__)
    tmp = Path(tempfile.mkdtemp())
    if len(sys.argv) < 2:
        write_ac_instance(tmp, 27)
        bad = unsupported(tmp / "network.json")
        print("不支持的元件：", "无" if not bad else bad)
        total, parts = physical_digest(tmp / "network.json", detail=True)
        print("按当前代码生成（母线 27）：物理数据摘要", total)
        print("  分表摘要：", " ".join(f"{k}={v}" for k, v in parts.items()))
        for f in ("limits_ac.csv", "generators_ac.csv", "task_ac.json"):
            print(f"  {f} {sha(tmp / f)[:16]}")
        if bad:
            raise SystemExit(1)
        return
    tdir = Path(sys.argv[1])
    task = json.loads((tdir / "task_ac.json").read_text(encoding="utf-8"))
    rules = {k: task[k] for k in ("load_level", "pf", "emerg_factor", "v_base", "v_cont", "v_set", "tol")}
    write_ac_instance(tmp, task["bus"], rules)
    ok = True
    for f in ("network.json", "limits_ac.csv", "generators_ac.csv", "task_ac.json"):
        same = sha(tdir / f) == sha(tmp / f)
        ok &= same or f == "network.json"
        print(f"{f}: 题目目录 {sha(tdir / f)[:16]}  重新生成 {sha(tmp / f)[:16]}  {'相同' if same else '不同'}")
    a, b = physical_digest(tdir / "network.json"), physical_digest(tmp / "network.json")
    print(f"network.json 的物理数据摘要：题目目录 {a}  重新生成 {b}  {'相同' if a == b else '不同'}")
    ok &= a == b
    bad = unsupported(tdir / "network.json")
    print("不支持的元件：", "无" if not bad else bad)
    ok &= not bad
    if len(sys.argv) > 2:
        key = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
        now = {p.name: sha(p) for p in sorted(tdir.iterdir()) if p.is_file()}
        same = now == key["hashes"]
        ok &= same
        print("与 key 里冻结时的哈希：", "全部相同" if same else f"不同：{sorted(k for k in set(now) | set(key['hashes']) if now.get(k) != key['hashes'].get(k))}")
    print("结论：", "通过" if ok else "不通过")
    if not ok:
        raise SystemExit(1)                                # 不通过就以非零状态退出，作业脚本随之停止


if __name__ == "__main__":
    main()
