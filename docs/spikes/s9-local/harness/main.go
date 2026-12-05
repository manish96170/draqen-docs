// s9h: local harness for spike S9 (tier move by logical replication).
// One run = load (moving tenant + background tenants) + publication/subscription + optional cut-over, rollback or abort.
package main

import (
	"context"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"math/rand"
	"os"
	"sort"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"
	"github.com/jackc/pgx/v5/pgxpool"
)

var (
	fNegCtl   = flag.Bool("negctl", false, "negative controls: one write injected on the old database after the flip, one acked write that never happened, and one duplicate application of an acked write on the target; the oracle must flag all three")
	fTenant   = flag.String("tenant", "m01", "moving tenant name")
	fN        = flag.Int("n", 10000, "issues of the moving tenant")
	fRate     = flag.Float64("rate", 200, "moving tenant tx/s")
	fBg       = flag.Float64("bg", 200, "background tx/s over other tenants (zipf)")
	fBgN      = flag.Int("bgn", 40, "number of background tenants (o01..)")
	fBgIssues = flag.Int("bgissues", 2000, "issues per background tenant")
	fPre      = flag.Duration("pre", 20*time.Second, "steady replication time before cut-over / end")
	fPost     = flag.Duration("post", 20*time.Second, "load time after cut-over")
	fCut      = flag.Bool("cut", true, "perform cut-over")
	fRollback = flag.Bool("rollback", false, "after cut-over and 'post', roll back through reverse replication")
	fAbort    = flag.Bool("abort", false, "abort before cut-over (drop subscription, purge target)")
	fDstDB    = flag.String("dstdb", "", "target database name (pre-created with schema)")
	fMoveID   = flag.String("moveid", "", "unique id of this invocation; embedded in every replication object name")
	fMoveRec  = flag.String("moverecord", "", "per-invocation record: objects created by THIS invocation are appended here and only these are cleaned up")
	fOwn      = flag.String("ownfile", "", "ownership record of this run (.s9created); required: objects are only mutated when this run created and recorded them")
	fSrcHost  = flag.String("srchost", "", "container name of the source (as seen from the target, e.g. dqs9-<run>-src)")
	fDstHost  = flag.String("dsthost", "", "container name of the target (as seen from the source)")
	fSrcPort  = flag.Int("srcport", 0, "host port of the source (required)")
	fDstPort  = flag.Int("dstport", 0, "host port of the target (required)")
	fReplUser = flag.String("repluser", "dq_repl", "publisher role used in the subscription connection string")
	fOut      = flag.String("out", "", "json result file")
	fInst     = flag.Int("instances", 20, "simulated Lambda instances")
	fTTL      = flag.Duration("ttl", 30*time.Second, "resolver cache TTL")
	fProbe    = flag.Duration("probe", 2*time.Second, "FK/partial-tx probe interval on target (0=off)")
	fNoSub    = flag.Bool("nosub", false, "load only, no replication (baseline)")
	fSubOpts  = flag.String("subopts", "", "extra subscription options")
	fCap      = flag.Duration("copycap", 15*time.Minute, "copy time cap")
	fVerify   = flag.Bool("verify", true, "full verify before freeze")
)

func flagPkgInt(n string, d int, u string) *int { return flag.Int(n, d, u) }

func flagPkgBool(n string, d bool, u string) *bool { return flag.Bool(n, d, u) }

func src(db, user string, port int) string {
	return fmt.Sprintf("postgres://%s@127.0.0.1:%d/%s?pool_max_conns=4", user, port, db)
}

func must(err error) {
	if err != nil {
		fmt.Fprintln(os.Stderr, "FATAL:", err)
		os.Exit(1)
	}
}

type placement struct {
	db    string
	epoch int
}

type instance struct {
	id       int
	mu       sync.Mutex
	cached   placement
	cachedAt time.Time
	have     bool
	pools    map[string]*pgxpool.Pool
	order    []string
}

type record struct {
	Marker  int64
	DB      string
	AckMs   int64
	Retried bool
	Err     string
}

type harness struct {
	ctx                                                           context.Context
	ws                                                            map[string]string
	ctl                                                           *pgxpool.Pool // control plane (src pool db, draqen_system)
	sysSrc                                                        *pgxpool.Pool
	sysDst                                                        *pgxpool.Pool
	dsn                                                           map[string]string
	insts                                                         []*instance
	counter                                                       int64
	baseMark                                                      int64
	t0                                                            time.Time
	recMu                                                         sync.Mutex
	recs                                                          []record
	dq001                                                         int64
	dq002                                                         int64
	retries                                                       int64
	e503                                                          int64
	otherErr                                                      int64
	firstRej                                                      int64 // unix ms first DQ002 on src for the moving tenant
	firstAccD                                                     int64 // unix ms first ack on dst after cutover
	flipMs                                                        int64 // unix ms placement flip committed
	srcMoved                                                      int64 // unix ms src fence read_only committed
	reads                                                         int64
	wrongRead                                                     int64
	ackMax                                                        sync.Map
	maxAcked                                                      int64
	lat                                                           []float64
	latMu                                                         sync.Mutex
	nIssues                                                       map[string]int
	preDigest                                                     string
	dstName                                                       string
	revCreated                                                    bool
	srcRO, dstActive, dstRO, srcActive2, srcDrainEnd, dstDrainEnd time.Time
	tenantUUD                                                     map[string]string
	moveName                                                      string
	post503                                                       int64
	postOK                                                        int64
	postRetry                                                     int64
}

func (h *harness) wsID(name string) string { return h.ws[name] }

func (h *harness) resolve(in *instance, ws string, force bool) (placement, error) {
	in.mu.Lock()
	if !force && in.have && time.Since(in.cachedAt) < *fTTL {
		p := in.cached
		in.mu.Unlock()
		return p, nil
	}
	in.mu.Unlock()
	var p placement
	err := h.ctl.QueryRow(h.ctx, `SELECT database_ref, epoch FROM control.tenant_placements WHERE workspace_id=$1`, ws).Scan(&p.db, &p.epoch)
	if err != nil {
		return p, err
	}
	in.mu.Lock()
	in.cached, in.cachedAt, in.have = p, time.Now(), true
	in.mu.Unlock()
	return p, nil
}

func (h *harness) pool(in *instance, db string) *pgxpool.Pool {
	in.mu.Lock()
	defer in.mu.Unlock()
	if p, ok := in.pools[db]; ok {
		return p
	}
	cfg, _ := pgxpool.ParseConfig(h.dsn[db])
	cfg.MaxConns = 2
	cfg.MaxConnIdleTime = 30 * time.Second
	p, err := pgxpool.NewWithConfig(h.ctx, cfg)
	must(err)
	in.pools[db] = p
	return p
}

func sqlstate(err error) string {
	var pe *pgconn.PgError
	if errors.As(err, &pe) {
		return pe.Code
	}
	return ""
}

