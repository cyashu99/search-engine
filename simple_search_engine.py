import os
import re
from collections import defaultdict
from typing import Dict, List, Tuple

Titles = Dict[int, str]  # doc_id -> title
Index = Dict[str, Dict[int, List[int]]]  # word -> doc_id -> [word indices]

WORD_RE = re.compile(r"\b\w+\b")


def to_lower(s: str) -> str:
    return s.lower()


def build_index(dataset_dir: str) -> Tuple[Index, Titles]:

    index: Index = defaultdict(lambda: defaultdict(list))
    titles: Titles = {}

    doc_id = 0
    for root, _, files in os.walk(dataset_dir):
        for fname in sorted(files):
            if not fname.lower().endswith('.txt'):
                continue
            path = os.path.join(root, fname)
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    text = f.read()
            except Exception:
                with open(path, 'r', encoding='latin-1') as f:
                    text = f.read()

            titles[doc_id] = fname
            for wnum, m in enumerate(WORD_RE.finditer(text), start=1):
                word = to_lower(m.group())
                index[word][doc_id].append(wnum)
            doc_id += 1

    return index, titles


def search_keyword(index: Index, titles: Titles, keyword: str) -> Dict[str, List[str]]:
    m = WORD_RE.search(keyword)
    if not m:
        return {}
    kw = to_lower(m.group())
    out: Dict[str, List[str]] = {}
    doc_map = index.get(kw, {})
    for doc_id, word_nums in doc_map.items():
        title = titles[doc_id]
        word_positions: List[str] = []
        for n in word_nums:
            if 10 <= (n % 100) <= 20:
                suf = 'th'
            else:
                suf = {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')
            word_positions.append(f"{n}{suf} word")
        seen = set()
        uniq = []
        for p in word_positions:
            if p not in seen:
                seen.add(p)
                uniq.append(p)
        out[title] = uniq
    return out



def search_keywords_bool(index: Index, titles: Titles, keywords: List[str], isAnd: bool) -> List[str]:
    if not keywords:
        return {}

    norm_keys = []
    sets = []
    for k in keywords:
        m = WORD_RE.search(k)
        if not m:
            continue
        nk = to_lower(m.group())
        norm_keys.append(nk)
        sets.append(set(index.get(nk, {}).keys()))

    if not sets:
        return {}

    if isAnd:
        matched = set.intersection(*sets) if sets else set()
    else:
        matched = set.union(*sets) if sets else set()

    titles_list: List[str] = [titles.get(doc_id, f'doc_{doc_id}') for doc_id in sorted(matched)]
    return titles_list


def phrase_search(index: Index, titles: Titles, phrase: str) -> Dict[str, List[int]]:
    words = [to_lower(w) for w in WORD_RE.findall(phrase)]
    if not words:
        return {}

    results: Dict[str, List[int]] = {}

    first = words[0]
    first_docs = index.get(first, {})
    for doc_id in first_docs.keys():
        pos_sets: List[set] = []
        missing = False
        for w in words:
            nums = index.get(w, {}).get(doc_id)
            if not nums:
                missing = True
                break
            pos_sets.append(set(nums))
        if missing:
            continue

        matches: List[int] = []
        for p in sorted(index[first].get(doc_id, [])):
            ok = True
            for offset in range(1, len(words)):
                if (p + offset) not in pos_sets[offset]:
                    ok = False
                    break
            if ok:
                matches.append(p)

        if matches:
            title = titles.get(doc_id, f'doc_{doc_id}')
            results[title] = sorted(set(matches))

    return results


if __name__ == '__main__':
    DATASET = os.path.join('.', 'Dataset')
    index, titles = build_index(DATASET)
    print(f'Indexed {len(titles)} documents, {len(index)} unique terms')

    kw = 'Adventure'
    res = search_keyword(index, titles, kw)
    
    for title, positions in res.items():
        print(f'"{title}" : {positions}')
    
    words = ["Porlock", "writing"]
    res = search_keywords_bool(index, titles, words, False)
    
    for title in res:
        print(title)

    res = phrase_search(index, titles, "New York")

    print(res)
