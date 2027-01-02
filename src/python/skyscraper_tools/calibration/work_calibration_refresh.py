"""Refresh post-fit allocation without fitting regression or rerunning native timing."""
import json

import skyscraper_tools.calibration.calibrate_work as cal
from skyscraper_tools.calibration.work_micro_constraints import allocate_merged_coefficients
from skyscraper_tools.calibration.work_micro_probe import controlled_microbench
from skyscraper_tools.calibration.work_model_export import export_compact_model, export_collinearity


def reject_averaged_source(source):
    """Averaged models keep one seed's fit metadata beside mean coefficients."""
    seeds = source.get("averaged_calibration_seeds")
    if seeds:
        raise ValueError(
            f"Refusing to refresh an averaged work model (seeds {', '.join(map(str, seeds))}): "
            "its merged_group_* fields and calibration_seed belong to one seed only, so a "
            "refresh would silently replace the averaged seconds_per_count with that seed's "
            "fit. Refresh each per-seed model and average the results instead.")


def refresh(args):
    source = json.loads(args.micro_only.read_text())
    if source.get("pooled_calibration_seeds"):
        raise ValueError("Cannot refresh a pooled multi-seed fit from one seed. "
                         "Repeat the joint fit with all training data.")
    reject_averaged_source(source)
    compact = source.get("format") == "skyscraper-work-model"
    if compact:
        from skyscraper_tools.calibration.benchmark_work_calibration import reconstruct_calibration, resolve_seed
        seed = resolve_seed(source, args.seed)
        sizes = tuple(int(size) for size in source.get("calibration_sizes", cal.DEFAULT_SIZES))
        databases = cal.open_databases(args.data_dir, sizes)
        try:
            sample = reconstruct_calibration(source, databases, seed)
        finally:
            cal.close_databases(databases)
        print(f"Refresh seed: {seed}", flush=True)
        coefficients = source["merged_group_coefficients"]
        pooled = {"intercept_seconds": source["intercept_seconds"],
                  "seconds_per_count": coefficients,
                  "collinearity": {"groups": [
                      {"name": name, "members": name.split("+"),
                       "aggregation": "sum_raw_counts"} for name in coefficients]}}
        # Original raw observations are unavailable: regenerate the training
        # counters (deterministic), not native timings or the regression.
        heldout = sample["heldout_keys"]
        blocks = [dict(block, puzzles=[p for p in block["puzzles"]
                                       if p["square_key"] not in heldout])
                  for block in sample["blocks"]]
        # The calibration's own budgets unless overridden (older models
        # without them: DEFAULT_ROW_TIMEOUTS), so the same puzzles time out.
        options = {"max_solutions": int(source.get("max_solutions", cal.DEFAULT_MAX_SOLUTIONS)),
                   "row_timeouts": cal.row_timeouts(args, source)}
        print(f"Row timeouts: {options['row_timeouts']}", flush=True)
        with cal.CalibrationRunners(getattr(args, "workers", 1), native=False, micro=False,
                                    library_dir=getattr(args, "library_dir", None)) as runners:
            rows, exclusions = cal.measure_counters(
                [block for block in blocks if block["puzzles"]], sample["configurations"],
                sample["arrays"], runners, options)
        print(f"Regenerated {len(rows)} training counter rows; {len(exclusions)} puzzles "
              "timed out and were excluded in every configuration", flush=True)
        section = {}
    else:
        if source["provenance"]["counter_schema"] != list(cal.COUNTER_NAMES):
            raise ValueError("Incompatible detailed calibration schema")
        pooled = source["fits"]["all"]["coefficients"]
        rows = [r for r in source["samples"] if r["split"] == "train"]
        heldout = [r for r in source["samples"] if r["split"] == "validation"]
        section = (source.get("section_timing_plausibility") or {}).get("train", {})
        if not rows or not heldout:
            raise ValueError("Detailed report lacks original train/validation observations")
    required = {n for g in pooled["collinearity"]["groups"]
                if len(g["members"]) > 1 and pooled["seconds_per_count"][g["name"]] > 0
                for n in g["members"]}
    timing = controlled_microbench(args.cc, args.micro_repeats, args.micro_rounds,
                                   max_repeats=args.micro_max_repeats, required_names=required)
    allocation = allocate_merged_coefficients(pooled, rows, timing, section)
    complete = allocation["all_merged_groups_resolved"]
    target = args.model_output or cal.ROOT / "scratch" / "work_calibration.refreshed.model.json"
    if target.resolve() == args.micro_only.resolve():
        raise ValueError("Refusing to overwrite source calibration")
    weights = {n: allocation["seconds_per_count"].get(n, 0.0) for n in cal.COUNTER_NAMES}
    if compact:
        source.update({"seconds_per_count": weights, "status": "complete" if complete else "incomplete",
                       "usable_for_tuning": complete, "provisional_allocation": False,
                       "unresolved_groups": allocation["unresolved_groups"],
                       "unresolved_counters": sorted(n for n, w in weights.items() if w is None),
                       "warnings": allocation["warnings"],
                       "merged_group_allocations": allocation["groups"],
                       "coefficient_allocation_method": allocation["method"],
                       "held_out_score_basis": "original_pooled_regression_not_refreshed_model",
                       "allocated_validation_status": "not_evaluated",
                       "allocation_training_basis": "regenerated_counter_observations",
                       "held_out_score": source["regression_held_out_score"]})
        source.pop("held_out_score_by_size", None)
        source.pop("allocated_validation_evidence", None)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(source, indent=2, allow_nan=False) + "\n")
    else:
        if complete:
            allocated = {"intercept_seconds": pooled["intercept_seconds"], "seconds_per_count": weights}
            prov = source["provenance"]
            def metrics(data):
                return cal.diagnostics(data, allocated, prov.get("ranking_noise_z", 2),
                                       prov.get("ranking_min_delta_seconds",
                                                cal.DEFAULT_MIN_DELTA_SECONDS))
            allocation["held_out_validation"] = metrics(heldout)
            allocation["held_out_validation_by_size"] = {
                str(n): metrics([r for r in heldout if r["size"] == n]) for n in cal.DEFAULT_SIZES}
        source["pooled_unmerging"] = allocation
        source["controlled_microbenchmark"] = timing
        source["warnings"] = allocation["warnings"]
        export_compact_model(source, target, args.micro_only)
        export_collinearity(source, args.collinearity_output or target.with_suffix(".collinearity.json"),
                            args.micro_only)
    target.with_suffix(".timing.json").write_text(json.dumps(timing, indent=2, allow_nan=False) + "\n")
    print(f"Saved refreshed model to {target}; fully allocated: {complete}")
