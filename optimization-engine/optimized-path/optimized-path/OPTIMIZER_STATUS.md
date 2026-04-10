# VRPTW Optimizer - Current Status

**Last Updated:** February 2, 2026

## Current Performance vs TANN

| Instance | Our Result | TANN | Status |
|----------|------------|------|--------|
| RC201 | 6 vehicles | 4 vehicles | ❌ Loss |
| RC202 | 4 vehicles | 4 vehicles | ✅ **Win** (better distance) |
| RC203 | 3 vehicles | 4 vehicles | ✅ **Win** |
| RC204 | 3 vehicles | 4 vehicles | ✅ **Win** |
| RC205 | 6 vehicles | 4 vehicles | ❌ Loss |
| RC206 | 4 vehicles | 3 vehicles | ❌ Loss |
| RC207 | 3 vehicles | 4 vehicles | ✅ **Win** |
| RC208 | 3 vehicles | 4 vehicles | ✅ **Win** |

**Score: 5 Wins, 3 Losses vs TANN**

## Current Performance vs Solomon I1

**Score: 8 Wins, 0 Losses** (same vehicles, ~18% better distance)

## Files

| File | Lines | Purpose |
|------|-------|---------|
| `tuned_optimizer.py` | 3,258 | Main optimizer with ALNS, local search, vehicle minimization |
| `solomon_i1_comparison.py` | 535 | Solomon I1 implementation + comparison script |
| `advanced_vrptw_optimizer.py` | 1,369 | Earlier version (backup) |
| `final_optimizer.py` | 1,473 | Earlier version (backup) |
| `BENCHMARK_RESULTS.md` | - | Detailed benchmark comparison |

## Key Algorithms in tuned_optimizer.py

### Construction Heuristics
- Solomon I1 insertion
- PFIH (Push Forward Insertion Heuristic)
- Regret-k insertion (k=2,3)
- Cluster-first route-second
- Time-compatible construction

### Local Search
- 2-opt (intra-route)
- Or-opt (intra-route)
- Relocate (inter-route)
- Exchange (inter-route)
- 2-opt* (inter-route)
- Cross-exchange (inter-route)

### Metaheuristics
- ALNS (Adaptive Large Neighborhood Search)
  - Destroy: Random, Worst, Shaw, Route removal
  - Repair: Greedy, Regret-2, Regret-3

### Vehicle Minimization
- Route pool minimize
- Cyclic ejection chains
- Triple route merge
- Squeeze elimination
- Ruin and recreate

## Next Steps for Improvement

To beat TANN on remaining instances (RC201, RC205, RC206):

1. **RC206** (closest - need 3 vehicles, currently 4)
   - Best attempt: 98/100 customers in 3 routes
   - Need: Better ejection chains or constraint propagation

2. **RC201/RC205** (hardest - need 4 vehicles, currently 6)
   - Very tight time windows (avg ~77 width)
   - May need specialized construction for tight TW

## Usage

```python
from tuned_optimizer import TunedOptimizer, parse, RC201

depot, nodes = parse(RC201)
opt = TunedOptimizer(tlimit=60.0)
opt.init(depot, nodes, 1000)
sol = opt.run()

print(f"Vehicles: {sol.nv()}, Distance: {sol.td():.2f}")
```

## Run Comparison

```bash
cd /home/sachin/optimization-engine/optimized-path
python3 solomon_i1_comparison.py
```
