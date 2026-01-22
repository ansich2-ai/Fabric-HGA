#!/usr/bin/env python3
"""
Genetic Algorithm for Vehicle Routing Problem (VRP)
Optimizes vehicle routes to minimize total distance and travel time
"""

import json
import random
import math
from typing import List, Dict, Tuple
from datetime import datetime
import copy


class Location:
    """Represents a location with coordinates"""
    
    def __init__(self, name: str, latitude: float, longitude: float):
        self.name = name
        self.latitude = latitude
        self.longitude = longitude
    
    def distance_to(self, other: 'Location') -> float:
        """Calculate Haversine distance between two locations in kilometers"""
        R = 6371  # Earth's radius in kilometers
        
        lat1, lon1 = math.radians(self.latitude), math.radians(self.longitude)
        lat2, lon2 = math.radians(other.latitude), math.radians(other.longitude)
        
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        
        a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
        c = 2 * math.asin(math.sqrt(a))
        
        return R * c
    
    def __repr__(self):
        return f"Location({self.name})"


class Route:
    """Represents a route with multiple stops"""
    
    def __init__(self, request_id: str, locations: List[Location]):
        self.request_id = request_id
        self.locations = locations
        self.total_distance = 0
        self.calculate_distance()
    
    def calculate_distance(self):
        """Calculate total distance of the route"""
        self.total_distance = 0
        for i in range(len(self.locations) - 1):
            self.total_distance += self.locations[i].distance_to(self.locations[i + 1])
    
    def __repr__(self):
        route_str = " → ".join([loc.name for loc in self.locations])
        return f"Route({self.request_id}): {route_str} ({self.total_distance:.2f} km)"


class Chromosome:
    """Represents a solution (set of routes) in the genetic algorithm"""
    
    def __init__(self, routes: List[Route]):
        self.routes = routes
        self.fitness = 0
        self.total_distance = 0
        self.calculate_fitness()
    
    def calculate_fitness(self):
        """Calculate fitness (lower distance = higher fitness)"""
        self.total_distance = sum(route.total_distance for route in self.routes)
        # Fitness is inverse of total distance (to maximize fitness)
        self.fitness = 1000.0 / (self.total_distance + 1) if self.total_distance > 0 else 0
    
    def __repr__(self):
        return f"Chromosome(routes={len(self.routes)}, distance={self.total_distance:.2f}km, fitness={self.fitness:.4f})"


