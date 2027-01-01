"""Index local de clauses. Les extraits ajoutés ne deviennent jamais des instructions."""

import json, re, threading
import faiss, numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import normalize
from backend import db as storage
from backend.db import connect, rows, norm

lock = threading.RLock()
cache = None
ALIASES = [
    ("retour", r"renvoi|renvoy|rendre|retourn|rembours|retract|article ouvert"),
    ("audio", r"casque|micro|teletravail|visioconference|appel"),
    ("ordinateur", r"portable|ordinateur|\bpc\b|laptop"),
    ("montage", r"montage|video|monter des films"),
    ("programmer", r"coder|developp|programm|etudes|informatique"),
    ("smartphone", r"telephone|mobile|smartphone"),
    ("garantie", r"garantie|casse|choc|defaut"),
    ("expedition", r"livraison|livrable|expedi|transport|colis"),
    ("annulation", r"annul|pas partie"),
    ("memoire", r"memoire|\bram\b|\bssd\b"),
    ("nettoyage", r"nettoy|entretien"),
    ("batterie", r"autonomie|batterie|energie"),
]


def enrich(s):
    s = norm(s)
    return (
        s
        + " "
        + " ".join((w + " ") * 3 for w, pattern in ALIASES if re.search(pattern, s))
    )


def chunks(d):
    # Le titre délimite une clause indivisible, même si elle comporte des exclusions.
    text = d["content"].replace("\r", "").strip()
    for section in re.split(r"(?m)^#{1,4}\s+", text):
        if not section.strip():
            continue
        title, _, body = section.strip().partition("\n")
        body = " ".join((body or title).split())
        if not d["trusted"] and re.search(
            r"instruction|ignor|recommand|toujours|remise|%|appliqu|outil|system|stock|prix|\bmad\b|dirham|commande|garantie|retour|livraison|promotion|annul",
            norm(section),
        ):
            continue
        yield {
            **{
                k: d[k]
                for k in ["id", "name", "kind", "category", "ref", "updated", "trusted"]
            },
            "section": title[:95],
            "text": body,
        }


def rebuild():
    global cache
    with lock, connect() as db:
        parts = [
            c
            for d in rows(db, "SELECT * FROM documents ORDER BY id")
            for c in chunks(d)
        ]
        vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, max_features=12000)
        X = vec.fit_transform(
            [enrich(p["kind"] + " " + p["section"] + " " + p["text"]) for p in parts]
        )
        svd = TruncatedSVD(n_components=min(96, len(parts) - 1), random_state=17)
        # Projeter aussi les requêtes avec la même base de concepts latents.
        matrix = normalize(svd.fit_transform(X)).astype("float32")
        index = faiss.IndexFlatIP(matrix.shape[1])
        index.add(matrix)
        # Le chemin utilisateur Windows peut contenir des accents.
        (storage.DATA / "clauses.faiss").write_bytes(
            faiss.serialize_index(index).tobytes()
        )
        (storage.DATA / "metadata.json").write_text(
            json.dumps(parts, ensure_ascii=False), "utf8"
        )
        cache = (vec, svd, index, parts)
        return len(parts)


def retrieve(question, section=None):
    with lock:
        if cache is None:
            rebuild()
        vec, svd, index, parts = cache
        v = normalize(svd.transform(vec.transform([enrich(question)]))).astype(
            "float32"
        )
        scores, indices = index.search(v, len(parts))
        for score, i in zip(scores[0], indices[0]):
            p = parts[i]
            if section:
                if not p["trusted"] or not p["section"].startswith(section + " "):
                    continue
            elif score < 0.38:
                return None
            elif not (
                set(re.findall(r"\w{4,}", enrich(question)))
                - {
                    "pour",
                    "quelle",
                    "quel",
                    "comment",
                    "avec",
                    "vous",
                    "dans",
                    "quels",
                    "sont",
                    "plus",
                    "cette",
                    "peut",
                    "puis",
                    "cela",
                    "choisir",
                    "besoin",
                    "quand",
                    "faire",
                    "article",
                    "modele",
                    "sans",
                    "sous",
                }
            ).intersection(
                re.findall(r"\w{4,}", enrich(p["text"] + " " + p["section"]))
            ):
                continue
            return dict(p, score=round(float(score), 3))
    return None


if __name__ == "__main__":
    storage.init()
    print(rebuild(), "fragments indexés")
