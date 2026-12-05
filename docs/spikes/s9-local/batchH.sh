#!/bin/bash
# rerun with the extended oracle (exactly-once row counts + commit-timestamp placement windows)
cd "$(dirname "$0")"
i=0
for t in m02 m03 m04 m05 m06 m07 m08 m09 m10 m11; do i=$((i+1)); ./reset_tenant.sh $t; ./run_one.sh v3_h6_10k_200_r$i $t 10000 -rate 200 -bg 200 -pre 15s -post 12s -probe 1s; done
for t in m12 m13 m14; do i=$((i+1)); ./reset_tenant.sh $t; ./run_one.sh v3_h6_10k_20_r$i $t 10000 -rate 20 -bg 200 -pre 15s -post 12s -probe 1s; done
for t in b01 b02 b03; do i=$((i+1)); ./reset_tenant.sh $t; ./run_one.sh v3_h6_100k_200_r$i $t 100000 -rate 200 -bg 200 -pre 15s -post 12s -probe 2s; done
for t in m15 m16 m17; do ./reset_tenant.sh $t; ./run_one.sh v3_h8_rb_10k_$t $t 10000 -rate 200 -bg 200 -pre 10s -post 30s -rollback -probe 0; done
for t in b04 b05; do ./reset_tenant.sh $t; ./run_one.sh v3_h8_rb_100k_$t $t 100000 -rate 200 -bg 200 -pre 10s -post 30s -rollback -probe 0; done
echo done > results/batchH.done
