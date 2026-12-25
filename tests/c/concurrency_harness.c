/* Independent solver instances on concurrent threads. Every job owns a
 * workspace with its own parameters, work model and budgets, and solves an
 * interleaving of puzzle sizes in two rounds that change its parameters in
 * between. The concurrent results and work counters must equal a serial run
 * of the same jobs, and a stop requested on one workspace must leave the
 * others alone. test_concurrency.py builds it from the library sources of
 * the work_tunable variant, with -fsanitize=thread where available.
 *
 * Usage: concurrency_harness CASES_FILE, one puzzle per line:
 * "size clue_1 ... clue_4size given_1 ... given_size^2". */
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "skyscraper/solver_api.h"

#define MAX_CASES 32
#define ROUNDS 2
#define LIMIT 2
#define MAX_COUNTERS 64
#define JOB_COUNT 6

typedef struct s_case
{
    uint32_t size;
    uint8_t clues[36];
    uint8_t givens[81];
} t_case;

typedef struct s_job
{
    int scaled;           /* round 0 sets CP_PERIOD_COEF_SCALE_P00 */
    int model;            /* a work model and a work budget per row */
    uint64_t node_limit;  /* main-node budget per row, 0 for none */
    size_t offset;        /* first case of the job's rotation */
    void *workspace;
    void *scratch;
    size_t scratch_bytes;
    sky_result results[ROUNDS * MAX_CASES];
    uint64_t work[ROUNDS * MAX_CASES][MAX_COUNTERS];
} t_job;

static t_case g_cases[MAX_CASES];
static size_t g_count;
static size_t g_work_count;
static size_t g_scale_index;

static void fail(const char *what)
{
    fprintf(stderr, "concurrency harness: %s\n", what);
    exit(1);
}

static void *aligned(size_t alignment, size_t bytes)
{
    void *memory;

    bytes = (bytes + alignment - 1) / alignment * alignment;
    memory = aligned_alloc(alignment, bytes);
    if (!memory)
        fail("out of memory");
    memset(memory, 0, bytes);
    return memory;
}

static void read_cases(const char *path)
{
    FILE *file = fopen(path, "r");
    unsigned value;
    size_t i;

    if (!file)
        fail("cannot open the cases file");
    while (g_count < MAX_CASES && fscanf(file, "%u", &value) == 1)
    {
        g_cases[g_count].size = value;
        if (value < 1 || value > sky_max_size())
            fail("bad size");
        for (i = 0; i < 4 * (size_t)g_cases[g_count].size; i++)
        {
            if (fscanf(file, "%u", &value) != 1)
                fail("short clue line");
            g_cases[g_count].clues[i] = (uint8_t)value;
        }
        for (i = 0; i < (size_t)g_cases[g_count].size * g_cases[g_count].size; i++)
        {
            if (fscanf(file, "%u", &value) != 1)
                fail("short given line");
            g_cases[g_count].givens[i] = (uint8_t)value;
        }
        g_count++;
    }
    fclose(file);
    if (g_count == 0)
        fail("no cases");
}

static void open_workspace(t_job *job)
{
    job->workspace = aligned(sky_workspace_alignment(), sky_workspace_size());
    if (sky_workspace_init(job->workspace, sky_workspace_size()))
        fail("workspace init");
    job->scratch_bytes = sky_scratch_size(LIMIT);
    job->scratch = aligned(sky_scratch_alignment(), job->scratch_bytes);
}

static void close_workspace(t_job *job)
{
    free(job->workspace);
    free(job->scratch);
}

static void configure(t_job *job, int round)
{
    double values[512];
    double coefficients[MAX_COUNTERS];
    size_t count = sky_parameter_count();
    size_t i;

    if (count > 512)
        fail("too many parameters");
    for (i = 0; i < count; i++)
        values[i] = sky_parameter_default(i);
    if (job->scaled && round == 0)
        values[g_scale_index] = 7000;
    if (sky_set_parameters(job->workspace, values, count))
        fail("set parameters");
    if (!job->model)
        return;
    for (i = 0; i < g_work_count; i++)
        coefficients[i] = 1e-9 * (double)(i % 7 + 1);
    if (sky_set_work_model(job->workspace, coefficients, g_work_count, 1e-6))
        fail("set work model");
}

