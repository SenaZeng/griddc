"""基础审计 1.7、1.8：题目文件核对。

1.7  题目目录里的文件与 key 里冻结时记下的哈希是否一致；与按代码重新生成的是否一致。
1.8  network.json 在不同 pandapower 版本下文件哈希可能不同（文件格式带版本信息），这不等于物理数据不同。
     所以另外算一个"物理数据摘要"：只取潮流用到的数值列，按固定顺序和固定精度写成文本再取哈希。两台机器上的摘要相同，才说明数据相同。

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

COLS = dict(bus=["vn_kv"], load=["bus", "p_mw", "q_mvar", "scaling"], gen=["bus", "p_mw", "vm_pu", "max_p_mw", "min_q_mvar", "max_q_mvar"],
            ext_grid=["bus", "vm_pu", "max_p_mw", "min_q_mvar", "max_q_mvar"],
            line=["from_bus", "to_bus", "length_km", "r_ohm_per_km", "x_ohm_per_km", "c_nf_per_km", "max_i_ka", "parallel"],
            trafo=["hv_bus", "lv_bus", "sn_mva", "vn_hv_kv", "vn_lv_kv", "vk_percent", "vkr_percent", "pfe_kw", "i0_percent", "shift_degree",
                   "tap_pos", "tap_neutral", "tap_step_percent", "parallel"])


def physical_digest(network_json) -> str:
    n = pp.from_json(str(network_json))
    rows = [f"sn_mva={float(n.sn_mva):.10g};f_hz={float(n.f_hz):.10g}"]
    for tab, cols in COLS.items():
        df = n[tab]
        for i in df.index:
            rows.append(tab + ";" + str(int(i)) + ";" + ";".join(f"{c}={float(df.at[i, c]):.10g}" if c in df.columns and df.at[i, c] == df.at[i, c] else f"{c}=nan" for c in cols))
    return hashlib.sha256("\n".join(rows).encode()).hexdigest()[:16]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    print("pandapower", pp.__version__)
    tmp = Path(tempfile.mkdtemp())
    if len(sys.argv) < 2:
        write_ac_instance(tmp, 27)
        print("按当前代码生成（母线 27）：物理数据摘要", physical_digest(tmp / "network.json"))
        for f in ("limits_ac.csv", "generators_ac.csv", "task_ac.json"):
            print(f"  {f} {sha(tmp / f)[:16]}")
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
    if len(sys.argv) > 2:
        key = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
        now = {p.name: sha(p) for p in sorted(tdir.iterdir()) if p.is_file()}
        same = now == key["hashes"]
        ok &= same
        print("与 key 里冻结时的哈希：", "全部相同" if same else f"不同：{sorted(k for k in set(now) | set(key['hashes']) if now.get(k) != key['hashes'].get(k))}")
    print("结论：", "通过" if ok else "不通过")


if __name__ == "__main__":
    main()
