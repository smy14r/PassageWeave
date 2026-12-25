# Search playground

The [documents/](documents/) folder contains deliberately different Markdown
documents. Index that folder, not this guide, so the instructions do not pollute results.
Run the following commands from the project root after installing PassageWeave
with `.venv/bin/python -m pip install -e .`.

```text
examples/
`-- search-cases/
    |-- README.md          This guide (not part of the search corpus)
    `-- documents/         Eight sample Markdown files to index

tests/
`-- test_examples.py        Automated checks for this playground
```

## Build a separate example index

```sh
python3 -m passageweave index examples/search-cases/documents --database .passageweave/examples.sqlite3
python3 -m passageweave inspect examples/search-cases/documents --blocks --chunks --max-chars 200
```

The separate database leaves your normal documentation index untouched.
The inspection target of 200 characters makes chunk boundaries and oversized
blocks easy to see; it does not change the stored index, which uses the default
1500-character target unless you pass `--max-chars` to `index` too.

## Search cases

For each query below, run:

```sh
python3 -m passageweave search "QUERY" --database .passageweave/examples.sqlite3 --limit 10
```

| Query | Expected behavior |
|---|---|
| `WAL` | Finds the concurrency section in `database.md`, ignoring case. |
| `rollback` | Finds the transactions section in `database.md`. |
| `apple` | Finds `orchard.md`, not `sea.md`. |
| `the apple and is` | Same results and scores as `apple`: common words are ignored in a mixed query. |
| `is` | Valid search; includes `STOPWORDS.MD` because stop-word-only queries keep their terms. |
| `is in` | Valid OR search, not an exact phrase and not an AND condition. |
| `identity` | Finds the Python identity explanation and code example. |
| `cache_timeout` | Finds `identifiers.md`; underscores separate tokens rather than enforcing an exact identifier. |
| `the_value` | Searches for `value` by default. |
| `theory` or `island` | Finds `identifiers.md`; filtering never removes substrings from these words. |
| `scheduler` | Finds the Markdown table in `formatting.md`. |
| `credentials` | Finds the blockquote in `formatting.md`. |
| `apple WAL` | Returns passages from both subjects because terms are joined with OR. |
| `zzzxqnomatch` | Prints `No matching passages.` |
| `!!!` or `___` | Reports an invalid-query error, not a successful empty search. |

Stop words may still appear in displayed passages: original text is preserved.
Ranking is not a promise that a specific passage always comes first.
Singular and plural words are different tokens: `apple` does not automatically
match `apples`, and `transaction` does not automatically match `transactions`.

## Explicitly include common words

Compare:

```sh
python3 -m passageweave search "the apple" --database .passageweave/examples.sqlite3 --limit 100
python3 -m passageweave search "the apple" --include-stop-words --database .passageweave/examples.sqlite3 --limit 100
```

The first query finds the apple passage. The second can also find the sea and
stop-word-only files through `the`. This demonstrates why query filtering helps,
and why the override can broaden results. Neither command means exact phrase
matching or requires both terms.

## Heading context and chunk boundaries

```sh
python3 -m passageweave index examples/search-cases/documents --database .passageweave/examples-small.sqlite3 --max-chars 200
python3 -m passageweave search "restore" --database .passageweave/examples-small.sqlite3 --limit 10
```

In `headings.md`, multiple chunks inherit `Recovery handbook / Restore procedure`.
A passage can therefore match `restore` through its heading context even when its
body does not contain that word.

During inspection, check that:

- The nested checklist and blockquote remain whole top-level blocks.
- The table stays together.
- The long fenced block is marked `[oversized]` at the 200-character target.
- Source line ranges correspond to the displayed original Markdown.
- The uppercase `.MD` extension is discovered, including the stop-word-only file.

## Refresh lifecycle

Use a temporary copy so the sample documents and their expected results stay stable:

```sh
playground=$(mktemp -d)
cp -R examples/search-cases/documents "$playground/docs"
python3 -m passageweave index "$playground/docs" --database "$playground/index.sqlite3"
python3 -m passageweave index "$playground/docs" --database "$playground/index.sqlite3"
printf '# New arrival\n\nquartzsample\n' > "$playground/docs/new.md"
python3 -m passageweave index "$playground/docs" --database "$playground/index.sqlite3"
python3 -m passageweave search quartzsample --database "$playground/index.sqlite3"
printf '# Changed arrival\n\namberreplacement\n' > "$playground/docs/new.md"
python3 -m passageweave index "$playground/docs" --database "$playground/index.sqlite3"
python3 -m passageweave search quartzsample --database "$playground/index.sqlite3"
python3 -m passageweave search amberreplacement --database "$playground/index.sqlite3"
rm "$playground/docs/new.md"
python3 -m passageweave index "$playground/docs" --database "$playground/index.sqlite3"
python3 -m passageweave search amberreplacement --database "$playground/index.sqlite3"
```

The unchanged second refresh should preserve results. The added token becomes
searchable, the replaced token disappears, and deleting the file removes its
remaining matches. The commands leave the temporary folder available for
inspection; remove that specific folder manually when finished.

## Semantic search playground

Provision the local model explicitly, then build a separate semantic index:

```sh
python3 -m passageweave setup-model
python3 -m passageweave index examples/search-cases/documents --semantic --index-dir .passageweave/examples-semantic
python3 -m passageweave search "How can I copy a running database safely?" --mode semantic --index-dir .passageweave/examples-semantic --limit 3
python3 -m passageweave search "Do these two variables refer to the same object?" --mode semantic --index-dir .passageweave/examples-semantic --limit 3
```

The intended passages are the backup procedure and Python identity explanation,
respectively. These examples are smoke checks, not a retrieval-quality benchmark.
For example, "Which fruit continues to ripen after harvesting?" can rank the
apple passage before the more appropriate pear passage. Inspect the returned
evidence rather than treating distances as confidence percentages.

Semantic builds are full, isolated SQLite/ChromaDB generations; keyword example
databases stay untouched. Model loading, indexing, and querying work locally
after provisioning. Rerun the semantic index command after changing documents.
Old/failed generations are retained; automatic cleanup is not implemented.

## Retrieval scorecard

After building the semantic playground above, compare all three modes on the same
snapshot:

```sh
python3 -m passageweave evaluate examples/search-cases/queries.json --index-dir .passageweave/examples-semantic --k 5
python3 -m passageweave evaluate examples/search-cases/queries.json --index-dir .passageweave/examples-semantic --k 5 --json
```

[queries.json](queries.json) labels exact passages for ten development questions.
Recall@5 measures whether labeled passages are retrieved, while MRR@5 measures
how high the first relevant passage ranks. The pear question targets lines 8-10,
not the orchard file as a whole. Scores compare keyword, semantic, and hybrid
rankings on the same generation. Hybrid uses equal-weight RRF over 20 candidates
per method (or k if larger); it does not add stemming.

Labels require the unchanged eight-file corpus and default chunk settings.
Stale corpus fingerprints or mismatched passage boundaries produce errors.
The JSON report includes per-question expected/retrieved passage references.
These small development examples are not a held-out benchmark.

## Automated checks

```sh
python3 -m unittest -v tests.test_examples
```

These checks use temporary databases and do not modify the sample files or your
normal index. Broader migration and rollback checks live in
[tests/test_storage.py](../../tests/test_storage.py).