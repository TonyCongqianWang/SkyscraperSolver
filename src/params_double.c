/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   params_double.c                                    :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/07/22 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/07/22 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "params_double.h"

double	g_sel_period_coef_sqrt = 3962.05430924989;
double	g_sel_period_coef_inv = 25035.9006264761;
double	g_sched_local_weight = 1.0;
double	g_period_matrix_constr_constr = 3.24;
double	g_period_matrix_constr_d1 = 0.25;
double	g_period_matrix_constr_d3 = 0.25;
double	g_period_matrix_d1_constr = 0.25;
double	g_period_matrix_d1_d1 = 3.96;
double	g_period_matrix_d1_d3 = 0.25;
double	g_period_matrix_d3_constr = 0.25;
double	g_period_matrix_d3_d1 = 0.25;
double	g_period_matrix_d3_d3 = 6.0;
double	g_lookahead_continue_slope_p00 = 0.351410574740393;
double	g_lookahead_continue_slope_p1_64 = 0.053890759;
double	g_lookahead_continue_slope_p25 = 0.935173383645965;
double	g_lookahead_continue_slope_p50 = 0.938382431450987;
double	g_lookahead_continue_slope_p100 = 0.63197026;
double	g_period_coef_scale_p00 = 123.809495718393;
double	g_period_coef_scale_p1_64 = 181.104803891035;
double	g_period_coef_scale_p25 = 612.785246882445;
double	g_period_coef_scale_p50 = 465.899250300047;
double	g_period_coef_scale_p100 = 665.798858931583;
double	g_period_coef_unset_p00 = 15.4394421306242;
double	g_period_coef_unset_p1_64 = 10.5982788214264;
double	g_period_coef_unset_p25 = 15.1794873087507;
double	g_period_coef_unset_p50 = 12.4028002235842;
double	g_period_coef_unset_p100 = 15.9060844061359;
double	g_constr_local_min_entropy_p00 = 0.169076152466727;
double	g_constr_local_min_entropy_p1_64 = 0.036911387;
double	g_constr_local_min_entropy_p25 = 0.125844530626808;
double	g_constr_local_min_entropy_p50 = 0.148775955735423;
double	g_constr_local_min_entropy_p100 = 0.10489632;
double	g_constr_local_max_entropy_p00 = 0.847646288362119;
double	g_constr_local_max_entropy_p1_64 = 0.86881239;
double	g_constr_local_max_entropy_p25 = 0.994347306214005;
double	g_constr_local_max_entropy_p50 = 0.994053059974333;
double	g_constr_local_max_entropy_p100 = 0.90944065;
double	g_lookahead_constr_local_min_entropy_p00 = 0.033294882;
double	g_lookahead_constr_local_min_entropy_p1_64 = 0.023046685;
double	g_lookahead_constr_local_min_entropy_p25 = 0.18326966;
double	g_lookahead_constr_local_min_entropy_p50 = 0.18193978;
double	g_lookahead_constr_local_min_entropy_p100 = 0.016965013;
double	g_lookahead_constr_local_max_entropy_p00 = 0.89951877;
double	g_lookahead_constr_local_max_entropy_p1_64 = 0.75728747;
double	g_lookahead_constr_local_max_entropy_p25 = 0.97520791;
double	g_lookahead_constr_local_max_entropy_p50 = 0.97562351;
double	g_lookahead_constr_local_max_entropy_p100 = 0.77189071;
double	g_main_continue_slope_p00 = 0.351410574740393;
double	g_main_continue_slope_p1_64 = 0.053890759;
double	g_main_continue_slope_p25 = 0.935173383645965;
double	g_main_continue_slope_p50 = 0.938382431450987;
double	g_main_continue_slope_p100 = 0.63197026;
double	g_main_constr_local_min_entropy_p00 = 0.033294882;
double	g_main_constr_local_min_entropy_p1_64 = 0.023046685;
double	g_main_constr_local_min_entropy_p25 = 0.18326966;
double	g_main_constr_local_min_entropy_p50 = 0.18193978;
double	g_main_constr_local_min_entropy_p100 = 0.016965013;
double	g_main_constr_local_max_entropy_p00 = 0.89951877;
double	g_main_constr_local_max_entropy_p1_64 = 0.75728747;
double	g_main_constr_local_max_entropy_p25 = 0.97520791;
double	g_main_constr_local_max_entropy_p50 = 0.97562351;
double	g_main_constr_local_max_entropy_p100 = 0.77189071;
