from flask import Flask, render_template, request, jsonify
import os
import simple_search_engine
import semantic_search
from sentence_transformers import SentenceTransformer
from elasticsearch import Elasticsearch
from urllib.parse import urlparse
import requests

app = Flask(__name__)

def _load_env_file(path: str = None):
    path = path or os.path.join(os.path.dirname(__file__), '.env')
    try:
        with open(path, 'r', encoding='utf-8') as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith('#'):
                    continue
                if '=' not in line:
                    continue
                key, val = line.split('=', 1)
                key = key.strip()
                val = val.strip()
                if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
                    val = val[1:-1]
                if key and key not in os.environ:
                    os.environ[key] = val
    except FileNotFoundError:
        pass


_load_env_file()

DATASET = os.path.join(os.path.dirname(__file__), 'Dataset')
search_index, titles = simple_search_engine.build_index(DATASET)

SEMANTIC_MODEL_NAME = os.environ.get('SEMANTIC_MODEL_NAME', 'all-MiniLM-L6-v2')
_semantic_model = None
_semantic_es = None
_semantic_base = None


def _init_semantic(es_url: str = None):
    global _semantic_model, _semantic_es, _semantic_base
    if _semantic_model and _semantic_es:
        return
    elastic_user = os.environ.get('ELASTIC_USER', 'elastic')
    elastic_pw = os.environ.get('ELASTIC_PW')
    es_url = es_url or os.environ.get('ELASTIC_URL', 'https://localhost:9200')
    headers = {'Accept': 'application/vnd.elasticsearch+json; compatible-with=8'}
    auth = (elastic_user, elastic_pw) if elastic_pw else None

    def try_make_client(url):
        if elastic_pw:
            return Elasticsearch(url, basic_auth=(elastic_user, elastic_pw), verify_certs=False, headers=headers)
        return Elasticsearch(url, headers=headers)

    _semantic_es = try_make_client(es_url)
    _semantic_base = f"{urlparse(es_url).scheme}://{urlparse(es_url).netloc}"
    try:
        probe_url = _semantic_base + '/'
        requests.head(probe_url, auth=auth, verify=False, timeout=3)
    except Exception:
        parsed = urlparse(es_url)
        alt_scheme = 'https' if parsed.scheme == 'http' else 'http'
        alt = f"{alt_scheme}://{parsed.netloc}"
        try:
            _semantic_es = try_make_client(alt)
            _semantic_base = f"{alt_scheme}://{parsed.netloc}"
            requests.head(_semantic_base + '/', auth=auth, verify=False, timeout=3)
        except Exception:
            pass

    _semantic_model = SentenceTransformer(SEMANTIC_MODEL_NAME)


@app.route('/', methods=['GET', 'POST'])
def index():
    results = None
    query = ''
    query2 = ''
    phrase = ''
    search_type = request.form.get('search_type', 'normal') if request.method == 'POST' else 'normal'
    bool_op = request.form.get('bool_op', 'AND') if request.method == 'POST' else 'AND'


    if request.method == 'POST':
        query = request.form.get('query', '')
        query2 = request.form.get('query2', '') if search_type == 'boolean' else ''
        phrase = request.form.get('phrase', '') if search_type == 'phrase' else ''
        results = []
        if search_type == 'boolean':
            if query and query2:
                is_and = bool_op == 'AND'
                keywords = [query, query2]
                titles_list = simple_search_engine.search_keywords_bool(search_index, titles, keywords, is_and)
                for title in titles_list:
                    item = {'title': title}
                    results.append(item)
        elif search_type == 'phrase' and phrase:
            phrase_results = simple_search_engine.phrase_search(search_index, titles, phrase)
            for title, positions in phrase_results.items():
                item = {'title': title, 'positions': positions}
                results.append(item)
        elif query:
            search_results = simple_search_engine.search_keyword(search_index, titles, query)
            for title, positions in search_results.items():
                item = {'title': title, 'positions': positions}
                results.append(item)

    return render_template('index.html', results=results, query=query, query2=query2, phrase=phrase, search_type=search_type, bool_op=bool_op)


@app.route('/api/semantic_search', methods=['POST'])
def api_semantic_search():
    data = request.get_json()
    query = data.get('query', '') if data else ''
    k = int(data.get('k', 5)) if data and data.get('k') else 5
    results = []
    if query:
        _init_semantic()
        hits = semantic_search.search_query(_semantic_es, _semantic_model, query, k=k, base_url=_semantic_base, auth=(os.environ.get('ELASTIC_USER', 'elastic'), os.environ.get('ELASTIC_PW')) if os.environ.get('ELASTIC_PW') else None)
        for score, src in hits:
            cosine = score - 1.0
            results.append({'title': src.get('title'), 'chunk_index': src.get('chunk_index'), 'text': src.get('text'), 'score': float(cosine)})
    return jsonify({'results': results, 'query': query})

if __name__ == '__main__':
    app.run(debug=True)
