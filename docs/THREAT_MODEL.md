# Local demonstration threat model

The service binds to `127.0.0.1` and accepts only loopback Host headers. It has no accounts or authorization boundary between local processes. Do not expose the standard-library HTTP server to an untrusted network. This is a reproducible local analysis tool, not a hosted banking or experimentation system.

Archive text, query text and analysis questions are untrusted. The UI uses text nodes, a self-only content security policy, bundled fonts and fixed asset routes. The source’s HTML fields are displayed literally. The server does not fetch URLs from the dataset. Static path traversal does not expose databases or source files.

Writes require JSON and a custom browser header; cross-origin forms cannot supply that header without a preflight, and this server provides no permissive CORS route. JSON rejects duplicate keys, non-finite values, malformed Unicode and excessive nesting. Bodies have a 16,384-byte limit and an absolute read deadline. Query filters are bounded, reject duplicate/unknown keys and use SQL parameters.

SQLite transactions preserve each source import or plan revision. This is not protection from malicious code already running as the same OS user. Source hashes and projection checks detect changed/corrupt inputs under the repository’s trusted pins; an attacker who can replace the code and every pin is outside the model. A source mismatch stops ingestion rather than accepting a partial archive.

The statistical boundary matters as much as the HTTP boundary: dates have unknown timezone, original stopping rules are absent, package impressions are not proven independent people, and missing quality evidence cannot be reconstructed from aggregate counts. The project does not label its own analytical decisions as publisher ground truth.
