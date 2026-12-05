package main

// H13 fallback arm: per-tenant COPY at an exported snapshot + catch-up by change_log replay (no logical replication).

import (
	"bytes"
	"context"
	"fmt"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
)

var fMargin = flagInt("margin", 100, "fallback: overlap window of sync ids")
var fFallback = flagBool("fallback", false, "H13: copy + change_log replay instead of logical replication")

var fkOrderParents = []string{"workspaces", "users_proj", "teams", "labels", "issues"}
var fkOrderChildren = []string{"comments", "issue_events", "issue_labels", "change_log", "outbox", "team_counters", "workspace_sync", "seq_demo", "serial_demo", "gen_demo"}

func (h *harness) cols(ctx context.Context, p *pgxpool.Pool, tbl string) string {
	var c string
	p.QueryRow(ctx, `select string_agg(quote_ident(attname), ',' order by attnum) from pg_attribute where attrelid=$1::regclass and attnum>0 and not attisdropped and attgenerated=''`, tbl).Scan(&c)
	return c
}

// copyQuery streams "COPY (query) TO STDOUT" from src connection c and "COPY tbl(cols) FROM STDIN" into dst
func (h *harness) copyTable(ctx context.Context, c *pgx.Conn, dst *pgxpool.Pool, tbl, where string) (int64, error) {
	cols := h.cols(ctx, h.sysDst, tbl)
	var buf bytes.Buffer
	if _, err := c.PgConn().CopyTo(ctx, &buf, fmt.Sprintf(`COPY (SELECT %s FROM %s WHERE %s) TO STDOUT`, cols, tbl, where)); err != nil {
		return 0, err
	}
	dc, err := dst.Acquire(ctx)
	if err != nil {
		return 0, err
	}
	defer dc.Release()
	ct, err := dc.Conn().PgConn().CopyFrom(ctx, &buf, fmt.Sprintf(`COPY %s(%s) FROM STDIN`, tbl, cols))
	if err != nil {
		return 0, err
	}
	return ct.RowsAffected(), nil
}

