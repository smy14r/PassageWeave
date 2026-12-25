# Distributed trace context: faq

This is fictional engineering documentation for retrieval testing, not an operational instruction for a deployed system.

## Evidence contract

<!-- This comment is fixture metadata, not application configuration. -->

Sampling can discard trace export while the request still executes normally. Use request metrics or durable application records to measure overall activity. Trace absence is a coverage limitation, not proof of absence.

## Diagnostic sample

These invented records exercise oversized fenced blocks.

```text
sample=000 topic=Distributed_trace_context outcome=observed duration_ms=10
sample=001 topic=Distributed_trace_context outcome=observed duration_ms=11
sample=002 topic=Distributed_trace_context outcome=observed duration_ms=12
sample=003 topic=Distributed_trace_context outcome=observed duration_ms=13
sample=004 topic=Distributed_trace_context outcome=observed duration_ms=14
sample=005 topic=Distributed_trace_context outcome=observed duration_ms=15
sample=006 topic=Distributed_trace_context outcome=observed duration_ms=16
sample=007 topic=Distributed_trace_context outcome=observed duration_ms=17
sample=008 topic=Distributed_trace_context outcome=observed duration_ms=18
sample=009 topic=Distributed_trace_context outcome=observed duration_ms=19
sample=010 topic=Distributed_trace_context outcome=observed duration_ms=20
sample=011 topic=Distributed_trace_context outcome=observed duration_ms=21
sample=012 topic=Distributed_trace_context outcome=observed duration_ms=22
sample=013 topic=Distributed_trace_context outcome=observed duration_ms=23
sample=014 topic=Distributed_trace_context outcome=observed duration_ms=24
sample=015 topic=Distributed_trace_context outcome=observed duration_ms=25
sample=016 topic=Distributed_trace_context outcome=observed duration_ms=26
sample=017 topic=Distributed_trace_context outcome=observed duration_ms=27
sample=018 topic=Distributed_trace_context outcome=observed duration_ms=28
sample=019 topic=Distributed_trace_context outcome=observed duration_ms=29
sample=020 topic=Distributed_trace_context outcome=observed duration_ms=30
sample=021 topic=Distributed_trace_context outcome=observed duration_ms=31
sample=022 topic=Distributed_trace_context outcome=observed duration_ms=32
sample=023 topic=Distributed_trace_context outcome=observed duration_ms=33
sample=024 topic=Distributed_trace_context outcome=observed duration_ms=34
sample=025 topic=Distributed_trace_context outcome=observed duration_ms=35
sample=026 topic=Distributed_trace_context outcome=observed duration_ms=36
sample=027 topic=Distributed_trace_context outcome=observed duration_ms=37
sample=028 topic=Distributed_trace_context outcome=observed duration_ms=38
sample=029 topic=Distributed_trace_context outcome=observed duration_ms=39
sample=030 topic=Distributed_trace_context outcome=observed duration_ms=40
sample=031 topic=Distributed_trace_context outcome=observed duration_ms=41
sample=032 topic=Distributed_trace_context outcome=observed duration_ms=42
sample=033 topic=Distributed_trace_context outcome=observed duration_ms=43
sample=034 topic=Distributed_trace_context outcome=observed duration_ms=44
sample=035 topic=Distributed_trace_context outcome=observed duration_ms=45
sample=036 topic=Distributed_trace_context outcome=observed duration_ms=46
sample=037 topic=Distributed_trace_context outcome=observed duration_ms=47
sample=038 topic=Distributed_trace_context outcome=observed duration_ms=48
sample=039 topic=Distributed_trace_context outcome=observed duration_ms=49
```

## Related reading

Compare this faq with the [companion page](guide.md); the companion addresses a different question and is not interchangeable evidence.
