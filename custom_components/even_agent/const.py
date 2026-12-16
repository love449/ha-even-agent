"""Constants for Even Agent."""

DOMAIN = "even_agent"

CONF_AGENT_ID = "agent_id"
CONF_LOCAL_FIRST = "local_first"
CONF_RELAY_URL = "relay_url"
CONF_RELAY_SECRET = "relay_secret"
CONF_RELAY_PREFIXES = "relay_prefixes"
CONF_PC_SWITCH = "pc_switch"

DEFAULT_AGENT_ID = "conversation.claude_conversation"
DEFAULT_LOCAL_FIRST = True
DEFAULT_RELAY_PREFIXES = "클로드, claude"
DEFAULT_PC_SWITCH = "switch.linux_pc"
RELAY_TIMEOUT = 46

URL_BASE = "/api/even_agent/v1"
MODEL_ID = "home-assistant"
REQUEST_TIMEOUT = 50
