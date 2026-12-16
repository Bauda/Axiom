# Hosted comparison adapters

Status on 16 December 2026. **Authorized spend is zero. No hosted request has run.** Offline tests verify parsing, estimated pricing, interruption handling and admission against synthetic responses. Account access, live response fields and billing remain unverified. Keep this component in the trusted orchestration process, separate from candidates and the hidden grader.

```sh
python -m eval.frontier.plan power
python -m eval.frontier.plan plan
python -m eval.frontier.plan plan --tasks 1540
python -m unittest discover -s tests -p test_frontier.py -v
```

See the [planning note](../../research/025-planning.md). Planning reads only public files. It cannot authorize or issue requests.

## Provider contract

[Request, meters and transports](providers.py) implement one stateless, high-effort text turn at a time. The owner supplies public instructions and a bounded task snapshot, including tool results on later turns. No server tools or provider conversation state are requested. An agent controller must separately enforce one common deadline, turn count, local tool access and final candidate rule. The transport does not by itself constitute such a comparison.

* [GPT-6.3 Astra](https://developers.openai.com/api/docs/models/gpt-6.3-astra) is the intended first conventional coding comparator. Use the standard [Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create), `store=false`, high fixed reasoning effort and explicit [cache mode](https://developers.openai.com/api/docs/guides/prompt-caching) with no breakpoints. Observe the reported model and actual service tier. OpenAI reports cached reads and writes inside input tokens. Subtract those once to obtain ordinary input.
* [Claude Fable 5.2](https://platform.claude.com/docs/en/models/fable-5-2/overview) is the independent replication candidate. Use [Messages](https://platform.claude.com/docs/en/api/messages/create), [version 2026-10-21](https://platform.claude.com/docs/en/api/versioning), standard processing and [high effort](https://platform.claude.com/docs/en/build-with-claude/effort). Ordinary input excludes cache reads and creation. Keep five-minute and one-hour creation counts separate. The provider documents 30-day retention for this model. Send no private material. Confirm retention and exact terms again with the operator before enabling a study.

Both use dated standard [OpenAI](https://developers.openai.com/api/docs/pricing) and [Anthropic](https://platform.claude.com/docs/en/about-claude/pricing) rates. Values below are USD per million tokens. Reconcile invoices separately. Taxes, location surcharges, discounts, subscriptions and negotiated rates are outside these estimates.

| Model | Input | Read | Short write | Long write | Output |
| --- | ---: | ---: | ---: | ---: | ---: |
| GPT-6.3 Astra through 272,000 input | 8 | 0.40 | 10 | 20 | 40 |
| GPT-6.3 Astra above 272,000 input | 16 | 0.80 | 20 | 40 | 60 |
| Claude Fable 5.2 | 8 | 0.20 | 10 | 16 | 40 |

Charge reasoning within generated tokens once. Keep any reported reasoning count as a subset. Discard intermediate reasoning payloads. Treat refusal, incomplete generation, missing answer and a late reply as paid failures when the input and output meter is valid. An unexpected provider, model, service tier, tool call or inconsistent meter blocks settlement. Do not mix different model revisions or rely on an alias to establish an immutable provider snapshot. Verify the served model identity before a locked run. Contract drift blocks a headline result.

## Owner-side accounting

[Budget and receipt logic](account.py) is a library with no automatic network entry point.

1. Establish an authorized campaign with frozen plan SHA-256, provider model, date, service terms and a USD ceiling in integer nanodollars. The owner must explicitly approve the spend and outgoing public task material. Keep a single owner-controlled, private SQLite ledger per campaign outside the repository. Exclusively initialize it through `create` once. It is the continuity record for resumption.
2. Each schedule slot is a digest of the campaign, independent trial, task, arm, repeat and turn. Use a fixed slot even if an input changes. Authorize the exact approved request via `Budget.permit` and pass the result to `dispatch`. A digest checks binding. It is neither consent nor a signature. A model must never issue one, edit the ledger or choose a destination. Credentials are read only inside the fixed-host transport. Keep them out of candidate and grader environments.
3. Before transmission the broker atomically reserves the entire model input allowance at the highest applicable standard cache-write rate and the full output cap at the highest standard generation rate. This intentionally exceeds the text-only expected cost. Unused value becomes available after a consistent usage receipt is durable. One campaign serializes unresolved reservations. A repeated completed slot recovers the first receipt. Changing a bound input or attempting to exceed the cap fails before transmission.
4. An interrupted or uncertain submission retains the entire reservation and stops new work. No automatic retry or reset exists. Verify provider records and reconcile outside the run. A missing receipt is an infrastructure failure. Never silently replace the cell. The ledger assumes trusted storage and an honest operator. Seals detect accidental alteration and do not prevent rollback of a whole database by its owner.
5. The HTTP client uses TLS, fixed paths, response-size limits, a socket timeout and elapsed-time checks. The [campaign broker](broker.py) runs each paid request in a separate process with an independent deadline including DNS and blocked system calls. A hard timeout leaves a conservative pending claim. No network test or paid eligibility follows from a local fixture.

The limits apply to these standard calls under the rate card. A provider-side cap remains necessary for changes in billing terms, unrelated activity or charges outside this ledger.

## Optional public development run

[045](../../research/045-hosted.md) binds the 044 public task subset to a fixed matrix, versioned prompts, the same Linux checker, a sealed run and the [paid ledger](account.py). Use `python -m eval.frontier.campaign plan` offline. Planning works without credentials. A positive hypothetical ceiling still authorizes nothing. The printed digest binds one exact model, rate schedule, source revision by content, task order, limits and ceiling. An edited plan requires a different digest.

**No run is authorized by this example.** Review current provider terms, pricing, model identity, sharing of the listed public information and account-level safeguards with the operator. Follow the [judge setup](../README.md). Use a trusted clean Linux host and a single private sibling directory per campaign. The owner supplies the provider key only to the orchestrator during capture or resume. The feedback process inherits a short list of toolchain variables, with no provider credentials. Keep secrets out of the command line, logs and trial directory.

After independent approval, use the same explicit model and matrix options for plan, run and any resume. `CAP` denotes the approved USD amount in decimal form and `APPROVAL` the exact reviewed plan-and-cap digest. The example uses the primary matrix and default provider. Keep a distinct ledger per approved run. Never start a second directory to bypass a hold.

```sh
python3 -m eval.frontier.campaign plan --max-usd "$CAP"
python3 -m eval.frontier.campaign run ../hosted --max-usd "$CAP" --authorize-paid "$APPROVAL"
# Only after interruption between fully sealed conversations
python3 -m eval.frontier.campaign resume ../hosted --max-usd "$CAP" --authorize-paid "$APPROVAL"
```

The following commands have no network transport. Use an environment without provider credentials. Check balances even if capture failed. A pending claim blocks new calls and requires separate manual reconciliation with the provider. Never retry a claimed conversation. A campaign with missing attempts is ineligible. A completed run can be read repeatedly, with no automatic regeneration of any response.

```sh
python3 -m eval.frontier.campaign balance ../hosted
python3 -m eval.frontier.campaign score ../hosted
python3 -m eval.frontier.campaign report ../hosted --out ../hosted-attempts.json
python3 -m eval.frontier.campaign compare ../hosted ../044-attempts.csv
```

The final command expects the complete local table generated with the frozen [044 procedure](../../research/044-design.md#scoring-and-replication). The report exports anonymous job hashes and counts, excluding prompts, model text, service keys, user paths and checker diagnostics. Retain the original ledgers privately. Inspect every proposed public export before sharing.
