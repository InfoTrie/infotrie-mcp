# InfoTrie for FINOS Workspace (prototype)

A small data backend that puts InfoTrie's news sentiment, sentiment forecasts and macro
nowcasts in [FINOS Workspace](https://github.com/finos-labs/finos-workspace), the open-source
self-hosted workspace that was OpenBB Workspace until November 2026.

It is an adapter, not a data store: each widget calls one endpoint here, which reads the
[InfoTrie API](https://infotrie.com/docs/) with **your** key and reshapes the answer.

> **Status: prototype.** It was loaded in FINOS Workspace `v0.1.0` (released images, Docker
> Compose) on 2026-12-28 and run against the production InfoTrie API with a real key. See
> [What is and is not tested](#what-is-and-is-not-tested).

![The Sentiment tab in FINOS Workspace, with invented data](docs/sentiment-tab.png)

## What you get

One app, *InfoTrie news sentiment*, with two tabs and seven widgets:

| Widget | Shown as | InfoTrie API route |
|---|---|---|
| News sentiment history | line chart with a low-to-high band | `GET /api/news/sentiment_history` |
| Sentiment forecast | line chart with a 90 % interval | `GET /api/forecasts/companies/{itrieId}` |
| Forecast backtest | four cards | same route, its `backtest` block |
| Latest news | news feed | `GET /api/news/articles` |
| Macro nowcasts served | table | `GET /api/forecasts/nowcasts` |
| Macro nowcast | three cards | `GET /api/forecasts/nowcasts/{key}` |
| Nowcast contributions | table | same route, its `contributions` block |

FINOS Workspace draws five widget types itself (Markdown, HTML, news feed, PDF, iframe) and
has no built-in table or chart. So every widget here but the news feed is an `html` widget
with `"raw": true`: the plain request answers with a page in the Workspace's theme, drawn
without any script, and `raw=true` answers with the rows behind it. The rows are what the
card's database button shows and what the Workspace's Agent reads.

The sentiment widgets share one `entity` parameter: a ticker, a company name, or an InfoTrie
id (`c_84` a company, `in_9` an index, `cm_` a commodity, `cr_` a crypto currency, `fx_` a
forex pair). A ticker or a name is resolved with `GET /api/idata/search_company`. The forecast
widgets take companies only. The two nowcast widgets share the `key` parameter.

Sentiment forecasts are about news sentiment, not prices. Nowcasts are statistical estimates,
not the figure that will be published. Nothing here is investment advice.

## Run it

You need Python 3.10 or later and an InfoTrie API key whose plan includes the news and
forecasts APIs ([Dashboard → API keys](https://infotrie.com/dashboard/api-keys)).

```bash
pip install -r requirements.txt
```

```bash
uvicorn app:app --host 0.0.0.0 --port 7779
```

The Workspace's API calls the backend from its own container, not from your browser, so the
backend must listen on an address that container can reach: `0.0.0.0` here, and
`http://host.docker.internal:7779` or the Docker network's gateway as the address below. No
CORS setting is needed.

In the Workspace, open **Connections**, then **Connect Backend**:

- **Name**: `InfoTrie`
- **Endpoint URL**: the backend's address
- **Add Authentication**: key `X-API-Key`, value your InfoTrie key, location **Header**
- **Test**, which should answer *7 Widgets found, 1 App found, 3 Prompts found, 1 MCP Server
  found*, then **Add** and **Open App**

| Environment variable | Default | Purpose |
|---|---|---|
| `INFOTRIE_API_BASE` | `https://api.infotrie.com` | The InfoTrie API |
| `INFOTRIE_API_KEY` | none | Local development only: the key used when a request carries no `X-API-Key` |

## How the key is handled

- The backend has no key of its own. The Workspace stores the connection's credential
  encrypted on its server and adds it to each request; the backend reads `X-API-Key` and
  sends it to the InfoTrie API, and nowhere else. It does not log it or store it.
- The Workspace also sends the signed-in user's email in `X-Workspace-User`. The backend
  does not read it and does not pass it on.
- Every widget refresh is a real API call, metered on your plan like any other.
- A refusal from the API (`401`, `403`, `429`, `422`…) reaches the widget with its status and
  message, so a plan that lacks an API reads as a refusal, never as an empty chart.
- Do not set `INFOTRIE_API_KEY` on a backend other people can reach: everyone who reaches it
  would spend that key's quota.

## With the InfoTrie MCP server

`apps.json` declares the [InfoTrie MCP server](../README.md) in `mcpServers`, so connecting
the backend adds it to the user's MCP servers in the Workspace, where they sign in to it. Two
widgets carry an `mcp_tool` link to the tool that returns the same data: `nowcast_get`, with
the widget's `key`, and `nowcasts_list`. The sentiment widgets carry none, because their
`entity` accepts a ticker or a name while the tools take an InfoTrie id; the Agent reads
those widgets through their rows.

## What is and is not tested

```bash
pip install pytest && pytest tests
```

Tested offline, with the InfoTrie API replaced by canned answers (12 tests):

- `widgets.json` and `apps.json` are consistent with the code: built-in widget types only,
  every widget endpoint exists, every declared parameter is read, every layout item, group
  and MCP link names something real;
- each endpoint answers the plain request with a themed page that holds no script, and
  `raw=true` with rows; values from the API are escaped;
- days are converted from `dd-MM-yyyy` to ISO, days not yet computed are dropped, and a day
  with no article keeps its `no_articles` flag;
- refusals pass through, and no call is made without a key.

Tested in a running FINOS Workspace `v0.1.0`, against a stand-in API with invented data:

- `widgets.json` validates against the Workspace's own JSON Schema;
- the connection test passes with **Validate widgets** on, and the app opens with both tabs
  laid out as declared;
- the charts, cards, tables and news feed render in the dark theme; the linked parameters
  change the widgets of their group; an API refusal shows in the widget;
- the Workspace asks each `html` widget for its rows with `raw=true`;
- the InfoTrie MCP server appears under **AI → MCP Servers**, waiting for the user to connect.

Tested against the production InfoTrie API with a real key, on 2026-12-28, through the same
Workspace:

- a ticker or a name resolves to its company, and the history, backtest and news widgets show
  real data; the article fields of the news feed (`title`, `teaser`, `url`, `sentiment`,
  `relevance`, `domain`, `published_at`) are the ones the feed reads;
- the list of nowcasts and its drop-down load;
- the API's refusals show in the widgets. That day it refused every nowcast ("Not enough
  published months to evaluate a nowcast") and every forecast beyond 3 days ("Not enough
  history to forecast"), and served 29 days of company sentiment.

Not tested:

- **A nowcast and a 10-day forecast with real data**, for the reason above; both are covered
  by the offline tests and the stand-in API only.
- **Signing in to the MCP server from the Workspace**, and the Agent answering from the
  widgets: the test stack had no route to `mcp.infotrie.com` and no model configured.
- **The light theme**, in the Workspace itself.

## Files

| File | What it is |
|---|---|
| `app.py` | The backend (FastAPI): one endpoint per widget |
| `render.py` | The HTML pages: cards, tables and line charts, without script |
| `widgets.json` | The widgets: type, endpoint, parameters, columns |
| `apps.json` | The app: tabs, layout, parameter groups, prompts |
| `tests/test_app.py` | The offline tests |
| `docs/` | Screenshots, taken with invented data |
