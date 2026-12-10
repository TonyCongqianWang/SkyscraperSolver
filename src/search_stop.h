/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_stop.h                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/27 18:21:38 by towang            #+#    #+#             */
/*   Updated: 2026/11/28 13:37:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef SEARCH_STOP_H
# define SEARCH_STOP_H
# include <stdatomic.h>

typedef struct s_search_stop
{
	atomic_int	requested;
}	t_search_stop;

/* Initialize before making the solver available to other threads. */
void	search_stop_init(t_search_stop *stop);
void	search_request_stop(t_search_stop *stop);
void	search_clear_stop(t_search_stop *stop);
int		search_stop_requested(const t_search_stop *stop);

#endif
