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
# include <stddef.h>
# include "types.h"
# include "search_stop.h"
# include "search_timeout.h"
# include "work_instrumentation.h"
# include "solver_config.h"

# define MAX_SIZE 9
# define MAX_CELL_COUNT 81
/* A vector may be read from the start of each row (rule_checking.c). */
# define GIVEN_PADDING 7
# define MAX_LINE_COUNT 18
/* The three views of the candidates; also the indexes of t_candidate.at. */
# define COLUMN 0
# define ROW 1
# define DIGIT 2
# define VIEW_COUNT 3
/* A child places at least one cell, so a path has at most this many nodes. */
# define MAX_NODE_COUNT 82

/*
** Lines are the columns 0 .. size - 1 from left to right, then the rows from
** top to bottom; places count from the top or the left. A digit is a value
** minus 1, so that sets of digits and of places are masks from bit 0 on.
*/

/*
** A candidate is a digit that a cell may still get, at[COLUMN], at[ROW] and
** at[DIGIT]. Seen by columns, a layer holds the candidates of one column as a
** square of bits, a row per digit and a column per row of the grid. Seen by
** rows it is the same for a row of the grid, and seen by digits a layer is a
** map of the grid. So one spot in all layers of a view is, in this order, a
** digit's places in a row, its places in a column, or the digits of a cell.
**
** A square of size 9 does not fit a word. The word of a view holds its first 8
** by 8 spots. The rest, its border, takes 17 bits: the last row, from bit 0 on,
** and the rest of the last column, from bit BORDER_SIDE on. The borders of all
** views share a fourth word, each from bit BORDER_BITS * view on.
*/
# define PART_COUNT 2
# define BORDER 3
# define WORD_COUNT 4
# define BORDER_BITS 17
# define BORDER_SIDE 9

/* Spots of one view: in its word, and in its border, from bit 0 on. */
typedef struct s_spots
{
	t_u64	square;
	t_u64	border;
}		t_spots;

/*
** One node of the search. unplaced holds the spots whose candidate has not been
** placed. Placing a candidate removes the ones it rules out from its own three
** layers only. In other layers its spots may keep candidates. They are outdated:
** readers mask them, as the spot is no longer unplaced, or only use the result
** at unplaced spots. A solved grid has none left in the view of the digits.
** dirty_lines gained a placed cell since they were last checked. open_clues are
** not yet sure to be met: from bit 0 on the first clue of each line, from bit
** CLUE_SHIFT on the last. The root starts with the mask from active_clues.
** open_cells counts the cells of each line that were not placed;
** unfilled_lines have such cells.
**
** layers[i] holds layer i of all views, so that one vector covers it (t_words).
*/
# define CLUE_SHIFT 32

typedef t_u64	t_layer[WORD_COUNT] __attribute__((aligned(32)));

typedef struct s_node_state
{
	t_u64	dirty_lines;
	t_u64	open_clues;
	t_u64	unfilled_lines;
	t_layer	unplaced;
	t_layer	layers[MAX_SIZE];
	t_u8	open_cells[MAX_LINE_COUNT];
}		t_node_state;

/*
** One byte for each cell of the grid: 8 by 8 cells row by row, 16 bytes for the
** last row of size 9 and 16 for its last column. Both have nine cells, as the
** corner is in both.
*/
# define GRID_BYTES 96
# define LAST_ROW_BYTES 64
# define LAST_COLUMN_BYTES 80

typedef t_u8	t_grid_bytes[GRID_BYTES] __attribute__((aligned(32)));
typedef int8_t	t_grid_steps[GRID_BYTES] __attribute__((aligned(32)));
/* One byte for each column or row, read as one vector. */
typedef t_u8	t_line_bytes[16] __attribute__((aligned(16)));

/* Also the choice of a node. */
typedef struct s_candidate
{
	t_u8	at[VIEW_COUNT];
}		t_candidate;

/* The values of a solved grid, row by row. */
typedef struct s_solution
{
	t_u8	values[MAX_CELL_COUNT];
}		t_solution;

/* Like realloc: returns NULL and keeps the block if there is no memory. */
typedef void	*(*t_resize)(void *block, size_t bytes);

/* Candidates by row, as the layers of the rows have them. */
typedef struct s_candidate_rows
{
	t_spots	spots[MAX_SIZE];
}		t_candidate_rows;

