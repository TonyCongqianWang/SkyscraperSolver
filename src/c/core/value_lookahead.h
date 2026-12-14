/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   value_lookahead.h                                  :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/14 18:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/14 18:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef VALUE_LOOKAHEAD_H
# define VALUE_LOOKAHEAD_H
# include "puzzle_structs.h"

int				value_entropy(const t_node_state *node, int v);
void			mark_values(t_node_state *node, unsigned int values);
unsigned int	due_values(const t_node_state *node, double period);

#endif
