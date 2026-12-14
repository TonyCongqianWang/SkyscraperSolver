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
** Pruning methods: visibility propagation over scheduled lines and the
** lookahead (D1) over scheduled values, whose probe depths per nesting
** level come from g_probe_depths. Propagation runs first (see
** docs/pruning-schedule.md).
*/
typedef enum e_prune_method
{
	PRUNE_CONSTR,
	PRUNE_D1,
	PRUNE_METHOD_COUNT
}	t_prune_method;

#endif
