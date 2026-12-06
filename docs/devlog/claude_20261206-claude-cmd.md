# Configurable claude launch command (0.10.1)

Workers and `oneshot` ran a hard-coded `claude`, so a deployment that routes every
session through an account router (failover across logins via a proxy) silently ran
its unattended workers on the one default login and hit that login's weekly limit.
`CC_TMUX_CLAUDE_CMD` (default `claude`) is now the launch command; flags follow it.
A router that takes claude's args after `--` is set as `claude-accounts --`.
Tests: `tests/claude_cmd_test.py`.
