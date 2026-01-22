#!/usr/bin/env python3
"""
Resource Availability Checker
Checks if sufficient vehicles are available at each location to fulfill transportation requests
"""

import json
from typing import Dict, List, Tuple
from datetime import datetime


class TransportRequest:
    """Represents a transportation request with all 8 attributes from the main ledger"""
    
    def __init__(self, id: str, item_to_send: str, source: str, destination: str,
                 priority: str, last_date_of_despatch: str, status: str, vehicles_required: str):
        self.id = id
        self.item_to_send = item_to_send
        self.source = source
        self.destination = destination
        self.priority = priority
        self.last_date_of_despatch = last_date_of_despatch
        self.status = status
        self.vehicles_required = int(vehicles_required)
    
    def __repr__(self):
        return f"TransportRequest(id={self.id}, source={self.source}, destination={self.destination}, vehicles_required={self.vehicles_required})"


class ResourceChecker:
    """Checks vehicle availability at different locations"""
    
    def __init__(self):
        # Available vehicles at each location (can be updated dynamically)
        self.available_vehicles: Dict[str, int] = {
            "Mumbai": 10,
            "Delhi": 8,
            "Pune": 6,
            "Bangalore": 7,
            "Surat": 5,
            "Ahmedabad": 6,
            "Kolkata": 9,
            "Chennai": 8,
            "Hyderabad": 7,
            "Jaipur": 5
        }
    
    def add_location(self, location: str, vehicles: int):
        """Add or update vehicle count for a location"""
        self.available_vehicles[location] = vehicles
        print(f"Updated {location}: {vehicles} vehicles available")
    
    def check_single_request(self, request: TransportRequest) -> Tuple[bool, str]:
        """
        Check if a single request can be fulfilled with available vehicles
        Returns: (can_fulfill, message)
        """
        source = request.source
        
        if source not in self.available_vehicles:
            return False, f"Location '{source}' not found in available resources"
        
        available = self.available_vehicles[source]
        required = request.vehicles_required
        
        if available >= required:
            return True, f"✓ Request {request.id} can be fulfilled: {required} vehicles required, {available} available at {source}"
        else:
            shortage = required - available
            return False, f"✗ Request {request.id} CANNOT be fulfilled: {required} vehicles required, only {available} available at {source} (shortage: {shortage})"
    
    def check_multiple_requests(self, requests: List[TransportRequest]) -> Dict:
        """
        Check multiple requests and provide summary
        Returns: Dictionary with fulfillment status and details
        """
        results = {
            "total_requests": len(requests),
            "can_fulfill": [],
            "cannot_fulfill": [],
            "location_usage": {},
            "summary": {}
        }
        
        # Track vehicle usage per location
        location_usage = {loc: 0 for loc in self.available_vehicles.keys()}
        
        for request in requests:
            can_fulfill, message = self.check_single_request(request)
            
            if can_fulfill:
                results["can_fulfill"].append({
                    "id": request.id,
                    "source": request.source,
                    "destination": request.destination,
                    "vehicles_required": request.vehicles_required,
                    "message": message
                })
                if request.source in location_usage:
                    location_usage[request.source] += request.vehicles_required
            else:
                results["cannot_fulfill"].append({
                    "id": request.id,
                    "source": request.source,
                    "destination": request.destination,
                    "vehicles_required": request.vehicles_required,
                    "message": message
                })
        
        # Calculate location usage statistics
        for location, used in location_usage.items():
            available = self.available_vehicles.get(location, 0)
            results["location_usage"][location] = {
                "available": available,
                "used": used,
                "remaining": available - used,
                "utilization_percentage": round((used / available * 100), 2) if available > 0 else 0
            }
        
        results["summary"] = {
            "fulfillable": len(results["can_fulfill"]),
            "not_fulfillable": len(results["cannot_fulfill"]),
            "fulfillment_rate": round(len(results["can_fulfill"]) / len(requests) * 100, 2) if requests else 0
        }
        
        return results
    
    def print_availability(self):
        """Print current vehicle availability at all locations"""
        print("\n" + "="*60)
        print("CURRENT VEHICLE AVAILABILITY")
        print("="*60)
        for location, count in sorted(self.available_vehicles.items()):
            print(f"{location:20} : {count:3} vehicles")
        print("="*60 + "\n")
    
    def print_results(self, results: Dict):
        """Pretty print the checking results"""
        print("\n" + "="*60)
        print("RESOURCE AVAILABILITY CHECK RESULTS")
        print("="*60)
        
        print(f"\nTotal Requests Checked: {results['total_requests']}")
        print(f"Fulfillable: {results['summary']['fulfillable']}")
        print(f"Not Fulfillable: {results['summary']['not_fulfillable']}")
        print(f"Fulfillment Rate: {results['summary']['fulfillment_rate']}%")
        
        if results['can_fulfill']:
            print("\n" + "-"*60)
            print("REQUESTS THAT CAN BE FULFILLED:")
            print("-"*60)
            for req in results['can_fulfill']:
                print(f"\nID: {req['id']}")
                print(f"  Route: {req['source']} → {req['destination']}")
                print(f"  Vehicles Required: {req['vehicles_required']}")
                print(f"  {req['message']}")
        
        if results['cannot_fulfill']:
            print("\n" + "-"*60)
            print("REQUESTS THAT CANNOT BE FULFILLED:")
            print("-"*60)
            for req in results['cannot_fulfill']:
                print(f"\nID: {req['id']}")
                print(f"  Route: {req['source']} → {req['destination']}")
                print(f"  Vehicles Required: {req['vehicles_required']}")
                print(f"  {req['message']}")
        
        print("\n" + "-"*60)
        print("LOCATION USAGE STATISTICS:")
        print("-"*60)
        for location, stats in sorted(results['location_usage'].items()):
            if stats['used'] > 0:
                print(f"\n{location}:")
                print(f"  Available: {stats['available']}")
                print(f"  Used: {stats['used']}")
                print(f"  Remaining: {stats['remaining']}")
                print(f"  Utilization: {stats['utilization_percentage']}%")
        
        print("\n" + "="*60 + "\n")
    
    def generate_output_files(self, results: Dict, output_dir: str = "."):
        """
        Generate two separate output files:
        1. movements_feasible.json - Requests that can be fulfilled
        2. movements_not_feasible.json - Requests that cannot be fulfilled
        """
        import os
        
        # Prepare feasible movements data
        feasible_movements = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "total_count": len(results['can_fulfill']),
            "movements": []
        }
        
        for req in results['can_fulfill']:
            feasible_movements["movements"].append({
                "id": req['id'],
                "source": req['source'],
                "destination": req['destination'],
                "vehicles_required": req['vehicles_required'],
                "status": "FEASIBLE",
                "message": req['message']
            })
        
        # Prepare not feasible movements data
        not_feasible_movements = {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "total_count": len(results['cannot_fulfill']),
            "movements": []
        }
        
        for req in results['cannot_fulfill']:
            not_feasible_movements["movements"].append({
                "id": req['id'],
                "source": req['source'],
                "destination": req['destination'],
                "vehicles_required": req['vehicles_required'],
                "status": "NOT_FEASIBLE",
                "message": req['message']
            })
        
        # Write to files
        feasible_file = os.path.join(output_dir, "movements_feasible.json")
        not_feasible_file = os.path.join(output_dir, "movements_not_feasible.json")
        
        with open(feasible_file, 'w') as f:
            json.dump(feasible_movements, f, indent=4)
        
        with open(not_feasible_file, 'w') as f:
            json.dump(not_feasible_movements, f, indent=4)
        
        print(f"\n✓ Generated output files:")
        print(f"  - {feasible_file} ({feasible_movements['total_count']} feasible movements)")
        print(f"  - {not_feasible_file} ({not_feasible_movements['total_count']} not feasible movements)")
        
        return feasible_file, not_feasible_file


