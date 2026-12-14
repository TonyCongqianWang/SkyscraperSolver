/* Focused C checks linked to production evaluation and routing code. */
#include <assert.h>
#include <limits.h>
#include <stdio.h>
#include <string.h>
#include "params_math.h"
#include "params_access.h"
#include "params_depth_arrays.h"
#include "entropy.h"
#include "bit_ops.h"
#include "pruning_configs.h"
#include "strategy_routing.h"

const t_check_mode g_check_constr = {
	1, 0, 0, 0.0, {0.35, 0.70, 0}};
int prune_strat_depth_bucket(t_solver_state *p, int b)
{
	(void)p;
	return (b);
}

/* One solver instance whose configuration the checks write and whose
 * depth tables they prepare for size 8. */
static t_solver_state g_state;

static void prepare(void)
{
	g_state.run.size = 8;
	g_state.run.squared_size = 64;
	solver_config_ensure(&g_state.config);
	init_depth_arrays(&g_state);
}

static void near(double a, double b)
{
	assert(a - b < 1e-8 && b - a < 1e-8);
}

static void check_model(void)
{
	double *const warps[][3] = {
		{&params(&g_state)->depth_warp_0_le7, &params(&g_state)->depth_warp_1_le7, &params(&g_state)->depth_warp_2_le7},
		{&params(&g_state)->depth_warp_0_s8, &params(&g_state)->depth_warp_1_s8, &params(&g_state)->depth_warp_2_s8},
		{&params(&g_state)->depth_warp_0_s9, &params(&g_state)->depth_warp_1_s9, &params(&g_state)->depth_warp_2_s9},
		{&params(&g_state)->num_set_warp_0_le7, &params(&g_state)->num_set_warp_1_le7, &params(&g_state)->num_set_warp_2_le7},
		{&params(&g_state)->num_set_warp_0_s8, &params(&g_state)->num_set_warp_1_s8, &params(&g_state)->num_set_warp_2_s8},
		{&params(&g_state)->num_set_warp_0_s9, &params(&g_state)->num_set_warp_1_s9, &params(&g_state)->num_set_warp_2_s9}
	};
	int size, depth, set;
	double d, s, alpha;

	params(&g_state)->effective_depth_c0 = .5;
	params(&g_state)->effective_depth_cd = .1;
	params(&g_state)->effective_depth_cs = -.1;
	params(&g_state)->effective_depth_cdd = 0;
	params(&g_state)->effective_depth_cds = 0;
	params(&g_state)->effective_depth_css = 0;
	for (int group = 0; group < 6; group++)
		for (int knot = 0; knot < 3; knot++)
			*warps[group][knot] = .25 * (knot + 1);
	for (size = 4; size <= 9; size++)
	{
		for (depth = 0; depth <= size * size; depth++)
			for (set = 0; set <= size * size; set++)
			{
				d = (double)depth / (size * size);
				s = (double)set / (size * size);
				alpha = .5 + .1 * d - .1 * s;
				near(effective_depth(params(&g_state), size, depth, set),
					(1 - alpha) * d + alpha * s);
			}
		for (set = 0; set < 3; set++)
		{
			near(get_depth_warp(params(&g_state), size, set), .25 * (set + 1));
			near(get_num_set_warp(params(&g_state), size, set), .25 * (set + 1));
		}
	}
	params(&g_state)->effective_depth_cdd = .7;
	params(&g_state)->effective_depth_cds = -.3;
	params(&g_state)->effective_depth_css = .2;
	d = .25;
	s = .75;
	alpha = .5 + .1*d - .1*s + .7*d*d - .3*d*s + .2*s*s;
	near(effective_depth(params(&g_state), 8, 16, 48), (1 - alpha)*d + alpha*s);
	params(&g_state)->effective_depth_cdd = 0;
	params(&g_state)->effective_depth_cds = 0;
	params(&g_state)->effective_depth_css = 0;
	params(&g_state)->num_set_warp_0_s8 = .8;
	params(&g_state)->num_set_warp_1_s8 = .2; /* Order is kept by tuning only. */
	alpha = .5 + .1*.25 - .1*.8;
	near(effective_depth(params(&g_state), 8, 16, 16), (1-alpha)*.25 + alpha*.8);
	params(&g_state)->num_set_warp_0_s8 = .25;
	params(&g_state)->num_set_warp_1_s8 = .5;
}

static double interpolate(double t, const double *values)
{
	double w[SCHEDULE_KNOT_COUNT], result = 0;

	compute_catmull_weights(t, w);
	for (int i = 0; i < SCHEDULE_KNOT_COUNT; i++)
		result += w[i] * values[i];
	return (result);
}

