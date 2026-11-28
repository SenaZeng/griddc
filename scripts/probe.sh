#!/bin/bash
# 对一个模型跑若干道题、若干次重复。已有记录的组合会跳过，可以中断后接着跑。
# 用法：scripts/probe.sh <记录名> <模型名> <接口地址> <密钥环境变量名> "<题目列表>" "<重复编号>" ['附加请求体 JSON']
# 例：  scripts/probe.sh deepseek-v4-pro deepseek-v4-pro https://api.deepseek.com DEEPSEEK_API_KEY "T01 T04 T08" "1"
# 题目目录和记录目录可用环境变量改：SANDBOX=sandbox_doc RUNS=runs_doc scripts/probe.sh ...
# ISOLATION=slurm 时，模型写的代码经 srun 在计算节点的容器里运行（计算节点没有外网）。先用 salloc 取得一个分配再启动本脚本。
set -u
LABEL=$1; MODEL=$2; URL=$3; KEYENV=$4; TASKS=$5; REPS=$6; EXTRA=${7:-}
SANDBOX=${SANDBOX:-sandbox}; RUNS=${RUNS:-runs}; ISOLATION=${ISOLATION:-singularity}; SRUN_ARGS=${SRUN_ARGS:-}
mkdir -p "$RUNS/$LABEL"
LOCK="$RUNS/$LABEL/.lock"
if ! mkdir "$LOCK" 2>/dev/null; then
  echo "$RUNS/$LABEL 已有一个试测进程在运行（或上次异常退出）。确认没有进程在跑之后，删除 $LOCK 再启动。"; exit 1
fi
trap 'rmdir "$LOCK" 2>/dev/null' EXIT
for rep in $REPS; do
  for t in $TASKS; do
    out="$RUNS/$LABEL/$t/rep$rep"
    [ -e "$out/meta.json" ] && { echo "跳过 $LABEL $t rep$rep（已有记录）"; continue; }
    rm -rf "$out"     # 清掉上次中断留下的半截记录
    python -m gdbench.runner --task "$SANDBOX/$t" --model "$MODEL" --label "$LABEL" --base-url "$URL" \
        --key-env "$KEYENV" --rep "$rep" --out "$out" --isolation "$ISOLATION" ${SRUN_ARGS:+--srun-args "$SRUN_ARGS"} ${EXTRA:+--extra "$EXTRA"}
  done
done
