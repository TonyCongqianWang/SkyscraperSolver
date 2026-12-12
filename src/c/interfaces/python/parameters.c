#include "skyscraper/solver_api.h"
#include "params_table.h"
#include <limits.h>
#include <string.h>

/*
 * Parameter access of the native ABI. Index i names param_table[i], whose
 * offset locates the member in t_solver_params. Values are read from the
 * configuration in force (solver_params()); tunable builds
 * (SKY_MUTABLE_PARAMETERS) replace it between solves with
 * solver_params_set(), which also invalidates the prepared depth tables.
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

double sky_parameter_value(size_t i)
{
    return entry(i) ? read_member(solver_params(), i) : 0;
}

double sky_parameter_default(size_t i)
{
    return entry(i) ? read_member(solver_params_default(), i) : 0;
}

#ifdef SKY_MUTABLE_PARAMETERS
/*
 * A member changes only when its value compares unequal, so setting 0.0
 * over -0.0 keeps the stored sign, as the parameter globals this replaces
 * did. The depth tables are invalidated only when something changed.
 */
static int assign(t_solver_params *params, size_t i, double value)
{
    char *member = (char *)params + param_table[i].offset;
    int integer;
    double current;

    if (param_table[i].integer)
    {
        memcpy(&integer, member, sizeof(integer));
        if (integer == (int)value)
            return 0;
        integer = (int)value;
        memcpy(member, &integer, sizeof(integer));
        return 1;
    }
    memcpy(&current, member, sizeof(current));
    if (current == value)
        return 0;
    memcpy(member, &value, sizeof(value));
    return 1;
}

static void apply(const t_solver_params *source)
{
    t_solver_params next = *solver_params();
    int changed = 0;
    size_t i;

    for (i = 0; i < PARAM_COUNT; ++i)
        changed |= assign(&next, i, read_member(source, i));
    if (changed)
        solver_params_set(&next);
}

int sky_set_parameters(const double *values, size_t count)
{
    t_solver_params next = *solver_params();
    int changed = 0;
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
    for (i = 0; i < count; ++i)
        changed |= assign(&next, i, values[i]);
    if (changed)
        solver_params_set(&next);
    return 0;
}

int sky_reset_parameters(void)
{
    apply(solver_params_default());
    return 0;
}
#else
int sky_set_parameters(const double *values, size_t count)
{
    (void)values;
    (void)count;
    return -1;
}

int sky_reset_parameters(void) { return -1; }
#endif
