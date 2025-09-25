"""
Unit tests for DataValidator class
"""

import pytest
import pandas as pd
import numpy as np
from pathlib import Path
import sys
from datetime import datetime

# Add src to path for testing
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from data_validator import DataValidator
from models import GeoPoDe_PopulationRecord, GRID3_HealthFacility, GRID3_Settlement


class TestDataValidator:
    """Test DataValidator functionality"""
    
    def setup_method(self):
        """Setup test environment before each test"""
        self.validator = DataValidator()
    
    def test_validator_initialization(self):
        """Test that DataValidator initializes correctly"""
        assert self.validator is not None
        assert self.validator.logger is not None
        assert hasattr(self.validator, 'NIGERIA_BOUNDS')
        assert hasattr(self.validator, 'VALID_STATES')
    
    def test_nigeria_bounds(self):
        """Test Nigeria bounding box constants"""
        bounds = self.validator.NIGERIA_BOUNDS
        assert bounds['min_lat'] == 4.0
        assert bounds['max_lat'] == 14.0
        assert bounds['min_lon'] == 2.5
        assert bounds['max_lon'] == 15.0
    
    def test_valid_states(self):
        """Test valid Nigerian states dictionary"""
        states = self.validator.VALID_STATES
        assert len(states) == 37  # 36 states + FCT
        assert 'LA' in states
        assert states['LA'] == 'Lagos'
        assert 'FC' in states  # FCT
    
    def test_coordinate_validation_valid_coords(self):
        """Test coordinate validation with valid Nigerian coordinates"""
        df = pd.DataFrame({
            'lat': [6.5244, 9.0579, 12.0000],  # Lagos, Abuja, Northern Nigeria
            'lon': [3.3792, 7.4951, 8.5000]
        })
        
        results = self.validator.validate_coordinates(df, 'lat', 'lon')
        
        assert results['total_records'] == 3
        assert results['valid_coordinates'] == 3
        assert results['invalid_coordinates'] == 0
        assert results['missing_coordinates'] == 0
        assert results['out_of_bounds'] == 0
        assert results['valid_percentage'] == 100.0
    
    def test_coordinate_validation_invalid_coords(self):
        """Test coordinate validation with invalid coordinates"""
        df = pd.DataFrame({
            'lat': [0.0, 25.0, None, 6.5244],  # Zero, out of bounds, missing, valid
            'lon': [0.0, 50.0, None, 3.3792]
        })
        
        results = self.validator.validate_coordinates(df, 'lat', 'lon')
        
        assert results['total_records'] == 4
        assert results['valid_coordinates'] == 1  # Only the last one is valid
        assert results['missing_coordinates'] == 2  # Zero coordinates and None
        assert results['out_of_bounds'] == 1  # The 25.0, 50.0 coordinate
    
    def test_coordinate_validation_missing_columns(self):
        """Test coordinate validation with missing columns"""
        df = pd.DataFrame({
            'other_col': [1, 2, 3]
        })
        
        results = self.validator.validate_coordinates(df, 'lat', 'lon')
        
        assert len(results['issues']) >= 2  # Should have issues for missing columns
        assert any('Latitude column' in issue for issue in results['issues'])
        assert any('Longitude column' in issue for issue in results['issues'])
    
    def test_required_fields_validation_complete(self):
        """Test required fields validation with complete data"""
        df = pd.DataFrame({
            'name': ['A', 'B', 'C'],
            'value': [1, 2, 3],
            'category': ['X', 'Y', 'Z']
        })
        
        results = self.validator.validate_required_fields(df, ['name', 'value', 'category'])
        
        assert results['total_records'] == 3
        assert len(results['missing_fields']) == 0
        assert all(count == 0 for count in results['null_counts'].values())
        assert all(pct == 100.0 for pct in results['completeness_percentage'].values())
    
    def test_required_fields_validation_incomplete(self):
        """Test required fields validation with missing/null data"""
        df = pd.DataFrame({
            'name': ['A', '', None],  # One empty, one null
            'value': [1, 2, 3],
            # 'category' column is missing entirely
        })
        
        results = self.validator.validate_required_fields(df, ['name', 'value', 'category'])
        
        assert results['total_records'] == 3
        assert 'category' in results['missing_fields']
        assert results['null_counts']['name'] == 2  # Empty string + None
        assert results['completeness_percentage']['name'] < 100.0
    
    def test_data_types_validation(self):
        """Test data type validation"""
        df = pd.DataFrame({
            'int_col': [1, 2, 3],
            'float_col': [1.1, 2.2, 3.3],
            'str_col': ['a', 'b', 'c'],
            'mixed_col': [1, 'text', 3.14]  # Mixed types
        })
        
        type_mapping = {
            'int_col': int,
            'float_col': float,
            'str_col': str,
            'mixed_col': int  # This should have conversion errors
        }
        
        results = self.validator.validate_data_types(df, type_mapping)
        
        assert results['total_fields'] == 4
        assert results['correct_types'] >= 3  # First three should be correct
        assert 'mixed_col' in results.get('conversion_errors', {})
    
    def test_state_names_validation_valid(self):
        """Test state name validation with valid Nigerian states"""
        df = pd.DataFrame({
            'state': ['Lagos', 'Kano', 'Ogun', 'Rivers', 'FCT']
        })
        
        results = self.validator.validate_state_names(df, 'state')
        
        assert results['total_records'] == 5
        assert results['valid_states'] == 5
        assert results['invalid_states'] == 0
        assert len(results['unknown_states']) == 0
        assert results['valid_percentage'] == 100.0
    
    def test_state_names_validation_invalid(self):
        """Test state name validation with invalid states"""
        df = pd.DataFrame({
            'state': ['Lagos', 'Invalid State', 'Kano', 'Another Invalid', 'Ogun']
        })
        
        results = self.validator.validate_state_names(df, 'state')
        
        assert results['total_records'] == 5
        assert results['valid_states'] == 3  # Lagos, Kano, Ogun
        assert results['invalid_states'] == 2  # Two invalid states
        assert len(results['unknown_states']) == 2
        assert 'Invalid State' in results['unknown_states']
    
    def test_population_data_validation(self):
        """Test population data validation"""
        population_records = [
            GeoPoDe_PopulationRecord(
                location_id="TEST001",
                state="Lagos",
                lga="Lagos Island",
                population_total=100000,
                latitude=6.4541,
                longitude=3.3947
            ),
            GeoPoDe_PopulationRecord(
                location_id="TEST002",
                state="Kano",
                lga="Kano Municipal",
                population_total=200000,
                latitude=12.0022,
                longitude=8.5919
            )
        ]
        
        results = self.validator.validate_population_data(population_records)
        
        assert results['total_records'] == 2
        assert 'coordinate_validation' in results
        assert 'state_validation' in results
        assert 'population_stats' in results
        assert 'geographic_coverage' in results
        
        # Check population statistics
        stats = results['population_stats']
        assert stats['total_population'] == 300000
        assert stats['min_population'] == 100000
        assert stats['max_population'] == 200000
        
        # Check geographic coverage
        geo = results['geographic_coverage']
        assert geo['unique_states'] == 2
        assert geo['unique_lgas'] == 2
    
    def test_health_facilities_validation(self):
        """Test health facility data validation"""
        facility_records = [
            GRID3_HealthFacility(
                objectid=1,
                globalid="test-guid-1",
                nhfr_uid="12345",
                nhfr_facility_code="TEST/001",
                state="Lagos",
                lga="Lagos Island",
                facility_name="Test Hospital",
                facility_level="Secondary",
                ownership="Public",
                latitude=6.4541,
                longitude=3.3947
            ),
            GRID3_HealthFacility(
                objectid=2,
                globalid="test-guid-2",
                nhfr_uid="12346",
                nhfr_facility_code="TEST/002",
                state="Kano",
                lga="Kano Municipal",
                facility_name="Test Clinic",
                facility_level="Primary",
                ownership="Private",
                latitude=12.0022,
                longitude=8.5919
            )
        ]
        
        results = self.validator.validate_health_facilities(facility_records)
        
        assert results['total_records'] == 2
        assert 'coordinate_validation' in results
        assert 'state_validation' in results
        assert 'field_validation' in results
        assert 'facility_stats' in results
        assert 'geographic_coverage' in results
        
        # Check facility statistics
        stats = results['facility_stats']
        assert 'facility_types' in stats
        assert 'ownership_types' in stats
        assert stats['facility_types']['Secondary'] == 1
        assert stats['facility_types']['Primary'] == 1
    
    def test_settlements_validation(self):
        """Test settlement data validation"""
        settlement_records = [
            GRID3_Settlement(
                settlement_id="SETTLEMENT_001",
                name="Test Settlement 1",
                settlement_type="Urban",
                state="Lagos",
                lga="Lagos Island",
                population_estimate=5000,
                latitude=6.4541,
                longitude=3.3947
            ),
            GRID3_Settlement(
                settlement_id="SETTLEMENT_002",
                name="Test Settlement 2",
                settlement_type="Rural",
                state="Kano",
                lga="Kano Municipal",
                population_estimate=2000,
                latitude=12.0022,
                longitude=8.5919
            )
        ]
        
        results = self.validator.validate_settlements(settlement_records)
        
        assert results['total_records'] == 2
        assert 'coordinate_validation' in results
        assert 'state_validation' in results
        assert 'settlement_stats' in results
        assert 'geographic_coverage' in results
        
        # Check geographic coverage
        geo = results['geographic_coverage']
        assert geo['states_covered'] == 2
        assert geo['lgas_covered'] == 2
    
    def test_validation_report_generation(self):
        """Test validation report generation"""
        sample_results = {
            'population': {
                'total_records': 100,
                'coordinate_validation': {
                    'valid_coordinates': 95,
                    'valid_percentage': 95.0,
                    'out_of_bounds': 2
                },
                'state_validation': {
                    'valid_states': 98,
                    'valid_percentage': 98.0
                },
                'geographic_coverage': {
                    'states_covered': 10,
                    'lgas_covered': 25
                },
                'issues': ['Sample issue 1', 'Sample issue 2']
            }
        }
        
        report = self.validator.generate_validation_report(sample_results)
        
        assert isinstance(report, str)
        assert 'DATA VALIDATION REPORT' in report
        assert 'POPULATION VALIDATION' in report
        assert 'Total Records: 100' in report
        assert 'Valid Coordinates: 95 (95.0%)' in report
        assert 'Geographic Coverage: 10 states, 25 LGAs' in report
        assert 'Sample issue 1' in report


