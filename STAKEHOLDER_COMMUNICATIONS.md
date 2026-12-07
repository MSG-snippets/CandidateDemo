# Stakeholder Communications: LeetCode Integration MVP Review Findings

**Review Completed:** 2026-12-07  
**Status:** 5 reviewers complete (Feasibility, Security, Design, Coherence, Scope)  
**Timeline:** Pre-implementation phase 2–3 days → Sprint start (pending blocker resolution)

---

## 📧 1. ALL-HANDS KICKOFF (Email to Full Team)

**Subject:** LeetCode Integration MVP — Review Complete, 7 Critical Blockers to Resolve

---

**Hi Team,**

Our comprehensive review of the LeetCode Integration MVP plan is complete. **Good news:** Feasibility and Scope reviewers gave conditional approval — the work is achievable in 2–3 weeks. **Important:** 5 reviewers identified 35 total findings, including **7 critical blockers** that must be resolved before development starts.

**Timeline:**
- **Pre-Implementation Phase:** 2–3 days (this week)
- **Sprint Kick-Off:** Early next week (after all blockers resolved)
- **Development:** Weeks 1–3 (10–14 days actual work, 7-day buffer)

**What We Need From You:**
1. **Review the consolidated findings:** [Artifact Link]
2. **If you own a blocker area** (see below), expect a targeted email this week with specific action items
3. **Attend blockers resolution meeting** (Day 2–3) to sign off on decisions

**Where Blockers Land:**
- 🔐 **Security Team** → Authorization & rate-limiting design
- 📐 **Backend Architect** → Module1→Module4 API contract
- 👔 **Product Owner** → Caching requirement (mandatory/optional)
- 🏗️ **Module4 Team** → Problem pre-seeding strategy
- 📋 **Tech Lead / Doc Owner** → Fix documentation errors

**Key Wins from Review:**
- ✅ Feasibility approved (2–3 weeks realistic)
- ✅ Scope well-bounded (clear MVP boundary)
- ✅ All requirements traceable to implementation units
- ✅ No architectural blockers

**Next Step:** Detailed emails to each ownership area coming today/tomorrow with specific action items.

Questions? Reach out or comment on the artifact link above.

---

## 📧 2. PRODUCT OWNER

**Subject:** LeetCode MVP — 1 Critical Decision Needed This Week: Caching Requirement

---

**Hi [Product Owner],**

The feasibility and scope reviews flagged one critical decision that affects timeline and scope: **Is caching mandatory for MVP or optional for Phase 1b?**

**The Issue:**
- R2 (Fetch LeetCode Questions) states: "Respect LeetCode rate limits and implement caching"
- Plan lists U4 (Cache Service) as in-scope but doesn't mark it critical-path
- **Risk:** Dev team defers caching post-MVP; production hits LeetCode rate limits week 1

**Your Decision:**
Choose one:

**Option A: Caching MANDATORY for MVP**
- Allocates 1–2 extra days to timeline (10–14 → 11–16 days actual work)
- Guarantees production-ready performance from day 1
- More dev effort upfront
- **Impact:** Timeline stays 2–3 weeks (still feasible)

**Option B: Caching OPTIONAL for Phase 1b (Week 4)**
- MVP goes live with direct LeetCode API calls (no cache)
- Fallback: Error handling if LeetCode rate-limits (users see: "Limited questions available, refreshing in 1 hour")
- Faster MVP (1–2 days saved)
- Phase 1b (week 4) adds caching optimization
- **Risk:** Initial production performance may feel slow (~2 sec per fetch); depends on user volume

**Data to Inform Decision:**
- Estimated user volume week 1–2 (candidates being interviewed)
- SLA tolerance: Max fetch time for interview prep (product requirements)
- Risk appetite: Can we patch caching post-launch if needed?

**What We Need:**
- [ ] Decision: Option A or B? (by EOD Day 1)
- [ ] Rationale (1–2 sentences)
- [ ] Sign-off on updated timeline (if Option A)

**Additional Blockers Affecting You:**
- R5 (MVP scope boundary: "LeetCode only, no auth, no persistence") — must be traced to units so dev team doesn't accidentally add HackerRank, auth, or persistent storage
- Module4 problem pre-seeding strategy (manual, auto-import, or bootstrap script) — coordinate with Module4 lead

---

## 📧 3. BACKEND ARCHITECT

**Subject:** LeetCode MVP — 2 Critical Decisions Needed: Auth, Rate-Limiting, API Contract

---

**Hi [Backend Architect],**

Security review flagged **2 critical vulnerabilities** that must be designed & implemented before development starts, plus 1 formal API spec.

### 🔴 Critical Issues

