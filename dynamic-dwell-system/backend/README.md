# Dynamic Dwell System — Phase 1 Engine

This package contains a deterministic per-coach bottleneck estimator and a
safety-bounded dynamic dwell calculator.

## Run tests

From this directory:

```bash
python -m pip install "pydantic>=2,<3" pytest
python -m pytest backend/tests -q
```

## Initial calculation assumptions

These are explicit prototype assumptions because no measured passenger-flow
rates were supplied:

- Boarding: 2 seconds per passenger.
- Deboarding: 1 second per passenger.
- General/unreserved coaches (`GEN*`, `UR*`, `UNRESERVED*`, `GENERAL*`):
  multiply base passenger handling time by the station's crowd multiplier.
- Add 8 seconds per senior citizen, 15 seconds per Divyangjan passenger, and
  5 seconds per heavy-luggage family.
- Round each coach's effective service time up to a whole second.
- Low crowd: at most 10 boarding + deboarding passengers at the bottleneck
  coach. Moderate: 11–25. High: more than 25.

The engine uses the maximum individual-coach service estimate, never a
train-wide passenger sum. For a late train, low bottleneck-coach demand permits
reduction toward the station safety floor. Otherwise, static dwell is retained
unless the bottleneck requires more time. Extensions above the automatic cap
are capped in the operational recommendation and flagged for controller
approval; an approval flag must be honored by the wider operating workflow.

## Important operational limitation

This is an algorithmic prototype, not a certified railway safety system. The
coefficients and thresholds must be calibrated using representative field
data, reviewed by railway operations and safety specialists, and validated
against applicable rules before any live operational use. The Section
Controller approval workflow and actual departure interlocks are outside this
Phase 1 calculation engine.

