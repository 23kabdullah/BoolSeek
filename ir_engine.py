"""
ir_engine.py
============
Boolean Information Retrieval Engine
- Preprocessing pipeline (tokenization, case folding, stopword removal, stemming)
- Inverted Index with posting lists
- Positional Index for proximity queries
- Boolean Query Processor (AND, OR, NOT, proximity /k)
"""

import os
import re
import json
from collections import defaultdict


# ─────────────────────────────────────────────
# 0. PURE-PYTHON PORTER STEMMER
#    (No external dependencies needed)
# ─────────────────────────────────────────────

class PorterStemmer:
    """
    Minimal Porter Stemmer implementation (no external libraries).
    Sufficient for assignment-level IR tasks.
    """

    VOWELS = frozenset('aeiou')

    def _is_vowel(self, word, i):
        c = word[i]
        if c in self.VOWELS:
            return True
        if c == 'y' and i > 0:
            return word[i-1] not in self.VOWELS
        return False

    def _measure(self, stem):
        """Count VC sequences (m)."""
        n, i, prev_vowel = 0, 0, False
        while i < len(stem):
            is_v = self._is_vowel(stem, i)
            if is_v:
                prev_vowel = True
            else:
                if prev_vowel:
                    n += 1
                prev_vowel = False
            i += 1
        return n

    def _has_vowel(self, stem):
        return any(self._is_vowel(stem, i) for i in range(len(stem)))

    def _ends_double_consonant(self, word):
        if len(word) >= 2 and word[-1] == word[-2]:
            return word[-1] not in self.VOWELS
        return False

    def _ends_cvc(self, word):
        if len(word) < 3:
            return False
        c1 = not self._is_vowel(word, -3)
        v  =     self._is_vowel(word, -2)
        c2 = not self._is_vowel(word, -1)
        return c1 and v and c2 and word[-1] not in 'wxy'

    def _replace_suffix(self, word, suffix, replacement, min_m=0):
        if word.endswith(suffix):
            stem = word[:-len(suffix)]
            if self._measure(stem) > min_m:
                return stem + replacement
        return word

    def stem(self, word: str) -> str:
        word = word.lower()
        if len(word) <= 2:
            return word

        # Step 1a
        if word.endswith('sses'):   word = word[:-2]
        elif word.endswith('ies'):  word = word[:-2]
        elif word.endswith('ss'):   pass
        elif word.endswith('s'):    word = word[:-1]

        # Step 1b
        if word.endswith('eed'):
            if self._measure(word[:-3]) > 0:
                word = word[:-1]
        elif word.endswith('ed'):
            stem = word[:-2]
            if self._has_vowel(stem):
                word = stem
                if   word.endswith('at'): word += 'e'
                elif word.endswith('bl'): word += 'e'
                elif word.endswith('iz'): word += 'e'
                elif self._ends_double_consonant(word) and word[-1] not in 'lsz':
                    word = word[:-1]
                elif self._measure(word) == 1 and self._ends_cvc(word):
                    word += 'e'
        elif word.endswith('ing'):
            stem = word[:-3]
            if self._has_vowel(stem):
                word = stem
                if   word.endswith('at'): word += 'e'
                elif word.endswith('bl'): word += 'e'
                elif word.endswith('iz'): word += 'e'
                elif self._ends_double_consonant(word) and word[-1] not in 'lsz':
                    word = word[:-1]
                elif self._measure(word) == 1 and self._ends_cvc(word):
                    word += 'e'

        # Step 1c
        if word.endswith('y') and self._has_vowel(word[:-1]):
            word = word[:-1] + 'i'

        # Step 2
        step2 = [
            ('ational','ate'),('tional','tion'),('enci','ence'),('anci','ance'),
            ('izer','ize'),('abli','able'),('alli','al'),('entli','ent'),
            ('eli','e'),('ousli','ous'),('ization','ize'),('ation','ate'),
            ('ator','ate'),('alism','al'),('iveness','ive'),('fulness','ful'),
            ('ousness','ous'),('aliti','al'),('iviti','ive'),('biliti','ble'),
        ]
        for s, r in step2:
            if word.endswith(s):
                stem = word[:-len(s)]
                if self._measure(stem) > 0:
                    word = stem + r
                break

        # Step 3
        step3 = [
            ('icate','ic'),('ative',''),('alize','al'),
            ('iciti','ic'),('ical','ic'),('ful',''),('ness',''),
        ]
        for s, r in step3:
            if word.endswith(s):
                stem = word[:-len(s)]
                if self._measure(stem) > 0:
                    word = stem + r
                break

        # Step 4
        step4 = [
            'al','ance','ence','er','ic','able','ible','ant','ement',
            'ment','ent','ion','ou','ism','ate','iti','ous','ive','ize',
        ]
        for s in step4:
            if word.endswith(s):
                stem = word[:-len(s)]
                if s == 'ion' and stem and stem[-1] in 'st':
                    if self._measure(stem) > 1:
                        word = stem
                elif self._measure(stem) > 1:
                    word = stem
                break

        # Step 5a
        if word.endswith('e'):
            stem = word[:-1]
            if self._measure(stem) > 1:
                word = stem
            elif self._measure(stem) == 1 and not self._ends_cvc(stem):
                word = stem

        # Step 5b
        if self._measure(word) > 1 and self._ends_double_consonant(word) and word.endswith('l'):
            word = word[:-1]

        return word


