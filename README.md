# Search Engine : Technical Documentation

This version keeps the same structure but updates all API examples to use queries drawn from the uploaded Sherlock Holmes texts in `Dataset/`.

---

## Project Overview

* **Dataset**: Plain text files under `Dataset/` — e.g., `A Study in Scarlet.txt`, `The Sign of Four.txt`, `The Hound of Baskervilles.txt`, `The Valley of Fear.txt`.
* **Backend**: Flask app (`app.py`) exposes search APIs and renders UI.
* **Inverted Index Search**: `simple_search_engine.py` handles tokenization, inverted index, and keyword/boolean/phrase search.
* **Semantic Search**: `semantic_search.py` builds SBERT embeddings, indexes them into Elasticsearch (`dense_vector`), and performs vector search.
* **Frontend**: Jinja templates in `templates/`, static JS/CSS in `static/` for rendering results, pills, and highlights.

![Project search preview](static/pictures/search.png)

---

## 1. Inverted Index Search

**Data Structures**

* `Index`: `Dict[str -> Dict[int -> List[int]]]` → token → doc\_id → token positions.
* `Titles`: `Dict[int -> filename]` maps doc\_id to filename.

**Index Building (`build_index`)**

* Walk dataset files, tokenize with regex `\b\w+\b`, normalize to lowercase.
* Append token position to postings list.
* **Time Complexity**: O(T), T = total tokens.
* **Space**: proportional to unique tokens + postings.

**Keyword Search (`search_keyword`)**

* Lookup postings: `index[token]` → doc\_id → positions.
* Output includes positions (e.g., token offsets) and title.
* **Complexity**: O(d), d = docs containing token.

**Boolean Search (`search_keywords_bool`)**

* Collect doc sets for each keyword.
* Apply **AND** (set intersection) / **OR** (set union).

**Phrase Search (`phrase_search`)**

* For tokens w1..wn, iterate docs with w1 and check aligned positions (p..p+n-1).

**Edge Cases**

* Non-ASCII files: load with `utf-8`, fallback `latin-1`.
* Non-word characters ignored.
* Empty queries ignored.

---

## 2. Semantic Search (Vector-Based)

**Passage Extraction**

* Split docs into sentence-sized passages via `chunk_text_to_tweets()` (sentence-ish chunks).

**Embeddings & Index**

* Model: SBERT `all-MiniLM-L6-v2` (384-dim).
* ES Mapping: `{text, title, chunk_index, source_path, embedding}` with `embedding: dense_vector, dims: 384`.
* Bulk-index passages (NDJSON batches).

**Query Retrieval (`search_query`)**

* Encode query → vector.
* ES `script_score`: `cosineSimilarity(params.query_vector, 'embedding') + 1.0`.
* Return top-K hits (score-desc).

**Notes**

* Disable TLS only for local dev; **enable TLS in production**.

---

## 3. Backend API Contract (Flask)

All endpoints return JSON with a `results` array. Below, examples use **queries from the Holmes corpus**.

### `/api/search` (POST) — Keyword

**Request:**

```json
{
  "query": "Moriarty"
}
```

**Response (example):**

```json
{
  "query": "Moriarty",
  "results": [
    {
      "title": "The Valley of Fear.txt",
      "positions": [1352, 1366, 2210],
      "text": "...the famous scientific criminal, Professor Moriarty..."
    }
  ]
}
```

### `/api/boolean_search` (POST) — Boolean AND/OR

**Request (AND):**

```json
{
  "keywords": ["Agra", "treasure"],
  "bool_op": "AND"
}
```

**Response (example):**

```json
{
  "keywords": ["Agra", "treasure"],
  "bool_op": "AND",
  "results": [
    {
      "title": "The Sign of Four.txt",
      "text": "...the Great Agra treasure..."
    }
  ]
}
```

**Request (OR):**

```json
{
  "keywords": ["Baskerville", "moor"],
  "bool_op": "OR"
}
```

**Response (example):**

```json
{
  "keywords": ["Baskerville", "moor"],
  "bool_op": "OR",
  "results": [
    {
      "title": "The Hound of Baskervilles.txt",
      "text": "...upon the grim Devonshire moor...Sir Henry Baskerville..."
    }
  ]
}
```

### `/api/phrase_search` (POST) — Exact Phrase

**Request:**

```json
{
  "phrase": "Baker Street"
}
```

**Response (example):**

```json
{
  "phrase": "Baker Street",
  "results": [
    {
      "title": "A Study in Scarlet.txt",
      "positions": [512],
      "text": "...we took rooms at 221B, Baker Street..."
    },
    {
      "title": "The Sign of Four.txt",
      "positions": [104],
      "text": "...at Baker Street Holmes resumed his experiments..."
    }
  ]
}
```

### `/api/semantic_search` (POST) — Vector Search

**Request:**

```json
{
  "query": "warning about danger at Birlstone Manor",
  "k": 3
}
```

**Response (example):**

```json
{
  "query": "warning about danger at Birlstone Manor",
  "results": [
    {
      "title": "The Valley of Fear.txt",
      "chunk_index": 12,
      "text": "There is danger... Douglas ... at Birlstone House...",
      "score": 0.91
    },
    {
      "title": "The Valley of Fear.txt",
      "chunk_index": 13,
      "text": "...Porlock's cipher warned Holmes of imminent peril...",
      "score": 0.88
    },
    {
      "title": "The Hound of Baskervilles.txt",
      "chunk_index": 3,
      "text": "...a grave warning delivered to the heir of Baskerville...",
      "score": 0.73
    }
  ]
}
```

> Notes on examples: Titles match dataset filenames. `positions` are token-offset examples, not byte indices. Snippets are trimmed server-side and then highlighted on the client.

---

## 4. Frontend Architecture

* **Templates**: `templates/base.html` + components (`search_form.html`, `results.html`).
* **Static**: `static/css/styles.css`, `static/js/app.js`.

**Responsibilities**

* Forms for Normal / Boolean / Phrase / Semantic search.
* Semantic form calls `/api/semantic_search` via JS.
* Results rendered as **pills** (title, positions, chunk, score) + snippet.
* Client-side highlighting of matched terms in snippets.

**Flow (Semantic Search)**

1. User submits form.
2. JS → POST `/api/semantic_search`.
3. Server → JSON results.
4. JS renders pills + snippets.
5. JS highlights query tokens.

---

## 5. Run & Developer Notes

**Run locally:**

```bash
./run_es.sh                # Start Elasticsearch
python3 app.py             # Run Flask app
```

**Environment Variables**

* `ELASTIC_URL` (default `http://127.0.0.1:9200`)
* `ELASTIC_USER`, `ELASTIC_PW`
* `SEMANTIC_MODEL_NAME` (optional)

Security Note: TLS checks are disabled in dev. Enable TLS in production.

---

## Optional Next Steps

* Add sequence diagrams for **semantic indexing** and **query flow**.
* Add a one-page **Quickstart** to `README.md`.
* Add unit tests for **inverted-index** functions (keyword/boolean/phrase).
