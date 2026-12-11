/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_timeout_cli.h                               :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/11 12:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/11 12:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef SEARCH_TIMEOUT_CLI_H
# define SEARCH_TIMEOUT_CLI_H
# include "cli_env.h"
# ifdef WORK_TIMEOUT
#  define SEARCH_TIMEOUT_ENV "SOLVER_WORK_TIMEOUT"
#  define SEARCH_TIMEOUT_OTHER_ENV "SOLVER_CPU_TIMEOUT"
#  define SEARCH_TIMEOUT_CLI_WORK 1
# else
#  define SEARCH_TIMEOUT_ENV "SOLVER_CPU_TIMEOUT"
#  define SEARCH_TIMEOUT_OTHER_ENV "SOLVER_WORK_TIMEOUT"
#  define SEARCH_TIMEOUT_CLI_WORK 0
# endif

/*
** CLI search budget from the environment (cli_env.h) and the SEARCH_STATUS
** line. The library's budget interface is search_timeout.h.
*/
int		search_timeout_configure_cli(const t_cli_env *env);
void	search_timeout_report(void);

#endif
