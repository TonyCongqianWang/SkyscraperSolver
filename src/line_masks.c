/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   line_masks.c                                     :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/03 12:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/03 12:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "line_masks.h"

int	line_cell_idx(int line, int pos, int size)
{
	if (line < size)
		return (pos * size + line);
	return ((line - size) * size + pos);
}
