# AI assistance

Marapelly Ramu supplied the competition requirements, project repository and direction. OpenAI Codex generated substantial portions of the backend, agent, frontend, migrations, test suite, evaluation logic, deployment files and documents. It ran local commands and used test failures to revise the implementation. These files should not be represented as manually authored by the participant.

The official competition archive provides all catalog and intent data. The food illustration is inline SVG. Groq provided real tool planning in the live evaluations. Codex used the participant-authorized Neon database for migrations, catalog verification and a multi-turn smoke test. The official intent runs used disposable local PostgreSQL databases with the live provider. AI assistance included investigating unavailable matches, tightening search fallback behavior and writing regression tests. Mock responses are confined to tests. The participant should review the code, repeat the demo, explain the trade-offs and verify live results before submission. No competition entry was submitted.

## Voice and recommendation changes

Codex assisted with browser dictation, speech playback, Roman Hindi patterns, time-based suggestions, order-history ranking, SSE display, spice filtering, tests and documentation. Automated Edge tests mock speech recognition and playback. They verify the controls and draft behavior. Physical microphone capture, speech accuracy and audible output still need device testing. Two targeted live GPT-OSS-20B requests used local PostgreSQL and real MCP tools. The 40-intent reports remain historical and unchanged.

## Final conversation release

Codex extended the Web Speech hook and React controls, added a read-only voice path, investigated catalog matching, tightened sensitive-text handling, updated the asset probe and wrote integration and browser regressions. It also updated model-specific cost reporting without changing the grader or saved results. The assistant used Groq's public model pages for list rates. Two targeted GPT-OSS-20B voice searches used synthetic text, real MCP and a disposable PostgreSQL database. The browser tests simulate speech events. They cannot establish physical transcription quality, microphone permission behavior on every device or audible speaker output. The participant retains responsibility for the physical acceptance test and submission.

## Voice cart correction

Codex extended the conversation loop to handle reversible cart edits, added server-side selection checks and tested the workflow with simulated speech in Edge against real application tools. The official evaluation artifacts remain unchanged. Physical speech quality still requires a device check.
