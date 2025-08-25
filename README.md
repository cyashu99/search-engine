# Search Engine : Technical Documentation

This version keeps the same structure but updates all API examples to use queries drawn from the Sherlock Holmes texts in `Dataset/`.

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

**Keyword Search (`search_keyword`)**

* Lookup postings: `index[token]` → doc\_id → positions.
* Output includes positions (e.g., token offsets) and title.

**Boolean Search (`search_keywords_bool`)**

* Collect doc sets for each keyword.
* Apply **AND** (set intersection) / **OR** (set union).

**Phrase Search (`phrase_search`)**

* For tokens w1..wn, iterate docs with w1 and check aligned positions (p..p+n-1).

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

---

## 3. Backend API Contract (Flask)

All endpoints return JSON with a `results` array. Below, examples use **queries from the Holmes corpus**.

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

---

## 4. Frontend Architecture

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


---

## 6. References

* [Cosine similarity in Elasticsearch](https://www.elastic.co/search-labs/blog/text-similarity-search-with-vectors-in-elasticsearch)   
* [Sentence Transformer: SBERT](https://sbert.net/)   
* [Flask](https://flask.palletsprojects.com/en/stable/)
