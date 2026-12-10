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
double	g_constr_local_min_entropy_p00 = 0.160022556709541;
double	g_constr_local_min_entropy_p1_64 = 0.047662532;
double	g_constr_local_min_entropy_p25 = 0.0873667486587665;
double	g_constr_local_min_entropy_p50 = 0.135195562099644;
double	g_constr_local_min_entropy_p100 = 0.1501643;
double	g_constr_local_max_entropy_p00 = 0.802378309576188;
double	g_constr_local_max_entropy_p1_64 = 0.91408036;
double	g_constr_local_max_entropy_p25 = 0.998046223518977;
double	g_constr_local_max_entropy_p50 = 0.953311879066995;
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
double	g_main_constr_local_min_entropy_p00 = 0.05271638;
double	g_main_constr_local_min_entropy_p1_64 = 0.046077024;
double	g_main_constr_local_min_entropy_p25 = 0.14899643;
double	g_main_constr_local_min_entropy_p50 = 0.14423923;
double	g_main_constr_local_min_entropy_p100 = 0.043241157;
double	g_main_constr_local_max_entropy_p00 = 0.86181821;
double	g_main_constr_local_max_entropy_p1_64 = 0.7915607;
double	g_main_constr_local_max_entropy_p25 = 0.98906802;
double	g_main_constr_local_max_entropy_p50 = 0.94363516;
double	g_main_constr_local_max_entropy_p100 = 0.77189071;
