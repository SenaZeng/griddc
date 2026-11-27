"""在本机上跑完全部任务（小算例调试用）。
用法：python scripts/run_local.py --config configs/rts24_base.yaml --jobs 4
"""
import argparse
from concurrent.futures import ProcessPoolExecutor

from griddc import network, tasks


def _one(args):
    cfg, task = args
    res = tasks.run_task(cfg, task)
    tasks.save_result(cfg, res)
    return res["task"]["task_id"]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--jobs", type=int, default=1)
    a = ap.parse_args()
    cfg = tasks.load_config(a.config)
    network.save_background(network.build_background(cfg), cfg)
    all_tasks = tasks.expand_tasks(cfg)
    with ProcessPoolExecutor(a.jobs) as ex:
        for i, tid in enumerate(ex.map(_one, [(cfg, t) for t in all_tasks]), 1):
            print(f"\r{i}/{len(all_tasks)}", end="", flush=True)
    print("\n全部完成")
