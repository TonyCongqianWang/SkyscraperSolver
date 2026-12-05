/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   bit_ops.h                                          :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/05 12:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/05 12:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef BIT_OPS_H
# define BIT_OPS_H

/*
** Portable bit queries for domain and position masks (at most 16 bits).
** Index queries return -1 for an empty mask.
*/
int		lowest_bit_idx(int mask);
int		highest_bit_idx(int mask);
int		bit_count(int mask);

#endif
