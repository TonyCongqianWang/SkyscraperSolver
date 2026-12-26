/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   print_error.c                                      :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:36 by towang            #+#    #+#             */
/*   Updated: 2026/06/26 13:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include <unistd.h>
#include "print_io.h"

static void	write_error(const char *text, int length)
{
	(void)(write(2, text, length) + 1);
}

/* The number of the current puzzle in the stdin mode, otherwise 0. */
unsigned long long	*error_instance(void)
{
	static unsigned long long	instance;

	return (&instance);
}

void	print_error(const char *str)
{
	write_error("Error", 5);
	if (*error_instance())
	{
		write_error(" (", 2);
		put_number(write_error, *error_instance());
		write_error(")", 1);
	}
	write_error(": ", 2);
	print_message(write_error, str);
}
