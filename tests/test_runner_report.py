from dq import db, demo, loader, report, rules, runner


def test_a_new_rule_is_one_inserted_row():
    con = db.connect(":memory:")
    df = demo.make_clean(seed=0, days=5, start="2024-01-01")
    df.loc[0, "arrivals_tonnes"] = 15000.0
    loader.insert_frame(con, demo.to_table(df))
    rules.install_rules(con)
    con.execute(
        "INSERT INTO dq_rules VALUES ('X01', 'validity', 'Extreme arrivals', 'arrivals_tonnes > 10000', "
        "'major', 'row', 'SELECT row_id FROM raw_prices', "
        "'SELECT CAST(row_id AS VARCHAR) AS fail_key FROM raw_prices WHERE arrivals_tonnes > 10000', "
        "FALSE, 'Check unit conversion.')"
    )
    run_id = runner.run_all(con, run_date="2024-01-10", rule_ids=["X01"])
    rows = con.execute("SELECT rule_id, n_failed FROM dq_findings WHERE run_id = ?", [run_id]).fetchall()
    assert rows == [("X01", 1)]
    con.close()


def test_rule_ids_subset_runs_only_requested(clean_run):
    con, _ = clean_run
    run_id = runner.run_all(con, run_date="2024-03-30", rule_ids=["C01", "V01"])
    ids = [r[0] for r in con.execute("SELECT rule_id FROM dq_findings WHERE run_id = ? ORDER BY 1", [run_id]).fetchall()]
    assert ids == ["C01", "V01"]


def test_clean_prices_excludes_only_flagged_exclusion_rules(defect_run):
    con, run_id = defect_run
    raw_n = con.execute("SELECT COUNT(*) FROM raw_prices").fetchone()[0]
    excl_n = con.execute("SELECT COUNT(*) FROM v_excluded_rows").fetchone()[0]
    clean_n = con.execute("SELECT COUNT(*) FROM clean_prices").fetchone()[0]
    assert clean_n == raw_n - excl_n
    assert excl_n > 0


def test_before_after_and_removals_by_rule(defect_run):
    con, _ = defect_run
    ba = report.before_after(con)
    assert set(ba["commodity"]) == {"Onion", "Potato", "Tomato"}
    assert (ba["rows_after"] < ba["rows_before"]).all()
    rem = report.removals_by_rule(con)
    assert not rem.empty and (rem["rows_flagged"] > 0).all()


def test_triage_and_evidence_return_matching_rows(defect_run):
    con, _ = defect_run
    t = report.triage(con)
    assert not t.empty and (t["n_failed"] > 0).all()
    ev = report.evidence(con, "V02", n=3)
    assert len(ev) == 3 and (ev["min_price"] > ev["max_price"]).all()


def test_markdown_report_contains_top_findings(defect_run):
    con, _ = defect_run
    md = report.markdown_report(con, top=5)
    assert "# Data-quality triage report" in md
    assert "Proposed fix:" in md


def test_chunked_loader_matches_one_shot(tmp_path):
    df = demo.make_clean(seed=0, days=5, start="2024-01-01")
    csv_path = tmp_path / "sample.csv"
    df.to_csv(csv_path, index=False)

    con_big = db.connect(":memory:")
    n_big = loader.load_csv(con_big, str(csv_path), chunk_rows=10_000)

    con_small = db.connect(":memory:")
    n_small = loader.load_csv(con_small, str(csv_path), chunk_rows=50)

    assert n_big == n_small == len(df)
    con_big.close()
    con_small.close()


def test_loader_preserves_raw_date_text(tmp_path):
    df = demo.make_clean(seed=0, days=2, start="2024-01-01").head(3).copy()
    df["report_date"] = ["2024-01-01", "not a date", "2024-01-02"]
    csv_path = tmp_path / "bad_date.csv"
    df.to_csv(csv_path, index=False)

    con = db.connect(":memory:")
    loader.load_csv(con, str(csv_path), chunk_rows=10)
    bad = con.execute("SELECT report_date, report_date_raw FROM raw_prices WHERE report_date IS NULL").fetchall()
    assert bad == [(None, "not a date")]
    con.close()