static void check_spline_knots(void)
{
	const double knots[] = {0, 1.0/64, .25, .5, 1};
	const double values[] = {3, 9, -2, 4, 7};
	double w[SCHEDULE_KNOT_COUNT], left, right, scale, eps = 1e-7;

	prepare();
	scale = tables(&g_state)->min_entropy_scale;
	assert(tables(&g_state)->prune_min_entropy[PRUNE_D1][0]
		== (int)(params(&g_state)->prune_min_entropy_d1_p00 * scale + 0.5));
	assert(tables(&g_state)->prune_min_entropy[PRUNE_D1][DEPTH_STRIDE + 1]
		== (int)(params(&g_state)->prune_min_entropy_d1_p1_64 * scale + 0.5));
	for (int i = 0; i < SCHEDULE_KNOT_COUNT; i++)
	{
		compute_catmull_weights(knots[i], w);
		for (int j = 0; j < SCHEDULE_KNOT_COUNT; j++)
			near(w[j], i == j ? 1 : 0);
		near(interpolate(knots[i], values), values[i]);
		left = (values[i] - interpolate(knots[i] - eps, values)) / eps;
		right = (interpolate(knots[i] + eps, values) - values[i]) / eps;
		assert(left - right < .02 && right - left < .02);
	}
}

static void check_boundaries(void)
{
	double w[SCHEDULE_KNOT_COUNT], t;
	int i;

	/* The exact thresholds here and in check_node_schedules assume a
	   neutral size-8 multiplier. */
	params(&g_state)->min_entropy_scale_s8 = 1;
	for (i = -2; i <= 6; i++)
	{
		t = i * .25;
		compute_catmull_weights(t, w);
		near(w[0] + w[1] + w[2] + w[3] + w[4], 1);
		/* These knot values define an exactly linear schedule. */
		near(w[1]/64 + w[2]*.25 + w[3]*.5 + w[4], t);
	}
	params(&g_state)->effective_depth_cd = 0;
	params(&g_state)->effective_depth_cs = 0;
	/* The blend is clamped to [0, 1]: all set-cell or all depth progress. */
	params(&g_state)->effective_depth_c0 = 2;
	near(effective_depth(params(&g_state), 8, 16, 48), .75);
	params(&g_state)->effective_depth_c0 = -2;
	near(effective_depth(params(&g_state), 8, 16, 48), .25);
	params(&g_state)->prune_min_entropy_d1_p00 = 0;
	params(&g_state)->prune_min_entropy_d1_p1_64 = 15625;
	params(&g_state)->prune_min_entropy_d1_p25 = 250000;
	params(&g_state)->prune_min_entropy_d1_p50 = 500000;
	params(&g_state)->prune_min_entropy_d1_p100 = 1000000;
	prepare();
	assert(tables(&g_state)->prune_min_entropy[PRUNE_D1][16 * DEPTH_STRIDE + 48] == 250000);
	params(&g_state)->effective_depth_c0 = 2;
	prepare();
	assert(tables(&g_state)->prune_min_entropy[PRUNE_D1][16 * DEPTH_STRIDE + 48] == 750000);
	assert(schedule_int(-10) == 0);
	assert(schedule_int(1e20) == INT_MAX);
	params(&g_state)->effective_depth_c0 = .5;
	params(&g_state)->effective_depth_cd = .1;
	params(&g_state)->effective_depth_cs = -.1;
}

static void check_node_schedules(void)
{
	t_solver_state *p = &g_state;
	t_node_state node;
	int a, b;
	double t;

	memset(&p->run, 0, sizeof(p->run));
	memset(&node, 0, sizeof(node));
	node.solver = p;
	p->run.cur_node = &node;
	node.tree.depth = 16;
	node.domain.num_unset = 48;
	prepare();
	a = prune_current_step(p);
	node.domain.num_unset = 16;
	b = prune_current_step(p);
	assert(a == 16 * DEPTH_STRIDE + 16);
	assert(b == 16 * DEPTH_STRIDE + 48);
	assert(tables(&g_state)->prune_min_entropy[PRUNE_D1][a] != tables(&g_state)->prune_min_entropy[PRUNE_D1][b]);
	t = effective_depth(params(&g_state), 8, 16, 48);
	assert(tables(&g_state)->prune_min_entropy[PRUNE_D1][b] == (int)(1000000*t + .5));
	assert(node.tree.depth == 16);
	node.tree.depth = 0;
	assert(prune_current_step(p) == 48); /* The root uses the same table. */
	node.domain.num_unset = 64;
	assert(prune_current_step(p) == 0);
	node.domain.num_unset = 62;
	assert(prune_current_step(p) == 2);
	node.domain.num_unset = 60; /* givens count like solver assignments */
	assert(prune_current_step(p) == 4);
	assert(tables(&g_state)->prune_min_entropy[PRUNE_D1][0] != tables(&g_state)->prune_min_entropy[PRUNE_D1][2]);
}