// mixed transaction as in H3: issue + comments + events + change_log + outbox (1-5 rows each), 20% counters/sync, 10% label toggle, 10% new issue
func (h *harness) mixedTx(ctx context.Context, p *pgxpool.Pool, name, ws string, epoch int, marker int64, rng *rand.Rand) error {
	tx, err := p.BeginTx(ctx, pgx.TxOptions{})
	if err != nil {
		return err
	}
	defer tx.Rollback(ctx)
	if _, err := tx.Exec(ctx, `SELECT app.set_context($1,$2)`, ws, epoch); err != nil {
		return err
	}
	n := 1 + rng.Intn(5)
	nIss := h.nIssues[name]
	g := 1 + rng.Intn(nIss)
	var syncID int64
	var issue string
	if rng.Intn(10) == 0 {
		issue = fmt.Sprintf("%08x-0000-4000-8000-%012x", marker&0xffffffff, marker>>8&0xffffffffffff)
		if _, err := tx.Exec(ctx, `INSERT INTO issues (id, workspace_id, team_id, title, status, version, updated_at, txn_marker, sync_id)
			SELECT $3::uuid, $1, md5($2||'t'||($4%5))::uuid, 'New '||$3, 'open', 1, now(), $5, $6`, ws, name, issue, g, marker, int64(0)); err != nil {
			return err
		}
	} else {
		if err := tx.QueryRow(ctx, `UPDATE issues SET version=version+1, updated_at=now(), txn_marker=$3, sync_id=$4, status=(ARRAY['open','doing','done'])[1+(version%3)]
			WHERE id = md5($1||'i'||$2::text)::uuid RETURNING id::text`, name, fmt.Sprint(g), marker, int64(0)).Scan(&issue); err != nil {
			return err
		}
	}
	if _, err := tx.Exec(ctx, `INSERT INTO comments (id, workspace_id, issue_id, body, txn_marker) SELECT gen_random_uuid(), $1, $2::uuid, 'c', $3 FROM generate_series(1,$4)`, ws, issue, marker, n); err != nil {
		return err
	}
	if _, err := tx.Exec(ctx, `INSERT INTO issue_events (id, workspace_id, issue_id, kind, created_at, txn_marker) SELECT gen_random_uuid(), $1, $2::uuid, 'ev', now(), $3 FROM generate_series(1,$4)`, ws, issue, marker, n); err != nil {
		return err
	}
	if _, err := tx.Exec(ctx, `INSERT INTO outbox (id, workspace_id, issue_id, topic, txn_marker) SELECT gen_random_uuid(), $1, $2::uuid, 'issue.updated', $3 FROM generate_series(1,$4)`, ws, issue, marker, n); err != nil {
		return err
	}
	if rng.Intn(5) == 0 {
		if _, err := tx.Exec(ctx, `INSERT INTO team_counters (workspace_id, team_id, open_count) SELECT $1, md5($2||'t'||$3)::uuid, 1 ON CONFLICT (team_id) DO UPDATE SET open_count = team_counters.open_count + 1`, ws, name, fmt.Sprint(rng.Intn(5))); err != nil {
			return err
		}
	}
	if rng.Intn(10) == 0 {
		if _, err := tx.Exec(ctx, `WITH d AS (DELETE FROM issue_labels WHERE issue_id=$2::uuid AND label_id=md5($3||'l'||$4)::uuid RETURNING 1)
			INSERT INTO issue_labels (workspace_id, issue_id, label_id, txn_marker) SELECT $1, $2::uuid, md5($3||'l'||$4)::uuid, $5 WHERE NOT EXISTS (SELECT 1 FROM d) ON CONFLICT DO NOTHING`, ws, issue, name, fmt.Sprint(rng.Intn(20)), marker); err != nil {
			return err
		}
	}
	if err := tx.QueryRow(ctx, `UPDATE workspace_sync SET last_sync_id = last_sync_id + 1 WHERE workspace_id=$1 RETURNING last_sync_id`, ws).Scan(&syncID); err != nil {
		return err
	}
	if _, err := tx.Exec(ctx, `UPDATE issues SET sync_id=$2 WHERE id=$1::uuid`, issue, syncID); err != nil {
		return err
	}
	if _, err := tx.Exec(ctx, `INSERT INTO change_log (id, workspace_id, sync_id, entity, entity_id, op, n, txn_marker) SELECT gen_random_uuid(), $1, $5, 'issue', $2::uuid, 'upsert', $4, $3 FROM generate_series(1,$4)`, ws, issue, marker, n, syncID); err != nil {
		return err
	}
	return tx.Commit(ctx)
}

func nowMs() int64 { return time.Now().UnixMilli() }

// request: resolver cache + DQ001/DQ002 handling (retry once after re-resolve)
func (h *harness) request(name string, rng *rand.Rand, moving bool) {
	ws := h.wsID(name)
	in := h.insts[rng.Intn(len(h.insts))]
	marker := atomic.AddInt64(&h.counter, 1) + h.baseMark
	start := time.Now()
	force := false
	for attempt := 0; attempt < 2; attempt++ {
		pl, err := h.resolve(in, ws, force)
		if err != nil {
			atomic.AddInt64(&h.otherErr, 1)
			return
		}
		ctx, cancel := context.WithTimeout(h.ctx, 20*time.Second)
		err = h.mixedTx(ctx, h.pool(in, pl.db), name, ws, pl.epoch, marker, rng)
		cancel()
		if err == nil {
			ack := nowMs()
			if moving {
				if pl.db == "dst" {
					atomic.CompareAndSwapInt64(&h.firstAccD, 0, ack)
				}
				h.recMu.Lock()
				h.recs = append(h.recs, record{Marker: marker, DB: pl.db, AckMs: ack, Retried: attempt > 0})
				h.recMu.Unlock()
				h.latMu.Lock()
				h.lat = append(h.lat, float64(time.Since(start).Microseconds())/1000)
				h.latMu.Unlock()
				if atomic.LoadInt64(&h.flipMs) != 0 && ack >= atomic.LoadInt64(&h.flipMs) && ack < atomic.LoadInt64(&h.flipMs)+2000 {
					atomic.AddInt64(&h.postOK, 1)
					if attempt > 0 {
						atomic.AddInt64(&h.postRetry, 1)
					}
				}
			}
			if attempt > 0 {
				atomic.AddInt64(&h.retries, 1)
			}
			return
		}
		switch sqlstate(err) {
		case "DQ001":
			if moving {
				atomic.AddInt64(&h.dq001, 1)
			}
			force = true
		case "DQ002":
			if moving {
				atomic.AddInt64(&h.dq002, 1)
				atomic.CompareAndSwapInt64(&h.firstRej, 0, nowMs())
			}
			force = true
		default:
			atomic.AddInt64(&h.otherErr, 1)
			if h.otherErr < 5 {
				fmt.Fprintln(os.Stderr, "tx error:", err)
			}
			return
		}
	}
	if moving {
		atomic.AddInt64(&h.e503, 1)
		if fl := atomic.LoadInt64(&h.flipMs); fl != 0 && nowMs() < fl+2000 {
			atomic.AddInt64(&h.post503, 1)
		}
	}
}

func (h *harness) loadLoop(ctx context.Context, wg *sync.WaitGroup, rate float64, pick func(*rand.Rand) (string, bool), seed int64) {
	defer wg.Done()
	if rate <= 0 {
		return
	}
	interval := time.Duration(float64(time.Second) / rate)
	next := time.Now()
	sem := make(chan struct{}, 400)
	var inner sync.WaitGroup
	rng := rand.New(rand.NewSource(seed))
	for ctx.Err() == nil {
		next = next.Add(interval)
		if d := time.Until(next); d > 0 {
			time.Sleep(d)
		}
		name, moving := pick(rng)
		s := rng.Int63()
		select {
		case sem <- struct{}{}:
			inner.Add(1)
			go func() {
				defer inner.Done()
				defer func() { <-sem }()
				h.request(name, rand.New(rand.NewSource(s)), moving)
			}()
		default:
		}
	}
	inner.Wait()
}

func pct(v []float64, p float64) float64 {
	if len(v) == 0 {
		return 0
	}
	s := append([]float64(nil), v...)
	sort.Float64s(s)
	i := int(float64(len(s)-1) * p)
	return s[i]
}

type result struct {
	Label             string             `json:"label"`
	Tenant            string             `json:"tenant"`
	Issues            int                `json:"issues"`
	Rate              float64            `json:"rate"`
	Bg                float64            `json:"bg"`
	CopySec           float64            `json:"copy_s"`
	CopyRowsPerS      float64            `json:"copy_rows_per_s"`
	TargetRows        int64              `json:"target_rows"`
	LagP50            float64            `json:"lag_p50_s"`
	LagP95            float64            `json:"lag_p95_s"`
	LagMax            float64            `json:"lag_max_s"`
	LagN              int                `json:"lag_n"`
	PgLagWrite        float64            `json:"pg_stat_write_lag_p95_s"`
	PgLagFlush        float64            `json:"pg_stat_flush_lag_p95_s"`
	PgLagReplay       float64            `json:"pg_stat_replay_lag_p95_s"`
	FreezeMs          int64              `json:"freeze_ms"`
	Steps             map[string]float64 `json:"steps_ms"`
	TotalCutMs        float64            `json:"cutover_total_ms"`
	Tx                int                `json:"acked_tx"`
	TxP50             float64            `json:"tx_p50_ms"`
	TxP95             float64            `json:"tx_p95_ms"`
	Lost              int                `json:"lost"`
	Dup               int                `json:"dup_wrong_db"`
	UnackedInDB       int                `json:"unacked_present"`
	BadMarkers        int                `json:"markers_with_wrong_row_counts"`
	DupMarkers        int                `json:"markers_with_duplicate_rows"`
	WrongDBAcks       int                `json:"acks_outside_placement_window_by_commit_ts"`
	InflightAfterFlip int                `json:"acks_committed_after_fence_flip_before_drain_end_inflight"`
	CheckedAcks       int                `json:"acks_checked_by_commit_ts"`
	DQ001             int64              `json:"dq001"`
	DQ002             int64              `json:"dq002_rejects"`
	Retried           int64              `json:"retried_ok"`
	E503              int64              `json:"e503"`
	OtherErr          int64              `json:"other_err"`
	Post2sOK          int64              `json:"post_flip_2s_ok"`
	Post2sRetry       int64              `json:"post_flip_2s_retried"`
	Post2s503         int64              `json:"post_flip_2s_503"`
	WrongRead         int64              `json:"wrong_db_reads"`
	Reads             int64              `json:"reads"`
	ProbeN            int                `json:"probes"`
	OrphansCopy       int                `json:"orphan_probes_during_copy_nonzero"`
	OrphansMax        int                `json:"orphans_max_during_copy"`
	OrphWinMs         int64              `json:"inconsistent_window_ms"`
	OrphansAfter      int                `json:"orphan_probes_after_sync_nonzero"`
	PartialAfter      int                `json:"partial_tx_probes_after_sync_nonzero"`
	PartialCopy       int                `json:"partial_tx_probes_during_copy_nonzero"`
	ConnSrcMax        int                `json:"conn_src_max"`
	ConnDstMax        int                `json:"conn_dst_max"`
	ConnSrcAfter      int                `json:"conn_src_tenant_pool_after"`
	VerifyMs          float64            `json:"verify_full_ms"`
	Verify            string             `json:"verify"`
	Epoch0            int                `json:"epoch_start"`
	EpochEnd          int                `json:"epoch_end"`
	Rollback          map[string]any     `json:"rollback,omitempty"`
	Notes             []string           `json:"notes,omitempty"`
}

