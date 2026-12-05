#!/bin/bash
cd "$(dirname "$0")"
i=0
for t in m02 m03 m04 m05 m06 m07 m08 m09 m10 m11; do i=$((i+1)); ./reset_tenant.sh $t; ./run_one.sh h6_10k_200_r$i $t 10000 -rate 200 -bg 200 -pre 15s -post 12s -probe 1s; done
for t in m12 m13 m14; do i=$((i+1)); ./reset_tenant.sh $t; ./run_one.sh h6_10k_20_r$i $t 10000 -rate 20 -bg 200 -pre 15s -post 12s -probe 1s; done
echo batchA done > results/batchA.done
