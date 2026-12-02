
## Production modes and safety

- `synthetic-video-smoke.yml` is **synthetic-only**: a short 45-second, 15-fps QA render with `--mode synthetic --no-tts`. It does not call live content-generation or TTS providers. Its MP4 is a test artifact, not a publishable episode. OpsHub's dashboard test action triggers this workflow through `opshub.synthetic_smoke`.
- The legacy series workflow `produce.yml` is gated by the repository variable `PRODUCTION_ENABLED=true`. Its daily schedule and OpsHub production dispatch remain held while that variable is unset.
- `phase3-production.yml` is a separate manual workflow and defaults to synthetic mode. A live run requires an explicit `synthetic=false` selection and `PHASE3_LIVE_PRODUCTION_ENABLED=true`; the synthetic smoke workflow cannot be switched into live mode.
- The native stick-figure renderer in `shared/production/stickman.py` is the canonical Deep History visual direction. Keep it separate from the legacy image/narration renderer.
- This repository does not publish to social platforms. OpsHub's publishing queue is request-only; direct/public uploads remain disabled.

## Creative direction

See [Deep History Stickman Direction & Acceptance](docs/creative-direction/DEEP_HISTORY_STICKMAN_GUIDE.md) for the visual consistency, pacing, audio, licensing and review contract.

## OpsHub

One shared module, `hub.py`, feeds and is triggered by OpsHub in every studio.

**Feed.** `content.episode_ready`, `content.series_state` and
`content.series_finished` are POSTed to `$HUB_URL/ingest` (`schema_version: 1`),
signed with `x-hub-signature-256` using `HUB_WEBHOOK_SECRET`. If the hub only
exposes the older unsigned route, the same event is retried against
`$OPSHUB_URL/emit`, so both hub generations keep working. Emitting is never
fatal: a broken hub cannot kill a render.

**Trigger.** `repository_dispatch` with type `opshub.produce` (or `opshub.run`).
OpsHub sends it with any token that has `contents: write` here. The
`client_payload` supports:

| key | meaning |
|---|---|
| `topic` | free-text brief for the next episode (`new_series` ignores it for a fresh arc) |
| `new_series` | `true` starts a brand-new arc instead of continuing the current one |
| `max_episodes` | override how long the arc runs |
| `reason` | free text, echoed into the run log |

Telegram needs no new bot: the same `TELEGRAM_BOT_TOKEN` works everywhere, only
`TELEGRAM_CHAT_ID` changes per studio.

```bash
curl -X POST https://api.github.com/repos/<owner>/<repo>/dispatches \
  -H "Authorization: Bearer $OPSHUB_GITHUB_TOKEN" \
  -H "Accept: application/vnd.github+json" \
  -d '{"event_type":"opshub.produce","client_payload":{"topic":"","new_series":false,"reason":"opshub nightly"}}'
```
