# Copyright 2026 Kishal
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import os
import json
import faiss
import numpy as np
import logging

# shut up, libraries
os.environ['TRANSFORMERS_VERBOSITY'] = 'error'
os.environ['TRANSFORMERS_NO_ADVISORY_WARNINGS'] = '1'
os.environ['HF_HUB_DISABLE_SYMLINKS_WARNING'] = '1'


logging.getLogger("transformers").setLevel(logging.ERROR)
logging.getLogger("huggingface_hub").setLevel(logging.ERROR)
logging.getLogger("sentence_transformers").setLevel(logging.ERROR)

from sentence_transformers import SentenceTransformer
from transformers import logging as transformers_logging
transformers_logging.set_verbosity_error()

# kill tqdm progress bars (the "loading weights" noise)
from tqdm import tqdm
from functools import partialmethod
tqdm.__init__ = partialmethod(tqdm.__init__, disable=True)

from config import EMBED_MODEL, INDEX_PATH, METADATA_PATH

# squared L2 on MiniLM embeddings, measured on sample queries with 500-char chunks: on-topic best
# hits 0.37-1.0 with useful ones up to ~1.2, off-topic ones (pizza, capitals, python sorting) 1.41 and up.
# Re-measure both if CHUNK_CHARS or the embed model changes.
MAX_DISTANCE = 1.25
WIKI_BONUS = 0.05

class HyprVectorStore:
    def __init__(self):
        self.model = SentenceTransformer(EMBED_MODEL)
        self.index = None
        self.metadata = []

    def load_metadata(self):
        with open(METADATA_PATH, 'r') as f:
            self.metadata = json.load(f)

    def create_index(self):
        print(f"Generating embeddings for {len(self.metadata)} chunks...")
        contents = [item['content'] for item in self.metadata]
        embeddings = self.model.encode(contents, show_progress_bar=True)
        
        embeddings = np.array(embeddings).astype('float32')
        
        dimension = embeddings.shape[1]
        self.index = faiss.IndexFlatL2(dimension)
        self.index.add(embeddings)
        
        faiss.write_index(self.index, INDEX_PATH)
        print(f"Index saved to {INDEX_PATH}")

    def load_index(self):
        try:
            self.index = faiss.read_index(INDEX_PATH)
            self.load_metadata()
            return True
        except Exception as e:
            print(f"Warning: Could not load index from {INDEX_PATH}: {e}")
            return False

    def search(self, query, k=5):
        if self.index is None:
            if not self.load_index():
                return []
        
        query_vector = self.model.encode([query]).astype('float32')
        fetch_k = min(len(self.metadata), max(k * 6, k))
        distances, indices = self.index.search(query_vector, fetch_k)
        
        scored = []
        for pos, idx in enumerate(indices[0]):
            dist = float(distances[0][pos])
            # faiss pads with -1 when it has fewer hits; far hits are unrelated text
            if 0 <= idx < len(self.metadata) and dist <= MAX_DISTANCE:
                item = dict(self.metadata[idx])
                item["_distance"] = dist
                scored.append(item)

        # nearest first; the wiki is the canonical syntax, so it wins close calls but not clear losses
        scored.sort(key=lambda x: x["_distance"] - (WIKI_BONUS if x.get("priority") == 1 else 0))

        results = []
        seen = set()
        for item in scored:
            key = (item.get('source', ''), item.get('content', ''))
            if key in seen:
                continue
            seen.add(key)
            item.pop("_distance", None)
            results.append(item)
            if len(results) >= k:
                break

        return results

if __name__ == "__main__":
    store = HyprVectorStore()
    store.load_metadata()
    store.create_index()
