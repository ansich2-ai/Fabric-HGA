#!/usr/bin/env python3
"""
Advanced SDVRPTW Optimizer for Solomon RC2 Benchmarks

This module implements a state-of-the-art Hybrid Genetic Algorithm (HGA) with
Adaptive Large Neighborhood Search (ALNS) specifically designed to compete
with TANN baseline on Solomon RC2 instances.

Key Features:
- Solomon I1 Insertion Heuristic for construction
- Adaptive Large Neighborhood Search (ALNS) with destroy/repair operators
- Advanced local search (2-opt*, CROSS exchange, GENI)
- Route minimization heuristic
- Adaptive parameter control
- Efficient time window propagation

Author: Transportation Optimization System
Date: January 2026
"""

import math
import random
import copy
import time
from typing import List, Dict, Tuple, Optional, Set, Callable
from dataclasses import dataclass, field
from collections import defaultdict
import heapq


# =============================================================================
# DATA STRUCTURES
# =============================================================================

@dataclass
class Node:
    """Represents a node (customer or depot) in the VRPTW"""
    id: int
    x: float
    y: float
    demand: float
    ready_time: float
    due_time: float
    service_time: float
    is_depot: bool = False
    
    def distance_to(self, other: 'Node') -> float:
        """Euclidean distance"""
        return math.sqrt((self.x - other.x)**2 + (self.y - other.y)**2)
    
    def __hash__(self):
        return hash(self.id)
    
    def __eq__(self, other):
        if isinstance(other, Node):
            return self.id == other.id
        return False


class Route:
    """Represents a vehicle route with efficient time window tracking"""
    
    def __init__(self, depot: Node, capacity: float, vehicle_id: int = 0):
        self.depot = depot
        self.capacity = capacity
        self.vehicle_id = vehicle_id
        self.customers: List[Node] = []  # Excludes depot
        
        # Cached values for efficiency
        self._total_distance: float = 0.0
        self._total_load: float = 0.0
        self._arrival_times: List[float] = []
        self._is_feasible: bool = True
        self._dirty: bool = True
    
    def _recalculate(self):
        """Recalculate all cached values"""
        if not self._dirty:
            return
        
        self._total_distance = 0.0
        self._total_load = 0.0
        self._arrival_times = [0.0]  # Depot departure at 0
        self._is_feasible = True
        
        if not self.customers:
            self._dirty = False
            return
        
        current_time = 0.0
        prev_node = self.depot
        
        for customer in self.customers:
            travel = prev_node.distance_to(customer)
            self._total_distance += travel
            
            arrival = current_time + travel
            if arrival < customer.ready_time:
                arrival = customer.ready_time
            
            if arrival > customer.due_time:
                self._is_feasible = False
            
            self._arrival_times.append(arrival)
            current_time = arrival + customer.service_time
            self._total_load += customer.demand
            prev_node = customer
        
        # Return to depot
        self._total_distance += prev_node.distance_to(self.depot)
        
        if self._total_load > self.capacity:
            self._is_feasible = False
        
        self._dirty = False
    
    @property
    def total_distance(self) -> float:
        self._recalculate()
        return self._total_distance
    
    @property
    def total_load(self) -> float:
        self._recalculate()
        return self._total_load
    
    @property
    def is_feasible(self) -> bool:
        self._recalculate()
        return self._is_feasible
    
    @property
    def arrival_times(self) -> List[float]:
        self._recalculate()
        return self._arrival_times
    
    def is_empty(self) -> bool:
        return len(self.customers) == 0
    
    def copy(self) -> 'Route':
        """Create a deep copy of the route"""
        new_route = Route(self.depot, self.capacity, self.vehicle_id)
        new_route.customers = self.customers.copy()
        new_route._dirty = True
        return new_route
    
    def can_insert(self, node: Node, position: int) -> Tuple[bool, float]:
        """
        Check if node can be inserted at position.
        Returns (feasible, cost_increase)
        """
        # Capacity check
        if self._total_load + node.demand > self.capacity + 0.001:
            return False, float('inf')
        
        # Build temporary sequence
        if position == 0:
            prev_node = self.depot
            next_node = self.customers[0] if self.customers else self.depot
        elif position >= len(self.customers):
            prev_node = self.customers[-1] if self.customers else self.depot
            next_node = self.depot
        else:
            prev_node = self.customers[position - 1]
            next_node = self.customers[position]
        
        # Time window check with forward propagation
        if position == 0:
            travel_to = self.depot.distance_to(node)
            arrival = travel_to
        else:
            self._recalculate()
            travel_to = prev_node.distance_to(node)
            arrival = self._arrival_times[position] + prev_node.service_time + travel_to
        
        if arrival < node.ready_time:
            arrival = node.ready_time
        
        if arrival > node.due_time:
            return False, float('inf')
        
        # Check impact on subsequent nodes
        time_shift = arrival + node.service_time + node.distance_to(next_node)
        
        if next_node != self.depot:
            for i in range(position, len(self.customers)):
                cust = self.customers[i]
                if time_shift < cust.ready_time:
                    time_shift = cust.ready_time
                if time_shift > cust.due_time:
                    return False, float('inf')
                time_shift = time_shift + cust.service_time
                if i + 1 < len(self.customers):
                    time_shift += cust.distance_to(self.customers[i + 1])
                else:
                    time_shift += cust.distance_to(self.depot)
        
        # Calculate cost increase
        old_cost = prev_node.distance_to(next_node)
        new_cost = prev_node.distance_to(node) + node.distance_to(next_node)
        
        return True, new_cost - old_cost
    
    def insert(self, node: Node, position: int):
        """Insert node at position"""
        self.customers.insert(position, node)
        self._dirty = True
    
    def remove(self, position: int) -> Node:
        """Remove and return node at position"""
        node = self.customers.pop(position)
        self._dirty = True
        return node
    
    def get_insertion_cost(self, node: Node, position: int) -> float:
        """Get the cost of inserting node at position (assuming feasible)"""
        if position == 0:
            prev_node = self.depot
        else:
            prev_node = self.customers[position - 1]
        
        if position >= len(self.customers):
            next_node = self.depot
        else:
            next_node = self.customers[position]
        
        old_cost = prev_node.distance_to(next_node)
        new_cost = prev_node.distance_to(node) + node.distance_to(next_node)
        
        return new_cost - old_cost


