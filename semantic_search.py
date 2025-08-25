import os
import json
from typing import List, Dict, Tuple

import numpy as np
import re
from sentence_transformers import SentenceTransformer
from elasticsearch import Elasticsearch
from elasticsearch.helpers import bulk
from urllib.parse import urlparse, urljoin
import requests


MODEL_NAME = 'all-MiniLM-L6-v2'
ES_INDEX = 'sherlock_tweets'


def chunk_text_to_tweets(text: str) -> List[str]:
    s = text.replace('\n', ' ').strip()
    parts = re.split(r'(?<=[.!?])\s+', s)
    sentences = [p.strip() for p in parts if p and p.strip()]
    return sentences


def load_dataset_as_passages(dataset_dir: str) -> List[Dict]:
    passages = []
    doc_id = 0
    for root, _, files in os.walk(dataset_dir):
        for fname in sorted(files):
            if not fname.lower().endswith('.txt'):
                continue
            path = os.path.join(root, fname)
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    text = f.read().strip()
            except Exception:
                with open(path, 'r', encoding='latin-1') as f:
                    text = f.read().strip()

            title = fname
            chunks = chunk_text_to_tweets(text)
            for i, chunk in enumerate(chunks):
                passages.append({
                    'doc_id': doc_id,
                    'title': title,
                    'source_path': path,
                    'chunk_index': i,
                    'text': chunk,
                })
            doc_id += 1
    return passages


def create_es_index(es: Elasticsearch, index_name: str = ES_INDEX, base_url: str = None, auth: Tuple[str, str] = None):
    mapping = {
        'mappings': {
            'properties': {
                'text': {'type': 'text'},
                'title': {'type': 'keyword'},
                'source_path': {'type': 'keyword'},
                'chunk_index': {'type': 'integer'},
                'embedding': {'type': 'dense_vector', 'dims': 384}
            }
        }
    }

    if base_url:
        try:
            idx_url = urljoin(base_url + '/', index_name)
            headers = {'Accept': 'application/vnd.elasticsearch+json; compatible-with=8'}
            resp = requests.head(idx_url, auth=auth, verify=False, headers=headers)
            if resp.status_code == 200:
                return False
            put_headers = {'Accept': 'application/vnd.elasticsearch+json; compatible-with=8',
                           'Content-Type': 'application/vnd.elasticsearch+json; compatible-with=8'}
            resp = requests.put(idx_url, json=mapping, auth=auth, verify=False, headers=put_headers)
            resp.raise_for_status()
            return True
        except Exception:
            pass

    if es.indices.exists(index=index_name):
        return False
    es.indices.create(index=index_name, body=mapping)
    return True


def index_passages(es: Elasticsearch, model: SentenceTransformer, passages: List[Dict], index_name: str = ES_INDEX, batch_size: int = 64, base_url: str = None, auth: Tuple[str, str] = None):
    if base_url:
        bulk_url = urljoin(base_url + '/', f"{index_name}/_bulk")
    headers = {'Content-Type': 'application/x-ndjson; compatible-with=8',
           'Accept': 'application/vnd.elasticsearch+json; compatible-with=8'}
    total_indexed = 0
    for i in range(0, len(passages), batch_size):
            batch = passages[i:i+batch_size]
            texts = [p['text'] for p in batch]
            embs = model.encode(texts, convert_to_numpy=True, show_progress_bar=False)
            nd_lines = []
            for p, emb in zip(batch, embs):
                meta = {'index': {'_index': index_name, '_id': f"{p['doc_id']}_{p['chunk_index']}"}}
                doc = p.copy()
                doc['embedding'] = emb.tolist()
                nd_lines.append(json.dumps(meta))
                nd_lines.append(json.dumps(doc))
            payload = '\n'.join(nd_lines) + '\n'
            resp = requests.post(bulk_url, data=payload.encode('utf-8'), headers=headers, auth=auth, verify=False)
            try:
                resp.raise_for_status()
            except Exception:
                return False
            resp_json = resp.json()
            items = resp_json.get('items', [])
            for it in items:
                if 'index' in it and it['index'].get('status', 0) in (200, 201):
                    total_indexed += 1
    return total_indexed


