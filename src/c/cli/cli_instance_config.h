/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   cli_instance_config.h                              :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/12 10:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/12 10:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef CLI_INSTANCE_CONFIG_H
# define CLI_INSTANCE_CONFIG_H
# include "puzzle_structs.h"

/*
** Configures the CLI's solver instance before each puzzle is initialized.
** The CLI itself runs with the compiled configuration. A reference build
** compiled with SKY_CLI_CONFIG_OVERLAY links its own definition instead
** (skyscraper_tools.benchmarking.cli_overrides).
*/
void	cli_configure_instance(t_solver_state *puzzle);

#endif
