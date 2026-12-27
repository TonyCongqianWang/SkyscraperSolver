/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   argument_parsing.h                                 :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:39 by towang            #+#    #+#             */
/*   Updated: 2025/01/28 20:22:14 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef ARGUMENT_PARSING_H
# define ARGUMENT_PARSING_H
# include "puzzle_structs.h"

# define MAX_CLI_ARGS 5
# define USAGE_ERROR "Wrong arguments. Usage:\n\
  skyscraper_solver [-s <max_solutions>] \"<clues>\" [\"<givens>\"]\n\
  skyscraper_solver [-s <max_solutions>] --stdin"
# define MAX_SOLUTIONS_ERROR "The number of solutions (-s) must be a \
nonnegative 64-bit integer."

int	init_puzzle_from_argv(t_solver_state *puzzle, int argc, char **argv);

#endif
