/* Harness-only write access to the solver configuration and the prepared
 * depth tables, the way the harnesses used to write the parameter globals:
 * a write changes the value in force and nothing else (the depth tables are
 * not invalidated). Needs solver objects built with SKY_MUTABLE_PARAMETERS,
 * whose configuration is a writable object. */
#ifndef PARAMS_ACCESS_H
#define PARAMS_ACCESS_H
#include "params_struct.h"
#include "params_depth_arrays.h"

#ifndef SKY_MUTABLE_PARAMETERS
# error "Harnesses that write parameters need -DSKY_MUTABLE_PARAMETERS"
#endif

static inline t_solver_params *params(void)
{
    return (t_solver_params *)solver_params();
}

static inline t_depth_tables *tables(void)
{
    return (t_depth_tables *)depth_tables();
}
#endif
