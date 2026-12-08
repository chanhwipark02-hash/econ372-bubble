import random
import statistics

from otree.api import *

doc = """
Does seeing what others expect pop the bubble?

A Smith, Suchanek & Williams (1988) asset market, run as a call market.
Every round each trader (1) forecasts the realized value of a share (the dividends it will
actually pay from this round to the end), (2) sees an information screen,
(3) submits a buy and/or a sell order, (4) sees the results.
Only the information screen differs between treatments:
  baseline  - own forecast only
  consensus - own forecast + median forecast of all traders in the market
  loudest   - own forecast + median of the three highest forecasts in the market
The treatment is set in settings.py (session config key 'treatment').
"""


class C(BaseConstants):
    NAME_IN_URL = 'market'
    PLAYERS_PER_GROUP = None  # everyone in the session is one market (design: 9 traders)
    PRACTICE_ROUNDS = 2       # unpaid
    PAID_ROUNDS = 15
    NUM_ROUNDS = PRACTICE_ROUNDS + PAID_ROUNDS

    DIVIDENDS = [0, 8, 28, 60]   # each equally likely
    EXPECTED_DIVIDEND = 24
    # (shares, cash) by endowment type; expected wealth is 1,305 points for every type
    ENDOWMENTS = [(1, 945), (2, 585), (3, 225)]

    FORECAST_BONUS = 200       # points (= $2)
    FORECAST_TOLERANCE = 0.10  # within 10% of the realized value

    FORECAST_SECONDS = 30
    INFO_SECONDS = 15
    ORDER_SECONDS = 60
    RESULTS_SECONDS = 20


class Subsession(BaseSubsession):
    pass


class Group(BaseGroup):
    had_trade = models.BooleanField(initial=False)
    price = models.FloatField(initial=0)       # market price this round (0 if no trade)
    volume = models.IntegerField(initial=0)    # shares traded
    dividend = models.IntegerField(initial=0)  # dividend per share this round
    median_forecast = models.FloatField(initial=0)      # shown in the consensus treatment
    top3_median = models.FloatField(initial=0)          # shown in the loudest treatment
    top_forecasts = models.StringField(initial='')      # e.g. "350, 300, 260" (data only)
    all_forecasts = models.StringField(initial='')      # sorted (data only)
    # sum of the dividends actually drawn from this round to the last paid round
    # (filled in for the paid rounds once the last round is over)
    realized_value = models.IntegerField(initial=0)


class Player(BasePlayer):
    # ---- decisions every round ----
    forecast = models.IntegerField(
        min=0, max=2000, label='I think the realized value of the asset will be:'
    )
    forecast_timed_out = models.BooleanField(initial=False)
    buy_qty = models.IntegerField(min=0, initial=0, label='Buy: up to how many shares?')
    buy_price = models.IntegerField(
        min=1, max=2000, blank=True, label='Buy: the most you are willing to pay per share'
    )
    sell_qty = models.IntegerField(min=0, initial=0, label='Sell: up to how many shares?')
    sell_price = models.IntegerField(
        min=1, max=2000, blank=True, label='Sell: the least you are willing to accept per share'
    )

    # ---- results every round ----
    bought = models.IntegerField(initial=0)
    sold = models.IntegerField(initial=0)
    dividend_income = models.IntegerField(initial=0)
    cash_end = models.FloatField(initial=0)
    shares_end = models.IntegerField(initial=0)

    # ---- payment (filled in the last round) ----
    bonus_round = models.IntegerField(initial=0)      # paid round drawn for the forecast bonus
    bonus_forecast = models.IntegerField(initial=0)   # the forecast made in that round
    bonus_realized_value = models.IntegerField(initial=0)  # realized value from that round on
    bonus_won = models.BooleanField(initial=False)
    points_total = models.IntegerField(initial=0)     # final cash + forecast bonus, in points

    # ---- comprehension quiz (round 1) ----
    q_value = models.IntegerField(
        label='If there are 10 rounds remaining in the session, what is the expected value '
              'of the asset in points?'
    )
    q_end = models.IntegerField(
        label='After the final round, how many points is one share of an asset worth?'
    )
    q_price = models.IntegerField(
        label='You submit an order to "buy 2 shares at equal or lesser than 300 points each." '
              'The market price this round turns out to be 250 points, how many points will '
              'you pay per share?'
    )
    q_forecast = models.IntegerField(
        label='In the paid round chosen for the bonus, your forecast is 200. The dividends one '
              'share actually paid from that round to the end add up to 210. How many bonus '
              'points do you earn?'
    )
    q_money = models.IntegerField(
        choices=[
            [1, 'Your shares'],
            [2, 'Your cash at the end of the last round + the show up fee + any forecast bonus'],
            [3, 'Your cash + shares'],
            [4, 'Your cash + shares + the show up fee'],
        ],
        widget=widgets.RadioSelect,
        label='You will be paid according to ___ at the end of the experiment?',
    )

    # ---- survey (last round) ----
    crt_bat = models.IntegerField(
        label='A bat and a ball cost 110 cents in total. The bat costs 100 cents more than the ball. '
              'How many cents does the ball cost?*'
    )
    crt_widget = models.IntegerField(
        label='If it takes 5 machines 5 minutes to make 5 widgets, how many minutes would it take '
              '100 machines to make 100 widgets?*'
    )
    crt_lake = models.IntegerField(
        label='In a lake there is a patch of lily pads. Every day the patch doubles in size. '
              'If it takes 48 days for the patch to cover the entire lake, how many days would it '
              'take to cover half of the lake?*'
    )
    risk = models.IntegerField(
        choices=list(range(0, 11)), widget=widgets.RadioSelectHorizontal,
        label='How willing are you to take risks in general?* (0 = not at all, 10 = very willing)',
    )
    confidence = models.IntegerField(
        choices=list(range(0, 11)), widget=widgets.RadioSelectHorizontal,
        label='How confident are you that you understood how the fundamental value would move?* '
              '(0 = not at all, 10 = completely)',
    )
    # age, gender and major are optional
    age = models.IntegerField(min=18, max=99, blank=True, label='Your age')
    gender = models.StringField(
        choices=['Female', 'Male', 'Other', 'Prefer not to say'], blank=True, label='Your gender'
    )
    major = models.StringField(blank=True, label='Your major')
    traded_before = models.BooleanField(
        label='Have you ever traded stocks, ETFs or crypto with your own money?*'
    )


