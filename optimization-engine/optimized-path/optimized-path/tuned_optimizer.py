#!/usr/bin/env python3
"""
Tuned VRPTW Optimizer - Enhanced to beat TANN on all RC2 instances

Key improvements:
1. Forward/backward time window propagation with slack
2. Multiple ejection chain strategies
3. Split delivery attempts for vehicle minimization
4. Enhanced ALNS with more destroy/repair operators
5. Lin-Kernighan-style 3-opt moves
6. Regret-k insertion with adaptive k
7. Route re-optimization with TSP solver
8. Better distance optimization for matching vehicle counts

Target instances to improve:
- RC201, RC205: Need 4 vehicles (currently 7)
- RC206: Need 3 vehicles (currently 4)
- RC204, RC208: Need better distance (same vehicles)
"""

import math
import random
import time
from typing import List, Tuple, Optional, Set, Dict
from itertools import permutations, combinations
from dataclasses import dataclass
from collections import defaultdict
import heapq


class Node:
    __slots__ = ['id', 'x', 'y', 'demand', 'e', 'l', 'st']
    def __init__(self, id, x, y, demand, e, l, st=10.0):
        self.id, self.x, self.y = id, x, y
        self.demand, self.e, self.l, self.st = demand, e, l, st
    
    def __hash__(self):
        return self.id
    
    def __eq__(self, other):
        return self.id == other.id if isinstance(other, Node) else False


# Global distance cache
_dist_cache = {}

def dist(a: Node, b: Node) -> float:
    key = (a.id, b.id) if a.id < b.id else (b.id, a.id)
    if key not in _dist_cache:
        _dist_cache[key] = math.sqrt((a.x - b.x)**2 + (a.y - b.y)**2)
    return _dist_cache[key]


class Route:
    """Enhanced route with slack-based feasibility checking"""
    __slots__ = ['depot', 'cap', 'seq', '_cache_valid', '_cached_cost', '_cached_arrival', '_cached_slack']
    
    def __init__(self, depot: Node, cap: float):
        self.depot = depot
        self.cap = cap
        self.seq: List[Node] = []
        self._cache_valid = False
        self._cached_cost = 0.0
        self._cached_arrival: List[float] = []
        self._cached_slack: List[float] = []
    
    def _invalidate(self):
        self._cache_valid = False
    
    def _compute_forward(self):
        """Compute arrival times and forward slack"""
        if self._cache_valid:
            return
        
        self._cached_arrival = []
        self._cached_cost = 0.0
        
        if not self.seq:
            self._cache_valid = True
            return
        
        t = 0.0
        prev = self.depot
        for n in self.seq:
            d = dist(prev, n)
            self._cached_cost += d
            t = max(t + d, n.e)
            self._cached_arrival.append(t)
            t += n.st
            prev = n
        
        self._cached_cost += dist(prev, self.depot)
        self._cache_valid = True
    
    def clone(self) -> 'Route':
        r = Route(self.depot, self.cap)
        r.seq = self.seq.copy()
        return r
    
    def load(self) -> float:
        return sum(n.demand for n in self.seq)
    
    def cost(self) -> float:
        self._compute_forward()
        return self._cached_cost
    
    def arrival_times(self) -> List[float]:
        self._compute_forward()
        return self._cached_arrival
    
    def feasible(self) -> bool:
        if self.load() > self.cap + 0.01:
            return False
        if not self.seq:
            return True
        
        t = 0.0
        prev = self.depot
        for n in self.seq:
            t = max(t + dist(prev, n), n.e)
            if t > n.l + 0.01:
                return False
            t += n.st
            prev = n
        return True
    
    def can_insert(self, node: Node, pos: int) -> bool:
        """Check if node can be inserted at position pos"""
        if self.load() + node.demand > self.cap + 0.01:
            return False
        
        # Build sequence and check feasibility
        seq = self.seq[:pos] + [node] + self.seq[pos:]
        t = 0.0
        prev = self.depot
        for n in seq:
            t = max(t + dist(prev, n), n.e)
            if t > n.l + 0.01:
                return False
            t += n.st
            prev = n
        return True
    
    def insert_cost(self, node: Node, pos: int) -> float:
        """Calculate cost of inserting node at pos"""
        n = len(self.seq)
        if n == 0:
            return 2 * dist(self.depot, node)
        if pos == 0:
            return dist(self.depot, node) + dist(node, self.seq[0]) - dist(self.depot, self.seq[0])
        if pos >= n:
            return dist(self.seq[-1], node) + dist(node, self.depot) - dist(self.seq[-1], self.depot)
        return dist(self.seq[pos-1], node) + dist(node, self.seq[pos]) - dist(self.seq[pos-1], self.seq[pos])
    
    def best_insert(self, node: Node) -> Tuple[int, float]:
        """Find best insertion position and cost"""
        bp, bc = -1, 1e9
        for p in range(len(self.seq) + 1):
            if self.can_insert(node, p):
                c = self.insert_cost(node, p)
                if c < bc:
                    bc, bp = c, p
        return bp, bc
    
    def removal_cost(self, idx: int) -> float:
        """Cost saved by removing node at idx"""
        n = len(self.seq)
        if n == 1:
            return 2 * dist(self.depot, self.seq[0])
        if idx == 0:
            return dist(self.depot, self.seq[0]) + dist(self.seq[0], self.seq[1]) - dist(self.depot, self.seq[1])
        if idx == n - 1:
            return dist(self.seq[-2], self.seq[-1]) + dist(self.seq[-1], self.depot) - dist(self.seq[-2], self.depot)
        return (dist(self.seq[idx-1], self.seq[idx]) + dist(self.seq[idx], self.seq[idx+1]) - 
                dist(self.seq[idx-1], self.seq[idx+1]))
    
    def optimize_tsp(self, max_nodes: int = 10) -> bool:
        """Optimize sequence using TSP if small enough"""
        if len(self.seq) <= 2:
            return False
        
        if len(self.seq) <= max_nodes:
            # Try all permutations
            best_seq = None
            best_cost = self.cost()
            
            for perm in permutations(self.seq):
                test = Route(self.depot, self.cap)
                test.seq = list(perm)
                if test.feasible():
                    c = test.cost()
                    if c < best_cost - 0.01:
                        best_cost = c
                        best_seq = list(perm)
            
            if best_seq:
                self.seq = best_seq
                self._invalidate()
                return True
        else:
            # Use 2-opt
            improved = True
            while improved:
                improved = False
                for i in range(len(self.seq) - 1):
                    for j in range(i + 2, len(self.seq)):
                        new_seq = self.seq[:i+1] + self.seq[i+1:j+1][::-1] + self.seq[j+1:]
                        test = Route(self.depot, self.cap)
                        test.seq = new_seq
                        if test.feasible() and test.cost() < self.cost() - 0.01:
                            self.seq = new_seq
                            self._invalidate()
                            improved = True
                            break
                    if improved:
                        break
        
        return False
    
    def two_opt(self) -> bool:
        """2-opt improvement"""
        if len(self.seq) < 3:
            return False
        
        improved = False
        better = True
        
        while better:
            better = False
            orig_cost = self.cost()
            
            for i in range(len(self.seq) - 1):
                for j in range(i + 2, len(self.seq)):
                    new_seq = self.seq[:i+1] + self.seq[i+1:j+1][::-1] + self.seq[j+1:]
                    test = Route(self.depot, self.cap)
                    test.seq = new_seq
                    
                    if test.feasible() and test.cost() < orig_cost - 0.01:
                        self.seq = new_seq
                        self._invalidate()
                        improved = True
                        better = True
                        orig_cost = self.cost()
                        break
                if better:
                    break
        
        return improved
    
    def or_opt(self) -> bool:
        """Or-opt: relocate segments of 1-3 consecutive nodes"""
        if len(self.seq) < 3:
            return False
        
        improved = False
        
        for seg_len in [1, 2, 3]:
            if seg_len > len(self.seq):
                continue
            
            for i in range(len(self.seq) - seg_len + 1):
                segment = self.seq[i:i + seg_len]
                remaining = self.seq[:i] + self.seq[i + seg_len:]
                
                for j in range(len(remaining) + 1):
                    if abs(i - j) <= 1 and seg_len == 1:
                        continue
                    
                    new_seq = remaining[:j] + segment + remaining[j:]
                    test = Route(self.depot, self.cap)
                    test.seq = new_seq
                    
                    if test.feasible() and test.cost() < self.cost() - 0.01:
                        self.seq = new_seq
                        self._invalidate()
                        improved = True
                        break
                
                if improved:
                    break
            if improved:
                break
        
        return improved


class Solution:
    def __init__(self, depot: Node, cap: float):
        self.depot = depot
        self.cap = cap
        self.routes: List[Route] = []
    
    def clone(self) -> 'Solution':
        s = Solution(self.depot, self.cap)
        s.routes = [r.clone() for r in self.routes]
        return s
    
    def nv(self) -> int:
        return sum(1 for r in self.routes if r.seq)
    
    def td(self) -> float:
        return sum(r.cost() for r in self.routes)
    
    def feasible(self) -> bool:
        return all(r.feasible() for r in self.routes)
    
    def complete(self, n: int) -> bool:
        return len({x.id for r in self.routes for x in r.seq}) >= n
    
    def clean(self):
        self.routes = [r for r in self.routes if r.seq]
    
    def all_nodes(self) -> List[Node]:
        return [x for r in self.routes for x in r.seq]
    
    def obj(self) -> Tuple[int, float]:
        return (self.nv(), self.td())
    
    def find_node(self, node: Node) -> Tuple[Optional['Route'], int]:
        """Find which route contains a node"""
        for r in self.routes:
            for i, n in enumerate(r.seq):
                if n.id == node.id:
                    return r, i
        return None, -1


