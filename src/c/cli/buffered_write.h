/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   buffered_write.h                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/25 23:30:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/25 23:30:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef BUFFERED_WRITE_H
# define BUFFERED_WRITE_H

/*
** Output of the stdin mode, a t_write_text like write_directly. It
** collects the text, as a system call per character would take several times
** longer than the search. flush_buffered sends what is left.
*/
void	write_buffered(const char *text, int length);
void	flush_buffered(void);

#endif
