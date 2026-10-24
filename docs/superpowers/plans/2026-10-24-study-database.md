# Learning database implementation plan

Goal: collect browser selections as questions or deep-reading requests and publish reviewed content into searchable learning pages.

Architecture: same-origin Python HTTP service on 127.0.0.1:8766, SQLite persistent store, buildless browser client. Europe PMC provides explicit user-triggered literature lookup. No remote model service is configured.

- [x] Implement persistent notes, duplicate detection, transactional publication and status history.
- [x] Implement local-only API, literature lookup, export and launchers.
- [x] Add selection toolbar, inbox editor, dynamic glossary/deep reading and search integration.
- [x] Verify persistence, input validation, publication, safe rendering and browser workflow. Four storage tests pass; browser selection-to-publication workflow passed; temporary test record removed. Europe PMC returned five live results. Both cold and warm launcher paths passed.