# ─────────────────────────────────────────────
# 1. PREPROCESSOR
# ─────────────────────────────────────────────

class Preprocessor:
    """Handles tokenization, case folding, stopword removal, and stemming."""

    def __init__(self, stopword_file: str = None):
        self.stemmer = PorterStemmer()
        self.stopwords = set()
        if stopword_file and os.path.exists(stopword_file):
            self._load_stopwords(stopword_file)

    def _load_stopwords(self, filepath: str):
        """Load stopwords from a file (one per line)."""
        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
            for line in f:
                word = line.strip().lower()
                if word:
                    self.stopwords.add(word)

    def tokenize(self, text: str) -> list:
        """
        Full preprocessing pipeline:
        1. Case folding (lowercase)
        2. Tokenization (remove punctuation, split on whitespace)
        3. Stopword removal
        4. Stemming (Porter Stemmer)
        Returns: list of (token, position) tuples
        """
        # Case folding
        text = text.lower()
        # Tokenize: keep only alphabetic tokens
        raw_tokens = re.findall(r'[a-z]+', text)
        result = []
        pos = 0
        for token in raw_tokens:
            # Remove stopwords
            if token not in self.stopwords:
                # Stem
                stemmed = self.stemmer.stem(token)
                result.append((stemmed, pos))
            pos += 1
        return result

    def process_query_term(self, term: str) -> str:
        """Preprocess a single query term (lowercase + stem, no stopword removal)."""
        return self.stemmer.stem(term.lower())


# ─────────────────────────────────────────────
# 2. DOCUMENT LOADER
# ─────────────────────────────────────────────

class DocumentLoader:
    """Loads all .txt documents from a given folder."""

    def __init__(self, folder_path: str):
        self.folder_path = folder_path
        self.documents = {}   # doc_id (int) -> (filename, raw_text)

    def load(self):
        """
        Load all speech_N.txt files.
        Assigns doc_id = N (extracted from filename).
        Falls back to sequential IDs for non-standard filenames.
        """
        files = sorted([f for f in os.listdir(self.folder_path) if f.endswith('.txt')])
        for filename in files:
            # Try to extract numeric ID from filename like speech_12.txt
            match = re.search(r'(\d+)', filename)
            doc_id = int(match.group(1)) if match else len(self.documents)
            filepath = os.path.join(self.folder_path, filename)
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                text = f.read()
            self.documents[doc_id] = (filename, text)
        return self.documents


# ─────────────────────────────────────────────
# 3. INVERTED INDEX
# ─────────────────────────────────────────────

