/* The functions of vector/vectors.h on whole layers, bit by bit against their
 * definition. line_check_harness.c has remove_across, solution_grid_harness.c
 * has join_digits. */
#include "vector/vectors.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static t_u64 g_rng = 88172645463325252ull;

static t_u64 next_word(void)
{
    g_rng ^= g_rng << 13;
    g_rng ^= g_rng >> 7;
    g_rng ^= g_rng << 17;
    return g_rng;
}

static void fail(const char *name, int run)
{
    fprintf(stderr, "%s is wrong in run %d\n", name, run);
    exit(1);
}

static void check_keep(int run)
{
    t_layer words, kept[3], expected[2];
    int i;

    for (i = 0; i < WORD_COUNT; i++)
    {
        words[i] = next_word();
        kept[0][i] = next_word();
        kept[1][i] = next_word();
        kept[2][i] = next_word();
        expected[0][i] = words[i] & kept[0][i];
        expected[1][i] = expected[0][i] & kept[0][i] & kept[1][i] & kept[2][i];
    }
    keep_spots(words, kept[0]);
    if (memcmp(words, expected[0], sizeof(words)))
        fail("keep_spots", run);
    keep_common(words, kept[0], kept[1], kept[2]);
    if (memcmp(words, expected[1], sizeof(words)))
        fail("keep_common", run);
}

/* Spots that are not placed have one candidate or two, sometimes none. */
static void check_singles(int run, int layer_count)
{
    static t_node_state node;
    t_layer singles, expected;
    int word, bit, layer, count, is_possible = 1;

    memset(&node, 0, sizeof(node));
    memset(expected, 0, sizeof(expected));
    for (word = 0; word < (layer_count > 8 ? WORD_COUNT : BORDER); word++)
        for (bit = 0; bit < 64; bit++)
        {
            count = next_word() % 3;
            while (count--)
                node.layers[next_word() % layer_count][word] |= 1ull << bit;
            for (count = 0, layer = 0; layer < layer_count; layer++)
                count += node.layers[layer][word] >> bit & 1;
            /* In half of the runs no spot is empty. */
            if (next_word() % 4 == 0 || (!count && run % 2))
                continue;
            node.unplaced[word] |= 1ull << bit;
            expected[word] |= (t_u64)(count == 1) << bit;
            is_possible &= count > 0;
        }
    if (find_singles(&node, layer_count, singles) != is_possible
        || (is_possible && memcmp(singles, expected, sizeof(singles))))
        fail("find_singles", run);
}

static void check_filled(int run)
{
    char bytes[16];
    t_u32 expected = 0;
    int i;

    for (i = 0; i < 16; i++)
    {
        bytes[i] = next_word() % 2 ? 0 : next_word() % 9 + 1;
        if (i < MAX_SIZE)
            expected |= (t_u32)(bytes[i] != 0) << i;
    }
    if (find_filled(bytes) != expected)
        fail("find_filled", run);
}

int main(void)
{
    int run;

    for (run = 0; run < 20000; run++)
    {
        check_keep(run);
        check_singles(run, 8 + run / 2 % 2);
        check_filled(run);
    }
    return 0;
}
