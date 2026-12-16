# Even Agent

Home Assistant custom integration that lets the Even AI custom agent (Even Realities G2) talk to Home Assistant's conversation agents through an OpenAI-style API.

- `GET /api/even_agent/v1/models`
- `POST /api/even_agent/v1/chat/completions`

Both routes use a Home Assistant long-lived access token as the bearer token. Simple commands are handled by Home Assistant's built-in intents first; everything else goes to the conversation agent you pick (for example Claude). Follow-up context is kept per token.

## Install

Add this repository to the Home Assistant Marketplace as a custom integration repository, download Even Agent, restart Home Assistant, then add the integration under Settings > Devices & services.

In Even AI, set the custom agent URL to `https://<your-ha-host>/api/even_agent/v1/chat/completions` and the token to a long-lived access token.

## Claude on a PC (optional)

Questions that start with a prefix such as "클로드" can go to Claude Code on a PC on the same network instead of Home Assistant. Run the relay in `relay/` on the PC, then fill in the relay URL, secret and the switch that turns the PC on in the integration's options. If the PC can't be reached, Home Assistant turns it on and asks you to try again in a minute.
