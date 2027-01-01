/* ************************************************************************** */
/*                                                                            */
/*                                                        :::      ::::::::   */
/*   vector_level.h                                     :+:      :+:    :+:   */
/*                                                    +:+ +:+         +:+     */
/*   By: towang <towang@student.42.fr>              +#+  +:+       +#+        */
/*                                                +#+#+#+#+#+   +#+           */
/*   Created: 2026/12/23 00:00:00 by towang            #+#    #+#             */
/*   Updated: 2026/12/23 00:00:00 by towang           ###   ########.fr       */
/*                                                                            */
/* ************************************************************************** */

#ifndef VECTOR_LEVEL_H
# define VECTOR_LEVEL_H

/*
** What the functions of vectors.h are made of: plain words on every target, the
** vectors of the compiler, or those of x86-64. SKY_VECTORS can be set by hand;
** VECTORS_NONE always works.
*/
# define VECTORS_NONE 0
# define VECTORS_ANY 1
# define VECTORS_SSE2 2
# define VECTORS_AVX2 3

# if defined(SKY_VECTORS)
/* As the build asks. */
# elif defined(__AVX2__)
#  define SKY_VECTORS VECTORS_AVX2
# elif defined(__SSE2__)
#  define SKY_VECTORS VECTORS_SSE2
# elif !defined(__ARM_NEON) && !defined(__wasm_simd128__)
#  define SKY_VECTORS VECTORS_NONE
# elif __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#  define SKY_VECTORS VECTORS_NONE
# elif defined(__clang__) || __GNUC__ >= 12
#  define SKY_VECTORS VECTORS_ANY
# else
#  define SKY_VECTORS VECTORS_NONE
# endif

#endif
