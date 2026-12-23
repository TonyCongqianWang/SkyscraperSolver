/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   constraint_checking.c                              :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 21:31:51 by towang            #+#    #+#             */
/*   Updated: 2025/01/30 20:47:14 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "constraint_checking.h"
#include "work_instrumentation.h"
#include "bit_ops.h"

/*
** One more cell, as its lowest (low nibble) and highest (high nibble)
** candidate. A cell that may top every earlier height may be seen; one
** whose lowest candidate tops every possible earlier height is surely seen
** and the tallest so far, counted unless it may be the tallest building.
*/
void	scan_cell(t_vis_scan *scan, int span, int size)
{
	int	lo;
	int	hi;

	lo = span & 0xf;
	hi = span >> 4;
	work_add(scan->work, WORK_CONSTRAINT_CHECK_CELL, 1);
	work_add(scan->work, WORK_CONSTRAINT_CHECK_UNSET_CELL, lo != hi);
	if (hi <= scan->mlb)
		return ;
	scan->lhs_ub++;
	if (lo > scan->mub)
	{
		scan->mlb = lo;
		scan->mub = hi;
		scan->fwd_lb += (hi != size);
		return ;
	}
	if (hi > scan->mub)
		scan->mub = hi;
	if (lo > scan->mlb)
		scan->mlb = lo;
}

/*
** Scans away from a clue until the tallest building is surely seen. The
** clue fails once more buildings are surely seen than it allows, or the
** ones that may be seen plus every height above the tallest so far fall
** short of it. After i cells the tallest so far is at least i.
*/
static int	scan_clue(t_work_state *work, const unsigned char *span, int size,
		int clue)
{
	t_vis_scan	scan;
	int			i;
	int			ok;

	work_add(work, WORK_CONSTRAINT_CHECK_CALL, 1);
	work_micro_begin(work, WORK_CONSTRAINT_CHECK_CALL);
	scan.work = work;
	scan.fwd_lb = 1;
	scan.lhs_ub = 0;
	scan.mlb = 0;
	scan.mub = 0;
	i = 0;
	ok = 1;
	while (ok && i < size && scan.mlb < size)
	{
		scan_cell(&scan, span[i++], size);
		if (i > scan.mlb)
			scan.mlb = i;
		ok = (scan.fwd_lb <= clue && scan.lhs_ub + size - scan.mlb >= clue);
	}
	work_micro_end(work, WORK_CONSTRAINT_CHECK_CALL);
	return (ok);
}

/*
** A cell's lowest and highest candidate (see bit_span), as if cell held
** only bit and every other cell had lost bit; cell < 0 reads the domains as
** they are. An empty domain reads as lowest size, highest 1.
*/
static int	cell_span(const t_solver_state *puzzle, int idx, int cell, int bit)
{
	int	bmp;
	int	span;

	bmp = puzzle->run.cur_node->domain.valid_val_bmps[idx];
	if (idx == cell)
		bmp = bit;
	else if (cell >= 0)
		bmp &= ~bit;
	span = bit_span(bmp);
	if (span == 0)
		span = 0x10 | puzzle->run.size;
	return (span);
}

int	check_line_clues(t_solver_state *puzzle, int line)
{
	return (check_line_clues_with(puzzle, line, -1, 0));
}

/*
** Both clue bounds of a line from one read of its cells, as if cell (a cell
** of the line, or -1) held only bit and its peers had lost it (see
** cell_span). A line without clues passes without reading its cells.
** Returns 0 when a clue can no longer be met.
*/
int	check_line_clues_with(t_solver_state *puzzle, int line, int cell, int bit)
{
	const t_constraint_pair	*pair;
	unsigned char			fwd[MAX_SIZE];
	unsigned char			bwd[MAX_SIZE];
	int						i;
	int						span;

	pair = &puzzle->run.constraint_pairs[line];
	if (pair->fwd_val == 0 && pair->bwd_val == 0)
		return (1);
	i = -1;
	while (++i < puzzle->run.size)
	{
		span = cell_span(puzzle, puzzle->tables.line_cells[line][i], cell, bit);
		fwd[i] = (unsigned char)span;
		bwd[puzzle->run.size - 1 - i] = (unsigned char)span;
	}
	if (pair->fwd_val
		&& !scan_clue(&puzzle->work, fwd, puzzle->run.size, pair->fwd_val))
		return (0);
	return (pair->bwd_val == 0
		|| scan_clue(&puzzle->work, bwd, puzzle->run.size, pair->bwd_val));
}