/*
** The lookahead of a restart (lookahead.h): the cell it is at, the digits that
** are still to be probed there and the candidates that the others have left.
*/
typedef struct s_probe
{
	int					cell;
	int					digits;
	t_candidate_rows	left;
}		t_probe;

/*
** How likely it is that a cell of an empty line has a digit, given both clues of
** the line (prior_tables.c): as 4 * log2, and as a number. For the pair of clues
** a and b, 0 for none, at [a * (MAX_SIZE + 1) + b][kind][digit][place].
*/
# define PRIOR_KINDS 2
# define PRIOR_LOG 0
# define PRIOR_LINEAR 1
# define CLUE_PAIRS 100

typedef struct s_line_priors
{
	t_line_bytes	at[PRIOR_KINDS][MAX_SIZE];
}		t_line_priors;

/*
** Per-puzzle state of one solve. reset_instance_state clears the members up
** to single_solution, which is written before it is read like those after
** it. clues[line] holds the clue at the line's first place, then the one at
** its last. failures[line] are the weighted failures of a line, and
** failure_scores those of the columns and of the rows as parts of the scores;
** priors[digit][kind] is the other part that does not depend on the node
** (node_selection.h). clue_checks counts visibility walks and
** cells_checked the cells in them after trimming hidden cells.
** solutions has room for storage_capacity solutions. If that is less than
** max_solutions, resize makes more room (solution_growth.h).
** solution_rows are the candidates of all solutions found, without a limit only.
*/
typedef struct s_puzzle_run
{
	int					size;
	int					squared_size;
	char				given_grid[MAX_CELL_COUNT + GIVEN_PADDING];
	t_u8				clues[MAX_LINE_COUNT][2];
	int					failures[MAX_LINE_COUNT];
	t_line_bytes		failure_scores[2];
	t_sol_count			max_solutions;
	t_sol_count			solutions_found;
	t_node_count		nodes_visited;
	t_node_count		clue_checks;
	t_node_count		cells_checked;
	t_node_count		attempt_start;
	t_node_count		attempt_nodes;
	int					restarts;
	int					returned_to;
	int					kept_length;
	int					kept_used;
	int					is_new_child;
	int					is_probing;
	t_solution			*solutions;
	int					solutions_owned;
	int					is_out_of_memory;
	t_sol_count			storage_capacity;
	t_resize			resize;
	t_candidate_rows	solution_rows;
	t_node_state		*cur_node;
	t_solution			single_solution;
	t_grid_bytes		priors[MAX_SIZE][PRIOR_KINDS];
	t_candidate			choices[MAX_NODE_COUNT];
	t_node_state		nodes[MAX_NODE_COUNT];
	t_candidate			kept_choices[MAX_NODE_COUNT];
	t_node_state		kept_nodes[MAX_NODE_COUNT];
	t_probe				probe;
}		t_puzzle_run;

/*
** What only depends on the size and the parameters. A spot has its bit in the
** square (part 0) or in the border (part 1): spots[part][y][x] is this bit, or 0
** in the other part. all_spots are those of all views. Placing a candidate with
** the spot (y, x) in a view keeps kept_layers[view][y][x] of its layer there and
** kept_spots[view][y][x] of the spots that are not placed. active_clues and
** clue_digits hold the clues still to check and the digits still possible on an
** empty line for each pair of clues, given_digits what a given leaves of a cell.
** digit_columns spreads a mask of digits 1 to 8 into the first column of a
** layer. failure_weight is that of node_selection.h.
*/
typedef struct s_size_tables
{
	int				size;
	int				failure_weight;
	int				wait_clue;
	int				restart_nodes;
	int				restart_levels;
	t_u64			active_clues[MAX_SIZE + 1][MAX_SIZE + 1];
	t_u16			clue_digits[MAX_SIZE + 1][MAX_SIZE + 1][MAX_SIZE];
	t_u16			given_digits[MAX_SIZE + 1];
	t_u64			spots[PART_COUNT][MAX_SIZE][MAX_SIZE];
	t_u64			digit_columns[256];
	t_u64			all_spots[WORD_COUNT];
	t_layer			kept_layers[VIEW_COUNT][MAX_SIZE][MAX_SIZE];
	t_layer			kept_spots[VIEW_COUNT][MAX_SIZE][MAX_SIZE];
	t_line_priors	priors[CLUE_PAIRS];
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
