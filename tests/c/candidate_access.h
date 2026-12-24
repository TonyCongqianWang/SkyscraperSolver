/* Reads and writes of single candidates, for the tests of the core. */
#ifndef CANDIDATE_ACCESS_H
# define CANDIDATE_ACCESS_H
# include "placement.h"

static inline t_candidate candidate_of(int size, int cell, int digit)
{
    return (t_candidate){{cell % size, cell / size, digit}};
}

/* The bit of the candidate in one view. */
static inline int has_candidate(const t_solver_state *puzzle, int view,
    t_candidate candidate)
{
    t_spot spot = get_spot(candidate, view);

    return !!(puzzle->run.cur_node->parts[get_part(spot.y, spot.x)]
        .layers[view][spot.layer] & puzzle->tables.spots[spot.y][spot.x]);
}

static inline int is_unplaced(const t_solver_state *puzzle, int view,
    t_candidate candidate)
{
    t_spot spot = get_spot(candidate, view);

    return !!(puzzle->run.cur_node->parts[get_part(spot.y, spot.x)]
        .unplaced[view] & puzzle->tables.spots[spot.y][spot.x]);
}

static inline int cell_digits(const t_solver_state *puzzle, int cell)
{
    int digit, digits = 0;

    for (digit = 0; digit < puzzle->run.size; digit++)
        digits |= has_candidate(puzzle, DIGIT,
            candidate_of(puzzle->run.size, cell, digit)) << digit;
    return digits;
}

static inline void remove_digits(t_solver_state *puzzle, int cell, int digits)
{
    int digit;

    for (digit = 0; digits >> digit; digit++)
        if (digits >> digit & 1)
            remove_candidate(puzzle,
                candidate_of(puzzle->run.size, cell, digit), VIEW_COUNT);
}

#endif
