[API_EMBED_DOC.md](https://github.com/user-attachments/files/35953626/API_EMBED_DOC.md)
# HostCord-Embed-API# 

Hostcord Embeds API — Documentation

**Base URL:** `https://api-embed.hostcord.online`

The API is **read-only**: every route is **GET**.
`POST`, `PUT`, `PATCH` and `DELETE` requests are rejected (`405`).

It reads `db/catalogue.json` and **updates itself automatically** when the catalogue changes (checked every 3 seconds, no restart needed).
It only returns **player links** (`https://str01.hostcord.online/embed/...`), never the source URLs.

---

## Authentication

Every route requires the API key (`EMBED_API_KEY`), either way:

| Method | Example |
|---|---|
| URL parameter | `?key=YOUR_KEY` |
| HTTP header | `X-API-Key: YOUR_KEY` |

Missing or wrong key → `401 {"error": "invalid API key"}`

---

## Routes

### 1. `GET /api/source` — Full catalogue

Returns 100% of the catalogue as indented JSON: movies with their link, series with seasons and episodes.

| Parameter | Type | Description |
|---|---|---|
| `key` | string | API key (required) |
| `type` | `movie` / `series` | Movies or series only |
| `kind` | `movie` / `serie` / `anime` | Filter like the website does |
| `seal` | `1` | Adds signed links (`?p=`) |
| `ttl` | seconds | Signed link lifetime (default 43200 = 12 h) |

**Example:**
```
GET https://api-embed.hostcord.online/api/source?key=YOUR_KEY&type=series
```

**Response:**
```json
{
  "site": "HostCord",
  "player_base": "https://str01.hostcord.online",
  "updated_at": "2026-12-07 00:05:55",
  "total_contents": 8911,
  "total_movies": 6000,
  "total_series": 2911,
  "total_episodes": 45000,
  "contents": [
    {
      "id": "1",
      "legacy_id": "movie_1",
      "title": "Movie A",
      "type": "movie",
      "kind": "movie",
      "watch_url": "/watch/1",
      "embed_url": "https://str01.hostcord.online/embed/XXXX",
      "available": true
    }
  ]
}
```
*(the numbers above are example values)*

---

### 2. `GET /api/embeds` — Embed list (filterable, paginated)

One row per movie and **one row per episode**.

| Parameter | Type | Description |
|---|---|---|
| `key` | string | API key (required) |
| `type` | `movie` / `series` | Filter by type |
| `kind` | `movie` / `serie` / `anime` | Filter by site category |
| `id` | `42` or `series_12` | A single item (id or legacy_id) |
| `q` | string | Title search (ignores accents and case) |
| `available` | `1` | Only items that have a link |
| `seal` | `0` | Removes signed links (included by default) |
| `ttl` | seconds | Signed link lifetime |
| `page` | number | Page number (default 1) |
| `per_page` | number | Results per page (default: everything) |

**Examples:**
```
GET /api/embeds?key=YOUR_KEY&q=ghost whisperer
GET /api/embeds?key=YOUR_KEY&type=movie&available=1&page=1&per_page=50
GET /api/embeds?key=YOUR_KEY&kind=anime&seal=0
```

**Response:**
```json
{
  "total": 120,
  "page": 1,
  "per_page": 50,
  "player_base": "https://str01.hostcord.online",
  "embeds": [
    {
      "id": "1234",
      "legacy_id": "series_88",
      "title": "Ghost Whisperer",
      "type": "series",
      "kind": "serie",
      "season_index": 0,
      "episode_index": 0,
      "season_number": 1,
      "episode_number": 1,
      "season_name": "Season 1",
      "episode_name": "Pilot",
      "watch_url": "/watch/1234?season=0&episode=0",
      "embed_url": "https://str01.hostcord.online/embed/XXXX",
      "embed_url_sealed": "https://str01.hostcord.online/embed/XXXX?p=YYYY",
      "available": true
    }
  ]
}
```
*(example values)*

---

### 3. `GET /api/embeds/<id>` — One item in detail

`<id>` = the site id (`/watch/42` → `42`) or the legacy_id (`movie_5`, `series_12`).

| Parameter | Type | Description |
|---|---|---|
| `key` | string | API key (required) |
| `seal` | `0` | Removes signed links |
| `ttl` | seconds | Signed link lifetime |

**Example:**
```
GET /api/embeds/42?key=YOUR_KEY
```

- **Movie** → info + `embed_url`, `embed_url_sealed`, `available`
- **Series** → info + `seasons[]`, each season contains `episodes[]` with their `embed_url`

Not found → `404 {"error": "not found"}`

---

### 4. `GET /api/embeds/stats` — Counters

**Example:**
```
GET /api/embeds/stats?key=YOUR_KEY
```

**Response:**
```json
{
  "contents": 8911,
  "movies": 6000,
  "movies_with_embed": 5980,
  "series": 2911,
  "episodes": 45000,
  "episodes_with_embed": 44800,
  "total_embeds": 50780,
  "catalogue_loaded_at": "2026-12-07 00:05:55"
}
```
*(example values)*

---

## Fields

| Field | Description |
|---|---|
| `id` | Site id (the one in `/watch/<id>`) |
| `legacy_id` | Old id (`movie_5`, `series_12`) |
| `title`, `description`, `category`, `date`, `note`, `banner`, `logo`, `tmdb_id` | Catalogue info |
| `type` | `movie` or `series` |
| `kind` | `movie`, `serie` or `anime` |
| `watch_url` | Website page |
| `embed_url` | str01 player link |
| `embed_url_sealed` | Signed str01 link (`?p=`), expires after `ttl` |
| `available` | `true` if the item has a link |
| `season_*` / `episode_*` | Season/episode info (series) |

---

## Error codes

| Code | Meaning |
|---|---|
| `200` | OK |
| `401` | Missing or invalid API key |
| `404` | Item not found |
| `405` | Method not allowed (read-only API, GET only) |
| `502` / `52x` | API is down or Cloudflare can't reach it |

---

## Request examples

**Browser:** just paste the URL with `?key=YOUR_KEY`.

**PowerShell:**
```powershell
Invoke-RestMethod "https://api-embed.hostcord.online/api/embeds?q=naruto" -Headers @{ "X-API-Key" = "YOUR_KEY" }
```

**curl:**
```bash
curl -H "X-API-Key: YOUR_KEY" "https://api-embed.hostcord.online/api/embeds/stats"
```

**Python:**
```python
import requests
r = requests.get("https://api-embed.hostcord.online/api/embeds",
                 params={"q": "ghost whisperer"},
                 headers={"X-API-Key": "YOUR_KEY"})
print(r.json())
```

**JavaScript:**
```js
const r = await fetch("https://api-embed.hostcord.online/api/embeds/42", {
  headers: { "X-API-Key": "YOUR_KEY" }
});
console.log(await r.json());
```

---

## Client script `embed_client.py`

All commands send **GET** requests.

| Command | Route called |
|---|---|
| `stats` | `GET /api/embeds/stats` |
| `list` | `GET /api/embeds` |
| `search "title"` | `GET /api/embeds?q=title` |
| `one <id>` | `GET /api/embeds/<id>` |
| `source` | `GET /api/source` |

```
python embed_client.py --url https://api-embed.hostcord.online --key YOUR_KEY stats
python embed_client.py --url https://api-embed.hostcord.online --key YOUR_KEY list --type series --per-page 20
python embed_client.py --url https://api-embed.hostcord.online --key YOUR_KEY search "Ghost Whisperer"
python embed_client.py --url https://api-embed.hostcord.online --key YOUR_KEY one 42
python embed_client.py --url https://api-embed.hostcord.online --key YOUR_KEY source --out catalogue.json
```

Tip: set `EMBED_API_URL` and `EMBED_API_KEY` once so you don't need `--url` and `--key` anymore:
```powershell
setx EMBED_API_URL "https://api-embed.hostcord.online"
setx EMBED_API_KEY "YOUR_KEY"
```
Add `--text` (before the command) for a human-readable view instead of JSON.

If Windows DNS can't resolve the domain, the client automatically falls back to Cloudflare DNS.

---

## Running / managing the API

```
pm2 start api_embed.py --name apiembed --interpreter python
pm2 restart apiembed
pm2 logs apiembed
```

| Variable | Default | Purpose |
|---|---|---|
| `EMBED_API_KEY` | `change-moi` | API key |
| `EMBED_API_PORT` | `5006` | Local port |
| `EMBED_WATCH_INTERVAL` | `3` | Seconds between catalogue checks |
