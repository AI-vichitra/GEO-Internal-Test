# GEO Platform — Feature Map

Scope: every FastAPI route in `GEO-backend/app.py`, every page under `GEO-frontend/src/app`, grouped into user-facing features, with dead code flagged.
No secret values are reproduced — only variable/route names and file:line references.

---

## 1. FastAPI routes (`GEO-backend/app.py`)

Legend: **Auth** = `Depends(get_current_user)` (JWT) required. **Plan limit** = checks `PLAN_LIMITS`/`tool_usage` before proceeding. **Ownership** = explicitly verifies the session/project belongs to the caller beyond just requiring *some* valid JWT.

| # | Method & Path | Auth | Plan limit | Ownership check | Handler (file:line) | Services called | Tables read/written | External APIs triggered |
|---|---|---|---|---|---|---|---|---|
| 1 | `POST /api/auth/signup` | No | No | n/a | `signup` — `app.py:395` | `database_manager.signup_user/get_user_by_email` | `users` (write) | — |
| 2 | `POST /api/auth/login` | No | No | n/a | `login` — `app.py:434` | `database_manager.get_user_by_email/get_subscription_status` | `users` (read) | — |
| 3 | `POST /api/auth/google` | No | No | n/a | `google_auth` — `app.py:471` | `google.oauth2.id_token` (verify), `database_manager.get_user_by_email/signup_user/get_subscription_status` | `users` (read/write) | **Google OAuth** (`id_token.verify_oauth2_token`, `app.py:481`) |
| 4 | `GET /api/auth/me` | **Yes** | No | n/a | `get_current_user_info` — `app.py:533` | `database_manager.get_user_by_id` | `users` (read) | — |
| 5 | `GET /api/users/me` | No (manual, silent 200 on missing/invalid token) | No | n/a | `get_current_user_info_alias` — `app.py:552` | `verify_jwt_token`, `database_manager.get_user_by_id` | `users` (read) | — |
| 6 | `POST /api/payments/razorpay/create-order` | **No** — `user_id` taken from request body, not JWT | No | **No** | `create_razorpay_order` — `app.py:578` | `payment_manager.create_order` | none directly | **Razorpay** (order create) |
| 7 | `POST /api/payments/razorpay/verify-payment` | **No** — `user_id` from body | No | **No** | `verify_razorpay_payment` — `app.py:625` | `payment_manager.verify_signature`, `database_manager.get_user_by_id/save_payment_transaction/activate_user_subscription` | `users`, `payment_transactions` (write) | **Razorpay** (signature verify) |
| 8 | `GET /api/payments/subscription-status` | **Yes** | No | n/a (self) | `check_subscription_status` — `app.py:705` | `database_manager.get_subscription_status` | `users` (read) | — |
| 9 | `GET /health` | No | No | n/a | `health_check` — `app.py:719` | — | — | — |
| 10 | `POST /api/analysis/research` | **Yes** | No | n/a | `conduct_research_endpoint` — `app.py:730` | `deep_research.conduct_deep_research` | — | **Tavily**, **Claude**, **Mistral** (fallback) |
| 11 | `GET /api/tools/usage` | **Yes** | No | n/a (self) | `get_tools_usage` — `app.py:757` | `tool_usage.get_user_tool_usage` | `tool_usage` (read) | — |
| 12 | `POST /api/seo/analyze` | **Yes** | **Yes** (`tool_usage.check_seo_skill_limit`, one-time-per-skill) | n/a | `analyze_seo` — `app.py:771` | `seo_analyzer.evaluate_seo_skills`, `tool_usage.increment_seo_skill_usage` | `tool_usage` (write) | Target website (crawl via `seo_crawler.py`), **Claude** |
| 13 | `POST /api/analysis/run` | **Yes** | **Yes** (`max_projects`) | n/a (creates new) | `run_analysis` — `app.py:816` | `database_manager.save_session/update_session_status`, background: `execute_analysis_workflow` | `analysis_sessions` (write) | **Paid.ai** signal (`send_signal`) |
| 14 | `POST /api/analysis/fork-session` | **Yes** | No | **Partial** — reads `parent_session_id` metadata but does not verify the caller owns the parent session | `fork_session` — `app.py:929` | `database_manager.save_session/duplicate_session_cohorts/duplicate_session_competitors`, background: `execute_prompts_workflow` | `analysis_sessions`, `cohorts`, `competitors` (write) | — |
| 15 | `GET /api/analysis/status/{session_id}` | **No** | No | **No** | `get_status` — `app.py:998` | `database_manager.get_session_status` | `analysis_sessions` (read) | — |
| 16 | `POST /api/analysis/execute-custom-prompts/{session_id}` | **Yes** | No | **Yes** (`verify_session_owner`) | `execute_custom_prompts_endpoint` — `app.py:1003` | background: `execute_prompts_workflow` | `analysis_sessions` (write status) | — |
| 17 | `GET /api/recent-analyses` | **Yes** | No | n/a (self) | `recent_analyses` — `app.py:1052` | `database_manager.get_user_sessions` | `analysis_sessions` (read) | — |
| 18 | `GET /api/analysis/status/{session_id}` **(duplicate route — dead, see §4)** | **No** | No | **No** | `get_session_status_endpoint` — `app.py:1062` | `database_manager.get_session_status` | `analysis_sessions` (read) | — |
| 19 | `GET /api/results/{session_id}` | **Yes** | No | **Yes** (manual `user_id` match) | `get_results` — `app.py:1080` | `database_manager.get_session_results_aggregated/get_session_metadata` | `analysis_sessions`, `scoring_results`, `llm_responses`, `share_of_voice` (read) | — |
| 20 | `GET /api/analysis/citations/{session_id}` | **Yes** | No | **No** | `get_citation_analytics` — `app.py:1138` | `database_manager.get_detailed_citation_analytics` | `llm_responses` (read) | — |
| 21 | `GET /api/analysis/citations/brand/{brand_name}` | **Yes** | No | **Yes** (passes `user_id` into the query) | `get_brand_citation_analytics` — `app.py:1150` | `database_manager.get_brand_citation_repository` | `llm_responses`, `analysis_sessions` (read) | — |
| 22 | `GET /api/results/` | **Yes** | No | n/a (self) | `list_sessions` — `app.py:1167` | `database_manager.get_user_sessions` | `analysis_sessions` (read) | — |
| 23 | `POST /api/projects` | **Yes** | **Yes** (`max_projects`, `max_prompts_per_project`, `max_competitors`) | n/a (creates new) | `create_new_project` — `app.py:1183` | `database_manager.create_project/add_monitored_prompts/add_monitored_competitors` | `projects`, `monitored_prompts`, `monitored_competitors` (write) | — |
| 24 | `GET /api/projects` | **Yes** | No | n/a (self) | `list_projects` — `app.py:1254` | `database_manager.get_user_projects` | `projects` (read) | — |
| 25 | `GET /api/projects/{project_id}` | **Yes** | No | **Yes** | `get_project_details` — `app.py:1264` | `database_manager.get_project_by_id/get_monitored_prompts/get_monitored_competitors` | `projects`, `monitored_prompts`, `monitored_competitors` (read) | — |
| 26 | `PUT /api/projects/{project_id}` | **Yes** | No | **Yes** | `update_project_settings` — `app.py:1289` | `database_manager.get_project_by_id/update_project` | `projects` (write, field-whitelisted) | — |
| 27 | `DELETE /api/projects/{project_id}` | **Yes** | No | **Yes** | `delete_user_project` — `app.py:1322` | `database_manager.get_project_by_id/delete_project` | `projects` + cascades (write) | — |
| 28 | `GET /api/projects/{project_id}/metrics` | **Yes** | No | **Yes** | `get_project_metrics` — `app.py:1339` | `database_manager.get_project_by_id/get_project_dashboard_metrics` | `daily_brand_metrics` (read) | — |
| 29 | `POST /api/cron/process-scheduled-projects` | **HMAC-SHA256** (`CRON_SECRET`, not JWT) | n/a | n/a | `cron_process_scheduled_projects` — `app.py:1357` | `cron_security.verify_cron_request`, background: `scheduler.process_due_projects` | `projects` (claim/release) | Whichever LLMs/BrightData the scheduled run selects |
| 30 | `POST /api/analysis/generate-custom-cohort-prompts/{session_id}` | **Yes** | No | **Yes** (`verify_session_owner`) | `generate_custom_cohort_prompts` — `app.py:1375` | `prompt_generator.generate_prompts_by_cohort`, `database_manager.save_custom_cohort/save_prompts_with_cohorts` | `cohorts`, `prompts` (write) | **Claude** → **Mistral** fallback |
| 31 | `POST /api/analysis/execute-selected-prompts/{session_id}` | **Yes** | **Yes** (`max_prompts_per_project`, max 5 cohorts) | **Yes** (`verify_session_owner`) | `execute_selected_prompts` — `app.py:1462` | `database_manager.get_cohorts_for_session/save_custom_cohort/save_custom_prompts`, background: `execute_prompts_workflow` | `cohorts`, `prompts`, `analysis_sessions` (write) | — |
| 32 | `POST /api/analysis/validate-selection/{session_id}` | **Yes** | **Yes** | **Yes** (`verify_session_owner`) | `validate_selection` — `app.py:1641` | (validation only) | — | — |
| 33 | `GET /api/analysis/cohorts/{session_id}` | **Yes** | No | **Yes** (manual Supabase check, `app.py:1724-1726`) | `get_analysis_cohorts` — `app.py:1715` | `database_manager.get_cohorts_for_session` | `cohorts`, `prompts` (read) | — |
| 34 | `GET /api/brand-history/{brand_name}` | **Yes** | No | **Yes** (scoped by `user_id`) | `get_brand_history` — `app.py:2180` | `database_manager.get_brand_visibility_history` | `analysis_sessions`, `scoring_results` (read) | — |
| 35 | `GET /api/brands` | **Yes** | No | **No** (returns all brands platform-wide) | `get_all_brands` — `app.py:2202` | `database_manager.get_all_unique_brands` | `analysis_sessions` (read) | — |
| 36 | `GET /api/recent-analyses-by-brand/{brand_name}` | **Yes** | No | **No — IDOR** (see §4) | `get_recent_analyses_by_brand` — `app.py:2212` | `database_manager.get_recent_sessions_by_brand` | `analysis_sessions` (read, **not** filtered by `user_id` — `database_manager.py:824-833`) | — |
| 37 | `GET /api/visibility-history/brand-product/{brand_name}/{product_name}` | **Yes** | No | **Yes** (passes `user_id`) | `get_brand_product_history` — `app.py:2221` | `database_manager.get_product_specific_visibility_history` | `analysis_sessions`, `scoring_results` (read) | — |
| 38 | `POST /api/reanalyze-with-same-prompts/{session_id}` | **Yes** | No | **No — IDOR** (see §4) | `reanalyze_with_same_prompts` — `app.py:2241` | `database_manager.get_session_results/get_saved_prompts_for_analysis`, background: `run_analysis_with_saved_prompts` | `analysis_sessions` (read any, write new session owned by caller) | Whichever LLMs the original session used |
| 39 | `GET /api/same-prompts-history/{session_id}` | **Yes** | No | **Yes** (manual `user_id` match, `app.py:2457-2459`) | `get_same_prompts_history` — `app.py:2446` | `database_manager.get_session_results_aggregated/get_saved_prompts_for_analysis/get_visibility_history_for_same_prompts` | `analysis_sessions`, `scoring_results` (read) | — |
| 40 | `POST /api/analysis/{session_id}/update-competitors` | **Yes** | No (competitor cap hardcoded to 10) | **Yes** (`verify_session_owner`) | `update_competitors_and_recalculate` — `app.py:2490` | `database_manager.replace_session_competitors/clear_session_metrics`, `scoring_engine.calculate_scores`, `share_of_voice.calculate_share_of_voice` | `competitors`, `scoring_results`, `share_of_voice` (write) | — |
| 41 | `DELETE /api/projects/{project_id}` **(duplicate route — dead, see §4)** | **Yes** | No | **Yes** | `delete_project_endpoint` — `app.py:2571` | `database_manager.get_project_by_id/delete_project` | `projects` (write) | — |
| 42 | `POST /api/llms-txt/generate` | **Yes** | **Yes** (`tool_usage.check_llms_txt_limit`, max 2) | n/a (creates new task) | `generate_llms_txt_endpoint` — `app.py:2605` | `tool_usage.increment_llms_txt_usage`, background: `llms_txt_generator.generate_llms_txt` | `tool_usage` (write); task state is **in-memory only** (`llms_txt_tasks` dict, `app.py:2603`) | Target website (crawl), **Claude** |
| 43 | `GET /api/llms-txt/status/{task_id}` | **Yes** | No | **Yes** (`task.get("user_id") != user_id`) | `get_llms_txt_status` — `app.py:2678` | reads `llms_txt_tasks` in-memory dict | n/a (not a DB table) | — |

