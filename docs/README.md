# Documentation

How to build and run the solver is in the [main README](../README.MD).

**Using the solver**

- [python-api.md](python-api.md): the Python packages and their backends
- [performance.md](performance.md): faster builds for newer CPUs, and how to compare builds

**How it works**

- [line-support.md](line-support.md): candidates, clue checks, branching and restarts
- [parameters.md](parameters.md): the solver's parameters and how to change them

**Tuning and calibration** (only needed to work on the solver's parameters)

- [interface-runner.md](interface-runner.md): running batches of puzzles in several processes
- [spsa-workflow.md](spsa-workflow.md): tuning the parameters and comparing the results
- [work-calibration.md](work-calibration.md): the model that predicts the solver's time from its work

**Background**

- [experiments/](experiments/README.md): reports of past experiments. You do not need them to use or change the solver.
- [releases/](releases/): release notes