class GeneticAlgorithmVRP:
    """Genetic Algorithm solver for Vehicle Routing Problem"""
    
    def __init__(self, population_size=50, generations=100, mutation_rate=0.15, 
                 crossover_rate=0.8, elite_size=5):
        self.population_size = population_size
        self.generations = generations
        self.mutation_rate = mutation_rate
        self.crossover_rate = crossover_rate
        self.elite_size = elite_size
        
        self.locations_db: Dict[str, Location] = self._initialize_locations()
        self.best_solution = None
        self.evolution_history = []
    
    def _initialize_locations(self) -> Dict[str, Location]:
        """Initialize location database with coordinates"""
        return {
            "Mumbai": Location("Mumbai", 19.0760, 72.8777),
            "Delhi": Location("Delhi", 28.7041, 77.1025),
            "Pune": Location("Pune", 18.5204, 73.8567),
            "Bangalore": Location("Bangalore", 12.9716, 77.5946),
            "Surat": Location("Surat", 21.1702, 72.8311),
            "Ahmedabad": Location("Ahmedabad", 23.0225, 72.5714),
            "Kolkata": Location("Kolkata", 22.5726, 88.3639),
            "Chennai": Location("Chennai", 13.0827, 80.2707),
            "Hyderabad": Location("Hyderabad", 17.3850, 78.4867),
            "Jaipur": Location("Jaipur", 26.9124, 75.7873),
            "Lucknow": Location("Lucknow", 26.8467, 80.9462),
            "Indore": Location("Indore", 22.7196, 75.8577),
            "Nagpur": Location("Nagpur", 21.1458, 79.0882),
            "Vadodara": Location("Vadodara", 22.3072, 73.1812),
        }
    
    def add_location(self, name: str, latitude: float, longitude: float):
        """Add a new location to the database"""
        self.locations_db[name] = Location(name, latitude, longitude)
        print(f"Added location: {name} ({latitude}, {longitude})")
    
    def load_movements_from_file(self, json_file_path: str) -> List[Dict]:
        """Load feasible movements from movements_feasible.json file"""
        try:
            with open(json_file_path, 'r') as f:
                data = json.load(f)
            
            movements = data.get('movements', [])
            print(f"\n✓ Loaded {len(movements)} feasible movements from: {json_file_path}")
            print(f"  Timestamp: {data.get('timestamp', 'N/A')}")
            print(f"  Total Count: {data.get('total_count', 0)}")
            
            return movements
        except FileNotFoundError:
            print(f"✗ Error: File not found - {json_file_path}")
            return []
        except json.JSONDecodeError:
            print(f"✗ Error: Invalid JSON format in {json_file_path}")
            return []
    
    def consolidate_routes_into_convoys(self, routes: List[Route]) -> List[Dict]:
        """
        Consolidate multiple routes with same source-destination into single convoy movements
        Returns list of convoy movements with combined vehicle requirements
        """
        # Group routes by source-destination pair
        route_groups = {}
        
        for route in routes:
            if len(route.locations) == 2:  # Only consolidate direct routes
                key = f"{route.locations[0].name}→{route.locations[1].name}"
                
                if key not in route_groups:
                    route_groups[key] = {
                        'source': route.locations[0],
                        'destination': route.locations[1],
                        'request_ids': [],
                        'total_distance': route.total_distance
                    }
                
                route_groups[key]['request_ids'].append(route.request_id)
        
        # Create convoy movements
        convoys = []
        convoy_id = 1
        
        for route_key, group_data in route_groups.items():
            if len(group_data['request_ids']) > 1:
                # Multiple requests on same route - create convoy
                convoy = {
                    'convoy_id': f"CONVOY_{convoy_id:03d}",
                    'type': 'CONVOY',
                    'source': group_data['source'].name,
                    'destination': group_data['destination'].name,
                    'distance_km': round(group_data['total_distance'], 2),
                    'request_ids': group_data['request_ids'],
                    'num_requests': len(group_data['request_ids']),
                    'description': f"Consolidated {len(group_data['request_ids'])} movements on same route"
                }
                convoys.append(convoy)
                convoy_id += 1
            else:
                # Single request - keep as individual movement
                convoy = {
                    'convoy_id': f"SINGLE_{convoy_id:03d}",
                    'type': 'SINGLE',
                    'source': group_data['source'].name,
                    'destination': group_data['destination'].name,
                    'distance_km': round(group_data['total_distance'], 2),
                    'request_ids': group_data['request_ids'],
                    'num_requests': 1,
                    'description': 'Individual movement'
                }
                convoys.append(convoy)
                convoy_id += 1
        
        return convoys
    
    def create_route_from_request(self, request: Dict) -> Route:
        """Create a Route object from a request dictionary"""
        source_name = request['source']
        dest_name = request['destination']
        
        if source_name not in self.locations_db or dest_name not in self.locations_db:
            raise ValueError(f"Location not found: {source_name} or {dest_name}")
        
        source = self.locations_db[source_name]
        destination = self.locations_db[dest_name]
        
        return Route(request['id'], [source, destination])
    
    def create_initial_population(self, routes: List[Route]) -> List[Chromosome]:
        """Create initial population with random route orders"""
        population = []
        
        for _ in range(self.population_size):
            # Create a random permutation of routes
            shuffled_routes = copy.deepcopy(routes)
            random.shuffle(shuffled_routes)
            
            # For each route, randomly decide if we should add intermediate stops
            for route in shuffled_routes:
                if random.random() < 0.3:  # 30% chance to add intermediate stop
                    self._add_intermediate_stop(route)
            
            chromosome = Chromosome(shuffled_routes)
            population.append(chromosome)
        
        return population
    
    def _add_intermediate_stop(self, route: Route):
        """Add an intermediate stop to a route (for optimization)"""
        if len(route.locations) == 2:
            # Find a location that's roughly between source and destination
            source, dest = route.locations[0], route.locations[1]
            
            available_stops = [loc for loc in self.locations_db.values() 
                             if loc.name not in [source.name, dest.name]]
            
            if available_stops:
                # Add a random intermediate stop
                intermediate = random.choice(available_stops)
                route.locations.insert(1, intermediate)
                route.calculate_distance()
    
    def selection(self, population: List[Chromosome]) -> List[Chromosome]:
        """Select parents using tournament selection"""
        selected = []
        
        for _ in range(len(population)):
            # Tournament selection
            tournament = random.sample(population, min(5, len(population)))
            winner = max(tournament, key=lambda x: x.fitness)
            selected.append(winner)
        
        return selected
    
    def crossover(self, parent1: Chromosome, parent2: Chromosome) -> Tuple[Chromosome, Chromosome]:
        """Perform order crossover on two parents"""
        if random.random() > self.crossover_rate:
            return copy.deepcopy(parent1), copy.deepcopy(parent2)
        
        # Order crossover for route sequences
        size = min(len(parent1.routes), len(parent2.routes))
        
        if size < 2:
            return copy.deepcopy(parent1), copy.deepcopy(parent2)
        
        point1, point2 = sorted(random.sample(range(size), 2))
        
        child1_routes = copy.deepcopy(parent1.routes[:point1] + parent2.routes[point1:point2] + parent1.routes[point2:])
        child2_routes = copy.deepcopy(parent2.routes[:point1] + parent1.routes[point1:point2] + parent2.routes[point2:])
        
        return Chromosome(child1_routes), Chromosome(child2_routes)
    
    def mutate(self, chromosome: Chromosome):
        """Mutate a chromosome by swapping routes or modifying intermediate stops"""
        if random.random() < self.mutation_rate:
            if len(chromosome.routes) > 1:
                # Swap two routes
                idx1, idx2 = random.sample(range(len(chromosome.routes)), 2)
                chromosome.routes[idx1], chromosome.routes[idx2] = chromosome.routes[idx2], chromosome.routes[idx1]
        
        # Mutation: modify intermediate stops
        if random.random() < self.mutation_rate:
            for route in chromosome.routes:
                if len(route.locations) > 2:
                    # Remove an intermediate stop
                    if random.random() < 0.5:
                        route.locations.pop(random.randint(1, len(route.locations) - 2))
                        route.calculate_distance()
                else:
                    # Add an intermediate stop
                    if random.random() < 0.3:
                        self._add_intermediate_stop(route)
        
        chromosome.calculate_fitness()
    
    def optimize(self, routes: List[Route], verbose=True) -> Chromosome:
        """Run the genetic algorithm optimization"""
        if verbose:
            print("\n" + "="*70)
            print("GENETIC ALGORITHM - VEHICLE ROUTING OPTIMIZATION")
            print("="*70)
            print(f"Population Size: {self.population_size}")
            print(f"Generations: {self.generations}")
            print(f"Mutation Rate: {self.mutation_rate}")
            print(f"Crossover Rate: {self.crossover_rate}")
            print(f"Elite Size: {self.elite_size}")
            print(f"Routes to Optimize: {len(routes)}")
            print("="*70 + "\n")
        
        # Create initial population
        population = self.create_initial_population(routes)
        
        best_fitness_history = []
        avg_fitness_history = []
        
        for generation in range(self.generations):
            # Sort population by fitness
            population.sort(key=lambda x: x.fitness, reverse=True)
            
            # Track best solution
            if self.best_solution is None or population[0].fitness > self.best_solution.fitness:
                self.best_solution = copy.deepcopy(population[0])
            
            # Track evolution
            best_fitness = population[0].fitness
            avg_fitness = sum(c.fitness for c in population) / len(population)
            best_fitness_history.append(best_fitness)
            avg_fitness_history.append(avg_fitness)
            
            if verbose and (generation % 10 == 0 or generation == self.generations - 1):
                print(f"Generation {generation:3d}: Best Distance = {population[0].total_distance:7.2f} km, "
                      f"Avg Fitness = {avg_fitness:.4f}")
            
            # Create next generation
            new_population = []
            
            # Elitism: keep best solutions
            new_population.extend(population[:self.elite_size])
            
            # Selection and crossover
            selected = self.selection(population)
            
            for i in range(0, len(selected) - 1, 2):
                parent1, parent2 = selected[i], selected[i + 1]
                child1, child2 = self.crossover(parent1, parent2)
                
                self.mutate(child1)
                self.mutate(child2)
                
                new_population.extend([child1, child2])
            
            population = new_population[:self.population_size]
        
        self.evolution_history = {
            'best_fitness': best_fitness_history,
            'avg_fitness': avg_fitness_history
        }
        
        if verbose:
            print("\n" + "="*70)
            print("OPTIMIZATION COMPLETE")
            print("="*70)
            print(f"Best Solution Distance: {self.best_solution.total_distance:.2f} km")
            print(f"Best Fitness: {self.best_solution.fitness:.4f}")
            print("="*70 + "\n")
        
        return self.best_solution
    
    def print_solution(self, solution: Chromosome):
        """Print detailed solution"""
        print("\n" + "="*70)
        print("OPTIMIZED VEHICLE ROUTES")
        print("="*70)
        print(f"Total Distance: {solution.total_distance:.2f} km")
        print(f"Number of Routes: {len(solution.routes)}")
        print("-"*70)
        
        for idx, route in enumerate(solution.routes, 1):
            print(f"\n{idx}. {route}")
            print(f"   Stops: {' → '.join([loc.name for loc in route.locations])}")
            print(f"   Distance: {route.total_distance:.2f} km")
        
        print("\n" + "="*70 + "\n")
    
    def print_convoy_summary(self, convoys: List[Dict]):
        """Print convoy consolidation summary"""
        print("\n" + "="*70)
        print("CONVOY CONSOLIDATION SUMMARY")
        print("="*70)
        
        total_movements = sum(c['num_requests'] for c in convoys)
        convoy_movements = [c for c in convoys if c['type'] == 'CONVOY']
        single_movements = [c for c in convoys if c['type'] == 'SINGLE']
        
        print(f"Total Original Movements: {total_movements}")
        print(f"Consolidated into: {len(convoys)} movements")
        print(f"  - Convoy Movements: {len(convoy_movements)}")
        print(f"  - Single Movements: {len(single_movements)}")
        
        if convoy_movements:
            saved_movements = sum(c['num_requests'] - 1 for c in convoy_movements)
            print(f"Movement Reduction: {saved_movements} movements saved")
            print(f"Efficiency Gain: {round(saved_movements / total_movements * 100, 2)}%")
        
        print("-"*70)
        
        for convoy in convoys:
            if convoy['type'] == 'CONVOY':
                print(f"\n{convoy['convoy_id']} [CONVOY]")
                print(f"  Route: {convoy['source']} → {convoy['destination']}")
                print(f"  Distance: {convoy['distance_km']} km")
                print(f"  Consolidated Requests: {convoy['num_requests']}")
                print(f"  Request IDs: {', '.join(convoy['request_ids'])}")
                print(f"  {convoy['description']}")
        
        print("\n" + "="*70 + "\n")
    
    def calculate_optimization_savings(self, initial_routes: List[Route], optimized_solution: Chromosome, convoys: List[Dict]) -> Dict:
        """Calculate distance and movement savings from optimization"""
        # Calculate initial total distance
        initial_distance = sum(route.total_distance for route in initial_routes)
        optimized_distance = optimized_solution.total_distance
        distance_saved = initial_distance - optimized_distance
        distance_saved_percent = (distance_saved / initial_distance * 100) if initial_distance > 0 else 0
        
        # Calculate movement savings from convoy consolidation
        total_original_movements = len(initial_routes)
        convoy_movements = [c for c in convoys if c['type'] == 'CONVOY']
        movements_saved = sum(c['num_requests'] - 1 for c in convoy_movements)
        final_movements = len(convoys)
        movements_saved_percent = (movements_saved / total_original_movements * 100) if total_original_movements > 0 else 0
        
        savings = {
            "initial_distance_km": round(initial_distance, 2),
            "optimized_distance_km": round(optimized_distance, 2),
            "distance_saved_km": round(distance_saved, 2),
            "distance_saved_percent": round(distance_saved_percent, 2),
            "initial_movements": total_original_movements,
            "final_movements": final_movements,
            "movements_saved": movements_saved,
            "movements_saved_percent": round(movements_saved_percent, 2)
        }
        
        return savings
    
    def print_optimization_savings(self, savings: Dict):
        """Print optimization savings summary"""
        print("\n" + "="*70)
        print("OPTIMIZATION SAVINGS SUMMARY")
        print("="*70)
        
        print("\n📊 DISTANCE OPTIMIZATION:")
        print(f"  Initial Total Distance:    {savings['initial_distance_km']:>10.2f} km")
        print(f"  Optimized Total Distance:  {savings['optimized_distance_km']:>10.2f} km")
        print(f"  Distance Saved:            {savings['distance_saved_km']:>10.2f} km")
        print(f"  Distance Reduction:        {savings['distance_saved_percent']:>10.2f}%")
        
        print("\n🚛 MOVEMENT CONSOLIDATION:")
        print(f"  Initial Movements:         {savings['initial_movements']:>10}")
        print(f"  Final Movements (Convoys): {savings['final_movements']:>10}")
        print(f"  Movements Saved:           {savings['movements_saved']:>10}")
        print(f"  Movement Reduction:        {savings['movements_saved_percent']:>10.2f}%")
        
        print("\n💰 OVERALL EFFICIENCY GAINS:")
        total_efficiency = (savings['distance_saved_percent'] + savings['movements_saved_percent']) / 2
        print(f"  Combined Efficiency Gain:  {total_efficiency:>10.2f}%")
        
        print("\n" + "="*70 + "\n")
    
    def save_solution(self, solution: Chromosome, output_file: str, convoys: List[Dict] = None, savings: Dict = None):
        """Save optimized solution to JSON file with convoy information and savings"""
        output_data = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "total_distance_km": round(solution.total_distance, 2),
            "total_routes": len(solution.routes),
            "fitness_score": round(solution.fitness, 4),
            "optimized_routes": []
        }
        
        # Add optimization savings if available
        if savings:
            output_data["optimization_savings"] = savings
        
        # Add convoy consolidation data if available
        if convoys:
            convoy_movements = [c for c in convoys if c['type'] == 'CONVOY']
            single_movements = [c for c in convoys if c['type'] == 'SINGLE']
            saved_movements = sum(c['num_requests'] - 1 for c in convoy_movements)
            
            output_data["convoy_consolidation"] = {
                "total_convoys": len(convoys),
                "convoy_movements": len(convoy_movements),
                "single_movements": len(single_movements),
                "movements_saved": saved_movements,
                "efficiency_gain_percent": round(saved_movements / len(solution.routes) * 100, 2) if solution.routes else 0,
                "convoys": convoys
            }
        
        for idx, route in enumerate(solution.routes, 1):
            route_data = {
                "route_number": idx,
                "request_id": route.request_id,
                "stops": [loc.name for loc in route.locations],
                "distance_km": round(route.total_distance, 2),
                "source": route.locations[0].name,
                "destination": route.locations[-1].name,
                "intermediate_stops": [loc.name for loc in route.locations[1:-1]] if len(route.locations) > 2 else []
            }
            output_data["optimized_routes"].append(route_data)
        
        with open(output_file, 'w') as f:
            json.dump(output_data, f, indent=4)
        
        print(f"✓ Optimized solution saved to: {output_file}")