# =====================================================================
# Helper functions
# =====================================================================

def is_practice(player_or_group):
    return player_or_group.round_number <= C.PRACTICE_ROUNDS


def period(obj):
    """Period shown to participants: practice 1-2, then paid rounds 1-15."""
    if obj.round_number <= C.PRACTICE_ROUNDS:
        return obj.round_number
    return obj.round_number - C.PRACTICE_ROUNDS


def true_value(obj):
    """24 points x rounds left (including this one). Practice rounds mimic rounds 1 and 2."""
    return C.EXPECTED_DIVIDEND * (C.PAID_ROUNDS - period(obj) + 1)


def endowment(player):
    shares, cash = C.ENDOWMENTS[(player.id_in_group - 1) % len(C.ENDOWMENTS)]
    return cash, shares


def start_holdings(player):
    """Cash and shares at the start of this round.
    Holdings reset to the endowment at practice round 1 and at paid round 1."""
    r = player.round_number
    if r == 1 or r == C.PRACTICE_ROUNDS + 1:
        return endowment(player)
    prev = player.in_round(r - 1)
    return prev.cash_end, prev.shares_end


def fmt(x):
    """Show 250.0 as 250 and 252.5 as 252.5."""
    return int(x) if float(x).is_integer() else round(x, 2)


def use_timers(player):
    return player.session.config.get('use_timers', True)


def treatment(obj):
    return obj.session.config.get('treatment', 'baseline')


def header_vars(player):
    cash, shares = start_holdings(player)
    return dict(
        practice=is_practice(player),
        period=period(player),
        paid_rounds=C.PAID_ROUNDS,
        rounds_left=C.PAID_ROUNDS - period(player) + 1,
        true_value=true_value(player),
        cash=fmt(cash),
        shares=shares,
    )


# ---------------------------------------------------------------------
# Forecast summary (computed once all forecasts are in)
# ---------------------------------------------------------------------

def summarize_forecasts(group):
    forecasts = sorted(p.forecast for p in group.get_players())
    group.median_forecast = float(statistics.median(forecasts))
    top = sorted(forecasts, reverse=True)[:3]
    group.top3_median = float(statistics.median(top))
    group.top_forecasts = ', '.join(str(f) for f in top)
    group.all_forecasts = ', '.join(str(f) for f in forecasts)


# ---------------------------------------------------------------------
# Call market
# ---------------------------------------------------------------------