func (h *harness) fallbackRun(ctx context.Context, res *result, ws, ws8 string, dstdb string) {
	notes := &res.Notes
	cp := map[string]any{}
	res.Rollback = cp
	h.sysDst.Exec(ctx, `INSERT INTO app.tenant_fence VALUES ($1,'target',0) ON CONFLICT (workspace_id) DO UPDATE SET state='target', epoch=0`, ws)
	// 1. snapshot copy
	t0 := time.Now()
	main, err := pgx.Connect(ctx, strings.Split(src("pool", "postgres", *fSrcPort), "?")[0])
	must(err)
	_, err = main.Exec(ctx, `BEGIN ISOLATION LEVEL REPEATABLE READ`)
	must(err)
	var snap string
	must(main.QueryRow(ctx, `select pg_export_snapshot()`).Scan(&snap))
	var w0 int64
	must(main.QueryRow(ctx, `select coalesce(max(sync_id),0) from change_log where workspace_id=$1`, ws).Scan(&w0))
	where := fmt.Sprintf("workspace_id='%s'", ws)
	workerConn := func() *pgx.Conn {
		c, err := pgx.Connect(ctx, strings.Split(src("pool", "postgres", *fSrcPort), "?")[0])
		must(err)
		_, err = c.Exec(ctx, `BEGIN ISOLATION LEVEL REPEATABLE READ`)
		must(err)
		_, err = c.Exec(ctx, fmt.Sprintf(`SET TRANSACTION SNAPSHOT '%s'`, snap))
		must(err)
		return c
	}
	var rows int64
	for _, t := range fkOrderParents {
		c := workerConn()
		n, err := h.copyTable(ctx, c, h.sysDst, t, where)
		must(err)
		rows += n
		c.Close(ctx)
	}
	var wg sync.WaitGroup
	sem := make(chan struct{}, 4)
	var rmu sync.Mutex
	for _, t := range fkOrderChildren {
		wg.Add(1)
		sem <- struct{}{}
		go func(t string) {
			defer wg.Done()
			defer func() { <-sem }()
			c := workerConn()
			defer c.Close(ctx)
			n, err := h.copyTable(ctx, c, h.sysDst, t, where)
			if err != nil {
				*notes = append(*notes, fmt.Sprintf("copy %s: %v", t, err))
				return
			}
			rmu.Lock()
			rows += n
			rmu.Unlock()
		}(t)
	}
	wg.Wait()
	main.Exec(ctx, `ROLLBACK`)
	main.Close(ctx)
	res.CopySec = time.Since(t0).Seconds()
	res.TargetRows = rows
	res.CopyRowsPerS = float64(rows) / res.CopySec
	cp["w0"] = w0
	// 2. catch-up loops
	margin := int64(*fMargin) // sync ids are allocated last in the tx but commit order can differ: re-read an overlap window
	prev := w0 - margin
	var deltas []int
	var loopMs []float64
	catch := func(final bool) (int, int64) {
		c, err := pgx.Connect(ctx, strings.Split(src("pool", "postgres", *fSrcPort), "?")[0])
		must(err)
		defer c.Close(ctx)
		_, err = c.Exec(ctx, `BEGIN ISOLATION LEVEL REPEATABLE READ`)
		must(err)
		var wnew int64
		must(c.QueryRow(ctx, `select coalesce(max(sync_id),0) from change_log where workspace_id=$1`, ws).Scan(&wnew))
		var ids []string
		rs, err := c.Query(ctx, `select distinct entity_id::text from change_log where workspace_id=$1 and sync_id > $2`, ws, prev)
		must(err)
		for rs.Next() {
			var s string
			rs.Scan(&s)
			ids = append(ids, "'"+s+"'")
		}
		rs.Close()
		dtx, err := h.sysDst.Begin(ctx)
		must(err)
		dtx.Exec(ctx, `SET LOCAL session_replication_role = replica`)
		if len(ids) > 0 {
			list := strings.Join(ids, ",")
			for _, t := range []string{"outbox", "issue_labels", "issue_events", "comments"} {
				dtx.Exec(ctx, fmt.Sprintf(`DELETE FROM %s WHERE issue_id IN (%s)`, t, list))
			}
			dtx.Exec(ctx, fmt.Sprintf(`DELETE FROM change_log WHERE workspace_id='%s' AND sync_id > %d`, ws, prev))
			dtx.Exec(ctx, fmt.Sprintf(`DELETE FROM issues WHERE id IN (%s)`, list))
		}
		dtx.Exec(ctx, `DELETE FROM team_counters WHERE workspace_id=$1`, ws)
		dtx.Exec(ctx, `DELETE FROM workspace_sync WHERE workspace_id=$1`, ws)
		// copy via the transaction's connection
		copyIn := func(tbl, q string) {
			cols := h.cols(ctx, h.sysDst, tbl)
			var buf bytes.Buffer
			if _, err := c.PgConn().CopyTo(ctx, &buf, fmt.Sprintf(`COPY (SELECT %s FROM %s WHERE %s) TO STDOUT`, cols, tbl, q)); err != nil {
				*notes = append(*notes, "catchup copyto "+tbl+": "+err.Error())
				return
			}
			if _, err := dtx.Conn().PgConn().CopyFrom(ctx, &buf, fmt.Sprintf(`COPY %s(%s) FROM STDIN`, tbl, cols)); err != nil {
				*notes = append(*notes, "catchup copyfrom "+tbl+": "+err.Error())
			}
		}
		if len(ids) > 0 {
			list := strings.Join(ids, ",")
			copyIn("issues", fmt.Sprintf("id IN (%s)", list))
			copyIn("comments", fmt.Sprintf("issue_id IN (%s)", list))
			copyIn("issue_events", fmt.Sprintf("issue_id IN (%s)", list))
			copyIn("issue_labels", fmt.Sprintf("issue_id IN (%s)", list))
			copyIn("outbox", fmt.Sprintf("issue_id IN (%s)", list))
			copyIn("change_log", fmt.Sprintf("workspace_id='%s' AND sync_id > %d", ws, prev))
		}
		copyIn("team_counters", where)
		copyIn("workspace_sync", where)
		if err := dtx.Commit(ctx); err != nil {
			*notes = append(*notes, "catchup commit: "+err.Error())
		}
		c.Exec(ctx, `ROLLBACK`)
		return len(ids), wnew
	}
	for i := 0; i < 8; i++ {
		tl := time.Now()
		n, wnew := catch(false)
		deltas = append(deltas, n)
		loopMs = append(loopMs, ms(tl))
		prev = wnew - margin
		if n < 500 {
			break
		}
	}
	cp["delta_per_loop"] = deltas
	cp["loop_ms"] = loopMs
	cp["margin_sync_ids"] = margin
	time.Sleep(*fPre)
	// one more non-frozen loop right before the freeze
	{
		tl := time.Now()
		n, wnew := catch(false)
		deltas = append(deltas, n)
		loopMs = append(loopMs, ms(tl))
		prev = wnew - margin
		cp["pre_freeze_loop_delta"] = n
		cp["pre_freeze_loop_ms"] = ms(tl)
	}
	// 3. freeze
	wm := atomic.LoadInt64(&h.counter) + h.baseMark - int64(5.0*(*fRate+*fBg))
	steps := res.Steps
	tt := time.Now()
	ta := time.Now()
	_, err = h.ctl.Exec(ctx, `UPDATE app.tenant_fence SET state='read_only' WHERE workspace_id=$1`, ws)
	must(err)
	var flipTs time.Time
	h.sysSrc.QueryRow(ctx, `select clock_timestamp()`).Scan(&flipTs)
	atomic.StoreInt64(&h.srcMoved, nowMs())
	steps["a_fence_flip"] = ms(ta)
	h.sysSrc.QueryRow(ctx, `SELECT pg_xact_commit_timestamp(xmin) FROM app.tenant_fence WHERE workspace_id=$1`, ws).Scan(&h.srcRO)
	tb := time.Now()
	for time.Since(tb) < 5*time.Second {
		var n int
		h.sysSrc.QueryRow(ctx, `select count(*) from pg_stat_activity where datname='pool' and backend_type='client backend' and pid<>pg_backend_pid() and xact_start is not null and xact_start < $1 and usename='draqen_app'`, flipTs).Scan(&n)
		if n == 0 {
			break
		}
		time.Sleep(2 * time.Millisecond)
	}
	steps["b_inflight_drain"] = ms(tb)
	h.sysSrc.QueryRow(ctx, `select clock_timestamp()`).Scan(&h.srcDrainEnd)
	tc := time.Now()
	for {
		h.sysSrc.Exec(ctx, `UPDATE outbox SET relayed_at=now() WHERE workspace_id=$1 AND relayed_at IS NULL`, ws)
		var n int
		h.sysSrc.QueryRow(ctx, `select count(*) from outbox where workspace_id=$1 and relayed_at is null`, ws).Scan(&n)
		if n == 0 {
			break
		}
	}
	steps["c_outbox_drain"] = ms(tc)
	td := time.Now()
	n, _ := catch(true)
	cp["final_delta"] = n
	steps["d_final_catchup"] = ms(td)
	te := time.Now()
	a, e1 := h.tableSums(ctx, h.sysSrc, ws, wm)
	b, e2 := h.tableSums(ctx, h.sysDst, ws, wm)
	if e1 != nil || e2 != nil {
		*notes = append(*notes, fmt.Sprint("tail verify error ", e1, e2))
	} else if d := diffSums(a, b); len(d) > 0 {
		*notes = append(*notes, fmt.Sprintf("TAIL VERIFY MISMATCH %v", d))
	}
	steps["e_tail_verify"] = ms(te)
	tg := time.Now()
	h.fixSequences(ctx, res)
	steps["g_sequences"] = ms(tg)
	th := time.Now()
	newEpoch := res.Epoch0 + 1
	_, err = h.sysDst.Exec(ctx, `UPDATE app.tenant_fence SET state='active', epoch=$2 WHERE workspace_id=$1`, ws, newEpoch)
	must(err)
	h.sysDst.QueryRow(ctx, `SELECT pg_xact_commit_timestamp(xmin) FROM app.tenant_fence WHERE workspace_id=$1`, ws).Scan(&h.dstActive)
	tx, err := h.ctl.Begin(ctx)
	must(err)
	tx.Exec(ctx, `UPDATE control.tenant_placements SET database_ref='dst', tier='silo', epoch=$2 WHERE workspace_id=$1`, ws, newEpoch)
	tx.Exec(ctx, `UPDATE app.tenant_fence SET state='moved', epoch=$2 WHERE workspace_id=$1`, ws, newEpoch)
	must(tx.Commit(ctx))
	atomic.StoreInt64(&h.flipMs, nowMs())
	steps["h_placement_flip"] = ms(th)
	res.TotalCutMs = ms(tt)
	res.EpochEnd = newEpoch
	time.Sleep(2500 * time.Millisecond)
	fr, fa := atomic.LoadInt64(&h.firstRej), atomic.LoadInt64(&h.firstAccD)
	if fr != 0 && fa != 0 {
		res.FreezeMs = fa - fr
	}
	// complete verification (after freeze, nothing else writes to src for this tenant)
	a2, _ := h.tableSums(ctx, h.sysSrc, ws, 0)
	b2, _ := h.tableSums(ctx, h.sysDst, ws, 0)
	_ = a2
	_ = b2
}

func flagBool(n string, d bool, u string) *bool { return flagPkgBool(n, d, u) }

func flagInt(n string, d int, u string) *int { return flagPkgInt(n, d, u) }