class InvertedIndex:
    """
    Classic inverted index: term -> sorted list of doc_ids (posting list).
    Binary presence model: a term is either in a doc (1) or not (0).
    """

    def __init__(self):
        # term -> sorted list of doc_ids
        self.index = defaultdict(set)
        self.doc_count = 0
        self.all_doc_ids = set()

    def build(self, documents: dict, preprocessor: Preprocessor):
        """Build the inverted index from a document dict."""
        self.all_doc_ids = set(documents.keys())
        self.doc_count = len(documents)

        for doc_id, (filename, text) in documents.items():
            tokens = preprocessor.tokenize(text)
            for (term, _) in tokens:
                self.index[term].add(doc_id)

        # Convert sets to sorted lists for efficient set operations
        self.index = {term: sorted(list(doc_ids))
                      for term, doc_ids in self.index.items()}

    def get_posting(self, term: str) -> list:
        """Return sorted posting list for a term."""
        return self.index.get(term, [])

    def save(self, filepath: str):
        """Persist the index to disk using JSON."""
        data = {
            'index': self.index,
            'all_doc_ids': sorted(list(self.all_doc_ids)),
            'doc_count': self.doc_count
        }
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)

    def load(self, filepath: str):
        """Load the index from disk."""
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        self.index = data['index']
        self.all_doc_ids = set(data['all_doc_ids'])
        self.doc_count = data['doc_count']

    def vocabulary_size(self) -> int:
        return len(self.index)


# ─────────────────────────────────────────────
# 4. POSITIONAL INDEX
# ─────────────────────────────────────────────

class PositionalIndex:
    """
    Positional index: term -> { doc_id -> [positions] }
    Supports proximity queries: t1 t2 /k (within k words of each other)
    """

    def __init__(self):
        # term -> { doc_id (str) -> [positions] }
        self.index = defaultdict(lambda: defaultdict(list))

    def build(self, documents: dict, preprocessor: Preprocessor):
        """Build the positional index."""
        for doc_id, (filename, text) in documents.items():
            tokens = preprocessor.tokenize(text)
            for (term, position) in tokens:
                self.index[term][doc_id].append(position)

        # Convert defaultdicts to plain dicts for serialization
        self.index = {
            term: {str(doc_id): positions for doc_id, positions in doc_map.items()}
            for term, doc_map in self.index.items()
        }

    def get_positions(self, term: str, doc_id) -> list:
        """Return positions of term in a given doc."""
        doc_map = self.index.get(term, {})
        return doc_map.get(str(doc_id), [])

    def get_docs(self, term: str) -> set:
        """Return set of doc_ids that contain the term."""
        return set(int(k) for k in self.index.get(term, {}).keys())

    def proximity_search(self, term1: str, term2: str, k: int) -> list:
        """
        Find all docs where term1 and term2 appear within k positions of each other.
        Returns sorted list of matching doc_ids.
        """
        docs1 = self.get_docs(term1)
        docs2 = self.get_docs(term2)
        common_docs = docs1 & docs2
        result = []

        for doc_id in common_docs:
            positions1 = self.get_positions(term1, doc_id)
            positions2 = self.get_positions(term2, doc_id)
            # Check if any pair of positions is within k
            if self._within_k(positions1, positions2, k):
                result.append(doc_id)

        return sorted(result)

    def _within_k(self, pos1: list, pos2: list, k: int) -> bool:
        """Two-pointer check: any pair (p1, p2) with |p1 - p2| <= k."""
        i, j = 0, 0
        while i < len(pos1) and j < len(pos2):
            diff = abs(pos1[i] - pos2[j])
            if diff <= k:
                return True
            elif pos1[i] < pos2[j]:
                i += 1
            else:
                j += 1
        return False

    def save(self, filepath: str):
        """Persist the positional index to disk."""
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(self.index, f, indent=2)

    def load(self, filepath: str):
        """Load positional index from disk."""
        with open(filepath, 'r', encoding='utf-8') as f:
            self.index = json.load(f)


# ─────────────────────────────────────────────
# 5. BOOLEAN QUERY PROCESSOR
# ─────────────────────────────────────────────

