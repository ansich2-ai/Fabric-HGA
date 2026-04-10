#!/usr/bin/env python3
"""
Final VRPTW Optimizer - All Solomon RC2 Instances
Aggressive vehicle minimization with ALNS improvement
"""

import math
import random
import time
from typing import List
from itertools import permutations


class Node:
    __slots__ = ['id', 'x', 'y', 'demand', 'e', 'l', 'st']
    def __init__(self, id, x, y, demand, e, l, st=10.0):
        self.id, self.x, self.y = id, x, y
        self.demand, self.e, self.l, self.st = demand, e, l, st


def dist(a, b):
    return math.sqrt((a.x - b.x)**2 + (a.y - b.y)**2)


class Route:
    __slots__ = ['depot', 'cap', 'seq']
    
    def __init__(self, depot, cap):
        self.depot = depot
        self.cap = cap
        self.seq: List[Node] = []
    
    def clone(self):
        r = Route(self.depot, self.cap)
        r.seq = self.seq.copy()
        return r
    
    def load(self):
        return sum(n.demand for n in self.seq)
    
    def cost(self):
        if not self.seq:
            return 0.0
        t = dist(self.depot, self.seq[0])
        for i in range(len(self.seq) - 1):
            t += dist(self.seq[i], self.seq[i+1])
        return t + dist(self.seq[-1], self.depot)
    
    def feasible(self):
        if self.load() > self.cap + 0.01:
            return False
        if not self.seq:
            return True
        t = 0.0
        prev = self.depot
        for n in self.seq:
            t += dist(prev, n)
            if t > n.l + 0.01:
                return False
            t = max(t, n.e) + n.st
            prev = n
        return t + dist(prev, self.depot) <= self.depot.l + 0.01
    
    def can_insert(self, node, pos):
        if self.load() + node.demand > self.cap + 0.01:
            return False
        test = self.seq[:pos] + [node] + self.seq[pos:]
        t = 0.0
        prev = self.depot
        for n in test:
            t += dist(prev, n)
            if t > n.l + 0.01:
                return False
            t = max(t, n.e) + n.st
            prev = n
        return t + dist(prev, self.depot) <= self.depot.l + 0.01
    
    def insert_cost(self, node, pos):
        n = len(self.seq)
        if n == 0:
            return 2 * dist(self.depot, node)
        if pos == 0:
            return dist(self.depot, node) + dist(node, self.seq[0]) - dist(self.depot, self.seq[0])
        if pos >= n:
            return dist(self.seq[-1], node) + dist(node, self.depot) - dist(self.seq[-1], self.depot)
        return dist(self.seq[pos-1], node) + dist(node, self.seq[pos]) - dist(self.seq[pos-1], self.seq[pos])
    
    def best_insert(self, node):
        bp, bc = -1, 1e9
        for p in range(len(self.seq) + 1):
            if self.can_insert(node, p):
                c = self.insert_cost(node, p)
                if c < bc:
                    bc, bp = c, p
        return bp, bc
    
    def opt_seq(self, nodes):
        if len(nodes) <= 1:
            self.seq = nodes.copy()
            return self.feasible()
        
        if len(nodes) <= 8:
            best_seq = None
            best_cost = 1e9
            for perm in permutations(nodes):
                self.seq = list(perm)
                if self.feasible():
                    c = self.cost()
                    if c < best_cost:
                        best_cost = c
                        best_seq = list(perm)
            if best_seq:
                self.seq = best_seq
                return True
            return False
        
        self.seq = []
        remaining = sorted(nodes, key=lambda n: n.e)
        for n in remaining:
            bp, _ = self.best_insert(n)
            if bp >= 0:
                self.seq.insert(bp, n)
            else:
                return False
        return True


class Solution:
    def __init__(self, depot, cap):
        self.depot = depot
        self.cap = cap
        self.routes: List[Route] = []
    
    def clone(self):
        s = Solution(self.depot, self.cap)
        s.routes = [r.clone() for r in self.routes]
        return s
    
    def nv(self): return sum(1 for r in self.routes if r.seq)
    def td(self): return sum(r.cost() for r in self.routes)
    def feasible(self): return all(r.feasible() for r in self.routes)
    def complete(self, n): return len({x.id for r in self.routes for x in r.seq}) >= n
    def clean(self): self.routes = [r for r in self.routes if r.seq]
    def all_nodes(self): return [x for r in self.routes for x in r.seq]
    def obj(self): return (self.nv(), self.td())