func main() {
	flag.Parse()
	if *fFallback {
		*fNoSub = true
	}
	if *fSrcHost == "" || *fDstHost == "" || *fSrcPort == 0 || *fDstPort == 0 || *fOwn == "" || *fMoveID == "" || *fMoveRec == "" {
		fmt.Fprintln(os.Stderr, "-srchost, -dsthost, -srcport, -dstport, -ownfile, -moveid and -moverecord are required (set by run_one.sh only)")
		os.Exit(2)
	}
	ctx := context.Background()
	h := &harness{ctx: ctx, ws: map[string]string{}, nIssues: map[string]int{}}
	dstdb := *fDstDB
	if dstdb == "" {
		dstdb = "t_" + *fTenant
	}
	h.dsn = map[string]string{
		"src": src("pool", "draqen_app", *fSrcPort),
		"dst": src(dstdb, "draqen_app", *fDstPort),
	}
	var err error
	h.ctl, err = pgxpool.New(ctx, src("pool", "draqen_system", *fSrcPort))
	must(err)
	h.sysSrc, err = pgxpool.New(ctx, src("pool", "postgres", *fSrcPort))
	must(err)
	h.sysDst, err = pgxpool.New(ctx, src(dstdb, "postgres", *fDstPort))
	must(err)
	names := []string{*fTenant}
	for i := 1; i <= *fBgN; i++ {
		names = append(names, fmt.Sprintf("o%02d", i))
	}
	for _, nm := range names {
		var id string
		must(h.sysSrc.QueryRow(ctx, `select gen.ws($1)::text`, nm).Scan(&id))
		h.ws[nm] = id
		if nm == *fTenant {
			h.nIssues[nm] = *fN
		} else {
			h.nIssues[nm] = *fBgIssues
		}
	}
	h.dstName = dstdb
	ws := h.ws[*fTenant]
	ws8 := strings.ReplaceAll(ws, "-", "")[:8] + "_" + *fMoveID // every replication object name embeds the invocation id
	// connection identity: the servers we are connected to must carry this run's markers (database comments written by s9_create_db)
	checkIdentity(ctx, h.sysSrc, "s9:"+*fSrcHost+":pool")
	checkIdentity(ctx, h.sysDst, "s9:"+*fDstHost+":"+dstdb)
	if st, err := os.Stat(*fMoveRec); err == nil && st.Size() > 0 {
		fmt.Fprintln(os.Stderr, "FATAL: move record is not empty; refusing")
		os.Exit(4)
	}
	// ownership preflight: nothing is mutated unless this run created the database and the tenants, and no replication object of this move exists yet
	if !owned("db", *fSrcHost+"/pool") || !owned("db", *fDstHost+"/"+dstdb) {
		fmt.Fprintln(os.Stderr, "FATAL: source or target database is not recorded as created by this run")
		os.Exit(4)
	}
	for _, nm := range names {
		if !owned("tenant", *fSrcHost+"/pool/"+nm) {
			fmt.Fprintln(os.Stderr, "FATAL: tenant", nm, "is not recorded as created by this run (gen_tenants.sh)")
			os.Exit(4)
		}
	}
	mustNotExist(ctx, h.sysSrc, `select 1 from pg_publication where pubname=$1`, "pub_move_"+ws8)
	mustNotExist(ctx, h.sysDst, `select 1 from pg_subscription where subname=$1`, "sub_move_"+ws8)
	mustNotExist(ctx, h.sysSrc, `select 1 from pg_replication_slots where slot_name=$1`, "dqs9_move_"+ws8)
	mustNotExist(ctx, h.sysDst, `select 1 from pg_publication where pubname=$1`, "pub_rev_"+ws8)
	mustNotExist(ctx, h.sysDst, `select 1 from pg_replication_slots where slot_name=$1`, "dqs9_rev_"+ws8)
	mustNotExist(ctx, h.sysSrc, `select 1 from pg_subscription where subname=$1`, "sub_rev_"+ws8)
	for i := 0; i < *fInst; i++ {
		h.insts = append(h.insts, &instance{id: i, pools: map[string]*pgxpool.Pool{}})
	}
	h.baseMark = time.Now().Unix() * 1_000_000
	res := &result{Label: *fTenant, Tenant: *fTenant, Issues: *fN, Rate: *fRate, Bg: *fBg, Steps: map[string]float64{}}
	var p0 placement
	must(h.ctl.QueryRow(ctx, `SELECT database_ref, epoch FROM control.tenant_placements WHERE workspace_id=$1`, ws).Scan(&p0.db, &p0.epoch))
	res.Epoch0 = p0.epoch
	h.t0 = time.Now()

	loadCtx, stopLoad := context.WithCancel(ctx)
	var wg sync.WaitGroup
	// zipf over background tenants
	zip := rand.NewZipf(rand.New(rand.NewSource(7)), 1.2, 1, uint64(*fBgN-1))
	var zmu sync.Mutex
	wg.Add(2)
	go h.loadLoop(loadCtx, &wg, *fRate, func(r *rand.Rand) (string, bool) { return *fTenant, true }, 1)
	go h.loadLoop(loadCtx, &wg, *fBg, func(r *rand.Rand) (string, bool) {
		zmu.Lock()
		i := int(zip.Uint64())
		zmu.Unlock()
		return fmt.Sprintf("o%02d", i+1), false
	}, 2)

	// relay simulation (drains outbox of the moving tenant on the authoritative db) + heartbeat + conn sampler + read probe
	var bgwg sync.WaitGroup
	auth := func() *pgxpool.Pool {
		pl, err := h.resolve(h.insts[0], ws, true)
		if err != nil || pl.db == "src" {
			return h.sysSrc
		}
		return h.sysDst
	}
	bgwg.Add(1)
	go func() {
		defer bgwg.Done()
		for loadCtx.Err() == nil {
			auth().Exec(ctx, `UPDATE outbox SET relayed_at = now() WHERE workspace_id=$1 AND relayed_at IS NULL`, ws)
			time.Sleep(300 * time.Millisecond)
		}
	}()
	bgwg.Add(1)
	go func() { // heartbeat row: workspace_sync.hb_ts, via authoritative db, every 100 ms
		defer bgwg.Done()
		for loadCtx.Err() == nil {
			auth().Exec(ctx, `UPDATE workspace_sync SET hb_ts = clock_timestamp() WHERE workspace_id=$1`, ws)
			time.Sleep(100 * time.Millisecond)
		}
	}()
	var connMu sync.Mutex
	bgwg.Add(1)
	go func() {
		defer bgwg.Done()
		for loadCtx.Err() == nil {
			var a, b int
			h.sysSrc.QueryRow(ctx, `select count(*) from pg_stat_activity where datname='pool' and usename='draqen_app'`).Scan(&a)
			h.sysDst.QueryRow(ctx, `select count(*) from pg_stat_activity where usename='draqen_app'`).Scan(&b)
			connMu.Lock()
			if a > res.ConnSrcMax {
				res.ConnSrcMax = a
			}
			if b > res.ConnDstMax {
				res.ConnDstMax = b
			}
			connMu.Unlock()
			time.Sleep(time.Second)
		}
	}()
	bgwg.Add(1)
	go func() { // read probe through the router: must see >= every marker acked before the probe started
		defer bgwg.Done()
		rng := rand.New(rand.NewSource(99))
		for loadCtx.Err() == nil {
			time.Sleep(50 * time.Millisecond)
			in := h.insts[rng.Intn(len(h.insts))]
			h.recMu.Lock()
			var mx int64
			for i := len(h.recs) - 1; i >= 0 && i > len(h.recs)-200; i-- {
				if h.recs[i].Marker > mx {
					mx = h.recs[i].Marker
				}
			}
			h.recMu.Unlock()
			for attempt := 0; attempt < 2; attempt++ {
				pl, err := h.resolve(in, ws, attempt > 0)
				if err != nil {
					break
				}
				tx, err := h.pool(in, pl.db).Begin(ctx)
				if err != nil {
					break
				}
				_, err = tx.Exec(ctx, `SELECT app.set_context_read($1,$2)`, ws, pl.epoch)
				var got int64
				if err == nil {
					err = tx.QueryRow(ctx, `SELECT coalesce(max(txn_marker),0) FROM change_log WHERE workspace_id=$1 AND txn_marker > $2`, ws, h.baseMark).Scan(&got)
				}
				tx.Rollback(ctx)
				if err != nil {
					if sqlstate(err) == "DQ001" {
						continue
					}
					break
				}
				atomic.AddInt64(&h.reads, 1)
				if mx != 0 && got < mx {
					atomic.AddInt64(&h.wrongRead, 1)
				}
				break
			}
		}
	}()

	// ---------- replication ----------
	pubName, subName, slot := "pub_move_"+ws8, "sub_move_"+ws8, "dqs9_move_"+ws8
	tables := []string{}
	rows, err := h.sysSrc.Query(ctx, `select tbl from control.tenant_table_registry order by tbl`)
	must(err)
	for rows.Next() {
		var t string
		rows.Scan(&t)
		tables = append(tables, t)
	}
	rows.Close()
	filtered := func(t string) string { return fmt.Sprintf("%s WHERE (workspace_id = '%s')", t, ws) }
	var pubList []string
	for _, t := range tables {
		pubList = append(pubList, filtered(t))
	}
	time.Sleep(3 * time.Second) // background load warm-up
	var lagSamples []float64
	var lagMu sync.Mutex
	var probeMu sync.Mutex
	copyDone := int64(0)
	var syncState atomic.Bool
	var copyStart time.Time

	if *fAbort {
		h.preDigest = h.digest(ctx, h.sysSrc, ws)
	}
	if !*fNoSub {
		_, err = h.sysSrc.Exec(ctx, fmt.Sprintf(`CREATE PUBLICATION %s FOR TABLE %s WITH (publish='insert, update, delete', publish_via_partition_root=true)`, pubName, strings.Join(pubList, ", ")))
		must(err)
		own("pub", *fSrcHost+"/pool/"+pubName)
		_, err = h.sysDst.Exec(ctx, `INSERT INTO app.tenant_fence VALUES ($1,'target',0) ON CONFLICT (workspace_id) DO UPDATE SET state='target', epoch=0`, ws)
		must(err)
		copyStart = time.Now()
		conn := fmt.Sprintf("host=%s dbname=pool user=%s", *fSrcHost, *fReplUser)
		_, err = h.sysDst.Exec(ctx, fmt.Sprintf(`CREATE SUBSCRIPTION %s CONNECTION '%s' PUBLICATION %s WITH (copy_data=true, create_slot=true, slot_name='%s', streaming=on%s)`, subName, conn, pubName, slot, *fSubOpts))
		recordIfExists(ctx, h.sysDst, `select 1 from pg_subscription where subname=$1`, subName, "sub", *fDstHost+"/"+dstdb+"/"+subName)
		recordIfExists(ctx, h.sysSrc, `select 1 from pg_replication_slots where slot_name=$1`, slot, "slot", *fSrcHost+"/"+slot)
		must(err)

		// lag sampler (heartbeat on target) + pg_stat_replication lags on source
		var pgW, pgF, pgR []float64
		bgwg.Add(1)
		go func() {
			defer bgwg.Done()
			for loadCtx.Err() == nil {
				var lag *float64
				err := h.sysDst.QueryRow(ctx, `SELECT extract(epoch from clock_timestamp() - hb_ts) FROM workspace_sync WHERE workspace_id=$1`, ws).Scan(&lag)
				if err == nil && lag != nil && syncState.Load() {
					lagMu.Lock()
					lagSamples = append(lagSamples, *lag)
					lagMu.Unlock()
				}
				var w, f, r *float64
				if h.sysSrc.QueryRow(ctx, `select extract(epoch from write_lag), extract(epoch from flush_lag), extract(epoch from replay_lag) from pg_stat_replication where application_name=$1`, subName).Scan(&w, &f, &r) == nil && syncState.Load() {
					lagMu.Lock()
					if w != nil {
						pgW = append(pgW, *w)
					}
					if f != nil {
						pgF = append(pgF, *f)
					}
					if r != nil {
						pgR = append(pgR, *r)
					}
					lagMu.Unlock()
				}
				time.Sleep(100 * time.Millisecond)
			}
		}()
		// probes (H3)
		if *fProbe > 0 {
			bgwg.Add(1)
			go func() {
				defer bgwg.Done()
				var firstOrph, lastOrph int64
				for loadCtx.Err() == nil {
					time.Sleep(*fProbe)
					orph, partial, err := h.probe(ctx, ws)
					if err != nil {
						continue
					}
					probeMu.Lock()
					res.ProbeN++
					if !syncState.Load() {
						if orph > 0 {
							res.OrphansCopy++
							if orph > res.OrphansMax {
								res.OrphansMax = orph
							}
							if firstOrph == 0 {
								firstOrph = nowMs()
							}
							lastOrph = nowMs()
						}
						if partial > 0 {
							res.PartialCopy++
						}
						res.OrphWinMs = lastOrph - firstOrph
						if firstOrph == 0 {
							res.OrphWinMs = 0
						}
					} else if atomic.LoadInt64(&h.flipMs) == 0 {
						if orph > 0 {
							res.OrphansAfter++
						}
						if partial > 0 {
							res.PartialAfter++
						}
					}
					probeMu.Unlock()
				}
			}()
		}
		// wait for copy: all srsubstate = 'r'
		for {
			var notReady int
			var total int
			err := h.sysDst.QueryRow(ctx, `select count(*) filter (where srsubstate <> 'r'), count(*) from pg_subscription_rel r join pg_subscription s on s.oid=r.srsubid where s.subname=$1`, subName).Scan(&notReady, &total)
			if err == nil && total > 0 && notReady == 0 {
				break
			}
			if time.Since(copyStart) > *fCap {
				res.Notes = append(res.Notes, "COPY CAP HIT")
				break
			}
			time.Sleep(200 * time.Millisecond)
		}
		res.CopySec = time.Since(copyStart).Seconds()
		atomic.StoreInt64(&copyDone, nowMs())
		var tr int64
		h.sysDst.QueryRow(ctx, `select (select count(*) from issues)+(select count(*) from comments)+(select count(*) from issue_events)+(select count(*) from issue_labels)+(select count(*) from change_log)+(select count(*) from outbox)`).Scan(&tr)
		res.TargetRows = tr
		res.CopyRowsPerS = float64(tr) / res.CopySec
		// wait for lag < 1 s
		for i := 0; i < 600; i++ {
			var lag *float64
			h.sysDst.QueryRow(ctx, `SELECT extract(epoch from clock_timestamp() - hb_ts) FROM workspace_sync WHERE workspace_id=$1`, ws).Scan(&lag)
			if lag != nil && *lag < 1 {
				break
			}
			time.Sleep(100 * time.Millisecond)
		}
		syncState.Store(true)
		time.Sleep(*fPre)
		lagMu.Lock()
		res.LagN = len(lagSamples)
		res.LagP50, res.LagP95 = pct(lagSamples, .5), pct(lagSamples, .95)
		res.LagMax = pct(lagSamples, 1)
		res.PgLagWrite, res.PgLagFlush, res.PgLagReplay = pct(pgW, .95), pct(pgF, .95), pct(pgR, .95)
		lagMu.Unlock()
	} else if *fFallback {
		h.fallbackRun(ctx, res, ws, ws8, dstdb)
		time.Sleep(*fPost)
	} else {
		time.Sleep(*fPre)
	}

	if *fAbort && !*fNoSub {
		h.abort(ctx, res, ws, subName, pubName, slot)
	} else if *fCut && !*fNoSub {
		h.cutover(ctx, res, ws, ws8, name2(*fTenant), tables, subName, pubName, slot, pubList)
		time.Sleep(*fPost)
		if *fRollback {
			h.rollback(ctx, res, ws, ws8, tables, pubList, dstdb)
			time.Sleep(*fPost / 2)
		}
	}
	stopLoad()
	wg.Wait()
	bgwg.Wait()
	if *fNegCtl {
		for i := len(h.recs) - 1; i >= 0; i-- {
			if h.recs[i].DB == "dst" {
				h.sysDst.Exec(ctx, `INSERT INTO comments (id, workspace_id, issue_id, body, txn_marker) SELECT gen_random_uuid(), workspace_id, issue_id, 'dup', txn_marker FROM comments WHERE workspace_id=$1 AND txn_marker=$2 LIMIT 1`, ws, h.recs[i].Marker)
				break
			}
		}
	}
	h.finish(ctx, res, ws)
	b, _ := json.MarshalIndent(res, "", " ")
	if *fOut != "" {
		os.WriteFile(*fOut, b, 0644)
	}
	fmt.Println(string(b))
	// cleanup of non-cutover leftovers is done by the shell wrapper
}