def main():
    """Load requests from InputFile and check resource availability"""
    
    # Initialize the resource checker
    checker = ResourceChecker()
    
    # Display current availability
    checker.print_availability()
    
    # Load requests from inputfile.json
    input_file_path = "/home/sachin/optimization-engine/resource-available/inputfile.json"
    
    try:
        with open(input_file_path, 'r') as f:
            input_data = json.load(f)
        
        print(f"Loading requests from: {input_file_path}")
        print(f"InputFile ID: {input_data['inputFileId']}")
        print(f"Generated At: {input_data['generatedAt']}")
        print(f"Total Requests: {input_data['totalRequests']}\n")
        
        # Convert InputFile requests to TransportRequest objects
        requests = []
        for req in input_data['requests']:
            transport_req = TransportRequest(
                id=req['id'],
                item_to_send=req['item'],
                source=req['from'],
                destination=req['to'],
                priority=req['priority'],
                last_date_of_despatch=req['date'],
                status="PENDING",
                vehicles_required=str(req['vehicles'])
            )
            requests.append(transport_req)
        
        # Check all requests
        results = checker.check_multiple_requests(requests)
        
        # Print detailed results
        checker.print_results(results)
        
        # Generate output files
        output_dir = "/home/sachin/optimization-engine/resource-available"
        checker.generate_output_files(results, output_dir)
        
    except FileNotFoundError:
        print(f"Error: InputFile not found at {input_file_path}")
        print("Please ensure the InputFile is generated from the blockchain first.")
    except json.JSONDecodeError:
        print(f"Error: Invalid JSON in {input_file_path}")
    except Exception as e:
        print(f"Error processing InputFile: {e}")


if __name__ == "__main__":
    main()
