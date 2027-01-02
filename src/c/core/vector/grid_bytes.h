/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   grid_bytes.h                                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2027/01/01 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2027/01/01 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef GRID_BYTES_H
# define GRID_BYTES_H
# include "vector_level.h"
# if SKY_VECTORS == VECTORS_AVX2
#  include "grid_spread_avx2.h"
# else
#  include "grid_spread.h"
# endif

/*
** One byte for each cell of the grid, in GRID_PARTS vectors that are laid out
** like the grid of join_digits (vectors.h). Rows have one byte each, from byte 0
** on. The functions, with the same results for both widths:
**
**   spread_rows: to each cell the byte of its row;
**   spread_marks: 255 for the cells whose bit is set, 0 for the others; those
**     of the last row and column are given as bytes.
*/

#endif
