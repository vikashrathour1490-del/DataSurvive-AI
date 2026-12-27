# Threat model
Inputs may include malicious DDL, resource exhaustion, confidential names and prompt injection. Use only reviewed SQL and exports inside a trusted working directory. The SQLite authorizer blocks attachment, virtual tables, extension calls and unsafe pragmas. Databases are memory-only with progress deadline, page and value limits. These measures do not isolate native SQLite, Python memory, filesystem symlinks or dependency installation. For unfamiliar projects use a disposable offline VM without credentials or host mounts. Never run untrusted Gradle or PR code on a developer laptop. Use synthetic inputs only. Local history has no authentication. Stop the dashboard after use. Report problems privately to the repository owner.

V2 dashboard runs bundled demo and configured timeline on localhost. Launch only from trusted directories. Local callers can trigger work. Never expose the port. Use Docker only with reviewed scripts. Keep reports/candidate.diff private.

V3 only accepts trusted workspace roots. MCP uses fixed numbered files, filtered paths and worker timeouts. Process memory is not OS-capped. Local model panel cannot enable remote SDKs. Treat Ollama model configuration as trusted. Review VSIX before installing.


## 0.4 local preview
Use trusted local files only. A loopback service and a custom request header are not authentication against other local programs. Never run as administrator or expose the port. Only configure DATASURVIVE_PGLITE with an administrator-reviewed Node package path. Extract the portable ZIP into a folder under your control.
