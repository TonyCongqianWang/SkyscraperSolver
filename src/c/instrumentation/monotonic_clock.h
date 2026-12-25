/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   monotonic_clock.h                                  :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/11/27 18:21:38 by towang            #+#    #+#             */
/*   Updated: 2026/11/28 13:37:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef MONOTONIC_CLOCK_H
# define MONOTONIC_CLOCK_H

/*
** The solver's only clock: monotonic wall time. It times rows and
** instrumented sections and never influences the search. 0 on failure.
*/
int	monotonic_nanoseconds(unsigned long long *ns);

#endif
