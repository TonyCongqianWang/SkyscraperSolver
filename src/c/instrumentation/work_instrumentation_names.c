/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   work_instrumentation_names.c                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:51:38 by towang            #+#    #+#             */
/*   Updated: 2025/01/31 00:38:53 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "work_instrumentation.h"

#ifdef WORK_INSTRUMENTED
# include <stddef.h>

/* Schema v5 counter names, in the order defined by the public enum. */
static const char	*g_names[WORK_COUNT] = {
	"setup_cell", "constraint_check_call", "constraint_check_cell",
	"selection_call", "selection_cell", "assignment", "domain_invalidation",
	"solution_copy", "hard_selection_line", "single_scan", "line_inspection"
};

const char	*work_counter_name(t_work_counter counter)
{
	if (counter < 0 || counter >= WORK_COUNT)
		return (NULL);
	return (g_names[counter]);
}

#endif
