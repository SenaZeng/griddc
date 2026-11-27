#!/bin/bash
#SBATCH --job-name=griddc-collect
#SBATCH --account=hongmeilab
#SBATCH --partition=cpuPartition
#SBATCH --ntasks=1
#SBATCH --mem=2G
#SBATCH --time=00:10:00
#SBATCH --output=logs/%x_%j.out

set -euo pipefail

source /mnt/hpc/home/wanghongmei/anaconda3/etc/profile.d/conda.sh
conda activate griddc
python scripts/collect.py --config "$CONFIG"