func name2(s string) string { return s }

// probe on the target in one REPEATABLE READ snapshot: FK orphans of the registry and partial transactions
func (h *harness) probe(ctx context.Context, ws string) (orph, partial int, err error) {
	tx, err := h.sysDst.BeginTx(ctx, pgx.TxOptions{IsoLevel: pgx.RepeatableRead, AccessMode: pgx.ReadOnly})
	if err != nil {
		return
	}
	defer tx.Rollback(ctx)
	q := `SELECT
	 (SELECT count(*) FROM comments c WHERE c.workspace_id=$1 AND NOT EXISTS (SELECT 1 FROM issues i WHERE i.id=c.issue_id)) +
	 (SELECT count(*) FROM issue_events c WHERE c.workspace_id=$1 AND NOT EXISTS (SELECT 1 FROM issues i WHERE i.id=c.issue_id)) +
	 (SELECT count(*) FROM issue_labels c WHERE c.workspace_id=$1 AND NOT EXISTS (SELECT 1 FROM issues i WHERE i.id=c.issue_id)) +
	 (SELECT count(*) FROM issue_labels c WHERE c.workspace_id=$1 AND NOT EXISTS (SELECT 1 FROM labels i WHERE i.id=c.label_id)) +
	 (SELECT count(*) FROM issues c WHERE c.workspace_id=$1 AND NOT EXISTS (SELECT 1 FROM teams i WHERE i.id=c.team_id)) +
	 (SELECT count(*) FROM team_counters c WHERE c.workspace_id=$1 AND NOT EXISTS (SELECT 1 FROM teams i WHERE i.id=c.team_id))`
	if err = tx.QueryRow(ctx, q, ws).Scan(&orph); err != nil {
		return
	}
	pq := `WITH w AS (SELECT greatest(coalesce(max(txn_marker),0)-3000, $2) AS lo FROM change_log WHERE workspace_id=$1),
	 cl AS (SELECT txn_marker m, max(n) n, count(*) cnt FROM change_log, w WHERE workspace_id=$1 AND txn_marker > w.lo GROUP BY 1),
	 co AS (SELECT txn_marker m, count(*) cnt FROM comments, w WHERE workspace_id=$1 AND txn_marker > w.lo GROUP BY 1),
	 ev AS (SELECT txn_marker m, count(*) cnt FROM issue_events, w WHERE workspace_id=$1 AND txn_marker > w.lo GROUP BY 1),
	 ob AS (SELECT txn_marker m, count(*) cnt FROM outbox, w WHERE workspace_id=$1 AND txn_marker > w.lo GROUP BY 1),
	 allm AS (SELECT m FROM cl UNION SELECT m FROM co UNION SELECT m FROM ev UNION SELECT m FROM ob)
	 SELECT count(*) FROM allm LEFT JOIN cl USING (m) LEFT JOIN co USING (m) LEFT JOIN ev USING (m) LEFT JOIN ob USING (m)
	 WHERE cl.cnt IS DISTINCT FROM cl.n OR co.cnt IS DISTINCT FROM cl.n OR ev.cnt IS DISTINCT FROM cl.n OR ob.cnt IS DISTINCT FROM cl.n`
	err = tx.QueryRow(ctx, pq, ws, h.baseMark).Scan(&partial)
	return
}

