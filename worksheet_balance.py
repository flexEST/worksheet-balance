#!/usr/bin/env python3
"""Select worksheet items under exact topic and difficulty quotas."""

from __future__ import annotations

import argparse
from collections import defaultdict, deque
from dataclasses import dataclass
import json
from pathlib import Path
import random


class InputError(ValueError):
    """The bank or quota file does not follow the expected format."""


@dataclass
class Edge:
    destination: int
    reverse: int
    residual: int


class Flow:
    def __init__(self, nodes: int) -> None:
        self.graph: list[list[Edge]] = [[] for _ in range(nodes)]

    def add(self, start: int, end: int, capacity: int) -> Edge:
        forward = Edge(end, len(self.graph[end]), capacity)
        reverse = Edge(start, len(self.graph[start]), 0)
        self.graph[start].append(forward)
        self.graph[end].append(reverse)
        return forward

    def solve(self, start: int, end: int) -> int:
        total = 0
        while True:
            came_from: dict[int, tuple[int, Edge]] = {}
            queue = deque([start])
            while queue and end not in came_from:
                node = queue.popleft()
                for edge in self.graph[node]:
                    nxt = edge.destination
                    if edge.residual > 0 and nxt != start and nxt not in came_from:
                        came_from[nxt] = (node, edge)
                        queue.append(nxt)
            if end not in came_from:
                return total
            path: list[Edge] = []
            node = end
            while node != start:
                node, edge = came_from[node]
                path.append(edge)
            amount = min(edge.residual for edge in path)
            for edge in path:
                edge.residual -= amount
                self.graph[edge.destination][edge.reverse].residual += amount
            total += amount


def load_json(path: Path):
    def read_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise InputError(f"duplicate JSON key {key!r}")
            result[key] = value
        return result

    try:
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=read_object)
    except (OSError, UnicodeError, ValueError) as exc:
        raise InputError(f"{path}: {exc}") from exc


def read_bank(bank) -> list[dict]:
    if not isinstance(bank, list):
        raise InputError("question bank must be a JSON array")
    seen = set()
    for index, question in enumerate(bank, 1):
        if not isinstance(question, dict):
            raise InputError(f"question {index}: must be an object")
        for field in ("id", "topic", "difficulty"):
            value = question.get(field)
            if not isinstance(value, str) or not value.strip():
                raise InputError(f"question {index}: {field} must be a nonblank string")
        if question["id"] in seen:
            raise InputError(f"duplicate question id {question['id']!r}")
        seen.add(question["id"])
    return bank


def read_quota(quotas, name: str) -> dict[str, int]:
    counts = quotas.get(name)
    if not isinstance(counts, dict) or not counts:
        raise InputError(f"quotas.{name} must be a nonempty object")
    for label, count in counts.items():
        if not label.strip() or type(count) is not int or count < 0:
            raise InputError(f"quotas.{name} needs nonblank labels and nonnegative integer counts")
    return counts


def select(bank, quotas, seed) -> tuple[int, dict]:
    bank = read_bank(bank)
    if not isinstance(quotas, dict) or set(quotas) != {"topics", "difficulties"}:
        raise InputError("quotas must be an object with only 'topics' and 'difficulties'")
    topics = read_quota(quotas, "topics")
    difficulties = read_quota(quotas, "difficulties")
    needed = sum(topics.values())
    if needed != sum(difficulties.values()):
        raise InputError("topic and difficulty quota totals must match")

    buckets: dict[tuple[str, str], list[str]] = defaultdict(list)
    for question in bank:
        topic, difficulty = question["topic"], question["difficulty"]
        if topics.get(topic, 0) and difficulties.get(difficulty, 0):
            buckets[topic, difficulty].append(question["id"])

    rng = random.Random(seed)
    topic_names = sorted(topics)
    difficulty_names = sorted(difficulties)
    if seed is not None:
        rng.shuffle(topic_names)
        rng.shuffle(difficulty_names)

    source, sink = 0, 1
    flow = Flow(2 + len(topics) + len(difficulties))
    topic_nodes = {key: index for index, key in enumerate(topic_names, 2)}
    difficulty_nodes = {key: index for index, key in
                        enumerate(difficulty_names, 2 + len(topics))}
    topic_edges = {key: flow.add(source, node, topics[key])
                   for key, node in topic_nodes.items()}
    difficulty_edges = {key: flow.add(node, sink, difficulties[key])
                        for key, node in difficulty_nodes.items()}

    bucket_edges = {}
    for topic in topic_names:
        for difficulty in difficulty_names:
            bucket = (topic, difficulty)
            if bucket in buckets:
                bucket_edges[bucket] = flow.add(topic_nodes[topic],
                                                difficulty_nodes[difficulty],
                                                len(buckets[bucket]))
    maximum = flow.solve(source, sink)
    result = {"required": needed, "max_assignable": maximum, "seed": seed}
    if maximum != needed:
        result.update({
            "status": "impossible",
            "unfilled_topics": {key: edge.residual for key, edge in topic_edges.items()
                                if edge.residual},
            "unfilled_difficulties": {key: edge.residual for key, edge in difficulty_edges.items()
                                      if edge.residual},
        })
        return 1, result

    ids = []
    for bucket, edge in bucket_edges.items():
        bucket_ids = sorted(buckets[bucket])
        if seed is not None:
            rng.shuffle(bucket_ids)
        ids.extend(bucket_ids[:len(bucket_ids) - edge.residual])
    if seed is not None:
        rng.shuffle(ids)
    result.update({"status": "ok", "question_ids": ids, "topics": topics,
                   "difficulties": difficulties})
    return 0, result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bank", type=Path, help="JSON question metadata")
    parser.add_argument("quotas", type=Path, help="JSON topic and difficulty totals")
    parser.add_argument("--seed", type=int, help="seed for reproducible selection")
    args = parser.parse_args()
    try:
        status, result = select(load_json(args.bank), load_json(args.quotas), args.seed)
    except InputError as exc:
        parser.exit(2, f"error: {exc}\n")
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))
    return status


if __name__ == "__main__":
    raise SystemExit(main())
