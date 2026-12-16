# Even Agent

Home Assistant custom integration that lets the Even AI custom agent (Even Realities G2) talk to Home Assistant's conversation agents through an OpenAI-style API.

- `GET /api/even_agent/v1/models`
- `POST /api/even_agent/v1/chat/completions`

Both routes use a Home Assistant long-lived access token as the bearer token. Simple commands are handled by Home Assistant's built-in intents first; everything else goes to the conversation agent you pick (for example Claude). Follow-up context is kept per token.

## Install

Add this repository to the Home Assistant Marketplace as a custom integration repository, download Even Agent, restart Home Assistant, then add the integration under Settings > Devices & services.

In Even AI, set the custom agent URL to `https://<your-ha-host>/api/even_agent/v1/chat/completions` and the token to a long-lived access token.
