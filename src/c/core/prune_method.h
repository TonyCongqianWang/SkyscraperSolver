/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   prune_method.h                                     :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/12 10:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/12 10:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef PRUNE_METHOD_H
# define PRUNE_METHOD_H

/*
** Pruning methods: visibility propagation over scheduled lines, the
** double-sided lookahead that records branching scores (D1) and a deeper
** pruning-only lookahead (D3). Precedence follows the enum order. The
** two counts follow the methods: all of them, and the lookahead methods
** from D1 on.
*/
typedef enum e_prune_method
{
	PRUNE_CONSTR,
	PRUNE_D1,
	PRUNE_D3,
	PRUNE_METHOD_COUNT,
	LOOKAHEAD_METHOD_COUNT = PRUNE_METHOD_COUNT - PRUNE_D1
}	t_prune_method;

#endif