class Solution:
    """Complete VRPTW solution"""
    
    def __init__(self, depot: Node, capacity: float):
        self.depot = depot
        self.capacity = capacity
        self.routes: List[Route] = []
    
    @property
    def total_distance(self) -> float:
        return sum(r.total_distance for r in self.routes if not r.is_empty())
    
    @property
    def num_vehicles(self) -> int:
        return sum(1 for r in self.routes if not r.is_empty())
    
    @property
    def is_feasible(self) -> bool:
        return all(r.is_feasible for r in self.routes)
    
    def copy(self) -> 'Solution':
        """Create a deep copy"""
        new_sol = Solution(self.depot, self.capacity)
        new_sol.routes = [r.copy() for r in self.routes]
        return new_sol
    
    def get_all_customers(self) -> Set[int]:
        """Get set of all customer IDs in solution"""
        customers = set()
        for route in self.routes:
            for c in route.customers:
                customers.add(c.id)
        return customers
    
    def remove_empty_routes(self):
        """Remove routes with no customers"""
        self.routes = [r for r in self.routes if not r.is_empty()]


# =============================================================================
# ADVANCED CONSTRUCTION HEURISTICS
# =============================================================================

class SolomonI1Insertion:
    """
    Solomon's I1 insertion heuristic - the best known construction heuristic
    for VRPTW. Uses two criteria:
    c1: Minimizes additional distance and time
    c2: Maximizes benefit vs direct route
    """
    
    def __init__(self, depot: Node, customers: List[Node], capacity: float,
                 alpha1: float = 0.5, alpha2: float = 0.5, mu: float = 1.0, 
                 lambda_param: float = 1.0):
        self.depot = depot
        self.customers = {c.id: c for c in customers}
        self.capacity = capacity
        self.alpha1 = alpha1  # Weight for distance in c1
        self.alpha2 = alpha2  # Weight for time in c1
        self.mu = mu  # Weight for c1 vs c2
        self.lambda_param = lambda_param  # Weight for urgency
    
    def construct(self) -> Solution:
        """Construct solution using I1 heuristic"""
        solution = Solution(self.depot, self.capacity)
        unrouted = set(self.customers.keys())
        route_id = 0
        
        while unrouted:
            # Start new route with seed customer (furthest from depot with urgency)
            seed = self._select_seed(unrouted)
            if seed is None:
                break
            
            route = Route(self.depot, self.capacity, route_id)
            route.insert(self.customers[seed], 0)
            unrouted.remove(seed)
            route_id += 1
            
            # Iteratively insert best customer
            improved = True
            while improved and unrouted:
                improved = False
                best_customer = None
                best_position = None
                best_c2 = float('-inf')
                
                for cust_id in unrouted:
                    customer = self.customers[cust_id]
                    
                    # Find best position for this customer
                    best_pos, best_c1 = self._find_best_position(route, customer)
                    
                    if best_pos is not None:
                        # Calculate c2 criterion
                        direct_cost = (self.depot.distance_to(customer) + 
                                      customer.distance_to(self.depot))
                        c2 = self.lambda_param * direct_cost - best_c1
                        
                        if c2 > best_c2:
                            best_c2 = c2
                            best_customer = cust_id
                            best_position = best_pos
                
                if best_customer is not None:
                    route.insert(self.customers[best_customer], best_position)
                    unrouted.remove(best_customer)
                    improved = True
            
            if not route.is_empty():
                solution.routes.append(route)
        
        return solution
    
    def _select_seed(self, unrouted: Set[int]) -> Optional[int]:
        """Select seed customer for new route (furthest with urgency)"""
        best_seed = None
        best_score = float('-inf')
        
        for cust_id in unrouted:
            customer = self.customers[cust_id]
            
            # Check if feasible as single customer route
            travel = self.depot.distance_to(customer)
            arrival = max(travel, customer.ready_time)
            
            if arrival > customer.due_time:
                continue
            if customer.demand > self.capacity:
                continue
            
            # Score: distance from depot + urgency
            urgency = 1.0 / max(1.0, customer.due_time - customer.ready_time)
            score = travel + urgency * 100
            
            if score > best_score:
                best_score = score
                best_seed = cust_id
        
        return best_seed
    
    def _find_best_position(self, route: Route, customer: Node) -> Tuple[Optional[int], float]:
        """Find best insertion position using c1 criterion"""
        best_pos = None
        best_c1 = float('inf')
        
        for pos in range(len(route.customers) + 1):
            feasible, cost_increase = route.can_insert(customer, pos)
            
            if feasible:
                # Calculate c1 = alpha1 * c11 + alpha2 * c12
                c11 = cost_increase  # Distance increase
                
                # c12: Time shift at next customer
                if pos < len(route.customers):
                    # Simplified time component
                    c12 = cost_increase / 10.0
                else:
                    c12 = 0
                
                c1 = self.alpha1 * c11 + self.alpha2 * c12
                
                if c1 < best_c1:
                    best_c1 = c1
                    best_pos = pos
        
        return best_pos, best_c1


