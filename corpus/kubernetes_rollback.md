# Kubernetes rollback

Roll back a Kubernetes deployment with kubectl rollout undo deployment/name. Check progress with kubectl rollout status deployment/name.

A stuck rollout is marked Progressing=False once progressDeadlineSeconds passes. Set it to 90 so a bad release is detected in about 90 seconds, and run the undo when that happens.

Set maxUnavailable to 0 so old pods keep serving traffic until new pods pass their readiness probe. This gives zero downtime during a rollout.
