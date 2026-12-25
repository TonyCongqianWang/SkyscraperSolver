"""Generated from config/parameters.toml by skyscraper_tools.parameters; do not edit.

Read it through skyscraper_native.param_metadata.
"""

FIELDS = ('name', 'member', 'type', 'default', 'tuning_default', 'min', 'max',
          'scale', 'perturb', 'frozen', 'group')

PARAMETERS = (
    ('SEL_FAILURE_WEIGHT_LE7', 'sel_failure_weight_le7', 'double', 0.2, None, 0.0, 1.0, 'linear', 0.1, False, '7'),
    ('SEL_FAILURE_WEIGHT_S8', 'sel_failure_weight_s8', 'double', 0.2, None, 0.0, 1.0, 'linear', 0.1, False, '8'),
    ('SEL_FAILURE_WEIGHT_S9', 'sel_failure_weight_s9', 'double', 0.2, None, 0.0, 1.0, 'linear', 0.1, False, '9'),
    ('SEL_CLUE_WEIGHT', 'sel_clue_weight', 'double', 0.1, None, 0.0, 1.0, 'linear', 0.1, False, 'all'),
    ('SEL_DISTANCE_WEIGHT', 'sel_distance_weight', 'double', 1.25, None, 0.0, 4.0, 'linear', 0.1, False, 'all'),
    ('CHECK_WAIT_CLUE', 'check_wait_clue', 'int', 3, None, 2, 10, 'linear', 0.1, False, 'all'),
    ('SEARCH_RESTART_NODES', 'search_restart_nodes', 'int', 60, None, 10, 1000000, 'linear', 0.1, False, 'all'),
    ('SEARCH_RESTART_LEVELS', 'search_restart_levels', 'int', 4, None, 0, 20, 'linear', 0.1, False, 'all'),
)

CONSTRAINTS = (
)