type tableSum struct {
	cnt int64
	sum string
}

func (h *harness) tableSums(ctx context.Context, p *pgxpool.Pool, ws string, wm int64) (map[string]tableSum, error) {
	out := map[string]tableSum{}
	defs := map[string]string{
		"issues":         `SELECT count(*), coalesce(md5(string_agg(id::text||version::text||updated_at::text||coalesce(txn_marker,0)::text, ',' ORDER BY id)),'') FROM issues WHERE workspace_id=$1 AND txn_marker>=$2`,
		"comments":       `SELECT count(*), coalesce(md5(string_agg(id::text||version::text||coalesce(txn_marker,0)::text, ',' ORDER BY id)),'') FROM comments WHERE workspace_id=$1 AND txn_marker>=$2`,
		"issue_events":   `SELECT count(*), coalesce(md5(string_agg(id::text||kind||coalesce(txn_marker,0)::text, ',' ORDER BY id)),'') FROM issue_events WHERE workspace_id=$1 AND txn_marker>=$2`,
		"issue_labels":   `SELECT count(*), coalesce(md5(string_agg(issue_id::text||label_id::text, ',' ORDER BY issue_id,label_id)),'') FROM issue_labels WHERE workspace_id=$1 AND txn_marker>=$2`,
		"change_log":     `SELECT count(*), coalesce(md5(string_agg(id::text||sync_id::text||coalesce(txn_marker,0)::text, ',' ORDER BY id)),'') FROM change_log WHERE workspace_id=$1 AND txn_marker>=$2`,
		"outbox":         `SELECT count(*), coalesce(md5(string_agg(id::text||coalesce(txn_marker,0)::text, ',' ORDER BY id)),'') FROM outbox WHERE workspace_id=$1 AND txn_marker>=$2`,
		"team_counters":  `SELECT count(*), coalesce(md5(string_agg(team_id::text||open_count::text, ',' ORDER BY team_id)),'') FROM team_counters WHERE workspace_id=$1 AND $2::bigint>=0`,
		"teams":          `SELECT count(*), coalesce(md5(string_agg(id::text||name, ',' ORDER BY id)),'') FROM teams WHERE workspace_id=$1 AND $2::bigint>=0`,
		"labels":         `SELECT count(*), coalesce(md5(string_agg(id::text||name, ',' ORDER BY id)),'') FROM labels WHERE workspace_id=$1 AND $2::bigint>=0`,
		"workspace_sync": `SELECT count(*), coalesce(md5(string_agg(workspace_id::text||last_sync_id::text, ',')),'') FROM workspace_sync WHERE workspace_id=$1 AND $2::bigint>=0`,
	}
	for t, q := range defs {
		var s tableSum
		if err := p.QueryRow(ctx, q, ws, wm).Scan(&s.cnt, &s.sum); err != nil {
			return nil, fmt.Errorf("%s: %w", t, err)
		}
		out[t] = s
	}
	return out, nil
}

func diffSums(a, b map[string]tableSum) []string {
	var d []string
	for t, s := range a {
		if b[t] != s {
			d = append(d, fmt.Sprintf("%s(%d vs %d)", t, s.cnt, b[t].cnt))
		}
	}
	sort.Strings(d)
	return d
}

func ms(t time.Time) float64 { return float64(time.Since(t).Microseconds()) / 1000 }

