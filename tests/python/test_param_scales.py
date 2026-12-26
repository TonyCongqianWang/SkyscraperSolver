"""Tuning scales (log/linear) and frozen parameters (issue #110)."""
import argparse
from contextlib import redirect_stdout
import io
import json
import math
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]

import skyscraper_native.param_metadata as meta
from skyscraper_native.param_metadata import (LINEAR, LOG, from_unit, offset_value,
                            param_scale, to_unit)
from sample_parameters import setUpModule, tearDownModule  # noqa: E402,F401
from sample_parameters import (FROZEN_PARAMS, PARAM_METADATA, PARAM_SCALES, REGISTRY,  # noqa: E402
                               ROWS)
import skyscraper_tools.tuning.spsa_tune as tuning
import skyscraper_tools.tuning.sweep_tune as sweep

ALL_LOG_NAMES = sorted(PARAM_SCALES)
LOG_NAMES = ['FACTOR_LE7', 'FACTOR_S8']
LINEAR_FLOAT = 'WEIGHT_S8'
INTEGER = 'COUNT_A'


class TransformTests(unittest.TestCase):
    def test_declared_scales(self):
        self.assertEqual(ALL_LOG_NAMES, LOG_NAMES)
        for name in LOG_NAMES:
            self.assertEqual(ROWS[name][1:3], (0.1, 4.0))
        self.assertEqual(set(PARAM_SCALES.values()), {LOG})
        self.assertEqual(param_scale(LINEAR_FLOAT), LINEAR)
        self.assertEqual(param_scale(ROWS[LOG_NAMES[0]]), LOG)
        self.assertEqual(param_scale(('NOT_A_PARAMETER', 0, 1, 0, float, 1)), LINEAR)

    def test_round_trips_for_every_parameter(self):
        for name, low, high, default, kind, _ in PARAM_METADATA:
            with self.subTest(name=name):
                self.assertLessEqual(low, default)
                self.assertLessEqual(default, high)
                self.assertEqual(from_unit(name, 0.0), kind(low))
                self.assertEqual(from_unit(name, 1.0), kind(high))
                # The solver rejects an int for a double (bounds like 1500).
                self.assertIs(type(from_unit(name, -1.0)), kind)
                self.assertIs(type(from_unit(name, 2.0)), kind)
                self.assertEqual(to_unit(name, low), 0.0)
                self.assertEqual(to_unit(name, high), 1.0)
                u = to_unit(name, default)
                self.assertTrue(0.0 <= u <= 1.0)
                if kind is int:
                    self.assertEqual(from_unit(name, u), default)
                else:
                    self.assertAlmostEqual(from_unit(name, u) / (default or 1), default / (default or 1), places=12)
                for v in (0.0, 0.123, 0.5, 0.987, 1.0):
                    self.assertAlmostEqual(to_unit(name, from_unit(name, v, rounded=False)), v, places=12)

    def test_linear_and_log_formulas(self):
        _, low, high, *_ = ROWS[LINEAR_FLOAT]
        self.assertAlmostEqual(to_unit(LINEAR_FLOAT, low + 0.25 * (high - low)), 0.25)
        self.assertAlmostEqual(from_unit(LINEAR_FLOAT, 0.25), low + 0.25 * (high - low))
        name = LOG_NAMES[0]
        _, low, high, *_ = ROWS[name]
        middle = math.sqrt(low * high)  # geometric midpoint
        self.assertAlmostEqual(to_unit(name, middle), 0.5)
        self.assertAlmostEqual(from_unit(name, 0.5), middle)
        self.assertAlmostEqual(to_unit(name, 1.5), math.log(1.5 / low) / math.log(high / low))
        # An explicit scale overrides the declaration (older linear sidecars).
        self.assertAlmostEqual(to_unit(name, middle, LINEAR), (middle - low) / (high - low))
        self.assertAlmostEqual(from_unit(name, 0.5, LINEAR), (low + high) / 2)

    def test_clipping_integers_and_fixed_ranges(self):
        name = LOG_NAMES[0]
        _, low, high, *_ = ROWS[name]
        self.assertEqual(to_unit(name, 0.0), 0.0)  # below a log bound, even <= 0
        self.assertEqual(to_unit(name, 1e9), 1.0)
        self.assertEqual(from_unit(name, -3.0), low)
        self.assertEqual(from_unit(name, 7.0), high)
        _, low, high, *_ = ROWS[INTEGER]
        value = from_unit(INTEGER, 0.3)
        self.assertIsInstance(value, int)
        self.assertEqual(value, round(low + 0.3 * (high - low)))
        self.assertIsInstance(from_unit(INTEGER, 0.3, rounded=False), float)
        fixed = ('FIXED', 3.0, 3.0, 3.0, float, 1.0)
        self.assertEqual((to_unit(fixed, 7.0), from_unit(fixed, 0.6)), (0.0, 3.0))

    def test_offsets_are_multiplicative_for_log_and_additive_for_linear(self):
        name = LOG_NAMES[0]
        _, low, high, *_ = ROWS[name]
        for start in (0.3, 1.0, 2.0):
            self.assertAlmostEqual(offset_value(name, start, 0.1) / start, (high / low) ** 0.1)
            self.assertAlmostEqual(offset_value(name, start, -0.1) / start, (high / low) ** -0.1)
        _, low, high, *_ = ROWS[LINEAR_FLOAT]
        for start in (2000.0, 5000.0):
            self.assertAlmostEqual(offset_value(LINEAR_FLOAT, start, 0.1) - start, 0.1 * (high - low))

    def test_invalid_declarations_are_rejected(self):
        name = LOG_NAMES[0]
        for bad in ({name: 'sqrt'}, {INTEGER: LOG}, {'FROZEN_RATIO_S9': LOG}):
            with self.subTest(bad=bad), patch.dict(meta.PARAM_SCALES, bad), \
                 self.assertRaises(ValueError):
                meta._validate_scales()
        with patch.object(meta, 'FROZEN_PARAMS', FROZEN_PARAMS | {'NOT_A_PARAMETER'}), \
             self.assertRaisesRegex(ValueError, 'Unknown frozen'):
            meta._validate_scales()


