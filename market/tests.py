import random

from otree.api import Bot, Submission, SubmissionMustFail, expect

from . import *


class PlayerBot(Bot):
    """Plays the whole experiment with random but valid choices and checks the accounting.
    Run with:  otree test baseline   (or consensus / loudest)"""

    def play_round(self):
        if self.round_number == 1:
            yield Welcome
            yield Instructions
            right = dict(q_value=240, q_end=0, q_price=250, q_forecast=200, q_money=2)
            # every wrong answer must be rejected
            for field, wrong in [('q_value', 360), ('q_end', 24), ('q_price', 300),
                                 ('q_forecast', 0), ('q_money', 3), ('q_money', 4)]:
                yield SubmissionMustFail(Quiz, dict(right, **{field: wrong}))
            yield Quiz, right
            yield PracticeIntro
        if self.round_number == C.PRACTICE_ROUNDS + 1:
            yield StartPaidRounds
            expect(start_holdings(self.player), endowment(self.player))  # holdings were reset

        fv = true_value(self.player)
        yield Forecast, dict(forecast=random.randint(int(fv * 0.6), int(fv * 1.6)))

        # the information box: every treatment sees its own line and not the others'
        html = self.html
        t = treatment(self.player)
        expect('Your forecast:', 'in', html)
        consensus_line = 'The median forecast of all traders in your market:'
        loudest_line = 'The median of the top three highest forecasts in your market:'
        if t == 'consensus':
            expect(consensus_line, 'in', html)
        else:
            expect(consensus_line, 'not in', html)
        if t == 'loudest':
            expect(loudest_line, 'in', html)
        else:
            expect(loudest_line, 'not in', html)
        yield Info

        cash, shares = start_holdings(self.player)
        buy_price = random.randint(max(1, int(fv * 0.6)), int(fv * 1.5) + 1)
        sell_price = buy_price + random.randint(1, 40)
        if shares == 0:
            yield SubmissionMustFail(Order, dict(buy_qty=0, sell_qty=1, sell_price=sell_price))
        yield Order, dict(
            buy_qty=1 if cash >= buy_price else 0,
            buy_price=buy_price,
            sell_qty=1 if shares > 0 else 0,
            sell_price=sell_price,
        )
        yield Results

        # checks done once per market per round
        if self.player.id_in_group == 1:
            players = self.group.get_players()
            forecasts = sorted(p.forecast for p in players)
            expect(self.group.median_forecast, float(statistics.median(forecasts)))
            expect(self.group.top3_median, float(statistics.median(forecasts[-3:])))
            expect(sum(p.shares_end for p in players), sum(endowment(p)[1] for p in players))
            expect(sum(p.bought for p in players), sum(p.sold for p in players))
            expect(min(p.cash_end for p in players), '>=', 0)
            for p in players:
                c0, s0 = start_holdings(p)
                s1 = s0 + p.bought - p.sold
                expect(p.shares_end, s1)
                expect(p.dividend_income, s1 * self.group.dividend)
                expect(p.cash_end, c0 + (p.sold - p.bought) * self.group.price + s1 * self.group.dividend)

        if self.round_number == C.NUM_ROUNDS:
            # realized value and forecast bonus
            paid = [g for g in self.group.in_all_rounds() if g.round_number > C.PRACTICE_ROUNDS]
            for g in paid:
                expect(g.realized_value, sum(h.dividend for h in paid if h.round_number >= g.round_number))
            p = self.player
            then = p.in_round(p.bonus_round + C.PRACTICE_ROUNDS)
            expect(p.bonus_forecast, then.forecast)
            expect(p.bonus_realized_value, then.group.realized_value)
            expect(p.bonus_won, abs(then.forecast - then.group.realized_value) <= 0.10 * then.group.realized_value)
            expect(p.points_total, int(round(p.cash_end + (200 if p.bonus_won else 0))))
            expect(p.payoff, cu(p.points_total))

            yield SubmissionMustFail(Survey, dict(crt_bat=5, crt_widget=5, crt_lake=47))  # required left empty
            # age, gender and major are optional
            yield Survey, dict(crt_bat=5, crt_widget=5, crt_lake=47, risk=5, confidence=5, traded_before=False)
            yield Submission(Final, check_html=False)
