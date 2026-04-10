"""
Comparison: Our Tuned Optimizer vs Solomon's I1 Insertion Heuristic

Solomon's I1 Heuristic (1987) is a classical construction heuristic for VRPTW.
It uses two criteria:
- c1(i,u,j): Cost of inserting customer u between i and j
- c2(u): Urgency measure - prioritizes customers that are "far" from depot
         but have low insertion cost

Reference: Solomon, M.M. (1987). "Algorithms for the Vehicle Routing and 
Scheduling Problems with Time Window Constraints"
"""

import math
import random
import time
from dataclasses import dataclass
from typing import List, Tuple, Optional
import os

# Import from tuned_optimizer
from tuned_optimizer import (
    Node, Route, parse, 
    RC201, RC202, RC203, RC204, RC205, RC206, RC207, RC208
)

# Solomon benchmark results
SOLOMON_BKS = {
    'RC201': (4, 1406.91),
    'RC202': (3, 1365.65),
    'RC203': (3, 1049.62),
    'RC204': (3, 798.41),
    'RC205': (4, 1297.19),
    'RC206': (3, 1146.32),
    'RC207': (3, 1061.14),
    'RC208': (3, 828.14),
}

TANN_RESULTS = {
    'RC201': (4, 1585.95),
    'RC202': (4, 1450.79),
    'RC203': (4, 1104.46),
    'RC204': (4, 866.37),
    'RC205': (4, 1392.54),
    'RC206': (3, 1178.24),
    'RC207': (4, 1159.66),
    'RC208': (4, 895.95),
}