**Also note (not a route, but relevant to request-level security):** `app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, ...)` at `app.py:192-198` ignores the carefully built `origins` allow-list defined immediately above it (`app.py:173-190`) — that list is **dead code** (see §4), and the app actually allows credentials from any origin.

---

## 2. Next.js pages (`GEO-frontend/src/app`)

| Page (route) | File | Main components rendered | Backend routes it calls (directly or via its components) |
|---|---|---|---|
| `/` (landing) | `app/page.tsx` | `LandingPage`, `UserProfileMenu` | None directly (routes to `/dashboard`, `/pricing`, or `/login`) |
| `/login` | `app/login/page.tsx` | `SignupPage` (handles both login *and* signup tabs, despite the route name) | `POST /api/auth/signup`, `POST /api/auth/login` (`signup-page.tsx:68`), `POST /api/auth/google` (`:120`) |
| `/pricing` | `app/pricing/page.tsx` | `PricingPage` | `POST /api/payments/razorpay/create-order` (`pricing-page.tsx:113`), `POST /api/payments/razorpay/verify-payment` (`:141`), plus the external `checkout.razorpay.com/v1/checkout.js` CDN script |
| `/dashboard` (project list) | `app/dashboard/page.tsx` | `Header`, `ProjectsWindow` | `GET/POST/PUT/DELETE /api/projects`, `GET /api/projects/{id}` (inline scheduler popover) — `projects-window.tsx:90,137,160` |
| `/dashboard/analysis` (new analysis wizard) | `app/dashboard/analysis/page.tsx` | `AnalysisForm` | `GET /api/projects` (duplicate-name check, `analysis-form.tsx:87`), `POST /api/analysis/run` |
| `/dashboard/results/[sessionId]` (progress + cohort/prompt picker) | `app/dashboard/results/[sessionId]/page.tsx` | `Header`, `AnalysisProgress`, `CohortPromptSelector` | `GET /api/analysis/status/{id}` (`analysis-progress.tsx:28`), `GET /api/analysis/cohorts/{id}`, `POST /api/analysis/generate-custom-cohort-prompts/{id}`, `POST /api/analysis/execute-selected-prompts/{id}` (`cohort-prompt-selector.tsx:106,195,228`), `GET /api/results/{id}` (page-level, to resolve brand name after completion) |
| `/dashboard/[brandId]` (results dashboard, tabbed: overview/prompts/competitors/citations) | `app/dashboard/[brandId]/page.tsx` | `Sidebar` (layout), `Header` (layout), `AnalysisResults`, `DashboardPromptManager`, `CompetitorManager`, `CitationAnalytics` | `GET /api/projects/{id}` (UUID resolve), `GET /api/recent-analyses`, `GET /api/results/{id}`, `POST /api/analysis/fork-session` (page, `[brandId]/page.tsx:46,57,71,116`); `GET /api/analysis/cohorts/{id}`, `POST /api/analysis/generate-custom-cohort-prompts/{id}` (`dashboard-prompt-manager.tsx:105,199`); competitor update endpoint via `CompetitorManager` (`competitor-manager.tsx:11` → `POST /api/analysis/{id}/update-competitors`); `GET /api/analysis/citations/{id}` and `GET /api/analysis/citations/brand/{brand}` (`citation-analytics.tsx:67,69`) |
| `/dashboard/llms-txt` | `app/dashboard/llms-txt/page.tsx` | `Sidebar` (layout), `LlmsTxtGenerator` | `GET /api/tools/usage`, `POST /api/llms-txt/generate`, `GET /api/llms-txt/status/{id}` (`llms-txt-generator.tsx:81,115,136`) |
| `/dashboard/seo-analyzer` | `app/dashboard/seo-analyzer/page.tsx` | `Sidebar` (layout), `SeoAnalyzer` | `GET /api/tools/usage`, `POST /api/seo/analyze` (`seo-analyzer.tsx:37,89`) |

