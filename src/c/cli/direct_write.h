/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   direct_write.h                                     :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/25 23:30:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/25 23:30:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef DIRECT_WRITE_H
# define DIRECT_WRITE_H

/* Output of a single puzzle, a t_write_text without the standard library. */
/* After a failure nothing more is written, and direct_write_failed is 1. */
void	write_directly(const char *text, int length);
int		direct_write_failed(void);

#endif
