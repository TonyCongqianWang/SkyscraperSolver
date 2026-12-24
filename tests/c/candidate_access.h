/* Reads and writes of single candidates, for the tests of the core. */
#ifndef CANDIDATE_ACCESS_H
# define CANDIDATE_ACCESS_H
# include "placement.h"

static inline t_candidate candidate_of(int size, int cell, int digit)
{
    return (t_candidate){{cell % size, cell / size, digit}};
}

static inline int has_spot(const t_solver_state *puzzle, const t_u64 *words,
    int view, t_spot spot)
{
    int part = get_part(spot.y, spot.x);

    return !!(words[part ? BORDER : view] >> BORDER_BITS * view * part
        & puzzle->tables.spots[part][spot.y][spot.x]);
}

static inline int is_unplaced(const t_solver_state *puzzle, int view,
    t_candidate candidate)
{
    return has_spot(puzzle, puzzle->run.cur_node->unplaced, view,
        get_spot(candidate, view));
}

/* The bit of the candidate in one view, which may be outdated. */
static inline int has_bit(const t_solver_state *puzzle, int view,
    t_candidate candidate)
{
    t_u64 words[WORD_COUNT];
    t_spot spot = get_spot(candidate, view);
    int i;

    for (i = 0; i < WORD_COUNT; i++)
        words[i] = puzzle->run.cur_node->layers[i][spot.layer];
    return has_spot(puzzle, words, view, spot);
}

/* Whether the view has the candidate. The bit of a placed spot is outdated,
 * unless it is the placed candidate itself, which all views have. */
static inline int has_candidate(const t_solver_state *puzzle, int view,
    t_candidate candidate)
{
    return has_bit(puzzle, view, candidate)
        && (is_unplaced(puzzle, view, candidate)
            || (has_bit(puzzle, COLUMN, candidate)
                && has_bit(puzzle, ROW, candidate)
                && has_bit(puzzle, DIGIT, candidate)));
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