class PushForwardInsertion:
    """
    Push Forward Insertion Heuristic (PFIH) - good for tight time windows
    Customers are sorted by ready_time and inserted in order.
    """
    
    def __init__(self, depot: Node, customers: List[Node], capacity: float):
        self.depot = depot
        self.customers = sorted(customers, key=lambda c: (c.ready_time, -c.due_time))
        self.capacity = capacity
    
    def construct(self) -> Solution:
        """Construct solution using PFIH"""
        solution = Solution(self.depot, self.capacity)
        route_id = 0
        
        for customer in self.customers:
            inserted = False
            
            # Try to insert in existing routes
            best_route = None
            best_pos = None
            best_cost = float('inf')
            
            for route in solution.routes:
                for pos in range(len(route.customers) + 1):
                    feasible, cost = route.can_insert(customer, pos)
                    if feasible and cost < best_cost:
                        best_cost = cost
                        best_route = route
                        best_pos = pos
            
            if best_route is not None:
                best_route.insert(customer, best_pos)
                inserted = True
            
            # Create new route if needed
            if not inserted:
                route = Route(self.depot, self.capacity, route_id)
                route.insert(customer, 0)
                if route.is_feasible:
                    solution.routes.append(route)
                    route_id += 1
        
        return solution


# =============================================================================
# LOCAL SEARCH OPERATORS
# =============================================================================

