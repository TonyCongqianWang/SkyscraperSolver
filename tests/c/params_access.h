/* Harness-only write access to one solver instance's configuration and
 * prepared depth tables, the way the harnesses used to write the parameter
 * globals: a write changes the value in force for that instance and nothing
 * else (its depth tables are not invalidated). Needs solver objects built
 * with SKY_MUTABLE_PARAMETERS, which read the instance's configuration. */
#ifndef PARAMS_ACCESS_H
#define PARAMS_ACCESS_H
#include "params_config.h"
#include "params_depth_arrays.h"

#ifndef SKY_MUTABLE_PARAMETERS
# error "Harnesses that write parameters need -DSKY_MUTABLE_PARAMETERS"
#endif

static inline t_solver_params *params(t_solver_state *puzzle)
{
    solver_config_ensure(&puzzle->config);
    return &puzzle->config.params;
}

static inline t_depth_tables *tables(t_solver_state *puzzle)
{
    solver_config_ensure(&puzzle->config);
    return &puzzle->config.tables;
}
#endif