**#1: Missing Authorization on /api/leetcode-questions**
- Current: Endpoint exposed without authentication
- Risk: Anyone can fetch candidate data (candidateId, difficulty level, questions)
- **Fix Required:** Add authentication before first request reaches production

Options:
- **Admin-Key Auth** (like /module4/admin/results): Requires `X-Admin-Key` header with ADMIN_API_KEY env var
- **Session-Token Auth** (like existing Module1 endpoints): Requires valid session token from request
- **Server-to-Server Only** (Recommended): No direct client calls; Module1 fetches for client, adds extra hop

**Recommendation:** Server-to-server (cleanest separation, no token leakage risk)

---

**#2: No Rate-Limiting**
- Current: Unlimited API calls to LeetCode; no protection on /api/leetcode-questions endpoint
- Risk: LeetCode will block requests (DoS-like impact); Production useless

**Fix Required:** Implement 2 rate limiters

**Limiter 1: LeetCode API (U1 LeetCodeClient)**
- Token-bucket: 100 req/min to LeetCode
- Cache hit: Bypass LeetCode entirely
- Cache miss: 1 LeetCode API call per unique {candidateId, difficulty}
- Fallback: If LeetCode rate-limited, return cached data + warning

**Limiter 2: /api/leetcode-questions Endpoint (U3)**
- Per-candidate: Max 5 calls/min
- Prevents abuse (candidate repeatedly refreshing question list)

**Deliverables:**
- [ ] Rate-limiter implementation spec (token-bucket, thresholds, fallback behavior)
- [ ] Auth design spec (which option above: admin-key, session-token, or server-to-server?)
- [ ] Error sanitization spec (never leak LeetCode API details to client)
- [ ] Monitoring/alerting requirements (track API calls, cache hits, rate-limit events)

---

**#3: Module1→Module4 API Contract Specification**
- Current: Undefined cross-module interface
- Risk: Module1 and Module4 teams build incompatible interfaces; integration fails day 15

**What to Spec:**

```
Endpoint: POST /session/start (existing Module4 endpoint, enhanced)

New Optional Parameter:
  problem_ids?: List[int]  (array of LeetCode problem IDs, max 5 items)

Request Body Schema:
{
  "candidate_id": "string (required)",
  "candidate_name": "string (required)", 
  "candidate_email": "string (required)",
  "problem_ids": ["int (optional)"],
  "required_count": "int (default: 3)"
}

Response Schema:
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

Error Handling:
- 400: Invalid problem_ids (not found, duplicate, > 5 items)
- 400: Duplicate problem_ids in request (deduplicate server-side)
- 500: Database error (generic message; log full error)

Backward Compatibility:
- If problem_ids omitted → fall back to random assignment (existing behavior)
- Existing Module4 clients continue to work unchanged
```

**Deliverables:**
- [ ] Formal API spec (OpenAPI/Swagger or design doc)
- [ ] Validation logic for problem_ids (deduplicate, check bounds, verify existence)
- [ ] Error handling spec (all error cases + sanitization)
- [ ] Cross-team sign-off with Module4 (day 2–3)

---

**Timeline for These Decisions:**
- **Day 1:** Auth design, rate-limiting thresholds finalized
- **Day 2–3:** API contract reviewed & signed off with Module4 team
- **Ready for coding:** Day 3 EOD

---

## 📧 4. MODULE4 TEAM LEAD

**Subject:** LeetCode MVP — 1 Critical Decision Needed: Problem Pre-Seeding Strategy

---

**Hi [Module4 Team Lead],**

One critical blocker for Module4: **How do LeetCode problems get into your database before U7 (Integration) starts?**

**The Context:**
- Module1 fetches 3–5 LeetCode problems for each candidate (U1–U4)
- Module4 needs those same problems in its database to run coding sessions (U7 Integration)
- Module4 development starts day 10–11 (after Module1 completes U6)
- **For U7 tests to run, problems must be pre-seeded by day 10**

**Three Options:**

**Option A: Manual Pre-Seed**
- HR team manually uploads 20–50 LeetCode problems to Module4.Problem table before MVP goes live
- Pros: Simple, full control, no cross-module coupling
- Cons: Maintenance burden, doesn't scale, manual process
- Timeline: HR does this day 8–9, before U7 starts
- **Your Effort:** Provide SQL template or import script for HR to load problems

**Option B: Auto-Import (Module1 → Module4)**
- Module1 auto-syncs fetched problems to Module4 database (via new API endpoint)
- Pros: Scalable, real-time, fresh problems
- Cons: Adds cross-module coupling, requires Module1→Module4 write API (security review needed)
- Timeline: Module1 pushes problems as they fetch; Module4 receives/stores
- **Your Effort:** New API endpoint to receive + store problems from Module1