class SolomonI1Heuristic:
    """
    Implementation of Solomon's I1 Insertion Heuristic (1987)
    
    The heuristic builds routes by:
    1. Selecting a seed customer to start a new route
    2. Iteratively inserting customers using c1 and c2 criteria
    3. Starting a new route when no more insertions are feasible
    
    Parameters:
    - alpha1, alpha2, alpha3: weights for c1 criterion components
    - mu: weight for trading off c1 vs distance in c2
    - lambda_param: weight for combining c1 and c2
    """
    
    def __init__(self, depot: Node, nodes: List[Node], capacity: int = 1000,
                 alpha1: float = 1.0, alpha2: float = 1.0, alpha3: float = 1.0,
                 mu: float = 1.0, lambda_param: float = 1.0):
        self.depot = depot
        self.nodes = nodes
        self.capacity = capacity
        self.alpha1 = alpha1
        self.alpha2 = alpha2
        self.alpha3 = alpha3
        self.mu = mu
        self.lambda_param = lambda_param
        
    def distance(self, n1: Node, n2: Node) -> float:
        return math.hypot(n1.x - n2.x, n1.y - n2.y)
    
    def c11(self, i: Node, u: Node, j: Node) -> float:
        """Distance-based insertion cost: d(i,u) + d(u,j) - mu * d(i,j)"""
        return self.distance(i, u) + self.distance(u, j) - self.mu * self.distance(i, j)
    
    def c12(self, route_seq: List[Node], pos: int, u: Node) -> float:
        """
        Time-based insertion cost: new_arrival_j - old_arrival_j
        This measures the push-forward in time at the next customer
        """
        if pos == 0:
            i = self.depot
        else:
            i = route_seq[pos - 1]
        
        if pos >= len(route_seq):
            j = self.depot
        else:
            j = route_seq[pos]
        
        # Calculate arrival times
        # Old arrival at j (without u)
        if pos == 0:
            old_arr_j = self.distance(self.depot, j) if pos < len(route_seq) else 0
        else:
            # Need to trace through route
            time = 0
            for idx in range(pos):
                if idx == 0:
                    d = self.distance(self.depot, route_seq[0])
                else:
                    d = self.distance(route_seq[idx-1], route_seq[idx])
                arr = time + d
                start = max(arr, route_seq[idx].e)
                time = start + route_seq[idx].st
            
            if pos < len(route_seq):
                old_arr_j = time + self.distance(route_seq[pos-1], j)
            else:
                old_arr_j = time
        
        # New arrival at j (with u inserted)
        if pos == 0:
            arr_u = self.distance(self.depot, u)
        else:
            # Time to reach u
            time = 0
            for idx in range(pos):
                if idx == 0:
                    d = self.distance(self.depot, route_seq[0])
                else:
                    d = self.distance(route_seq[idx-1], route_seq[idx])
                arr = time + d
                start = max(arr, route_seq[idx].e)
                time = start + route_seq[idx].st
            arr_u = time + self.distance(route_seq[pos-1], u)
        
        start_u = max(arr_u, u.e)
        depart_u = start_u + u.st
        
        if pos < len(route_seq):
            new_arr_j = depart_u + self.distance(u, j)
        else:
            new_arr_j = depart_u
        
        return new_arr_j - old_arr_j if pos < len(route_seq) else 0
    
    def c13(self, u: Node, route_end_time: float) -> float:
        """Urgency: how much slack remains (l_u - route_end_time)"""
        return u.l - route_end_time
    
    def c1(self, route: Route, pos: int, u: Node) -> float:
        """Combined insertion cost criterion"""
        seq = route.seq
        
        if pos == 0:
            i = self.depot
        else:
            i = seq[pos - 1]
        
        if pos >= len(seq):
            j = self.depot
        else:
            j = seq[pos]
        
        c11_val = self.c11(i, u, j)
        c12_val = self.c12(seq, pos, u)
        
        return self.alpha1 * c11_val + self.alpha2 * c12_val
    
    def c2(self, u: Node, best_c1: float) -> float:
        """Selection criterion: prioritize customers far from depot with low insertion cost"""
        d0u = self.distance(self.depot, u)
        return self.lambda_param * d0u - best_c1
    
    def check_feasibility(self, route: Route, pos: int, u: Node) -> bool:
        """Check if inserting u at position pos is feasible"""
        # Capacity check
        if route.load() + u.demand > self.capacity:
            return False
        
        # Time window check - simulate insertion
        test_seq = route.seq[:pos] + [u] + route.seq[pos:]
        
        time = 0
        for idx, node in enumerate(test_seq):
            if idx == 0:
                d = self.distance(self.depot, node)
            else:
                d = self.distance(test_seq[idx-1], node)
            
            arr = time + d
            if arr > node.l:  # Arrive after deadline
                return False
            
            start = max(arr, node.e)
            time = start + node.st
        
        # Check return to depot
        if test_seq:
            return_time = time + self.distance(test_seq[-1], self.depot)
            if return_time > self.depot.l:
                return False
        
        return True
    
    def find_seed(self, unrouted: List[Node], method: str = 'farthest') -> Node:
        """Select seed customer for new route"""
        if method == 'farthest':
            # Farthest from depot
            return max(unrouted, key=lambda n: self.distance(self.depot, n))
        elif method == 'earliest_deadline':
            # Earliest deadline
            return min(unrouted, key=lambda n: n.l)
        elif method == 'earliest_ready':
            # Earliest ready time
            return min(unrouted, key=lambda n: n.e)
        else:
            # Random
            return random.choice(unrouted)
    
    def construct_solution(self, seed_method: str = 'farthest') -> List[Route]:
        """Build a complete solution using I1 heuristic"""
        routes = []
        unrouted = list(self.nodes)
        
        while unrouted:
            # Start new route with seed customer
            seed = self.find_seed(unrouted, seed_method)
            
            route = Route(self.depot, self.capacity)
            route.seq = [seed]
            route._invalidate()
            unrouted.remove(seed)
            
            # Iteratively insert customers
            improved = True
            while improved and unrouted:
                improved = False
                best_customer = None
                best_pos = -1
                best_c2 = -float('inf')
                
                for u in unrouted:
                    # Find best position for u
                    best_c1_for_u = float('inf')
                    best_pos_for_u = -1
                    
                    for pos in range(len(route.seq) + 1):
                        if self.check_feasibility(route, pos, u):
                            c1_val = self.c1(route, pos, u)
                            if c1_val < best_c1_for_u:
                                best_c1_for_u = c1_val
                                best_pos_for_u = pos
                    
                    if best_pos_for_u >= 0:
                        c2_val = self.c2(u, best_c1_for_u)
                        if c2_val > best_c2:
                            best_c2 = c2_val
                            best_customer = u
                            best_pos = best_pos_for_u
                
                if best_customer:
                    route.seq.insert(best_pos, best_customer)
                    route._invalidate()
                    unrouted.remove(best_customer)
                    improved = True
            
            routes.append(route)
        
        return routes
    
    def solve_with_params(self, alpha1: float, alpha2: float, mu: float, 
                          lambda_param: float, seed_method: str) -> Tuple[int, float]:
        """Solve with specific parameters"""
        self.alpha1 = alpha1
        self.alpha2 = alpha2
        self.mu = mu
        self.lambda_param = lambda_param
        
        routes = self.construct_solution(seed_method)
        num_vehicles = len(routes)
        total_distance = sum(r.cost() for r in routes)
        
        return num_vehicles, total_distance, routes