static void run_job(t_job *job)
{
    sky_batch batch;
    sky_budget budget;
    size_t processed, row, k;
    int round;

    open_workspace(job);
    for (round = 0; round < ROUNDS; round++)
    {
        configure(job, round);
        for (k = 0; k < g_count; k++)
        {
            const t_case *c = &g_cases[(job->offset + k) % g_count];
            row = (size_t)round * g_count + k;
            memset(&batch, 0, sizeof(batch));
            budget.main_node_limit = job->node_limit;
            budget.cpu_seconds = 0;
            budget.work_seconds = job->model ? 2e-5 : 0;
            batch.count = 1;
            batch.size = c->size;
            batch.max_solutions = LIMIT;
            batch.workspace = (sky_buffer){job->workspace, sky_workspace_size()};
            batch.scratch = (sky_buffer){job->scratch, job->scratch_bytes};
            batch.clues = (sky_buffer){(void *)c->clues, 4 * (size_t)c->size};
            batch.givens = (sky_buffer){(void *)c->givens, (size_t)c->size * c->size};
            batch.results = (sky_buffer){&job->results[row], sizeof(sky_result)};
            batch.work = (sky_buffer){job->work[row], g_work_count * sizeof(uint64_t)};
            batch.budgets = (sky_buffer){&budget, sizeof(budget)};
            if (sky_solve_batch(&batch, &processed) || processed != 1)
                fail("solve");
        }
    }
    close_workspace(job);
}

static void *job_thread(void *argument)
{
    run_job(argument);
    return NULL;
}

/* Enumerates every 9x9 Latin square with visibility constraints off: it
 * cannot finish before the stop arrives. */
typedef struct s_victim
{
    t_job job;
    volatile int started;
    sky_result result;
    size_t processed;
} t_victim;

static void *victim_thread(void *argument)
{
    t_victim *victim = argument;
    static const uint8_t empty[36];
    sky_batch batch;

    memset(&batch, 0, sizeof(batch));
    batch.count = 1;
    batch.size = 9;
    batch.max_solutions = 0;
    batch.workspace = (sky_buffer){victim->job.workspace, sky_workspace_size()};
    batch.scratch = (sky_buffer){victim->job.scratch, victim->job.scratch_bytes};
    batch.clues = (sky_buffer){(void *)empty, sizeof(empty)};
    batch.results = (sky_buffer){&victim->result, sizeof(victim->result)};
    __atomic_store_n(&victim->started, 1, __ATOMIC_RELEASE);
    if (sky_solve_batch(&batch, &victim->processed))
        fail("victim solve");
    return NULL;
}

static void setup(void)
{
    size_t i;
    const char *name;

    g_work_count = sky_work_count();
    if (g_work_count == 0 || g_work_count > MAX_COUNTERS)
        fail("needs a work variant");
    for (i = 0; i < sky_parameter_count(); i++)
    {
        name = sky_parameter_name(i);
        if (name && strcmp(name, "CP_PERIOD_COEF_SCALE_P00") == 0)
            g_scale_index = i;
    }
}

int main(int argc, char **argv)
{
    static t_job serial[JOB_COUNT];
    static t_job parallel[JOB_COUNT];
    static t_victim victim;
    const struct timespec pause = {0, 20 * 1000 * 1000};
    pthread_t threads[JOB_COUNT + 1];
    size_t rows, i;

    if (argc != 2)
        fail("usage: concurrency_harness CASES_FILE");
    read_cases(argv[1]);
    setup();
    for (i = 0; i < JOB_COUNT; i++)
    {
        serial[i].scaled = (int)(i % 2);
        serial[i].model = i % 3 == 1;
        serial[i].node_limit = i % 3 == 2 ? 3 + i : 0;
        serial[i].offset = i * 3;
        parallel[i] = serial[i];
        run_job(&serial[i]);
    }
    open_workspace(&victim.job);
    if (pthread_create(&threads[JOB_COUNT], NULL, victim_thread, &victim))
        fail("thread");
    for (i = 0; i < JOB_COUNT; i++)
        if (pthread_create(&threads[i], NULL, job_thread, &parallel[i]))
            fail("thread");
    while (!__atomic_load_n(&victim.started, __ATOMIC_ACQUIRE))
        nanosleep(&pause, NULL);
    nanosleep(&pause, NULL);
    sky_request_stop(victim.job.workspace);
    for (i = 0; i <= JOB_COUNT; i++)
        pthread_join(threads[i], NULL);
    rows = ROUNDS * g_count;
    for (i = 0; i < JOB_COUNT; i++)
    {
        if (memcmp(serial[i].results, parallel[i].results, rows * sizeof(sky_result)))
            fail("concurrent results differ from the serial run");
        if (memcmp(serial[i].work, parallel[i].work, sizeof(serial[i].work)))
            fail("concurrent work counters differ from the serial run");
    }
    if (!(victim.processed == 1 && victim.result.status == SKY_CANCELLED)
        && !(victim.processed == 0 && victim.result.status == SKY_UNPROCESSED))
        fail("the stopped workspace did not stop");
    close_workspace(&victim.job);
    for (i = 0; i < JOB_COUNT; i++)
        for (size_t row = 0; row < rows; row++)
            if (serial[i].results[row].status == SKY_INVALID
                || serial[i].results[row].status == SKY_ERROR)
                fail("a reference row failed");
    printf("concurrency checks passed: %zu jobs x %zu rows, stop status %u\n",
           (size_t)JOB_COUNT, rows, victim.result.status);
    return 0;
}
