import json
import os
import re
import time
from functools import lru_cache
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from core import store as s

VISIBLE = "p.status='Published' AND d.status='Published' AND d.processing='Parsed'"
CORPUS = f"""SELECT k.*,p.title,p.category,d.filename,d.fields,d.verification FROM chunks k
JOIN policies p ON p.id=k.policy_id JOIN documents d ON d.id=k.document_id WHERE {VISIBLE} ORDER BY k.id"""


def version():
    return s.rows("SELECT version FROM app_metadata")[0]["version"]


@lru_cache(maxsize=2)
def build(path, revision):
    corpus = s.rows(CORPUS)
    model = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
    try:
        matrix = model.fit_transform([r["text"] for r in corpus])
    except ValueError:
        matrix = None
    with s.db() as connection:
        connection.execute(
            "UPDATE app_metadata SET rebuilt=? WHERE version=?", (s.now(), revision)
        )
    return corpus, model, matrix


def index():
    return build(str(s.DATA), version())


def passages(query):
    corpus, model, matrix = index()
    if not query.strip() or matrix is None:
        return []
    scores = cosine_similarity(model.transform([query]), matrix).ravel()
    return [
        dict(corpus[i], similarity=float(scores[i]))
        for i in np.argsort(-scores, kind="stable")
        if scores[i] >= float(os.getenv("POLICYAI_MIN_SIMILARITY", "0.07"))
    ]


def recommend(profile, log=True):
    start = time.perf_counter()
    category = profile.get("category", "")
    query = " ".join(
        str(profile.get(k, ""))
        for k in ("category", "occupation", "education", "area", "needs", "employment")
    )
    groups = {}
    for r in passages(query):
        group = groups.setdefault(r["policy_id"], [])
        if len(group) < 3:
            group.append(r)
    results = []
    for policy, evidence in groups.items():
        best = evidence[0]
        text = float(np.mean([r["similarity"] for r in evidence]))
        audience = json.loads(best["fields"]).get("Beneficiaries", "")
        tokens = lambda value: {
            w.rstrip("s") for w in re.findall(r"[a-z]{3,}", value.lower())
        }
        profile_words = tokens(
            profile.get("occupation", "") + " " + profile.get("education", "")
        )
        match = (
            float(bool(tokens(audience) & profile_words))
            if audience and profile_words
            else None
        )
        cat = float(best["category"] == category) if category else None
        parts = [(0.75, text), (0.15, cat), (0.10, match)]
        score = sum(w * v for w, v in parts if v is not None) / sum(
            w for w, v in parts if v is not None
        )
        if score < float(os.getenv("POLICYAI_MIN_RANK_SCORE", "0.10")):
            continue
        results.append(
            dict(
                policy=policy,
                text=text,
                category=cat,
                profile=match,
                score=score,
                evidence=evidence,
            )
        )
    results.sort(key=lambda r: -r["score"])
    if log:
        with s.db() as c:
            c.execute(
                "INSERT INTO recommendation_events VALUES(?,?,?,?)",
                (
                    s.now(),
                    category or "Any category",
                    len(results),
                    (time.perf_counter() - start) * 1000,
                ),
            )
    return results
