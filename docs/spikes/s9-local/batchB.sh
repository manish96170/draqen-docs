#!/bin/bash
cd "$(dirname "$0")"
i=0
for t in b01 b02 b03; do i=$((i+1)); ./reset_tenant.sh $t; ./run_one.sh h6_100k_200_r$i $t 100000 -rate 200 -bg 200 -pre 15s -post 12s -probe 2s; done
for r in 50 200 500; do ./reset_tenant.sh m01; ./run_one.sh h10_rate$r m01 10000 -rate $r -bg 200 -pre 60s -cut=false -probe 0; done
./reset_tenant.sh m01; ./run_one.sh h10_emptypool_rate200 m01 10000 -rate 200 -bg 0 -pre 60s -cut=false -probe 0
./reset_tenant.sh m01; ./run_one.sh h3_long m01 10000 -rate 200 -bg 200 -pre 120s -cut=false -probe 1s
for k in 1 2 3; do ./reset_tenant.sh m01; ./run_one.sh h8_abort_r$k m01 10000 -rate 0 -bg 200 -pre 8s -abort -probe 0; done
for t in m15 m16 m17; do ./reset_tenant.sh $t; ./run_one.sh h8_rb_10k_$t $t 10000 -rate 200 -bg 200 -pre 10s -post 20s -rollback -probe 0; done
for t in b04 b05; do ./reset_tenant.sh $t; ./run_one.sh h8_rb_100k_$t $t 100000 -rate 200 -bg 200 -pre 10s -post 20s -rollback -probe 0; done
for t in m18 m19 m20; do ./reset_tenant.sh $t; ./run_one.sh h13_10k_$t $t 10000 -rate 200 -bg 200 -pre 10s -post 12s -fallback -probe 0; done
./reset_tenant.sh b06; ./run_one.sh h13_100k_b06 b06 100000 -rate 200 -bg 200 -pre 10s -post 12s -fallback -probe 0
echo done > results/batchB.done
