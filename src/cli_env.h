/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   cli_env.h                                          :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/10 18:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/10 18:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef CLI_ENV_H
# define CLI_ENV_H

/*
** Raw CLI environment strings. NULL means unset. Only the CLI front end
** reads the environment, and only through cli_env_read() in cli_env.c.
*/
typedef struct s_cli_env
{
	const char	*timeout;
	const char	*other_timeout;
	const char	*node_limit;
	const char	*search_status;
}	t_cli_env;

void	cli_env_read(t_cli_env *env);

#endif