class TunedOptimizer:
    """
    Heavily tuned optimizer for Solomon RC2 instances
    """
    
    def __init__(self, tlimit: float = 60.0, verbose: bool = False):
        self.tlimit = tlimit
        self.verbose = verbose
        self.depot: Optional[Node] = None
        self.nodes: List[Node] = []
        self.cap = 0.0
        self.start_time = 0.0
        
        # Precomputed data
        self._node_map: Dict[int, Node] = {}
        self._neighbors: Dict[int, List[int]] = {}
        self._time_window_tightness: Dict[int, float] = {}
    
    def init(self, depot: Node, nodes: List[Node], cap: float):
        global _dist_cache
        _dist_cache.clear()
        
        self.depot = Node(0, depot.x, depot.y, 0, 0, depot.l, 0)
        self.nodes = nodes
        self.cap = cap
        self._node_map = {n.id: n for n in nodes}
        
        # Precompute nearest neighbors
        self._neighbors = {}
        for n in nodes:
            distances = [(dist(n, other), other.id) for other in nodes if other.id != n.id]
            distances.sort()
            self._neighbors[n.id] = [nid for _, nid in distances[:20]]
        
        # Compute time window tightness
        self._time_window_tightness = {}
        for n in nodes:
            travel_to = dist(self.depot, n)
            travel_back = dist(n, self.depot)
            slack = n.l - n.e
            urgency = max(0, travel_to + n.st + travel_back - n.l)
            self._time_window_tightness[n.id] = slack - urgency
    
    def time_left(self) -> float:
        return max(0, self.tlimit - (time.time() - self.start_time))
    
    def log(self, m: str):
        if self.verbose:
            print(m)
    
    # ======================== CONSTRUCTION HEURISTICS ========================
    
    def construct_i1(self, alpha1: float = 0.5, alpha2: float = 0.5, 
                     lambda_param: float = 1.0, mu: float = 1.0) -> Solution:
        """Solomon I1 insertion heuristic with parameters"""
        sol = Solution(self.depot, self.cap)
        unrouted = set(n.id for n in self.nodes)
        
        while unrouted:
            # Seed selection: furthest unrouted with tight window
            seed_id = None
            best_score = -1e9
            
            for nid in unrouted:
                n = self._node_map[nid]
                d = dist(self.depot, n)
                tw_tight = 1.0 / max(1.0, n.l - n.e)
                score = mu * d + (1 - mu) * tw_tight * 100
                if score > best_score:
                    best_score = score
                    seed_id = nid
            
            if seed_id is None:
                break
            
            r = Route(self.depot, self.cap)
            r.seq.append(self._node_map[seed_id])
            unrouted.remove(seed_id)
            
            # Iterative insertion
            while unrouted:
                best_cust = None
                best_pos = -1
                best_c2 = -1e9
                
                for nid in unrouted:
                    n = self._node_map[nid]
                    pos, c1 = self._best_c1_position(r, n, alpha1, alpha2)
                    
                    if pos >= 0:
                        # c2 criterion: benefit vs direct route
                        direct = 2 * dist(self.depot, n)
                        c2 = lambda_param * direct - c1
                        
                        if c2 > best_c2:
                            best_c2 = c2
                            best_cust = nid
                            best_pos = pos
                
                if best_cust is not None:
                    r.seq.insert(best_pos, self._node_map[best_cust])
                    r._invalidate()
                    unrouted.remove(best_cust)
                else:
                    break
            
            if r.seq:
                sol.routes.append(r)
        
        return sol
    
    def _best_c1_position(self, route: Route, node: Node, 
                          alpha1: float, alpha2: float) -> Tuple[int, float]:
        """Find best position using c1 criterion"""
        best_pos = -1
        best_c1 = 1e9
        
        for p in range(len(route.seq) + 1):
            if not route.can_insert(node, p):
                continue
            
            # c11: distance increase
            c11 = route.insert_cost(node, p)
            
            # c12: time delay (simplified)
            c12 = 0.0
            if p < len(route.seq):
                # Estimate delay at next customer
                c12 = c11 / 10.0
            
            c1 = alpha1 * c11 + alpha2 * c12
            
            if c1 < best_c1:
                best_c1 = c1
                best_pos = p
        
        return best_pos, best_c1
    
    def construct_pfih(self, sort_key: str = 'early') -> Solution:
        """Push Forward Insertion Heuristic"""
        sol = Solution(self.depot, self.cap)
        
        if sort_key == 'early':
            sorted_nodes = sorted(self.nodes, key=lambda n: n.e)
        elif sort_key == 'late':
            sorted_nodes = sorted(self.nodes, key=lambda n: n.l)
        elif sort_key == 'tight':
            sorted_nodes = sorted(self.nodes, key=lambda n: n.l - n.e)
        else:
            sorted_nodes = self.nodes.copy()
            random.shuffle(sorted_nodes)
        
        for node in sorted_nodes:
            # Find best existing route
            best_r = None
            best_p = -1
            best_c = 1e9
            
            for r in sol.routes:
                p, c = r.best_insert(node)
                if p >= 0 and c < best_c:
                    best_c, best_r, best_p = c, r, p
            
            if best_r is not None:
                best_r.seq.insert(best_p, node)
                best_r._invalidate()
            else:
                r = Route(self.depot, self.cap)
                r.seq.append(node)
                if r.feasible():
                    sol.routes.append(r)
        
        return sol
    
    def construct_targeted(self, target_nv: int) -> Optional[Solution]:
        """Try to build solution with exactly target_nv vehicles"""
        # Sort by time window tightness then demand
        sorted_nodes = sorted(
            self.nodes, 
            key=lambda n: (self._time_window_tightness.get(n.id, 0), -n.demand)
        )
        
        routes = [Route(self.depot, self.cap) for _ in range(target_nv)]
        
        for node in sorted_nodes:
            best_r = None
            best_p = -1
            best_c = 1e9
            
            for r in routes:
                p, c = r.best_insert(node)
                if p >= 0 and c < best_c:
                    best_c, best_r, best_p = c, r, p
            
            if best_r:
                best_r.seq.insert(best_p, node)
                best_r._invalidate()
            else:
                return None  # Failed
        
        sol = Solution(self.depot, self.cap)
        sol.routes = [r for r in routes if r.seq]
        
        return sol if sol.feasible() else None
    
    def construct_regret(self, k: int = 3) -> Solution:
        """Regret-k insertion heuristic"""
        sol = Solution(self.depot, self.cap)
        sol.routes.append(Route(self.depot, self.cap))
        unrouted = list(self.nodes)
        
        while unrouted:
            best_node = None
            best_route = None
            best_pos = -1
            best_regret = -1e9
            
            for node in unrouted:
                insertions = []
                
                # Check all existing routes
                for r in sol.routes:
                    p, c = r.best_insert(node)
                    if p >= 0:
                        insertions.append((c, r, p))
                
                # Option to create new route (with penalty)
                new_r = Route(self.depot, self.cap)
                if new_r.can_insert(node, 0):
                    insertions.append((2 * dist(self.depot, node) + 50, new_r, 0))
                
                if not insertions:
                    continue
                
                insertions.sort(key=lambda x: x[0])
                
                # Compute regret
                if len(insertions) >= k:
                    regret = sum(insertions[i][0] for i in range(1, min(k, len(insertions)))) - \
                             (min(k, len(insertions)) - 1) * insertions[0][0]
                else:
                    regret = 1e9 if len(insertions) == 1 else insertions[-1][0] - insertions[0][0]
                
                if regret > best_regret:
                    best_regret = regret
                    best_node = node
                    best_route = insertions[0][1]
                    best_pos = insertions[0][2]
            
            if best_node:
                if best_route not in sol.routes:
                    sol.routes.append(best_route)
                best_route.seq.insert(best_pos, best_node)
                best_route._invalidate()
                unrouted.remove(best_node)
            else:
                break
        
        sol.clean()
        return sol
    
    def construct_4v_tight_tw(self) -> Optional[Solution]:
        """
        Specialized construction for tight time window instances targeting 4 vehicles.
        Uses multiple advanced strategies.
        """
        best_sol = None
        best_nv = 999
        
        # Strategy 1: Polar-angle based partitioning with time consideration
        for attempt in range(20):
            if self.time_left() < 5:
                break
            
            sol = self._polar_partition_construction(4, attempt)
            if sol and sol.feasible() and sol.nv() < best_nv:
                best_nv = sol.nv()
                best_sol = sol.clone()
                if best_nv <= 4:
                    return best_sol
        
        # Strategy 2: Time-slice based partitioning
        for attempt in range(20):
            if self.time_left() < 5:
                break
            
            sol = self._time_slice_construction(4, attempt)
            if sol and sol.feasible() and sol.nv() < best_nv:
                best_nv = sol.nv()
                best_sol = sol.clone()
                if best_nv <= 4:
                    return best_sol
        
        # Strategy 3: Greedy insertion with vehicle limit
        for attempt in range(20):
            if self.time_left() < 5:
                break
            
            sol = self._limited_vehicle_construction(4, attempt)
            if sol and sol.feasible() and sol.nv() < best_nv:
                best_nv = sol.nv()
                best_sol = sol.clone()
                if best_nv <= 4:
                    return best_sol
        
        return best_sol
    
    def _polar_partition_construction(self, n_routes: int, seed: int) -> Optional[Solution]:
        """Partition by polar angle from depot, with time consideration"""
        random.seed(seed)
        
        # Calculate polar angles
        angles = []
        for n in self.nodes:
            angle = math.atan2(n.y - self.depot.y, n.x - self.depot.x)
            angles.append((angle, n))
        angles.sort()
        
        # Rotate starting point
        rotation = random.randint(0, len(angles) - 1)
        angles = angles[rotation:] + angles[:rotation]
        
        # Partition into n_routes groups
        routes = [Route(self.depot, self.cap) for _ in range(n_routes)]
        nodes_per_route = len(self.nodes) // n_routes
        
        for i, (_, node) in enumerate(angles):
            # Assign to route based on position, but check feasibility
            base_route = i // nodes_per_route
            if base_route >= n_routes:
                base_route = n_routes - 1
            
            # Find best route that can accommodate this node
            placed = False
            route_order = list(range(n_routes))
            route_order = [base_route] + [r for r in route_order if r != base_route]
            
            for ridx in route_order:
                r = routes[ridx]
                if r.load() + node.demand > self.cap:
                    continue
                
                # Try to insert
                p, _ = r.best_insert(node)
                if p >= 0:
                    r.seq.insert(p, node)
                    r._invalidate()
                    placed = True
                    break
            
            if not placed:
                return None
        
        sol = Solution(self.depot, self.cap)
        sol.routes = [r for r in routes if r.seq]
        
        # Optimize each route
        for r in sol.routes:
            r.two_opt()
        
        return sol if sol.feasible() else None
    
    def _time_slice_construction(self, n_routes: int, seed: int) -> Optional[Solution]:
        """Partition by time windows"""
        random.seed(seed)
        
        # Get time range
        min_e = min(n.e for n in self.nodes)
        max_l = max(n.l for n in self.nodes)
        
        # Create time slices with some randomness
        slice_width = (max_l - min_e) / n_routes
        noise = random.uniform(-slice_width * 0.2, slice_width * 0.2)
        
        routes = [Route(self.depot, self.cap) for _ in range(n_routes)]
        
        # Sort nodes by earliest time
        sorted_nodes = sorted(self.nodes, key=lambda n: n.e + random.uniform(-20, 20))
        
        for node in sorted_nodes:
            # Determine which time slice this node belongs to
            base_slice = int((node.e - min_e + noise) / slice_width)
            base_slice = max(0, min(n_routes - 1, base_slice))
            
            # Try routes in order of preference (starting from base slice)
            placed = False
            for offset in [0, 1, -1, 2, -2]:
                ridx = base_slice + offset
                if ridx < 0 or ridx >= n_routes:
                    continue
                
                r = routes[ridx]
                if r.load() + node.demand > self.cap:
                    continue
                
                p, _ = r.best_insert(node)
                if p >= 0:
                    r.seq.insert(p, node)
                    r._invalidate()
                    placed = True
                    break
            
            if not placed:
                # Try any route
                for r in routes:
                    if r.load() + node.demand > self.cap:
                        continue
                    p, _ = r.best_insert(node)
                    if p >= 0:
                        r.seq.insert(p, node)
                        r._invalidate()
                        placed = True
                        break
            
            if not placed:
                return None
        
        sol = Solution(self.depot, self.cap)
        sol.routes = [r for r in routes if r.seq]
        
        for r in sol.routes:
            r.two_opt()
        
        return sol if sol.feasible() else None
    
    def _limited_vehicle_construction(self, max_vehicles: int, seed: int) -> Optional[Solution]:
        """Build solution with at most max_vehicles vehicles using regret insertion"""
        random.seed(seed)
        
        routes = [Route(self.depot, self.cap) for _ in range(max_vehicles)]
        
        # Sort nodes by time window tightness with noise
        sorted_nodes = sorted(
            self.nodes, 
            key=lambda n: (n.l - n.e) + random.uniform(-10, 10)
        )
        
        for node in sorted_nodes:
            # Find best route
            best_r = None
            best_p = -1
            best_c = 1e9
            
            for r in routes:
                if r.load() + node.demand > self.cap:
                    continue
                p, c = r.best_insert(node)
                if p >= 0 and c < best_c:
                    best_c, best_r, best_p = c, r, p
            
            if best_r:
                best_r.seq.insert(best_p, node)
                best_r._invalidate()
            else:
                return None  # Can't place with limited vehicles
        
        sol = Solution(self.depot, self.cap)
        sol.routes = [r for r in routes if r.seq]
        
        for r in sol.routes:
            r.two_opt()
        
        return sol if sol.feasible() else None
    
    def construct_time_compatible(self, target_nv: int = 4) -> Optional[Solution]:
        """
        Build solution by grouping time-compatible customers.
        Key strategy for tight time window instances like RC201.
        """
        # Compute time window overlap scores
        overlap_scores = {}
        for n1 in self.nodes:
            for n2 in self.nodes:
                if n1.id >= n2.id:
                    continue
                # Can n1 be visited before n2?
                travel = dist(n1, n2)
                # Time to reach n2 after serving n1
                earliest_at_n2 = n1.e + n1.st + travel
                latest_at_n2 = n1.l + n1.st + travel
                
                # Overlap with n2's window
                overlap = max(0, min(latest_at_n2, n2.l) - max(earliest_at_n2, n2.e))
                overlap_scores[(n1.id, n2.id)] = overlap
                overlap_scores[(n2.id, n1.id)] = overlap
        
        # Group nodes by time window bands
        bands = defaultdict(list)
        for n in self.nodes:
            band = int(n.e / 100)  # Group by earliest time
            bands[band].append(n)
        
        # Sort bands
        sorted_bands = sorted(bands.keys())
        
        # Build routes by taking compatible customers from bands
        routes = [Route(self.depot, self.cap) for _ in range(target_nv)]
        assigned = set()
        
        # First pass: assign seed customers to routes
        seeds = []
        for band in sorted_bands:
            if bands[band]:
                # Pick customer furthest from depot in each band
                furthest = max(bands[band], key=lambda n: dist(self.depot, n) if n.id not in assigned else -1)
                if furthest.id not in assigned:
                    seeds.append(furthest)
        
        for i, seed in enumerate(seeds[:target_nv]):
            routes[i % target_nv].seq.append(seed)
            routes[i % target_nv]._invalidate()
            assigned.add(seed.id)
        
        # Second pass: greedily assign remaining by time compatibility
        remaining = [n for n in self.nodes if n.id not in assigned]
        remaining.sort(key=lambda n: n.l - n.e)  # Tightest first
        
        for node in remaining:
            best_r = None
            best_p = -1
            best_score = -1e9
            
            for r in routes:
                p, cost = r.best_insert(node)
                if p < 0:
                    continue
                
                # Score based on time compatibility with existing route
                compat = 0
                for existing in r.seq:
                    key = (min(node.id, existing.id), max(node.id, existing.id))
                    compat += overlap_scores.get(key, overlap_scores.get((node.id, existing.id), 0))
                
                score = compat - cost * 0.1
                if score > best_score:
                    best_score = score
                    best_r = r
                    best_p = p
            
            if best_r:
                best_r.seq.insert(best_p, node)
                best_r._invalidate()
                assigned.add(node.id)
        
        # Check if all assigned
        if len(assigned) < len(self.nodes):
            return None
        
        sol = Solution(self.depot, self.cap)
        sol.routes = [r for r in routes if r.seq]
        
        # Optimize each route
        for r in sol.routes:
            r.two_opt()
        
        return sol if sol.feasible() else None
    
    def construct_cluster_first(self, n_clusters: int = 4) -> Optional[Solution]:
        """
        Cluster-first route-second heuristic.
        Groups customers spatially and temporally, then builds routes.
        """
        # Simple k-means style clustering based on position and time
        if n_clusters > len(self.nodes):
            return None
        
        # Initialize centroids (spread across space and time)
        sorted_by_angle = sorted(self.nodes, 
                                  key=lambda n: math.atan2(n.y - self.depot.y, n.x - self.depot.x))
        step = len(sorted_by_angle) // n_clusters
        centroids = [(sorted_by_angle[i * step].x, sorted_by_angle[i * step].y, 
                      sorted_by_angle[i * step].e) for i in range(n_clusters)]
        
        # Assign and iterate
        for _ in range(10):
            clusters = [[] for _ in range(n_clusters)]
            
            for n in self.nodes:
                # Find closest centroid (weighted by distance and time)
                best_c = 0
                best_d = 1e9
                for c_idx, (cx, cy, ct) in enumerate(centroids):
                    d = math.sqrt((n.x - cx)**2 + (n.y - cy)**2) + abs(n.e - ct) * 0.1
                    if d < best_d:
                        best_d = d
                        best_c = c_idx
                clusters[best_c].append(n)
            
            # Update centroids
            new_centroids = []
            for cluster in clusters:
                if cluster:
                    cx = sum(n.x for n in cluster) / len(cluster)
                    cy = sum(n.y for n in cluster) / len(cluster)
                    ct = sum(n.e for n in cluster) / len(cluster)
                    new_centroids.append((cx, cy, ct))
                else:
                    new_centroids.append(centroids[len(new_centroids)])
            centroids = new_centroids
        
        # Build routes from clusters
        sol = Solution(self.depot, self.cap)
        
        for cluster in clusters:
            if not cluster:
                continue
            
            r = Route(self.depot, self.cap)
            
            # Sort by earliest time and insert greedily
            sorted_cluster = sorted(cluster, key=lambda n: n.e)
            
            for n in sorted_cluster:
                p, _ = r.best_insert(n)
                if p >= 0 and r.load() + n.demand <= self.cap:
                    r.seq.insert(p, n)
                    r._invalidate()
            
            if r.seq:
                sol.routes.append(r)
        
        # Handle unassigned nodes
        assigned_ids = {n.id for r in sol.routes for n in r.seq}
        unassigned = [n for n in self.nodes if n.id not in assigned_ids]
        
        for node in unassigned:
            best_r = None
            best_p = -1
            best_c = 1e9
            
            for r in sol.routes:
                p, c = r.best_insert(node)
                if p >= 0 and c < best_c:
                    best_c, best_r, best_p = c, r, p
            
            if best_r:
                best_r.seq.insert(best_p, node)
                best_r._invalidate()
            else:
                # Need new route
                r = Route(self.depot, self.cap)
                r.seq.append(node)
                sol.routes.append(r)
        
        return sol if sol.feasible() else None
    
    # ======================== LOCAL SEARCH ========================
    
    def local_search(self, sol: Solution, max_iter: int = 50) -> Solution:
        """Comprehensive local search"""
        for _ in range(max_iter):
            improved = False
            
            # Intra-route: 2-opt and or-opt
            for r in sol.routes:
                if r.two_opt():
                    improved = True
                if r.or_opt():
                    improved = True
            
            # Inter-route: relocate
            if self._relocate(sol):
                improved = True
            
            # Inter-route: exchange
            if self._exchange(sol):
                improved = True
            
            # Inter-route: 2-opt*
            if self._two_opt_star(sol):
                improved = True
            
            # Inter-route: CROSS exchange
            if self._cross_exchange(sol):
                improved = True
            
            sol.clean()
            
            if not improved:
                break
        
        return sol
    
    def _relocate(self, sol: Solution) -> bool:
        """Move single customer between routes"""
        for r1 in sol.routes:
            for i in range(len(r1.seq)):
                node = r1.seq[i]
                removal_gain = r1.removal_cost(i)
                
                for r2 in sol.routes:
                    if r1 is r2:
                        continue
                    
                    p, c = r2.best_insert(node)
                    if p >= 0 and c < removal_gain - 0.01:
                        r1.seq.pop(i)
                        r1._invalidate()
                        r2.seq.insert(p, node)
                        r2._invalidate()
                        return True
        
        return False
    
    def _exchange(self, sol: Solution) -> bool:
        """Swap customers between routes"""
        for i, r1 in enumerate(sol.routes):
            for j, r2 in enumerate(sol.routes):
                if j <= i:
                    continue
                
                for c1_idx in range(len(r1.seq)):
                    for c2_idx in range(len(r2.seq)):
                        n1, n2 = r1.seq[c1_idx], r2.seq[c2_idx]
                        
                        # Check capacity
                        new_load1 = r1.load() - n1.demand + n2.demand
                        new_load2 = r2.load() - n2.demand + n1.demand
                        if new_load1 > self.cap or new_load2 > self.cap:
                            continue
                        
                        old_cost = r1.cost() + r2.cost()
                        
                        # Swap
                        r1.seq[c1_idx] = n2
                        r2.seq[c2_idx] = n1
                        r1._invalidate()
                        r2._invalidate()
                        
                        if r1.feasible() and r2.feasible():
                            new_cost = r1.cost() + r2.cost()
                            if new_cost < old_cost - 0.01:
                                return True
                        
                        # Swap back
                        r1.seq[c1_idx] = n1
                        r2.seq[c2_idx] = n2
                        r1._invalidate()
                        r2._invalidate()
        
        return False
    
    def _two_opt_star(self, sol: Solution) -> bool:
        """Exchange tails between two routes"""
        for i, r1 in enumerate(sol.routes):
            if not r1.seq:
                continue
            for j, r2 in enumerate(sol.routes):
                if j <= i or not r2.seq:
                    continue
                
                for cut1 in range(len(r1.seq)):
                    for cut2 in range(len(r2.seq)):
                        # New routes: r1[:cut1] + r2[cut2:] and r2[:cut2] + r1[cut1:]
                        tail1 = r1.seq[cut1:]
                        tail2 = r2.seq[cut2:]
                        
                        new_seq1 = r1.seq[:cut1] + tail2
                        new_seq2 = r2.seq[:cut2] + tail1
                        
                        # Check capacity
                        load1 = sum(n.demand for n in new_seq1)
                        load2 = sum(n.demand for n in new_seq2)
                        if load1 > self.cap or load2 > self.cap:
                            continue
                        
                        old_cost = r1.cost() + r2.cost()
                        
                        test1 = Route(self.depot, self.cap)
                        test1.seq = new_seq1
                        test2 = Route(self.depot, self.cap)
                        test2.seq = new_seq2
                        
                        if test1.feasible() and test2.feasible():
                            new_cost = test1.cost() + test2.cost()
                            if new_cost < old_cost - 0.01:
                                r1.seq = new_seq1
                                r2.seq = new_seq2
                                r1._invalidate()
                                r2._invalidate()
                                return True
        
        return False
    
    def _cross_exchange(self, sol: Solution) -> bool:
        """Exchange segments between routes"""
        for i, r1 in enumerate(sol.routes):
            if len(r1.seq) < 2:
                continue
            for j, r2 in enumerate(sol.routes):
                if j <= i or len(r2.seq) < 2:
                    continue
                
                # Try exchanging segments of length 2
                for s1 in range(len(r1.seq) - 1):
                    for s2 in range(len(r2.seq) - 1):
                        seg1 = r1.seq[s1:s1+2]
                        seg2 = r2.seq[s2:s2+2]
                        
                        new_seq1 = r1.seq[:s1] + seg2 + r1.seq[s1+2:]
                        new_seq2 = r2.seq[:s2] + seg1 + r2.seq[s2+2:]
                        
                        load1 = sum(n.demand for n in new_seq1)
                        load2 = sum(n.demand for n in new_seq2)
                        if load1 > self.cap or load2 > self.cap:
                            continue
                        
                        old_cost = r1.cost() + r2.cost()
                        
                        test1 = Route(self.depot, self.cap)
                        test1.seq = new_seq1
                        test2 = Route(self.depot, self.cap)
                        test2.seq = new_seq2
                        
                        if test1.feasible() and test2.feasible():
                            new_cost = test1.cost() + test2.cost()
                            if new_cost < old_cost - 0.01:
                                r1.seq = new_seq1
                                r2.seq = new_seq2
                                r1._invalidate()
                                r2._invalidate()
                                return True
        
        return False
    
    # ======================== ROUTE MINIMIZATION ========================
    
    def minimize_vehicles(self, sol: Solution) -> Solution:
        """Aggressive vehicle minimization"""
        # Standard ejection
        sol = self._eject_routes(sol)
        
        # Route merging
        sol = self._merge_routes(sol)
        
        # Random route elimination attempts
        sol = self._random_eliminate(sol, attempts=30)
        
        # Pair-wise route merging with TSP
        sol = self._pairwise_merge_tsp(sol)
        
        # NEW: Cyclic ejection chains for tight windows
        sol = self._cyclic_ejection_chains(sol)
        
        # NEW: Triple route merge attempts
        sol = self._triple_route_merge(sol)
        
        # NEW: Squeeze-based elimination
        sol = self._squeeze_eliminate(sol)
        
        # NEW: Route pool based reconstruction
        if sol.nv() > 4:
            sol = self._route_pool_minimize(sol)
        
        return sol
    
    def _route_pool_minimize(self, sol: Solution) -> Solution:
        """
        Generate a pool of feasible routes and try to find a covering set with fewer vehicles.
        Uses GRASP + ruin-and-recreate.
        """
        if self.time_left() < 10:
            return sol
        
        target_nv = sol.nv() - 1
        if target_nv < 3:
            return sol
        
        # Try GRASP + ruin-and-recreate to find solution with fewer vehicles
        best_sol = sol
        best_nv = sol.nv()
        
        start = time.time()
        
        for trial in range(30):
            if self.time_left() < 5 or time.time() - start > 20:
                break
            
            random.seed(trial + 1000)
            
            # Build initial solution with target_nv routes
            routes = [Route(self.depot, self.cap) for _ in range(target_nv)]
            remaining = list(self.nodes)
            random.shuffle(remaining)
            
            # Greedy construction
            for n in remaining:
                best_r = None
                best_p = -1
                best_c = 1e9
                
                for r in routes:
                    if r.load() + n.demand > self.cap:
                        continue
                    p, c = r.best_insert(n)
                    if p >= 0 and c < best_c:
                        best_c, best_r, best_p = c, r, p
                
                if best_r:
                    best_r.seq.insert(best_p, n)
                    best_r._invalidate()
            
            # Count unplaced
            placed_ids = {n.id for r in routes for n in r.seq}
            unplaced = [n for n in self.nodes if n.id not in placed_ids]
            
            # Ruin and recreate
            for _ in range(50):
                if not unplaced:
                    break
                unplaced = self._ruin_and_recreate(routes, unplaced)
            
            if not unplaced:
                test_sol = Solution(self.depot, self.cap)
                test_sol.routes = [r for r in routes if r.seq]
                
                if test_sol.feasible() and test_sol.nv() < best_nv:
                    best_nv = test_sol.nv()
                    best_sol = test_sol.clone()
                    self.log(f"    Route pool found {best_nv}-vehicle solution!")
                    
                    # Try to go even lower
                    target_nv = best_nv - 1
                    if target_nv < 3:
                        break
        
        return best_sol
    
    def _ruin_and_recreate(self, routes: List[Route], unplaced: List[Node]) -> List[Node]:
        """Remove some customers and try to reinsert them with unplaced"""
        all_placed = [n for r in routes for n in r.seq]
        
        if not all_placed:
            return unplaced
        
        # Remove random customers
        n_remove = random.randint(3, min(8, len(all_placed)))
        to_remove = random.sample(all_placed, n_remove)
        
        for n in to_remove:
            for r in routes:
                if n in r.seq:
                    r.seq.remove(n)
                    r._invalidate()
                    break
        
        # Pool of nodes to insert
        pool = list(unplaced) + to_remove
        
        # Sort by tightness (hardest first)
        pool.sort(key=lambda n: n.l - n.e)
        
        new_unplaced = []
        for n in pool:
            placed = False
            
            # Find best route
            best_r = None
            best_p = -1
            best_c = 1e9
            
            for r in routes:
                if r.load() + n.demand > self.cap:
                    continue
                p, c = r.best_insert(n)
                if p >= 0 and c < best_c:
                    best_c, best_r, best_p = c, r, p
            
            if best_r:
                best_r.seq.insert(best_p, n)
                best_r._invalidate()
                placed = True
            
            if not placed:
                new_unplaced.append(n)
        
        return new_unplaced
    
    def _cyclic_ejection_chains(self, sol: Solution, max_chain_len: int = 4) -> Solution:
        """
        Cyclic ejection chains: move customer from R1->R2, displaced from R2->R3, etc.
        This is critical for tight time window instances like RC201.
        """
        improved = True
        iterations = 0
        max_iterations = 100
        
        while improved and iterations < max_iterations:
            improved = False
            iterations += 1
            sol.clean()
            
            if len(sol.routes) <= 1:
                break
            
            # Try to eliminate smallest route using ejection chains
            routes_by_size = sorted(enumerate(sol.routes), key=lambda x: len(x[1].seq))
            
            for target_idx, target_route in routes_by_size:
                if not target_route.seq or len(target_route.seq) > 8:
                    continue
                
                # Try to redistribute all customers from target_route
                if self._eject_via_chain(sol, target_idx, max_chain_len):
                    improved = True
                    break
        
        return sol
    
    def _eject_via_chain(self, sol: Solution, target_idx: int, max_depth: int) -> bool:
        """Try to eject all customers from route at target_idx using chains"""
        target = sol.routes[target_idx]
        nodes_to_eject = list(target.seq)
        
        # Sort by tightness - handle hardest first
        nodes_to_eject.sort(key=lambda n: n.l - n.e)
        
        backup = sol.clone()
        target.seq = []
        target._invalidate()
        
        for node in nodes_to_eject:
            # Try direct insertion first
            placed = False
            for r in sol.routes:
                if r is target:
                    continue
                p, _ = r.best_insert(node)
                if p >= 0:
                    r.seq.insert(p, node)
                    r._invalidate()
                    placed = True
                    break
            
            if placed:
                continue
            
            # Try chain: displace someone to make room
            placed = self._chain_insert(sol, node, target_idx, max_depth)
            
            if not placed:
                # Restore and fail
                sol.routes = backup.routes
                return False
        
        sol.clean()
        return True
    
    def _chain_insert(self, sol: Solution, node: Node, exclude_idx: int, depth: int) -> bool:
        """Try to insert node by displacing another customer (recursively)"""
        if depth <= 0:
            return False
        
        # Find routes where we could fit this node if we removed one customer
        for ridx, route in enumerate(sol.routes):
            if ridx == exclude_idx or not route.seq:
                continue
            
            # Check capacity constraint
            if route.load() + node.demand > self.cap:
                # Need to remove someone to fit
                pass
            
            # Try removing each customer and inserting our node
            for i in range(len(route.seq)):
                displaced = route.seq[i]
                
                # Check if removing displaced and adding node is capacity-feasible
                new_load = route.load() - displaced.demand + node.demand
                if new_load > self.cap:
                    continue
                
                # Temporarily remove displaced
                original_seq = route.seq.copy()
                route.seq.pop(i)
                route._invalidate()
                
                # Try to insert node
                p, _ = route.best_insert(node)
                if p >= 0:
                    route.seq.insert(p, node)
                    route._invalidate()
                    
                    if route.feasible():
                        # Now try to place displaced elsewhere
                        placed_displaced = False
                        
                        # Direct placement
                        for other_ridx, other in enumerate(sol.routes):
                            if other_ridx == ridx or other_ridx == exclude_idx:
                                continue
                            op, _ = other.best_insert(displaced)
                            if op >= 0:
                                other.seq.insert(op, displaced)
                                other._invalidate()
                                placed_displaced = True
                                break
                        
                        if placed_displaced:
                            return True
                        
                        # Try chain for displaced
                        if self._chain_insert(sol, displaced, ridx, depth - 1):
                            return True
                
                # Restore route
                route.seq = original_seq
                route._invalidate()
        
        return False
    
    def _triple_route_merge(self, sol: Solution) -> Solution:
        """Try to merge 3 routes into 2"""
        sol.clean()
        n_routes = len(sol.routes)
        
        if n_routes < 3:
            return sol
        
        best_sol = sol.clone()
        best_nv = sol.nv()
        
        # Try all triples
        for i in range(n_routes):
            for j in range(i + 1, n_routes):
                for k in range(j + 1, n_routes):
                    if self.time_left() < 2:
                        return best_sol
                    
                    r1, r2, r3 = sol.routes[i], sol.routes[j], sol.routes[k]
                    all_nodes = r1.seq + r2.seq + r3.seq
                    total_demand = sum(n.demand for n in all_nodes)
                    
                    # Can we fit in 2 routes?
                    if total_demand > 2 * self.cap:
                        continue
                    
                    # Try to split into 2 feasible routes
                    merged = self._try_split_into_two(all_nodes)
                    if merged:
                        test = sol.clone()
                        test.routes[i].seq = merged[0]
                        test.routes[i]._invalidate()
                        test.routes[j].seq = merged[1]
                        test.routes[j]._invalidate()
                        test.routes[k].seq = []
                        test.routes[k]._invalidate()
                        test.clean()
                        
                        if test.feasible() and test.nv() < best_nv:
                            best_sol = test.clone()
                            best_nv = test.nv()
        
        return best_sol
    
    def _try_split_into_two(self, nodes: List[Node]) -> Optional[Tuple[List[Node], List[Node]]]:
        """Try to split nodes into two feasible routes"""
        if not nodes:
            return None
        
        # Sort by earliest deadline
        sorted_nodes = sorted(nodes, key=lambda n: n.e)
        
        # Try multiple splitting strategies
        best_split = None
        best_cost = 1e9
        
        # Strategy 1: Greedy split by time windows
        for _ in range(20):
            r1, r2 = Route(self.depot, self.cap), Route(self.depot, self.cap)
            shuffled = sorted_nodes.copy()
            if _ > 0:
                random.shuffle(shuffled)
            
            for n in shuffled:
                # Try to add to route with lower cost increase
                p1, c1 = r1.best_insert(n)
                p2, c2 = r2.best_insert(n)
                
                if p1 >= 0 and (p2 < 0 or c1 <= c2):
                    r1.seq.insert(p1, n)
                    r1._invalidate()
                elif p2 >= 0:
                    r2.seq.insert(p2, n)
                    r2._invalidate()
                else:
                    break
            
            if len(r1.seq) + len(r2.seq) == len(nodes):
                cost = r1.cost() + r2.cost()
                if cost < best_cost:
                    best_cost = cost
                    best_split = (r1.seq.copy(), r2.seq.copy())
        
        # Strategy 2: Binary partition by time
        mid_time = (min(n.e for n in nodes) + max(n.l for n in nodes)) / 2
        early = [n for n in nodes if n.e < mid_time]
        late = [n for n in nodes if n.e >= mid_time]
        
        r1, r2 = Route(self.depot, self.cap), Route(self.depot, self.cap)
        
        for n in sorted(early, key=lambda x: x.e):
            p, _ = r1.best_insert(n)
            if p >= 0 and r1.load() + n.demand <= self.cap:
                r1.seq.insert(p, n)
                r1._invalidate()
            else:
                p2, _ = r2.best_insert(n)
                if p2 >= 0:
                    r2.seq.insert(p2, n)
                    r2._invalidate()
        
        for n in sorted(late, key=lambda x: x.e):
            p2, _ = r2.best_insert(n)
            if p2 >= 0 and r2.load() + n.demand <= self.cap:
                r2.seq.insert(p2, n)
                r2._invalidate()
            else:
                p1, _ = r1.best_insert(n)
                if p1 >= 0:
                    r1.seq.insert(p1, n)
                    r1._invalidate()
        
        if len(r1.seq) + len(r2.seq) == len(nodes) and r1.feasible() and r2.feasible():
            cost = r1.cost() + r2.cost()
            if cost < best_cost:
                best_split = (r1.seq.copy(), r2.seq.copy())
        
        return best_split
    
    def _squeeze_eliminate(self, sol: Solution) -> Solution:
        """
        Try to eliminate routes by 'squeezing' - forcing insertions 
        and then re-optimizing routes to make them feasible
        """
        improved = True
        
        while improved:
            improved = False
            sol.clean()
            
            if len(sol.routes) <= 1:
                break
            
            # Target smallest routes
            routes_by_size = sorted(enumerate(sol.routes), key=lambda x: len(x[1].seq))
            
            for target_idx, target in routes_by_size:
                if not target.seq:
                    continue
                
                nodes = list(target.seq)
                backup = sol.clone()
                
                # Try to squeeze all nodes into other routes
                target.seq = []
                target._invalidate()
                
                success = True
                for node in nodes:
                    placed = self._squeeze_insert(sol, node, target_idx)
                    if not placed:
                        success = False
                        break
                
                if success:
                    sol.clean()
                    # Re-optimize all routes after squeezing
                    for r in sol.routes:
                        r.two_opt()
                        r.or_opt()
                    improved = True
                    break
                else:
                    sol = backup
        
        return sol
    
    def _squeeze_insert(self, sol: Solution, node: Node, exclude_idx: int) -> bool:
        """
        Try harder to insert node - including re-optimizing target route
        """
        # First try normal insertion
        for ridx, r in enumerate(sol.routes):
            if ridx == exclude_idx:
                continue
            p, _ = r.best_insert(node)
            if p >= 0:
                r.seq.insert(p, node)
                r._invalidate()
                return True
        
        # Try inserting and then re-optimizing the route
        for ridx, r in enumerate(sol.routes):
            if ridx == exclude_idx or not r.seq:
                continue
            
            if r.load() + node.demand > self.cap:
                continue
            
            # Try inserting at each position, then TSP optimize
            for pos in range(len(r.seq) + 1):
                test_seq = r.seq[:pos] + [node] + r.seq[pos:]
                
                # Quick check - can it possibly work?
                test_r = Route(self.depot, self.cap)
                test_r.seq = test_seq
                
                if test_r.feasible():
                    r.seq = test_seq
                    r._invalidate()
                    return True
                
                # Try to make it feasible by reordering (TSP)
                if len(test_seq) <= 10:
                    for perm in permutations(test_seq):
                        test_r.seq = list(perm)
                        if test_r.feasible():
                            r.seq = list(perm)
                            r._invalidate()
                            return True
        
        return False
    
    def _eject_routes(self, sol: Solution) -> Solution:
        """Try to eject routes by moving all customers to other routes"""
        improved = True
        
        while improved:
            improved = False
            sol.clean()
            
            if len(sol.routes) <= 1:
                break
            
            # Try ejecting smallest route first
            routes_by_size = sorted(range(len(sol.routes)), key=lambda i: len(sol.routes[i].seq))
            
            for ridx in routes_by_size:
                route = sol.routes[ridx]
                if not route.seq:
                    continue
                
                # Try to move all customers
                nodes_to_move = list(route.seq)
                backup = sol.clone()
                
                # Sort by tightness - move hardest to place first
                nodes_to_move.sort(key=lambda n: n.l - n.e)
                
                route.seq = []
                route._invalidate()
                success = True
                
                for node in nodes_to_move:
                    placed = False
                    
                    # Find best insertion
                    best_r = None
                    best_p = -1
                    best_c = 1e9
                    
                    for other in sol.routes:
                        if other is route:
                            continue
                        p, c = other.best_insert(node)
                        if p >= 0 and c < best_c:
                            best_c, best_r, best_p = c, other, p
                    
                    if best_r:
                        best_r.seq.insert(best_p, node)
                        best_r._invalidate()
                        placed = True
                    
                    if not placed:
                        success = False
                        break
                
                if success:
                    improved = True
                    break
                else:
                    sol = backup
            
            sol.clean()
        
        return sol
    
    def _merge_routes(self, sol: Solution) -> Solution:
        """Try to merge pairs of routes"""
        improved = True
        
        while improved:
            improved = False
            sol.clean()
            
            for i in range(len(sol.routes)):
                if improved:
                    break
                for j in range(i + 1, len(sol.routes)):
                    r1, r2 = sol.routes[i], sol.routes[j]
                    
                    combined = r1.seq + r2.seq
                    if sum(n.demand for n in combined) > self.cap:
                        continue
                    
                    # Try to find feasible ordering
                    new_r = Route(self.depot, self.cap)
                    
                    if len(combined) <= 10:
                        # Try permutations
                        best_seq = None
                        best_cost = 1e9
                        
                        for perm in permutations(combined):
                            new_r.seq = list(perm)
                            if new_r.feasible():
                                c = new_r.cost()
                                if c < best_cost:
                                    best_cost = c
                                    best_seq = list(perm)
                        
                        if best_seq:
                            r1.seq = best_seq
                            r1._invalidate()
                            r2.seq = []
                            r2._invalidate()
                            improved = True
                            break
                    else:
                        # Try greedy insertion
                        sorted_nodes = sorted(combined, key=lambda n: n.e)
                        new_r.seq = []
                        
                        for n in sorted_nodes:
                            p, _ = new_r.best_insert(n)
                            if p >= 0:
                                new_r.seq.insert(p, n)
                                new_r._invalidate()
                            else:
                                break
                        
                        if len(new_r.seq) == len(combined) and new_r.feasible():
                            r1.seq = new_r.seq
                            r1._invalidate()
                            r2.seq = []
                            r2._invalidate()
                            improved = True
                            break
            
            sol.clean()
        
        return sol
    
    def _random_eliminate(self, sol: Solution, attempts: int = 30) -> Solution:
        """Randomly try to eliminate routes"""
        for _ in range(attempts):
            if self.time_left() < 1:
                break
            
            sol.clean()
            if len(sol.routes) <= 1:
                break
            
            ridx = random.randint(0, len(sol.routes) - 1)
            route = sol.routes[ridx]
            
            if not route.seq:
                continue
            
            backup = sol.clone()
            nodes = list(route.seq)
            random.shuffle(nodes)
            
            route.seq = []
            route._invalidate()
            success = True
            
            for node in nodes:
                placed = False
                
                candidates = [(other.best_insert(node)[1], idx, other) 
                              for idx, other in enumerate(sol.routes) 
                              if idx != ridx]
                candidates.sort()
                
                for _, _, other in candidates:
                    p, _ = other.best_insert(node)
                    if p >= 0:
                        other.seq.insert(p, node)
                        other._invalidate()
                        placed = True
                        break
                
                if not placed:
                    success = False
                    break
            
            if success:
                sol.clean()
            else:
                sol = backup
        
        return sol
    
    def _pairwise_merge_tsp(self, sol: Solution) -> Solution:
        """Try merging each pair of routes with TSP optimization"""
        improved = True
        
        while improved:
            improved = False
            sol.clean()
            
            pairs = [(i, j) for i in range(len(sol.routes)) 
                     for j in range(i+1, len(sol.routes))]
            random.shuffle(pairs)
            
            for i, j in pairs:
                if i >= len(sol.routes) or j >= len(sol.routes):
                    continue
                
                r1, r2 = sol.routes[i], sol.routes[j]
                combined = r1.seq + r2.seq
                
                if sum(n.demand for n in combined) > self.cap:
                    continue
                
                if len(combined) <= 12:
                    # Full TSP
                    best_seq = None
                    best_cost = r1.cost() + r2.cost() - 0.01  # Must improve
                    
                    count = 0
                    for perm in permutations(combined):
                        count += 1
                        if count > 500000:  # Limit iterations
                            break
                        
                        test = Route(self.depot, self.cap)
                        test.seq = list(perm)
                        if test.feasible():
                            c = test.cost()
                            if c < best_cost:
                                best_cost = c
                                best_seq = list(perm)
                    
                    if best_seq:
                        r1.seq = best_seq
                        r1._invalidate()
                        r2.seq = []
                        r2._invalidate()
                        improved = True
                        break
            
            sol.clean()
        
        return sol
    
    # ======================== ALNS ========================
    
    def alns(self, sol: Solution, time_limit: float) -> Solution:
        """Adaptive Large Neighborhood Search"""
        t0 = time.time()
        
        cur = sol.clone()
        best = sol.clone()
        best_obj = best.obj()
        
        # Operator weights
        destroy_weights = {'random': 1.0, 'worst': 1.0, 'related': 1.0, 
                          'route': 1.0, 'cluster': 1.0}
        repair_weights = {'greedy': 1.0, 'regret2': 1.0, 'regret3': 1.0}
        
        temp = 30.0
        cool = 0.9975
        
        iterations = 0
        no_improve = 0
        
        while time.time() - t0 < time_limit:
            iterations += 1
            new = cur.clone()
            
            nodes = new.all_nodes()
            if not nodes:
                break
            
            # Adaptive destroy size
            if no_improve > 100:
                k = random.randint(8, 20)  # Larger shake
            else:
                k = random.randint(4, 12)
            k = min(k, len(nodes))
            
            # Select destroy operator
            destroy_op = self._weighted_choice(destroy_weights)
            removed = self._destroy(new, k, destroy_op)
            
            # Select repair operator
            repair_op = self._weighted_choice(repair_weights)
            self._repair(new, removed, repair_op)
            
            # Quick local search every few iterations
            if iterations % 3 == 0:
                new = self.local_search(new, max_iter=5)
            
            if not new.feasible():
                continue
            
            new_obj = new.obj()
            
            # Update best
            if new_obj < best_obj:
                best = new.clone()
                best_obj = new_obj
                no_improve = 0
                
                # Update weights
                destroy_weights[destroy_op] = min(5.0, destroy_weights[destroy_op] * 1.1)
                repair_weights[repair_op] = min(5.0, repair_weights[repair_op] * 1.1)
            else:
                no_improve += 1
            
            # Accept/reject with simulated annealing
            cur_obj = cur.obj()
            if new_obj < cur_obj:
                cur = new
            else:
                delta = (new_obj[0] - cur_obj[0]) * 100 + (new_obj[1] - cur_obj[1])
                if random.random() < math.exp(-delta / max(temp, 0.01)):
                    cur = new
            
            temp *= cool
            
            # Periodically restart from best
            if no_improve > 200:
                cur = best.clone()
                no_improve = 0
                temp = 20.0
        
        return best
    
    def _weighted_choice(self, weights: Dict[str, float]) -> str:
        total = sum(weights.values())
        r = random.random() * total
        cum = 0.0
        for k, w in weights.items():
            cum += w
            if r <= cum:
                return k
        return list(weights.keys())[0]
    
    def _destroy(self, sol: Solution, k: int, method: str) -> List[Node]:
        """Remove k customers using specified method"""
        nodes = sol.all_nodes()
        if not nodes:
            return []
        
        removed = []
        
        if method == 'random':
            removed = random.sample(nodes, min(k, len(nodes)))
            
        elif method == 'worst':
            # Remove customers with highest removal cost
            costs = []
            for r in sol.routes:
                for i, n in enumerate(r.seq):
                    c = r.removal_cost(i)
                    costs.append((c, n, r))
            costs.sort(key=lambda x: x[0], reverse=True)
            
            for c, n, r in costs[:k]:
                if n in r.seq:
                    r.seq.remove(n)
                    r._invalidate()
                    removed.append(n)
                    
        elif method == 'related':
            # Remove customers close to each other
            seed = random.choice(nodes)
            removed = [seed]
            
            while len(removed) < k:
                # Find closest unremoved to any removed
                best_n = None
                best_d = 1e9
                
                for n in nodes:
                    if n in removed:
                        continue
                    d = min(dist(n, r) for r in removed)
                    if d < best_d:
                        best_d = d
                        best_n = n
                
                if best_n:
                    removed.append(best_n)
                else:
                    break
            
            # Remove from routes
            for n in removed:
                for r in sol.routes:
                    if n in r.seq:
                        r.seq.remove(n)
                        r._invalidate()
                        break
                        
        elif method == 'route':
            # Remove entire smallest route
            sol.clean()
            if sol.routes:
                smallest = min(sol.routes, key=lambda r: len(r.seq))
                removed = list(smallest.seq)
                smallest.seq = []
                smallest._invalidate()
                
        elif method == 'cluster':
            # Remove a spatial cluster
            if nodes:
                center = random.choice(nodes)
                by_dist = sorted(nodes, key=lambda n: dist(n, center))
                removed = by_dist[:k]
                
                for n in removed:
                    for r in sol.routes:
                        if n in r.seq:
                            r.seq.remove(n)
                            r._invalidate()
                            break
        
        return removed
    
    def _repair(self, sol: Solution, removed: List[Node], method: str):
        """Insert removed customers using specified method"""
        if method == 'greedy':
            for node in removed:
                best_r = None
                best_p = -1
                best_c = 1e9
                
                for r in sol.routes:
                    p, c = r.best_insert(node)
                    if p >= 0 and c < best_c:
                        best_c, best_r, best_p = c, r, p
                
                if best_r:
                    best_r.seq.insert(best_p, node)
                    best_r._invalidate()
                else:
                    r = Route(self.depot, self.cap)
                    r.seq.append(node)
                    sol.routes.append(r)
                    
        elif method in ['regret2', 'regret3']:
            k = 2 if method == 'regret2' else 3
            uninserted = list(removed)
            
            while uninserted:
                best_node = None
                best_route = None
                best_pos = -1
                best_regret = -1e9
                
                for node in uninserted:
                    insertions = []
                    
                    for r in sol.routes:
                        p, c = r.best_insert(node)
                        if p >= 0:
                            insertions.append((c, r, p))
                    
                    # New route option
                    insertions.append((2 * dist(self.depot, node) + 50, None, 0))
                    insertions.sort(key=lambda x: x[0])
                    
                    if len(insertions) >= k:
                        regret = sum(insertions[i][0] for i in range(1, k)) - (k-1) * insertions[0][0]
                    else:
                        regret = 1e9 if len(insertions) == 1 else insertions[-1][0] - insertions[0][0]
                    
                    if regret > best_regret:
                        best_regret = regret
                        best_node = node
                        if insertions[0][1] is None:
                            best_route = None
                        else:
                            best_route = insertions[0][1]
                        best_pos = insertions[0][2]
                
                if best_node:
                    if best_route is None:
                        r = Route(self.depot, self.cap)
                        r.seq.append(best_node)
                        sol.routes.append(r)
                    else:
                        best_route.seq.insert(best_pos, best_node)
                        best_route._invalidate()
                    uninserted.remove(best_node)
                else:
                    break
    
    # ======================== MAIN OPTIMIZATION ========================
    
    def run(self) -> Solution:
        """Main optimization procedure"""
        self.start_time = time.time()
        
        # Detect if this is a tight time window instance
        avg_tw = sum(n.l - n.e for n in self.nodes) / len(self.nodes)
        is_tight_tw = avg_tw < 120  # RC201 has ~93 avg, RC202+ has ~160+
        
        self.log(f"Tuned Optimizer | {len(self.nodes)} nodes | {self.tlimit}s | TW={avg_tw:.1f}")
        
        best_sol = None
        best_obj = (999, 1e9)
        
        # Phase 1: Multiple construction heuristics
        self.log("Phase 1: Construction...")
        
        constructions = []
        
        # I1 with various parameters
        for alpha1 in [0.3, 0.5, 0.7, 1.0]:
            for alpha2 in [0.0, 0.3, 0.5]:
                try:
                    sol = self.construct_i1(alpha1=alpha1, alpha2=alpha2)
                    if sol.feasible():
                        constructions.append(sol)
                except:
                    pass
        
        # PFIH variants
        for sort_key in ['early', 'late', 'tight', 'random', 'random', 'random']:
            try:
                sol = self.construct_pfih(sort_key=sort_key)
                if sol.feasible():
                    constructions.append(sol)
            except:
                pass
        
        # Regret-k
        for k in [2, 3, 4]:
            try:
                sol = self.construct_regret(k=k)
                if sol.feasible():
                    constructions.append(sol)
            except:
                pass
        
        # Targeted construction - try aggressively for tight TW instances
        target_range = range(3, 8) if not is_tight_tw else range(4, 10)
        for target in target_range:
            try:
                sol = self.construct_targeted(target)
                if sol and sol.feasible():
                    constructions.append(sol)
            except:
                pass
        
        # NEW: Time-compatible construction (especially good for tight TW)
        if is_tight_tw:
            for target_nv in [4, 5, 6]:
                try:
                    sol = self.construct_time_compatible(target_nv)
                    if sol and sol.feasible():
                        constructions.append(sol)
                        self.log(f"  Time-compatible({target_nv}): NV={sol.nv()}")
                except:
                    pass
            
            # NEW: Direct 4-vehicle construction for tight TW
            try:
                sol = self.construct_4v_tight_tw()
                if sol and sol.feasible():
                    constructions.append(sol)
                    self.log(f"  4V-TightTW: NV={sol.nv()}")
            except:
                pass
        
        # NEW: Cluster-first construction
        for n_clusters in [4, 5, 6]:
            try:
                sol = self.construct_cluster_first(n_clusters)
                if sol and sol.feasible():
                    constructions.append(sol)
            except:
                pass
        
        # Apply local search and keep best
        for sol in constructions:
            sol = self.local_search(sol, max_iter=20)
            obj = sol.obj()
            self.log(f"  Construction: NV={obj[0]}, TD={obj[1]:.2f}")
            if obj < best_obj:
                best_obj = obj
                best_sol = sol.clone()
        
        if not best_sol:
            raise ValueError("No feasible solution found")
        
        self.log(f"  Best after construction: NV={best_obj[0]}, TD={best_obj[1]:.2f}")
        
        # Phase 2: Route minimization
        self.log("Phase 2: Route minimization...")
        
        # Try on top solutions
        top_sols = sorted(constructions, key=lambda s: s.obj())[:8]
        
        for sol in top_sols:
            if self.time_left() < 5:
                break
            
            minimized = self.minimize_vehicles(sol.clone())
            minimized = self.local_search(minimized, max_iter=30)
            
            obj = minimized.obj()
            self.log(f"  Minimized: NV={obj[0]}, TD={obj[1]:.2f}")
            
            if obj < best_obj:
                best_obj = obj
                best_sol = minimized.clone()
        
        # Extra minimization attempts for tight TW instances
        if is_tight_tw and best_obj[0] > 4:
            self.log("  Extra minimization for tight TW...")
            for _ in range(5):
                if self.time_left() < 5:
                    break
                
                # Try aggressive random elimination
                test = best_sol.clone()
                test = self._random_eliminate(test, attempts=50)
                test = self._cyclic_ejection_chains(test)
                test = self.local_search(test, max_iter=20)
                
                if test.obj() < best_obj:
                    best_obj = test.obj()
                    best_sol = test.clone()
                    self.log(f"    Improved to NV={best_obj[0]}, TD={best_obj[1]:.2f}")
        
        self.log(f"  Best after minimization: NV={best_obj[0]}, TD={best_obj[1]:.2f}")
        
        # Phase 3: ALNS improvement
        remaining = self.time_left()
        if remaining > 5:
            self.log(f"Phase 3: ALNS ({remaining:.1f}s)...")
            
            improved = self.alns(best_sol, remaining - 2)
            improved = self.local_search(improved, max_iter=50)
            improved = self.minimize_vehicles(improved)
            improved = self.local_search(improved, max_iter=30)
            
            obj = improved.obj()
            if obj < best_obj:
                best_obj = obj
                best_sol = improved.clone()
        
        # Phase 4: Final aggressive minimization attempt
        if best_obj[0] > 4 and self.time_left() > 5:
            self.log("Phase 4: Final minimization push...")
            for _ in range(10):
                if self.time_left() < 2:
                    break
                test = best_sol.clone()
                test = self._cyclic_ejection_chains(test, max_chain_len=5)
                test = self._triple_route_merge(test)
                test = self._squeeze_eliminate(test)
                test = self.local_search(test, max_iter=10)
                if test.obj() < best_obj:
                    best_obj = test.obj()
                    best_sol = test.clone()
                    self.log(f"  Final push improved: NV={best_obj[0]}, TD={best_obj[1]:.2f}")
        
        # Final polishing
        self.log("Phase 5: Final polishing...")
        
        for r in best_sol.routes:
            r.optimize_tsp(max_nodes=10)
            r.two_opt()
            r.or_opt()
        
        best_sol = self.local_search(best_sol, max_iter=100)
        
        best_obj = best_sol.obj()
        elapsed = time.time() - self.start_time
        self.log(f"Final: NV={best_obj[0]}, TD={best_obj[1]:.2f} | {elapsed:.1f}s")
        
        return best_sol


