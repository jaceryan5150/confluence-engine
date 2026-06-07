# Project Split: v1.5 (Stable) vs v2.5 (Development)

**Effective Date:** 2026-03-08
**Duration:** 3-6 months (estimate)
**Status:** Initial split complete. Both branches active.

---

## The Split

### What This Means

You and your buddy are now working on the same codebase in two different branches. You're not creating separate repos or forks—you're running two parallel tracks that can periodically sync critical fixes.

```
2026-03-08 (TODAY)
    ↓
  main (v1.5)                    v2-architecture (v2.5)
    ↓                                  ↓
  [BUG FIXES]                    [REGIME DETECTION]
  [POLISH]                        [HOMEOSTASIS]
  [MINOR FEATURES]                [FLYWHEEL]
    ↓                                  ↓
  STABLE FOR TRADING              LEARNING SYSTEM
    ↓                                  ↓
 3-6 months                       3-6 months
    ↓                                  ↓
  [READY TO SHIP v1.5.x]         [READY FOR v2.0 MERGE]
    ↓                                  ↓
  STAYS AS-IS                     MERGES TO MAIN
                                       ↓
                                   main becomes v2.0
```

---

## Your Buddy's Job (main — v1.5)

**Role:** Caretaker and validator of the stable tool.

### What He Owns

1. **Demo Hardening** (immediate)
   - Fix DuckDB lock issue with --reload
   - Ensure cache warmer works fresh-clone
   - Test end-to-end: setup → dashboard load

2. **Bug Fixes** (ongoing)
   - Any crashes, hangs, data corruption
   - API response errors
   - Frontend edge cases
   - Cache staleness issues

3. **Minor Improvements** (ongoing)
   - UI polish (colors, spacing, button feedback)
   - Performance tuning (faster loads, leaner queries)
   - Documentation (README clarity, setup guide)
   - Config refinements (better defaults in methods.yaml)

4. **Live Trading Validation** (3-6 months)
   - Run the engine against real market data
   - Log which zones actually predict reversals
   - Identify patterns in what works/doesn't
   - Document edge cases (gaps, limit moves, etc.)

### What He Does NOT Do

