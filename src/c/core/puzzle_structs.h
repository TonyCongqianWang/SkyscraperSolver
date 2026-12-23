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
	int	cell_idx;
	int	cell_val;
}		t_node_transition;

# define MAX_STACK_DEPTH 128

typedef struct s_constrs_state
{
	t_u16		positions[MAX_N_CONSTR_PAIRS][MAX_SIZE];
}		t_constrs_state;

/*
** cell_entropy, digit_entropy: per line, the entropy of its cells and that
** of its digits' positions; remaining_entropy counts every cell and every
** line digit of the grid once.
** exact_lines: lines whose position masks have not changed since line
** support last found nothing more to remove there, so it is not run again.
*/
typedef struct s_domain_state
{
	int				num_unset;
	int				is_complete;
	int				is_invalid;
	int				remaining_entropy;
	unsigned int	exact_lines;
	int				cell_entropy[MAX_N_CONSTR_PAIRS];
	int				digit_entropy[MAX_N_CONSTR_PAIRS];
	t_u64			fixed[FIXED_WORDS];
	short			valid_val_bmps[MAX_CELL_COUNT];
	t_constrs_state	constrs;
}		t_domain_state;

typedef struct s_search_limits
{
	int						max_depth;
	int						target_nunset;
	t_sol_count				max_solutions;
}		t_search_limits;

typedef struct s_search_policy
{
	t_search_limits			limits;
	t_check_mode			check;
}		t_search_policy;

typedef struct s_tree_context
{
	int		depth;
}		t_tree_context;

/*
** Scheduling clocks. Visibility propagation (DP): per line, the global and
** the line entropy when it last ran there. Value probing: per value, the global
** entropy and the value's candidate count when it was last probed.
*/
typedef struct s_sched_marks
{
	int				dp_global;
	int				dp_line[MAX_N_CONSTR_PAIRS];
	int				val_total[MAX_SIZE];
	int				val_entropy[MAX_SIZE];
}	t_sched_marks;

typedef struct s_node_state
{
	int						size;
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
}		t_constraint_pair;

/*
** Scores of a transition's parts by candidate count, in units of
** 1 / SCORE_UNIT: its cell and its value in a line; and the factor of the
** line's digit entropy.
*/
# define SCORE_UNIT 16384

typedef struct s_selection_lut
{
	int		cell_scores[MAX_SIZE + 1];
	int		line_scores[MAX_SIZE + 1];
	float	entropy_scale;
}		t_selection_lut;

/* The 64-bit count tables (at most (N + 3)^2 / 4 bits) assume N <= 9. */
# if MAX_SIZE > 9
#  error "line_support needs wider count tables above 9"
# endif

# define LINE_TABLE_MAX_SIZE 8
# define LINE_TABLE_POOL 60372
# define LINE_CLASS_WORDS 48
# define LINE_CLASS_SMALL 2

/*
** Permutations by clue pair (line_table.h). words is the length of a row, 0
** for a class without rows; placements and rows are offsets into the pool,
** which holds every class of a size 8 table.
*/
typedef struct s_line_class
{
	int	count;
	int	words;
	int	placements;
	int	rows;
	int	next;
	int	stride;
}	t_line_class;

typedef struct s_line_table
{
	int				size;
	t_u64			first_positions;
	t_line_class	classes[MAX_SIZE + 1][MAX_SIZE + 1];
	t_u64			pool[LINE_TABLE_POOL];
}	t_line_table;

# define INTERVAL_LANES 8
# define INTERVAL_BLOCK 4

/* Interval relaxation of a line (line_interval.h). */
typedef struct s_interval_row
{
	t_u32	pairs[INTERVAL_LANES + INTERVAL_BLOCK];
	t_u32	via_left[INTERVAL_LANES];
	t_u32	via_right[INTERVAL_LANES];
	t_u32	hidden[INTERVAL_LANES];
}	t_interval_row;

