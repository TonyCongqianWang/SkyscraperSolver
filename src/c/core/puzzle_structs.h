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
# include "types.h"
# include "search_stop.h"
# include "search_timeout.h"
# include "work_instrumentation.h"
# include "solver_config.h"

# define MAX_SIZE 9
# define MAX_CELL_COUNT 81
# define MAX_LINE_COUNT 18
# define FIXED_WORDS 2
# define DIGIT_SET_COUNT 512
# define MAX_SINGLES 256
/* A child places at least one cell, so a path has at most this many nodes. */
# define MAX_NODE_COUNT 82

/*
** Lines are the columns 0 .. size - 1 from left to right, then the rows from
** top to bottom; places count from the top or the left. A digit is a value
** minus 1, so that sets of digits and of places are masks from bit 0 on.
*/

/*
** One node of the search. cells holds the candidate digits of each cell and
** places the same candidates by line and digit. fixed marks the cells that
** were placed. dirty_lines gained a placed cell since line support last ran
** on them; open_lines have clues that are not yet sure to be met.
*/
typedef struct s_node_state
{
	t_u16	cells[MAX_CELL_COUNT];
	t_u16	places[MAX_LINE_COUNT][MAX_SIZE];
	t_u64	fixed[FIXED_WORDS];
	t_u32	dirty_lines;
	t_u32	open_lines;
	int		num_unset;
}		t_node_state;

/* A cell and one of its digits: a single to place or the choice of a node. */
typedef struct s_choice
{
	t_u8	cell;
	t_u8	digit;
}		t_choice;

/* The values of a solved grid, row by row. */
typedef struct s_solution
{
	t_u8	values[MAX_CELL_COUNT];
}		t_solution;

/*
** Per-puzzle state of one solve. reset_instance_state clears the members up
** to single_solution, which is written before it is read like those after
** it. clues[line] holds the clue at the line's first place, then the one at
** its last; failures[line] how often the line could not be completed, up to
** tables.failure_limit.
*/
typedef struct s_puzzle_run
{
	int				size;
	int				squared_size;
	char			given_grid[MAX_CELL_COUNT];
	t_u8			clues[MAX_LINE_COUNT][2];
	t_u8			failures[MAX_LINE_COUNT];
	t_sol_count		max_solutions;
	t_sol_count		solutions_found;
	t_node_count	nodes_visited;
	t_solution		*solutions;
	int				solutions_owned;
	int				is_invalid;
	int				single_count;
	t_node_state	*cur_node;
	t_solution		single_solution;
	t_choice		singles[MAX_SINGLES];
	t_choice		choices[MAX_NODE_COUNT];
	t_node_state	nodes[MAX_NODE_COUNT];
}		t_puzzle_run;

/* A cell's column and row, and its place in each of them. */
typedef struct s_cell
{
	t_u8	lines[2];
	t_u8	places[2];
	t_u32	line_bits;
}		t_cell;

/* 16 cells of a row are rated at a time (node_selection.h). */
# define RATED_CELLS 16
/* Above every sum of two squares; a byte. */
# define NO_CANDIDATE 255

/*
** What only depends on the size and the parameters. clue_digits holds what
** line support leaves of an empty line by its clues, digit_states a set of
** digits as line support states (line_support.h). The others are for
** the selection, by a digit's places in a line: how many there are, their
** square, and NO_CANDIDATE for every place that is not a candidate to branch
** on.
*/
typedef struct s_size_tables
{
	int		size;
	int		candidate_weight;
	int		failure_weight;
	int		failure_limit;
	t_cell	cells[MAX_CELL_COUNT];
	t_u8	line_cells[MAX_LINE_COUNT][MAX_SIZE];
	t_u16	clue_digits[MAX_SIZE + 1][MAX_SIZE + 1][MAX_SIZE];
	t_u64	digit_states[DIGIT_SET_COUNT];
	t_u8	place_counts[DIGIT_SET_COUNT];
	t_u8	place_squares[DIGIT_SET_COUNT];
	t_u8	place_gaps[DIGIT_SET_COUNT][RATED_CELLS];
}		t_size_tables;

/*
** One solver instance (the native workspace), grouped by lifetime:
**   run         per puzzle; cleared by reset_instance_state.
**   tables      kept while the size and the parameters stay the same.
**   config      parameters (solver_config.h); kept.
**   timeout     search budget and run state; cleared (no budget).
**   work        work counters and micro-timing (instrumented builds);
**               cleared by the caller with work_reset before each solve.
**   work_model  runtime work model for work budgets; kept.
**   stop        pending stop request; kept, so a stop survives setup.
*/
typedef struct s_solver_state
{
	t_puzzle_run		run;
	t_size_tables		tables;
	t_solver_config		config;
	t_search_timeout	timeout;
	t_work_state		work;
	t_work_model		work_model;
	t_search_stop		stop;
}		t_solver_state;

#endif
