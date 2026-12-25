# HTTP retry budgets: faq

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

<!-- This comment is fixture metadata, not application configuration. -->

Clients using identical schedules can retry at the same moment even with exponential delays. Add randomized jitter within a bounded delay and limit attempts. Backoff reduces frequency; jitter spreads timing, and neither replaces capacity control.

## Diagnostic sample

These invented records exercise oversized fenced blocks.

```text
sample=000 topic=HTTP_retry_budgets outcome=observed duration_ms=10
sample=001 topic=HTTP_retry_budgets outcome=observed duration_ms=11
sample=002 topic=HTTP_retry_budgets outcome=observed duration_ms=12
sample=003 topic=HTTP_retry_budgets outcome=observed duration_ms=13
sample=004 topic=HTTP_retry_budgets outcome=observed duration_ms=14
sample=005 topic=HTTP_retry_budgets outcome=observed duration_ms=15
sample=006 topic=HTTP_retry_budgets outcome=observed duration_ms=16
sample=007 topic=HTTP_retry_budgets outcome=observed duration_ms=17
sample=008 topic=HTTP_retry_budgets outcome=observed duration_ms=18
sample=009 topic=HTTP_retry_budgets outcome=observed duration_ms=19
sample=010 topic=HTTP_retry_budgets outcome=observed duration_ms=20
sample=011 topic=HTTP_retry_budgets outcome=observed duration_ms=21
sample=012 topic=HTTP_retry_budgets outcome=observed duration_ms=22
sample=013 topic=HTTP_retry_budgets outcome=observed duration_ms=23
sample=014 topic=HTTP_retry_budgets outcome=observed duration_ms=24
sample=015 topic=HTTP_retry_budgets outcome=observed duration_ms=25
sample=016 topic=HTTP_retry_budgets outcome=observed duration_ms=26
sample=017 topic=HTTP_retry_budgets outcome=observed duration_ms=27
sample=018 topic=HTTP_retry_budgets outcome=observed duration_ms=28
sample=019 topic=HTTP_retry_budgets outcome=observed duration_ms=29
sample=020 topic=HTTP_retry_budgets outcome=observed duration_ms=30
sample=021 topic=HTTP_retry_budgets outcome=observed duration_ms=31
sample=022 topic=HTTP_retry_budgets outcome=observed duration_ms=32
sample=023 topic=HTTP_retry_budgets outcome=observed duration_ms=33
sample=024 topic=HTTP_retry_budgets outcome=observed duration_ms=34
sample=025 topic=HTTP_retry_budgets outcome=observed duration_ms=35
sample=026 topic=HTTP_retry_budgets outcome=observed duration_ms=36
sample=027 topic=HTTP_retry_budgets outcome=observed duration_ms=37
sample=028 topic=HTTP_retry_budgets outcome=observed duration_ms=38
sample=029 topic=HTTP_retry_budgets outcome=observed duration_ms=39
sample=030 topic=HTTP_retry_budgets outcome=observed duration_ms=40
sample=031 topic=HTTP_retry_budgets outcome=observed duration_ms=41
sample=032 topic=HTTP_retry_budgets outcome=observed duration_ms=42
sample=033 topic=HTTP_retry_budgets outcome=observed duration_ms=43
sample=034 topic=HTTP_retry_budgets outcome=observed duration_ms=44
sample=035 topic=HTTP_retry_budgets outcome=observed duration_ms=45
sample=036 topic=HTTP_retry_budgets outcome=observed duration_ms=46
sample=037 topic=HTTP_retry_budgets outcome=observed duration_ms=47
sample=038 topic=HTTP_retry_budgets outcome=observed duration_ms=48
sample=039 topic=HTTP_retry_budgets outcome=observed duration_ms=49
```

## Related reading

Compare this faq with the [companion page](guide.md); the companion addresses a different question and is not interchangeable evidence.