def clear_call_market(buy_orders, sell_orders, rng=random):
    """Single-price call market.

    buy_orders / sell_orders: lists of (trader_id, quantity, limit_price).
    Returns (price, volume, bought, sold) where bought/sold map trader_id -> units.

    1. Try every submitted limit price as the market price.
    2. At each price count the shares wanted (buy limits >= price) and offered (sell limits <= price).
    3. Pick the price where the most shares trade; if several tie, take the midpoint of the
       lowest and highest tied price.
    4. Fill the highest buy limits and lowest sell limits first; ties at the cutoff are broken
       at random, one share at a time.
    """
    buy_orders = [o for o in buy_orders if o[1] > 0]
    sell_orders = [o for o in sell_orders if o[1] > 0]
    candidates = sorted({o[2] for o in buy_orders} | {o[2] for o in sell_orders})

    def demand(p):
        return sum(q for _, q, lim in buy_orders if lim >= p)

    def supply(p):
        return sum(q for _, q, lim in sell_orders if lim <= p)

    best_volume, best_prices = 0, []
    for p in candidates:
        v = min(demand(p), supply(p))
        if v > best_volume:
            best_volume, best_prices = v, [p]
        elif v == best_volume and v > 0:
            best_prices.append(p)

    if best_volume == 0:
        return None, 0, {}, {}

    price = (min(best_prices) + max(best_prices)) / 2

    # one entry per share, with a random tie-breaker
    buy_units = [(-lim, rng.random(), tid) for tid, q, lim in buy_orders if lim >= price for _ in range(q)]
    sell_units = [(lim, rng.random(), tid) for tid, q, lim in sell_orders if lim <= price for _ in range(q)]
    buy_units.sort()
    sell_units.sort()
    volume = min(best_volume, len(buy_units), len(sell_units))

    bought, sold = {}, {}
    for _, _, tid in buy_units[:volume]:
        bought[tid] = bought.get(tid, 0) + 1
    for _, _, tid in sell_units[:volume]:
        sold[tid] = sold.get(tid, 0) + 1
    return price, volume, bought, sold


def run_market(group):
    players = group.get_players()
    buy_orders = [
        (p.id_in_group, p.buy_qty, p.field_maybe_none('buy_price'))
        for p in players if p.buy_qty > 0 and p.field_maybe_none('buy_price') is not None
    ]
    sell_orders = [
        (p.id_in_group, p.sell_qty, p.field_maybe_none('sell_price'))
        for p in players if p.sell_qty > 0 and p.field_maybe_none('sell_price') is not None
    ]
    price, volume, bought, sold = clear_call_market(buy_orders, sell_orders)

    group.had_trade = price is not None
    group.price = float(price) if price is not None else 0.0
    group.volume = volume
    group.dividend = random.choice(C.DIVIDENDS)

    for p in players:
        cash, shares = start_holdings(p)
        p.bought = bought.get(p.id_in_group, 0)
        p.sold = sold.get(p.id_in_group, 0)
        cash += (p.sold - p.bought) * group.price
        shares += p.bought - p.sold
        p.dividend_income = shares * group.dividend   # dividend is paid on shares held after trading
        p.cash_end = cash + p.dividend_income
        p.shares_end = shares

    if group.round_number == C.NUM_ROUNDS:
        set_realized_values(group)
        set_payoffs(group)


def set_realized_values(group):
    """Realized value of a share in a paid round = the dividends actually drawn from that
    round to the last paid round. It is the same number for every trader in the market."""
    paid = [g for g in group.in_all_rounds() if g.round_number > C.PRACTICE_ROUNDS]
    for g in paid:
        g.realized_value = sum(h.dividend for h in paid if h.round_number >= g.round_number)


def forecast_wins_bonus(forecast, realized_value):
    """True if the forecast is within 10% of the realized value."""
    return abs(forecast - realized_value) <= C.FORECAST_TOLERANCE * realized_value


def set_payoffs(group):
    """Final cash (1 point = 1 cent) + forecast bonus for one randomly drawn paid round."""
    for p in group.get_players():
        paid_round = random.randint(C.PRACTICE_ROUNDS + 1, C.NUM_ROUNDS)
        then = p.in_round(paid_round)
        realized = then.group.realized_value
        won = forecast_wins_bonus(then.forecast, realized)
        p.bonus_round = paid_round - C.PRACTICE_ROUNDS
        p.bonus_forecast = then.forecast
        p.bonus_realized_value = realized
        p.bonus_won = bool(won)
        p.points_total = int(round(p.cash_end + (C.FORECAST_BONUS if won else 0)))
        p.payoff = cu(p.points_total)