func (h *harness) cutover(ctx context.Context, res *result, ws, ws8, name string, tables []string, subName, pubName, slot string, pubList []string) {
	steps := res.Steps
	// full verify live, before the freeze
	if *fVerify {
		t := time.Now()
		a, e1 := h.tableSums(ctx, h.sysSrc, ws, 0)
		b, e2 := h.tableSums(ctx, h.sysDst, ws, 0)
		res.VerifyMs = ms(t)
		if e1 != nil || e2 != nil {
			res.Verify = fmt.Sprint("error ", e1, e2)
		} else {
			d := diffSums(a, b)
			res.Verify = fmt.Sprintf("live full verify (not frozen, concurrent writes) differing tables: %v", d)
		}
	}
	// watermark for tail verification: marker counter 5 s before the freeze
	wm := atomic.LoadInt64(&h.counter) + h.baseMark - int64(5.0*(*fRate+*fBg)) // approximate: last ~5 s of markers
	t0 := time.Now()
	// (a) fence read_only
	ta := time.Now()
	_, err := h.ctl.Exec(ctx, `UPDATE app.tenant_fence SET state='read_only' WHERE workspace_id=$1`, ws)
	must(err)
	var flipTs time.Time // database clock: client and VM clocks differ by tens of ms
	h.sysSrc.QueryRow(ctx, `select clock_timestamp()`).Scan(&flipTs)
	atomic.StoreInt64(&h.srcMoved, nowMs())
	steps["a_fence_flip"] = ms(ta)
	h.sysSrc.QueryRow(ctx, `SELECT pg_xact_commit_timestamp(xmin) FROM app.tenant_fence WHERE workspace_id=$1`, ws).Scan(&h.srcRO)
	// (b) drain: no client backend transaction older than the flip on the source database
	tb := time.Now()
	for {
		var n int
		must(h.sysSrc.QueryRow(ctx, `select count(*) from pg_stat_activity where datname='pool' and backend_type='client backend' and pid<>pg_backend_pid() and xact_start is not null and xact_start < $1 and usename='draqen_app'`, flipTs).Scan(&n))
		if n == 0 {
			break
		}
		if time.Since(tb) > 5*time.Second {
			res.Notes = append(res.Notes, "drain timeout")
			break
		}
		time.Sleep(2 * time.Millisecond)
	}
	steps["b_inflight_drain"] = ms(tb)
	h.sysSrc.QueryRow(ctx, `select clock_timestamp()`).Scan(&h.srcDrainEnd)
	// (c) outbox drain (relay)
	tc := time.Now()
	for {
		h.sysSrc.Exec(ctx, `UPDATE outbox SET relayed_at=now() WHERE workspace_id=$1 AND relayed_at IS NULL`, ws)
		var n int
		must(h.sysSrc.QueryRow(ctx, `select count(*) from outbox where workspace_id=$1 and relayed_at is null`, ws).Scan(&n))
		if n == 0 {
			break
		}
	}
	steps["c_outbox_drain"] = ms(tc)
	// (d) LSN catch-up + barrier row
	td := time.Now()
	var lsn string
	var barrier time.Time
	must(h.sysSrc.QueryRow(ctx, `UPDATE workspace_sync SET hb_ts = clock_timestamp() WHERE workspace_id=$1 RETURNING hb_ts`, ws).Scan(&barrier))
	must(h.sysSrc.QueryRow(ctx, `select pg_current_wal_insert_lsn()::text`).Scan(&lsn))
	for {
		var okL, okB bool
		h.sysDst.QueryRow(ctx, `select coalesce((select latest_end_lsn >= $1::pg_lsn from pg_stat_subscription where subname=$2 and relid is null limit 1), false)`, lsn, subName).Scan(&okL)
		h.sysDst.QueryRow(ctx, `select hb_ts >= $2 from workspace_sync where workspace_id=$1`, ws, barrier).Scan(&okB)
		if okL && okB {
			break
		}
		if time.Since(td) > 30*time.Second {
			res.Notes = append(res.Notes, "LSN wait timeout")
			break
		}
		time.Sleep(time.Millisecond)
	}
	steps["d_lsn_catchup"] = ms(td)
	// (e) tail verification
	te := time.Now()
	a, e1 := h.tableSums(ctx, h.sysSrc, ws, wm)
	b, e2 := h.tableSums(ctx, h.sysDst, ws, wm)
	if e1 != nil || e2 != nil {
		res.Notes = append(res.Notes, fmt.Sprint("tail verify error ", e1, e2))
	} else if d := diffSums(a, b); len(d) > 0 {
		res.Notes = append(res.Notes, fmt.Sprintf("TAIL VERIFY MISMATCH %v", d))
	}
	steps["e_tail_verify"] = ms(te)
	// (f) reverse publication and slot on the target, before the target fence is active
	tf := time.Now()
	_, err = h.sysDst.Exec(ctx, fmt.Sprintf(`CREATE PUBLICATION pub_rev_%s FOR TABLE %s WITH (publish='insert, update, delete', publish_via_partition_root=true)`, ws8, strings.Join(pubList, ", ")))
	must(err)
	own("pub", *fDstHost+"/"+h.dstName+"/pub_rev_"+ws8)
	_, err = h.sysDst.Exec(ctx, fmt.Sprintf(`SELECT pg_create_logical_replication_slot('dqs9_rev_%s','pgoutput')`, ws8))
	recordIfExists(ctx, h.sysDst, `select 1 from pg_replication_slots where slot_name=$1`, "dqs9_rev_"+ws8, "slot", *fDstHost+"/dqs9_rev_"+ws8)
	must(err)
	steps["f_reverse_slot"] = ms(tf)
	// (g) sequences
	tg := time.Now()
	h.fixSequences(ctx, res)
	steps["g_sequences"] = ms(tg)
	// (h) placement flip: target fence active (epoch+1), then one control-plane tx on the source: placement + source fence moved
	th := time.Now()
	newEpoch := res.Epoch0 + 1
	_, err = h.sysDst.Exec(ctx, `UPDATE app.tenant_fence SET state='active', epoch=$2 WHERE workspace_id=$1`, ws, newEpoch)
	must(err)
	h.sysDst.QueryRow(ctx, `SELECT pg_xact_commit_timestamp(xmin) FROM app.tenant_fence WHERE workspace_id=$1`, ws).Scan(&h.dstActive)
	ctx2 := ctx
	tx, err := h.ctl.Begin(ctx2)
	must(err)
	_, err = tx.Exec(ctx2, `UPDATE control.tenant_placements SET database_ref='dst', tier='silo', epoch=$2 WHERE workspace_id=$1`, ws, newEpoch)
	must(err)
	_, err = tx.Exec(ctx2, `UPDATE app.tenant_fence SET state='moved', epoch=$2 WHERE workspace_id=$1`, ws, newEpoch)
	must(err)
	must(tx.Commit(ctx2))
	atomic.StoreInt64(&h.flipMs, nowMs())
	steps["h_placement_flip"] = ms(th)
	if *fNegCtl {
		time.Sleep(300 * time.Millisecond)
		bad := int64(777000000000001) + h.baseMark
		h.sysSrc.Exec(ctx, `INSERT INTO change_log (id, workspace_id, sync_id, entity, entity_id, op, n, txn_marker) VALUES (gen_random_uuid(), $1, 0, 'issue', gen_random_uuid(), 'upsert', 1, $2)`, ws, bad)
		h.recMu.Lock()
		h.recs = append(h.recs, record{Marker: bad, DB: "src", AckMs: nowMs()}, record{Marker: bad + 1, DB: "dst", AckMs: nowMs()})
		h.recMu.Unlock()
	}
	res.TotalCutMs = ms(t0)
	res.EpochEnd = newEpoch
	// (i) drop subscription (slot dropped on source)
	ti := time.Now()
	_, err = h.sysDst.Exec(ctx, fmt.Sprintf(`DROP SUBSCRIPTION %s`, subName))
	if err != nil {
		res.Notes = append(res.Notes, "drop subscription: "+err.Error())
	}
	h.sysSrc.Exec(ctx, fmt.Sprintf(`DROP PUBLICATION IF EXISTS %s`, pubName))
	steps["i_drop_subscription"] = ms(ti)
	if *fRollback {
		trv := time.Now()
		_, err = h.sysSrc.Exec(ctx, fmt.Sprintf(`CREATE SUBSCRIPTION sub_rev_%s CONNECTION 'host=%s dbname=%s user=%s' PUBLICATION pub_rev_%s WITH (copy_data=false, create_slot=false, slot_name='dqs9_rev_%s', origin=any, run_as_owner=true)`, ws8, *fDstHost, h.dstName, *fReplUser, ws8, ws8))
		if err != nil {
			res.Notes = append(res.Notes, "reverse subscription: "+err.Error())
		}
		recordIfExists(ctx, h.sysSrc, `select 1 from pg_subscription where subname=$1`, "sub_rev_"+ws8, "sub", *fSrcHost+"/pool/sub_rev_"+ws8)
		h.revCreated = true
		steps["i2_reverse_subscription_ms"] = ms(trv)
	}
	// freeze = first rejected write -> first accepted write on target
	time.Sleep(2500 * time.Millisecond)
	fr, fa := atomic.LoadInt64(&h.firstRej), atomic.LoadInt64(&h.firstAccD)
	if fr != 0 && fa != 0 {
		res.FreezeMs = fa - fr
	} else if fa != 0 {
		res.FreezeMs = fa - atomic.LoadInt64(&h.srcMoved)
		res.Notes = append(res.Notes, "no rejected write observed; freeze measured from fence flip")
	}
}

func (h *harness) fixSequences(ctx context.Context, res *result) {
	type sq struct{ tbl, col string }
	for _, s := range []sq{{"seq_demo", "n"}, {"serial_demo", "n"}} {
		var seq *string
		h.sysDst.QueryRow(ctx, `select pg_get_serial_sequence($1,$2)`, s.tbl, s.col).Scan(&seq)
		if seq == nil {
			continue
		}
		_, err := h.sysDst.Exec(ctx, fmt.Sprintf(`SELECT setval('%s', (SELECT coalesce(max(%s),0) FROM %s) + 1000)`, *seq, s.col, s.tbl))
		if err != nil {
			res.Notes = append(res.Notes, "setval: "+err.Error())
		}
	}
}