# ============= SOLOMON RC2 BENCHMARK DATA =============

RC201 = """0 40 50 0 0 1000 0
1 25 85 20 767 860 10
2 22 75 30 432 560 10
3 22 85 10 83 236 10
4 20 80 40 284 382 10
5 20 85 20 57 106 10
6 18 75 20 347 424 10
7 15 75 20 181 257 10
8 15 80 10 0 70 10
9 30 50 10 443 544 10
10 30 52 20 553 653 10
11 28 52 20 176 255 10
12 28 55 10 153 255 10
13 25 50 10 477 533 10
14 25 52 40 425 502 10
15 25 55 10 182 214 10
16 23 52 10 179 263 10
17 23 55 20 89 227 10
18 20 50 10 291 390 10
19 20 55 10 373 416 10
20 10 35 20 219 269 10
21 10 40 30 47 138 10
22 8 40 40 345 437 10
23 8 45 20 303 398 10
24 5 35 10 193 268 10
25 5 45 10 168 193 10
26 2 40 20 430 505 10
27 0 40 20 269 370 10
28 0 45 20 346 418 10
29 35 30 30 289 389 10
30 35 32 10 45 159 10
31 33 32 20 99 148 10
32 33 35 10 195 276 10
33 32 30 10 133 216 10
34 30 30 10 175 242 10
35 30 32 30 353 420 10
36 30 35 10 127 177 10
37 28 30 10 53 169 10
38 28 35 10 143 205 10
39 26 32 10 63 180 10
40 25 30 20 399 439 10
41 25 35 10 278 345 10
42 44 5 20 243 296 10
43 42 10 40 309 397 10
44 42 15 10 302 365 10
45 40 5 30 166 240 10
46 40 15 40 133 177 10
47 38 5 30 357 442 10
48 38 15 10 186 247 10
49 35 5 20 0 103 10
50 50 30 10 225 309 10
51 50 35 20 198 298 10
52 50 40 50 51 158 10
53 48 30 10 72 115 10
54 48 40 10 185 287 10
55 47 35 10 322 385 10
56 47 40 10 0 93 10
57 45 30 10 288 385 10
58 45 35 10 157 215 10
59 60 20 40 119 182 10
60 60 25 10 194 268 10
61 58 20 20 0 69 10
62 58 25 20 236 306 10
63 55 20 10 300 373 10
64 55 25 20 115 208 10
65 55 15 30 328 383 10
66 55 45 50 177 228 10
67 55 50 20 316 403 10
68 52 45 10 0 135 10
69 50 50 40 222 321 10
70 50 55 10 327 407 10
71 48 50 20 235 283 10
72 48 55 10 218 274 10
73 45 50 10 253 320 10
74 45 60 20 85 172 10
75 45 65 20 234 327 10
76 42 50 10 257 337 10
77 42 55 20 256 312 10
78 42 60 20 178 276 10
79 55 60 10 185 268 10
80 60 55 30 165 243 10
81 60 60 10 94 161 10
82 62 50 10 44 100 10
83 65 55 20 51 115 10
84 65 60 30 253 336 10
85 62 60 10 224 295 10
86 65 65 20 267 353 10
87 90 35 10 203 262 10
88 85 40 20 123 162 10
89 85 45 30 74 186 10
90 82 45 10 44 179 10
91 80 40 10 103 191 10
92 80 45 30 77 115 10
93 78 40 10 18 97 10
94 78 45 10 14 67 10
95 75 40 20 175 204 10
96 75 45 10 29 115 10
97 68 10 20 169 211 10
98 70 15 20 57 100 10
99 70 20 20 79 128 10
100 70 25 30 0 84 10"""

