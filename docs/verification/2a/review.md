# Independent 2A review

Date: 16 November 2026. Final reviewed implementation: `4b466e224ea32847df64fa2501a33e8964b3bddb`.
A fresh Sol 6.1 medium agent reviewed the combined implementation independently of
the three implementation agents and coordinating agent. This is an AI implementation
review, not a professional security audit.

Scope: notes model/migration/API and validator; session revalidation; ownership, CSRF,
expiry and password invalidation; quota/version races and ETag snapshots; editor schema,
shared fixtures and paste/link rendering; verification scripts, Docker and CI.

Confirmed P2 findings and fixes:

1. An integer exceeding Python's numeric JSON decoding limit raised an uncaught
   ValueError and returned 500. The request decoder now catches this narrowly and
   returns JSON400; a bounded 5,000-digit numeric payload is a regression case. The
   identical pre-existing account decoder boundary was hardened with its own test.
2. Server URL parsing accepted numeric-final hosts that browsers rejected, and a
   conservative first correction left abbreviated IPv4 accepted only by the client.
   Both sides now require canonical dotted IPv4 for numeric hostnames, reject the
   reported ambiguous/invalid forms, and preserve normal DNS/IPv6 and valid query/
   fragment characters. Shared fixtures exercise both directions of the contract.

After refactoring the validators and acceptance helpers for the quality gate, the
reviewer inspected `6f94cf9..4b466e2` for regressions and reported **no behavior
regression or remaining material finding**. At the final reviewed head they
independently ran **35 editor tests** and **six database-free content test methods**:
all passed. Content tests used available Python3.14 with installed Django packages;
root's full **55-test** suite ran on target Python3.13 against PostgreSQL17.
The reviewer did not independently rerun database concurrency or full Compose acceptance,
which the coordinating agent and CI executed. No provider mutations were performed
by subagents.

The reviewer additionally inspected `6825347`, the notes-only no-transform header fix discovered during hosted verification. No material issue was found; exact strong If-Match semantics remain intact. A database-free middleware check covered collection/detail and unchanged session headers. Actual proxy behaviour still requires the hosted acceptance run.

The same independent reviewer inspected the optional Brotli checker, pinned dev decoder and real round-trip transport test before handoff. No material concern was found. This was read-only inspection; the coordinating agent executed the three transport tests (passed) and lint. Full Brotli-capable hosted acceptance remains pending as documented in root Status.md.