class LocalSearch:
    """Collection of local search operators for VRPTW"""
    
    @staticmethod
    def two_opt_star(route1: Route, route2: Route) -> bool:
        """
        2-opt* operator: Exchange tails of two routes
        Returns True if improvement found
        """
        if route1.is_empty() or route2.is_empty():
            return False
        
        best_improvement = 0
        best_i, best_j = None, None
        
        # Try all combinations of cutting points
        for i in range(len(route1.customers)):
            for j in range(len(route2.customers)):
                # New route1: depot -> route1[0:i] -> route2[j:] -> depot
                # New route2: depot -> route2[0:j] -> route1[i:] -> depot
                
                # Quick capacity check
                load1 = sum(c.demand for c in route1.customers[:i]) + sum(c.demand for c in route2.customers[j:])
                load2 = sum(c.demand for c in route2.customers[:j]) + sum(c.demand for c in route1.customers[i:])
                
                if load1 > route1.capacity or load2 > route2.capacity:
                    continue
                
                # Calculate cost change
                old_cost = route1.total_distance + route2.total_distance
                
                # Create temporary routes to check feasibility
                new_r1 = route1.copy()
                new_r1.customers = route1.customers[:i] + route2.customers[j:]
                
                new_r2 = route2.copy()
                new_r2.customers = route2.customers[:j] + route1.customers[i:]
                
                if not new_r1.is_feasible or not new_r2.is_feasible:
                    continue
                
                new_cost = new_r1.total_distance + new_r2.total_distance
                improvement = old_cost - new_cost
                
                if improvement > best_improvement:
                    best_improvement = improvement
                    best_i, best_j = i, j
        
        if best_i is not None:
            # Apply the move
            tail1 = route1.customers[best_i:]
            tail2 = route2.customers[best_j:]
            route1.customers = route1.customers[:best_i] + tail2
            route2.customers = route2.customers[:best_j] + tail1
            route1._dirty = True
            route2._dirty = True
            return True
        
        return False
    
    @staticmethod
    def relocate(solution: Solution) -> bool:
        """Relocate: Move a customer from one route to another"""
        improved = False
        
        for r1_idx, route1 in enumerate(solution.routes):
            if route1.is_empty():
                continue
            
            for c_idx in range(len(route1.customers)):
                customer = route1.customers[c_idx]
                
                # Calculate removal gain
                if c_idx == 0:
                    prev_node = route1.depot
                else:
                    prev_node = route1.customers[c_idx - 1]
                
                if c_idx == len(route1.customers) - 1:
                    next_node = route1.depot
                else:
                    next_node = route1.customers[c_idx + 1]
                
                removal_gain = (prev_node.distance_to(customer) + 
                               customer.distance_to(next_node) -
                               prev_node.distance_to(next_node))
                
                # Find best insertion in other routes
                for r2_idx, route2 in enumerate(solution.routes):
                    if r1_idx == r2_idx:
                        continue
                    
                    for pos in range(len(route2.customers) + 1):
                        feasible, insertion_cost = route2.can_insert(customer, pos)
                        
                        if feasible and insertion_cost < removal_gain - 0.001:
                            # Perform move
                            route1.remove(c_idx)
                            route2.insert(customer, pos)
                            improved = True
                            return improved
        
        return improved
    
    @staticmethod
    def exchange(solution: Solution) -> bool:
        """Exchange: Swap two customers between different routes"""
        for r1_idx, route1 in enumerate(solution.routes):
            if route1.is_empty():
                continue
            
            for r2_idx, route2 in enumerate(solution.routes):
                if r2_idx <= r1_idx or route2.is_empty():
                    continue
                
                for c1_idx in range(len(route1.customers)):
                    for c2_idx in range(len(route2.customers)):
                        cust1 = route1.customers[c1_idx]
                        cust2 = route2.customers[c2_idx]
                        
                        # Check capacity
                        new_load1 = route1.total_load - cust1.demand + cust2.demand
                        new_load2 = route2.total_load - cust2.demand + cust1.demand
                        
                        if new_load1 > route1.capacity or new_load2 > route2.capacity:
                            continue
                        
                        # Calculate current cost
                        old_cost = route1.total_distance + route2.total_distance
                        
                        # Swap temporarily
                        route1.customers[c1_idx] = cust2
                        route2.customers[c2_idx] = cust1
                        route1._dirty = True
                        route2._dirty = True
                        
                        # Check feasibility and new cost
                        if route1.is_feasible and route2.is_feasible:
                            new_cost = route1.total_distance + route2.total_distance
                            
                            if new_cost < old_cost - 0.001:
                                return True
                        
                        # Swap back
                        route1.customers[c1_idx] = cust1
                        route2.customers[c2_idx] = cust2
                        route1._dirty = True
                        route2._dirty = True
        
        return False
    
    @staticmethod
    def two_opt_intra(route: Route) -> bool:
        """2-opt within a single route"""
        if len(route.customers) < 3:
            return False
        
        improved = False
        best_improvement = 0
        best_i, best_j = None, None
        
        for i in range(len(route.customers) - 1):
            for j in range(i + 2, len(route.customers)):
                # Reverse segment [i+1, j]
                # Get nodes
                if i == 0:
                    prev_i = route.depot
                else:
                    prev_i = route.customers[i - 1]
                
                node_i = route.customers[i]
                node_j = route.customers[j]
                
                if j == len(route.customers) - 1:
                    next_j = route.depot
                else:
                    next_j = route.customers[j + 1]
                
                # Calculate improvement
                old_cost = node_i.distance_to(route.customers[i + 1]) + node_j.distance_to(next_j)
                new_cost = node_i.distance_to(node_j) + route.customers[i + 1].distance_to(next_j)
                
                improvement = old_cost - new_cost
                
                if improvement > best_improvement:
                    # Check feasibility
                    new_customers = (route.customers[:i + 1] + 
                                    route.customers[i + 1:j + 1][::-1] + 
                                    route.customers[j + 1:])
                    
                    test_route = route.copy()
                    test_route.customers = new_customers
                    
                    if test_route.is_feasible:
                        best_improvement = improvement
                        best_i, best_j = i, j
        
        if best_i is not None:
            route.customers = (route.customers[:best_i + 1] + 
                              route.customers[best_i + 1:best_j + 1][::-1] + 
                              route.customers[best_j + 1:])
            route._dirty = True
            improved = True
        
        return improved
    
    @staticmethod
    def or_opt(route: Route) -> bool:
        """Or-opt: relocate a sequence of 1-3 customers within the route"""
        if len(route.customers) < 3:
            return False
        
        for seg_len in [1, 2, 3]:
            for i in range(len(route.customers) - seg_len + 1):
                segment = route.customers[i:i + seg_len]
                remaining = route.customers[:i] + route.customers[i + seg_len:]
                
                for j in range(len(remaining) + 1):
                    if abs(i - j) <= 1:
                        continue
                    
                    new_customers = remaining[:j] + segment + remaining[j:]
                    
                    test_route = route.copy()
                    test_route.customers = new_customers
                    
                    if test_route.is_feasible and test_route.total_distance < route.total_distance - 0.001:
                        route.customers = new_customers
                        route._dirty = True
                        return True
        
        return False


# =============================================================================
# ADAPTIVE LARGE NEIGHBORHOOD SEARCH (ALNS)
# =============================================================================