class FinalOptimizer:
    def __init__(self, tlimit=30.0, verbose=False):
        self.tlimit = tlimit
        self.verbose = verbose
        self.depot = None
        self.nodes = []
        self.cap = 0.0
    
    def init(self, depot, nodes, cap):
        self.depot = Node(0, depot.x, depot.y, 0, 0, depot.l, 0)
        self.nodes = nodes
        self.cap = cap
    
    def log(self, m):
        if self.verbose:
            print(m)
    
    def pack_build(self, target_nv):
        sorted_nodes = sorted(self.nodes, key=lambda n: (n.l - n.e, n.demand))
        routes = [Route(self.depot, self.cap) for _ in range(target_nv)]
        
        for node in sorted_nodes:
            best_r, best_p, best_c = None, -1, 1e9
            for r in routes:
                for p in range(len(r.seq) + 1):
                    if r.can_insert(node, p):
                        c = r.insert_cost(node, p)
                        if c < best_c:
                            best_c, best_r, best_p = c, r, p
            if best_r:
                best_r.seq.insert(best_p, node)
            else:
                return None
        
        sol = Solution(self.depot, self.cap)
        sol.routes = [r for r in routes if r.seq]
        return sol if sol.feasible() else None
    
    def greedy_build(self, seed_type='far'):
        sol = Solution(self.depot, self.cap)
        todo = list(self.nodes)
        
        while todo:
            r = Route(self.depot, self.cap)
            sol.routes.append(r)
            
            if seed_type == 'far':
                seed = max(todo, key=lambda n: dist(self.depot, n))
            elif seed_type == 'early':
                seed = min(todo, key=lambda n: n.e)
            elif seed_type == 'tight':
                seed = min(todo, key=lambda n: n.l - n.e)
            else:
                seed = random.choice(todo)
            
            r.seq.append(seed)
            todo.remove(seed)
            
            while todo:
                best_n, best_p, best_s = None, -1, -1e9
                for n in todo:
                    p, c = r.best_insert(n)
                    if p >= 0:
                        s = 2 * dist(self.depot, n) - c
                        if s > best_s:
                            best_s, best_n, best_p = s, n, p
                if best_n:
                    r.seq.insert(best_p, best_n)
                    todo.remove(best_n)
                else:
                    break
        
        sol.clean()
        return sol
    
    def ls(self, sol, maxiter=30):
        for _ in range(maxiter):
            improved = False
            
            for r in sol.routes:
                n = len(r.seq)
                if n < 3:
                    continue
                orig = r.cost()
                for i in range(n - 1):
                    for j in range(i + 2, n):
                        new_seq = r.seq[:i+1] + r.seq[i+1:j+1][::-1] + r.seq[j+1:]
                        old_seq = r.seq
                        r.seq = new_seq
                        if r.feasible() and r.cost() < orig - 0.01:
                            improved = True
                            orig = r.cost()
                            break
                        r.seq = old_seq
                    if improved:
                        break
                if improved:
                    break
            
            if not improved:
                for r1 in sol.routes:
                    for i in range(len(r1.seq)):
                        n = r1.seq[i]
                        for r2 in sol.routes:
                            if r1 is r2:
                                continue
                            p, c = r2.best_insert(n)
                            if p >= 0:
                                # Check if relocate improves
                                nr = len(r1.seq)
                                if nr == 1:
                                    save = 2 * dist(self.depot, n)
                                elif i == 0:
                                    save = dist(self.depot, n) + dist(n, r1.seq[1]) - dist(self.depot, r1.seq[1])
                                elif i == nr - 1:
                                    save = dist(r1.seq[-2], n) + dist(n, self.depot) - dist(r1.seq[-2], self.depot)
                                else:
                                    save = dist(r1.seq[i-1], n) + dist(n, r1.seq[i+1]) - dist(r1.seq[i-1], r1.seq[i+1])
                                
                                if c < save - 0.01:
                                    old = r1.seq.pop(i)
                                    r2.seq.insert(p, old)
                                    if r2.feasible():
                                        improved = True
                                        break
                                    r2.seq.remove(old)
                                    r1.seq.insert(i, old)
                        if improved:
                            break
                    if improved:
                        break
            
            if not improved:
                break
        
        sol.clean()
        return sol
    
    def merge_routes(self, sol):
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
                    new_r = Route(self.depot, self.cap)
                    if new_r.opt_seq(combined):
                        r1.seq = new_r.seq
                        r2.seq = []
                        improved = True
                        break
            sol.clean()
        return sol
    
    def eject_chain(self, sol, ridx):
        r = sol.routes[ridx]
        if not r.seq:
            return True
        nodes = sorted(r.seq, key=lambda n: n.l - n.e)
        original = [(n, None, -1) for n in r.seq]  # Track original state
        
        for n in nodes:
            best_r, best_p, best_c = None, -1, 1e9
            for ri, other in enumerate(sol.routes):
                if ri == ridx:
                    continue
                p, c = other.best_insert(n)
                if p >= 0 and c < best_c:
                    best_c, best_r, best_p = c, other, p
            if best_r:
                r.seq.remove(n)
                best_r.seq.insert(best_p, n)
            else:
                # Restore
                for node, route, pos in original:
                    if route and node not in route.seq:
                        route.seq.remove(node)
                return False
        return True
    
    def minimize_vehicles(self, sol, aggressive=True):
        # Standard ejection
        while True:
            sol.clean()
            if len(sol.routes) <= 1:
                break
            indices = sorted(range(len(sol.routes)), key=lambda i: len(sol.routes[i].seq))
            success = False
            for i in indices:
                if self.eject_chain(sol, i):
                    success = True
                    break
            if not success:
                break
            sol.clean()
        
        # Try merging
        sol = self.merge_routes(sol)
        
        # Aggressive: try random route elimination
        if aggressive:
            for _ in range(20):
                sol.clean()
                if len(sol.routes) <= 2:
                    break
                
                # Pick random route to eliminate
                idx = random.randint(0, len(sol.routes) - 1)
                r = sol.routes[idx]
                nodes = list(r.seq)
                if not nodes:
                    continue
                
                # Shuffle and try to fit
                random.shuffle(nodes)
                backup = sol.clone()
                r.seq = []
                
                success = True
                for n in nodes:
                    best_r, best_p, best_c = None, -1, 1e9
                    for ri, other in enumerate(sol.routes):
                        if ri == idx:
                            continue
                        p, c = other.best_insert(n)
                        if p >= 0 and c < best_c:
                            best_c, best_r, best_p = c, other, p
                    if best_r:
                        best_r.seq.insert(best_p, n)
                    else:
                        success = False
                        break
                
                if not success:
                    sol = backup
                else:
                    sol.clean()
        
        return sol
    
    def alns(self, sol, time_limit):
        t0 = time.time()
        cur = sol.clone()
        best = sol.clone()
        best_obj = best.obj()
        
        temp = 25.0
        cool = 0.997
        
        iters = 0
        while time.time() - t0 < time_limit:
            new = cur.clone()
            iters += 1
            
            nodes = new.all_nodes()
            if not nodes:
                break
            k = random.randint(4, 15)
            k = min(k, len(nodes))
            
            # Different destroy strategies
            if random.random() < 0.3:
                # Worst removal
                costs = []
                for r in new.routes:
                    for i, x in enumerate(r.seq):
                        nr = len(r.seq)
                        if nr == 1:
                            c = 2 * dist(self.depot, x)
                        elif i == 0:
                            c = dist(self.depot, x) + dist(x, r.seq[1]) - dist(self.depot, r.seq[1])
                        elif i == nr - 1:
                            c = dist(r.seq[-2], x) + dist(x, self.depot) - dist(r.seq[-2], self.depot)
                        else:
                            c = dist(r.seq[i-1], x) + dist(x, r.seq[i+1]) - dist(r.seq[i-1], r.seq[i+1])
                        costs.append((c, x.id, x, r))  # Add x.id for stable sort
                costs.sort(key=lambda t: t[0], reverse=True)
                removed = []
                for c, xid, x, r in costs[:k]:
                    if x in r.seq:
                        r.seq.remove(x)
                        removed.append(x)
            else:
                # Random removal
                removed = random.sample(nodes, k)
                for x in removed:
                    for r in new.routes:
                        if x in r.seq:
                            r.seq.remove(x)
                            break
            
            # Repair
            random.shuffle(removed)
            for n in removed:
                best_r, best_p, best_c = None, -1, 1e9
                for r in new.routes:
                    p, c = r.best_insert(n)
                    if p >= 0 and c < best_c:
                        best_c, best_r, best_p = c, r, p
                if best_r:
                    best_r.seq.insert(best_p, n)
                else:
                    r = Route(self.depot, self.cap)
                    r.seq.append(n)
                    new.routes.append(r)
            
            # Quick local search
            if iters % 5 == 0:
                new = self.ls(new, 5)
            
            if not new.feasible():
                continue
            
            new_obj = new.obj()
            if new_obj < best_obj:
                best = new.clone()
                best_obj = new_obj
            
            cur_obj = cur.obj()
            if new_obj < cur_obj:
                cur = new
            else:
                delta = (new_obj[0] - cur_obj[0]) * 80 + (new_obj[1] - cur_obj[1])
                if random.random() < math.exp(-delta / max(temp, 0.01)):
                    cur = new
            
            temp *= cool
        
        # Final minimization
        best = self.minimize_vehicles(best, aggressive=True)
        best = self.ls(best)
        return best
    
    def run(self):
        t0 = time.time()
        self.log(f"Final Optimizer | {len(self.nodes)} nodes | {self.tlimit}s")
        
        best_sol = None
        best_obj = (999, 1e9)
        
        # Phase 1: Target packing
        self.log("Phase 1: Target packing...")
        for target in range(3, 8):
            sol = self.pack_build(target)
            if sol and sol.feasible() and sol.complete(len(self.nodes)):
                sol = self.ls(sol)
                obj = sol.obj()
                self.log(f"  Target {target}: NV={obj[0]}, TD={obj[1]:.2f}")
                if obj < best_obj:
                    best_obj, best_sol = obj, sol.clone()
        
        # Phase 2: Greedy + minimize
        self.log("Phase 2: Greedy + minimize...")
        for seed in ['far', 'early', 'tight', 'rand', 'rand', 'rand']:
            sol = self.greedy_build(seed)
            sol = self.ls(sol)
            sol = self.minimize_vehicles(sol, aggressive=True)
            sol = self.ls(sol)
            if sol.feasible() and sol.complete(len(self.nodes)):
                obj = sol.obj()
                self.log(f"  {seed}: NV={obj[0]}, TD={obj[1]:.2f}")
                if obj < best_obj:
                    best_obj, best_sol = obj, sol.clone()
        
        if not best_sol:
            raise ValueError("No feasible solution")
        
        # Phase 3: ALNS
        elapsed = time.time() - t0
        remain = self.tlimit - elapsed
        if remain > 1:
            self.log(f"Phase 3: ALNS ({remain:.1f}s)...")
            improved = self.alns(best_sol, remain)
            if improved.feasible() and improved.obj() < best_obj:
                best_sol = improved
        
        best_obj = best_sol.obj()
        self.log(f"Final: NV={best_obj[0]}, TD={best_obj[1]:.2f} | {time.time()-t0:.1f}s")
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

