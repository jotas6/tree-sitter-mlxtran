# Contribution plan

Work brief for changes to this grammar, written for whoever picks them up next.
Each item below states the problem, the evidence, what "done" looks like, and how
to verify it. Item 1 is a correctness bug and should land first; item 2 is a
usability change that can follow independently.

## Context

This grammar is consumed by the GSK modeling-report pipeline, which parses Monolix
runs to produce regulated Word reports. That consumer pins a revision of this repo
and walks the syntax tree directly, so a misparse here becomes a wrong number or a
missing statement in a report that goes to a client. Two consequences worth keeping
in mind while working:

- A silent misparse is worse than a parse error. The consumer has no way to detect
  a node that came out the wrong shape but carries no `ERROR`.
- Anything the grammar exposes correctly should not be re-parsed downstream. Where
  the consumer is string-splitting today, the fix belongs in the consumer, not here
  (see "Out of scope").

## Repository state

The fork is synced with `MichaelHatherly/tree-sitter-mlxtran` at `847f627`, which
is also the revision the consumer currently pins. Work from `main`.

The generated parser is committed (`src/parser.c`, `src/grammar.json`,
`src/node-types.json`), so any change to `grammar.js` has to be regenerated and the
regenerated files committed alongside it. The CLI is a dev dependency rather than
something installed globally:

```bash
npm install
npx tree-sitter generate
npx tree-sitter test
```

`test/corpus/*.txt` holds the grammar's own tests, one per construct, in
tree-sitter's corpus format: a `===` header, the source, `---`, and the expected
S-expression. `examples/` holds whole real projects, parsed but not asserted on.

## 1. Bare hyphenated flags are parsed as subtraction

### The problem

Monolix attribute lists carry bare flags alongside key/value pairs:

```
c = {distribution=logNormal, typical=c_pop, no-variability}
```

`no-variability` is a flag. The grammar reads it as `no` minus `variability`,
producing a `binary_expression`. The parse succeeds — `has_error` is false and no
`ERROR` node appears — so nothing downstream can tell that a statement about the
model was turned into arithmetic.

The relevant rules are `_list_element` and `binary_expression` in `grammar.js`. A
list element is `choice($.pair, $._expression)`, and a hyphenated bare word is a
well-formed expression, so it wins.

### Why it matters

`no-variability` is how a model states that a parameter has no between-subject
variability at all. In the reference run the consumer works from, 13 declarations
carry it. Two of this repo's own examples carry 6 each
(`reduction_InitialConditionVariability.mlxtran`, `siv_masterfile_model_1.mlxtran`),
so the construct is already parsed on every run of the example suite — just never
asserted on, which is exactly why the misparse has gone unnoticed.

The consumer currently compensates by treating any `binary_expression` appearing
directly in a list as a flag. That workaround is load-bearing and unsound in both
directions: drop it and every no-variability declaration is silently lost, keep it
and a list element that genuinely is an expression gets recorded as a flag.

### What done looks like

A bare hyphenated word in an attribute list parses as its own named node rather
than as a `binary_expression`, and the node's text is the whole flag.

Suggested shape, to be confirmed against the generated parser rather than taken on
trust: add a `flag` rule matching a hyphenated bare word as a single token, and add
it to `_list_element`. Tree-sitter's lexer is context-aware — it only considers
tokens valid in the current parse state — so a `flag` reachable only from
`_list_element` should not disturb subtraction inside `EQUATION` blocks, where the
rule is not valid. Verify that specifically. Unspaced subtraction between
identifiers is common in real model files and must keep parsing as arithmetic —
`examples/reduction_FullModel.mlxtran` has both `abs(lambdaB-lambdaC)` inside a
call's arguments and `bCB=lambdaB-lambdaC` as an assignment value.

There is a trade-off to make deliberately and write down: inside a list, a bare
`a-b` intended as subtraction would become a flag. No Monolix file is known to
write that, but the choice should be stated in a comment on the rule rather than
left for the next reader to rediscover.

### Verification

Add corpus tests to `test/corpus/keys.txt` (or a new `flags.txt`) covering:

1. A flag as the last element of a list, as above.
2. A flag among other elements, not last.
3. Unspaced subtraction between two identifiers inside an `EQUATION` block, which
   must still be a `binary_expression`.
4. Unspaced subtraction as the value of a pair, which must still be a
   `binary_expression`.

Then confirm the whole example suite still parses without errors, and that the
declarations in the two examples named above come out as flags.

## 2. Ship queries for consumers

`queries/highlights.scm` exists and covers editor highlighting. Nothing covers
extraction, so every consumer hand-walks the tree to find the same handful of
things: pairs by key, calls by function name, a block's contents by its enclosing
section. The GSK consumer does exactly this, and a second consumer would write it
again.

Adding an extraction query set to `queries/` puts those patterns with the grammar
that defines them. Worth covering at least: attribute pairs with their key and
value, calls with their function name and arguments, assignments by target, and
section/block context. Name the file for what it is rather than overloading
`highlights.scm`.

This is a smaller and less urgent change than item 1, and it is additive — nothing
breaks if it lands later or not at all.

## Out of scope

Recorded so the boundary is not relitigated:

- **The consumer's `errorModel` string-splitting.** The grammar already exposes
  `errorModel=constant(a_)` as a `call` node with a `function` field and an
  `arguments` child. The consumer flattens that to a string and splits it back
  apart in Python. Real problem, wrong repository — it is fixed in the consumer's
  extractor.
- **Monolix result files.** A run writes `populationParameters.txt`,
  `logLikelihood.txt`, `Tests/*.txt`, `FisherInformation/*.txt` and the rest as
  plain comma-delimited files with a header row. There is no mlxtran syntax in
  them and nothing for a grammar to describe.
- **`summary.txt`.** Structured, but written for people: numbers are rounded to
  three significant figures, and its correlation matrix is not recoverable at all,
  because right-aligned fixed-width columns run into the row labels beside them
  (`corr_phi1_dE-0.0011145` is a single whitespace token holding a name and a
  number). Separating those needs the parameter-name list as context, which is
  context-sensitive parsing and the wrong job for a grammar.

Note that `.mlxtran` is not the boundary of this grammar's scope, and never was:
external structural-model files referenced from `[LONGITUDINAL]` are `.txt` and are
parsed here today, and a run's results directory contains its own `.mlxtran`
snapshot at `.Internals/<name>.mlxtran`, which parses cleanly. Scope follows the
language, not the extension.

## Conventions

- Branch from `main` as `juanjose/<description>`, one branch per item.
- Conventional commit prefixes (`fix:`, `feat:`, `test:`), no AI attribution in
  commit messages.
- PRs open against `MichaelHatherly/tree-sitter-mlxtran` from this fork. End the PR
  description with a single understated line noting AI assistance.
- Regenerate and commit `src/` whenever `grammar.js` changes.

## After item 1 merges

Two follow-ups in the consumer repository (`PumasAI-Consulting/GSK-Consulting`):

1. Move the pinned `rev` in `pyproject.toml` to the merged commit.
2. Remove the `binary_expression` workaround in `_list_attrs`
   (`.claude/skills/modeling-report/scripts/extract_model.py`) and read the new
   flag node instead.
