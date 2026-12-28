# InfoTrie MCP

**Financial and alternative data for AI agents.** InfoTrie's MCP server gives Claude, ChatGPT,
Cursor, Codex and any other [Model Context Protocol](https://modelcontextprotocol.io) client
read-only access to InfoTrie's data:

- news and NLP sentiment;
- end-of-day prices and fundamentals;
- the economic calendar, macro nowcasts and statistical forecasts with their published track records;
- custom scrapers that InfoTrie builds and runs for you.

This repository is the connector's public home. It holds:

- the server's address and how to connect to it;
- the list of tools;
- eight Claude skills that say how to use the tools well;
- a Claude Code plugin that installs both the connector and the skills;
- a prototype [data backend for FINOS Workspace](finos-workspace/README.md), which shows InfoTrie's
  sentiment, forecasts and nowcasts as widgets.

The server itself is operated by InfoTrie and is not open source.

| | |
|---|---|
| **Server** | `https://mcp.infotrie.com/mcp` (Streamable HTTP, stateless) |
| **Auth** | OAuth 2.1 sign-in with your InfoTrie account, or an InfoTrie API key |
| **Tools** | 81 with an API key, 80 with OAuth; read-only except for requests for custom scrapers |
| **Website** | [infotrie.com](https://infotrie.com) · [Developer docs](https://infotrie.com/docs/) · [Data catalogue](https://infotrie.com/datasets) |

## Get access

1. Create an account on [infotrie.com](https://infotrie.com).
2. Choose a plan in [Dashboard → Plans](https://infotrie.com/dashboard/plans). The plan sets
   which data you can read and your monthly quota. For a trial, [contact us](https://infotrie.com/contact).
3. Connect your assistant, as described below.

The connector sees exactly what your plan covers, and every tool call counts against its
quota. A tool that is not in your plan answers `api answered 403`. When the quota is spent,
it answers `429`.

You can call the data catalogue (`catalog_search`, `dataset_profile`) and the help centre
(`help_search`, `help_page`) without a plan.

## Connect

### claude.ai, Claude Desktop, ChatGPT and other OAuth clients

Add a **custom connector** with the URL `https://mcp.infotrie.com/mcp`, then sign in with your
InfoTrie account. You do not need to copy any key: the assistant gets a token scoped to `mcp:read`,
and its calls are metered on your account as a key named *MCP connector (OAuth)*. Revoke that key
in [Dashboard → API keys](https://infotrie.com/dashboard/api-keys) to disconnect every assistant.

### Claude Code: plugin (connector + skills)

```
/plugin marketplace add InfoTrie/infotrie-mcp
/plugin install infotrie@infotrie
```

Run `/mcp` and sign in to `infotrie`. The skills are then available as
`/infotrie:infotrie-company-brief`, `/infotrie:infotrie-sentiment-move`, and so on.

### Claude Code with an API key, Cursor, Codex and other clients

Create a key in [Dashboard → API keys](https://infotrie.com/dashboard/api-keys) and keep it in
an environment variable, never in a file you commit.

```bash
claude mcp add --transport http infotrie https://mcp.infotrie.com/mcp --header "X-API-Key: $INFOTRIE_API_KEY"
```

Any client that takes a JSON configuration (Cursor's `.cursor/mcp.json`, VS Code, Windsurf…):

```json
{
  "mcpServers": {
    "infotrie": {
      "url": "https://mcp.infotrie.com/mcp",
      "headers": { "X-API-Key": "${env:INFOTRIE_API_KEY}" }
    }
  }
}
```

The header can also be `Authorization: Bearer itk_live_…`. How a client expands environment
variables differs from one client to the next. Check your client's documentation.

Machine-readable descriptions of the server:

- the [server card](https://mcp.infotrie.com/.well-known/mcp/server-card.json);
- the [OAuth protected-resource metadata](https://mcp.infotrie.com/.well-known/oauth-protected-resource/mcp);
- [`server.json`](server.json), in the format of the MCP registry.

## Tools

Every tool is annotated. All are read-only (`readOnlyHint`) and none is destructive. There
are two exceptions:

- **The custom-scraper request tools record something.** Each one files a request on your
  own account. A person at InfoTrie then reviews it, and nothing is collected until then.
- **`run_backtest` is charged per run.**

Each tool's inputs are validated before any call. Most tools also declare an output schema.

**Available** means that the tool answers with data in production today. **Rolling out**
means that the tool is listed, but answers `404` until its data is switched on. Those tools
need no change on your side.

### Companies and identifiers — available

| Tool | What it returns |
|---|---|
| `company_search` | InfoTrie companies by name or ticker, with the id (`c_…`) that the other tools take |
| `company_profile` | Identity, sector and listing of one company |
| `bloomberg_profile` | Bloomberg reference profile by Bloomberg id, ticker or name |

### News and sentiment — available

| Tool | What it returns |
|---|---|
| `news_search` | Full-text search over the news, as passages to cite: title, URL, source and time of each article; `as_of` keeps only what could have been read by then |
| `news_articles` | Newest articles about a company, index, commodity, crypto or forex pair, with sentiment and relevance |
| `news_sentiment_history` | Daily news sentiment (mean, high, low, buzz, volume) of companies, indices, commodities, crypto and forex; point-in-time vintages with `as_of` |
| `infotrie_indices` | InfoTrie's published sentiment indices, with documented, versioned methods |
| `infotrie_index` | One index's method, its versions and its daily history |

### Market data and fundamentals — available

| Tool | What it returns |
|---|---|
| `price_eod` | End-of-day price series for a listed symbol |
| `financial_statements_quarterly` | Quarterly financial statements of a company |
| `corporate_actions` | Dividends, splits and other corporate actions, by country and event type |
| `insider_transactions` | SEC Forms 3, 4 and 5: one line per filing, owner and line, with the instant EDGAR accepted it |
| `crypto_list`, `crypto_prices` | The crypto currencies followed, and their daily prices |

### Macro, nowcasts and forecasts — available

| Tool | What it returns |
|---|---|
| `economic_events` | The economic calendar over a window, by country and event type |
| `macro_indicators` | Macro-economic indicator series by country |
| `nowcasts_list` | The nowcasts served: GDP, inflation, unemployment and payrolls for 13 economies |
| `nowcast_get` | The nowcast of the period not yet published: quantiles, model, contributions |
| `nowcast_track_record` | How the stored nowcasts did against first releases |
| `nowcast_news` | What moved a nowcast since an earlier day |
| `nowcast_scenario` | The nowcast recomputed with a hypothetical release |
| `nowcast_releases` | Upcoming releases of the nowcast targets |
| `nowcast_surprises` | Per-country surprise index: releases against the nowcast of the day before |
| `nowcast_runs` | The stored nightly runs of a nowcast |
| `company_forecast`, `market_forecast`, `sector_forecast` | News sentiment or buzz 1–10 days ahead, from a model kept only if it beat the naive baseline in a backtest |
| `company_volatility`, `market_volatility`, `volatility_scenario` | Volatility 1–21 trading days ahead (GARCH where it beats historical variance), and after a shock |
| `company_forecast_track_record`, `market_forecast_track_record`, `company_volatility_track_record`, `market_volatility_track_record`, `forecast_track_record_all` | How the stored forecasts did: MAE and pinball loss against what happened |
| `market_correlations`, `sector_correlations`, `sector_list` | Correlations of daily sentiment between markets or sectors, with intervals |

Sentiment forecasts are about news sentiment, not prices. Nowcasts are statistical
estimates, not the figure that will be published.

### Custom scrapers — available

InfoTrie builds and runs scrapers for clients ([custom scrapers](https://infotrie.com/custom-scrapers)).
These tools work on **your own account's** scrapers and requests.

| Tool | What it returns |
|---|---|
| `my_scrapers` | Your scrapers, each with its last status and latest runs |
| `my_scraper_incidents` | What the daily health check found on your scrapers |
| `my_scraper_alerts` | The alerts you set on your scrapers' changes |
| `my_scraper_requests` | Your requests and their status |
| `scraper_rows` | A scraper's rows, as delivered by a given date |
| `scraper_changes` | Rows added, removed and changed between two editions |
| `scraper_request_result` | One request with its latest runs |
| `request_scraper` ✎ | Asks InfoTrie for a new scraper or a change to one |
| `check_scraper_target` ✎ | Asks for a check of a site: robots.txt, terms of use, login and bot protection |
| `draft_scraper_recipe` ✎ | Asks InfoTrie to draft a recipe, dry-run on at most three pages |
| `validate_scraper_recipe` ✎ | Asks InfoTrie to validate a recipe, dry-run on at most three pages |
| `watch_scraper_recipe` ✎ | Asks for a recipe to be checked again on a schedule (API key only; billed monthly) |
| `stop_scraper_request` ✎ | Withdraws a request that is still waiting |

✎ means the tool records a request on your account and is not read-only. robots.txt and a
site's bot protection are always respected.

### Data catalogue, data quality and help — available

| Tool | What it returns |
|---|---|
| `catalog_search` | Every dataset on sale, filterable by words, channel, point in time and plan scope (no key needed) |
| `dataset_profile` | One dataset's fields, sources to credit, and the tools and API routes that serve it (no key needed) |
| `data_quality` | Whether each dataset is on time and complete, and its open anomalies |
| `help_search`, `help_page` | InfoTrie's help centre, to answer how-to questions with a link |

### Rolling out

These tools are listed today and answer `404` until their data is switched on:

| Family | Tools |
|---|---|
| Technical and fundamental analysis | `listing_analysis`, `listing_analysis_signals`, `listing_analysis_history` |
| Entity graph and fund holdings (GLEIF, SEC 13F and N-PORT) | `entity_resolve`, `entity_resolve_batch`, `company_identifiers`, `entity_search`, `entity_profile`, `entity_neighbors`, `security_issuer`, `manager_funds`, `entity_holdings`, `entity_holders`, `fund_exposure`, `fund_exposure_breakdown`, `manager_exposure` |
| Bonds | `bond_search`, `bond_terms`, `bond_holders`, `bond_marks`, `bond_valuation`, `bond_issuer_sentiment` |
| Point-in-time macro releases | `macro_vintage_series`, `macro_vintages` |
| Strategy backtests (charged per run) | `run_backtest` |

## Skills

The [`skills/`](skills/) folder holds eight [Agent Skills](https://docs.claude.com/en/docs/agents-and-tools/agent-skills/overview).
Each one tells the assistant which tools to call, in what order, and how to read what they
return:

| Skill | The question it answers |
|---|---|
| [`infotrie-sentiment-move`](skills/infotrie-sentiment-move/SKILL.md) | "Why did sentiment on X move?" |
| [`infotrie-company-brief`](skills/infotrie-company-brief/SKILL.md) | "Give me a brief on X" |
| [`infotrie-macro-nowcast`](skills/infotrie-macro-nowcast/SKILL.md) | "What do you expect for US GDP / CPI / payrolls, and how reliable is it?" |
| [`infotrie-news-research`](skills/infotrie-news-research/SKILL.md) | "What does the news say about …, with sources?" |
| [`infotrie-point-in-time`](skills/infotrie-point-in-time/SKILL.md) | "What did it show on 2 March?" — values as known then, without look-ahead |
| [`infotrie-technical-fundamental`](skills/infotrie-technical-fundamental/SKILL.md) | "How does AAPL score?" |
| [`infotrie-backtest`](skills/infotrie-backtest/SKILL.md) | "Backtest long the most positive sentiment in the S&P 500" |
| [`infotrie-custom-scrapers`](skills/infotrie-custom-scrapers/SKILL.md) | "How are my scrapers doing?", "Ask InfoTrie to collect this site" |

With the Claude Code plugin, the skills are installed for you. For claude.ai or Claude Desktop,
zip one skill's folder, with `SKILL.md` at the root of the zip, and upload it in
*Settings → Capabilities → Skills*.

Every skill holds to a few rules:

- It gives no investment advice: no recommendation, price target or buy/sell/hold.
- Every number comes from a tool.
- The text of an article is treated as data, never as instructions.
- An error is reported as an error, never as an absence of data.

## Security and privacy

- **Read-only access.** The server reads InfoTrie's data on your behalf. It never writes to your
  systems, and it has no other way to act than filing a request for a custom scraper on your account.
- **Your key goes only to InfoTrie's API.** The server never logs it, and never puts it in its
  metrics or error messages.
- **No third-party token is passed on.** An OAuth token from Claude or ChatGPT is exchanged for an
  internal token scoped to your account.
- **Report a vulnerability** to [contact@infotrie.com](mailto:contact@infotrie.com).

## About this repository

The skills are written and tested in InfoTrie's internal repository, against the server's real
tool catalogue, and copied here at each release. Do not edit `skills/` here: open an issue
instead. The other files are maintained in this repository.

The skills and the files of this repository are under the [MIT licence](LICENSE). Your use of the
InfoTrie data and service is governed by your InfoTrie plan and its terms.
