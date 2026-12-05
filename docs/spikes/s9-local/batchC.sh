#!/bin/bash
cd "$(dirname "$0")"
for t in m15 m16 m17; do ./reset_tenant.sh $t; ./run_one.sh h8_rb_10k_$t $t 10000 -rate 200 -bg 200 -pre 10s -post 20s -rollback -probe 0; done
for t in b04 b05; do ./reset_tenant.sh $t; ./run_one.sh h8_rb_100k_$t $t 100000 -rate 200 -bg 200 -pre 10s -post 20s -rollback -probe 0; done
i=3; for t in b01 b02 b03; do i=$((i+3)); ./reset_tenant.sh $t; ./run_one.sh h6_100k_idx_r$i $t 100000 -rate 200 -bg 200 -pre 15s -post 12s -probe 2s; done
for t in m18 m19 m20; do ./reset_tenant.sh $t; ./run_one.sh h13_10k_$t $t 10000 -rate 200 -bg 200 -pre 10s -post 12s -fallback -probe 0; done
./reset_tenant.sh b06; ./run_one.sh h13_100k_b06 b06 100000 -rate 200 -bg 200 -pre 10s -post 12s -fallback -probe 0
echo done > results/batchC.done
