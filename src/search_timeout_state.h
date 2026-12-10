/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_timeout_state.h                             :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/10 18:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/10 18:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef SEARCH_TIMEOUT_STATE_H
# define SEARCH_TIMEOUT_STATE_H
# include "search_timeout.h"

/*
** Shared by search_timeout.c and search_timeout_status.c only. cancelled
** records an external stop and tripped a budget expiry, so callers can
** tell the two apart.
*/
typedef struct s_search_timeout_state
{
	t_search_budget	budget;
	double			cpu_deadline;
	t_node_count	last;
	int				active;
	int				tripped;
	int				cancelled;
	int				error;
}	t_search_timeout_state;

extern t_search_timeout_state	g_search_timeout;

#endif