func (h *harness) abort(ctx context.Context, res *result, ws, subName, pubName, slot string) {
	t := time.Now()
	before := h.preDigest
	var walBefore int64
	h.sysSrc.QueryRow(ctx, `select coalesce(sum(size),0) from pg_ls_waldir()`).Scan(&walBefore)
	_, err := h.sysDst.Exec(ctx, fmt.Sprintf(`DROP SUBSCRIPTION %s`, subName))
	if err != nil {
		res.Notes = append(res.Notes, "abort drop sub: "+err.Error())
	}
	h.sysSrc.Exec(ctx, fmt.Sprintf(`DROP PUBLICATION IF EXISTS %s`, pubName))
	// purge target rows of the tenant
	h.sysDst.Exec(ctx, `UPDATE app.tenant_fence SET state='target' WHERE workspace_id=$1`, ws)
	for i := 0; i < 600; i++ {
		var n int
		h.sysSrc.QueryRow(ctx, `select count(*) from pg_replication_slots where slot_name like 'dqs9_move_%'`).Scan(&n)
		if n == 0 {
			break
		}
		time.Sleep(100 * time.Millisecond)
	}
	tp := time.Now()
	for _, tb := range []string{"outbox", "change_log", "issue_labels", "issue_events", "comments", "issues", "team_counters", "labels", "teams", "users_proj", "workspace_sync", "seq_demo", "serial_demo", "gen_demo", "workspaces"} {
		h.sysDst.Exec(ctx, fmt.Sprintf(`DELETE FROM %s WHERE workspace_id=$1`, tb), ws)
	}
	var left int64
	h.sysDst.QueryRow(ctx, `select (select count(*) from issues)+(select count(*) from comments)+(select count(*) from issue_events)+(select count(*) from outbox)+(select count(*) from change_log)`).Scan(&left)
	after := h.digest(ctx, h.sysSrc, ws)
	h.sysSrc.Exec(ctx, `CHECKPOINT`)
	var walAfter int64
	h.sysSrc.QueryRow(ctx, `select coalesce(sum(size),0) from pg_ls_waldir()`).Scan(&walAfter)
	var slots int
	h.sysSrc.QueryRow(ctx, `select count(*) from pg_replication_slots`).Scan(&slots)
	res.Rollback = map[string]any{"abort_slots_gone_s": time.Since(t).Seconds(), "purge_ms": ms(tp), "target_rows_left": left, "src_unchanged": before == after, "slots_after": slots, "wal_bytes_before": walBefore, "wal_bytes_after_checkpoint": walAfter}
}

