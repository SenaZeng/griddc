"""第 1 步：生成全年背景状态并缓存（只需运行一次）。
用法：python scripts/prepare.py --config configs/rts24_base.yaml
"""
import argparse

from griddc import network, tasks

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    a = ap.parse_args()
    cfg = tasks.load_config(a.config)
    p = network.save_background(network.build_background(cfg), cfg)
    print(f"背景状态已保存：{p}")
    print(f"任务总数：{len(tasks.expand_tasks(cfg))}")