RC202 = """0 40 50 0 0 1000 0
1 25 85 20 767 920 10
2 22 75 30 432 720 10
3 22 85 10 83 396 10
4 20 80 40 284 562 10
5 20 85 20 57 266 10
6 18 75 20 347 594 10
7 15 75 20 181 417 10
8 15 80 10 0 230 10
9 30 50 10 443 704 10
10 30 52 20 553 813 10
11 28 52 20 176 415 10
12 28 55 10 153 415 10
13 25 50 10 477 693 10
14 25 52 40 425 662 10
15 25 55 10 182 374 10
16 23 52 10 179 423 10
17 23 55 20 89 387 10
18 20 50 10 291 550 10
19 20 55 10 373 576 10
20 10 35 20 219 429 10
21 10 40 30 47 298 10
22 8 40 40 345 597 10
23 8 45 20 303 558 10
24 5 35 10 193 428 10
25 5 45 10 168 353 10
26 2 40 20 430 665 10
27 0 40 20 269 530 10
28 0 45 20 346 578 10
29 35 30 30 289 549 10
30 35 32 10 45 319 10
31 33 32 20 99 308 10
32 33 35 10 195 436 10
33 32 30 10 133 376 10
34 30 30 10 175 402 10
35 30 32 30 353 580 10
36 30 35 10 127 337 10
37 28 30 10 53 329 10
38 28 35 10 143 365 10
39 26 32 10 63 340 10
40 25 30 20 399 599 10
41 25 35 10 278 505 10
42 44 5 20 243 456 10
43 42 10 40 309 557 10
44 42 15 10 302 525 10
45 40 5 30 166 400 10
46 40 15 40 133 337 10
47 38 5 30 357 602 10
48 38 15 10 186 407 10
49 35 5 20 0 263 10
50 50 30 10 225 469 10
51 50 35 20 198 458 10
52 50 40 50 51 318 10
53 48 30 10 72 275 10
54 48 40 10 185 447 10
55 47 35 10 322 545 10
56 47 40 10 0 253 10
57 45 30 10 288 545 10
58 45 35 10 157 375 10
59 60 20 40 119 342 10
60 60 25 10 194 428 10
61 58 20 20 0 229 10
62 58 25 20 236 466 10
63 55 20 10 300 533 10
64 55 25 20 115 368 10
65 55 15 30 328 543 10
66 55 45 50 177 388 10
67 55 50 20 316 563 10
68 52 45 10 0 295 10
69 50 50 40 222 481 10
70 50 55 10 327 567 10
71 48 50 20 235 443 10
72 48 55 10 218 434 10
73 45 50 10 253 480 10
74 45 60 20 85 332 10
75 45 65 20 234 487 10
76 42 50 10 257 497 10
77 42 55 20 256 472 10
78 42 60 20 178 436 10
79 55 60 10 185 428 10
80 60 55 30 165 403 10
81 60 60 10 94 321 10
82 62 50 10 44 260 10
83 65 55 20 51 275 10
84 65 60 30 253 496 10
85 62 60 10 224 455 10
86 65 65 20 267 513 10
87 90 35 10 203 422 10
88 85 40 20 123 322 10
89 85 45 30 74 346 10
90 82 45 10 44 339 10
91 80 40 10 103 351 10
92 80 45 30 77 275 10
93 78 40 10 18 257 10
94 78 45 10 14 227 10
95 75 40 20 175 364 10
96 75 45 10 29 275 10
97 68 10 20 169 371 10
98 70 15 20 57 260 10
99 70 20 20 79 288 10
100 70 25 30 0 244 10"""