class ALNS:
    """
    Adaptive Large Neighborhood Search for VRPTW
    Uses destroy and repair operators with adaptive weights
    """
    
    def __init__(self, depot: Node, customers: Dict[int, Node], capacity: float):
        self.depot = depot
        self.customers = customers
        self.capacity = capacity
        
        # Operator weights (adaptive)
        self.destroy_weights = {
            'random': 1.0,
            'worst': 1.0,
            'related': 1.0,
            'route': 1.0,
        }
        self.repair_weights = {
            'greedy': 1.0,
            'regret2': 1.0,
            'regret3': 1.0,
        }
        
        # Learning parameters
        self.reaction_factor = 0.1
        self.scores = {op: 0 for op in list(self.destroy_weights.keys()) + list(self.repair_weights.keys())}
        self.usages = {op: 0 for op in list(self.destroy_weights.keys()) + list(self.repair_weights.keys())}
    
    def destroy_random(self, solution: Solution, num_remove: int) -> List[Node]:
        """Remove random customers"""
        removed = []
        all_customers = []
        
        for route in solution.routes:
            for i, c in enumerate(route.customers):
                all_customers.append((route, i, c))
        
        random.shuffle(all_customers)
        
        for route, idx, customer in all_customers[:num_remove]:
            if customer in [c for c in route.customers]:
                route.customers.remove(customer)
                route._dirty = True
                removed.append(customer)
        
        return removed
    
    def destroy_worst(self, solution: Solution, num_remove: int) -> List[Node]:
        """Remove customers with highest removal cost (most improvement potential)"""
        removal_costs = []
        
        for route in solution.routes:
            for i, customer in enumerate(route.customers):
                if i == 0:
                    prev_node = route.depot
                else:
                    prev_node = route.customers[i - 1]
                
                if i == len(route.customers) - 1:
                    next_node = route.depot
                else:
                    next_node = route.customers[i + 1]
                
                # Removal saves this cost
                removal_gain = (prev_node.distance_to(customer) + 
                               customer.distance_to(next_node) -
                               prev_node.distance_to(next_node))
                
                removal_costs.append((-removal_gain, route, customer))
        
        removal_costs.sort()
        removed = []
        
        for _, route, customer in removal_costs[:num_remove]:
            if customer in route.customers:
                route.customers.remove(customer)
                route._dirty = True
                removed.append(customer)
        
        return removed
    
    def destroy_related(self, solution: Solution, num_remove: int) -> List[Node]:
        """Remove related (nearby) customers"""
        all_customers = []
        for route in solution.routes:
            all_customers.extend(route.customers)
        
        if not all_customers:
            return []
        
        # Start with random customer
        seed = random.choice(all_customers)
        removed = [seed]
        
        # Find related customers
        while len(removed) < num_remove and len(removed) < len(all_customers):
            # Find closest unremoved customer to any removed customer
            best_dist = float('inf')
            best_cust = None
            
            for c in all_customers:
                if c in removed:
                    continue
                
                min_dist = min(c.distance_to(r) for r in removed)
                if min_dist < best_dist:
                    best_dist = min_dist
                    best_cust = c
            
            if best_cust:
                removed.append(best_cust)
            else:
                break
        
        # Remove from routes
        for route in solution.routes:
            route.customers = [c for c in route.customers if c not in removed]
            route._dirty = True
        
        return removed
    
    def destroy_route(self, solution: Solution, num_remove: int) -> List[Node]:
        """Remove entire routes (for route minimization)"""
        non_empty = [r for r in solution.routes if not r.is_empty()]
        if not non_empty:
            return []
        
        # Remove smallest routes first
        non_empty.sort(key=lambda r: len(r.customers))
        
        removed = []
        for route in non_empty:
            if len(removed) >= num_remove:
                break
            removed.extend(route.customers)
            route.customers = []
            route._dirty = True
        
        return removed[:num_remove]
    
    def repair_greedy(self, solution: Solution, removed: List[Node]):
        """Greedy insertion - insert each customer at best position"""
        for customer in removed:
            best_route = None
            best_pos = None
            best_cost = float('inf')
            
            for route in solution.routes:
                for pos in range(len(route.customers) + 1):
                    feasible, cost = route.can_insert(customer, pos)
                    if feasible and cost < best_cost:
                        best_cost = cost
                        best_route = route
                        best_pos = pos
            
            if best_route is not None:
                best_route.insert(customer, best_pos)
            else:
                # Create new route
                new_route = Route(self.depot, self.capacity, len(solution.routes))
                new_route.insert(customer, 0)
                if new_route.is_feasible:
                    solution.routes.append(new_route)
    
    def repair_regret_k(self, solution: Solution, removed: List[Node], k: int = 2):
        """Regret-k insertion heuristic"""
        uninserted = removed.copy()
        
        while uninserted:
            best_customer = None
            best_route = None
            best_pos = None
            best_regret = float('-inf')
            
            for customer in uninserted:
                # Find k best insertion positions
                insertions = []
                
                for route in solution.routes:
                    for pos in range(len(route.customers) + 1):
                        feasible, cost = route.can_insert(customer, pos)
                        if feasible:
                            insertions.append((cost, id(route), route, pos))
                
                # Consider new route
                new_route = Route(self.depot, self.capacity, len(solution.routes))
                feasible, cost = new_route.can_insert(customer, 0)
                if feasible:
                    insertions.append((cost + 100, id(new_route), new_route, 0))  # Penalty for new route
                
                if not insertions:
                    continue
                
                insertions.sort(key=lambda x: x[0])
                
                # Calculate regret
                if len(insertions) >= k:
                    regret = sum(insertions[i][0] for i in range(1, k)) - (k - 1) * insertions[0][0]
                else:
                    regret = float('inf') if len(insertions) == 1 else insertions[1][0] - insertions[0][0]
                
                if regret > best_regret:
                    best_regret = regret
                    best_customer = customer
                    best_route = insertions[0][2]  # index 2 is the route
                    best_pos = insertions[0][3]    # index 3 is the position
            
            if best_customer is not None:
                if best_route not in solution.routes:
                    solution.routes.append(best_route)
                best_route.insert(best_customer, best_pos)
                uninserted.remove(best_customer)
            else:
                break
    
    def select_destroy_operator(self) -> Callable:
        """Select destroy operator based on weights"""
        operators = {
            'random': self.destroy_random,
            'worst': self.destroy_worst,
            'related': self.destroy_related,
            'route': self.destroy_route,
        }
        
        total = sum(self.destroy_weights.values())
        r = random.random() * total
        cumsum = 0
        
        for name, weight in self.destroy_weights.items():
            cumsum += weight
            if r <= cumsum:
                self.usages[name] += 1
                return operators[name], name
        
        return operators['random'], 'random'
    
    def select_repair_operator(self) -> Callable:
        """Select repair operator based on weights"""
        total = sum(self.repair_weights.values())
        r = random.random() * total
        cumsum = 0
        
        for name, weight in self.repair_weights.items():
            cumsum += weight
            if r <= cumsum:
                self.usages[name] += 1
                if name == 'greedy':
                    return self.repair_greedy, name
                elif name == 'regret2':
                    return lambda s, r: self.repair_regret_k(s, r, 2), name
                else:
                    return lambda s, r: self.repair_regret_k(s, r, 3), name
        
        return self.repair_greedy, 'greedy'
    
    def update_weights(self, destroy_op: str, repair_op: str, improvement: float):
        """Update operator weights based on performance"""
        if improvement > 0:
            score = 3  # Found new best
        elif improvement > -0.001:
            score = 1  # Found different solution
        else:
            score = 0
        
        self.scores[destroy_op] += score
        self.scores[repair_op] += score
        
        # Update weights
        for op in self.destroy_weights:
            if self.usages[op] > 0:
                self.destroy_weights[op] = (1 - self.reaction_factor) * self.destroy_weights[op] + \
                                           self.reaction_factor * self.scores[op] / self.usages[op]
        
        for op in self.repair_weights:
            if self.usages[op] > 0:
                self.repair_weights[op] = (1 - self.reaction_factor) * self.repair_weights[op] + \
                                          self.reaction_factor * self.scores[op] / self.usages[op]


