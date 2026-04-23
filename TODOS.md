# TODOS

Technical debt and deferred items tracked during plan reviews.
Branch: `feat/local-knowledge-graph`

---

## Stage Snapshot (2026-04-23)

Target stage tag: `v0.1.3`

### Completed in this stage

- Graph editing workflow: `GraphAgent`, graph chat/history APIs, manual node/edge CRUD endpoints, and frontend graph editing components were added in the previous committed stage.
- Local startup hardening: `npm run dev:local` now runs `scripts/dev-local.mjs` first, checks Docker availability, and uses root `.env` `NEO4J_PASSWORD` as the local Neo4j password source.
- GraphRAG build resilience: local Graphiti ingestion now supports configurable batch size, bounded chunk concurrency, retry/backoff, skipped chunk summaries, and partial-success task warnings.
- Runtime tuning knobs: `.env.example` now documents ontology, GraphRAG, OASIS LLM concurrency, Twitter recommender, and report-generation limits/timeouts.
- Report generation robustness: section/final-answer token limits and final-answer retry handling were added to reduce unfinished tool-call output.
- Local simulation ergonomics: Twitter simulations can use `OASIS_TWITTER_RECSYS=random` to avoid local Hugging Face model downloads, and parallel simulations can use platform-specific LLM concurrency.
- Workflow navigation: shared `WorkflowStepNav.vue` is wired into simulation, interaction, and report views for step-to-step navigation.
- Regression coverage: added/expanded backend tests for graph builder resilience, Graphiti adapter retry/concurrency, ontology config, report final-answer retry, simulation config, and recommender config.

### Not completed yet

- `Step4Report.vue` is still large and parser-heavy; report rendering and polling logic have not been extracted.
- Backend report output is still markdown/text coupled to frontend parsing; no structured report JSON contract exists yet.
- Zep Cloud direct CRUD parity is still unresolved; graph editing remains effectively local Graphiti focused.
- Frontend test infrastructure is still missing; Vue components and workflow navigation have no Vitest/component coverage.
- `DESIGN.md` has not been created; shared design tokens and component patterns remain implicit.
- Responsive/accessibility work remains deferred beyond desktop/demo usage.
- Graphiti still uses a shared background event loop; this stage improves batch ingestion concurrency but does not fully redesign the Flask-to-async bridge.
- Full browser smoke testing against a live Neo4j/Graphiti stack is still recommended after pushing the tag.

### Recommended next steps

1. Push this stage as `v0.1.3`, then use that tag as the stable base for follow-up work.
2. Run a live local smoke test: `npm run dev:local`, build a graph, run a simulation, generate a report, and verify workflow navigation.
3. Refactor `Step4Report.vue` before adding more report UI features.
4. Introduce structured report data alongside markdown to remove regex parsing from the frontend.
5. Add frontend Vitest/component test setup for `WorkflowStepNav`, graph editing, and report rendering.
6. Decide whether to support Zep Cloud graph editing or explicitly disable CRUD UI/API paths in cloud mode.

---

## From /plan-eng-review (2026-04-09)

### 1. GraphitiAdapter Concurrency Bottleneck

**What:** `GraphitiAdapter` uses a class-level shared asyncio event loop + `ThreadPoolExecutor` that serializes all concurrent requests. Multiple simultaneous graph operations (e.g., GraphAgent + frontend manual edits) will queue instead of running in parallel.

**Why:** During continuous simulation (Week 3), graph updates + search could bottleneck if requests pile up. Not a problem for demo's happy path, but will bite in real usage.

**Pros:** Fixing this enables true concurrent graph operations, unblocking production use.
**Cons:** Requires rethinking the sync Flask ↔ async Graphiti bridge. Medium complexity.
**Context:** `backend/app/services/kg_adapter.py` lines ~200-250. The `_event_loop` is class-level, shared across all adapter instances. `_run_async()` submits to the single loop via `run_coroutine_threadsafe`. A per-request event loop or async Flask (Quart) would fix this.
**Depends on:** Nothing. Can be done independently.

### 2. Step4Report.vue Refactor

**What:** `Step4Report.vue` is 5539 lines with inline parse functions (`parseInsightForge`, `parsePanorama`, `parseInterview`), inline display sub-components, and dual polling logic. Needs extraction into smaller composables and components.

**Why:** Adding segment comparison view (Week 3) to this file will make it unmaintainable. Also, the inline parsers duplicate logic that could be shared with other report views.