class TestDataValidatorEdgeCases:
    """Test edge cases and error handling"""
    
    def setup_method(self):
        """Setup test environment"""
        self.validator = DataValidator()
    
    def test_empty_dataframe_validation(self):
        """Test validation with empty DataFrame"""
        empty_df = pd.DataFrame()
        
        results = self.validator.validate_coordinates(empty_df, 'lat', 'lon')
        assert results['total_records'] == 0
        assert len(results['issues']) > 0
    
    def test_validation_with_all_null_data(self):
        """Test validation with all null data"""
        null_df = pd.DataFrame({
            'lat': [None, None, None],
            'lon': [None, None, None],
            'state': [None, None, None]
        })
        
        coord_results = self.validator.validate_coordinates(null_df, 'lat', 'lon')
        assert coord_results['missing_coordinates'] == 3
        
        state_results = self.validator.validate_state_names(null_df, 'state')
        assert state_results['valid_states'] == 0
    
    def test_validation_with_empty_lists(self):
        """Test validation methods with empty lists"""
        empty_pop = self.validator.validate_population_data([])
        assert empty_pop['total_records'] == 0
        assert 'No population records to validate' in empty_pop['issues']
        
        empty_facilities = self.validator.validate_health_facilities([])
        assert empty_facilities['total_records'] == 0
        
        empty_settlements = self.validator.validate_settlements([])
        assert empty_settlements['total_records'] == 0


