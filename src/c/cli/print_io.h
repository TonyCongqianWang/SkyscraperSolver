/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   print_io.h                                         :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:39 by towang            #+#    #+#             */
/*   Updated: 2026/06/26 13:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef PRINT_IO_H
# define PRINT_IO_H
# include "puzzle_structs.h"

# define WRITE_ERROR "The output could not be written."

/*
** Where results go: write_directly (direct_write.h) for a single puzzle and
** write_buffered (buffered_write.h) in the stdin mode. Errors are always
** written directly. In the stdin mode they name the puzzle: Error (2): ...
*/
typedef void	(*t_write_text)(const char *text, int length);

void				put_char(t_write_text write_text, const char ch);
void				print_message(t_write_text write_text, const char *str);
void				print_value(t_write_text write_text, const char *descr,
						unsigned long long value);
void				print_error(const char *str);
unsigned long long	*error_instance(void);
void				put_number(t_write_text write_text, unsigned long long nbr);
void				print_solver_result(t_write_text write_text,
						t_solver_state *puzzle);

#endif