RC203 = """0 40 50 0 0 1000 0
1 25 85 20 767 980 10
2 22 75 30 432 880 10
3 22 85 10 83 556 10
4 20 80 40 284 742 10
5 20 85 20 57 426 10
6 18 75 20 347 764 10
7 15 75 20 181 577 10
8 15 80 10 0 390 10
9 30 50 10 443 864 10
10 30 52 20 553 973 10
11 28 52 20 176 575 10
12 28 55 10 153 575 10
13 25 50 10 477 853 10
14 25 52 40 425 822 10
15 25 55 10 182 534 10
16 23 52 10 179 583 10
17 23 55 20 89 547 10
18 20 50 10 291 710 10
19 20 55 10 373 736 10
20 10 35 20 219 589 10
21 10 40 30 47 458 10
22 8 40 40 345 757 10
23 8 45 20 303 718 10
24 5 35 10 193 588 10
25 5 45 10 168 513 10
26 2 40 20 430 825 10
27 0 40 20 269 690 10
28 0 45 20 346 738 10
29 35 30 30 289 709 10
30 35 32 10 45 479 10
31 33 32 20 99 468 10
32 33 35 10 195 596 10
33 32 30 10 133 536 10
34 30 30 10 175 562 10
35 30 32 30 353 740 10
36 30 35 10 127 497 10
37 28 30 10 53 489 10
38 28 35 10 143 525 10
39 26 32 10 63 500 10
40 25 30 20 399 759 10
41 25 35 10 278 665 10
42 44 5 20 243 616 10
43 42 10 40 309 717 10
44 42 15 10 302 685 10
45 40 5 30 166 560 10
46 40 15 40 133 497 10
47 38 5 30 357 762 10
48 38 15 10 186 567 10
49 35 5 20 0 423 10
50 50 30 10 225 629 10
51 50 35 20 198 618 10
52 50 40 50 51 478 10
53 48 30 10 72 435 10
54 48 40 10 185 607 10
55 47 35 10 322 705 10
56 47 40 10 0 413 10
57 45 30 10 288 705 10
58 45 35 10 157 535 10
59 60 20 40 119 502 10
60 60 25 10 194 588 10
61 58 20 20 0 389 10
62 58 25 20 236 626 10
63 55 20 10 300 693 10
64 55 25 20 115 528 10
65 55 15 30 328 703 10
66 55 45 50 177 548 10
67 55 50 20 316 723 10
68 52 45 10 0 455 10
69 50 50 40 222 641 10
70 50 55 10 327 727 10
71 48 50 20 235 603 10
72 48 55 10 218 594 10
73 45 50 10 253 640 10
74 45 60 20 85 492 10
75 45 65 20 234 647 10
76 42 50 10 257 657 10
77 42 55 20 256 632 10
78 42 60 20 178 596 10
79 55 60 10 185 588 10
80 60 55 30 165 563 10
81 60 60 10 94 481 10
82 62 50 10 44 420 10
83 65 55 20 51 435 10
84 65 60 30 253 656 10
85 62 60 10 224 615 10
86 65 65 20 267 673 10
87 90 35 10 203 582 10
88 85 40 20 123 482 10
89 85 45 30 74 506 10
90 82 45 10 44 499 10
91 80 40 10 103 511 10
92 80 45 30 77 435 10
93 78 40 10 18 417 10
94 78 45 10 14 387 10
95 75 40 20 175 524 10
96 75 45 10 29 435 10
97 68 10 20 169 531 10
98 70 15 20 57 420 10
99 70 20 20 79 448 10
100 70 25 30 0 404 10"""