def search_query(es: Elasticsearch, model: SentenceTransformer, query: str, k: int = 5, index_name: str = ES_INDEX, base_url: str = None, auth: Tuple[str, str] = None) -> List[Tuple[float, Dict]]:
    q_emb = model.encode([query], convert_to_numpy=True)[0]
    script_query = {
        'size': k,
        'query': {
            'script_score': {
                'query': {'match_all': {}},
                'script': {
                    'source': "cosineSimilarity(params.query_vector, 'embedding') + 1.0",
                    'params': {'query_vector': q_emb.tolist()}
                }
            }
        }
    }

    if base_url:
        search_url = urljoin(base_url + '/', f"{index_name}/_search")
        headers = {'Accept': 'application/vnd.elasticsearch+json; compatible-with=8',
                   'Content-Type': 'application/vnd.elasticsearch+json; compatible-with=8'}
        try:
            resp = requests.post(search_url, json=script_query, headers=headers, auth=auth, verify=False, timeout=10)
            resp.raise_for_status()
            resp_json = resp.json()
        except Exception:
            try:
                parsed = urlparse(base_url)
                alt_scheme = 'https' if parsed.scheme == 'http' else 'http'
                alt_base = f"{alt_scheme}://{parsed.netloc}"
                alt_search_url = urljoin(alt_base + '/', f"{index_name}/_search")
                resp = requests.post(alt_search_url, json=script_query, headers=headers, auth=auth, verify=False, timeout=10)
                resp.raise_for_status()
                resp_json = resp.json()
            except Exception:
                raise
    else:
        resp_json = es.search(index=index_name, body=script_query)

    out = []
    for hit in resp_json['hits']['hits']:
        score = hit['_score']
        src = hit['_source']
        out.append((score, src))
    return out


def main_index(dataset_dir: str, es: Elasticsearch, model: SentenceTransformer, base_url: str = None, auth: Tuple[str, str] = None):
    passages = load_dataset_as_passages(dataset_dir)
    created = create_es_index(es, index_name=ES_INDEX, base_url=base_url, auth=auth)
    print(f'Indexing {len(passages)} passages...')
    indexed = index_passages(es, model, passages, index_name=ES_INDEX, base_url=base_url, auth=auth)
    print('Done indexing.')


def main_query(es: Elasticsearch, model: SentenceTransformer, base_url: str = None, auth: Tuple[str, str] = None):
    while True:
        q = input('\nEnter query (blank to exit): ').strip()
        if not q:
            break
        k_in = input('Top k (press Enter for default 5): ').strip()
        try:
            k = int(k_in) if k_in else 5
        except Exception:
            k = 5
        res = search_query(es, model, q, k=k, base_url=base_url, auth=auth)
        print(f'Found {len(res)} results:')
        for score, src in res:
            cosine = score - 1.0
            print(f"score={cosine:.4f} title={src.get('title')} chunk={src.get('chunk_index')}\n{src.get('text')[:400]}\n---")


if __name__ == '__main__':
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument('--dataset', default='./Dataset', help='Path to dataset folder')
    p.add_argument('--es', default='http://localhost:9200', help='Elasticsearch host URL')
    args = p.parse_args()

    elastic_user = os.environ.get('ELASTIC_USER', 'elastic')
    elastic_pw = os.environ.get('ELASTIC_PW')
    headers = {'Accept': 'application/vnd.elasticsearch+json; compatible-with=8'}
    if elastic_pw:
        print('Using ELASTIC_PW from environment to authenticate to Elasticsearch')
        es = Elasticsearch(args.es, basic_auth=(elastic_user, elastic_pw), verify_certs=False, headers=headers)
    else:
        es = Elasticsearch(args.es, headers=headers)

    index_exists = False
    try:
        base = f"{urlparse(args.es).scheme}://{urlparse(args.es).netloc}"
        idx_url = urljoin(base + '/', ES_INDEX)
        auth = None
        if elastic_pw:
            auth = (elastic_user, elastic_pw)
        resp = requests.head(idx_url, auth=auth, verify=False)
        index_exists = (resp.status_code == 200)
    except Exception:
        # fallback to client check
        try:
            index_exists = es.indices.exists(index=ES_INDEX)
        except Exception:
            index_exists = False

    if not index_exists:
        yn = input('Create index and index the dataset now? [y/N]: ').strip().lower()
        if yn == 'y':
            model = SentenceTransformer(MODEL_NAME)
            base = f"{urlparse(args.es).scheme}://{urlparse(args.es).netloc}"
            auth = (elastic_user, elastic_pw) if elastic_pw else None
            main_index(args.dataset, es, model, base_url=base, auth=auth)
        else:
            model = SentenceTransformer(MODEL_NAME)
    else:
        model = SentenceTransformer(MODEL_NAME)

    base = f"{urlparse(args.es).scheme}://{urlparse(args.es).netloc}"
    auth = (elastic_user, elastic_pw) if elastic_pw else None
    main_query(es, model, base_url=base, auth=auth)
