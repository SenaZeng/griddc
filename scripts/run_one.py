"""第 2 步：运行单个任务（一条母线、一种发电规则）。集群作业阵列调用的就是它。
用法：python scripts/run_one.py --config configs/rts24_base.yaml --task-id 0
      python scripts/run_one.py --config ... --count      # 只打印任务总数
"""
import argparse

from griddc import tasks

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--task-id", type=int)
    ap.add_argument("--count", action="store_true")
    a = ap.parse_args()
    cfg = tasks.load_config(a.config)
    all_tasks = tasks.expand_tasks(cfg)
    if a.count:
        print(len(all_tasks))
    else:
        res = tasks.run_task(cfg, all_tasks[a.task_id])
        p = tasks.save_result(cfg, res)
        r0 = res["rows"][0]
        print(f"任务 {a.task_id} 完成：母线 {r0['bus']}，规则 {r0['dispatch']}，"
              f"刚性 {r0['p_rigid_mw']} MW，柔性 {r0['p_flex_mw']} MW（eps={r0['eps']}），"
              f"用时 {res['runtime_s']} 秒 -> {p}")
