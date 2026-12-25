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

void	write_directly(const char *text, int length)
{
	if (write(1, text, length) < 0)
		return ;
}