def rad(group_in_last_round):
    """Relative absolute deviation over the paid rounds (Stockl, Huber & Kirchler 2010).
    Rounds without a trade are left out of the average."""
    rounds = [g for g in group_in_last_round.in_all_rounds() if g.round_number > C.PRACTICE_ROUNDS]
    traded = [g for g in rounds if g.had_trade]
    if not traded:
        return None, None
    mean_fv = statistics.mean(true_value(g) for g in rounds)
    rad_value = statistics.mean(abs(g.price - true_value(g)) for g in traded) / mean_fv
    rd_value = statistics.mean(g.price - true_value(g) for g in traded) / mean_fv
    return round(rad_value, 4), round(rd_value, 4)


# =====================================================================
# Pages
# =====================================================================

class Welcome(Page):
    @staticmethod
    def is_displayed(player):
        return player.round_number == 1


class Instructions(Page):
    @staticmethod
    def is_displayed(player):
        return player.round_number == 1

    @staticmethod
    def vars_for_template(player):
        return dict(
            treatment=treatment(player),
            show_up_fee='${:.2f}'.format(player.session.config['participation_fee']),
        )


class Quiz(Page):
    form_model = 'player'
    form_fields = ['q_value', 'q_end', 'q_price', 'q_forecast', 'q_money']

    @staticmethod
    def is_displayed(player):
        return player.round_number == 1

    @staticmethod
    def error_message(player, values):
        answers = dict(q_value=240, q_end=0, q_price=250, q_forecast=C.FORECAST_BONUS, q_money=2)
        feedback = dict(
            q_value='Incorrect, the expected value of each share is (rounds remaining) * (24 points).',
            q_end='Incorrect, after the final round a share has no remaining value.',
            q_price='Incorrect, everyone trades at the single market price during a round, this is '
                    'calculated according to the rules stated on the previous page.',
            q_forecast='Incorrect. The bonus is 200 points when your forecast is within 10% of the '
                       'dividends actually paid from that round to the end. 10% of 210 is 21, and '
                       '200 is only 10 away.',
            q_money='Incorrect, shares are worth nothing after the final round. Only cash + '
                    'show-up fees + any forecast bonus are paid out.',
        )
        wrong = {k: feedback[k] for k in answers if values[k] != answers[k]}
        return wrong or None


class PracticeIntro(Page):
    """Shown once, after the quiz and before practice round 1."""

    @staticmethod
    def is_displayed(player):
        return player.round_number == 1


class StartPaidRounds(Page):
    """Shown once, between the practice rounds and the paid rounds."""

    @staticmethod
    def is_displayed(player):
        return player.round_number == C.PRACTICE_ROUNDS + 1

    @staticmethod
    def vars_for_template(player):
        cash, shares = endowment(player)
        return dict(cash=cash, shares=shares, paid_rounds=C.PAID_ROUNDS)


class Forecast(Page):
    form_model = 'player'
    form_fields = ['forecast']

    @staticmethod
    def get_timeout_seconds(player):
        return C.FORECAST_SECONDS if use_timers(player) else None

    @staticmethod
    def vars_for_template(player):
        return header_vars(player)

    @staticmethod
    def before_next_page(player, timeout_happened):
        if timeout_happened:
            # no forecast entered in time: record the true value and flag it
            player.forecast = true_value(player)
            player.forecast_timed_out = True


class ForecastWait(WaitPage):
    body_text = 'Waiting for the other traders to enter their forecasts.'
    after_all_players_arrive = summarize_forecasts


class Info(Page):
    """The only page that differs between treatments."""

    @staticmethod
    def get_timeout_seconds(player):
        return C.INFO_SECONDS if use_timers(player) else None

    @staticmethod
    def vars_for_template(player):
        return dict(info_vars(player), **header_vars(player))


def info_vars(player):
    group = player.group
    return dict(
        treatment=treatment(player),
        own_forecast=player.forecast,
        median_forecast=fmt(group.median_forecast),
        top3_median=fmt(group.top3_median),
    )


