"""
Test DataValidator with real imported data
"""

import sys
sys.path.append('src')

from data_importer import DataImporter
from data_validator import DataValidator

def test_real_data_validation():
    """Test validation with actual imported data"""
    
    print("Initializing importer and validator...")
    importer = DataImporter()
    validator = DataValidator()
    
    # Test health facilities validation
    print("\n1. Testing health facilities validation...")
    facilities = importer.import_grid3_health_facilities()
    print(f"Imported {len(facilities)} health facilities")
    
    if facilities:
        # Take a sample for faster validation
        sample_facilities = facilities[:1000]  # First 1000 facilities
        results = validator.validate_health_facilities(sample_facilities)
        
        print(f"Validation results for {results['total_records']} facilities:")
        print(f"  - States covered: {results['geographic_coverage']['states_covered']}")
        print(f"  - LGAs covered: {results['geographic_coverage']['lgas_covered']}")
        
        coord_val = results['coordinate_validation']
        print(f"  - Valid coordinates: {coord_val['valid_coordinates']}/{coord_val['total_records']} "
              f"({coord_val.get('valid_percentage', 0):.1f}%)")
        
        state_val = results['state_validation']
        print(f"  - Valid states: {state_val['valid_states']}/{state_val['total_records']} "
              f"({state_val.get('valid_percentage', 0):.1f}%)")
    
    # Test population data validation
    print("\n2. Testing population data validation...")
    population = importer.import_geopode_population()
    print(f"Imported {len(population)} population records")
    
    if population:
        results = validator.validate_population_data(population)
        
        print(f"Validation results for {results['total_records']} population records:")
        print(f"  - States covered: {results['geographic_coverage']['unique_states']}")
        print(f"  - LGAs covered: {results['geographic_coverage']['unique_lgas']}")
        print(f"  - Total population: {results['population_stats']['total_population']:,}")
        
        coord_val = results['coordinate_validation']
        print(f"  - Valid coordinates: {coord_val['valid_coordinates']}/{coord_val['total_records']} "
              f"({coord_val.get('valid_percentage', 0):.1f}%)")
    
    # Test settlements validation (sample only due to size)
    print("\n3. Testing settlements validation...")
    settlements = importer.import_grid3_settlements()
    print(f"Imported {len(settlements)} settlement records")
    
    if settlements:
        # Take a small sample for validation
        sample_settlements = settlements[:5000]  # First 5000 settlements
        results = validator.validate_settlements(sample_settlements)
        
        print(f"Validation results for sample of {len(sample_settlements)} settlements:")
        print(f"  - States covered: {results['geographic_coverage']['states_covered']}")
        print(f"  - LGAs covered: {results['geographic_coverage']['lgas_covered']}")
        
        coord_val = results['coordinate_validation']
        print(f"  - Valid coordinates: {coord_val['valid_coordinates']}/{coord_val['total_records']} "
              f"({coord_val.get('valid_percentage', 0):.1f}%)")
    
    print("\nReal data validation test completed!")

if __name__ == "__main__":
    test_real_data_validation()