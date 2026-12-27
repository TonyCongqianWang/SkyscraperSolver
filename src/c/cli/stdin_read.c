/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   stdin_read.c                                       :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/31 00:38:53 by towang            #+#    #+#             */
/*   Updated: 2025/01/31 00:38:53 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "stdin_read.h"

#include <stdio.h>
#include <string.h>

/* Returns whether the line is blank. */
static int	strip_line(char *line, int length)
{
	if (length > 0 && line[length - 1] == '\r')
		length--;
	line[length] = '\0';
	return ((int)strspn(line, " \t") == length);
}

/*
** Reads up to the end of the line, without storing it. A line that has a NUL
** byte or needs more than size bytes is invalid as a whole.
*/
t_line	read_line(char *line, int size)
{
	int	c;
	int	length;
	int	is_invalid;

	length = 0;
	is_invalid = 0;
	c = getc(stdin);
	if (c == EOF)
		return (LINE_END);
	while (c != EOF && c != '\n')
	{
		if (c == '\0' || length == size - 1)
			is_invalid = 1;
		else
			line[length++] = c;
		c = getc(stdin);
	}
	if (ferror(stdin))
		return (LINE_END);
	if (is_invalid)
		return (LINE_INVALID);
	if (strip_line(line, length))
		return (LINE_BLANK);
	return (LINE_READ);
}
