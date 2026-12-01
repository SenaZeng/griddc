#!/bin/bash
# 一道正式题的补充分析：离线对照（文档 21）、容差带（文档 22）、敏感性（文档 17），做完后汇总进 key（finalize）。
# 都不调用模型，不参与判分。一个作业做一道题，四步依次做；任何一步核对不符就停下，不做汇总。
# 公开题：
#   for t in AC11 AC12 AC13 AC14 AC15 AC16 AC17 AC18; do sbatch --export=ALL,TASK=$t slurm/ac_supplement.sbatch; done
# 保留题（日志必须写到仓库之外的不公开目录，输出路径在提交时用命令行给出）：
#   for t in AC51 AC52 AC53 AC54 AC55 AC56 AC57 AC58; do sbatch --export=ALL,TASK=$t -o ~/griddc_private/logs/%x_%j.out slurm/ac_supplement.sbatch; done
# 空缺的题号不要提交。中断或超时后原样再提交即可，但各步会从头重算（单步用时见文档 27）。
#SBATCH --job-name=acsupp
#SBATCH --account=hongmeilab
#SBATCH --partition=cpuPartition
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --time=24:00:00
#SBATCH --output=logs/%x_%j.out

set -euo pipefail
source /mnt/hpc/home/wanghongmei/anaconda3/etc/profile.d/conda.sh
conda activate griddc
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
: "${TASK:?需要用 --export=ALL,TASK=AC11 指定题号}"
python scripts/ac_supplement.py ladder-questions --task "$TASK"
python scripts/ac_supplement.py band --task "$TASK"
python scripts/ac_supplement.py sens --task "$TASK" --workers 8
python scripts/ac_supplement.py finalize --task "$TASK"
echo "== 完成 =="
