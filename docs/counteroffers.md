# Counteroffers

When a counter arrives:

```bash
python3 -m tc_agent counter transactions/<address> path/to/counter.pdf
```

The source can be a PDF or a text email saved to a file. The tool reads the current `offer.json`, looks for price, closing date, seller concessions, earnest money, expiration, and contingency mentions, and writes:

- `counters/summary.md` for the agent
- `counters/buyer-draft.txt` for the buyer
- `counters/diff.json`

The summary is automatic and can miss a term. Read the source before advising the buyer. The buyer draft is not sent until the agent approves it.

If the buyer responds with a new counter, prepare the `counter` step from `config/packages.yaml`, review the checklist, and get approval before sending.