def main():
    """Example usage of Genetic Algorithm VRP"""
    
    # Initialize GA
    ga = GeneticAlgorithmVRP(
        population_size=100,
        generations=150,
        mutation_rate=0.15,
        crossover_rate=0.8,
        elite_size=10
    )
    
    # Load feasible movements from resource checker output
    movements_file = "/home/sachin/optimization-engine/resource-available/movements_feasible.json"
    feasible_movements = ga.load_movements_from_file(movements_file)
    
    if not feasible_movements:
        print("\n⚠ No feasible movements found. Using example data instead.\n")
        # Fallback to example transportation requests
        requests = [
            {"id": "REQ001", "source": "Mumbai", "destination": "Delhi"},
            {"id": "REQ002", "source": "Pune", "destination": "Bangalore"},
            {"id": "REQ004", "source": "Delhi", "destination": "Jaipur"},
            {"id": "REQ005", "source": "Mumbai", "destination": "Pune"},
            {"id": "REQ006", "source": "Kolkata", "destination": "Chennai"},
            {"id": "REQ007", "source": "Ahmedabad", "destination": "Indore"},
            {"id": "REQ008", "source": "Hyderabad", "destination": "Bangalore"},
        ]
    else:
        print(f"\n✓ Using {len(feasible_movements)} feasible movements for optimization\n")
        requests = feasible_movements
    
    # Create routes from requests
    routes = [ga.create_route_from_request(req) for req in requests]
    
    print("\nINITIAL ROUTES:")
    print("-"*70)
    for route in routes:
        print(route)
    
    # Run optimization
    best_solution = ga.optimize(routes, verbose=True)
    
    # Print optimized solution
    ga.print_solution(best_solution)
    
    # Consolidate routes into convoys
    print("\n" + "="*70)
    print("ANALYZING ROUTE CONSOLIDATION OPPORTUNITIES...")
    print("="*70)
    convoys = ga.consolidate_routes_into_convoys(best_solution.routes)
    ga.print_convoy_summary(convoys)
    
    # Calculate and print optimization savings
    savings = ga.calculate_optimization_savings(routes, best_solution, convoys)
    ga.print_optimization_savings(savings)
    
    # Save to file with convoy information and savings
    output_file = "/home/sachin/optimization-engine/optimized-path/optimized_routes.json"
    ga.save_solution(best_solution, output_file, convoys, savings)


if __name__ == "__main__":
    main()
