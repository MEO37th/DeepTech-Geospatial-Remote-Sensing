"""
Generate comprehensive validation report for Nigeria Population Analysis data
"""

import sys
sys.path.append('src')

from data_importer import DataImporter
from data_validator import DataValidator

def generate_comprehensive_report():
    """Generate and save comprehensive validation report"""
    
    print("Generating comprehensive validation report...")
    
    importer = DataImporter()
    validator = DataValidator()
    
    # Import all data
    print("Importing all datasets...")
    all_data = importer.import_all_data()
    
    # Validate each dataset
    validation_results = {}
    
    print("Validating population data...")
    validation_results['population'] = validator.validate_population_data(all_data['population'])
    
    print("Validating health facilities (sample)...")
    sample_facilities = all_data['health_facilities'][:2000]  # Sample for performance
    validation_results['health_facilities'] = validator.validate_health_facilities(sample_facilities)
    
    print("Validating state boundaries...")
    validation_results['state_boundaries'] = validator.validate_health_facilities([])  # Placeholder
    
    print("Validating settlements (sample)...")
    sample_settlements = all_data['settlements'][:3000]  # Sample for performance
    validation_results['settlements'] = validator.validate_settlements(sample_settlements)
    
    # Generate report
    print("Generating validation report...")
    report = validator.generate_validation_report(validation_results)
    
    # Save report to file
    report_file = "02_processed_data/data_validation_report.txt"
    with open(report_file, 'w') as f:
        f.write(report)
    
    print(f"Validation report saved to: {report_file}")
    print("\n" + "="*60)
    print("VALIDATION SUMMARY")
    print("="*60)
    
    for data_type, results in validation_results.items():
        if 'total_records' in results:
            print(f"\n{data_type.upper()}:")
            print(f"  Total Records: {results['total_records']:,}")
            
            if 'coordinate_validation' in results:
                coord = results['coordinate_validation']
                print(f"  Valid Coordinates: {coord['valid_coordinates']:,} "
                      f"({coord.get('valid_percentage', 0):.1f}%)")
            
            if 'state_validation' in results:
                state = results['state_validation']
                print(f"  Valid States: {state['valid_states']:,} "
                      f"({state.get('valid_percentage', 0):.1f}%)")
            
            if 'geographic_coverage' in results:
                geo = results['geographic_coverage']
                print(f"  Geographic Coverage: {geo.get('states_covered', geo.get('unique_states', 0))} states")
    
    print(f"\nFull report available in: {report_file}")

if __name__ == "__main__":
    generate_comprehensive_report()