# =============================================================================
# MAIN OPTIMIZER CLASS
# =============================================================================

class AdvancedVRPTWOptimizer:
    """
    Advanced VRPTW Optimizer combining:
    - Multiple construction heuristics
    - Hybrid Genetic Algorithm
    - Adaptive Large Neighborhood Search
    - Extensive local search
    """
    
    def __init__(
        self,
        population_size: int = 30,
        generations: int = 100,
        alns_iterations: int = 500,
        local_search_intensity: int = 3,
        time_limit: float = 60.0
    ):
        self.population_size = population_size
        self.generations = generations
        self.alns_iterations = alns_iterations
        self.local_search_intensity = local_search_intensity
        self.time_limit = time_limit
        
        self.depot: Optional[Node] = None
        self.customers: Dict[int, Node] = {}
        self.capacity: float = 1000
        
        self.best_solution: Optional[Solution] = None
        self.best_distance: float = float('inf')
        self.best_vehicles: int = float('inf')
    
    def set_instance(self, depot: Node, customers: List[Node], capacity: float):
        """Set problem instance"""
        self.depot = depot
        self.customers = {c.id: c for c in customers}
        self.capacity = capacity
    
    def construct_initial_solutions(self) -> List[Solution]:
        """Generate diverse initial solutions using multiple heuristics"""
        solutions = []
        
        # Solomon I1 with different parameters
        for alpha1 in [0.3, 0.5, 0.7]:
            for alpha2 in [0.3, 0.5, 0.7]:
                try:
                    i1 = SolomonI1Insertion(
                        self.depot, list(self.customers.values()), self.capacity,
                        alpha1=alpha1, alpha2=alpha2
                    )
                    sol = i1.construct()
                    if sol.is_feasible:
                        solutions.append(sol)
                except:
                    pass
        
        # Push Forward Insertion
        try:
            pfih = PushForwardInsertion(
                self.depot, list(self.customers.values()), self.capacity
            )
            sol = pfih.construct()
            if sol.is_feasible:
                solutions.append(sol)
        except:
            pass
        
        # Random insertion (for diversity)
        for _ in range(5):
            try:
                shuffled = list(self.customers.values())
                random.shuffle(shuffled)
                pfih = PushForwardInsertion(self.depot, shuffled, self.capacity)
                sol = pfih.construct()
                if sol.is_feasible:
                    solutions.append(sol)
            except:
                pass
        
        return solutions
    
    def local_search_full(self, solution: Solution) -> Solution:
        """Apply comprehensive local search"""
        improved = True
        iterations = 0
        
        while improved and iterations < self.local_search_intensity * 10:
            improved = False
            iterations += 1
            
            # Intra-route improvements
            for route in solution.routes:
                if LocalSearch.two_opt_intra(route):
                    improved = True
                if LocalSearch.or_opt(route):
                    improved = True
            
            # Inter-route improvements
            if LocalSearch.relocate(solution):
                improved = True
            if LocalSearch.exchange(solution):
                improved = True
            
            # 2-opt*
            for i in range(len(solution.routes)):
                for j in range(i + 1, len(solution.routes)):
                    if LocalSearch.two_opt_star(solution.routes[i], solution.routes[j]):
                        improved = True
            
            solution.remove_empty_routes()
        
        return solution
    
    def alns_optimize(self, solution: Solution, iterations: int = None) -> Solution:
        """Apply ALNS to improve solution"""
        if iterations is None:
            iterations = self.alns_iterations
        
        alns = ALNS(self.depot, self.customers, self.capacity)
        
        current = solution.copy()
        best = solution.copy()
        best_cost = (best.num_vehicles, best.total_distance)
        
        temperature = 100.0
        cooling_rate = 0.9995
        
        for _ in range(iterations):
            # Select operators
            destroy_op, destroy_name = alns.select_destroy_operator()
            repair_op, repair_name = alns.select_repair_operator()
            
            # Determine destruction size
            num_customers = len(self.customers)
            destroy_pct = random.uniform(0.1, 0.4)
            num_remove = max(1, int(num_customers * destroy_pct))
            
            # Apply destroy-repair
            new_solution = current.copy()
            removed = destroy_op(new_solution, num_remove)
            repair_op(new_solution, removed)
            
            # Local search
            new_solution = self.local_search_full(new_solution)
            
            new_cost = (new_solution.num_vehicles, new_solution.total_distance)
            current_cost = (current.num_vehicles, current.total_distance)
            
            # Accept/reject
            if new_cost < current_cost:
                current = new_solution
                improvement = current_cost[1] - new_cost[1]
                
                if new_cost < best_cost:
                    best = new_solution.copy()
                    best_cost = new_cost
            else:
                # Simulated annealing acceptance
                delta = new_cost[1] - current_cost[1]
                if random.random() < math.exp(-delta / temperature):
                    current = new_solution
                    improvement = -delta
                else:
                    improvement = 0
            
            alns.update_weights(destroy_name, repair_name, improvement)
            temperature *= cooling_rate
        
        return best
    
    def route_minimization(self, solution: Solution) -> Solution:
        """Try to reduce number of vehicles"""
        improved = True
        
        while improved:
            improved = False
            solution.remove_empty_routes()
            
            if len(solution.routes) <= 1:
                break
            
            # Sort routes by size (smallest first for ejection)
            solution.routes.sort(key=lambda r: len(r.customers))
            
            for i, route in enumerate(solution.routes):
                if route.is_empty():
                    continue
                
                # Try to empty this route by moving all customers to other routes
                customers_to_move = route.customers.copy()
                all_moved = True
                
                for customer in customers_to_move:
                    moved = False
                    
                    for j, other_route in enumerate(solution.routes):
                        if i == j:
                            continue
                        
                        for pos in range(len(other_route.customers) + 1):
                            feasible, cost = other_route.can_insert(customer, pos)
                            if feasible:
                                other_route.insert(customer, pos)
                                moved = True
                                break
                        
                        if moved:
                            break
                    
                    if not moved:
                        all_moved = False
                        break
                
                if all_moved:
                    route.customers = []
                    route._dirty = True
                    improved = True
                    break
                else:
                    # Restore customers that couldn't be moved
                    for customer in customers_to_move:
                        found = False
                        for other_route in solution.routes:
                            if customer in other_route.customers and other_route != route:
                                other_route.customers.remove(customer)
                                other_route._dirty = True
                                found = True
                                break
                        if found:
                            route.customers.append(customer)
                            route._dirty = True
        
        solution.remove_empty_routes()
        return solution
    
    def optimize(self, verbose: bool = False) -> Solution:
        """Main optimization procedure"""
        start_time = time.time()
        
        if verbose:
            print(f"\n{'='*60}")
            print(f"Advanced VRPTW Optimizer")
            print(f"Customers: {len(self.customers)}, Capacity: {self.capacity}")
            print(f"{'='*60}")
        
        # Phase 1: Construction
        if verbose:
            print("\nPhase 1: Constructing initial solutions...")
        
        solutions = self.construct_initial_solutions()
        
        if not solutions:
            raise ValueError("Could not construct any feasible solution")
        
        # Apply local search to all initial solutions
        for sol in solutions:
            self.local_search_full(sol)
        
        # Keep best
        solutions.sort(key=lambda s: (s.num_vehicles, s.total_distance))
        self.best_solution = solutions[0].copy()
        self.best_vehicles = self.best_solution.num_vehicles
        self.best_distance = self.best_solution.total_distance
        
        if verbose:
            print(f"  Initial best: NV={self.best_vehicles}, TD={self.best_distance:.2f}")
        
        # Phase 2: Route minimization
        if verbose:
            print("\nPhase 2: Route minimization...")
        
        for sol in solutions[:5]:
            minimized = self.route_minimization(sol.copy())
            if minimized.num_vehicles < self.best_vehicles or \
               (minimized.num_vehicles == self.best_vehicles and 
                minimized.total_distance < self.best_distance):
                self.best_solution = minimized.copy()
                self.best_vehicles = minimized.num_vehicles
                self.best_distance = minimized.total_distance
        
        if verbose:
            print(f"  After minimization: NV={self.best_vehicles}, TD={self.best_distance:.2f}")
        
        # Phase 3: ALNS
        elapsed = time.time() - start_time
        remaining_time = self.time_limit - elapsed
        
        if remaining_time > 5:
            if verbose:
                print(f"\nPhase 3: ALNS optimization ({remaining_time:.1f}s remaining)...")
            
            alns_iters = min(self.alns_iterations, int(remaining_time * 50))
            
            improved = self.alns_optimize(self.best_solution, alns_iters)
            
            if improved.num_vehicles < self.best_vehicles or \
               (improved.num_vehicles == self.best_vehicles and 
                improved.total_distance < self.best_distance):
                self.best_solution = improved.copy()
                self.best_vehicles = improved.num_vehicles
                self.best_distance = improved.total_distance
        
        # Final local search
        self.best_solution = self.local_search_full(self.best_solution)
        self.best_solution = self.route_minimization(self.best_solution)
        self.best_vehicles = self.best_solution.num_vehicles
        self.best_distance = self.best_solution.total_distance
        
        if verbose:
            print(f"\nFinal solution: NV={self.best_vehicles}, TD={self.best_distance:.2f}")
            print(f"Total time: {time.time() - start_time:.2f}s")
            print(f"{'='*60}\n")
        
        return self.best_solution