- Refactoring the pipeline architecture
- Adding regime detection (that's v2)
- Implementing outcome logging (that's v2)
- Changing method weight handling (that's v2)
- Building social trace system (that's v2)

**Principle:** main is frozen architecturally. Small improvements only.

---

## Your Job (v2-architecture — v2.5)

**Role:** Architect and implementer of the learning system.

### What You Own

**Sprint 4: Regime Detection + Homeostasis** (2-3 weeks)
- Regime detector (ADX/ATR-based classification)
- Weight regulator with bounds and circuit breakers
- Adaptive zone_width based on volatility
- Grade calibrator targeting distribution curve
- Tests for each regime class

**Sprint 5: Flywheel + Active Inference** (2-3 weeks)
- Outcome logger (classify zones after session)
- Error protocol (prediction error calculation)
- Weight updater (Hebbian/anti-Hebbian adjustment)
- Feature store with point-in-time joins
- weights.json live update mechanism
- Metrics dashboard (interest rate, prediction error trend)

**Sprint 6: Stigmergic Social Traces** (2-3 weeks)
- Trace data model with decay/reinforce dynamics
- Reddit + StockTwits scrapers
- NLP level extractor
- Trace → zone integration
- Trace lifecycle manager

**Sprint 7: Temporal Binding + Full Dashboard** (2-3 weeks)
- Temporal origin diversity scoring
- Cross-timescale simultaneity detection
- Updated zone scoring formula
- Regime-stratified backtest report
- Full system dashboard

**Post-Sprint: Validation & Hardening** (ongoing)
- Run flywheel on 6 months of backtest data
- Validate learning curves (interest rate metric)
- Ensure point-in-time correctness
- Performance profiling (actor overhead?)
- Prepare v2.0.0 release

### What You Do NOT Do

- Bug fixes to v1.5 (unless critical to v2)
- UI polish (might refactor anyway)
- README maintenance (your buddy owns that)
- Live trading validation (yet—v2 is research)

**Principle:** v2-architecture is experimental. You build the architecture, validate it works, then hand off to main when ready.

---

## Code Ownership

### Core Shared (Both Maintain)

```
config/methods.yaml              Both can edit, but v1.5 frozen architecturally
config/symbols.yaml              Both can edit
config/weights.json              v1.5 reads; v2 UPDATES via flywheel
src/confluence_engine/models.py  Both use, v2 might add fields (timeframe tracking, etc.)
src/confluence_engine/methods/   Both use, v2 might extend
```

### v1.5 Owns (main)

```
src/confluence_engine/
  api/                           FastAPI routes (v1 design)
  engine/pipeline.py             Batch pipeline orchestrator
  data/                          Cache, fetcher (v1 design)
frontend/                        React dashboard (v1 design)
scripts/warm_cache.py            v1.5 compatibility
tests/test_live_data.py          v1.5 validation
CLAUDE.md                        Project instructions (v1 version)
README.md                        User guide (v1 version)
```

### v2 Owns (v2-architecture)

```
src/confluence_engine/
  actors/                        NEW: Actor supervision tree
  inference/                     NEW: Active Inference engine
  homeostasis/                   NEW: Self-regulation subsystem
  social/                        NEW: Stigmergic traces
  regime/                        NEW: Regime detector
  flywheel/                      NEW: Learning loop
  temporal/                       NEW: Temporal binding
  engine/pipeline.py             REFACTORED: Actor-based orchestration
  api/                           REFACTORED: New endpoints for regime, weights, outcomes
  data/                          POTENTIALLY REFACTORED: Actor-aware caching
frontend/                        POTENTIALLY REFACTORED: New dashboards (regime, flywheel, metrics)
config/homeostasis.yaml          NEW: Setpoints, bounds, circuit breakers
config/weights.json              NOW LIVE: Updated by flywheel
tests/test_regime/               NEW: Regime detector tests
tests/test_flywheel/             NEW: Flywheel tests
tests/test_inference/            NEW: Active Inference tests
tests/test_temporal/             NEW: Temporal binding tests
docs/                            UPDATED: Architecture docs for v2
CLAUDE.md                        UPDATED: v2 instructions
README.md                        UPDATED: v2 user guide
```

---

## Critical Integration Points

### 1. Method Computation (Shared Interface)

**Both v1.5 and v2 call:**
```python
from confluence_engine.methods import StandardPivots, CamarillaActor, ...
levels = method.compute_levels(ohlcv)
```

**This interface is LOCKED.** Both branches use it. If v2 refactors methods into actors, the interface stays the same.

### 2. Zone Clustering (Potential Divergence)

**v1.5:** Current clustering with ATR-adaptive zone_width.

**v2:** Same clustering, but zone_width is now homeostatic (adapts to volatility regime).

**Integration:** v1.5 ignores homeostasis. v2 adds it on top. The clustering algorithm itself doesn't change.

### 3. Zone Scoring (Divergence)

**v1.5:** Static scoring formula.
```python
score = method_count + diversity_bonus + timeframe_weight + freshness + departure
```

**v2:** Regime-aware + temporal binding.
```python
score = (method_count + diversity_bonus + timeframe_weight + freshness + departure)
      + regime_bias[method]  # NEW
      + temporal_binding_score  # NEW
```

**Integration:** v1.5 doesn't know about regime_bias or temporal_binding. v2 computes both. On merge, v1.5's scoring is replaced by v2's enhanced version.

### 4. weights.json (Critical)

**v1.5 uses:** `config/weights.json` as static method weights. Loaded at startup, never updated.

**v2 uses:** `config/weights.json` as live, evolving weights. Updated nightly by the flywheel.

**Integration:** Same file, different semantics.
- v1.5: `"standard_pivots": 1.0` (fixed)
- v2: `"standard_pivots": 0.92` (adjusted from 1.0 based on learning)

On merge to v2.0, v1.5's old weights.json is replaced by v2's learned weights.

---

## Syncing Strategy

### Every 2 Weeks: Lightweight Sync

Check if v1.5 has critical bug fixes. If so, cherry-pick to v2:

```bash
# From v2-architecture branch
git log origin/main --oneline -20  # See recent v1.5 commits
git cherry-pick <hash>  # Grab the bug fix
```

**Critical bug fixes worth pulling:**
- Cache corruption bugs
- API crashes
- Data fetcher timeouts
- DuckDB lock issues
- Security issues

**NOT worth pulling:**
- UI polish
- Documentation tweaks
- Config refinements

### Every Month: Full Status Sync

You and your buddy meet:
- v1.5: What's blocking? What's working great?
- v2: Architecture decisions, any issues?
- Should we pull anything from v1.5?
- Are we on track for 3-6 month timeline?

### Before v2 Merge: Deep Integration Audit

Before merging v2-architecture back to main, audit:

```
✓ All v1.5 bug fixes are in v2-architecture
✓ All v1.5 improvements are considered
✓ API backwards compatibility (does v2 break existing clients?)
✓ Database schema compatibility (can v2 read v1.5's cache?)
✓ Config file compatibility (weights.json, methods.yaml)
✓ Test suite passes on both branches
```

---

## Success Criteria

### v1.5 Success (After 3-6 Months)

- Runs stably against live market data
- Your buddy has logged 100+ zone outcomes
- Identified which methods work best in which regimes (manual observation)
- Zero crashes or data corruption
- Documentation is clear and complete
- New traders can set up and use in < 30 minutes

### v2.5 Success (After 3-6 Months)

- All 5 upgrades implemented (regime, homeostasis, flywheel, social, temporal)
- Backtests show learning curve (interest rate metric improving)
- Point-in-time correctness validated
- Social trace system working
- Ready to merge to main as v2.0
- Architecture can handle 3-5 years of evolution without major redesign

---

## Timeline

```
Week 1 (now)
  ├─ v1.5 team: Demo hardening, DuckDB reload fix
  └─ v2 team: Regime detector design sprint

Weeks 2-4
  ├─ v1.5: Bug fixes, polish, live trading starts
  └─ v2: Sprint 4 implementation (regime + homeostasis)

Weeks 5-6
  ├─ v1.5: Gathering zone outcome data
  └─ v2: Sprint 5 implementation (flywheel)

Weeks 7-8
  ├─ v1.5: Testing, minor refinements
  └─ v2: Sprint 6 implementation (social traces)

Weeks 9-10
  ├─ v1.5: Stable, production-ready
  └─ v2: Sprint 7 implementation (temporal binding)

Weeks 11-14+
  ├─ v1.5: Maintenance, live trading data collection
  └─ v2: Validation, hardening, preparing merge
```

---

## Rollback Plan

**If v2-architecture becomes a dead-end:**

- Abandon v2-architecture branch
- main (v1.5) continues indefinitely
- Learnings from v2 are documented for future work

**If v1.5 hits a critical bug that breaks v2:**

- Fix on main
- Cherry-pick to v2-architecture
- Continue both

**If your buddy wants a v2 feature early:**

- Back-port just that feature to main (risky, but possible)
- Or wait for v2.0 merge

---

## How to Think About This

**v1.5 is the production system.** It works. Your buddy uses it to trade. It's stable because it's frozen architecturally.

**v2.5 is the research system.** It's experimental. You're proving that regime detection, learning loops, and social signals actually improve trading. If they do, v2 becomes the new main in 3-6 months. If they don't, you learned something valuable.

**The split lets you do both in parallel.** Your buddy doesn't have to wait for v2. You don't have to worry about breaking v1.5.

After 3-6 months, you'll have two options:

1. **v2 is awesome** → Merge to main, your buddy uses v2, you evolve further
2. **v2 is meh** → Keep main as v1.5, iterate on v2 or try different approach
3. **v2 is broken** → Keep main as v1.5, archive v2, move on

All outcomes are fine. The point is: you get to explore without risking the stable tool.

---

## Next Actions

1. **v1.5 (your buddy):**
   - [ ] Review BRANCHING.md
   - [ ] Assess DuckDB reload issue
   - [ ] Make plan for demo hardening
   - [ ] Set up weekly sync calendar

2. **v2 (you):**
   - [ ] Review blueprint-v2.md Upgrades 1-3
   - [ ] Design regime detector (ADX/ATR logic)
   - [ ] Create regime test fixtures
   - [ ] Sketch sprint 4 plan

3. **Together:**
   - [ ] Agree on "critical bug" threshold for cherry-picking
   - [ ] Document any shared libraries/utilities
   - [ ] Plan 2-week sync cadence
