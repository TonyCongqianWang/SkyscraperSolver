"""Generated from config/parameters.toml by skyscraper_tools.parameters; do not edit.

Read it through skyscraper_native.param_metadata.
"""

FIELDS = ('name', 'member', 'type', 'default', 'tuning_default', 'min', 'max',
          'scale', 'perturb', 'frozen', 'group')

PARAMETERS = (
    ('SEL_OPEN_WEIGHT_LE7', 'sel_open_weight_le7', 'double', 12.0, None, 0.0, 40.0, 'linear', 0.1, False, '7'),
    ('SEL_OPEN_WEIGHT_S8', 'sel_open_weight_s8', 'double', 12.0, None, 0.0, 40.0, 'linear', 0.1, False, '8'),
    ('SEL_OPEN_WEIGHT_S9', 'sel_open_weight_s9', 'double', 12.0, None, 0.0, 40.0, 'linear', 0.1, False, '9'),
    ('SEL_FAILURE_WEIGHT', 'sel_failure_weight', 'double', 1.0, None, 0.0, 10.0, 'linear', 0.1, False, 'all'),
)

CONSTRAINTS = (
)
