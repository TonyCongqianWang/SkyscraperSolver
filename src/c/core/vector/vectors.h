/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   vectors.h                                          :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef VECTORS_H
# define VECTORS_H
# include "vector_level.h"
# if SKY_VECTORS == VECTORS_NONE
#  include "scalar_layers.h"
#  include "scalar_removal.h"
#  include "scalar_grid.h"
# else
#  include "vector_layers.h"
#  include "vector_removal.h"
#  include "vector_grid.h"
# endif

/*
** The only header of this directory for the rest of the solver. Each function
** has a scalar version and one with vectors, which do exactly the same. Only
** this directory knows of vectors.
**
**   keep_spots: words &= kept, for the words of a layer;
**   keep_common: words &= a & b & c, the same;
**   find_singles: to singles the spots with one candidate that are not placed
**     yet. Returns 0 if a spot that is not placed has no candidate, and then
**     singles means nothing;
**   find_filled: a bit for each of the first nine bytes that is not 0. Reads
**     16 bytes;
**   remove_across: removes the candidates that a check ruled out from the views
**     across the line. Bit x of byte y of lost[0] is a spot of the line's layer:
**     layer x of the other view of lines has it, and layer y of the view of the
**     digits. lost[1] are the digits that the last place of size 9 loses, which
**     are in the border. For lines other than the last of size 9;
**   join_digits: the values of a grid from 1 on, a byte each: 8 by 8 cells row
**     by row, from LAST_ROW_BYTES on the last row of size 9 and from
**     LAST_COLUMN_BYTES on its last column. cells[k] are those whose digit,
**     counted from 0, has bit k. Writes GRID_BYTES bytes.
*/

#endif
