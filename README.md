# Worksheet Balance

Pick questions for a worksheet with an exact mix of topics and difficulty levels. A greedy picker can consume all the introductory slots on one topic and strand another. This CLI searches for a complete assignment and tells you the maximum it can build when the requested mix cannot be met.

## Quickstart

Requires Python 3.10 or newer. No dependencies or network access.

```sh
python worksheet_balance.py examples/bank.json examples/quotas.json --seed 12
python -m unittest -v
```

The example asks for five questions: two algebra, two geometry and one statistics. Three must be introductory and two must be stretch questions. The CLI prints the selected IDs in worksheet order, so you can retrieve the matching content in whatever system stores your questions. Supply a seed to vary the selection reproducibly; this is not a uniform random sampler. Without a seed, selection is deterministic and ordered by labels/IDs.

Try an impossible mix:

```sh
python worksheet_balance.py examples/bank.json examples/impossible.json
```

Even though both quota totals equal five and the bank contains three stretch questions, at most four items can be assigned: the geometry quota uses two introductory places and only one algebra stretch item is available. In an impossible report, the unfilled quota labels describe one maximum partial assignment, not the only possible set of shortfalls. No partial worksheet is emitted.

## Input and output

- **Bank:** a JSON list of objects with unique nonblank string `id`, `topic`, and `difficulty` fields. Additional fields are ignored and never echoed. Each item has exactly one topic and one difficulty for selection purposes.
- **Quotas:** a JSON object with `topics` and `difficulties` maps (labels to nonnegative integer counts). Their totals must match. Labels are case-sensitive, and items outside the supplied quota labels are ignored.
- **Exit 0:** complete assignment, with selected IDs in `question_ids`.
- **Exit 1:** valid input but impossible assignment, with `max_assignable`, `unfilled_topics`, and `unfilled_difficulties`.
- **Exit 2:** invalid input or CLI usage; an explanation is printed to stderr.

The assignment uses a capacitated bipartite graph from topics to difficulty levels. The capacity of a topic–difficulty link is the number of eligible questions in that bucket. Augmenting paths can reroute earlier choices to make room for hard-to-place questions; one ID is then picked for every unit of flow.

MIT.