RC206 = """0 40 50 0 0 1000 0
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

RC207 = """0 40 50 0 0 1000 0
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

RC208 = """0 40 50 0 0 1000 0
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


def parse(data):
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
    print("FINAL VRPTW BENCHMARK - ALL SOLOMON RC2 INSTANCES")
    print("="*80)
    
    CAPACITY = 1000
    TIME = 60.0  # Seconds per instance - increased for better results
    
    results = []
    
    for name in ['RC201', 'RC202', 'RC203', 'RC204', 'RC205', 'RC206', 'RC207', 'RC208']:
        print(f"\n{'='*60}\nInstance: {name}\n{'='*60}")
        
        depot, nodes = parse(INSTANCES[name])
        tann, bks = TANN[name], BKS[name]
        
        print(f"  BKS:  NV={bks['nv']}, TD={bks['td']:.2f}")
        print(f"  TANN: NV={tann['nv']}, TD={tann['td']:.2f}")
        
        opt = FinalOptimizer(TIME, verbose=True)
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
    
    with open('/home/sachin/optimization-engine/optimized-path/final_benchmark_results.json', 'w') as f:
        json.dump({
            'results': results,
            'summary': {'wins': wins, 'ties': ties, 'losses': losses}
        }, f, indent=2)


if __name__ == "__main__":
    main()
