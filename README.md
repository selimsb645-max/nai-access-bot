# NAI Access Bot

Telegram bot **@NAI_AccessBot** — issues the 5-minute access codes the FF bots ask for.

Stateless: the code proves itself.

```
NAI-<tgid base36>-<expiry base36>-<sig8>
sig = HMAC-SHA256(SECRET, "<tgid36>.<exp36>")[:8].upper()
```

`fb/access.py verify_signed()` checks this offline and welds the code to the first
phone that types it, so no database is needed here.

## Secrets
- `TELEGRAM_BOT_TOKEN_6` — the bot token from @BotFather
- `NAI_SIGN_SECRET` — must equal `SIGN_SECRET` in `access.py`
- `NAI_OWNER_TG_ID` — owner's Telegram id for `/admin`

## Run
Actions workflow `NAI Access Bot (24/7)` self-redispatches inside the 6h job cap.
The bot deletes any stale webhook on startup, so polling takes over automatically.
