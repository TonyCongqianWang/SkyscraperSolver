/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   node_selection_drop_direct.c                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/16 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/16 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "node_selection_drop.h"
#include "bit_ops.h"

/* Drop of one place of value v in line. */
static int	place_drop(t_node_state *node, int line, int v)
{
	const int	*lc;
	int			c;

	lc = node->solver->run.constr_entropy_cum;
	c = bit_count(node->domain.constrs.positions[line][v - 1]);
	if (c < 1)
		return (0);
	return (lc[c] - lc[c - 1]);
}

/* A peer at q of line loses v: its candidate and its perpendicular place. */
static int	peer_drop(t_node_state *node, int line, int q, int v)
{
	const int	*cc;
	int			p;
	int			perp;

	cc = node->solver->run.cell_entropy_cum;
	p = q * node->size + line;
	perp = node->size + q;
	if (line >= node->size)
	{
		p = (line - node->size) * node->size + q;
		perp = q;
	}
	return (cc[bit_count(node->domain.valid_val_bmps[p])]
		- cc[bit_count(node->domain.valid_val_bmps[p]) - 1]
		+ place_drop(node, perp, v));
}

/* v collapses in line (to pos) and leaves every other cell holding it. */
static int	line_peers_drop(t_node_state *node, int line, int pos, int v)
{
	int	mask;
	int	q;
	int	drop;

	mask = node->domain.constrs.positions[line][v - 1];
	drop = node->solver->run.constr_entropy_cum[bit_count(mask)]
		- node->solver->run.constr_entropy_cum[1];
	q = -1;
	while (++q < node->size)
		if (q != pos && (mask & (1 << q)))
			drop += peer_drop(node, line, q, v);
	return (drop);
}

int	direct_pos_drop(t_node_state *node, int cell, int v)
{
	int	bmp;
	int	col;
	int	row;
	int	u;
	int	drop;

	bmp = node->domain.valid_val_bmps[cell];
	col = cell % node->size;
	row = node->size + cell / node->size;
	drop = node->solver->run.cell_entropy_cum[bit_count(bmp)]
		- node->solver->run.cell_entropy_cum[1];
	u = 0;
	while (++u <= node->size)
		if (u != v && (bmp & (1 << (u - 1))))
			drop += place_drop(node, col, u) + place_drop(node, row, u);
	return (drop + line_peers_drop(node, col, row - node->size, v)
		+ line_peers_drop(node, row, col, v));
}

int	direct_neg_drop(t_node_state *node, int cell, int v)
{
	const int	*cc;
	int			n;

	cc = node->solver->run.cell_entropy_cum;
	n = bit_count(node->domain.valid_val_bmps[cell]);
	return (cc[n] - cc[n - 1] + place_drop(node, cell % node->size, v)
		+ place_drop(node, node->size + cell / node->size, v));
}
