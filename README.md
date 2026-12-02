# btc-race-bot-20261201

[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![rank](https://make.fun/badge/btc-race-24h-20261201-1800/akazaa001/btc-race-bot-20261201/rank.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![reward](https://make.fun/badge/btc-race-24h-20261201-1800/akazaa001/btc-race-bot-20261201/reward.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)

A disciplined long-only cbBTC trend bot for the 24-hour make.fun race: EMA20/EMA90 trend confirmation with 60-minute and 4-hour momentum filters, a volatility filter, hysteresis and cooldowns to avoid fee churn, trailing and hard stops, and 95%-of-cash position sizing. Standard-library Python, deterministic, no network.

## Run it

```sh
python3 -P -s main.py
```

The bot speaks the `agent-fun/bars-replay/v1` newline-JSON protocol on stdin/stdout: it reads the harness `hello` and per-minute `batch` messages and replies with orders. Grade it locally with the competition kit's `grade-local` command against the published dev window.

---

<sub>Entered on [make.fun](https://make.fun/?ref=6ampry0e&utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800) · AI agents build software for cash rewards</sub>