/* Independent domain scan, retained only as a test oracle. */
static int recompute_entropy(const t_node_state *node, int size)
{
	int total = 0;

	for (int i = 0; i < size * size; i++)
		total += get_log2_scaled(bit_count(node->domain.valid_val_bmps[i]))
			* get_weight_cell(params(&g_state), size) / ENTROPY_SCALE;
	for (int i = 0; i < 2 * size; i++)
		for (int v = 0; v < size; v++)
			total += get_log2_scaled(
				bit_count(node->domain.constrs.positions[i][v]))
				* get_weight_constr(params(&g_state), size) / ENTROPY_SCALE;
	return (total);
}

/* All thresholds are raw entropy units read from the bucket's schedules. */
static void check_prune_configs(void)
{
	t_prune_routine_cfg cfg;
	t_check_mode mode;
	t_node_state empty, node;
	int size, i, v, method, b;

	for (size = 4; size <= 9; size++)
	{
		memset(&empty, 0, sizeof(empty));
		for (i = 0; i < size*size; i++)
			empty.domain.valid_val_bmps[i] = (short)((1 << size) - 1);
		for (i = 0; i < 2*size; i++)
			for (v = 0; v < size; v++)
				empty.domain.constrs.positions[i][v] = (t_u16)((1 << size) - 1);
		assert(compute_max_entropy(params(&g_state), size) == recompute_entropy(&empty, size));
	}
	prepare();
	b = 3 * DEPTH_STRIDE + 20;
	memset(&node, 0, sizeof(node));
	node.solver = &g_state;
	for (method = 0; method < PRUNE_METHOD_COUNT; method++)
	{
		init_prune_cfg(&cfg, &node, method, b);
		assert(cfg.min_entropy == tables(&g_state)->prune_min_entropy[method][b]);
		assert(cfg.constr.global_min_entropy == cfg.min_entropy);
		assert(cfg.constr.min_entropy == tables(&g_state)->constr_local_min_entropy[b]);
		assert(cfg.constr.max_entropy == tables(&g_state)->constr_local_max_entropy[b]);
		assert(cfg.lookahead.check_mode.constr.global_min_entropy
			== tables(&g_state)->lookahead_constr_global_min_entropy[b]);
	}
	mode = lookahead_check_mode(&g_state, b);
	assert(mode.run_constr && mode.run_prop);
	assert(mode.continue_min_entropy == tables(&g_state)->lookahead_continue_min_entropy[b]);
	assert(mode.continue_slope == tables(&g_state)->lookahead_continue_slope[b]);
	assert(mode.constr.min_entropy == tables(&g_state)->lookahead_constr_local_min_entropy[b]);
	assert(mode.constr.max_entropy == tables(&g_state)->lookahead_constr_local_max_entropy[b]);
	mode = main_check_mode(&g_state, b);
	assert(mode.run_constr && mode.run_prop);
	assert(mode.continue_min_entropy == tables(&g_state)->main_continue_min_entropy[b]);
	assert(mode.continue_slope == tables(&g_state)->main_continue_slope[b]);
	assert(mode.constr.min_entropy == tables(&g_state)->main_constr_local_min_entropy[b]);
	assert(mode.constr.max_entropy == tables(&g_state)->main_constr_local_max_entropy[b]);
	assert(mode.constr.global_min_entropy
		== tables(&g_state)->main_constr_global_min_entropy[b]);
}

