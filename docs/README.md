# Documentation

How to build and run the solver is in the [main README](../README.MD).

**Using the solver**

- [python-api.md](python-api.md): the Python packages and their backends

**How it works**

- [line-support.md](line-support.md): candidates, clue checks, branching and restarts
- [parameters.md](parameters.md): the solver's parameters and how to change them

**Measuring and tuning** (only needed to work on the solver itself)

- [performance.md](performance.md): compiler profiles and the tool that compares builds
- [interface-runner.md](interface-runner.md): running batches of puzzles in several processes
- [spsa-workflow.md](spsa-workflow.md): tuning the parameters and comparing the results
- [work-calibration.md](work-calibration.md): the model that predicts the solver's time from its work

**Background**

- [experiments/](experiments/README.md): reports of past experiments. You do not need them to use or change the solver.
- [releases/](releases/): release notes
