#!/bin/bash
# 基础审计（文档 16）：题目文件核对、手算算例、定向检查、变异测试。提交：sbatch slurm/ac_audit.sbatch
# 任何一步不通过，脚本立即停止（set -e；各脚本不通过时以非零状态退出）。
# 变异测试的结果目录里有一份 AC01 的参考方案，属于答案材料，所以放在不被 git 跟踪的 bench_out_ac/keys/ 下面。
#SBATCH --job-name=acaudit
#SBATCH --account=hongmeilab
#SBATCH --partition=cpuPartition
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=8G
#SBATCH --time=06:00:00
#SBATCH --output=logs/%x_%j.out

set -euo pipefail
source /mnt/hpc/home/wanghongmei/anaconda3/etc/profile.d/conda.sh
conda activate griddc
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python -c "import numpy, scipy, pandapower, sys; print(sys.version.split()[0], numpy.__version__, scipy.__version__, pandapower.__version__)"
git rev-parse --short HEAD
echo "== 1 题目文件核对 =="
python scripts/ac_check_task_files.py bench_out_ac/tasks/AC01 bench_out_ac/keys/AC01.json
python scripts/ac_check_task_files.py
echo "== 2 手算算例和定向检查 =="
python -m pytest -q -W ignore bench_tests/test_audit_hand.py bench_tests/test_audit_kill.py
echo "== 3 变异测试（正式） =="
python scripts/ac_mutation.py bench_out_ac/keys/audit_mutation --workers 8
echo "== 4 变异测试（只用审计之前的测试，统计原有覆盖） =="
python scripts/ac_mutation.py bench_out_ac/keys/audit_mutation --workers 8 --old
echo "== 全部完成 =="