class BooleanQueryProcessor:
    """
    Processes ALL Boolean query forms required by the assignment:

    Simple Queries:
      t1                          single term lookup
      NOT t1                      complement of posting list

    Simple Boolean (2-term):
      t1 AND t2                   intersection
      t1 OR  t2                   union
      t1 AND NOT t2               t1 minus t2
      NOT t1 AND t2               t2 minus t1  (same as above, different order)

    Complex Boolean (3-term):
      t1 AND t2 AND t3            intersection of three
      t1 OR  t2 OR  t3            union of three
      t1 AND t2 OR  t3            (t1 AND t2) OR t3
      t1 OR  t2 AND t3            t1 OR (t2 AND t3)
      t1 AND NOT t2 AND NOT t3    t1 minus t2 minus t3

    Grouped / Nested:
      t1 AND (t2 OR  t3)          t1 AND (t2 OR t3)
      t1 AND (t2 OR  t3 OR t4)    t1 AND union-of-group
      t1 OR  (t2 AND t3)          t1 OR (t2 AND t3)
      NOT (t1 AND t2)             complement of intersection

    Phrase Query:
      Hillary Clinton             two bare words → treated as AND

    Proximity Query:
      t1 t2 /k                    t1 and t2 within k words of each other
    """

    def __init__(self, inv_index: InvertedIndex,
                 pos_index: PositionalIndex,
                 preprocessor: Preprocessor):
        self.inv  = inv_index
        self.pos  = pos_index
        self.prep = preprocessor

    # ── Public entry point ─────────────────────────────────────────────────

    def execute(self, query: str):
        """
        Parse and execute a query string.
        Returns (sorted list of doc_ids, human-readable explanation).
        """
        query = query.strip()

        # ── 1. Proximity query:  t1 t2 /k  ───────────────────────────────
        m = re.match(r'^(\S+)\s+(\S+)\s*/(\d+)$', query, re.IGNORECASE)
        if m:
            t1_raw, t2_raw, k = m.group(1), m.group(2), int(m.group(3))
            t1 = self.prep.process_query_term(t1_raw)
            t2 = self.prep.process_query_term(t2_raw)
            result = self.pos.proximity_search(t1, t2, k)
            return result, f"Proximity: '{t1_raw}' AND '{t2_raw}' within {k} word(s)"

        # ── 2. NOT (t1 AND t2)  ───────────────────────────────────────────
        m = re.match(r'^NOT\s*\(\s*(\w+)\s+AND\s+(\w+)\s*\)$', query, re.IGNORECASE)
        if m:
            t1 = self.prep.process_query_term(m.group(1))
            t2 = self.prep.process_query_term(m.group(2))
            both = set(self.inv.get_posting(t1)) & set(self.inv.get_posting(t2))
            result = sorted(self.inv.all_doc_ids - both)
            return result, f"NOT ({m.group(1)} AND {m.group(2)})"

        # ── 3. NOT (t1 OR t2)  ────────────────────────────────────────────
        m = re.match(r'^NOT\s*\(\s*(\w+)\s+OR\s+(\w+)\s*\)$', query, re.IGNORECASE)
        if m:
            t1 = self.prep.process_query_term(m.group(1))
            t2 = self.prep.process_query_term(m.group(2))
            either = set(self.inv.get_posting(t1)) | set(self.inv.get_posting(t2))
            result = sorted(self.inv.all_doc_ids - either)
            return result, f"NOT ({m.group(1)} OR {m.group(2)})"

        # ── 4. t1 AND (t2 OR t3 [OR t4 ...])  ────────────────────────────
        m = re.match(r'^(\w+)\s+AND\s+\(\s*(.*?)\s*\)$', query, re.IGNORECASE)
        if m:
            t1    = self.prep.process_query_term(m.group(1))
            inner = m.group(2)
            # inner must be OR-connected terms
            raw_inner = [t.strip() for t in re.split(r'\s+OR\s+', inner, flags=re.IGNORECASE)]
            s1 = set(self.inv.get_posting(t1))
            union_inner = set()
            for t in raw_inner:
                union_inner |= set(self.inv.get_posting(self.prep.process_query_term(t)))
            result = sorted(s1 & union_inner)
            return result, f"{m.group(1)} AND ({inner})"

        # ── 5. t1 OR (t2 AND t3)  ─────────────────────────────────────────
        m = re.match(r'^(\w+)\s+OR\s+\(\s*(\w+)\s+AND\s+(\w+)\s*\)$', query, re.IGNORECASE)
        if m:
            t1 = self.prep.process_query_term(m.group(1))
            t2 = self.prep.process_query_term(m.group(2))
            t3 = self.prep.process_query_term(m.group(3))
            s1 = set(self.inv.get_posting(t1))
            s23 = set(self.inv.get_posting(t2)) & set(self.inv.get_posting(t3))
            result = sorted(s1 | s23)
            return result, f"{m.group(1)} OR ({m.group(2)} AND {m.group(3)})"

        # ── 6. (t1 OR t2) AND t3  ─────────────────────────────────────────
        m = re.match(r'^\(\s*(\w+)\s+OR\s+(\w+)\s*\)\s+AND\s+(\w+)$', query, re.IGNORECASE)
        if m:
            t1 = self.prep.process_query_term(m.group(1))
            t2 = self.prep.process_query_term(m.group(2))
            t3 = self.prep.process_query_term(m.group(3))
            s12 = set(self.inv.get_posting(t1)) | set(self.inv.get_posting(t2))
            s3  = set(self.inv.get_posting(t3))
            result = sorted(s12 & s3)
            return result, f"({m.group(1)} OR {m.group(2)}) AND {m.group(3)}"

        # ── Now handle token-based queries ────────────────────────────────
        tokens = query.split()

        # ── 7. Single term  ───────────────────────────────────────────────
        if len(tokens) == 1:
            term = self.prep.process_query_term(tokens[0])
            result = list(self.inv.get_posting(term))
            return result, f"Single term '{tokens[0]}' → stemmed '{term}'"

        # ── 8. NOT t1  ────────────────────────────────────────────────────
        if len(tokens) == 2 and tokens[0].upper() == 'NOT':
            term = self.prep.process_query_term(tokens[1])
            result = sorted(self.inv.all_doc_ids - set(self.inv.get_posting(term)))
            return result, f"NOT '{tokens[1]}'"

        # ── 9. Phrase query (two bare words → AND)  ───────────────────────
        if len(tokens) == 2 and tokens[0].upper() not in ('AND','OR','NOT') \
                             and tokens[1].upper() not in ('AND','OR','NOT'):
            t1 = self.prep.process_query_term(tokens[0])
            t2 = self.prep.process_query_term(tokens[1])
            result = sorted(set(self.inv.get_posting(t1)) & set(self.inv.get_posting(t2)))
            return result, f"Phrase query: '{tokens[0]}' AND '{tokens[1]}'"

        # ── 10. t1 AND t2  ────────────────────────────────────────────────
        if len(tokens) == 3 and tokens[1].upper() == 'AND':
            t1 = self.prep.process_query_term(tokens[0])
            t2 = self.prep.process_query_term(tokens[2])
            result = sorted(set(self.inv.get_posting(t1)) & set(self.inv.get_posting(t2)))
            return result, f"'{tokens[0]}' AND '{tokens[2]}'"

        # ── 11. t1 OR t2  ─────────────────────────────────────────────────
        if len(tokens) == 3 and tokens[1].upper() == 'OR':
            t1 = self.prep.process_query_term(tokens[0])
            t2 = self.prep.process_query_term(tokens[2])
            result = sorted(set(self.inv.get_posting(t1)) | set(self.inv.get_posting(t2)))
            return result, f"'{tokens[0]}' OR '{tokens[2]}'"

        # ── 12. t1 AND NOT t2  (difference)  ─────────────────────────────
        if len(tokens) == 4 and tokens[1].upper() == 'AND' and tokens[2].upper() == 'NOT':
            t1 = self.prep.process_query_term(tokens[0])
            t2 = self.prep.process_query_term(tokens[3])
            result = sorted(set(self.inv.get_posting(t1)) - set(self.inv.get_posting(t2)))
            return result, f"'{tokens[0]}' AND NOT '{tokens[3]}'"

        # ── 13. NOT t1 AND t2  (same as t2 AND NOT t1)  ──────────────────
        if len(tokens) == 4 and tokens[0].upper() == 'NOT' and tokens[2].upper() == 'AND':
            t1 = self.prep.process_query_term(tokens[1])
            t2 = self.prep.process_query_term(tokens[3])
            result = sorted(set(self.inv.get_posting(t2)) - set(self.inv.get_posting(t1)))
            return result, f"NOT '{tokens[1]}' AND '{tokens[3]}'"

        # ── 14. t1 AND t2 AND t3  ─────────────────────────────────────────
        if len(tokens) == 5 and tokens[1].upper() == 'AND' and tokens[3].upper() == 'AND':
            t1 = self.prep.process_query_term(tokens[0])
            t2 = self.prep.process_query_term(tokens[2])
            t3 = self.prep.process_query_term(tokens[4])
            result = sorted(set(self.inv.get_posting(t1)) &
                            set(self.inv.get_posting(t2)) &
                            set(self.inv.get_posting(t3)))
            return result, f"'{tokens[0]}' AND '{tokens[2]}' AND '{tokens[4]}'"

        # ── 15. t1 OR t2 OR t3  ───────────────────────────────────────────
        if len(tokens) == 5 and tokens[1].upper() == 'OR' and tokens[3].upper() == 'OR':
            t1 = self.prep.process_query_term(tokens[0])
            t2 = self.prep.process_query_term(tokens[2])
            t3 = self.prep.process_query_term(tokens[4])
            result = sorted(set(self.inv.get_posting(t1)) |
                            set(self.inv.get_posting(t2)) |
                            set(self.inv.get_posting(t3)))
            return result, f"'{tokens[0]}' OR '{tokens[2]}' OR '{tokens[4]}'"

        # ── 16. t1 AND t2 OR t3  →  (t1 AND t2) OR t3  ───────────────────
        if len(tokens) == 5 and tokens[1].upper() == 'AND' and tokens[3].upper() == 'OR':
            t1 = self.prep.process_query_term(tokens[0])
            t2 = self.prep.process_query_term(tokens[2])
            t3 = self.prep.process_query_term(tokens[4])
            s12 = set(self.inv.get_posting(t1)) & set(self.inv.get_posting(t2))
            s3  = set(self.inv.get_posting(t3))
            result = sorted(s12 | s3)
            return result, f"('{tokens[0]}' AND '{tokens[2]}') OR '{tokens[4]}'"

        # ── 17. t1 OR t2 AND t3  →  t1 OR (t2 AND t3)  ───────────────────
        if len(tokens) == 5 and tokens[1].upper() == 'OR' and tokens[3].upper() == 'AND':
            t1 = self.prep.process_query_term(tokens[0])
            t2 = self.prep.process_query_term(tokens[2])
            t3 = self.prep.process_query_term(tokens[4])
            s1  = set(self.inv.get_posting(t1))
            s23 = set(self.inv.get_posting(t2)) & set(self.inv.get_posting(t3))
            result = sorted(s1 | s23)
            return result, f"'{tokens[0]}' OR ('{tokens[2]}' AND '{tokens[4]}')"

        # ── 18. t1 AND NOT t2 AND NOT t3  ────────────────────────────────
        if (len(tokens) == 7 and
                tokens[1].upper() == 'AND' and tokens[2].upper() == 'NOT' and
                tokens[4].upper() == 'AND' and tokens[5].upper() == 'NOT'):
            t1 = self.prep.process_query_term(tokens[0])
            t2 = self.prep.process_query_term(tokens[3])
            t3 = self.prep.process_query_term(tokens[6])
            result = sorted(set(self.inv.get_posting(t1)) -
                            set(self.inv.get_posting(t2)) -
                            set(self.inv.get_posting(t3)))
            return result, f"'{tokens[0]}' AND NOT '{tokens[3]}' AND NOT '{tokens[6]}'"

        # ── Fallback ──────────────────────────────────────────────────────
        return [], (f"Query not recognised. Supported forms:\n"
                    f"  t1 | NOT t1 | t1 AND/OR t2 | t1 AND NOT t2 |\n"
                    f"  t1 AND t2 AND t3 | t1 OR t2 OR t3 |\n"
                    f"  t1 AND (t2 OR t3) | NOT(t1 AND t2) | t1 t2 /k")


