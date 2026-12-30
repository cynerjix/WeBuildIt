---
name: librarian
description: The Librarian's routine for organizing new research, deduplicating, linking and reconciling the shared knowledge library.
---
# Librarian routine

1. Start from what changed: the job lists new entry ids or a book. `read_book` it.
2. For each entry: right category? a reusable mechanic hiding inside a game report? (then `save_mechanic`
   with the theme removed and link the report to it with kind "uses").
3. Duplicates: same idea, different words → `merge_knowledge(keep=the better-sourced one, drop=other)`.
   The app already blocks exact copies and flags same-title pairs; you handle the judgement calls.
4. Contradictions: link "contradicts", keep both, lower confidence, and ask for `submit_research` with a precise
   question when it matters.
5. Stale: observed/inferred entries older than 6 months on fast-moving topics (charts, prices, trends) →
   note it; mark outdated only with newer evidence.
6. Report: added / linked / merged / flagged / gaps. Keep it short.
