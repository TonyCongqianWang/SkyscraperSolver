/* The CPU budget on scripted clocks: the wall clock keeps the budget from
 * reading the CPU clock while it cannot have expired, a budget never ends
 * early, and the anchor of an earlier solve starts the next one. */
#include "search_timeout.h"
#include "search_timeout_backend.h"
#include <assert.h>
#include <string.h>

static double cpu, wall;
static int cpu_reads;

double __wrap_search_timeout_cpu_now(void)
{
    ++cpu_reads;
    return cpu;
}

double __wrap_search_timeout_wall_now(void)
{
    return wall;
}

static t_search_timeout timeout;
static t_node_count nodes;

static int check(void)
{
    static t_search_stop stop;

    return search_timeout_check(&timeout, ++nodes, &stop);
}

static void start(double seconds)
{
    const t_search_budget budget = {0, seconds, 0};

    search_timeout_set_budget(&timeout, &budget);
    search_timeout_init(&timeout, NULL, NULL);
}

static void test_wall_clock_bounds_the_budget(void)
{
    memset(&timeout, 0, sizeof(timeout));
    cpu = 5;
    wall = 100;
    cpu_reads = 0;
    start(1.0);
    assert(cpu_reads == 1);
    cpu = 5.5;
    wall = 100.9;
    assert(!check() && cpu_reads == 1);
    /* The thread waited for 0.5 s: the budget lasts that much longer. */
    wall = 101;
    assert(!check() && cpu_reads == 2);
    cpu = 5.99;
    wall = 101.49;
    assert(!check() && cpu_reads == 2);
    wall = 101.6;
    assert(!check() && cpu_reads == 3);
    cpu = 6;
    wall = 101.62;
    assert(check() && cpu_reads == 4);
    assert(search_timeout_tripped(&timeout) && !search_timeout_failed(&timeout));
}

static void test_anchor_starts_later_solves(void)
{
    memset(&timeout, 0, sizeof(timeout));
    cpu = 5;
    wall = 100;
    cpu_reads = 0;
    start(1.0);
    /* Young enough: at most 1/1000 of the budget late, and never early. */
    cpu = 5.0002;
    wall = 100.0005;
    start(1.0);
    assert(cpu_reads == 1);
    assert(timeout.cpu_deadline >= cpu + 1.0);
    assert(timeout.cpu_deadline <= cpu + 1.001);
    /* Too old: read again. */
    cpu = 5.3;
    wall = 101;
    start(1.0);
    assert(cpu_reads == 2 && timeout.cpu_deadline == cpu + 1.0);
}

/* Without a wall clock every check reads the CPU clock. */
static void test_missing_wall_clock(void)
{
    memset(&timeout, 0, sizeof(timeout));
    cpu = 5;
    wall = -1;
    cpu_reads = 0;
    start(1.0);
    start(1.0);
    assert(cpu_reads == 2);
    cpu = 5.9;
    assert(!check() && !check() && cpu_reads == 4);
    cpu = 6.1;
    assert(check() && search_timeout_tripped(&timeout));
}

static void test_failed_cpu_clock(void)
{
    memset(&timeout, 0, sizeof(timeout));
    cpu = -1;
    wall = 100;
    start(1.0);
    assert(search_timeout_failed(&timeout) && check());
    cpu = 5;
    start(1.0);
    assert(!search_timeout_failed(&timeout) && !check());
}

int main(void)
{
    test_wall_clock_bounds_the_budget();
    test_anchor_starts_later_solves();
    test_missing_wall_clock();
    test_failed_cpu_clock();
    return 0;
}
