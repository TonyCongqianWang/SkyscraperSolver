/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   cli_env.c                                          :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/10 18:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/10 18:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "cli_env.h"
#include "search_timeout_backend.h"
#include <stdlib.h>

void	cli_env_read(t_cli_env *env)
{
	env->timeout = getenv(SEARCH_TIMEOUT_ENV);
	env->node_limit = getenv("SOLVER_MAIN_NODE_LIMIT");
	env->search_status = getenv("SOLVER_SEARCH_STATUS");
	env->other_timeout = getenv(SEARCH_TIMEOUT_OTHER_ENV);
}