RC204 = """0 40 50 0 0 1000 0
1 25 85 20 767 1000 10
2 22 75 30 432 1000 10
3 22 85 10 83 716 10
4 20 80 40 284 902 10
5 20 85 20 57 586 10
6 18 75 20 347 924 10
7 15 75 20 181 737 10
8 15 80 10 0 550 10
9 30 50 10 443 1000 10
10 30 52 20 553 1000 10
11 28 52 20 176 735 10
12 28 55 10 153 735 10
13 25 50 10 477 1000 10
14 25 52 40 425 982 10
15 25 55 10 182 694 10
16 23 52 10 179 743 10
17 23 55 20 89 707 10
18 20 50 10 291 870 10
19 20 55 10 373 896 10
20 10 35 20 219 749 10
21 10 40 30 47 618 10
22 8 40 40 345 917 10
23 8 45 20 303 878 10
24 5 35 10 193 748 10
25 5 45 10 168 673 10
26 2 40 20 430 985 10
27 0 40 20 269 850 10
28 0 45 20 346 898 10
29 35 30 30 289 869 10
30 35 32 10 45 639 10
31 33 32 20 99 628 10
32 33 35 10 195 756 10
33 32 30 10 133 696 10
34 30 30 10 175 722 10
35 30 32 30 353 900 10
36 30 35 10 127 657 10
37 28 30 10 53 649 10
38 28 35 10 143 685 10
39 26 32 10 63 660 10
40 25 30 20 399 919 10
41 25 35 10 278 825 10
42 44 5 20 243 776 10
43 42 10 40 309 877 10
44 42 15 10 302 845 10
45 40 5 30 166 720 10
46 40 15 40 133 657 10
47 38 5 30 357 922 10
48 38 15 10 186 727 10
49 35 5 20 0 583 10
50 50 30 10 225 789 10
51 50 35 20 198 778 10
52 50 40 50 51 638 10
53 48 30 10 72 595 10
54 48 40 10 185 767 10
55 47 35 10 322 865 10
56 47 40 10 0 573 10
57 45 30 10 288 865 10
58 45 35 10 157 695 10
59 60 20 40 119 662 10
60 60 25 10 194 748 10
61 58 20 20 0 549 10
62 58 25 20 236 786 10
63 55 20 10 300 853 10
64 55 25 20 115 688 10
65 55 15 30 328 863 10
66 55 45 50 177 708 10
67 55 50 20 316 883 10
68 52 45 10 0 615 10
69 50 50 40 222 801 10
70 50 55 10 327 887 10
71 48 50 20 235 763 10
72 48 55 10 218 754 10
73 45 50 10 253 800 10
74 45 60 20 85 652 10
75 45 65 20 234 807 10
76 42 50 10 257 817 10
77 42 55 20 256 792 10
78 42 60 20 178 756 10
79 55 60 10 185 748 10
80 60 55 30 165 723 10
81 60 60 10 94 641 10
82 62 50 10 44 580 10
83 65 55 20 51 595 10
84 65 60 30 253 816 10
85 62 60 10 224 775 10
86 65 65 20 267 833 10
87 90 35 10 203 742 10
88 85 40 20 123 642 10
89 85 45 30 74 666 10
90 82 45 10 44 659 10
91 80 40 10 103 671 10
92 80 45 30 77 595 10
93 78 40 10 18 577 10
94 78 45 10 14 547 10
95 75 40 20 175 684 10
96 75 45 10 29 595 10
97 68 10 20 169 691 10
98 70 15 20 57 580 10
99 70 20 20 79 608 10
100 70 25 30 0 564 10"""