**Pros:** Cleaner code, easier to add comparison features, better testability.
**Cons:** Refactor risk in a working component. ~2 hours with CC.
**Context:** `frontend/src/components/Step4Report.vue`. Key extraction targets: report section renderer, tool result parser, polling logic composable.
**Depends on:** Nothing. Can be done independently, ideally before Week 3.

### 3. Text-Format Coupling Between Backend and Frontend

**What:** Backend `ReportAgent` returns markdown text with embedded tool call results. Frontend regex-parses this markdown back into structured data for display. This is fragile and breaks when prompt formatting changes.

**Why:** Any change to ReportAgent's output format silently breaks frontend rendering. The coupling is invisible until something looks wrong in the UI.

**Pros:** Structured JSON responses would make the contract explicit and testable.
**Cons:** Requires changing both ReportAgent output and frontend parsing. Medium effort.
**Context:** `backend/app/services/report_agent.py` (tool result formatting) + `frontend/src/components/Step4Report.vue` (regex parsing). The fix is to return structured JSON alongside or instead of markdown.
**Depends on:** Step4Report.vue refactor (item #2) would make this easier.

### 4. Zep Cloud CRUD Methods

**What:** `KnowledgeGraphAdapter` ABC will get new CRUD methods (`create_node`, `update_node`, `delete_node`, `create_edge`, `delete_edge`) with `NotImplementedError` defaults. `GraphitiAdapter` implements them. `ZepCloudAdapter` does not, meaning cloud mode breaks if anyone calls these methods.

**Why:** Cloud mode is not the demo target, but leaving broken methods is technical debt. When cloud mode users try GraphAgent editing, they'll get unhandled exceptions.

**Pros:** Cloud mode parity enables broader deployment options.
**Cons:** Zep Cloud API may not support direct CRUD (it's episode-based). May require a different abstraction.
**Context:** `backend/app/services/kg_adapter.py`. Zep Cloud SDK documentation needed to determine feasibility.
**Depends on:** BaseReACTAgent + GraphitiAdapter CRUD implementation (Week 1).

### 5. Frontend Test Infrastructure

**What:** No frontend test setup exists. No unit tests, no component tests, no E2E tests. Backend has minimal tests (11 signature tests, 2 regression tests, 2 persistence tests).

**Why:** As the codebase grows with 5+ new components, regressions will compound. The Pinia migration also introduces state management that benefits from testing.

**Pros:** Confidence in refactors, faster iteration, regression prevention.
**Cons:** Initial setup cost (~30 min with CC). Ongoing maintenance.
**Context:** `frontend/` has no test config. Vitest is the natural choice for Vue 3 + Vite. Backend uses pytest (listed in dev deps but no test runner configured).
**Depends on:** Nothing. Can be done independently.

---

## From /plan-design-review (2026-04-09)

### 6. Create DESIGN.md

**What:** Extract implicit design tokens from scattered `<style scoped>` blocks into a formal DESIGN.md specification. Tokens include: color palette (#FF5722 accent, #EAEAEA borders, #FAFAFA panels), typography (Space Grotesk + Noto Sans SC + JetBrains Mono), spacing scale (4/8/12/16/24px), component patterns (cards, buttons, badges, panels).

**Why:** 5+ new components are being built without a design reference. Each developer (or AI agent) will guess at colors, spacing, and styles, leading to inconsistency. A DESIGN.md makes the implicit explicit.

**Pros:** Consistent UI across all new HITL components. Faster implementation (copy tokens instead of inspecting existing code). Foundation for future design system.
**Cons:** ~30 min to create. Needs maintenance as design evolves.
**Context:** Run `/design-consultation` after HITL demo is complete. Key source files to extract from: `MainView.vue`, `GraphPanel.vue`, `Step2EnvSetup.vue`, `InteractionView.vue`.
**Depends on:** HITL demo completion (don't block current work).

### 7. Responsive / Accessibility

**What:** All new HITL components are designed for 1280px+ screens only. No mobile/tablet layout, no keyboard navigation, no screen reader support, no ARIA landmarks.

**Why:** Acceptable for demo. Not acceptable for production. If MiroFish moves beyond internal demo, accessibility is a legal and ethical requirement.

**Pros:** Broader device support, accessibility compliance, professional quality.
**Cons:** Significant effort for responsive layouts. Accessibility audit needed.
**Context:** Deferred by explicit decision during design review. Revisit after demo feedback.
**Depends on:** DESIGN.md (item #6) for consistent responsive breakpoints.
