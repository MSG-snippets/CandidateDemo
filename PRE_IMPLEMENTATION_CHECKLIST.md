# LeetCode Integration MVP — Pre-Implementation Checklist

**Goal:** Resolve 7 critical blockers before sprint kick-off  
**Timeline:** 2–3 days (can be parallelized after documentation fixes)  
**Last Updated:** 2026-12-07  
**Status:** ⏳ Pending

---

## 🔴 Tier 1: Documentation Fixes (Must Complete First)

### ✅ Blocker 1: Fix Unit Numbering & Copy-Paste Errors
**Source:** Coherence Review  
**Owner:** Doc owner / Tech lead  
**Effort:** 30 min  
**Risk if unresolved:** Developers confused by duplicate unit headers; U8 and U9 responsibilities unclear

**What to do:**
- [ ] Line 1092: Rename "U7. Testing & Error Scenarios" → "U9. Testing & Error Scenarios"
- [ ] Lines 1034–1089: **DELETE** entire section (duplicate of U8 content: CandidateProfile integration)
- [ ] Verify U1–U9 headers appear exactly once each in final document
- [ ] Run automated check: `grep -n "^### U[0-9]" plan.md | wc -l` → should output 9

**Success Criteria:**
- Document has exactly 9 unique unit sections (U1–U9)
- No duplicate headers or content between units
- Table of Contents matches actual section numbering

**Blockers:** None (independent)

---

### ✅ Blocker 2: Trace R5 (MVP Scope Boundary) to All Relevant Units
**Source:** Coherence Review  
**Owner:** Product owner / Tech lead  
**Effort:** 1–2 hours  
**Risk if unresolved:** Developer accidentally adds HackerRank, persistent storage, or auth—violates MVP scope

**What to do:**
- [ ] Identify all units that enforce R5 ("LeetCode only, no auth, no persistence"):
  - U1 (LeetCode client) → Must reject non-LeetCode sources
  - U2 (Experience mapper) → Must use only config, not database
  - U3 (API endpoint) → Must not require authentication
  - U4 (Cache service) → Must not persist to database (in-memory only)
  - U5 (React component) → Must not store selections beyond session
  - U7 (Module4 coordination) → Must not modify auth requirements
- [ ] Add explicit reference in each unit's Approach section: `"per R5: MVP scope requires LeetCode-only integration, no auth, no persistence"`
- [ ] Add R5 to Definition of Done: `"Code review: Confirm no HackerRank/auth/persistent-storage changes introduced"`

**Success Criteria:**
- Each of 6 units above has explicit R5 citation in document
- Definition of Done includes R5 boundary check
- Dev team confirms understanding in kick-off meeting

**Blockers:** None (independent)

---

### ✅ Blocker 3: Explicitly Cite KTD2 (Module1 as Integration Point)
**Source:** Coherence Review  
**Owner:** Tech lead / Architect  
**Effort:** 1 hour  
**Risk if unresolved:** Dev team unclear on why Module1 chosen; may debate architecture mid-sprint

**What to do:**
- [ ] Add "per KTD2 (Module1 as integration point)" reference to units U1–U4 Approach sections
- [ ] Add KTD2 citation to U6 (Module1→Module4 coordination): "Module1 owns problem selection per KTD2"
- [ ] Document why Module1 chosen (from KTD2 rationale): "Reduces coupling; Module1 owns interview prep workflow"
- [ ] Add to Architecture Decision Log or kick-off deck: KTD2 tradeoff vs alternatives (Module4-owned, hybrid)

**Success Criteria:**
- KTD2 explicitly cited in 5+ unit sections
- Dev team can explain "why Module1" without referencing original KTD document
- Architecture decision documented in team wiki/knowledge base

**Blockers:** None (independent)

---

## 🔴 Tier 2: Requirement Clarifications (Prerequisite for Design & Tech Specs)

### ✅ Blocker 4: Resolve Caching Requirement (R2 Ambiguity)
**Source:** Scope Review, Feasibility Review  
**Owner:** Product owner + Tech lead  
**Effort:** 2–4 hours  
**Risk if unresolved:** Dev team defers caching post-MVP; production hits LeetCode rate limits week 1