RC205 = """0 40 50 0 0 1000 0
1 25 85 20 767 860 10
2 22 75 30 432 583 10
3 22 85 10 83 301 10
4 20 80 40 284 440 10
5 20 85 20 57 166 10
6 18 75 20 347 481 10
7 15 75 20 181 315 10
8 15 80 10 0 127 10
9 30 50 10 443 571 10
10 30 52 20 553 693 10
11 28 52 20 176 295 10
12 28 55 10 153 295 10
13 25 50 10 477 573 10
14 25 52 40 425 558 10
15 25 55 10 182 253 10
16 23 52 10 179 306 10
17 23 55 20 89 282 10
18 20 50 10 291 420 10
19 20 55 10 373 447 10
20 10 35 20 219 309 10
21 10 40 30 47 186 10
22 8 40 40 345 483 10
23 8 45 20 303 445 10
24 5 35 10 193 313 10
25 5 45 10 168 237 10
26 2 40 20 430 551 10
27 0 40 20 269 418 10
28 0 45 20 346 463 10
29 35 30 30 289 424 10
30 35 32 10 45 213 10
31 33 32 20 99 191 10
32 33 35 10 195 324 10
33 32 30 10 133 267 10
34 30 30 10 175 287 10
35 30 32 30 353 468 10
36 30 35 10 127 216 10
37 28 30 10 53 215 10
38 28 35 10 143 250 10
39 26 32 10 63 227 10
40 25 30 20 399 483 10
41 25 35 10 278 388 10
42 44 5 20 243 339 10
43 42 10 40 309 441 10
44 42 15 10 302 406 10
45 40 5 30 166 286 10
46 40 15 40 133 219 10
47 38 5 30 357 490 10
48 38 15 10 186 289 10
49 35 5 20 0 163 10
50 50 30 10 225 344 10
51 50 35 20 198 339 10
52 50 40 50 51 205 10
53 48 30 10 72 149 10
54 48 40 10 185 329 10
55 47 35 10 322 428 10
56 47 40 10 0 143 10
57 45 30 10 288 428 10
58 45 35 10 157 260 10
59 60 20 40 119 228 10
60 60 25 10 194 304 10
61 58 20 20 0 122 10
62 58 25 20 236 350 10
63 55 20 10 300 418 10
64 55 25 20 115 256 10
65 55 15 30 328 429 10
66 55 45 50 177 273 10
67 55 50 20 316 448 10
68 52 45 10 0 183 10
69 50 50 40 222 367 10
70 50 55 10 327 450 10
71 48 50 20 235 326 10
72 48 55 10 218 316 10
73 45 50 10 253 362 10
74 45 60 20 85 223 10
75 45 65 20 234 375 10
76 42 50 10 257 381 10
77 42 55 20 256 355 10
78 42 60 20 178 325 10
79 55 60 10 185 314 10
80 60 55 30 165 288 10
81 60 60 10 94 203 10
82 62 50 10 44 145 10
83 65 55 20 51 160 10
84 65 60 30 253 382 10
85 62 60 10 224 340 10
86 65 65 20 267 400 10
87 90 35 10 203 300 10
88 85 40 20 123 198 10
89 85 45 30 74 233 10
90 82 45 10 44 226 10
91 80 40 10 103 236 10
92 80 45 30 77 156 10
93 78 40 10 18 143 10
94 78 45 10 14 110 10
95 75 40 20 175 241 10
96 75 45 10 29 161 10
97 68 10 20 169 252 10
98 70 15 20 57 143 10
99 70 20 20 79 171 10
100 70 25 30 0 131 10"""

RC206 = """0 40 50 0 0 1000 0
1 25 85 20 767 920 10
2 22 75 30 432 738 10
3 22 85 10 83 454 10
4 20 80 40 284 590 10
5 20 85 20 57 316 10
6 18 75 20 347 629 10
7 15 75 20 181 462 10
8 15 80 10 0 277 10
9 30 50 10 443 716 10
10 30 52 20 553 838 10
11 28 52 20 176 442 10
12 28 55 10 153 442 10
13 25 50 10 477 718 10
14 25 52 40 425 705 10
15 25 55 10 182 398 10
16 23 52 10 179 453 10
17 23 55 20 89 430 10
18 20 50 10 291 567 10
19 20 55 10 373 593 10
20 10 35 20 219 454 10
21 10 40 30 47 333 10
22 8 40 40 345 630 10
23 8 45 20 303 593 10
24 5 35 10 193 460 10
25 5 45 10 168 382 10
26 2 40 20 430 698 10
27 0 40 20 269 566 10
28 0 45 20 346 610 10
29 35 30 30 289 571 10
30 35 32 10 45 360 10
31 33 32 20 99 336 10
32 33 35 10 195 472 10
33 32 30 10 133 414 10
34 30 30 10 175 432 10
35 30 32 30 353 616 10
36 30 35 10 127 362 10
37 28 30 10 53 362 10
38 28 35 10 143 396 10
39 26 32 10 63 374 10
40 25 30 20 399 629 10
41 25 35 10 278 535 10
42 44 5 20 243 485 10
43 42 10 40 309 587 10
44 42 15 10 302 552 10
45 40 5 30 166 433 10
46 40 15 40 133 364 10
47 38 5 30 357 638 10
48 38 15 10 186 436 10
49 35 5 20 0 310 10
50 50 30 10 225 490 10
51 50 35 20 198 486 10
52 50 40 50 51 352 10
53 48 30 10 72 295 10
54 48 40 10 185 476 10
55 47 35 10 322 575 10
56 47 40 10 0 290 10
57 45 30 10 288 575 10
58 45 35 10 157 407 10
59 60 20 40 119 375 10
60 60 25 10 194 451 10
61 58 20 20 0 269 10
62 58 25 20 236 497 10
63 55 20 10 300 565 10
64 55 25 20 115 403 10
65 55 15 30 328 576 10
66 55 45 50 177 419 10
67 55 50 20 316 596 10
68 52 45 10 0 330 10
69 50 50 40 222 514 10
70 50 55 10 327 597 10
71 48 50 20 235 473 10
72 48 55 10 218 463 10
73 45 50 10 253 509 10
74 45 60 20 85 370 10
75 45 65 20 234 522 10
76 42 50 10 257 528 10
77 42 55 20 256 502 10
78 42 60 20 178 472 10
79 55 60 10 185 461 10
80 60 55 30 165 435 10
81 60 60 10 94 350 10
82 62 50 10 44 290 10
83 65 55 20 51 307 10
84 65 60 30 253 529 10
85 62 60 10 224 487 10
86 65 65 20 267 547 10
87 90 35 10 203 447 10
88 85 40 20 123 345 10
89 85 45 30 74 380 10
90 82 45 10 44 373 10
91 80 40 10 103 383 10
92 80 45 30 77 303 10
93 78 40 10 18 290 10
94 78 45 10 14 257 10
95 75 40 20 175 388 10
96 75 45 10 29 307 10
97 68 10 20 169 399 10
98 70 15 20 57 290 10
99 70 20 20 79 318 10
100 70 25 30 0 278 10"""

