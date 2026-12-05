# Persistent work calibration model

`work_calibration.model.json` is the default work model for SPSA and sweep tuning. It records its own provenance (source commit, compiler, seed, dataset checksums) and held-out scores.

Generated reports, raw solver journals, and candidate models belong in ignored `scratch/`. Promote a candidate explicitly after review by replacing `work_calibration.model.json`.