func (h *harness) digest(ctx context.Context, p *pgxpool.Pool, ws string) string {
	s, err := h.tableSums(ctx, p, ws, 0)
	if err != nil {
		return "err"
	}
	var keys []string
	for k := range s {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	var sb strings.Builder
	for _, k := range keys {
		if k == "workspace_sync" {
			continue
		}
		sb.WriteString(fmt.Sprintf("%s:%d:%s;", k, s[k].cnt, s[k].sum))
	}
	return sb.String()
}

// rollback after cut-over through reverse replication (H8b)
func (h *harness) rollback(ctx context.Context, res *result, ws, ws8 string, tables []string, pubList []string, dstdb string) {
	rb := map[string]any{}
	res.Rollback = rb
	t0 := time.Now()
	ta := time.Now()
	// target read_only; the target is now the writer
	h.sysDst.Exec(ctx, `UPDATE app.tenant_fence SET state='read_only' WHERE workspace_id=$1`, ws)
	h.sysDst.QueryRow(ctx, `SELECT pg_xact_commit_timestamp(xmin) FROM app.tenant_fence WHERE workspace_id=$1`, ws).Scan(&h.dstRO)
	var flipTs time.Time
	h.sysDst.QueryRow(ctx, `select clock_timestamp()`).Scan(&flipTs)
	atomic.StoreInt64(&h.firstRej, 0)
	atomic.StoreInt64(&h.firstAccD, 0)
	rb["fence_ms"] = ms(ta)
	for {
		var n int
		h.sysDst.QueryRow(ctx, `select count(*) from pg_stat_activity where datname=$1 and backend_type='client backend' and xact_start < $2 and usename='draqen_app'`, dstdb, flipTs).Scan(&n)
		if n == 0 {
			break
		}
		time.Sleep(2 * time.Millisecond)
	}
	h.sysDst.QueryRow(ctx, `select clock_timestamp()`).Scan(&h.dstDrainEnd)
	h.sysDst.Exec(ctx, `UPDATE outbox SET relayed_at=now() WHERE workspace_id=$1 AND relayed_at IS NULL`, ws)
	// create reverse subscription on the source (copy_data=false, slot created before the target fence became active)
	tc := time.Now()
	var err error
	if !h.revCreated {
		_, err = h.sysSrc.Exec(ctx, fmt.Sprintf(`CREATE SUBSCRIPTION sub_rev_%s CONNECTION 'host=%s dbname=%s user=%s' PUBLICATION pub_rev_%s WITH (copy_data=false, create_slot=false, slot_name='dqs9_rev_%s', origin=any, run_as_owner=true)`, ws8, *fDstHost, dstdb, *fReplUser, ws8, ws8))
		recordIfExists(ctx, h.sysSrc, `select 1 from pg_subscription where subname=$1`, "sub_rev_"+ws8, "sub", *fSrcHost+"/pool/sub_rev_"+ws8)
		if err != nil {
			rb["error"] = err.Error()
			return
		}
	}
	if err != nil {
		rb["error"] = err.Error()
		return
	}
	rb["create_sub_ms"] = ms(tc)
	// source rows are stale (it was read-only/moved): the reverse stream replays every write since the slot was created.
	// wait for barrier
	var barrier time.Time
	h.sysDst.QueryRow(ctx, `UPDATE workspace_sync SET hb_ts = clock_timestamp() WHERE workspace_id=$1 RETURNING hb_ts`, ws).Scan(&barrier)
	td := time.Now()
	for time.Since(td) < 120*time.Second {
		var ok bool
		h.sysSrc.QueryRow(ctx, `select hb_ts >= $2 from workspace_sync where workspace_id=$1`, ws, barrier).Scan(&ok)
		if ok {
			break
		}
		time.Sleep(time.Millisecond)
	}
	rb["catchup_ms"] = ms(td)
	wm := atomic.LoadInt64(&h.counter) + h.baseMark - int64(5.0*(*fRate+*fBg))
	tv := time.Now()
	a, e1 := h.tableSums(ctx, h.sysDst, ws, wm)
	b, e2 := h.tableSums(ctx, h.sysSrc, ws, wm)
	rb["tail_verify_ms"] = ms(tv)
	if e1 != nil || e2 != nil {
		rb["verify"] = fmt.Sprint(e1, e2)
	} else {
		rb["verify_diff_tables"] = diffSums(a, b)
	}
	// flip back: epoch + 1 again (strictly increasing)
	newEpoch := res.EpochEnd + 1
	h.sysSrc.Exec(ctx, `UPDATE app.tenant_fence SET state='active', epoch=$2 WHERE workspace_id=$1`, ws, newEpoch)
	h.sysSrc.QueryRow(ctx, `SELECT pg_xact_commit_timestamp(xmin) FROM app.tenant_fence WHERE workspace_id=$1`, ws).Scan(&h.srcActive2)
	tx, _ := h.ctl.Begin(ctx)
	tx.Exec(ctx, `UPDATE control.tenant_placements SET database_ref='src', tier='pooled', epoch=$2 WHERE workspace_id=$1`, ws, newEpoch)
	tx.Commit(ctx)
	h.sysDst.Exec(ctx, `UPDATE app.tenant_fence SET state='moved', epoch=$2 WHERE workspace_id=$1`, ws, newEpoch)
	atomic.StoreInt64(&h.flipMs, nowMs())
	rb["epoch_start"] = res.Epoch0
	rb["epoch_end"] = newEpoch
	rb["total_freeze_ms_server_steps"] = ms(t0)
	time.Sleep(2500 * time.Millisecond)
	fr, fa := atomic.LoadInt64(&h.firstRej), atomic.LoadInt64(&h.firstAccD)
	_ = fa
	rb["first_reject_ms"] = fr
	res.EpochEnd = newEpoch
	// after rollback, "authoritative" is src again: mark for oracle
	rb["flip_back"] = true
}

// final oracle: every acked marker exists in the authoritative database; nothing acked on a database that is not authoritative lost
func (h *harness) finish(ctx context.Context, res *result, ws string) {
	time.Sleep(500 * time.Millisecond)
	collect := func(p *pgxpool.Pool) map[int64]bool {
		m := map[int64]bool{}
		rows, err := p.Query(ctx, `SELECT DISTINCT txn_marker FROM change_log WHERE workspace_id=$1 AND txn_marker >= $2`, ws, h.baseMark)
		if err != nil {
			return m
		}
		defer rows.Close()
		for rows.Next() {
			var x int64
			rows.Scan(&x)
			m[x] = true
		}
		return m
	}
	inSrc, inDst := collect(h.sysSrc), collect(h.sysDst)
	// authoritative = final placement
	var pl placement
	h.ctl.QueryRow(ctx, `SELECT database_ref, epoch FROM control.tenant_placements WHERE workspace_id=$1`, ws).Scan(&pl.db, &pl.epoch)
	auth := inSrc
	if pl.db == "dst" {
		auth = inDst
	}
	ack := map[int64]string{}
	for _, r := range h.recs {
		ack[r.Marker] = r.DB
	}
	for m, db := range ack {
		if !auth[m] {
			res.Lost++
			if res.Lost <= 3 {
				res.Notes = append(res.Notes, fmt.Sprintf("lost marker %d acked on %s final %s", m, db, pl.db))
			}
		}
		if db == "src" && res.EpochEnd > res.Epoch0 && !inSrc[m] {
			res.Dup++
		}
	}
	for m := range auth {
		if _, ok := ack[m]; !ok {
			res.UnackedInDB++
		}
	}
	// wrong-DB write check: a marker acked on src whose commit is after the fence (present only in src, absent in dst while final is dst) equals lost; additional: marker acked on dst but absent in dst
	for m, db := range ack {
		if db == "dst" && pl.db == "dst" && !inDst[m] {
			res.Dup++
		}
	}
	// exactly-once and placement-window checks (commit timestamps need track_commit_timestamp=on)
	{
		authP := h.sysSrc
		if pl.db == "dst" {
			authP = h.sysDst
		}
		err := authP.QueryRow(ctx, `WITH cl AS (SELECT txn_marker m, max(n) n, count(*) c FROM change_log WHERE workspace_id=$1 AND txn_marker >= $2 GROUP BY 1),
		 co AS (SELECT txn_marker m, count(*) c FROM comments WHERE workspace_id=$1 AND txn_marker >= $2 GROUP BY 1),
		 ev AS (SELECT txn_marker m, count(*) c FROM issue_events WHERE workspace_id=$1 AND txn_marker >= $2 GROUP BY 1),
		 ob AS (SELECT txn_marker m, count(*) c FROM outbox WHERE workspace_id=$1 AND txn_marker >= $2 GROUP BY 1)
		 SELECT count(*) FILTER (WHERE cl.c IS DISTINCT FROM cl.n OR co.c IS DISTINCT FROM cl.n OR ev.c IS DISTINCT FROM cl.n OR ob.c IS DISTINCT FROM cl.n),
		        count(*) FILTER (WHERE cl.c > cl.n OR co.c > cl.n OR ev.c > cl.n OR ob.c > cl.n)
		 FROM cl LEFT JOIN co USING (m) LEFT JOIN ev USING (m) LEFT JOIN ob USING (m)`, ws, h.baseMark).Scan(&res.BadMarkers, &res.DupMarkers)
		if err != nil {
			res.Notes = append(res.Notes, "exactly-once query: "+err.Error())
		}
		ts := func(p *pgxpool.Pool) map[int64]time.Time {
			m := map[int64]time.Time{}
			rows, err := p.Query(ctx, `SELECT txn_marker, max(pg_xact_commit_timestamp(xmin)) FROM change_log WHERE workspace_id=$1 AND txn_marker >= $2 GROUP BY 1`, ws, h.baseMark)
			if err != nil {
				res.Notes = append(res.Notes, "commit ts query: "+err.Error())
				return m
			}
			defer rows.Close()
			for rows.Next() {
				var k int64
				var t time.Time
				rows.Scan(&k, &t)
				m[k] = t
			}
			return m
		}
		srcTS, dstTS := ts(h.sysSrc), ts(h.sysDst)
		for _, r := range h.recs {
			if r.DB == "src" {
				t, ok := srcTS[r.Marker]
				if !ok || h.srcRO.IsZero() {
					continue
				}
				res.CheckedAcks++
				if t.After(h.srcDrainEnd) && (h.srcActive2.IsZero() || t.Before(h.srcActive2)) {
					res.WrongDBAcks++
					if len(res.Notes) < 8 {
						res.Notes = append(res.Notes, fmt.Sprintf("OUTSIDE WINDOW src ack marker=%d commit=%s drainEnd=%s srcRO=%s ackMs=%d", r.Marker, t.Format("15:04:05.000"), h.srcDrainEnd.Format("15:04:05.000"), h.srcRO.Format("15:04:05.000"), r.AckMs))
					}
				} else if t.After(h.srcRO) && (h.srcActive2.IsZero() || t.Before(h.srcActive2)) {
					res.InflightAfterFlip++
				}
			} else {
				t, ok := dstTS[r.Marker]
				if !ok || h.dstActive.IsZero() {
					continue
				}
				res.CheckedAcks++
				if t.Before(h.dstActive) || (!h.dstRO.IsZero() && t.After(h.dstDrainEnd)) {
					res.WrongDBAcks++
					if len(res.Notes) < 8 {
						res.Notes = append(res.Notes, fmt.Sprintf("OUTSIDE WINDOW dst ack marker=%d commit=%s dstActive=%s dstRO=%s dstDrainEnd=%s", r.Marker, t.Format("15:04:05.000"), h.dstActive.Format("15:04:05.000"), h.dstRO.Format("15:04:05.000"), h.dstDrainEnd.Format("15:04:05.000")))
					}
				} else if !h.dstRO.IsZero() && t.After(h.dstRO) {
					res.InflightAfterFlip++
				}
			}
		}
	}
	res.Tx = len(h.recs)
	res.TxP50, res.TxP95 = pct(h.lat, .5), pct(h.lat, .95)
	res.DQ001, res.DQ002, res.Retried, res.E503, res.OtherErr = h.dq001, h.dq002, h.retries, h.e503, h.otherErr
	res.Post2sOK, res.Post2sRetry, res.Post2s503 = h.postOK, h.postRetry, h.post503
	res.WrongRead, res.Reads = h.wrongRead, h.reads
	var n int
	h.sysSrc.QueryRow(ctx, `select count(*) from pg_stat_activity where datname='pool' and usename='draqen_app' and state='idle'`).Scan(&n)
	res.ConnSrcAfter = n
	if f, _ := os_exists(*fOut + ".journal"); !f && *fOut != "" {
		var sb strings.Builder
		for _, r := range h.recs {
			sb.WriteString(fmt.Sprintf("%d,%s,%d,%v\n", r.Marker, r.DB, r.AckMs, r.Retried))
		}
		os.WriteFile(*fOut+".journal.csv", []byte(sb.String()), 0644)
	}
}

func os_exists(p string) (bool, error) { _, err := os.Stat(p); return err == nil, err }

// ---- ownership record (same file as start_env.sh/common.sh: "<kind> <name>" per line) ----

func owned(kind, name string) bool {
	b, err := os.ReadFile(*fOwn)
	if err != nil {
		return false
	}
	for _, l := range strings.Split(string(b), "\n") {
		if l == kind+" "+name {
			return true
		}
	}
	return false
}

func own(kind, name string) { // objects created by THIS invocation
	f, err := os.OpenFile(*fMoveRec, os.O_APPEND|os.O_WRONLY|os.O_CREATE, 0644)
	must(err)
	defer f.Close()
	fmt.Fprintf(f, "%s %s\n", kind, name)
}

// mustNotExist aborts the whole run (before any mutation) when the named object already exists
func mustNotExist(ctx context.Context, p *pgxpool.Pool, q, name string) {
	var one int
	err := p.QueryRow(ctx, q, name).Scan(&one)
	if err == nil {
		fmt.Fprintln(os.Stderr, "FATAL: object already exists, refusing to touch it:", name)
		os.Exit(4)
	}
}

// recordIfExists records an object that this run just created (or partly created)
func recordIfExists(ctx context.Context, p *pgxpool.Pool, q, name, kind, rec string) {
	var one int
	if p.QueryRow(ctx, q, name).Scan(&one) == nil {
		own(kind, rec)
	}
}

func checkIdentity(ctx context.Context, p *pgxpool.Pool, want string) {
	var got string
	err := p.QueryRow(ctx, `select coalesce(shobj_description(oid,'pg_database'),'') from pg_database where datname=current_database()`).Scan(&got)
	if err != nil || got != want {
		fmt.Fprintf(os.Stderr, "FATAL: connection identity mismatch (want database comment %q, got %q, err %v); nothing was touched\n", want, got, err)
		os.Exit(4)
	}
}
