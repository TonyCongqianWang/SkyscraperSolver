#include "skyscraper/solver_api.h"
#include "params_table.h"
#include "params_config.h"
#include <limits.h>
#include <string.h>

/*
 * Parameter access of the native ABI. Index i names param_table[i], whose
 * offset locates the member in t_solver_params. Each workspace holds its
 * own configuration (t_solver_state.config): values are read from it with
 * solver_params(), and tunable builds (SKY_MUTABLE_PARAMETERS) replace it
 * between solves with solver_config_set(), which also marks the
 * workspace's prepared depth tables stale. Builds with fixed parameters
 * read the compiled defaults for every workspace.
 */

static const struct param_entry *entry(size_t i)
{
    return i < PARAM_COUNT ? &param_table[i] : NULL;
}

static double read_member(const t_solver_params *params, size_t i)
{
    const char *member = (const char *)params + param_table[i].offset;
    int integer;
    double value;

    if (param_table[i].integer)
    {
        memcpy(&integer, member, sizeof(integer));
        return integer;
    }
    memcpy(&value, member, sizeof(value));
    return value;
}

size_t sky_parameter_count(void) { return PARAM_COUNT; }

const char *sky_parameter_name(size_t i)
{
    return entry(i) ? param_table[i].name : NULL;
}

int sky_parameter_integer(size_t i)
{
    return entry(i) ? param_table[i].integer : -1;
}

double sky_parameter_value(const void *workspace, size_t i)
{
    return workspace && entry(i) ? read_member(solver_params(workspace), i) : 0;
}

double sky_parameter_default(size_t i)
{
    return entry(i) ? read_member(solver_params_default(), i) : 0;
}

int sky_check_parameters(const double *values, size_t count)
{
    size_t i;

    if (!values || count != PARAM_COUNT)
        return -1;
    for (i = 0; i < count; ++i)
    {
        double value = values[i];
        if (!(value >= param_table[i].low && value <= param_table[i].high))
            return -1;
        if (param_table[i].integer && (value < INT_MIN || value > INT_MAX
                || value != (int)value))
            return -1;
    }
    return 0;
}

#ifdef SKY_MUTABLE_PARAMETERS
/*
 * The workspace takes the values exactly (integers through int). Its depth
 * tables go stale only when a member's bytes change, so reapplying the
 * configuration a workspace already holds costs nothing. Bindings that
 * keep the old rule of assigning only values that compare unequal (0.0
 * keeps a stored -0.0) apply it to their own copy before calling this.
 */
static int store(t_solver_params *params, size_t i, double value)
{
    char *member = (char *)params + param_table[i].offset;
    char before[sizeof(double)];
    int integer;

    if (param_table[i].integer)
    {
        integer = (int)value;
        memcpy(before, member, sizeof(integer));
        memcpy(member, &integer, sizeof(integer));
        return memcmp(before, member, sizeof(integer)) != 0;
    }
    memcpy(before, member, sizeof(value));
    memcpy(member, &value, sizeof(value));
    return memcmp(before, member, sizeof(value)) != 0;
}

static void apply(t_solver_state *puzzle, const t_solver_params *source)
{
    t_solver_params next = *solver_params(puzzle);
    int changed = 0;
    size_t i;

    for (i = 0; i < PARAM_COUNT; ++i)
        changed |= store(&next, i, read_member(source, i));
    if (changed)
        solver_config_set(&puzzle->config, &next);
}

int sky_set_parameters(void *workspace, const double *values, size_t count)
{
    t_solver_state *puzzle = workspace;
    t_solver_params next;
    int changed = 0;
    size_t i;

    if (!puzzle || sky_check_parameters(values, count))
        return -1;
    next = *solver_params(puzzle);
    for (i = 0; i < count; ++i)
        changed |= store(&next, i, values[i]);
    if (changed)
        solver_config_set(&puzzle->config, &next);
    return 0;
}

int sky_reset_parameters(void *workspace)
{
    if (!workspace)
        return -1;
    apply(workspace, solver_params_default());
    return 0;
}
#else
int sky_set_parameters(void *workspace, const double *values, size_t count)
{
    (void)workspace;
    (void)values;
    (void)count;
    return -1;
}

int sky_reset_parameters(void *workspace)
{
    (void)workspace;
    return -1;
}
#endif