**Option C: One-Time Bootstrap Script**
- HR/admin runs script to fetch & seed 20–50 canonical LeetCode problems before MVP goes live
- Pros: Decoupled, one-time cost, no ongoing maintenance
- Cons: Requires script development, manual trigger
- Timeline: Run day 8–9, before U7 starts
- **Your Effort:** Collaborate on script (Module1 dev + Module4 dev), verify import

**Your Decision:**
Choose Option A, B, or C. We recommend **Option A (simplest) or Option C (most scalable)**.

**What We Need:**
- [ ] Decision: Which option? (by EOD Day 1)
- [ ] Database schema confirmation: Can you import problems with IDs, title, difficulty, link, topic?
- [ ] Timeline: When can problems be pre-seeded? (target: day 8–9, before U7 starts day 10–11)
- [ ] Test data: Confirm Module4 has test/sandbox environment for U7 testing

**Additional Context:**
- Module1→Module4 API contract (formal spec) depends on your pre-seeding choice — if Option B, need new API; if Option A/C, no new API needed
- Product owner also deciding caching requirement (might affect timeline if caching added to critical path)

---

## 📧 5. SECURITY TEAM

**Subject:** LeetCode MVP — 2 Critical Vulnerabilities Require Design Sign-Off This Week

---

**Hi [Security Team],**

Security review identified **2 critical vulnerabilities** in the LeetCode integration that must be designed & approved before development starts.

### 🔴 Critical Issues

**#1: Missing Authorization on /api/leetcode-questions**
- **Current:** Endpoint `GET /api/leetcode-questions?candidate_id=X&difficulty=Y` has no authentication
- **Exposure:** Anyone (internal or external) can fetch:
  - Candidate ID
  - Experience level (inferred from difficulty mapping)
  - Question list prepared for interview
- **CVSS:** High (data exposure, no auth)

**Required Fix:**
- Choose auth method: Admin-key, session-token, or server-to-server
- Implement before first request hits production
- Test: Verify unauthenticated requests return 401/403

---

**#2: No Rate-Limiting on LeetCode API Calls**
- **Current:** Unlimited outbound API calls to LeetCode
- **Exposure:** LeetCode will block excessive requests; API goes silent in production
- **Impact:** Interview prep broken; users see errors
- **CVSS:** Medium-High (DoS-like impact, though not intentional attack)

**Required Fix:**
- Token-bucket rate limiter on LeetCode API calls (100 req/min estimated)
- Per-candidate rate limiter on /api/leetcode-questions endpoint (5 req/min per user)
- Fallback when rate-limited: Return cached data + warning message
- Monitoring/alerting: Alert ops if LeetCode rate-limited 2+ times/hour

---

### 🟡 Important Issues (Also Flagged)

1. **PII Leakage:** Full candidateId in logs/cache keys → sanitize to "cand_***" prefix
2. **Error Exposure:** Raw LeetCode errors leak API structure → sanitize all external API errors
3. **Cross-Module Auth:** Module1→Module4 problem_ids calls not authenticated → verify Module1 sender
4. **Input Validation:** Module4 problem_ids parameter lacks validation → add strict checks

---

**What We Need:**
- [ ] Review & approve auth design (option: admin-key / session-token / server-to-server)
- [ ] Review & approve rate-limiting thresholds + fallback strategy
- [ ] Security sign-off on Module1→Module4 API contract (day 2–3, after backend architect drafts it)
- [ ] Review implementation checklist for critical + important issues
- [ ] Confirm if PII/error sanitization review needed in code review phase

**Timeline:**
- **Day 1:** Auth design & rate-limiting strategy approved
- **Day 2–3:** Module1→Module4 API contract reviewed & signed off
- **Ready for coding:** Day 3 EOD

---

## 📧 6. HR / OPERATIONS TEAM

**Subject:** LeetCode Integration MVP — Possible Action Item: Problem Pre-Seeding (Decide with Module4)

---

**Hi [HR/Ops Lead],**

The LeetCode integration MVP may require HR involvement in one area: **seeding LeetCode problems into Module4's database** before interviews go live.

**Background:**
- Module1 will fetch 3–5 LeetCode problems for each candidate based on experience level
- Module4 (the interview platform) needs those same problems available in its database
- Module4 development starts mid-sprint; needs problems seeded by day 10 at latest

**Three Possible Scenarios (Product + Module4 to Decide):**

**Scenario A: Manual Upload by HR** ← You handle this
- HR manually uploads 20–50 canonical LeetCode problems to Module4 database
- Effort: One-time ~1–2 hours
- Timeline: Day 8–9 of sprint
- Deliverable: CSV or JSON file of problems to import

