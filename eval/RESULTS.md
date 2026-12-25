# Claim checker eval

Data: 32 hand-written sentences about the made-up sample profile (14 true, 18 false). Synthetic, small.

### Code checks only (claim_checks.py)

- False claims caught: **12 of 18**
- True claims wrongly blocked: **0 of 14**

| False claim type | Caught |
|---|---|
| wrong number | 4/4 |
| tool never used | 4/4 |
| inflated role | 0/4 |
| wrong evidence id | 4/4 |
| number in words | 0/2 |

### LLM judge alone (nvidia/nemotron-3.5-super-vl:free, 1 call)

- False claims caught: **18 of 18**
- True claims wrongly blocked: **0 of 14**

| False claim type | Caught |
|---|---|
| wrong number | 4/4 |
| tool never used | 4/4 |
| inflated role | 4/4 |
| wrong evidence id | 4/4 |
| number in words | 2/2 |

### Code checks then LLM judge (what the app does)

- False claims caught: **18 of 18**
- True claims wrongly blocked: **0 of 14**

| False claim type | Caught |
|---|---|
| wrong number | 4/4 |
| tool never used | 4/4 |
| inflated role | 4/4 |
| wrong evidence id | 4/4 |
| number in words | 2/2 |