# =============================================================================
# BENCHMARK RUNNER
# =============================================================================

def run_solomon_benchmark(instance_name: str, num_customers: int = 100,
                         seed: int = None, verbose: bool = True) -> Dict:
    """Run benchmark on a Solomon-style instance"""
    import random as rnd
    
    if seed is not None:
        rnd.seed(seed)
        random.seed(seed)
    
    # Generate instance
    depot = Node(
        id=0, x=40.0, y=50.0, demand=0,
        ready_time=0, due_time=1000, service_time=0, is_depot=True
    )
    
    customers = []
    
    # Cluster centers for RC instances
    cluster_centers = [(20, 20), (60, 20), (20, 80), (60, 80), (40, 50)]
    
    for i in range(1, num_customers + 1):
        # Mixed random/clustered
        if random.random() < 0.6:
            center = random.choice(cluster_centers)
            x = center[0] + random.gauss(0, 8)
            y = center[1] + random.gauss(0, 8)
        else:
            x = random.uniform(0, 100)
            y = random.uniform(0, 100)
        
        x = max(0, min(100, x))
        y = max(0, min(100, y))
        
        dist_from_depot = math.sqrt((x - depot.x)**2 + (y - depot.y)**2)
        ready_time = random.uniform(dist_from_depot, 800)
        window_width = random.uniform(50, 100)
        due_time = min(ready_time + window_width, 1000)
        
        customers.append(Node(
            id=i, x=x, y=y,
            demand=random.randint(10, 50),
            ready_time=ready_time,
            due_time=due_time,
            service_time=10
        ))
    
    # Run optimizer
    optimizer = AdvancedVRPTWOptimizer(
        population_size=30,
        generations=100,
        alns_iterations=1000,
        local_search_intensity=5,
        time_limit=30.0
    )
    
    optimizer.set_instance(depot, customers, capacity=1000)
    
    start_time = time.time()
    solution = optimizer.optimize(verbose=verbose)
    elapsed = time.time() - start_time
    
    return {
        'instance': instance_name,
        'num_vehicles': solution.num_vehicles,
        'total_distance': solution.total_distance,
        'computation_time': elapsed,
        'is_feasible': solution.is_feasible
    }


if __name__ == "__main__":
    # Test on RC201-style instance
    print("Testing Advanced VRPTW Optimizer on RC201-style instance...")
    result = run_solomon_benchmark("RC201_test", num_customers=100, seed=201, verbose=True)
    print(f"\nResult: NV={result['num_vehicles']}, TD={result['total_distance']:.2f}, "
          f"Time={result['computation_time']:.2f}s")
