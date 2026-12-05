import json,glob,sys
pat=sys.argv[1]
for f in sorted(glob.glob('results/'+pat+'.json')):
    d=json.load(open(f)); s=d['steps_ms']
    print(f.split('/')[-1][:-5], 'copy',round(d['copy_s'],1),'lagp95',round(d['lag_p95_s'],2),'max',round(d['lag_max_s'],2),'freeze',d['freeze_ms'],'cut',round(d['cutover_total_ms']),
      'steps',{k[:1]:round(v) for k,v in s.items()},'lost',d['lost'],'dup',d['dup_wrong_db'],'dq001',d['dq001'],'dq002',d['dq002_rejects'],'retry',d['retried_ok'],'503',d['e503'],'p2s',d['post_flip_2s_ok'],d['post_flip_2s_retried'],d['post_flip_2s_503'],'wr',d['wrong_db_reads'],'/',d['reads'],'orph',d['orphans_max_during_copy'],d['orphan_probes_after_sync_nonzero'],d['partial_tx_probes_after_sync_nonzero'],'conn',d['conn_src_max'],d['conn_dst_max'],d['notes'] if d.get('notes') else '')