# ─────────────────────────────────────────────
# 6. IR SYSTEM (ties everything together)
# ─────────────────────────────────────────────

class IRSystem:
    """
    Top-level system that manages building, saving, loading,
    and querying the IR indexes.
    """

    INVERTED_INDEX_FILE = "inverted_index.json"
    POSITIONAL_INDEX_FILE = "positional_index.json"
    METADATA_FILE = "metadata.json"

    def __init__(self, speech_folder: str, stopword_file: str, index_dir: str = "."):
        self.speech_folder = speech_folder
        self.stopword_file = stopword_file
        self.index_dir = index_dir

        self.preprocessor = Preprocessor(stopword_file)
        self.inv_index = InvertedIndex()
        self.pos_index = PositionalIndex()
        self.documents = {}   # doc_id -> (filename, text)
        self.processor = None

    def _index_path(self, filename):
        return os.path.join(self.index_dir, filename)

    def build_indexes(self):
        """Load documents and build both indexes."""
        loader = DocumentLoader(self.speech_folder)
        self.documents = loader.load()
        print(f"Loaded {len(self.documents)} documents.")

        print("Building inverted index...")
        self.inv_index.build(self.documents, self.preprocessor)

        print("Building positional index...")
        self.pos_index.build(self.documents, self.preprocessor)

        self.processor = BooleanQueryProcessor(
            self.inv_index, self.pos_index, self.preprocessor)

        print(f"Vocabulary size: {self.inv_index.vocabulary_size()} terms")

    def save_indexes(self):
        """Persist indexes and metadata to disk."""
        os.makedirs(self.index_dir, exist_ok=True)
        self.inv_index.save(self._index_path(self.INVERTED_INDEX_FILE))
        self.pos_index.save(self._index_path(self.POSITIONAL_INDEX_FILE))

        # Save document metadata (filenames)
        meta = {str(doc_id): filename
                for doc_id, (filename, _) in self.documents.items()}
        with open(self._index_path(self.METADATA_FILE), 'w') as f:
            json.dump(meta, f, indent=2)

        print(f"Indexes saved to '{self.index_dir}/'")

    def load_indexes(self):
        """Load pre-built indexes from disk."""
        self.inv_index.load(self._index_path(self.INVERTED_INDEX_FILE))
        self.pos_index.load(self._index_path(self.POSITIONAL_INDEX_FILE))

        with open(self._index_path(self.METADATA_FILE), 'r') as f:
            meta = json.load(f)
        # Rebuild document stubs (no text needed for querying)
        self.documents = {int(k): (v, "") for k, v in meta.items()}

        self.processor = BooleanQueryProcessor(
            self.inv_index, self.pos_index, self.preprocessor)
        print(f"Indexes loaded. {len(self.documents)} docs, "
              f"{self.inv_index.vocabulary_size()} terms.")

    def indexes_exist(self) -> bool:
        return (os.path.exists(self._index_path(self.INVERTED_INDEX_FILE)) and
                os.path.exists(self._index_path(self.POSITIONAL_INDEX_FILE)) and
                os.path.exists(self._index_path(self.METADATA_FILE)))

    def query(self, query_str: str):
        """Execute a query string. Returns (doc_ids, explanation)."""
        if self.processor is None:
            return [], "System not initialized."
        return self.processor.execute(query_str)

    def get_filename(self, doc_id: int) -> str:
        if doc_id in self.documents:
            return self.documents[doc_id][0]
        return f"speech_{doc_id}.txt"

    def stats(self) -> dict:
        return {
            'num_docs': len(self.documents),
            'vocab_size': self.inv_index.vocabulary_size(),
            'num_stopwords': len(self.preprocessor.stopwords),
        }