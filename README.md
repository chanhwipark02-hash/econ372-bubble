# Does Seeing What Others Expect Pop the Bubble?

ECON 372 (Experimental Economics, Purdue) final project by Lana Braz, Jack Sisson, Prisha Singhal and Chanhwi Park.

An oTree experiment. It runs a Smith, Suchanek and Williams (1988) asset market as a call market and tests whether showing traders the forecasts of others changes the size of price bubbles.

A hosted test version runs at https://econ372-project-2-454228.on.otree.org. That version was ported to oTree 6.1 with the oTree Hub AI builder. This repository is the same experiment (same screens, wording, rules and payments) in standard oTree project format, so it can be run on any computer.

## Design

| Element | Value |
| --- | --- |
| Traders per market | 9 |
| Rounds | 2 practice (unpaid) + 15 paid |
| Dividend per share, each round | 0, 8, 28 or 60 points, equally likely (expected 24) |
| True value shown on screen | 24 x rounds left |
| Starting holdings | 1 share + 945 points, 2 shares + 585, 3 shares + 225 (three traders each) |
| Market | Call market: one clearing price per round |
| Forecast | Each round, the realized value of a share: the dividends it will actually pay from this round to the end |
| Payment | $5 show-up fee + final cash (1 point = 1 cent) + 200 points if the forecast in one random paid round is within 10% of the realized value |
| Timers | Forecast 30 s, information 15 s, orders 60 s, results 20 s |

### Treatments

The treatments differ only in the information box shown after the forecasts.

| Session config | Information box |
| --- | --- |
| `baseline` | Own forecast |
| `consensus` | Own forecast + median forecast of all traders in the market |
| `loudest` | Own forecast + median of the three highest forecasts in the market |

`quicktest_consensus` and `quicktest_loudest` run the same code with 3 traders and no timers, for checking the screens alone.

## Page order

Welcome, Instructions, Comprehension check (5 questions, all must be correct), Practice rounds intro, 2 practice rounds, End of practice, 15 paid rounds, Survey, Payment.

Each round: Step 1 Your forecast, Step 2 Forecast Results, Step 3 Your orders, Step 4 Results.

## Run it

Use Python 3.11 or 3.12 in its own environment.

```
pip install otree
otree devserver
```

Open http://localhost:8000 and click a session config.

## Test it with bots

```
otree test baseline
otree test consensus
otree test loudest
```

The bots play all 17 rounds and check that wrong quiz answers are rejected, each treatment sees only its own information line, shares and cash add up every round, and the realized values and forecast bonus are computed correctly.

## Files

| File | Content |
| --- | --- |
| `settings.py` | The five session configs |
| `market/__init__.py` | All rules: forecasts, call market clearing, dividends, payments, data export |
| `market/*.html` | The screens participants see |
| `market/tests.py` | Bots |

## Data

- Data tab, "market (custom export)": one row per market per paid round with true value, price, volume, dividend, realized value, median forecast, median of the top three forecasts, and the market's RAD and RD (Stöckl, Huber and Kirchler 2010). Rounds without a trade are left out of RAD and RD.
- The standard export has every trader's forecast, orders, trades, cash and shares per round. The rows of the last round also hold the forecast bonus: `bonus_round`, `bonus_forecast`, `bonus_realized_value`, `bonus_won`, `points_total`.

## Market price rule

1. Collect every buy order and sell order for the round.
2. Find the price at which the most shares can trade.
3. If more than one price gives the same number of trades, use the midpoint of those prices.
4. Fill the highest buy prices and the lowest sell prices first. If orders are tied, choose among them at random.
5. All trades in the round happen at this one price.
6. Draw the dividend and pay it on the shares each trader holds after trading.
