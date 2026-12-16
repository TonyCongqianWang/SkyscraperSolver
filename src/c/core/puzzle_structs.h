/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   puzzle_structs.h                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:53 by towang            #+#    #+#             */
/*   Updated: 2025/01/30 19:47:55 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef PUZZLE_STRUCTS_H
# define PUZZLE_STRUCTS_H
# include "strategy_config.h"
# include "types.h"
# include "search_stop.h"
# include "search_timeout.h"
# include "work_instrumentation.h"
# include "prune_method.h"
# include "solver_config.h"

# define MAX_N_CONSTR_PAIRS 18
# define MAX_CELL_COUNT 81
# define FIXED_WORDS 2
# if MAX_CELL_COUNT > 64 * FIXED_WORDS
#  error "FIXED_WORDS cannot hold MAX_CELL_COUNT bits"
# endif
# define MAX_SIZE 9
# define C_PAIRS_PER_CELL 2
# define SCHED_MARK_UNSET 536870912
# define MAX_PENDING_SINGLES 256

typedef struct s_solver_state		t_solver_state;

typedef struct s_node_transition
{
	int					cell_idx;
	char				cell_val;
	int					num_valids_col;
	int					num_valids_row;
	int					num_valids_cell;
	double				score;
}						t_node_transition;

# define MAX_TRANSITIONS 729

typedef struct s_order_items
{
	t_node_transition	entries[MAX_TRANSITIONS];
	int					count;
}						t_order_items;

typedef struct s_order_state
{
	int						refresh_entropy[ORDER_REFRESH_COUNT];
	int						order_dirty;
	t_selection_criterion	order_criterion;
	int						build_depth;
}							t_order_state;

typedef struct s_node_order
{
	t_order_items	items;
	t_order_state	state;
}					t_node_order;

# define MAX_STACK_DEPTH 128

typedef struct s_node_orders_stack
{
	t_node_order	orders[MAX_STACK_DEPTH];
	int				top_idx;
	int				built_top;
}		t_node_orders_stack;

typedef struct s_constrs_state
{
	t_u16		positions[MAX_N_CONSTR_PAIRS][MAX_SIZE];
}		t_constrs_state;

typedef struct s_domain_state
{
	int				num_unset;
	int				is_complete;
	int				is_invalid;
	int				remaining_entropy;
	t_u64			fixed[FIXED_WORDS];
	short			valid_val_bmps[MAX_CELL_COUNT];
	t_constrs_state	constrs;
}		t_domain_state;

typedef struct s_lookahead_ctx
{
	struct s_lookahead_ctx	*parent;
	t_lookahead_pass		probe_pass;
	int						positive_probe_depth;
	int						probe_nesting_depth;
	t_u64					probe_base_fixed[FIXED_WORDS];
	t_u16					explored_assignments[MAX_CELL_COUNT];
	unsigned int			values;
	int						curr_index;
}		t_lookahead_ctx;

typedef enum e_search_mode
{
	SEARCH_DFS,
	SEARCH_LOOKAHEAD
}	t_search_mode;

/* Both refresh modes rebuild missing or explicitly invalidated caches. */
typedef enum e_cache_refresh
{
	CACHE_REFRESH_STALE,
	CACHE_REFRESH_REQUIRED
}	t_cache_refresh;

typedef enum e_candidate_eligibility
{
	CANDIDATES_VALID,
	CANDIDATES_LOOKAHEAD
}	t_candidate_eligibility;

typedef struct s_branch_policy
{
	t_cache_refresh			cache_refresh;
	t_candidate_eligibility	eligibility;
}		t_branch_policy;

typedef struct s_search_limits
{
	int						max_depth;
	int						target_nunset;
	t_sol_count				max_solutions;
}		t_search_limits;

typedef struct s_search_policy
{
	t_search_mode			mode;
	t_branch_policy			branch;
	t_search_limits			limits;
	t_check_mode			check;
}		t_search_policy;

# define MAX_LOOKAHEAD_DEPTH 3
# define MAX_NEG_LOOKAHEAD_DEPTH 1

typedef struct s_tree_context
{
	int		depth;
	int		unbounded_depth;
	int		lookahead_depth;
	int		neg_lookahead_depth;
}		t_tree_context;

/*
** Scheduling clocks. Visibility propagation (DP): per line, the global and
** the line entropy when it last ran there, and whether that run pruned
** nothing (dp_idle, one bit per line). Lookahead: per value, the global
** entropy and the value's candidate count when it was last probed.
*/
typedef struct s_sched_marks
{
	int				dp_total[MAX_N_CONSTR_PAIRS];
	int				dp_line[MAX_N_CONSTR_PAIRS];
	unsigned int	dp_idle;
	int				val_total[MAX_SIZE];
	int				val_entropy[MAX_SIZE];
}	t_sched_marks;

