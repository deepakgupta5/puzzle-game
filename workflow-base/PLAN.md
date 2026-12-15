# Five working sessions

Day zero delivers a working intake ledger, fictional source history, an independent
simulated receiver and baseline tests. The forty hours begin after this baseline.
Each eight-hour allocation is an engineering estimate. Record actual active time.
The operator reviews real results and chooses follow-up work at each checkpoint.

| Session | First 2h | Next 4h | Last 2h and exit evidence |
| --- | --- | --- | --- |
| 1. Bid intake to work queue | Walk BID-17 at two cutoffs. Define deadline, supersession, missing input and stable tie rules. | Implement versioned workflow definitions with dependency and cycle checks. Project source facts into owner queues with due times and attachment page references. | Compare a hand-worked queue to the CLI. Shuffle input order, redeliver facts and rebuild. The same snapshot must give the same queue. A late reply must change only its affected case. |
| 2. Draft and approve | Trace a price revision between draft and approval. Define which edits invalidate a decision. | Persist draft versions and decisions. Implement rejection, withholding and supersession. Add an atomic claim for an approved action and a simulated send on the normal path. | Race two operators and replay a stale approval. Only the current approved draft can send. Show rejected and pending drafts produced zero receiver deliveries. |
| 3. Recover uncertain sends | Draw the transaction boundaries across two SQLite files. Decide how to distinguish confirmed, absent and unknowable outcomes. | Persist intent and a stable action identity before delivery. Reconcile pending work on restart. Implement operator resolution when the receiver cannot establish the outcome. | Kill a subprocess before send, after remote commit and before local completion. Restart twice under each receiver contract. Compare receiver deliveries to engine history, including the case that must stop for review. |
| 4. Operate and investigate | Walk an operator through an overdue bid and an ambiguous send. Define what evidence each decision needs. | Build the local web UI and API for morning queues, draft decisions, recovery and case history. Show source revision and page behind each proposed action. Guard competing updates. | Use the real interface to resolve a case. Replay duplicate and stale requests from two clients and restart during resolution. Reconstruct the final outcome from the audit trail. |
| 5. Prove reuse and isolation | Define the fictional dental recall policy, including eligibility, ranking, ties and changed coverage. Freeze the engine interface. | Implement dental as a separate definition and domain adapter. Run both workflows simultaneously with overlapping case IDs, duplicate inputs, crashes and restarts. | Check both queues against independently hand-worked cases. Compare per-tenant records and external receipts with isolated runs. Record any engine changes needed for reuse and rerun both workflows after fixes. |

The hardest acceptance case uses a receiver that accepts a send and loses the
acknowledgement, with no lookup or deduplication. The engine must preserve the
approval and uncertainty across restarts. A second send needs an explicit,
audited human decision. A successful recovery run with a keyed receiver alone
does not establish this property.