**What to do:**
1. **Clarify Requirement:**
   - [ ] Review R2: "Retrieve 3–5 LeetCode problems matching candidate experience; respect rate limits and implement caching"
   - [ ] **Decision required:** Is caching MANDATORY for MVP or OPTIONAL for first deploy?
     - **If MANDATORY:** Add U4 to critical path; allocate 1–2 days. Performance baseline: <500ms cached, <2s fresh.
     - **If OPTIONAL:** Document as Phase 1b (week 4); establish fallback (direct API calls, error handling for rate limits)
   - [ ] Document LeetCode rate-limit policy: official limit is unknown (undocumented GraphQL endpoint); estimate 100 req/min based on web traffic
   - [ ] Set caching TTL: 24 hours (per plan) or configurable?

2. **Update Plan:**
   - [ ] Add caching decision to Planning Contract (KTD section) or Implementation Constraints
   - [ ] If MANDATORY: Revise critical-path timeline (10–14 days → 11–16 days)
   - [ ] If OPTIONAL: Create separate "Phase 1b" section; link to scope-out items

**Success Criteria:**
- Product owner signs off on caching requirement (mandatory/optional)
- If MANDATORY, timeline updated and dev team aware
- If OPTIONAL, fallback strategy documented (rate-limit error handling, logging, alerts)
- LeetCode rate-limit assumptions documented for future optimization

**Blockers:** None (independent)

---

### ✅ Blocker 5: Define Module4 Problem Pre-Seeding Strategy
**Source:** Scope Review, Feasibility Review  
**Owner:** Module4 team lead + HR/Product  
**Effort:** 2–4 hours  
**Risk if unresolved:** Module4 team starts U7 (day 10–11) with no problems in database; U7 tests fail; blockers timeline

**What to do:**
1. **Decide Pre-Seeding Approach:**
   - [ ] **Option A: Manual Pre-Seed**
     - HR team manually uploads 20–50 LeetCode problems to Module4 database before interview season
     - Pros: Simple, full control
     - Cons: Maintenance burden, doesn't scale
   - [ ] **Option B: Auto-Import (Module1 → Module4)**
     - Module1 auto-syncs fetched problems to Module4 at U6 completion
     - Pros: Scalable, real-time
     - Cons: Adds coupling, requires new API endpoint (Module1 → Module4 write)
   - [ ] **Option C: One-Time Bootstrap**
     - HR/admin runs one-time script to fetch & seed 20–50 canonical problems before MVP goes live
     - Pros: Decoupled, one-time cost
     - Cons: Requires script, manual trigger

2. **Document Strategy:**
   - [ ] Update U7 Approach: "Assumes problems pre-seeded via [Option A/B/C]"
   - [ ] Add pre-seed checklist to Definition of Done: "Before U7 testing, confirm ≥20 LeetCode problems in Module4.Problem table"
   - [ ] Document any new API endpoints needed (if Option B chosen)
   - [ ] Add test scenario to U9: "Verify pre-seeded problems appear in Module4 session creation"

3. **Coordinate Timeline:**
   - [ ] Schedule pre-seeding for day 8–9 (before U7 starts day 10–11)
   - [ ] Confirm Module4 database schema supports import (problem_id, difficulty, title, link, etc.)
   - [ ] Confirm Module4 team has test data or sandbox environment

**Success Criteria:**
- Product owner & Module4 lead agree on pre-seeding strategy
- Strategy documented in plan or technical spec
- Module4 team confirms database readiness (schema, test data, import process)
- Pre-seeding task added to sprint backlog with owner & due date

**Blockers:** Requires decision from product owner + Module4 lead

---

## 🔴 Tier 3: Technical Specifications (Prerequisite for Coding)

### ✅ Blocker 6: Define Module1→Module4 API Contract Formally
**Source:** Feasibility Review, Coherence Review  
**Owner:** Backend architect + Module4 team lead  
**Effort:** 4–6 hours  
**Risk if unresolved:** Module1 and Module4 teams implement incompatible interfaces; integration fails day 15–16

