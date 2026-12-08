from os import environ

# Three treatments = three session configs. The treatment is chosen when a session is created.
# num_demo_participants=9 matches the design (9 traders per market).
# The "quick test" configs run the same code with 3 traders and no timers, for checking screens alone.
SESSION_CONFIGS = [
    dict(name='baseline', display_name='Market: Baseline (own forecast only)',
         app_sequence=['market'], num_demo_participants=9, treatment='baseline'),
    dict(name='consensus', display_name='Market: Consensus (median of all forecasts)',
         app_sequence=['market'], num_demo_participants=9, treatment='consensus'),
    dict(name='loudest', display_name='Market: Loudest Voices (median of the three highest forecasts)',
         app_sequence=['market'], num_demo_participants=9, treatment='loudest'),
    dict(name='quicktest_consensus', display_name='Quick test: Consensus, 3 traders, no timers',
         app_sequence=['market'], num_demo_participants=3, treatment='consensus', use_timers=False),
    dict(name='quicktest_loudest', display_name='Quick test: Loudest Voices, 3 traders, no timers',
         app_sequence=['market'], num_demo_participants=3, treatment='loudest', use_timers=False),
]

# 1 point = 1 cent, as in Smith, Suchanek & Williams (1988). Show-up fee: $5.
SESSION_CONFIG_DEFAULTS = dict(
    real_world_currency_per_point=0.01,
    participation_fee=5.00,
    treatment='baseline',
    use_timers=True,
    doc="",
)

PARTICIPANT_FIELDS = []
SESSION_FIELDS = []

LANGUAGE_CODE = 'en'
REAL_WORLD_CURRENCY_CODE = 'USD'
USE_POINTS = True

ADMIN_USERNAME = 'admin'
ADMIN_PASSWORD = environ.get('OTREE_ADMIN_PASSWORD')

DEMO_PAGE_INTRO_HTML = """
ECON 372 final project: Does seeing what others expect pop the bubble?
An SSW (1988) asset market run as a call market, with three information treatments.
"""

SECRET_KEY = environ.get('OTREE_SECRET_KEY', 'econ372-class-project')
