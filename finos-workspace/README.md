# InfoTrie for FINOS Workspace (prototype)

A small data backend that puts InfoTrie's news sentiment, sentiment forecasts and macro
nowcasts in [FINOS Workspace](https://github.com/finos-labs/finos-workspace), the open-source
desktop that was OpenBB Workspace until November 2026.

It is an adapter, not a data store: each widget calls one endpoint here, which reads the
[InfoTrie API](https://infotrie.com/docs/) with **your** key and reshapes the answer.

> **Status: prototype.** The endpoints are tested offline against the shapes the InfoTrie
> API returns. It has **not yet been loaded in a running FINOS Workspace**. See
> [What is and is not tested](#what-is-and-is-not-tested).

## What you get

One app, *InfoTrie news sentiment*, with two tabs and seven widgets:

| Widget | Type | InfoTrie API route |
|---|---|---|
| News sentiment history | table with a line chart | `GET /api/news/sentiment_history` |
| Sentiment forecast | table with a line chart | `GET /api/forecasts/companies/{itrieId}` |
| Forecast backtest | metric | same route, its `backtest` block |
| Latest news | news feed | `GET /api/news/articles` |
| Macro nowcasts served | table | `GET /api/forecasts/nowcasts` |
| Macro nowcast | metric | `GET /api/forecasts/nowcasts/{key}` |
| Nowcast contributions | table | same route, its `contributions` block |

The sentiment widgets share one `entity` parameter: a ticker, a company name, or an InfoTrie
id (`c_84` a company, `in_9` an index, `cm_` a commodity, `cr_` a crypto currency, `fx_` a
forex pair). A ticker or a name is resolved with `GET /api/companies/search`. The forecast
widgets take companies only.

Sentiment forecasts are about news sentiment, not prices. Nowcasts are statistical estimates,
not the figure that will be published. Nothing here is investment advice.

## Run it

You need Python 3.10 or later and an InfoTrie API key whose plan includes the news and
forecasts APIs ([Dashboard → API keys](https://infotrie.com/dashboard/api-keys)).

```bash
pip install -r requirements.txt
```

```bash
uvicorn app:app --port 7779
```

Then, in the Workspace, add a data backend:

- **URL**: `http://localhost:7779`
- **Custom header**: `X-API-Key`, with your InfoTrie key as its value

The app *InfoTrie news sentiment* then appears with its widgets.

| Environment variable | Default | Purpose |
|---|---|---|
| `WORKSPACE_ORIGINS` | `http://localhost:3000,https://pro.openbb.co` | Origins allowed by CORS, comma-separated: the address your Workspace is served from |
| `INFOTRIE_API_BASE` | `https://api.infotrie.com` | The InfoTrie API |
| `INFOTRIE_API_KEY` | none | Local development only: the key used when a request carries no `X-API-Key` |

## How the key is handled

- The backend has no key of its own. It reads `X-API-Key` on each request and sends it to the
  InfoTrie API, and nowhere else. It does not log it or store it.
- Every widget refresh is a real API call, metered on your plan like any other.
- A refusal from the API (`401`, `403`, `429`, `422`…) reaches the widget with its status and
  message, so a plan that lacks an API reads as a refusal, never as an empty chart.
- Do not set `INFOTRIE_API_KEY` on a backend other people can reach: everyone who reaches it
  would spend that key's quota.

## With the InfoTrie MCP server

Five widgets carry an `mcp_tool` block naming the tool of the
[InfoTrie MCP server](../README.md) that returns the same data (`news_sentiment_history`,
`company_forecast`, `news_articles`, `nowcasts_list`, `nowcast_get`). OpenBB Workspace used that
block to let its assistant cite a widget's data through the connected MCP server; the server
must be connected under the name `infotrie`. Whether FINOS Workspace reads the block is not
confirmed.

## What is and is not tested

```bash
pip install pytest && pytest tests
```

Tested, offline, with the InfoTrie API replaced by canned answers:

- `widgets.json` and `apps.json` are consistent with the code: every widget endpoint exists,
  every declared parameter is read, every layout item and group names a real widget;
- each endpoint's output shape: rows for tables, `label`/`value`/`delta` strings for metrics,
  `title`/`date`/`author`/`excerpt`/`body` for the news feed;
- days are converted from `dd-MM-yyyy` to ISO, days not yet computed are dropped, and a day
  with no article keeps its `no_articles` flag;
- refusals pass through, and no call is made without a key.

Not tested:

- **Loading in a running FINOS Workspace.** `widgets.json` and `apps.json` follow the
  [OpenBB Workspace reference](https://docs.openbb.co/workspace/developers/json-specs/widgets-json-reference);
  the FINOS repository's README does not yet document the format, so field names may need
  adjusting to its `v0.1.0`.
- **A live call with a real key.** The canned answers reproduce what the production API
  returned on 2026-12-28 for sentiment history, forecasts and the nowcast list.
- **The article fields of the news feed.** The public API description gives no item schema
  for `GET /api/news/articles`, and no article was available to look at; the feed reads
  `title`, `teaser`, `url`, `sentiment`, `relevance`, `source` and a publication time, and
  leaves blank what it does not find.

## Files

| File | What it is |
|---|---|
| `app.py` | The backend (FastAPI) |
| `widgets.json` | The widgets: type, endpoint, parameters, columns |
| `apps.json` | The app: tabs, layout, parameter groups, prompts |
| `tests/test_app.py` | The offline tests |