**What to do:**
1. **Formal API Spec:**
   - [ ] Endpoint: `POST /session/start` (existing Module4 endpoint, enhanced)
   - [ ] New optional parameter: `problem_ids?: List[int]` (array of LeetCode problem IDs)
   - [ ] Request body schema:
     ```json
     {
       "candidate_id": "string (required)",
       "candidate_name": "string (required)",
       "candidate_email": "string (required)",
       "problem_ids": ["int (optional, max 5 items)"],
       "required_count": "int (default: 3)"
     }
     ```
   - [ ] Response schema:
     ```json
     {
       "session_id": "string",
       "problems": [
         {
           "id": "int",
           "title": "string",
           "difficulty": "enum: easy|medium|hard",
           "link": "string"
         }
       ],
       "status": "enum: created|error",
       "error_message": "string (if status=error)"
     }
     ```

2. **Error Handling:**
   - [ ] Invalid problem_ids (not found, duplicate): Return 400 with details
   - [ ] Duplicate problem_ids in request: Deduplicate server-side, log warning
   - [ ] problem_ids exceeds 5 items: Return 400 "max 5 problems allowed"
   - [ ] problem_ids omitted: Fall back to random assignment (backward compatible)
   - [ ] Database error: Return 500 with generic message; log full error (don't expose)

3. **Backward Compatibility:**
   - [ ] If `problem_ids` omitted, Module4 behaves as today (random assignment)
   - [ ] Existing Module4 clients (not Module1) continue to work
   - [ ] No breaking changes to existing response schema

4. **Documentation:**
   - [ ] Add spec to tech design document or OpenAPI/Swagger file
   - [ ] Add validation logic to Module4 StartRequest model (U7)
   - [ ] Add test cases to U9 (integration tests)
   - [ ] Document assumption: "LeetCode problem IDs must exist in Module4.Problem table (pre-seeded per Blocker 5)"

**Success Criteria:**
- Backend architect & Module4 lead review & sign off on spec
- Spec includes all error cases and backward-compatibility notes
- OpenAPI/Swagger artifact created (if applicable)
- Module1 dev team has spec before starting U6 (Module1→Module4 coordination)

**Blockers:** Requires coordination between Module1 architect and Module4 lead

---

### ✅ Blocker 7: Design Authorization & Rate-Limiting Strategy
**Source:** Security Review  
**Owner:** Security team + Backend architect  
**Effort:** 3–5 hours  
**Risk if unresolved:** Endpoint exposed without auth (critical vulnerability); production rate-limited by LeetCode (DoS-like impact)

**What to do:**
1. **Authorization for /api/leetcode-questions:**
   - [ ] **Decision required:** Who can call this endpoint?
     - **Option A:** Only HR admins (admin key required, like /module4/admin/results)
     - **Option B:** Any session user (token-based auth, like existing Module1 endpoints)
     - **Option C:** Server-to-server only (no direct client calls; Module1 fetches for client)
   - [ ] Recommended: **Option C** (server-to-server)
     - Pros: No client-side token leakage, cleaner separation
     - Cons: Module1 must handle fetch, adds latency
   - [ ] Add `require_admin_key` or `require_session_auth` decorator (see admin.py pattern)
   - [ ] Document auth requirement in API spec (Blocker 6)

2. **Rate-Limiting Strategy:**
   - [ ] **LeetCode API (U1 client):**
     - Implement token-bucket rate limiter: 100 req/min to LeetCode
     - Cache hit: Bypass LeetCode entirely (cached response)
     - Cache miss: 1 LeetCode API call per unique {candidateId, difficulty} → ~5–10 calls/day during MVP
     - Fallback: If rate-limited by LeetCode, return cached data or error (TBD)
   - [ ] **Module1 endpoint (U3 /api/leetcode-questions):**
     - Implement per-candidate rate limiter: Max 5 calls/min per candidate
     - Prevents abuse: Candidate repeatedly refreshing question list
   - [ ] Add logging & alerting:
     - Log all rate-limit events (WARN level)
     - Alert ops if LeetCode API rate-limited 2+ times in 1 hour
   - [ ] Add monitoring dashboard: Track LeetCode API calls, cache hit ratio, endpoint latency

3. **Fallback & Error Handling:**
   - [ ] LeetCode API down (5xx error): Return cached data if available; else return error "LeetCode unavailable, using previous questions"
   - [ ] LeetCode rate-limited: Return cached data + warning "Limited questions available, refreshing in 1 hour"
   - [ ] Client receives error (never crashes, always provides fallback)
   - [ ] Never expose LeetCode API error details to client (sanitize in U3 endpoint)

4. **Implementation Checklist:**
   - [ ] Add rate-limit decorator to U1 LeetCodeClient (LeetCode API calls)
   - [ ] Add rate-limit decorator to U3 endpoint (/api/leetcode-questions)
   - [ ] Add `require_admin_key` or `require_session_auth` to U3 endpoint
   - [ ] Add logging & error sanitization in U3 (no LeetCode API errors leaked to client)
   - [ ] Add monitoring/alerting rules (ops/DevOps team)
   - [ ] Add test scenarios to U9: Rate-limit edge cases, fallback behavior

**Success Criteria:**
- Security team approves authorization & rate-limiting design
- Architecture spec documents both strategies (auth, rate-limit)
- Dev team has clear implementation requirements before starting U1–U3
- Fallback behavior tested in U9

**Blockers:** Requires security team review + ops/DevOps coordination

---

## 📋 Execution Order & Dependencies

```
Day 1 (Parallel, independent):
├─ Blocker 1: Fix documentation (30 min)
├─ Blocker 2: Trace R5 (1–2 hours)
└─ Blocker 3: Cite KTD2 (1 hour)

Day 1–2 (Parallel, after Tier 1):
├─ Blocker 4: Resolve caching requirement (2–4 hours) [Owner: Product]
├─ Blocker 5: Define pre-seeding strategy (2–4 hours) [Owner: Module4]
└─ Blocker 7: Auth & rate-limiting (3–5 hours) [Owner: Security + Backend]

Day 2–3 (After Tier 2 decisions):
└─ Blocker 6: Define API contract (4–6 hours) [Owner: Backend architect + Module4]
   (Prerequisite: Blocker 5 decision on pre-seeding affects API spec)
```

---

## ✅ Sign-Off Checklist

**Before sprint kick-off, confirm:**

- [ ] Product Owner
  - [ ] R5 traceability reviewed
  - [ ] Caching requirement (mandatory/optional) decided
  - [ ] Pre-seeding strategy (Option A/B/C) decided
  - [ ] Signs off on final plan

- [ ] Backend Architect
  - [ ] KTD2 citation reviewed
  - [ ] Module1→Module4 API spec reviewed & signed off
  - [ ] Auth & rate-limiting strategy approved
  - [ ] Ready to start U1–U4 development

- [ ] Module4 Team Lead
  - [ ] Pre-seeding strategy (Option A/B/C) agrees with capacity
  - [ ] Database schema confirmed (supports import)
  - [ ] Pre-seeding scheduled for day 8–9
  - [ ] API contract (Blocker 6) reviewed & ready for U7 development

- [ ] Security Team
  - [ ] Auth & rate-limiting strategy approved
  - [ ] No critical vulnerabilities remain on endpoint
  - [ ] Monitoring/alerting requirements documented

- [ ] HR/Product
  - [ ] 20–50 LeetCode canonical problems identified
  - [ ] Pre-seeding responsibility assigned (manual, auto, or bootstrap script)
  - [ ] Timeline confirmed (day 8–9 completion)

- [ ] Dev Team
  - [ ] All 7 blockers understood
  - [ ] No blockers block sprint start (all decisions made)
  - [ ] Ready to begin U1–U5 day 1

---

## 📊 Progress Tracking

| Blocker | Owner | Status | Due | Notes |
|---------|-------|--------|-----|-------|
| 1. Fix documentation | Doc owner | ⏳ | Today | 30 min fix |
| 2. Trace R5 | Product | ⏳ | Today | Parallelizable |
| 3. Cite KTD2 | Tech lead | ⏳ | Today | Parallelizable |
| 4. Caching requirement | Product owner | ⏳ | Day 2 | Mandatory/optional decision |
| 5. Pre-seeding strategy | Module4 lead | ⏳ | Day 2 | Option A/B/C decision |
| 6. API contract spec | Backend + Module4 | ⏳ | Day 3 | Depends on Blocker 5 |
| 7. Auth & rate-limiting | Security + Backend | ⏳ | Day 2 | Parallelizable after Blocker 1 |

---

**Last Updated:** 2026-12-07  
**Next Review:** Sprint Kick-Off Meeting (after all blockers resolved)
