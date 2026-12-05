#!/bin/bash
cd "$(dirname "$0")"
for t in m02 m03 m04 m05 m06 m07 m08 m09 m10 m11 m12 m13; do ./reset_tenant.sh $t; ./run_one.sh v2d_20_$t $t 10000 -rate 20 -bg 200 -pre 15s -post 12s -probe 0; done
echo done > results/batchG.done
