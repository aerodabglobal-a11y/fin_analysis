# fin_analysis

A Claude plugin marketplace for financial analysis and asset modeling.

## Layout

- `.claude-plugin/marketplace.json`: lists every plugin.
- `plugins/<plugin>/.claude-plugin/plugin.json`: only the manifest goes in this folder.
- `plugins/<plugin>/skills/<skill>/SKILL.md`, with `scripts/`, `examples/` or `references/` beside it as needed.
- `tests/`: unit tests for the scripts.

Add a skill to an existing plugin when it serves the same work. Start a new plugin only when people would want to install it separately, and add it to `marketplace.json` and the README.

## Conventions

- Calculations live in tested scripts; SKILL.md tells Claude when to run them and how to report the result.
- Refer to a skill's own files as `${CLAUDE_SKILL_DIR}/...`. Installed plugins are copied elsewhere, so repo paths break.
- Scripts use the Python standard library unless a package is clearly worth requiring. Document any that are.
- Rates are decimals (0.12, not 12). Reject bad input with a clear error; never fill in missing financial data silently.
- Test each calculation against a result with a known closed form or hand-worked answer.
- Skills separate sourced figures from assumptions, and give analysis rather than buy or sell advice.
- `version` lives only in `plugin.json`. Bump it with every plugin change, or installed copies will not update.
- Never commit API keys, account data or licensed market data. Local data goes in `data/`, which is ignored.

## Check before committing

```
python -m unittest discover tests
claude plugin validate . --strict
```