typedef struct s_node_state
{
	int						size;
	t_node_order			*order_cache;
	t_lookahead_ctx			*lookahead_ctx;
	t_sched_marks			sched_marks;
	t_tree_context			tree;
	t_search_policy			search_policy;
	t_domain_state			domain;
	unsigned int			dirty_lines;
	t_solver_state			*solver;
}		t_node_state;

/* -1 is valid for an invalid root; unset means no contribution yet. */
# define VALID_DEPTH_UNSET -2

typedef struct s_sol_info
{
	int						min_valid_depth;
	int						exhausted;
	t_sol_count				solutions_registered;
}		t_sol_info;

typedef struct s_constraint_pair
{
	int				fwd_val;
	int				bwd_val;
	int				grid_indeces[MAX_SIZE];
}		t_constraint_pair;

typedef struct s_constraint_bounds
{
	t_constraint_pair	cur_c_pair;
}		t_constraint_bounds;

typedef struct s_selection_lut
{
	double					cell_values[10];
	double					constr_values[10];
	double					min_score;
}		t_selection_lut;

/*
** Largest number of position sets on one level: C(9, 4). The level lists and
** the 64-bit count tables (at most (N + 4)^2 / 4 bits) assume N <= 9.
*/
# if MAX_SIZE > 9
#  error "line_support needs wider count tables and level lists above 9"
# endif
# define LS_LEVEL_MAX 126

/*
** Workspace of the exact line support (line_support.h). It lives in the
** solver state, so each solver instance owns one. pos_of[h] and supp[h]
** are position sets of height h (bit p = position p of the line). work is
** the instance's work counters, set before each use.
*/
typedef struct s_line_support
{
	t_u64			fwd[1 << MAX_SIZE];
	t_u64			bwd[1 << MAX_SIZE];
	unsigned int	stamp[1 << MAX_SIZE];
	short			list[MAX_SIZE + 1][LS_LEVEL_MAX];
	int				count[MAX_SIZE + 1];
	int				pos_of[MAX_SIZE + 1];
	int				supp[MAX_SIZE + 1];
	unsigned int	gen;
	int				size;
	int				has_clue;
	int				impossible;
	int				stride;
	t_u64			valid;
	t_u64			target;
	t_work_state	*work;
}	t_line_support;

/*
** Per-puzzle state of one solve. reset_instance_state clears it before each
** puzzle; init_puzzle and the argument parser then fill it.
*/
typedef struct s_puzzle_run
{
	int						size;
	int						squared_size;
	char					given_grid[MAX_CELL_COUNT];
	int						max_entropy;
	int						constr_max_entropy;
	int						cell_entropy_cum[MAX_SIZE + 1];
	int						constr_entropy_cum[MAX_SIZE + 1];
	t_sol_count				max_solutions;
	t_sol_count				solutions_found;
	int						provisional_solution;
	t_node_count			nodes_visited;
	t_node_count			main_nodes_visited;
	int						prune_runs_count;
	t_node_count			lookahead_runs_count;
	t_node_count			lookahead_probes_count;
	t_node_count			lookahead_failed_probes_count;
	t_constraint_pair		constraint_pairs[MAX_N_CONSTR_PAIRS];
	int						grid_constr_map[MAX_CELL_COUNT][C_PAIRS_PER_CELL];
	t_node_state			sol_node_storage;
	t_node_state			*cur_node;
	t_node_state			*solutions;
	int						solutions_owned;
	t_constraint_bounds		constr_bounds;
	t_lookahead_ctx			lookahead_stack[MAX_LOOKAHEAD_DEPTH];
	t_node_state			node_stack[MAX_STACK_DEPTH];
	int						node_stack_top;
	int						search_failed;
	int						cell_distance_order[MAX_CELL_COUNT];
	t_selection_lut			selection_lut;
	short					pending_singles[MAX_PENDING_SINGLES];
	int						pending_count;
}		t_puzzle_run;

/*
** One solver instance (the native workspace), grouped by lifetime:
**   run           per puzzle; cleared by reset_instance_state.
**   order_stack   reusable order caches (about 4.5 MB); a reset keeps the
**                 storage and clears only the stack metadata.
**   line_support  workspace of the exact line support; cleared per puzzle.
**   config        parameters and prepared tables (solver_config.h); kept.
**   timeout       search budget and run state; cleared (no budget).
**   work          work counters and micro-timing (instrumented builds);
**                 cleared by the caller with work_reset before each solve.
**   work_model    runtime work model for work budgets; kept.
**   stop          pending stop request; kept, so a stop survives setup.
*/
typedef struct s_solver_state
{
	t_puzzle_run			run;
	t_node_orders_stack		order_stack;
	t_line_support			line_support;
	t_solver_config			config;
	t_search_timeout		timeout;
	t_work_state			work;
	t_work_model			work_model;
	t_search_stop			stop;
}		t_solver_state;

#endif
