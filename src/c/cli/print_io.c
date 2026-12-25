/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   print_io.c                                         :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/25 11:55:36 by towang            #+#    #+#             */
/*   Updated: 2026/06/26 13:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include <unistd.h>
#include "print_io.h"

void	put_char(t_write_text write_text, const char ch)
{
	write_text(&ch, 1);
}

void	print_message(t_write_text write_text, const char *str)
{
	while (*str)
	{
		put_char(write_text, *str);
		str++;
	}
	put_char(write_text, '\n');
}

void	print_value(t_write_text write_text, const char *descr,
			unsigned long long value)
{
	while (*descr)
	{
		put_char(write_text, *descr);
		descr++;
	}
	put_char(write_text, ':');
	put_char(write_text, ' ');
	put_number(write_text, value);
	put_char(write_text, '\n');
}

void	print_error(const char *str)
{
	(void)(write(2, "Error: ", 7) + 1);
	while (*str)
	{
		(void)(write(2, str, 1) + 1);
		str++;
	}
	(void)(write(2, "\n", 1) + 1);
}

void	put_number(t_write_text write_text, unsigned long long nbr)
{
	char	val;

	val = '0';
	if (nbr >= 10)
		put_number(write_text, nbr / 10);
	val += nbr % 10;
	put_char(write_text, val);
}