class Order(Page):
    form_model = 'player'
    form_fields = ['buy_qty', 'buy_price', 'sell_qty', 'sell_price']

    @staticmethod
    def get_timeout_seconds(player):
        return C.ORDER_SECONDS if use_timers(player) else None

    @staticmethod
    def vars_for_template(player):
        return dict(info_vars(player), **header_vars(player))

    @staticmethod
    def error_message(player, values):
        cash, shares = start_holdings(player)
        errors = {}
        if values['buy_qty'] > 0:
            if values['buy_price'] is None:
                errors['buy_price'] = 'Enter the most you are willing to pay per share, or set the quantity to 0.'
            elif values['buy_qty'] * values['buy_price'] > cash:
                errors['buy_qty'] = (
                    f'You cannot afford this. {values["buy_qty"]} x {values["buy_price"]} = '
                    f'{values["buy_qty"] * values["buy_price"]} points, but you have {fmt(cash)}.'
                )
        if values['sell_qty'] > 0:
            if values['sell_price'] is None:
                errors['sell_price'] = 'Enter the least you are willing to accept per share, or set the quantity to 0.'
            elif values['sell_qty'] > shares:
                errors['sell_qty'] = f'You only have {shares} share(s).'
        if (
            not errors and values['buy_qty'] > 0 and values['sell_qty'] > 0
            and values['buy_price'] >= values['sell_price']
        ):
            errors['buy_price'] = 'Your buy price must be lower than your sell price.'
        return errors or None

    @staticmethod
    def before_next_page(player, timeout_happened):
        if timeout_happened:
            # no order entered in time = no order this round
            player.buy_qty = 0
            player.sell_qty = 0


class MarketWait(WaitPage):
    body_text = 'Waiting for the other traders to submit their orders.'
    after_all_players_arrive = run_market


class Results(Page):
    @staticmethod
    def get_timeout_seconds(player):
        return C.RESULTS_SECONDS if use_timers(player) else None

    @staticmethod
    def vars_for_template(player):
        group = player.group
        history = []
        for g in group.in_all_rounds():
            if is_practice(g) != is_practice(group):
                continue  # practice history is not shown in paid rounds and vice versa
            history.append(dict(
                period=period(g),
                value=true_value(g),
                price=fmt(g.price) if g.had_trade else 'no trade',
                volume=g.volume,
                dividend=g.dividend,
            ))
        return dict(
            header_vars(player),
            had_trade=group.had_trade,
            price=fmt(group.price),
            volume=group.volume,
            dividend=group.dividend,
            bought=player.bought,
            sold=player.sold,
            dividend_income=player.dividend_income,
            cash_end=fmt(player.cash_end),
            shares_end=player.shares_end,
            forecast=player.forecast,
            history=history,
        )


class Survey(Page):
    form_model = 'player'
    form_fields = [
        'crt_bat', 'crt_widget', 'crt_lake', 'risk', 'confidence',
        'age', 'gender', 'major', 'traded_before',
    ]

    @staticmethod
    def is_displayed(player):
        return player.round_number == C.NUM_ROUNDS


class Final(Page):
    @staticmethod
    def is_displayed(player):
        return player.round_number == C.NUM_ROUNDS

    @staticmethod
    def vars_for_template(player):
        participant = player.participant
        return dict(
            cash_end=fmt(player.cash_end),
            bonus_round=player.bonus_round,
            bonus_forecast=player.bonus_forecast,
            bonus_realized_value=player.bonus_realized_value,
            bonus_won=player.bonus_won,
            bonus_points=C.FORECAST_BONUS if player.bonus_won else 0,
            payoff_points=player.points_total,
            payoff_money=participant.payoff.to_real_world_currency(player.session),
            show_up_fee='${:.2f}'.format(player.session.config['participation_fee']),
            total=participant.payoff_plus_participation_fee(),
        )


page_sequence = [
    Welcome, Instructions, Quiz, PracticeIntro, StartPaidRounds,
    Forecast, ForecastWait, Info, Order, MarketWait, Results,
    Survey, Final,
]


# =====================================================================
# Data export: one row per market per paid round, plus the market's RAD and RD
# (Data tab -> "market (custom export)"). The forecast bonus of each participant
# (bonus_round, bonus_forecast, bonus_realized_value, bonus_won, points_total) is in the
# standard per-app export, in the rows of the last round.
# =====================================================================

def custom_export(players):
    yield [
        'session', 'treatment', 'market_id', 'period', 'true_value', 'price', 'had_trade',
        'volume', 'dividend', 'realized_value', 'median_forecast', 'top3_median',
        'forecasts', 'top_forecasts',
        'market_RAD', 'market_RD',
    ]
    seen = set()
    for p in players:
        g = p.group
        key = (p.session.code, g.id_in_subsession, g.round_number)
        if key in seen or g.round_number <= C.PRACTICE_ROUNDS:
            continue
        seen.add(key)
        last = g.in_round(C.NUM_ROUNDS)
        rad_value, rd_value = rad(last)
        yield [
            p.session.code, treatment(p), g.id_in_subsession, period(g), true_value(g),
            g.price if g.had_trade else '', g.had_trade, g.volume, g.dividend,
            g.realized_value, g.median_forecast, g.top3_median,
            g.all_forecasts, g.top_forecasts, rad_value, rd_value,
        ]
