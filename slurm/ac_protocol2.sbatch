#!/bin/bash
# 协议 2（新运行框架和七类判分）启用前的集群验收。提交：sbatch slurm/ac_protocol2.sbatch
#SBATCH --job-name=acproto2
#SBATCH --account=hongmeilab
#SBATCH --partition=cpuPartition
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --time=01:30:00
#SBATCH --output=logs/%x_%j.out

set -euo pipefail
source /mnt/hpc/home/wanghongmei/anaconda3/etc/profile.d/conda.sh
conda activate griddc
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
git rev-parse --short HEAD
echo "== 测试 =="
python -m pytest -q -W ignore bench_tests/test_protocol2.py bench_tests/test_bench.py
echo "== 验收 =="
python scripts/ac_protocol2_acceptance.py --limit 600
echo "== 全部完成 =="
