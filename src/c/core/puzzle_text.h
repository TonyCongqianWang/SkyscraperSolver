/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   puzzle_text.h                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/11 12:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/11 12:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef PUZZLE_TEXT_H
# define PUZZLE_TEXT_H
# include "puzzle_structs.h"

/*
** Plain-text puzzle format shared by the CLI and the WASM adapter: single
** digits separated by single spaces, without leading or trailing spaces.
** Clues are 4 * size values (top, bottom, left, right), each at most size;
** puzzle_text_clues returns the size (1 to MAX_SIZE), or 0 if malformed.
** A grid is size * size values in row-major order, each at most size (0 is
** an empty cell); puzzle_text_grid returns 1 if well formed, else 0.
** Neither allocates; outputs are partially written on failure.
*/
int	puzzle_text_clues(const char *str, char clues[4 * MAX_SIZE]);
int	puzzle_text_grid(const char *str, int size, char *grid);

#endif
