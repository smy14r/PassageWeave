# Container health checks

## Readiness

A readiness probe decides whether an instance should receive traffic.
An instance can stay alive but become unready while warming up or recovering a required dependency.

## Liveness

A liveness probe identifies a stuck process that needs restarting.
Do not restart otherwise healthy processes merely because a shared downstream dependency is unavailable.
