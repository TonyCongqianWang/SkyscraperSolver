/* Differential test of the O(N^2) visibility DP fill (#82) and candidate
 * support kernel (#83) against the original O(N^3) scalar reference.
 *
 * Every table entry and every (position, value, clue) support decision must
 * be identical. Small sizes are exhaustive over all domain vectors (including
 * empty domains); larger sizes use a deterministic pseudo-random sample with
 * singleton, full and empty domains mixed in.
 */
#include "prune_check_constr.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void ref_init(t_dp_tables *dp, int size)
{
    int k, m;

    for (k = 0; k <= size; k++)
        for (m = 0; m <= size; m++)
        {
            dp->pref_max[k][m] = -1;
            dp->pref_min[k][m] = 100;
            dp->suff_max[k][m] = -1;
            dp->suff_min[k][m] = 100;
        }
    dp->pref_max[0][0] = 0;
    dp->pref_min[0][0] = 0;
    for (m = 0; m <= size; m++)
    {
        dp->suff_max[size][m] = 0;
        dp->suff_min[size][m] = 0;
    }
}

static void ref_fill_pref(t_dp_tables *dp, const int *dom, int size)
{
    int k, m, x, nm, add;

    for (k = 0; k < size; k++)
        for (m = 0; m <= size; m++)
        {
            if (dp->pref_max[k][m] == -1)
                continue;
            for (x = 1; x <= size; x++)
            {
                if (!(dom[k] & (1 << (x - 1))))
                    continue;
                nm = x > m ? x : m;
                add = x > m;
                if (dp->pref_max[k][m] + add > dp->pref_max[k + 1][nm])
                    dp->pref_max[k + 1][nm] = dp->pref_max[k][m] + add;
                if (dp->pref_min[k][m] + add < dp->pref_min[k + 1][nm])
                    dp->pref_min[k + 1][nm] = dp->pref_min[k][m] + add;
            }
        }
}

static void ref_fill_suff(t_dp_tables *dp, const int *dom, int size)
{
    int k, m, x, nm, add;

    for (k = size - 1; k >= 0; k--)
        for (m = 0; m <= size; m++)
        {
            dp->suff_max[k][m] = -1;
            dp->suff_min[k][m] = 100;
            for (x = 1; x <= size; x++)
            {
                if (!(dom[k] & (1 << (x - 1))))
                    continue;
                nm = x > m ? x : m;
                add = x > m;
                if (dp->suff_max[k + 1][nm] != -1
                    && add + dp->suff_max[k + 1][nm] > dp->suff_max[k][m])
                    dp->suff_max[k][m] = add + dp->suff_max[k + 1][nm];
                if (dp->suff_min[k + 1][nm] != 100
                    && add + dp->suff_min[k + 1][nm] < dp->suff_min[k][m])
                    dp->suff_min[k][m] = add + dp->suff_min[k + 1][nm];
            }
        }
}

static int ref_supported(const t_dp_tables *dp, int size, int clue, int i,
                         int v)
{
    int m, add, nm;

    for (m = 0; m <= size; m++)
    {
        if (dp->pref_max[i][m] == -1)
            continue;
        add = v > m;
        nm = v > m ? v : m;
        if (dp->suff_max[i + 1][nm] != -1
            && dp->pref_min[i][m] + add + dp->suff_min[i + 1][nm] <= clue
            && clue <= dp->pref_max[i][m] + add + dp->suff_max[i + 1][nm])
            return 1;
    }
    return 0;
}

static int fast_supported(t_dp_tables *dp, int size, int clue, int i, int v)
{
    t_prune_args args;
    int m, prefix_union;

    memset(&args, 0, sizeof(args));
    args.dp = dp;
    args.size = size;
    args.target_clue = clue;
    if (v <= dp_highest_kept_max(&args, i))
        return 1;
    prefix_union = 0;
    for (m = 0; m < v; m++)
        prefix_union = dp_extend_prefix_union(&args, i, m, prefix_union);
    return dp_record_supported(&args, i, v, prefix_union);
}

static unsigned long long g_cases;

static void check_domains(const int *dom, int size)
{
    t_dp_tables ref, fast;
    int k, m, clue, i, v;

    ref_init(&ref, size);
    ref_fill_pref(&ref, dom, size);
    ref_fill_suff(&ref, dom, size);
    init_dp_tables(&fast, size);
    fill_pref_dp(&fast, (int *)dom, size);
    fill_suff_dp(&fast, (int *)dom, size);
    for (k = 0; k <= size; k++)
        for (m = 0; m <= size; m++)
            if (ref.pref_max[k][m] != fast.pref_max[k][m]
                || ref.pref_min[k][m] != fast.pref_min[k][m]
                || ref.suff_max[k][m] != fast.suff_max[k][m]
                || ref.suff_min[k][m] != fast.suff_min[k][m])
            {
                fprintf(stderr, "table mismatch size=%d k=%d m=%d\n",
                        size, k, m);
                exit(1);
            }
    for (clue = 1; clue <= size; clue++)
        for (i = 0; i < size; i++)
            for (v = 1; v <= size; v++)
            {
                if (!(dom[i] & (1 << (v - 1))))
                    continue;
                g_cases++;
                if (ref_supported(&ref, size, clue, i, v)
                    != fast_supported(&fast, size, clue, i, v))
                {
                    fprintf(stderr, "support mismatch size=%d clue=%d "
                            "i=%d v=%d\n", size, clue, i, v);
                    exit(1);
                }
            }
}

static void exhaustive(int size)
{
    int dom[MAX_SIZE];
    long long code, total, c;
    int k, base;

    base = 1 << size;
    total = 1;
    for (k = 0; k < size; k++)
        total *= base;
    for (code = 0; code < total; code++)
    {
        c = code;
        for (k = 0; k < size; k++)
        {
            dom[k] = (int)(c % base);
            c /= base;
        }
        check_domains(dom, size);
    }
}

static unsigned int g_rng = 2463534242u;

static unsigned int next_rand(void)
{
    g_rng ^= g_rng << 13;
    g_rng ^= g_rng >> 17;
    g_rng ^= g_rng << 5;
    return g_rng;
}

static void randomized(int size, int samples)
{
    int dom[MAX_SIZE];
    int s, k, full, kind;

    full = (1 << size) - 1;
    for (s = 0; s < samples; s++)
    {
        for (k = 0; k < size; k++)
        {
            kind = (int)(next_rand() % 16);
            if (kind == 0)
                dom[k] = full;
            else if (kind == 1)
                dom[k] = 1 << (next_rand() % size);
            else if (kind == 2 && s % 64 == 0)
                dom[k] = 0;
            else
                dom[k] = (int)(next_rand() & (unsigned int)full);
        }
        check_domains(dom, size);
    }
}

int main(void)
{
    int size;

    for (size = 1; size <= 4; size++)
        exhaustive(size);
    for (size = 5; size <= MAX_SIZE; size++)
        randomized(size, 20000);
    printf("visibility DP differential cases: %llu\n", g_cases);
    return 0;
}
