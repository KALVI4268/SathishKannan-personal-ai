import math
import unicodedata
from collections import Counter


def tokenize(text: str) -> list[str]:
    tokens = []
    current = []
    for character in text.lower():
        category = unicodedata.category(character)
        if category[0] in {"L", "M", "N"} or character == "_":
            current.append(character)
        elif current:
            tokens.append("".join(current))
            current = []
    if current:
        tokens.append("".join(current))
    return tokens


def rank_documents(query: str, documents: list[dict]) -> list[dict]:
    query_tokens = tokenize(query)
    if not query_tokens or not documents:
        return []
    document_tokens = [tokenize(document["text"]) for document in documents]
    document_frequency = Counter()
    for tokens in document_tokens:
        document_frequency.update(set(tokens))
    document_count = len(documents)
    default_idf = math.log((1 + document_count) / 1) + 1
    idf = {
        token: math.log((1 + document_count) / (1 + frequency)) + 1
        for token, frequency in document_frequency.items()
    }

    def vector(tokens: list[str]) -> dict[str, float]:
        counts = Counter(tokens)
        if not tokens:
            return {}
        return {
            token: (count / len(tokens)) * idf.get(token, default_idf)
            for token, count in counts.items()
        }

    query_vector = vector(query_tokens)
    query_norm = math.sqrt(sum(value * value for value in query_vector.values()))
    ranked = []
    for document, tokens in zip(documents, document_tokens):
        document_vector = vector(tokens)
        common = set(query_vector).intersection(document_vector)
        dot_product = sum(query_vector[token] * document_vector[token] for token in common)
        document_norm = math.sqrt(sum(value * value for value in document_vector.values()))
        denominator = query_norm * document_norm
        score = dot_product / denominator if denominator else 0
        if score > 0:
            ranked.append({"id": document["id"], "score": round(score, 6)})
    return sorted(ranked, key=lambda item: item["score"], reverse=True)


def rank_documents_bm25(query: str, documents: list[dict], k1: float = 1.5, b: float = 0.75) -> list[dict]:
    query_tokens = tokenize(query)
    if not query_tokens or not documents:
        return []
    document_tokens = [tokenize(document["text"]) for document in documents]
    document_count = len(documents)
    average_length = sum(len(tokens) for tokens in document_tokens) / max(1, document_count)
    document_frequency = Counter()
    for tokens in document_tokens:
        document_frequency.update(set(tokens))
    ranked = []
    for document, tokens in zip(documents, document_tokens):
        if not tokens:
            continue
        frequencies = Counter(tokens)
        score = 0.0
        for token in query_tokens:
            frequency = frequencies.get(token, 0)
            if not frequency:
                continue
            inverse_frequency = math.log(1 + (document_count - document_frequency[token] + 0.5) / (document_frequency[token] + 0.5))
            denominator = frequency + k1 * (1 - b + b * len(tokens) / max(average_length, 1))
            score += inverse_frequency * frequency * (k1 + 1) / denominator
        if score > 0:
            ranked.append({"id": document["id"], "score": round(score, 6)})
    return sorted(ranked, key=lambda item: item["score"], reverse=True)