**Scenario B: Auto-Import from Module1** ← Module4 handles this
- Module1 pushes problems to Module4 as they're fetched
- HR involvement: None
- Effort: Module4 dev team builds API to receive problems

**Scenario C: Bootstrap Script** ← Shared effort
- HR + dev team collaborate on script to fetch & seed problems
- HR provides: LeetCode problem IDs or list of recommended problems
- Dev team provides: Script + import mechanism

**What We'll Confirm:**
- [ ] By **EOD Day 1:** Module4 team decides which scenario (A, B, or C)
- [ ] If Scenario A: HR prepares 20–50 problem IDs or curated list (what difficulty levels? what topics?)
- [ ] If Scenario A/C: HR confirms availability to do upload day 8–9

**No action needed today.** We'll follow up with final decision (Scenario A/B/C) by EOD Day 1. If HR's involvement is needed, we'll send detailed instructions.

---

## 📧 7. QA / TESTING TEAM (Optional, if applicable)

**Subject:** LeetCode Integration MVP — Testing Considerations & Performance Baseline

---

**Hi [QA Lead],**

Scope review flagged that **testing has a tight timeline** in this sprint. Early heads-up on what to prepare:

**U9 (Testing & Error Scenarios) includes:**
- Backend integration tests (LeetCode API mocking, error handling, caching)
- Frontend integration tests (React component, error states, accessibility)
- Performance baseline: Cached responses < 500ms (soft target: < 100ms)
- Load test: 100 concurrent requests (optional if timeline slips)

**Critical Test Scenario:**
- Fallback behavior when LeetCode API rate-limited (should return cached data + warning, not error)

**Timeline Consideration:**
- U9 overlaps with U6–U7 development (days 12–15)
- Only 7-day testing buffer total
- If performance testing requires optimization, could slip timeline
- **Recommendation:** Prepare test plan + mock data now; defer concurrent-load testing to post-MVP if needed

**What to Prepare:**
- [ ] Test plan outline (by Day 1 of sprint)
- [ ] Mock LeetCode API responses (error cases, rate-limit, edge cases)
- [ ] Performance test harness (if running baseline measurements)
- [ ] Accessibility test checklist (WCAG 2.1 AA)

---

---

## 📋 TEMPLATE: Blocker Status Update (Use Daily Until Resolved)

**Subject:** LeetCode MVP — Blocker Status Update [Day X/3]

---

**Blockers Status (EOD Day X):**

| Blocker | Owner | Status | Notes |
|---------|-------|--------|-------|
| 1. Fix documentation | Tech Lead | ⏳ | XYZ updated; still need ABC |
| 2. Trace R5 | Product | ⏳ | In progress |
| 3. Cite KTD2 | Tech Lead | ⏳ | Pending blocker 1 completion |
| 4. Caching requirement | Product Owner | ⏳ | Decision TBD EOD Day X |
| 5. Pre-seeding strategy | Module4 Lead | ⏳ | Reviewing options |
| 6. API contract | Backend Arch | ⏳ | Depends on blocker 5 |
| 7. Auth & rate-limiting | Security + Backend | ⏳ | Design doc in review |

**Blockers Ready for Resolution:** Blocker 1 (expected EOD Day X)  
**Blockers Still Waiting:** Blockers 4, 5, 7 (decisions pending)

**Next Checkpoint:** Day X+1 EOD — expect 3–4 blockers resolved

---

## 📋 TEMPLATE: Sprint Kick-Off Confirmation (Use When All Blockers Resolved)

**Subject:** LeetCode MVP — All Blockers Resolved ✅ Ready for Sprint Kick-Off

---

**Hi Team,**

✅ **All 7 critical blockers have been resolved.** Sprint kick-off is a go!

**Decisions Finalized:**
- Caching: [Mandatory / Optional Phase 1b]
- Pre-seeding: [Option A / B / C]
- Auth method: [Admin-key / Session-token / Server-to-server]
- Rate-limiting: [Design approved]
- API contract: [Spec finalized & signed]
- Documentation: [Errors fixed, R5/KTD2 traced]

**Timeline Confirmed:**
- Development: 2–3 weeks (10–14 days actual work)
- Kickoff: [Date]
- Sprint end: [Date]

**Artifacts Ready:**
- ✅ Formal Module1→Module4 API spec
- ✅ Auth & rate-limiting design doc
- ✅ Pre-implementation checklist (all items complete)
- ✅ Updated plan (blockers resolved, errors fixed)

**Let's build! 🚀**

---

**Questions or Feedback?** Reply to this thread or comment on the consolidated findings artifact.