`AnalysisResults` (rendered on the `[brandId]` overview tab) in turn renders: `SummaryMetrics`, `ShareOfVoiceChart`, `DualVisibilityCharts`, `DomainCitationsTable`, `AvgPositionRank`, `PdfReportButton` — all five are only reachable through `AnalysisResults`, confirmed via repo-wide import search.

---

## 3. Feature groups

| Feature | Routes | Pages/components |
|---|---|---|
| **Auth** | `#1-5` (signup/login/google/me) | `/login` → `SignupPage`; `AuthContext` (stores JWT in `localStorage` **and** a `token` cookie, `AuthContext.tsx:102-107`) |
| **Payments / subscription** | `#6-8` | `/pricing` → `PricingPage` (Razorpay Checkout widget) |
| **Audit pipeline (core product)** | `#10,13-16,18,30-33` | `/dashboard/analysis` → `AnalysisForm`; `/dashboard/results/[sessionId]` → `AnalysisProgress` + `CohortPromptSelector` |
| **Results tabs** | `#19-22,34,37,39` | `/dashboard/[brandId]` tabs: overview (`AnalysisResults` + its 5 chart/metric children), prompts (`DashboardPromptManager`), competitors (`CompetitorManager`), citations (`CitationAnalytics`) |
| **Projects & monitoring/scheduling** | `#23-28,29` | `/dashboard` → `ProjectsWindow` (project CRUD **and** inline per-project scheduler toggle/frequency popover); backend cron (`#29`) + optional in-process loop (`ENABLE_SCHEDULER`, `app.py:200-207`) |
| **llms.txt generator** | `#42-43` | `/dashboard/llms-txt` → `LlmsTxtGenerator` |
| **SEO analyzer** | `#12` (+`#11` shared usage-limit check) | `/dashboard/seo-analyzer` → `SeoAnalyzer` |
| **Brand history / cross-session analytics** | `#35,36,38` | Backed by `visibility-chart.tsx`, `brand-selector.tsx`, `user-brand-selector.tsx`, `recent-analyses-list.tsx`, `reanalyze-button.tsx` — **none of these components are rendered by any page** (see §4); the features they implement (standalone brand-history chart, global brand picker, "recent analyses" list, one-click reanalyze button) exist in code but have no UI entry point today. The only *live* consumer of brand-history data is `dual-visibility-charts.tsx` inside `AnalysisResults`. |
| **Admin** | none found | No `/admin` route, no role field (`is_admin`, etc.) anywhere in `app.py` or the DB helpers — there is no admin surface in this codebase at all. |
| **Undocumented / internal** | `#5` (`/api/users/me` extension-friendly alias), `#29` (HMAC cron, not user-facing), `GEO-frontend/server/*` (Express+Neon+Drizzle scaffold, `GEO-frontend/server/{index,routes,storage,db}.ts`) | The `server/` directory is a fully separate backend (its own DB, its own routes) that is never started by any `package.json` script and never imported by anything under `src/` — a parallel, currently-inert implementation living alongside the real Next.js API routes. |