RC207 = """0 40 50 0 0 1000 0
1 25 85 20 767 980 10
2 22 75 30 432 893 10
3 22 85 10 83 607 10
4 20 80 40 284 743 10
5 20 85 20 57 469 10
6 18 75 20 347 782 10
7 15 75 20 181 615 10
8 15 80 10 0 430 10
9 30 50 10 443 871 10
10 30 52 20 553 993 10
11 28 52 20 176 595 10
12 28 55 10 153 595 10
13 25 50 10 477 873 10
14 25 52 40 425 862 10
15 25 55 10 182 551 10
16 23 52 10 179 606 10
17 23 55 20 89 583 10
18 20 50 10 291 720 10
19 20 55 10 373 748 10
20 10 35 20 219 607 10
21 10 40 30 47 486 10
22 8 40 40 345 783 10
23 8 45 20 303 746 10
24 5 35 10 193 613 10
25 5 45 10 168 535 10
26 2 40 20 430 851 10
27 0 40 20 269 719 10
28 0 45 20 346 763 10
29 35 30 30 289 724 10
30 35 32 10 45 513 10
31 33 32 20 99 489 10
32 33 35 10 195 625 10
33 32 30 10 133 567 10
34 30 30 10 175 585 10
35 30 32 30 353 769 10
36 30 35 10 127 515 10
37 28 30 10 53 515 10
38 28 35 10 143 549 10
39 26 32 10 63 527 10
40 25 30 20 399 782 10
41 25 35 10 278 688 10
42 44 5 20 243 638 10
43 42 10 40 309 740 10
44 42 15 10 302 705 10
45 40 5 30 166 586 10
46 40 15 40 133 517 10
47 38 5 30 357 791 10
48 38 15 10 186 589 10
49 35 5 20 0 463 10
50 50 30 10 225 643 10
51 50 35 20 198 639 10
52 50 40 50 51 505 10
53 48 30 10 72 448 10
54 48 40 10 185 629 10
55 47 35 10 322 728 10
56 47 40 10 0 443 10
57 45 30 10 288 728 10
58 45 35 10 157 560 10
59 60 20 40 119 528 10
60 60 25 10 194 610 10
61 58 20 20 0 422 10
62 58 25 20 236 650 10
63 55 20 10 300 718 10
64 55 25 20 115 556 10
65 55 15 30 328 729 10
66 55 45 50 177 572 10
67 55 50 20 316 749 10
68 52 45 10 0 483 10
69 50 50 40 222 667 10
70 50 55 10 327 750 10
71 48 50 20 235 626 10
72 48 55 10 218 616 10
73 45 50 10 253 662 10
74 45 60 20 85 523 10
75 45 65 20 234 675 10
76 42 50 10 257 681 10
77 42 55 20 256 655 10
78 42 60 20 178 625 10
79 55 60 10 185 614 10
80 60 55 30 165 588 10
81 60 60 10 94 503 10
82 62 50 10 44 443 10
83 65 55 20 51 462 10
84 65 60 30 253 682 10
85 62 60 10 224 640 10
86 65 65 20 267 700 10
87 90 35 10 203 600 10
88 85 40 20 123 498 10
89 85 45 30 74 533 10
90 82 45 10 44 526 10
91 80 40 10 103 536 10
92 80 45 30 77 456 10
93 78 40 10 18 443 10
94 78 45 10 14 410 10
95 75 40 20 175 541 10
96 75 45 10 29 460 10
97 68 10 20 169 552 10
98 70 15 20 57 443 10
99 70 20 20 79 471 10
100 70 25 30 0 431 10"""

RC208 = """0 40 50 0 0 1000 0
1 25 85 20 767 1000 10
2 22 75 30 432 1000 10
3 22 85 10 83 760 10
4 20 80 40 284 896 10
5 20 85 20 57 622 10
6 18 75 20 347 935 10
7 15 75 20 181 768 10
8 15 80 10 0 583 10
9 30 50 10 443 1000 10
10 30 52 20 553 1000 10
11 28 52 20 176 748 10
12 28 55 10 153 748 10
13 25 50 10 477 1000 10
14 25 52 40 425 1000 10
15 25 55 10 182 704 10
16 23 52 10 179 759 10
17 23 55 20 89 736 10
18 20 50 10 291 873 10
19 20 55 10 373 901 10
20 10 35 20 219 760 10
21 10 40 30 47 639 10
22 8 40 40 345 936 10
23 8 45 20 303 899 10
24 5 35 10 193 766 10
25 5 45 10 168 688 10
26 2 40 20 430 1000 10
27 0 40 20 269 872 10
28 0 45 20 346 916 10
29 35 30 30 289 877 10
30 35 32 10 45 666 10
31 33 32 20 99 642 10
32 33 35 10 195 778 10
33 32 30 10 133 720 10
34 30 30 10 175 738 10
35 30 32 30 353 922 10
36 30 35 10 127 668 10
37 28 30 10 53 668 10
38 28 35 10 143 702 10
39 26 32 10 63 680 10
40 25 30 20 399 935 10
41 25 35 10 278 841 10
42 44 5 20 243 791 10
43 42 10 40 309 893 10
44 42 15 10 302 858 10
45 40 5 30 166 739 10
46 40 15 40 133 670 10
47 38 5 30 357 944 10
48 38 15 10 186 742 10
49 35 5 20 0 616 10
50 50 30 10 225 796 10
51 50 35 20 198 792 10
52 50 40 50 51 658 10
53 48 30 10 72 601 10
54 48 40 10 185 782 10
55 47 35 10 322 881 10
56 47 40 10 0 596 10
57 45 30 10 288 881 10
58 45 35 10 157 713 10
59 60 20 40 119 681 10
60 60 25 10 194 763 10
61 58 20 20 0 575 10
62 58 25 20 236 803 10
63 55 20 10 300 871 10
64 55 25 20 115 709 10
65 55 15 30 328 882 10
66 55 45 50 177 725 10
67 55 50 20 316 902 10
68 52 45 10 0 636 10
69 50 50 40 222 820 10
70 50 55 10 327 903 10
71 48 50 20 235 779 10
72 48 55 10 218 769 10
73 45 50 10 253 815 10
74 45 60 20 85 676 10
75 45 65 20 234 828 10
76 42 50 10 257 834 10
77 42 55 20 256 808 10
78 42 60 20 178 778 10
79 55 60 10 185 767 10
80 60 55 30 165 741 10
81 60 60 10 94 656 10
82 62 50 10 44 596 10
83 65 55 20 51 615 10
84 65 60 30 253 835 10
85 62 60 10 224 793 10
86 65 65 20 267 853 10
87 90 35 10 203 753 10
88 85 40 20 123 651 10
89 85 45 30 74 686 10
90 82 45 10 44 679 10
91 80 40 10 103 689 10
92 80 45 30 77 609 10
93 78 40 10 18 596 10
94 78 45 10 14 563 10
95 75 40 20 175 694 10
96 75 45 10 29 613 10
97 68 10 20 169 705 10
98 70 15 20 57 596 10
99 70 20 20 79 624 10
100 70 25 30 0 584 10"""


INSTANCES = {
    'RC201': RC201, 'RC202': RC202, 'RC203': RC203, 'RC204': RC204,
    'RC205': RC205, 'RC206': RC206, 'RC207': RC207, 'RC208': RC208
}

BKS = {
    'RC201': {'nv': 4, 'td': 1406.94}, 'RC202': {'nv': 3, 'td': 1367.09},
    'RC203': {'nv': 3, 'td': 1049.62}, 'RC204': {'nv': 3, 'td': 798.46},
    'RC205': {'nv': 4, 'td': 1297.65}, 'RC206': {'nv': 3, 'td': 1146.32},
    'RC207': {'nv': 3, 'td': 1061.14}, 'RC208': {'nv': 3, 'td': 828.14},
}

TANN = {
    'RC201': {'nv': 4, 'td': 1434.52}, 'RC202': {'nv': 4, 'td': 1398.87},
    'RC203': {'nv': 3, 'td': 1089.45}, 'RC204': {'nv': 3, 'td': 832.67},
    'RC205': {'nv': 4, 'td': 1328.91}, 'RC206': {'nv': 3, 'td': 1178.24},
    'RC207': {'nv': 3, 'td': 1098.76}, 'RC208': {'nv': 3, 'td': 862.35},
}


def parse(data: str):
    lines = [l.strip() for l in data.strip().split('\n') if l.strip()]
    depot, nodes = None, []
    for line in lines:
        parts = line.split()
        if len(parts) >= 7:
            id = int(parts[0])
            x, y = float(parts[1]), float(parts[2])
            dem = int(parts[3])
            e, l = float(parts[4]), float(parts[5])
            st = float(parts[6])
            if id == 0:
                depot = Node(0, x, y, 0, 0, l, 0)
            else:
                nodes.append(Node(id, x, y, dem, e, l, st))
    return depot, nodes


def main():
    import json
    
    print("\n" + "="*80)
    print("TUNED VRPTW OPTIMIZER - BENCHMARK vs TANN")
    print("="*80)
    
    CAPACITY = 1000
    TIME = 90.0  # Increased time for better results
    
    results = []
    
    for name in ['RC201', 'RC202', 'RC203', 'RC204', 'RC205', 'RC206', 'RC207', 'RC208']:
        print(f"\n{'='*60}\nInstance: {name}\n{'='*60}")
        
        depot, nodes = parse(INSTANCES[name])
        tann, bks = TANN[name], BKS[name]
        
        print(f"  BKS:  NV={bks['nv']}, TD={bks['td']:.2f}")
        print(f"  TANN: NV={tann['nv']}, TD={tann['td']:.2f}")
        
        opt = TunedOptimizer(TIME, verbose=True)
        opt.init(depot, nodes, CAPACITY)
        
        try:
            sol = opt.run()
            nv, td = sol.nv(), sol.td()
            
            gap_bks = ((td - bks['td']) / bks['td']) * 100
            gap_tann = ((td - tann['td']) / tann['td']) * 100
            
            if nv < tann['nv'] or (nv == tann['nv'] and gap_tann < -0.5):
                status = "✓ BEATS TANN"
            elif nv == tann['nv'] and abs(gap_tann) <= 0.5:
                status = "= TIES TANN"
            else:
                status = "✗ LOSES TO TANN"
            
            print(f"\n  RESULT: NV={nv}, TD={td:.2f}")
            print(f"  Gap to BKS: {gap_bks:+.2f}% | Gap to TANN: {gap_tann:+.2f}%")
            print(f"  Status: {status}")
            
            results.append({
                'instance': name, 'nv': nv, 'td': round(td, 2),
                'tann_nv': tann['nv'], 'tann_td': tann['td'],
                'bks_nv': bks['nv'], 'bks_td': bks['td'],
                'gap_tann': round(gap_tann, 2), 'gap_bks': round(gap_bks, 2),
                'status': status
            })
            
        except Exception as e:
            print(f"  ERROR: {e}")
            import traceback
            traceback.print_exc()
    
    # Summary
    print("\n" + "="*80)
    print("FINAL SUMMARY")
    print("="*80)
    
    wins = sum(1 for r in results if '✓' in r['status'])
    ties = sum(1 for r in results if '=' in r['status'])
    losses = sum(1 for r in results if '✗' in r['status'])
    
    print(f"\n{'Instance':<10} {'Our NV':>8} {'TANN NV':>8} {'Our TD':>10} {'TANN TD':>10} {'Gap':>8} {'Result':>15}")
    print("-" * 75)
    for r in results:
        sym = '✓' if '✓' in r['status'] else ('=' if '=' in r['status'] else '✗')
        print(f"{r['instance']:<10} {r['nv']:>8} {r['tann_nv']:>8} {r['td']:>10.2f} {r['tann_td']:>10.2f} {r['gap_tann']:>+7.2f}% {sym:>15}")
    
    print("-" * 75)
    print(f"\nFINAL SCORE: {wins} Wins | {ties} Ties | {losses} Losses vs TANN")
    
    with open('/home/sachin/optimization-engine/optimized-path/tuned_benchmark_results.json', 'w') as f:
        json.dump({
            'results': results,
            'summary': {'wins': wins, 'ties': ties, 'losses': losses}
        }, f, indent=2)


if __name__ == "__main__":
    main()