class OptimizerTests(unittest.TestCase):
    def setUp(self):
        (ROOT / 'scratch').mkdir(exist_ok=True)
        temporary = tempfile.TemporaryDirectory(dir=ROOT / 'scratch')
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)

    def args(self, **overrides):
        values = dict(size=8, seed=7, log=None, batch_size=2,
                      iterations=1, alpha=0.0, gamma=0.0, perturb=0.03, lr=0.01,
                      max_solutions=2, directions=1)
        values.update(overrides)
        return argparse.Namespace(**values)

    def run_spsa(self, args, loss_scale=1.0, fake_loss=None):
        """One seeded SPSA iteration with a fake loss; returns the probed physical values."""
        probes = []
        def loss(theta):
            probes.append(tuning.get_physical_params(theta))
            value = fake_loss(theta) if fake_loss else loss_scale * sum(theta)
            return value, value, {'rows': 2, 'timeouts': 0, 'limits': 0}
        path = self.folder / 'winner.txt'
        random.seed(args.seed)
        with patch.object(tuning, 'resolve_winners_filename', return_value=str(path)), \
             patch.object(tuning, 'build_loss_evaluator', return_value=loss), \
             patch.object(tuning, 'sample_training_panel', return_value={}), \
             patch.object(tuning, 'RUN_METADATA', None), redirect_stdout(io.StringIO()):
            final = tuning.run_spsa(args, None, None, 1).theta
        return probes, final, path

    def test_spsa_probes_log_parameters_multiplicatively(self):
        args = self.args(size=7)
        probes, final, path = self.run_spsa(args)
        self.assertEqual(len(probes), 2)
        plus, minus = probes
        start = tuning.get_physical_params(tuning.project_constraints(tuning.get_default_theta()))
        tuned = [n for n in LOG_NAMES if n in meta.get_active_param_names(args.size)]
        self.assertTrue(tuned)
        for name in tuned:
            _, low, high, _, _, scale = ROWS[name]
            factor = (high / low) ** (args.perturb * scale)
            ratios = sorted((plus[name] / start[name], minus[name] / start[name]))
            self.assertAlmostEqual(ratios[0], 1 / factor)
            self.assertAlmostEqual(ratios[1], factor)
        _, low, high, _, _, scale = ROWS['SHARED']  # linear
        self.assertAlmostEqual(abs(plus['SHARED'] - start['SHARED']),
                               args.perturb * scale * (high - low))
        # The step is also taken in log coordinates; winners stay physical.
        physical = tuning.get_physical_params(final)
        winners = {line.split()[1]: float(line.split()[2])
                   for line in path.read_text().splitlines() if line.startswith('#define')}
        for name in tuned:
            self.assertAlmostEqual(winners[name], physical[name])
            self.assertAlmostEqual(to_unit(name, winners[name]), final[ROW_INDEX[name]])
        sidecar = json.loads(path.with_suffix('.json').read_text())
        recorded = {row['name']: row['scale'] for row in sidecar['parameter_metadata']}
        self.assertEqual({n for n, s in recorded.items() if s == LOG}, set(ALL_LOG_NAMES))
        self.assertEqual(sidecar['frozen_parameters'], sorted(FROZEN_PARAMS))
        self.assertFalse(FROZEN_PARAMS & set(sidecar['active_parameters']))
        self.assertFalse(FROZEN_PARAMS & set(winners))

    def test_step_is_capped_at_the_perturbation(self):
        self.assertEqual(tuning.DEFAULT_STEP_CAP, 0.05)
        # A huge learning rate: the step cap (in perturbation widths) binds.
        start = tuning.project_constraints(tuning.get_default_theta())
        widths = {name: 0.03 * ROWS[name][5] for name in ROWS}
        _, capped, _ = self.run_spsa(self.args(lr=100.0, step_cap=1.0))
        moves = {name: abs(capped[i] - start[i]) for name, i in ROW_INDEX.items()}
        for name, move in moves.items():
            self.assertLessEqual(move, widths[name] + 1e-12, name)
        self.assertTrue(any(abs(move - widths[name]) < 1e-12 for name, move in moves.items()))
        # Without the cap the same step goes further.
        _, free, _ = self.run_spsa(self.args(lr=100.0, step_cap=0.0))
        self.assertTrue(any(abs(free[i] - start[i]) > widths[name] + 1e-9
                            for name, i in ROW_INDEX.items()))

    def test_step_is_taken_in_perturbation_widths(self):
        # The fake loss is sum(theta): with one direction every coordinate's
        # gradient per width has the same magnitude, so every free parameter
        # moves the same number of its own perturbation widths.
        start = tuning.project_constraints(tuning.get_default_theta())
        _, final, path = self.run_spsa(self.args(lr=0.1, step_cap=0.0))
        moves = [abs(final[i] - start[i]) / (0.03 * ROWS[name][5])
                 for name, i in ROW_INDEX.items()
                 if final[i] != start[i] and 0.0 < final[i] < 1.0]
        self.assertGreater(len(moves), 5)
        for move in moves:
            self.assertAlmostEqual(move, moves[0], places=6)
        sidecar = json.loads(path.with_suffix('.json').read_text())
        self.assertEqual(sidecar['optimizer'], 'spsa_widths')

    def test_gradient_scale_is_bias_corrected_from_the_first_iteration(self):
        # The gradient-norm average starts at zero and is bias-corrected, so the
        # normalized gradient, and with it every step, does not depend on the
        # loss's scale, even in the first iterations. An average started at 1.0
        # made steps from losses with small gradients (~1e-3) almost vanish.
        self.assertAlmostEqual(tuning.bias_corrected(0.1 * 0.002, 0.9, 1), 0.002)
        args = self.args(lr=0.1, step_cap=0.0, iterations=3)
        _, unit, _ = self.run_spsa(args)
        _, small, _ = self.run_spsa(args, loss_scale=1e-3)
        start = tuning.project_constraints(tuning.get_default_theta())
        self.assertTrue(any(abs(u - s) > 1e-6 for u, s in zip(unit, start)))
        for u, s in zip(unit, small):
            self.assertAlmostEqual(u, s, places=9)

    def test_a_blowup_raises_the_gradient_scale_of_the_following_steps(self):
        # One probe of the second iteration blows up (calls 1-2 are the first
        # iteration's pair): its norm enters the running scale in full, so the
        # steps of that and the following iterations are smaller.
        def run(blowup):
            calls = []
            def loss(theta):
                calls.append(1)
                return sum(theta) + (1e6 if blowup and len(calls) == 3 else 0.0)
            _, _, path = self.run_spsa(self.args(lr=0.1, step_cap=0.0, iterations=5),
                                       fake_loss=loss)
            evaluations = json.loads(path.with_suffix('.json').read_text())['evaluations']
            return [e['grad_scale'] for e in evaluations]
        calm, blown = run(False), run(True)
        self.assertAlmostEqual(blown[0], calm[0])
        for k in range(1, 5):
            self.assertGreater(blown[k], 100 * calm[k])

    def test_steps_stay_within_the_trust_radius(self):
        self.assertEqual(tuning.DEFAULT_TRUST_RADIUS, 4.0)
        start = tuning.project_constraints(tuning.get_default_theta())
        _, final, _ = self.run_spsa(self.args(lr=100.0, step_cap=0.0, iterations=3))
        moves = {name: abs(final[i] - start[i]) / (0.03 * ROWS[name][5])
                 for name, i in ROW_INDEX.items() if 0.0 < final[i] < 1.0}
        self.assertTrue(all(move <= 4.0 + 1e-9 for move in moves.values()))
        self.assertTrue(any(abs(move - 4.0) < 1e-9 for move in moves.values()))

    def test_blowup_damping_shrinks_only_steps_towards_the_blowup_side(self):
        damping = tuning.blowup_damping
        # 36 spikes, all on the parameter's high side: z**2 = 36.
        self.assertAlmostEqual(damping(-0.2, 36, 36), 9 / 36)  # moves up: damped
        self.assertEqual(damping(0.2, 36, 36), 1.0)             # moves down: free
        self.assertEqual(damping(-0.2, -36, 36), 1.0)           # blowups on the low side
        # Sides within chance (|z| <= 3) and no spikes leave steps alone, or
        # every parameter would drift away from a random side.
        self.assertEqual(damping(-0.2, 18, 36), 1.0)
        self.assertEqual(damping(-0.2, 0, 0), 1.0)

    def test_blowups_are_attributed_to_the_parameter_that_causes_them(self):
        # Raising every parameter lowers the loss, but raising the culprit above
        # its start blows up a tenth of those probes (rare, as real blowups are,
        # so the running median stays typical): the spikes sit on its high side.
        # A trust radius of half a width keeps the culprit at the cliff, so its
        # high probe keeps blowing up.
        start = tuning.project_constraints(tuning.get_default_theta())
        culprit = ROW_INDEX['COUNT_B']
        rng = random.Random(3)
        def cliff(theta):
            value = -sum(theta)
            if theta[culprit] > start[culprit] + 1e-12 and rng.random() < 0.1:
                value += 1000.0
            return value
        _, final, path = self.run_spsa(self.args(lr=0.5, iterations=40, directions=8,
                                                 batch_size=16, trust_radius=0.5), fake_loss=cliff)
        blowups = json.loads(path.with_suffix('.json').read_text())['blowups']
        self.assertGreaterEqual(blowups['spikes'], 5)
        self.assertEqual(blowups['flagged'].get('COUNT_B'), 'high')
        side = blowups['side']
        self.assertEqual(max(side, key=lambda name: abs(side[name])), 'COUNT_B')
        self.assertLessEqual(final[culprit], start[culprit] + 1e-12)

    def test_sweep_grid_is_multiplicative_for_log_parameters(self):
        values = sweep.default_values()
        for name in LOG_NAMES:
            _, low, high, _, _, scale = ROWS[name]
            values[name] = math.sqrt(low * high)  # the whole grid fits
            grid = sweep.candidate_values(name, values, .03)
            self.assertEqual(len(grid), len(sweep.MULTIPLIERS))
            for value, multipliers in grid.items():
                factor = (high / low) ** (multipliers[0] * .03 * scale)
                self.assertAlmostEqual(value / values[name], factor)
        grid = sweep.candidate_values(LINEAR_FLOAT, values, .03)
        _, low, high, _, _, scale = ROWS[LINEAR_FLOAT]
        for value, multipliers in grid.items():
            self.assertAlmostEqual(value - values[LINEAR_FLOAT],
                                   multipliers[0] * .03 * scale * (high - low))

    def test_sweep_comparison_theta_round_trips_log_winners(self):
        values = sweep.default_values()
        theta = [to_unit(row, values[row[0]]) for row in PARAM_METADATA]
        physical = tuning.get_physical_params(theta)
        for name in LOG_NAMES:
            self.assertAlmostEqual(physical[name], values[name])


