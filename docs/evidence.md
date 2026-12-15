# Milestone 3 testing evidence

Machine: Apple M1 | Python 3.12.0 | torch 2.14.1 | device: cpu | internet reachable during tests: True

## Parity (notebook vs app)

| message | notebook | app | max abs diff | same decision |
|---|---|---|---|---|
| can you freeze my bank account right now | freeze_account 0.988 | freeze_account 0.988 | 5.0e-07 | True |
| can you recommend a good book about roman history | fun_fact 0.971 | fun_fact 0.971 | 4.9e-07 | True |
| what is the weather going to be like tomorrow | weather 0.995 | weather 0.995 | 5.0e-07 | True |

## Unseen inputs

| message | result | confidence | best guess |
|---|---|---|---|
| I think some of the debits being made from my bank account are not by my consent | ESCALATE | 0.403 | report_fraud |
| How can i check my college timetable | ESCALATE | 0.242 | calendar |
| what are all the ways using which i can turn off auto debit on my bank account | ESCALATE | 0.876 | freeze_account |
| set an alarm for six thirty tomorrow morning | alarm | 0.995 | alarm |
| what is the weather like in leeds this weekend | weather | 0.995 | weather |

## Invalid input

| case | HTTP | message shown |
|---|---|---|
| Empty text | 200 | Please type a message first. |
| Spaces only | 200 | Please type a message first. |
| Symbols only | 200 | Please include some words or numbers in your message. |
| Over-long message (600 characters) | 200 | That message is too long (600 characters). Please keep it under 500. |
| Oversized request (40 KB) | 413 | That request is too large. Please send a shorter message. |

## CPU time for one prediction

median 14.7 ms, p95 15.3 ms over 100 runs (Flask end to end: 15.7 ms; model load: 2.4 s)

## Automated tests

`18 passed in 5.59s`
