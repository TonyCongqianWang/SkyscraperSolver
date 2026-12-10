/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_timeout.h                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/27 18:21:38 by towang            #+#    #+#             */
/*   Updated: 2026/12/10 18:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef SEARCH_TIMEOUT_H
# define SEARCH_TIMEOUT_H
# include "types.h"
# include "search_stop.h"
# include "cli_env.h"

/*
** Per-solve search budgets. Zero disables a budget. Several may be active
** together; the first to expire stops the search at the existing main-node
** checkpoint. cpu_seconds uses the budget CPU clock and work_seconds the
** calibrated work model, so work_seconds needs a model (search_timeout_work.h).
*/
typedef struct s_search_budget
{
	t_node_count	main_nodes;
	double			cpu_seconds;
	double			work_seconds;
}	t_search_budget;

int		search_timeout_configure_cli(const t_cli_env *env);
void	search_timeout_set_budget(const t_search_budget *budget);
void	search_timeout_init(void);
int		search_timeout_check(t_node_count main_nodes,
			const t_search_stop *stop);
int		search_timeout_stopped(void);
int		search_timeout_cancelled(void);
int		search_timeout_expired(void);
int		search_timeout_tripped(void);
int		search_timeout_failed(void);
void	search_timeout_report(void);
double	search_timeout_cpu_seconds(void);
int		search_timeout_cpu_nanoseconds(unsigned long long *ns);

#endif
