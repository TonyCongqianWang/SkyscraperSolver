#include "skyscraper/solver_api.h"
#include "params_depth_arrays.h"
#include <limits.h>

#ifdef PYTHON_TUNABLE
# define PARAM(type, symbol, name, low, high) extern type symbol;
#else
# define PARAM(type, symbol, name, low, high) extern const type symbol;
#endif
#include "parameters.inc"
#undef PARAM

enum parameter_index {
#define PARAM(type, symbol, name, low, high) PARAM_##symbol,
#include "parameters.inc"
#undef PARAM
    PARAM_COUNT
};

#define INTEGER_int 1
#define INTEGER_double 0
static const struct {
    const char *name;
    int integer;
    double low, high;
} parameters[] = {
#define PARAM(type, symbol, name, low, high) {name, INTEGER_##type, low, high},
#include "parameters.inc"
#undef PARAM
};

size_t sky_parameter_count(void) { return PARAM_COUNT; }
const char *sky_parameter_name(size_t i)
{
    return i < PARAM_COUNT ? parameters[i].name : NULL;
}
int sky_parameter_integer(size_t i)
{
    return i < PARAM_COUNT ? parameters[i].integer : -1;
}

double sky_parameter_value(size_t i)
{
    switch (i)
    {
#define PARAM(type, symbol, name, low, high) case PARAM_##symbol: return symbol;
#include "parameters.inc"
#undef PARAM
    default: return 0;
    }
}

#ifdef PYTHON_TUNABLE
static double defaults[PARAM_COUNT];
static int defaults_captured;

static void apply(const double *values)
{
    int changed = 0;
#define PARAM(type, symbol, name, low, high) \
    if (symbol != (type)values[PARAM_##symbol]) \
    { \
        symbol = (type)values[PARAM_##symbol]; \
        changed = 1; \
    }
#include "parameters.inc"
#undef PARAM
    if (changed)
        invalidate_depth_arrays();
}

int sky_set_parameters(const double *values, size_t count)
{
    size_t i;
    if (!values || count != PARAM_COUNT)
        return -1;
    for (i = 0; i < count; ++i)
    {
        double value = values[i];
        if (!(value >= parameters[i].low && value <= parameters[i].high))
            return -1;
        if (parameters[i].integer && (value < INT_MIN || value > INT_MAX
                || value != (int)value))
            return -1;
    }
    if (!defaults_captured)
    {
        for (i = 0; i < count; ++i)
            defaults[i] = sky_parameter_value(i);
        defaults_captured = 1;
    }
    apply(values);
    return 0;
}

int sky_reset_parameters(void)
{
    if (defaults_captured)
        apply(defaults);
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

double sky_parameter_default(size_t i)
{
#ifdef PYTHON_TUNABLE
    if (defaults_captured && i < PARAM_COUNT)
        return defaults[i];
#endif
    return sky_parameter_value(i);
}