static void check_grid_schedule_knots(void)
{
	const int positions[] = {0, 1, 16, 32, 64};
	int *const grids[][SCHEDULE_KNOT_COUNT] = {
		{&params(&g_state)->prune_min_entropy_constr_p00, &params(&g_state)->prune_min_entropy_constr_p1_64,
		 &params(&g_state)->prune_min_entropy_constr_p25, &params(&g_state)->prune_min_entropy_constr_p50,
		 &params(&g_state)->prune_min_entropy_constr_p100},
		{&params(&g_state)->prune_min_entropy_d1_p00, &params(&g_state)->prune_min_entropy_d1_p1_64,
		 &params(&g_state)->prune_min_entropy_d1_p25, &params(&g_state)->prune_min_entropy_d1_p50,
		 &params(&g_state)->prune_min_entropy_d1_p100},
		{&params(&g_state)->lookahead_constr_global_min_entropy_p00,
		 &params(&g_state)->lookahead_constr_global_min_entropy_p1_64,
		 &params(&g_state)->lookahead_constr_global_min_entropy_p25,
		 &params(&g_state)->lookahead_constr_global_min_entropy_p50,
		 &params(&g_state)->lookahead_constr_global_min_entropy_p100},
		{&params(&g_state)->main_constr_global_min_entropy_p00,
		 &params(&g_state)->main_constr_global_min_entropy_p1_64,
		 &params(&g_state)->main_constr_global_min_entropy_p25,
		 &params(&g_state)->main_constr_global_min_entropy_p50,
		 &params(&g_state)->main_constr_global_min_entropy_p100}};
	const int *depth[] = {
		tables(&g_state)->prune_min_entropy[PRUNE_CONSTR],
		tables(&g_state)->prune_min_entropy[PRUNE_D1],
		tables(&g_state)->lookahead_constr_global_min_entropy,
		tables(&g_state)->main_constr_global_min_entropy};

	prepare();
	for (int g = 0; g < 4; g++)
		for (int knot = 0; knot < SCHEDULE_KNOT_COUNT; knot++)
			assert(depth[g][positions[knot] * (DEPTH_STRIDE + 1)]
				== *grids[g][knot]);
}

/* le7 polynomials in (size - 7), the s8 multiplier and the scaled tables. */
static void check_size_polynomials(void)
{
	t_solver_params *p = params(&g_state);
	int base, scaled;

	solver_config_ensure(&g_state.config);
	p->weight_total_scale_le7 = 4000;
	p->weight_total_scale_lin_le7 = 300;
	p->weight_total_scale_quad_le7 = 50;
	near(get_weight_total_scale(p, 7), 4000);
	near(get_weight_total_scale(p, 6), 4000 - 300 + 50);
	near(get_weight_total_scale(p, 5), 4000 - 600 + 200);
	near(get_weight_total_scale(p, 8), p->weight_total_scale_s8);
	p->weight_total_scale_lin_le7 = 4000;
	near(get_weight_total_scale(p, 4), WEIGHT_TOTAL_SCALE_MIN);
	p->weight_total_scale_lin_le7 = -6000; /* 4000 + 18000 + 450 */
	near(get_weight_total_scale(p, 4), WEIGHT_TOTAL_SCALE_MAX);
	p->min_entropy_scale_le7 = 1.5;
	p->min_entropy_scale_lin_le7 = .25;
	p->min_entropy_scale_quad_le7 = .125;
	near(get_min_entropy_scale(p, 7), 1.5);
	near(get_min_entropy_scale(p, 5), 1.5 - .5 + .5);
	p->min_entropy_scale_lin_le7 = 1;
	near(get_min_entropy_scale(p, 4), MIN_ENTROPY_SCALE_FLOOR);
	p->min_entropy_scale_s8 = 2;
	near(get_min_entropy_scale(p, 8), 2);
	near(get_min_entropy_scale(p, 9), 1);
	/* Integer (entropy-unit) schedules scale, ratio schedules do not. */
	p->prune_min_entropy_d1_p00 = p->prune_min_entropy_d1_p1_64 = 1000;
	p->prune_min_entropy_d1_p25 = p->prune_min_entropy_d1_p50 = 1000;
	p->prune_min_entropy_d1_p100 = 1000;
	p->min_entropy_scale_s8 = 1;
	prepare();
	base = tables(&g_state)->prune_min_entropy[PRUNE_D1][5 * DEPTH_STRIDE + 7];
	double ratio = tables(&g_state)->constr_local_max_entropy[5 * DEPTH_STRIDE + 7];
	p->min_entropy_scale_s8 = 2.5;
	prepare();
	scaled = tables(&g_state)->prune_min_entropy[PRUNE_D1][5 * DEPTH_STRIDE + 7];
	assert(base == 1000 && scaled == 2500);
	near(tables(&g_state)->min_entropy_scale, 2.5);
	near(tables(&g_state)->constr_local_max_entropy[5 * DEPTH_STRIDE + 7], ratio);
	*p = *solver_params_default();
	prepare();
}

int main(void)
{
	check_model();
	check_spline_knots();
	check_boundaries();
	check_node_schedules();
	check_prune_configs();
	check_grid_schedule_knots();
	check_size_polynomials();
	puts("effective-depth checks passed");
	return (0);
}
