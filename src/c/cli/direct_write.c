/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   direct_write.c                                     :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/25 23:30:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/25 23:30:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "direct_write.h"
#include <unistd.h>

/* Remembers a failure until the program ends. */
static int	record_failure(int failed)
{
	static int	has_failed = 0;

	has_failed |= failed;
	return (has_failed);
}

void	write_directly(const char *text, int length)
{
	ssize_t	written;

	while (length > 0 && !record_failure(0))
	{
		written = write(1, text, length);
		record_failure(written <= 0);
		text += written;
		length -= written;
	}
}

int	direct_write_failed(void)
{
	return (record_failure(0));
}
