# TLS certificate expired
Symptoms: clients see x509 or handshake errors, and every request fails at once.
Fix: renew the certificate with cert-manager and reload the ingress.