/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   prune_check_constr.h                               :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/06/18 16:17:00 by towang            #+#    #+#             */
/*   Updated: 2026/06/18 16:17:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */
#ifndef PRUNE_CHECK_CONSTR_H
# define PRUNE_CHECK_CONSTR_H

# include "puzzle_structs.h"
# include "strategy_config.h"

typedef struct s_dp_tables
{
	t_dp_bound	pref_max[MAX_SIZE + 1][MAX_SIZE + 1];
	t_dp_bound	pref_min[MAX_SIZE + 1][MAX_SIZE + 1];
	t_dp_bound	suff_max[MAX_SIZE + 1][MAX_SIZE + 1];
	t_dp_bound	suff_min[MAX_SIZE + 1][MAX_SIZE + 1];
}	t_dp_tables;

typedef struct s_prune_args
{
	t_solver_state		*solver;
	t_node_state		*state;
	t_dp_tables			*dp;
	int					*grid_indices;
	int					size;
	int					target_clue;
}	t_prune_args;

void	prune_check_constr(t_solver_state *puzzle, unsigned int lines,
			const t_constr_limits *limits);
void	init_dp_tables(t_dp_tables *dp, int size);
void	fill_pref_dp(t_dp_tables *dp, int *cell_domains, int size);
void	fill_suff_dp(t_dp_tables *dp, int *cell_domains, int size);
void	dp_merge_state(t_dp_bound *dst_max, t_dp_bound *dst_min,
			int src_max, int src_min);
int		collect_domains(t_node_state *state, int *grid_indices,
			int size, int *cell_domains);
int		prune_candidates(t_prune_args *args);
int		dp_count_range_mask(int lo, int hi, int size);
int		dp_highest_kept_max(t_prune_args *args, int i);
int		dp_record_supported(t_prune_args *args, int i, int v,
			int prefix_union);
int		dp_extend_prefix_union(t_prune_args *args, int i, int m,
			int prefix_union);
int		propagate_single_direction(t_prune_args *args);
int		process_constraint(t_solver_state *puzzle, int idx, int size,
			const t_constr_limits *limits);
void	copy_indices(t_solver_state *puzzle, int *grid, int *rev, int size);
int		check_ratios(t_solver_state *puzzle, int constr_idx, int size,
			const t_constr_limits *limits);
int		run_propagate(t_prune_args *args, int clue, int *indices);

#endif
