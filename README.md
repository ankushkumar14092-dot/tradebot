# muniQuant daily bot - 2026-12-25 (folder `muniquant_qualifier_history 7` = the **practice** challenge archive, unscored)

**Status: research complete, bot built and tested offline (69 tests pass). NOT deployed, NOT connected to any server.** Start with `research/FINAL_RECOMMENDATION.md`.

## Layout
```
research/   reports (DATA_AUDIT, DATA_QUALITY_REPORT, DATA_SCHEMA, COMPETITION_RULES_AUDIT, NEWS_ANALYSIS, PRICE_ANALYSIS, STRATEGY_HYPOTHESES,
            BACKTEST_METHODOLOGY, WALK_FORWARD_RESULTS, ROBUSTNESS_REPORT, OVERFITTING_AUDIT, FINAL_RECOMMENDATION) + all research code
charts/     21 PNG charts + CHARTS_README.md
results/    STRATEGY_COMPARISON.csv FOLD_RESULTS.csv TRADE_LOG.csv REJECTED_STRATEGIES.csv EXPERIMENT_LOG.csv (+ ROBUSTNESS_FINAL, FINAL_CANDIDATE_BLOCKS, scan outputs)
bot/        main.py strategy.py news_processor.py risk_manager.py execution.py config.py replay.py requirements.txt
tests/      69 pytest tests (unit, execution, replay, risk, real-client compatibility)
```
The original CSVs/guide/client in the parent folder were never modified.

## Architecture (event driven, strategy separate from execution)
`main.Bot.handle(msg)` is the single entry for snapshot/tick/finished messages (live feed and replay use the same path).
1. **Data intake** `main.py`: validates `step`, clock (`qualifier.bar` vs the calendar derived from `session_start_date`), price; ignores duplicates and recovered ticks (never trades on them).
2. **News** `news_processor.py`: validates, de-duplicates, builds a per-bar digest (signal hit / conflict / batch complete).
3. **Strategy** `strategy.py`: pure and deterministic. `InventoriesFlip.on_tick` -> `Decision(target_fraction)` or `None`.
4. **Risk** `risk_manager.py`: lot sizing under all official limits, drawdown halt, action-rate limiter.
5. **Execution** `execution.py`: only `client.order(side, qty)` (<= 5 lots) and `client.account()`; bot-level lots (`account()['bot']`); no blind re-send after an unknown outcome; 429/422 handling; no blocking sleeps.
6. **Evaluation**: JSONL log in `bot/logs/` (decisions, targets, orders, refusals, reconciliations), crash-safe `state.json` (drawdown peak, halt flag), stats printed at the end.
All numbers live in `bot/config.py` (official rules vs research values vs safety settings are labelled).

## Run (offline, safe)
```bash
cd muniquant_daily/2026-12-25
/opt/anaconda3/bin/python3 -m pytest tests -q                  # 69 tests
/opt/anaconda3/bin/python3 bot/main.py --replay --start-day 1396 --days 170   # replay the last 170 history days through the bot
```
Replay of days 1396-1565 (lightly contaminated holdout): net +17.0 %, Sharpe 3.0, max DD 5.5 %, 89 completed trades, 534 clips, 0 rate-limit hits, flat at the end.

## Going live - ONLY after your explicit approval
1. Python with `httpx` and `websockets>=13` (`/opt/anaconda3/bin/python3` has them; the Homebrew python3 does not: `pip install -r bot/requirements.txt`).
2. In the trading screen: **My bots** -> create a **dedicated** bot -> copy its key. Run exactly one bot on the account (the bot refuses to trade if the team position differs from its own).
3. `export MUNIQUANT_BOT_KEY=<key>` then
   `python3 bot/main.py --live --server https://qualifier.muniquant.org --i-have-approval`
   (no key on the command line, never commit it). Without `--i-have-approval` it refuses.
4. Check at the first 19:00 tick: the log must show a `decision` event with `n_pre >= 1`. If you only see no decisions, the news timing assumption is wrong -> stop and ask the organisers.
5. The session start date is configured as 2026-12-16 (next trading day after the history). A mismatching live clock aborts and flattens (`CLOCK_MISMATCH`).
6. Stop with Ctrl+C and verify the bot's position in **My bots**.

## Known limitations
Not tested against the real server (news delivery timing, latency, forced end-of-session close); the first entry is one bar late; evidence for the edge is statistically marginal (see OVERFITTING_AUDIT); the strategy is always invested (long or short) except the final 3 bars; the 25 % drawdown halt is read once per decision (daily).