if __name__ == "__main__":
    # Run basic tests
    test_validator = TestDataValidator()
    test_validator.setup_method()
    
    print("Running DataValidator tests...")
    
    try:
        test_validator.test_validator_initialization()
        print("✓ Validator initialization test passed")
        
        test_validator.test_nigeria_bounds()
        print("✓ Nigeria bounds test passed")
        
        test_validator.test_valid_states()
        print("✓ Valid states test passed")
        
        test_validator.test_coordinate_validation_valid_coords()
        print("✓ Valid coordinates test passed")
        
        test_validator.test_coordinate_validation_invalid_coords()
        print("✓ Invalid coordinates test passed")
        
        test_validator.test_required_fields_validation_complete()
        print("✓ Required fields (complete) test passed")
        
        test_validator.test_required_fields_validation_incomplete()
        print("✓ Required fields (incomplete) test passed")
        
        test_validator.test_data_types_validation()
        print("✓ Data types validation test passed")
        
        test_validator.test_state_names_validation_valid()
        print("✓ Valid state names test passed")
        
        test_validator.test_state_names_validation_invalid()
        print("✓ Invalid state names test passed")
        
        test_validator.test_population_data_validation()
        print("✓ Population data validation test passed")
        
        test_validator.test_health_facilities_validation()
        print("✓ Health facilities validation test passed")
        
        test_validator.test_settlements_validation()
        print("✓ Settlements validation test passed")
        
        test_validator.test_validation_report_generation()
        print("✓ Validation report generation test passed")
        
        # Test edge cases
        edge_test = TestDataValidatorEdgeCases()
        edge_test.setup_method()
        
        edge_test.test_empty_dataframe_validation()
        print("✓ Empty DataFrame test passed")
        
        edge_test.test_validation_with_all_null_data()
        print("✓ All null data test passed")
        
        edge_test.test_validation_with_empty_lists()
        print("✓ Empty lists test passed")
        
        print("\nAll DataValidator tests passed! ✅")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        raise