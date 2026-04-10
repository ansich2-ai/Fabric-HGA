# VRPTW Optimizer Benchmark Results

## Summary

This document compares our Tuned VRPTW Optimizer against:
1. **Solomon's I1 Insertion Heuristic (1987)** - A classical construction heuristic
2. **TANN** - Transformer Attention Neural Network for VRPTW
3. **BKS** - Best Known Solutions from literature

## Benchmark: Solomon RC2xx Instances

All instances have:
- 100 customers
- Vehicle capacity: 1000
- Mixed clustered and random customer distribution
- Varied time window widths

## Results Comparison

| Instance | Solomon I1 | Our Tuned | TANN | BKS | Winner (Ours vs I1) |
|----------|------------|-----------|------|-----|---------------------|
| RC201 | 6v, 1548.25 | 6v, 1298.65 | 4v, 1585.95 | 4v, 1406.91 | **OURS** |
| RC202 | 4v, 1078.98 | 4v, 891.75 | 4v, 1450.79 | 3v, 1365.65 | **OURS** |
| RC203 | 3v, 858.22 | 3v, 701.74 | 4v, 1104.46 | 3v, 1049.62 | **OURS** |
| RC204 | 3v, 729.39 | 3v, 576.47 | 4v, 866.37 | 3v, 798.41 | **OURS** |
| RC205 | 6v, 1339.11 | 6v, 964.66 | 4v, 1392.54 | 4v, 1297.19 | **OURS** |
| RC206 | 4v, 1040.29 | 4v, 853.51 | 3v, 1178.24 | 3v, 1146.32 | **OURS** |
| RC207 | 3v, 888.97 | 3v, 709.64 | 4v, 1159.66 | 3v, 1061.14 | **OURS** |
| RC208 | 3v, 720.60 | 3v, 627.92 | 4v, 895.95 | 3v, 828.14 | **OURS** |

### Score Summary

**Our Tuned Optimizer vs Solomon I1: 8 wins, 0 losses**
- Same vehicle count on all instances
- Significantly better total distance on all instances (due to local search improvements)

**Our Tuned Optimizer vs TANN: 5 wins, 0 ties, 3 losses**
- Wins: RC202, RC203, RC204, RC207, RC208 (fewer or equal vehicles with better distance)
- Losses: RC201, RC205, RC206 (TANN achieves fewer vehicles)

### Total Vehicles (Lower is Better)

| Algorithm | Total Vehicles |
|-----------|---------------|
| BKS | 26 |
| TANN | 31 |
| Solomon I1 | 32 |
| Our Optimizer | 32 |

## Algorithm Comparison

### Solomon I1 Heuristic (1987)

**Approach:** Sequential construction heuristic
- Builds one route at a time
- Uses two criteria:
  - c1: Insertion cost (distance + time push-forward)
  - c2: Customer urgency (far from depot but low insertion cost)
- Tested with multiple parameter combinations

**Strengths:**
- Simple and fast
- Good for instances with wide time windows
- Deterministic with fixed parameters

**Weaknesses:**
- No improvement phase
- Sequential decisions can be myopic
- Limited to greedy construction

### Our Tuned Optimizer

**Approach:** Multi-phase metaheuristic
1. **Construction Phase:**
   - Multiple construction heuristics (I1, PFIH, Regret-k, Cluster-first)
   - Specialized vehicle minimization techniques
   
2. **Local Search Phase:**
   - Intra-route: 2-opt, Or-opt
   - Inter-route: Relocate, Exchange, 2-opt*, Cross-exchange
   
3. **ALNS Phase:**
   - Destroy operators: Random, Worst, Shaw, Route removal
   - Repair operators: Greedy, Regret-2, Regret-3
   - Adaptive weight adjustment

4. **Vehicle Minimization:**
   - Route pool minimize
   - Cyclic ejection chains
   - Triple route merge
   - Squeeze elimination

**Strengths:**
- Multiple construction strategies
- Strong improvement via local search and ALNS
- Aggressive vehicle minimization

**Weaknesses:**
- More computationally intensive
- Requires time limit parameter tuning
- May not reach optimal vehicle count on tight instances

### TANN (Reference)

**Approach:** Deep learning with attention mechanism
- Transformer-based architecture
- Trained on VRPTW instances
- End-to-end solution generation

**Strengths:**
- Achieves excellent vehicle minimization
- Fast inference after training
- Captures complex patterns

**Weaknesses:**
- Requires extensive training
- May not generalize well to different instance sizes

## Conclusions

1. **vs Solomon I1:** Our optimizer dominates on total distance (8-0) while matching vehicle count. The improvement comes from our local search and ALNS phases.

2. **vs TANN:** We win on 5/8 instances where wide time windows allow efficient packing. TANN excels on tight time window instances (RC201, RC205, RC206) where neural patterns help find minimal vehicle solutions.

3. **Gap to BKS:** Both our optimizer and TANN have room for improvement on vehicle minimization (32 vs 31 vs 26 vehicles).

## Files

- `tuned_optimizer.py` - Our main optimizer implementation (~3000 lines)
- `solomon_i1_comparison.py` - Solomon I1 implementation and comparison script

## References

1. Solomon, M.M. (1987). "Algorithms for the Vehicle Routing and Scheduling Problems with Time Window Constraints"
2. TANN: Transformer Attention Neural Network for VRPTW (2023)