ROW_INDEX = {row[0]: i for i, row in enumerate(PARAM_METADATA)}


class FrozenTests(unittest.TestCase):
    def test_frozen_parameters_keep_their_defaults(self):
        defaults = tuning.get_physical_params(tuning.get_default_theta())
        for name in FROZEN_PARAMS:
            self.assertAlmostEqual(defaults[name], ROWS[name][3])

    def test_no_active_set_contains_a_frozen_parameter(self):
        for size in (7, 8, 9):
            with self.subTest(size=size):
                active = meta.get_active_param_names(size)
                self.assertFalse(active & FROZEN_PARAMS)
                everything = meta.get_active_param_names(size, include_frozen=True)
                self.assertEqual(everything - FROZEN_PARAMS, active)
                self.assertTrue(everything & FROZEN_PARAMS)
        self.assertEqual(meta.get_active_param_names(5), meta.get_active_param_names(7))
        for mode in sweep.SWEEP_MODES:
            with self.subTest(mode=mode):
                self.assertFalse(set(sweep.active_parameters(mode)) & FROZEN_PARAMS)

    def test_explicit_requests_fail(self):
        frozen = 'FROZEN_COUNT'
        with self.assertRaisesRegex(ValueError, frozen):
            meta.require_tunable(['COUNT_A', frozen])
        meta.require_tunable(['COUNT_A'])
        values = sweep.default_values()
        with self.assertRaisesRegex(ValueError, 'Frozen'):
            sweep.candidate_values(frozen, values, .03)
        with self.assertRaisesRegex(ValueError, 'Frozen'):
            sweep.coordinate_sweep(values, ['COUNT_A', frozen], [8, 9],
                                   lambda *_: {}, random.Random(1), .03, log=lambda *_: None)
        args = argparse.Namespace(size=8, batch_size=2, iterations=1,
                                  directions=1, perturb=.03, lr=.01, alpha=0, gamma=0)
        with patch.object(tuning, 'get_active_param_names', return_value={frozen}), \
             patch.object(tuning, 'build_loss_evaluator') as evaluator, \
             redirect_stdout(io.StringIO()), self.assertRaisesRegex(ValueError, 'Frozen'):
            tuning.run_spsa(args, None, None, 1)
        evaluator.assert_not_called()

    def test_apply_winners_keeps_frozen_defaults(self):
        frozen, tuned = 'FROZEN_RATIO_S9', 'RATIO_S9'
        with tempfile.TemporaryDirectory() as folder:
            registry = Path(folder) / 'parameters.toml'
            shutil.copy(REGISTRY, registry)
            winners = Path(folder) / 'winners.txt'
            winners.write_text(f'#define {frozen} 0.5\n#define {tuned} 0.6\n')
            result = subprocess.run([sys.executable, '-m', 'skyscraper_tools.tuning.apply_winners',
                                     str(winners), '--no-update-tune', '--registry', str(registry),
                                     '--no-generate'],
                                    cwd=folder, capture_output=True, text=True, check=True)
            entries = {e['name']: e for e in tomllib.loads(registry.read_text())['parameter']}
        self.assertIn(f'skipping frozen parameters: {frozen}', result.stdout)
        self.assertEqual(entries[frozen]['default'], meta.COMPILED_DEFAULTS[frozen])
        self.assertEqual(entries[tuned]['default'], 0.6)
        # --no-update-tune keeps the previous tuning starting point.
        start = next(row[3] for row in meta.PARAM_METADATA if row[0] == tuned)
        self.assertEqual(entries[tuned]['tuning_default'], start)

    def test_apply_winners_updates_tuning_start(self):
        from skyscraper_tools.tuning.apply_winners import apply
        text = REGISTRY.read_text()
        name = 'RATIO_S9'
        default = meta.COMPILED_DEFAULTS[name]
        # --no-update-tune records the old start; a later full update drops it.
        text, _ = apply(text, {name: '0.9'}, update_tune=False)
        entry = next(e for e in tomllib.loads(text)['parameter'] if e['name'] == name)
        self.assertEqual((entry['default'], entry['tuning_default']), (0.9, default))
        text, changes = apply(text, {name: '0.5'})
        entry = next(e for e in tomllib.loads(text)['parameter'] if e['name'] == name)
        self.assertEqual(changes, [(name, 0.9, '0.5')])
        self.assertEqual(entry['default'], 0.5)
        self.assertNotIn('tuning_default', entry)

    def test_apply_rejects_invalid_integer_winners(self):
        from skyscraper_tools.parameters import RegistryError
        from skyscraper_tools.tuning.apply_winners import apply
        text = REGISTRY.read_text()
        for raw in ('3.9', 'nan', 'inf', '-inf', '3.0000000000000001'):
            with self.subTest(raw=raw):
                with self.assertRaisesRegex(RegistryError, 'COUNT_A'):
                    apply(text, {'COUNT_A': raw})

    def test_custom_registry_requires_no_generate(self):
        from skyscraper_tools.tuning import apply_winners
        with tempfile.TemporaryDirectory() as folder:
            registry = Path(folder) / 'parameters.toml'
            shutil.copy(REGISTRY, registry)
            before = registry.read_bytes()
            winners = Path(folder) / 'winners.txt'
            winners.write_text('COUNT_A = 140123.0\n')
            args = [str(winners), '--registry', str(registry)]
            with patch.object(apply_winners, 'write') as generate:
                with self.assertRaises(SystemExit) as error:
                    apply_winners.main(args)
                self.assertEqual(error.exception.code, 2)
                self.assertEqual(registry.read_bytes(), before)
                apply_winners.main(args + ['--no-generate'])
                generate.assert_not_called()
            self.assertNotEqual(registry.read_bytes(), before)

    def test_apply_winners_rejects_unknown_names(self):
        from skyscraper_tools.parameters import RegistryError
        from skyscraper_tools.tuning.apply_winners import apply
        text = REGISTRY.read_text()
        with self.assertRaisesRegex(RegistryError, 'unknown parameter.*WEIGHT_S99'):
            apply(text, {'WEIGHT_S9': '1500', 'WEIGHT_S99': '1'})

    def test_apply_winners_cli_writes_nothing_on_unknown_names(self):
        frozen, tuned = 'FROZEN_RATIO_S9', 'RATIO_S9'
        with tempfile.TemporaryDirectory() as folder:
            registry = Path(folder) / 'parameters.toml'
            shutil.copy(REGISTRY, registry)
            before = registry.read_bytes()
            winners = Path(folder) / 'winners.txt'
            # A frozen name is still only skipped; the typo fails the run.
            winners.write_text(f'#define {frozen} 0.5\n#define {tuned} 0.6\n'
                               f'#define {tuned}X 0.7\n')
            result = subprocess.run([sys.executable, '-m', 'skyscraper_tools.tuning.apply_winners',
                                     str(winners), '--registry', str(registry), '--no-generate'],
                                    cwd=folder, capture_output=True, text=True)
            self.assertEqual(registry.read_bytes(), before)
        self.assertEqual(result.returncode, 1)
        self.assertIn(f'unknown parameter(s) in the winners file: {tuned}X', result.stderr)
        self.assertNotIn('Saved changes', result.stdout)

    def test_apply_winners_keeps_a_pair_at_its_constraint(self):
        from skyscraper_tools.parameters import RegistryError
        from skyscraper_tools.tuning.apply_winners import apply
        text = REGISTRY.read_text()
        low, high = 'KNOT_1_LE7', 'KNOT_2_LE7'
        # A sweep left the warps at the 0.02 minimum gap; 15 digits would
        # round the low one up by an ulp past it.
        winners = {'KNOT_0_LE7': '0.1', low: '0.26910999999999996',
                   high: '0.28910999999999998'}
        text, _ = apply(text, winners)
        entries = {e['name']: e for e in tomllib.loads(text)['parameter']}
        self.assertLessEqual(entries[low]['default'], entries[high]['default'] - 0.02)
        self.assertEqual(entries[low]['default'], 0.26910999999999996)
        with self.assertRaisesRegex(RegistryError, 'break parameter constraint'):
            apply(text, {low: '0.5', high: '0.4'})

    def test_apply_winners_writes_doubles_as_floats(self):
        from skyscraper_tools.tuning.apply_winners import apply
        text = REGISTRY.read_text()
        # A sweep winner at an integer bound is written as 16 in its file.
        text, _ = apply(text, {'POWER_LE7': '1', 'WEIGHT_S9': '1500'})
        entries = {e['name']: e for e in tomllib.loads(text)['parameter']}
        self.assertIs(type(entries['POWER_LE7']['default']), float)
        self.assertIs(type(entries['WEIGHT_S9']['default']), float)


if __name__ == '__main__':
    unittest.main()
