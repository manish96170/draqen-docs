import csv,sys,glob,json
def gaps(f):
    rows=[(int(r[2]),r[1]) for r in csv.reader(open(f))]
    rows.sort()
    out=[]
    for (t0,d0),(t1,d1) in zip(rows,rows[1:]):
        if d0!=d1: out.append((d0+'->'+d1,t1-t0))
    # also max gap overall
    mg=max((b[0]-a[0] for a,b in zip(rows,rows[1:])),default=0)
    return out,mg
for pat in sys.argv[1:]:
    for f in sorted(glob.glob('results/'+pat+'.journal.csv')):
        o,mg=gaps(f); print(f.split('/')[-1][:-12],o,'maxgap',mg)
