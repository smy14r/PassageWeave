# Application deployment

## Blue-green switchback

Keep the previous application environment ready while sending traffic to the new release.
If release health checks fail, route traffic back to the previous environment; this does not undo database changes.

## Canary rollout

Send a small fraction of requests to the candidate release and compare its error rate with the stable release.
Increase traffic gradually only when the measured results stay acceptable.
