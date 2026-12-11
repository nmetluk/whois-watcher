# TASK-0113 — R113-01/02/03 review fixes

Same claim/branch/PR112; [phase1](2026-12-11_task-0113-freshness-design-phase1.md)
and [phase2](2026-12-11_task-0113-freshness-implementation.md) reports preserved.
[Review](https://github.com/nmetluk/whois-watcher/pull/112#pullrequestreview-6291360426)
and canonical task authorize these narrow fixes. Main c9d02da merged normally,
CLI in_review→claimed and board; no new claim/branch/PR/force push. ADR048 remains
accepted-design, implementation acceptance pending. Fresh main's2140/392 CI is
baseline evidence, distinct from reviewed implementation2218/406 and new fixes.

## Changes and reproductions

R113-01: actual ORM/public HTTP producer success fixture added alongside all
existing tracked/Wishlist/DENIC/whitespace-issuer fixtures. The immutable success
response passes fetch at phone+60s/+10years, fails invalid_response at phone-60s/
-10years before fix (2 failures/14 controls passed). Required FreshnessV1.asOf is
now the same aware server evaluation instant used for observation state, serialized
UTC. No DB field or invented observation date. Reader compares dates to asOf,
never Date.now (including asOf itself); finite/ISO/required/null/target/relative/
state guards and absent-whole-block compatibility retained. Malformed asOf and
available dates after asOf fail; unknown keeps contradictory recorded dates.
Actual fetchPortfolio/fetchDomain and actual App/StrictMode ±phone skew pass,
server mapper's existing future→unknown matrix remains. Design/ADR048 amended
within unreleased V1 per review, no new gate/schema.

R113-02: actual cmd_whois→card→real RU/EN formatters/t(), ORM caches/autospec I/O,
matching WHOIS cache/data NS plus mismatched DNS NS.13NS,6EPP,3MX and schema-bounded
strings reproduce overflow before fix (3 bound failures across RU/EN/IDN cases;
other controls pass). Registrar in this fixture is244 characters (within256),
slightly longer than review recipe, to cover both locales without a clock-dependent
exact body size.12NS English control is one message with raw HTML>4096 but parsed
text≤4096, so raw-byte rejection cannot pass. Escaped hostile owner text remains
literal; every actual outbound message parses as balanced HTML and fits4096.

Existing complete formatter blocks compose into fitting messages using decoded
text length, with buttons/full-details action on the final message. No raw slice,
entity/tag cutting or missing payload/freshness. A single block larger than the
message limit attaches the complete HTML card with explicit localized explanation
and original actions; tested RU/EN with40NS, no new lookup/delivery architecture.
Exactly4096 decoded ampersands fit despite larger raw HTML;4097 atomic block uses
that explicit document path. First/subsequent send errors propagate through the
existing error path; no later chunk/automatic retry/false success. Tests use actual
sender boundaries rather than mocking the new composer.

R113-03: before fix actual bot entry shows scheduled with configured global DNS
off, while on/track-off/muted/WHOIS controls pass (2 RU/EN failures). Dispatcher
Settings now reaches all card callers explicitly: /whois, /check, plain text,
callback refresh and awaiting-argument /check. Formatter receives typed dns_enabled;
global off or own track/mute disables only DNS display. Autospec entry-path tests
check the same Settings instance; existing awaiting-argument unit/integration
fixtures updated for the explicit dependency. No policy/check/job additions.

## Verification and limits

Ordinary synthetic local tests only; own temporary loopback PostgreSQL16/Redis,
frozen Python3.12/3.11 and Node22. No production/user data, live Telegram/WHOIS/DNS/
SSL, external/load probes or real mobile smoke. Full verification and exact-head
CI/submit evidence published below and in Issue111/PR112 before handoff.

Exactly5 approved nullable columns/one additive revision unchanged. Auth/HMAC/
TTL/CORS/admission/active Limits/ADR047/scheduler/notices/queries/SDK/locks/override/
cap/workflows/VDS/forks/assets/engines unchanged. No material scope questions.
No self merge/done/production migration/deploy or following tasks. After full green
code CI: ready/CLI submit, separate status commit/full final SHA CI; validated SHA
stays code head without status-SHA resubmit.


## Local final evidence

- Full frozen3.12 own-PG/Redis backend **2241 passed,147.33s**. Initial verification
  exposed the old awaiting-argument fixture missing Settings and cross-request
  asOf equality in statistics/dashboard. Both fixtures corrected (fixed server
  evaluation asserted, no field stripped/no product contract weakened), then full
  suite rerun green. All existing2218 tests retained,23 sender/entry/composition
  cases added; no skips/removals/relaxed query budgets.
- Frozen3.11 relevant **114 passed,6.89s**; separate fresh-process first signed
  strict-warnings **2 passed each on3.11/3.12**.
- Frontend **417 passed**, lint0/types/build/icons on Node22.24.0/npm10.9.9.
  Actual HTTP fixture has an extra successful case; existing cases preserved.
- Ruff/Black335/mypy193/all-files hooks pass including the staged new composer/
  sender/session. Handoff validate146/local links/diff pass. No dependency/schema/
  migration/workflow/assets changes in this review-fix diff.
- [Progress/red→green evidence](https://github.com/nmetluk/whois-watcher/issues/111#issuecomment-7606939026).
  Exact published code/final-head CI evidence follows in Issue111/PR112 and the
  separate submit/evidence status commit, with validated_head_sha kept on code.


## Published code CI / repeat submit

Review-fix code head **083713e40a716215219051e27c57db398c777592**.
[Full code CI48693526122](https://github.com/nmetluk/whois-watcher/actions/runs/48693526122)
SUCCESS: **2241 backend passed,405.56s /417 frontend**, PG/Redis/migrations/
Ruff/Black/mypy/lint0/types/build/icons. Actual CI Node22.23.5/npm10.9.9.
[Handoff48693526189](https://github.com/nmetluk/whois-watcher/actions/runs/48693526189)
SUCCESS; all3 exact code-head check-runs independently verified.
Frozen3.11 additional real-PG freshness **11 passed,4.79s** after publication,
using own synthetic services; those services then stopped. Checkout preserved.
[Published evidence](https://github.com/nmetluk/whois-watcher/issues/111#issuecomment-7606991854).

PR112 returned to non-draft; repeat CLI submit succeeded with in_review and the
new code validated_head_sha. This separate session/status commit does not change
product code or repeat submit for its own SHA. Full final-head CI is confirmed
before handoff; canonical final SHA/CI links are recorded in Issue111/PR112.
No merge/done/production migration/deploy or following tasks.
