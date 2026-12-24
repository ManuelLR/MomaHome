# Home Automation (things)

The heart of all home automation is [Home Assistant](https://github.com/home-assistant/home-assistant) platform.


## Home Assitant

Configuration is arranged in packages of different functionalities located in [`home_assistant-config/packages`](home_assistant-config/packages/) folder.
The configuration located in these packages are translated and linked into a usable configuration by [Home Assistant](https://github.com/home-assistant/home-assistant) through [HA_generate_real_config.sh](scripts/HA_generate_real_config.sh) script.

To check configuration syntax, you can execute the next command:
```bash
hass -c home_assistant-config/ --script check_config [--info <section_to_show>]
# or
docker run -it -v $PWD/home_automation/home_assistant/config/:/config/:ro homeassistant/home-assistant:2024.3.3 hass -c /config/ --script check_config  [--info <section_to_show>]
```


### Watchman (missing entities and actions)

[Watchman](https://github.com/dummylabs/thewatchman) is installed by the Dockerfile and reports the entities and actions
used in the config that do not exist or are unavailable, with file and line. It is set up from the UI:

1. *Settings > Devices & services > Add integration > Watchman*.
2. In its options, add `*/__auto_generated-config/*` to *Ignored files*. Those files are symlinks to `packages/`, so
   without it every finding is listed twice.
3. Run the `watchman.report` action. The report is written to `config/watchman_report.txt` (not in git).


### MCP server (Claude Code)

The official [MCP server](https://www.home-assistant.io/integrations/mcp_server/) lets Claude Code look at the live state
of the house (entities, history, traces, logs). It is read-only on purpose: changes go through this repository.

1. *Settings > System > AI > Model Context Protocol > Enable*.
2. **Before connecting anything**, *Configure* next to *Main URL*: turn off *Expose all AI tools*, select only
   *Home Assistant*, keep *Require an administrator account* on and turn on *Read-only* (it is off by default).
3. On a computer in the LAN or WireGuard:
   ```bash
   claude mcp add --scope user --transport http home-assistant https://<EXTERNAL_DOMAIN>/api/mcp
   claude mcp login home-assistant
   ```

Always use the main URL: the individual ones (`/api/mcp/<id>`) ignore the read-only setting. What Claude reads is sent to
Anthropic. Cloud clients (claude.ai, the desktop app) cannot connect while Home Assistant is LAN-only.
