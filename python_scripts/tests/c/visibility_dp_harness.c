/* Differential test of the visibility DP fill and candidate support kernel.
 *
 * Since #85 the DP stores the exact set of reachable visible counts per
 * (position, running maximum) state instead of a [min, max] interval.
 *
 * 1. Tables and every (position, value, clue) support decision must match an
 *    O(N^3) scalar count-set reference.
 * 2. Support must match a brute-force oracle that enumerates every domain
 *    assignment (repeats allowed, as in the DP): v at i is supported exactly
 *    when some assignment with v at i sees exactly clue buildings.
 * 3. Support must imply the old interval relaxation's support, so masks only
 *    ever prune more, and the #85 counterexample must prune where intervals
 *    could not.
 *
 * Small sizes are exhaustive over all domain vectors (including empty
 * domains); larger sizes use a deterministic pseudo-random sample with
 * singleton, full and empty domains mixed in.
 */
#include "prune_check_constr.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct s_ref_tables
{
    int pref[MAX_SIZE + 1][MAX_SIZE + 1];
    int suff[MAX_SIZE + 1][MAX_SIZE + 1];
} t_ref_tables;

static void ref_fill(t_ref_tables *dp, const int *dom, int size)
{
    int k, m, x, nm, add;

    memset(dp, 0, sizeof(*dp));
    dp->pref[0][0] = 1;
    for (m = 0; m <= size; m++)
        dp->suff[size][m] = 1;
    for (k = 0; k < size; k++)
        for (m = 0; m <= size; m++)
            for (x = 1; x <= size; x++)
            {
                if (!(dom[k] & (1 << (x - 1))))
                    continue;
                nm = x > m ? x : m;
                add = x > m;
                dp->pref[k + 1][nm] |= dp->pref[k][m] << add;
            }
    for (k = size - 1; k >= 0; k--)
        for (m = 0; m <= size; m++)
            for (x = 1; x <= size; x++)
            {
                if (!(dom[k] & (1 << (x - 1))))
                    continue;
                nm = x > m ? x : m;
                add = x > m;
                dp->suff[k][m] |= dp->suff[k + 1][nm] << add;
            }
}

static int sums_to(int a, int b, int target)
{
    int x;

    for (x = 0; x <= target && x < 16; x++)
        if ((a & (1 << x)) && target - x < 16 && (b & (1 << (target - x))))
            return 1;
    return 0;
}

static int ref_supported(const t_ref_tables *dp, int size, int clue, int i,
                         int v)
{
    int m, add, nm;

    for (m = 0; m <= size; m++)
    {
        add = v > m;
        nm = v > m ? v : m;
        if (sums_to(dp->pref[i][m], dp->suff[i + 1][nm], clue - add))
            return 1;
    }
    return 0;
}

/* The pre-#85 interval relaxation: [min, max] of each count set. */
static int lowest(int mask)
{
    return __builtin_ctz((unsigned int)mask);
}

static int highest(int mask)
{
    return 31 - __builtin_clz((unsigned int)mask);
}

