/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   search_timeout_backend_work.c                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/27 18:21:38 by towang            #+#    #+#             */
/*   Updated: 2026/12/10 18:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "search_timeout.h"
#include "search_timeout_backend.h"

#ifdef WORK_TIMEOUT
# include "search_timeout_work.h"
# include <stdio.h>
# include <string.h>

double	search_timeout_work_now(void)
{
	return (search_timeout_work_seconds());
}

int	search_timeout_model_query(int argc, char **argv)
{
	if (argc != 2 || strcmp(argv[1], "--work-model-sha256"))
		return (0);
	puts(search_timeout_work_model_sha256());
	return (1);
}

#endif