---

## 4. Dead code / half-built features

1. **Duplicate route: `GET /api/analysis/status/{session_id}`** defined twice — `app.py:998` (`get_status`, sync) and `app.py:1062` (`get_session_status_endpoint`, async, includes a 404 check the first one lacks). FastAPI/Starlette matches routes in registration order, so **the first (`:998`) always wins**; the second handler at `:1062` is unreachable dead code. Neither has an auth dependency, so this is also an open **info-disclosure IDOR**: any caller who knows/guesses a `session_id` can poll its progress without a token.

2. **Duplicate route: `DELETE /api/projects/{project_id}`** — `app.py:1322` (`delete_user_project`) and `app.py:2571` (`delete_project_endpoint`). The second is unreachable for the same reason as #1. Functionally identical, so no behavior difference — but it's dead weight that could rot out of sync with the live handler.

3. **Dead CORS allow-list** — `app.py:173-190` builds a 13-entry `origins` list (duckdns.org, optimiseurbrand.tech, a few literal IPs) that is never passed to `CORSMiddleware`; `app.py:194` instead hardcodes `allow_origins=["*"]`. The list is vestigial and the actual CORS policy (wildcard + `allow_credentials=True`) is far looser than what the list suggests was intended. Worth either wiring `origins` back in or deleting it.

