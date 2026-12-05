#!/bin/bash
cd "$(dirname "$0")"
for t in m15 m16 m17; do ./reset_tenant.sh $t; ./run_one.sh h8_rb_10k_$t $t 10000 -rate 200 -bg 200 -pre 10s -post 30s -rollback -probe 0; done
for t in b04 b05; do ./reset_tenant.sh $t; ./run_one.sh h8_rb_100k_$t $t 100000 -rate 200 -bg 200 -pre 10s -post 30s -rollback -probe 0; done
echo done > results/batchE.done
