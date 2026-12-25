/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   buffered_write.c                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/25 23:30:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/25 23:30:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "buffered_write.h"
#include <stdio.h>

void	write_buffered(const char *text, int length)
{
	fwrite(text, 1, length, stdout);
}

int	flush_buffered(void)
{
	return (fflush(stdout) == 0 && !ferror(stdout));
}