/*
** Workspace of the line support (line_support.h). It lives in the
** solver state, so each solver instance owns one. pos_of[h] and supp[h]
** are position sets of height h (bit p = position p of the line); queue
** lists the reached position sets, level k from first[k] on. steps shifts
** the packed counts for a height seen from neither side, the left or the
** right. Lines with more than exact_max candidates use the relaxation in
** interval instead. work is the instance's work counters, set before each use.
*/
typedef struct s_line_support
{
	t_u64			fwd[1 << MAX_SIZE];
	t_u64			bwd[1 << MAX_SIZE];
	short			queue[(1 << MAX_SIZE) + 1];
	int				first[MAX_SIZE + 2];
	int				pos_of[MAX_SIZE + 1];
	int				supp[MAX_SIZE + 1];
	t_u64			left_ok[MAX_SIZE];
	t_u64			right_ok[MAX_SIZE];
	int				steps[3];
	int				size;
	int				has_clue;
	int				impossible;
	int				exact_max;
	t_line_table	table;
	t_interval_row	interval[MAX_SIZE + 1][MAX_SIZE];
	t_work_state	*work;
}	t_line_support;

/*
** Per-puzzle state of one solve. reset_instance_state clears it before each
** puzzle; init_puzzle and the argument parser then fill it. The members from
** sol_node_storage on are written before they are read; the reset skips them
** except for the root node.
*/
typedef struct s_puzzle_run
{
	int						size;
	int						squared_size;
	char					given_grid[MAX_CELL_COUNT];
	t_sol_count				max_solutions;
	t_sol_count				solutions_found;
	t_node_count			nodes_visited;
	t_node_count			main_nodes_visited;
	int						prune_runs_count;
	t_node_count			probe_runs_count;
	t_node_count			probe_count;
	t_node_count			failed_probe_count;
	t_constraint_pair		constraint_pairs[MAX_N_CONSTR_PAIRS];
	unsigned int			clued_lines;
	t_node_state			*cur_node;
	t_node_state			*solutions;
	int						solutions_owned;
	int						node_stack_top;
	short					pending_singles[MAX_PENDING_SINGLES];
	int						pending_count;
	t_node_state			sol_node_storage;
	t_node_state			node_stack[MAX_STACK_DEPTH];
}		t_puzzle_run;

/*
** What only depends on the size and the parameters. cell_order lists the
** cells by distance from the grid's edge; clue_values holds the values a
** clue allows a cell by the cell's distance from it, whatever the rest of
** the line holds; the entropies are by candidate count (entropy_delta.c).
*/
typedef struct s_size_tables
{
	int				size;
	int				max_entropy;
	int				cell_entropy_cum[MAX_SIZE + 1];
	int				constr_entropy_cum[MAX_SIZE + 1];
	t_selection_lut	selection_lut;
	int				cell_lines[MAX_CELL_COUNT][C_PAIRS_PER_CELL];
	int				line_cells[MAX_N_CONSTR_PAIRS][MAX_SIZE];
	t_u16			clue_values[MAX_SIZE + 1][MAX_SIZE];
	int				cell_order[MAX_CELL_COUNT];
}		t_size_tables;

/*
** One solver instance (the native workspace), grouped by lifetime:
**   run           per puzzle; cleared by reset_instance_state.
**   tables        kept while the size and the parameters stay the same.
**   line_support  workspace of the line support; its tables are kept.
**   config        parameters and prepared tables (solver_config.h); kept.
**   timeout       search budget and run state; cleared (no budget) except
**                 for the clock anchor.
**   work          work counters and micro-timing (instrumented builds);
**                 cleared by the caller with work_reset before each solve.
**   work_model    runtime work model for work budgets; kept.
**   stop          pending stop request; kept, so a stop survives setup.
*/
typedef struct s_solver_state
{
	t_puzzle_run			run;
	t_size_tables			tables;
	t_line_support			line_support;
	t_solver_config			config;
	t_search_timeout		timeout;
	t_work_state			work;
	t_work_model			work_model;
	t_search_stop			stop;
}		t_solver_state;

#endif