static int interval_supported(const t_ref_tables *dp, int size, int clue,
                              int i, int v)
{
    int m, add, nm, p, s;

    for (m = 0; m <= size; m++)
    {
        add = v > m;
        nm = v > m ? v : m;
        p = dp->pref[i][m];
        s = dp->suff[i + 1][nm];
        if (p && s && lowest(p) + add + lowest(s) <= clue
            && clue <= highest(p) + add + highest(s))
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

/* oracle[i][v] = mask of visible counts over assignments with v at i. */
static int g_oracle[MAX_SIZE][MAX_SIZE + 1];

static void enumerate(const int *dom, int size, int k, int max, int seen,
                      int *line)
{
    int x, i;

    if (k == size)
    {
        for (i = 0; i < size; i++)
            g_oracle[i][line[i]] |= 1 << seen;
        return;
    }
    for (x = 1; x <= size; x++)
    {
        if (!(dom[k] & (1 << (x - 1))))
            continue;
        line[k] = x;
        enumerate(dom, size, k + 1, x > max ? x : max, seen + (x > max),
                  line);
    }
}

static void build_oracle(const int *dom, int size)
{
    int line[MAX_SIZE];

    memset(g_oracle, 0, sizeof(g_oracle));
    enumerate(dom, size, 0, 0, 0, line);
}

static unsigned long long g_cases;
static unsigned long long g_oracle_cases;
static unsigned long long g_stronger;

static void fail(const char *what, int size, int clue, int i, int v)
{
    fprintf(stderr, "%s mismatch size=%d clue=%d i=%d v=%d\n", what, size,
            clue, i, v);
    exit(1);
}

static void check_domains(const int *dom, int size, int use_oracle)
{
    t_ref_tables ref;
    t_dp_tables fast;
    int k, m, clue, i, v, got;

    ref_fill(&ref, dom, size);
    init_dp_tables(&fast, size);
    fill_pref_dp(&fast, (int *)dom, size);
    fill_suff_dp(&fast, (int *)dom, size);
    for (k = 0; k <= size; k++)
        for (m = 0; m <= size; m++)
            if (ref.pref[k][m] != fast.pref[k][m]
                || ref.suff[k][m] != fast.suff[k][m])
            {
                fprintf(stderr, "table mismatch size=%d k=%d m=%d\n",
                        size, k, m);
                exit(1);
            }
    if (use_oracle)
        build_oracle(dom, size);
    for (clue = 1; clue <= size; clue++)
        for (i = 0; i < size; i++)
            for (v = 1; v <= size; v++)
            {
                if (!(dom[i] & (1 << (v - 1))))
                    continue;
                g_cases++;
                got = fast_supported(&fast, size, clue, i, v);
                if (ref_supported(&ref, size, clue, i, v) != got)
                    fail("reference", size, clue, i, v);
                if (got && !interval_supported(&ref, size, clue, i, v))
                    fail("interval soundness", size, clue, i, v);
                if (!got && interval_supported(&ref, size, clue, i, v))
                    g_stronger++;
                if (!use_oracle)
                    continue;
                g_oracle_cases++;
                if (((g_oracle[i][v] >> clue) & 1) != got)
                    fail("oracle", size, clue, i, v);
            }
}

/* Left clue 3; the interval [2, 5] for first cell 1 hides the gap at 3. */
static void counterexample(void)
{
    const int dom[6] = {0x09, 0x22, 0x0C, 0x30, 0x03, 0x28};
    t_dp_tables dp;

    init_dp_tables(&dp, 6);
    fill_pref_dp(&dp, (int *)dom, 6);
    fill_suff_dp(&dp, (int *)dom, 6);
    if (fast_supported(&dp, 6, 3, 0, 1) || !fast_supported(&dp, 6, 3, 0, 4))
    {
        fprintf(stderr, "counterexample from #85 not pruned exactly\n");
        exit(1);
    }
    check_domains(dom, 6, 1);
}

/* Count masks are 16 bits wide, so targets above 15 are never sums. */
static void sum_kernel(void)
{
    int a, b, t;

    for (a = 0; a < 1024; a++)
        for (b = 0; b < 1024; b++)
            for (t = -1; t <= 18; t++)
                if (dp_counts_sum_to(a, b, t)
                    != (t >= 0 && t <= 15 && sums_to(a, b, t)))
                {
                    fprintf(stderr, "sum kernel a=%d b=%d t=%d\n", a, b, t);
                    exit(1);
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
        check_domains(dom, size, 1);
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

static void randomized(int size, int samples, int oracle_samples)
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
        check_domains(dom, size, s < oracle_samples);
    }
}

int main(void)
{
    int size;

    sum_kernel();
    counterexample();
    for (size = 1; size <= 4; size++)
        exhaustive(size);
    randomized(5, 20000, 5000);
    randomized(6, 20000, 1000);
    randomized(7, 20000, 100);
    for (size = 8; size <= MAX_SIZE; size++)
        randomized(size, 20000, 0);
    printf("visibility DP differential cases: %llu (oracle %llu, "
           "stronger than intervals %llu)\n", g_cases, g_oracle_cases,
           g_stronger);
    return 0;
}
