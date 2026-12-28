# Config files

Every config file and what it holds. Read COMPANY.md and PERSONAL.md at the start of every session ([AGENTS.md](../../AGENTS.md)). Moved word for word from AGENTS.md.

- [`company/COMPANY.md`](../../company/COMPANY.md): company name, customers, stage, product terms file, people and roles, tools, channels, ticket prefixes, ticket defaults, quarter dates, write gates, gate settings, source order, review panel, repos, test or internal accounts, competitor tiers, skill rules, paths, generated files, locks, skill triggers, templates, check settings
- [`personal/PERSONAL.md`](../../personal/PERSONAL.md): the owner's name, area and manager, autonomy mode, writing taste, chat posts, chat triage, frozen text, tightening strength, cadence, replies, skill rules, skill triggers, agents, private paths, machines, machine sync, titles, browser, pages, commits, check settings
- [`company/data.md`](../../company/data.md): database connection, read-only role, test accounts to exclude (their one home), schema notes path, pull and readout settings
- [`company/prototype.md`](../../company/prototype.md) and [`company/design/`](../../company/design/design-system.md): prototype repo, flags, design system, design rulings
- [`company/deck.md`](../../company/deck.md): deck theme, kinds, default structure, sources, sections owned by others, save
- [`company/leak-terms.txt`](../../company/leak-terms.txt): names a shared copy must never hold; blank until setup fills it
- [`company/product-terms.md`](../../company/product-terms.md): the product's names for pages, fields and features
- [`company/checks.json`](../../company/checks.json), and `personal/checks.json` when the owner has one: check rows, merged into `checks.json` by `make_config.py`
- [`company/connectors-extra.json`](../../company/connectors-extra.json): tools and kinds added to the connector catalog, and what is hidden from it
- [`personal/voice-examples.md`](../../personal/voice-examples.md): texts the owner sent, by kind
- `local/folders.md`: folders on this machine read in place ([`local-folders.md`](./local-folders.md))
