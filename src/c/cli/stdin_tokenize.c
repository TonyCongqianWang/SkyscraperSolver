/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   stdin_tokenize.c                                   :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2025/01/31 00:38:53 by towang            #+#    #+#             */
/*   Updated: 2025/01/31 00:38:53 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#include "stdin_tokenize.h"

#include <string.h>

/* Returns -1 if the closing quote is missing. */
static int	tokenize_quoted(char **p, char **argv, int argc)
{
	(*p)++;
	argv[argc] = *p;
	while (**p && **p != '"')
		(*p)++;
	if (!**p)
		return (-1);
	**p = '\0';
	(*p)++;
	return (argc + 1);
}

static int	tokenize_word(char **p, char **argv, int argc)
{
	argv[argc] = *p;
	while (**p && **p != ' ')
		(*p)++;
	if (**p == ' ')
	{
		**p = '\0';
		(*p)++;
	}
	return (argc + 1);
}

/*
** Returns the number of arguments, or -1 if a closing quote is missing: the
** clues and givens of size 4 could then be read as the clues of size 8.
*/
int	tokenize_line(char *line, char **argv, int max_args)
{
	int		argc;
	char	*p;

	argc = 0;
	p = line;
	while (argc >= 0 && *p && argc < max_args)
	{
		while (*p == ' ')
			p++;
		if (!*p)
			break ;
		if (*p == '"')
			argc = tokenize_quoted(&p, argv, argc);
		else
			argc = tokenize_word(&p, argv, argc);
	}
	return (argc);
}