class TunedOptimizer:
    """Our tuned optimizer (simplified version for comparison)"""
    
    def __init__(self, depot: Node, nodes: List[Node], capacity: int = 1000):
        self.depot = depot
        self.nodes = nodes
        self.capacity = capacity
    
    def regret_k_insertion(self, k: int = 3, seed: int = 0) -> List[Route]:
        """Regret-k insertion heuristic"""
        random.seed(seed)
        routes = []
        unassigned = list(self.nodes)
        random.shuffle(unassigned)
        
        while unassigned:
            # Start new route if needed
            if not routes or not self._can_insert_any(routes, unassigned):
                routes.append(Route(self.depot, self.capacity))
            
            # Find best insertion using regret-k
            best_node = None
            best_route = None
            best_pos = -1
            best_regret = -float('inf')
            
            for n in unassigned:
                insertions = []
                for r in routes:
                    if r.load() + n.demand > self.capacity:
                        continue
                    p, c = r.best_insert(n)
                    if p >= 0:
                        insertions.append((c, r, p))
                
                if not insertions:
                    continue
                
                insertions.sort(key=lambda x: x[0])
                
                if len(insertions) >= k:
                    regret = sum(insertions[i][0] for i in range(1, k)) - (k-1) * insertions[0][0]
                elif len(insertions) >= 2:
                    regret = insertions[1][0] - insertions[0][0]
                else:
                    regret = 1000  # Only one option, prioritize
                
                if regret > best_regret:
                    best_regret = regret
                    best_node = n
                    best_route = insertions[0][1]
                    best_pos = insertions[0][2]
            
            if best_node:
                best_route.seq.insert(best_pos, best_node)
                best_route._invalidate()
                unassigned.remove(best_node)
            else:
                # Can't insert any - start new route
                routes.append(Route(self.depot, self.capacity))
    
        # Remove empty routes
        routes = [r for r in routes if r.seq]
        return routes
    
    def _can_insert_any(self, routes: List[Route], unassigned: List[Node]) -> bool:
        for n in unassigned:
            for r in routes:
                if r.load() + n.demand > self.capacity:
                    continue
                p, _ = r.best_insert(n)
                if p >= 0:
                    return True
        return False
    
    def construct_and_improve(self, max_seeds: int = 50) -> Tuple[int, float, List[Route]]:
        """Construct solution and apply local search improvements"""
        best_vehicles = float('inf')
        best_distance = float('inf')
        best_routes = None
        
        for seed in range(max_seeds):
            routes = self.regret_k_insertion(k=3, seed=seed)
            
            # Apply 2-opt within routes
            for r in routes:
                self._two_opt(r)
            
            num_v = len(routes)
            td = sum(r.cost() for r in routes)
            
            if num_v < best_vehicles or (num_v == best_vehicles and td < best_distance):
                best_vehicles = num_v
                best_distance = td
                best_routes = [r.clone() for r in routes]
        
        return best_vehicles, best_distance, best_routes
    
    def _two_opt(self, route: Route):
        """Apply 2-opt improvement to a route"""
        improved = True
        while improved:
            improved = False
            for i in range(len(route.seq) - 1):
                for j in range(i + 2, len(route.seq)):
                    # Try reversing segment [i+1, j]
                    new_seq = route.seq[:i+1] + route.seq[i+1:j+1][::-1] + route.seq[j+1:]
                    
                    # Check feasibility
                    test_route = Route(self.depot, self.capacity)
                    test_route.seq = new_seq
                    test_route._invalidate()
                    
                    if test_route.feasible() and test_route.cost() < route.cost():
                        route.seq = new_seq
                        route._invalidate()
                        improved = True
                        break
                if improved:
                    break


