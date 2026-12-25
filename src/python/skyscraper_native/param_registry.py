"""Generated from config/parameters.toml by skyscraper_tools.parameters; do not edit.

Read it through skyscraper_native.param_metadata.
"""

FIELDS = ('name', 'member', 'type', 'default', 'tuning_default', 'min', 'max',
          'scale', 'perturb', 'frozen', 'group')

PARAMETERS = (
    ('SEL_CANDIDATE_WEIGHT_LE7', 'sel_candidate_weight_le7', 'double', 1.4, None, 0.0, 2.0, 'linear', 0.1, False, '7'),
    ('SEL_CANDIDATE_WEIGHT_S8', 'sel_candidate_weight_s8', 'double', 1.4, None, 0.0, 2.0, 'linear', 0.1, False, '8'),
    ('SEL_CANDIDATE_WEIGHT_S9', 'sel_candidate_weight_s9', 'double', 1.4, None, 0.0, 2.0, 'linear', 0.1, False, '9'),
    ('SEL_FAILURE_WEIGHT', 'sel_failure_weight', 'double', 1.0, None, 0.0, 1.5, 'linear', 0.1, False, 'all'),
)

CONSTRAINTS = (
)