4. **IDOR — `GET /api/recent-analyses-by-brand/{brand_name}` (`app.py:2212`)**: requires a valid JWT but `database_manager.get_recent_sessions_by_brand` (`database_manager.py:824-833`) filters only by `brand_name`, never by `user_id`. Any authenticated user can list **any other user's** session IDs/timestamps for a given brand name just by knowing the brand name.

5. **IDOR — `POST /api/reanalyze-with-same-prompts/{session_id}` (`app.py:2241`)**: unlike almost every other session-scoped route, this one never calls `verify_session_owner` or checks `session_metadata['user_id']`. Any authenticated user supplying someone else's `session_id` can trigger a full LLM re-run (cost) against that session's brand/prompts, with the new session attributed to themselves.

6. **IDOR — `GET /api/analysis/citations/{session_id}` (`app.py:1138`)**: requires a JWT but never checks session ownership before returning `get_detailed_citation_analytics(session_id)` — any logged-in user can pull any session's citation data by ID. (Contrast with `GET /api/results/{session_id}`, `app.py:1080`, which does this check correctly.)

7. **Unauthenticated payment endpoints** — `POST /api/payments/razorpay/create-order` and `POST /api/payments/razorpay/verify-payment` (`app.py:578,625`) take `user_id` straight from the JSON body instead of `Depends(get_current_user)`. `verify-payment` is still protected by a real Razorpay HMAC signature check, but `create-order` has no such gate: anyone can create a Razorpay order "for" an arbitrary `user_id` (minor — it only creates a payable order, doesn't move money or grant access by itself — but it's inconsistent with every other route's auth pattern and leaks that a given `user_id` exists if the order call succeeds).

8. **Orphaned frontend components (not imported anywhere outside their own file; confirmed by repo-wide import search):**
   - `components/brand-selector.tsx` — generic brand dropdown, calls `GET /api/brands`
   - `components/visibility-chart.tsx` — standalone brand-history chart, calls `GET /api/brand-history/{brand}`
   - `components/user-brand-selector.tsx` — calls `GET /api/recent-analyses` + `GET /api/projects`
   - `components/recent-analyses-list.tsx` — calls `GET /api/recent-analyses`
   - `components/reanalyze-button.tsx` — calls `POST /api/reanalyze-with-same-prompts/{id}`
   - `components/login-page.tsx` — a full login/signup form, superseded by `signup-page.tsx` (which is what `/login` actually renders)
   - `components/scheduler-card.tsx` — a complete per-project scheduler toggle/frequency card calling `PUT /api/projects/{id}`
   
   Of these, **#8's `scheduler-card.tsx` is the clearest "half-built-then-abandoned" case**: it duplicates, almost field-for-field, the inline scheduler popover that `projects-window.tsx` built directly (`projects-window.tsx:69-153,254-349`) and *does* ship live on `/dashboard`. It looks like an earlier, componentized version of the scheduler UI that was left behind when the feature was reimplemented inline. The other six are simpler one-off widgets/pages that were probably superseded during the move to the project-centric dashboard but never deleted.

9. **`llms_txt_tasks` is a plain in-memory dict** (`app.py:2603`) — task state for `POST /api/llms-txt/generate` / `GET /api/llms-txt/status/{id}` does not survive a server restart or exist across multiple worker processes/replicas. Every other long-running flow in this codebase (analysis sessions) was migrated to Supabase-backed status (see commit history: "remove global dict... use DB" fixes); this one endpoint was not migrated and will silently lose in-flight tasks under any multi-instance or restart scenario.

10. **`GEO-frontend/server/` is a fully configured, fully dead parallel backend** (Express-style routes + Neon/`@neondatabase/serverless` + Drizzle ORM in `server/db.ts`, `server/routes.ts`, `server/storage.ts`, `server/index.ts`). `package.json` scripts are only `next dev|build|start|lint|tsc` and nothing under `src/` imports from `server/` — confirmed by repo-wide search. This is leftover scaffolding (likely from a pre-Next.js/Replit starter) coexisting with, but entirely bypassed by, the real Next.js API routes under `src/app/api/`.

---

## 5. Audit pipeline — sequence diagram (intake → results)

```mermaid
sequenceDiagram
    autonumber
    actor User
    participant FE as Next.js Frontend<br/>(AnalysisForm / CohortPromptSelector)
    participant API as FastAPI app.py
    participant DB as Supabase
    participant Research as deep_research.py<br/>(Tavily + Claude/Mistral)
    participant Keywords as keyword_extractor.py /<br/>url_keyword_extractor.py (Mistral)
    participant Cohorts as cohort_generator.py /<br/>prompt_generator.py (Claude→Mistral)
    participant Exec as multi_llm_executor.py
    participant BrightData as BrightData API<br/>(ChatGPT/Gemini/Perplexity)
    participant Selenium as Selenium/Chrome<br/>(Google AI Overview)
    participant Score as scoring_engine.py /<br/>share_of_voice.py

    User->>FE: Fill brand/product/URL, submit
    FE->>API: POST /api/analysis/run (JWT)
    API->>API: Check PLAN_LIMITS (max_projects)
    API->>DB: save_session() [analysis_sessions]
    API-->>FE: {session_id, status:"started"}
    API->>API: background_tasks.add_task(execute_analysis_workflow)

    Note over API,Research: Phase 1 — research, keywords, cohorts (async, polled via status)
    API->>Research: conduct_deep_research(brand, url, industry)
    Research->>Research: Tavily search (brand + competitors)
    Research->>Research: Claude extracts competitors/industry (Mistral fallback)
    Research-->>API: research_data {competitors, category, ...}
    API->>DB: update_session_status(progress=25)

    alt website_url provided
        API->>Keywords: extract_keywords_from_url() [raw HTTP to api.mistral.ai]
    else no URL
        API->>Keywords: extract_keywords() [Mistral SDK]
    end
    Keywords-->>API: keywords[]

    API->>Cohorts: generate_cohorts(brand, research, keywords) [Claude→Mistral]
    Cohorts-->>API: 5 cohorts
    API->>DB: save_cohorts()
    API->>Cohorts: generate_prompts_by_cohort() per cohort [Claude→Mistral]
    Cohorts-->>API: prompts[] per cohort
    API->>DB: save_prompts_with_cohorts()
    API->>DB: update_session_status(status="pending_selection")

    FE->>API: GET /api/analysis/status/{session_id} (poll, unauth'd)
    API-->>FE: {status:"pending_selection"}
    FE->>API: GET /api/analysis/cohorts/{session_id}
    API-->>FE: cohorts + prompts
    User->>FE: Select cohorts/prompts + LLMs

    FE->>API: POST /api/analysis/execute-selected-prompts/{session_id}
    API->>API: Check PLAN_LIMITS (max_prompts_per_project)
    API->>DB: save_custom_cohort / save_custom_prompts
    API->>API: background_tasks.add_task(execute_prompts_workflow)
    API-->>FE: {status:"executing"}

    Note over API,Score: Phase 2 — LLM execution + scoring (async)
    API->>Exec: execute_prompts_multi_llm_sync(prompts, llms)
    par Claude / Mistral (direct API)
        Exec->>Exec: anthropic_client.messages.create (web_search tool)
        Exec->>Exec: mistral_client.chat.complete (3x retry)
    and ChatGPT / Gemini / Perplexity (if BrightData dataset configured)
        Exec->>BrightData: POST /datasets/v3/trigger
        BrightData-->>Exec: snapshot_id
        Exec->>BrightData: GET /datasets/v3/progress & /snapshot (poll)
        BrightData-->>Exec: scraped answers + citations
    and Google AI Overview
        Exec->>Selenium: setup_driver() + extract_ai_overview_links()
        Selenium-->>Exec: AI Overview text + source links
    end
    Exec-->>API: llm_responses[] {response, citations, llm_name}

    API->>Score: calculate_scores(responses, brand, keywords, competitors)
    Score-->>API: scored_results[] {mention/position/richness/keyword/weighted}
    API->>DB: save_llm_response() + save_scoring_result() per result

    API->>Score: calculate_share_of_voice(scored_results, competitors)
    Score-->>API: ranked_brands[] {share_percentage, rank}
    API->>DB: save_competitors() + save_share_of_voice()

    API->>Score: aggregate_results(scored_results)
    API->>DB: save_brand_score_summary()
    API->>DB: update_session_status(status="completed", progress=100)
    API->>DB: record_daily_metrics(session_id) [upsert daily_brand_metrics]
    API->>DB: sync monitored_prompts (if linked to a project, not scheduled)

    FE->>API: GET /api/analysis/status/{session_id} (poll detects "completed")
    FE->>API: GET /api/results/{session_id} (JWT + ownership check)
    API->>DB: get_session_results_aggregated()
    API-->>FE: full results {brand_scores, share_of_voice, llm_responses, citations}
    FE->>User: Render AnalysisResults (overview/prompts/competitors/citations tabs)
```

---

## Appendix: scope notes

- This map covers `GEO-backend/app.py` route-level behavior and `GEO-frontend/src/app` pages/components only. It does not re-derive the scoring formulas or third-party integration details already documented in `docs/geo-integrations-map.md` from a prior pass — see that file for the full external-API inventory and secret-hygiene findings (hardcoded tokens in `cost_tracking.py`, root-level `gemini.py`/`gpt.py`/`perplexity.py`, `ngrok.yml`).
- No file was modified, created (beyond this one), or deleted. No git state-changing command was run.