def run_comparison():
    """Run comparison between Solomon I1 and our optimizer"""
    
    instances = [
        ('RC201', RC201), ('RC202', RC202), ('RC203', RC203), ('RC204', RC204),
        ('RC205', RC205), ('RC206', RC206), ('RC207', RC207), ('RC208', RC208)
    ]
    
    print("=" * 100)
    print("COMPARISON: Solomon I1 Heuristic vs Our Tuned Optimizer vs TANN vs BKS")
    print("=" * 100)
    print()
    
    # Results storage
    results = {
        'solomon_i1': {},
        'our_optimizer': {},
    }
    
    for name, filepath in instances:
        print(f"\n{'='*60}")
        print(f"Instance: {name}")
        print(f"{'='*60}")
        
        depot, nodes = parse(filepath)
        
        # Solomon I1 with parameter tuning
        print("\nSolomon I1 Heuristic (testing multiple parameter combinations)...")
        best_i1_v = float('inf')
        best_i1_d = float('inf')
        best_params = None
        
        # Test different parameter combinations
        seed_methods = ['farthest', 'earliest_deadline', 'earliest_ready']
        alpha1_vals = [0.5, 1.0, 2.0]
        alpha2_vals = [0.0, 0.5, 1.0]
        mu_vals = [0.5, 1.0]
        lambda_vals = [1.0, 2.0]
        
        for seed_method in seed_methods:
            for a1 in alpha1_vals:
                for a2 in alpha2_vals:
                    for mu in mu_vals:
                        for lam in lambda_vals:
                            solver = SolomonI1Heuristic(depot, nodes)
                            v, d, _ = solver.solve_with_params(a1, a2, mu, lam, seed_method)
                            
                            if v < best_i1_v or (v == best_i1_v and d < best_i1_d):
                                best_i1_v = v
                                best_i1_d = d
                                best_params = (a1, a2, mu, lam, seed_method)
        
        results['solomon_i1'][name] = (best_i1_v, best_i1_d)
        print(f"  Best I1: {best_i1_v} vehicles, {best_i1_d:.2f} distance")
        print(f"  Best params: alpha1={best_params[0]}, alpha2={best_params[1]}, "
              f"mu={best_params[2]}, lambda={best_params[3]}, seed={best_params[4]}")
        
        # Our optimizer
        print("\nOur Tuned Optimizer (Regret-k + 2-opt)...")
        optimizer = TunedOptimizer(depot, nodes)
        our_v, our_d, _ = optimizer.construct_and_improve(max_seeds=50)
        results['our_optimizer'][name] = (our_v, our_d)
        print(f"  Result: {our_v} vehicles, {our_d:.2f} distance")
        
        # Reference values
        tann_v, tann_d = TANN_RESULTS[name]
        bks_v, bks_d = SOLOMON_BKS[name]
        
        print(f"\n  Reference:")
        print(f"    TANN:   {tann_v} vehicles, {tann_d:.2f} distance")
        print(f"    BKS:    {bks_v} vehicles, {bks_d:.2f} distance")
    
    # Summary table
    print("\n" + "=" * 100)
    print("SUMMARY COMPARISON")
    print("=" * 100)
    print(f"\n{'Instance':<10} | {'Solomon I1':^20} | {'Our Optimizer':^20} | {'TANN':^20} | {'BKS':^20}")
    print(f"{'':<10} | {'V':>6} {'Dist':>12} | {'V':>6} {'Dist':>12} | {'V':>6} {'Dist':>12} | {'V':>6} {'Dist':>12}")
    print("-" * 100)
    
    i1_wins = 0
    our_wins = 0
    ties = 0
    
    for name in ['RC201', 'RC202', 'RC203', 'RC204', 'RC205', 'RC206', 'RC207', 'RC208']:
        i1_v, i1_d = results['solomon_i1'][name]
        our_v, our_d = results['our_optimizer'][name]
        tann_v, tann_d = TANN_RESULTS[name]
        bks_v, bks_d = SOLOMON_BKS[name]
        
        # Determine winner
        if our_v < i1_v or (our_v == i1_v and our_d < i1_d):
            winner = "OURS"
            our_wins += 1
        elif i1_v < our_v or (i1_v == our_v and i1_d < our_d):
            winner = "I1"
            i1_wins += 1
        else:
            winner = "TIE"
            ties += 1
        
        print(f"{name:<10} | {i1_v:>6} {i1_d:>12.2f} | {our_v:>6} {our_d:>12.2f} | "
              f"{tann_v:>6} {tann_d:>12.2f} | {bks_v:>6} {bks_d:>12.2f} | {winner}")
    
    print("-" * 100)
    print(f"\nOur Optimizer vs Solomon I1: {our_wins} wins, {i1_wins} losses, {ties} ties")
    
    # Vehicle count comparison
    print("\n" + "=" * 60)
    print("VEHICLE COUNT COMPARISON (lower is better)")
    print("=" * 60)
    
    total_i1_v = sum(results['solomon_i1'][n][0] for n in results['solomon_i1'])
    total_our_v = sum(results['our_optimizer'][n][0] for n in results['our_optimizer'])
    total_tann_v = sum(TANN_RESULTS[n][0] for n in TANN_RESULTS)
    total_bks_v = sum(SOLOMON_BKS[n][0] for n in SOLOMON_BKS)
    
    print(f"  Solomon I1:     {total_i1_v} total vehicles")
    print(f"  Our Optimizer:  {total_our_v} total vehicles")
    print(f"  TANN:           {total_tann_v} total vehicles")
    print(f"  BKS:            {total_bks_v} total vehicles")
    
    return results


if __name__ == "__main__":
    results = run_comparison()
