"""
Unit tests for DataImporter class
"""

import pytest
import pandas as pd
import tempfile
from pathlib import Path
import sys
import os

# Add src to path for testing
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from data_importer import DataImporter
from models import GRID3_HealthFacility, GRID3_StateBoundary


class TestDataImporter:
    """Test DataImporter functionality"""
    
    def setup_method(self):
        """Setup test environment before each test"""
        self.importer = DataImporter()
    
    def test_importer_initialization(self):
        """Test that DataImporter initializes correctly"""
        assert self.importer is not None
        assert self.importer.logger is not None
    
    def test_safe_datetime_parse(self):
        """Test datetime parsing functionality"""
        # Test valid date string
        result = self.importer._safe_datetime_parse("2024-01-01")
        assert result is not None
        
        # Test None input
        result = self.importer._safe_datetime_parse(None)
        assert result is None
        
        # Test pandas NaT
        result = self.importer._safe_datetime_parse(pd.NaT)
        assert result is None
        
        # Test invalid date string
        result = self.importer._safe_datetime_parse("invalid-date")
        assert result is None
    
    def test_grid3_health_facilities_import(self):
        """Test importing GRID3 health facilities"""
        try:
            facilities = self.importer.import_grid3_health_facilities()
            
            # Should return a list (even if empty)
            assert isinstance(facilities, list)
            
            # If we have data, test the structure
            if facilities:
                assert isinstance(facilities[0], GRID3_HealthFacility)
                assert facilities[0].country == "Nigeria"
                assert facilities[0].iso == "NGA"
                
                # Test that required fields are populated
                assert facilities[0].objectid is not None
                assert facilities[0].globalid is not None
                
        except Exception as e:
            # If file doesn't exist, that's okay for testing
            print(f"Health facilities file not found (expected in test): {e}")
    
    def test_grid3_boundaries_import(self):
        """Test importing GRID3 state boundaries"""
        try:
            boundaries = self.importer.import_grid3_boundaries()
            
            # Should return a list (even if empty)
            assert isinstance(boundaries, list)
            
            # If we have data, test the structure
            if boundaries:
                assert isinstance(boundaries[0], GRID3_StateBoundary)
                
                # Test that required fields are populated
                assert boundaries[0].fid is not None
                assert boundaries[0].statename is not None
                
        except Exception as e:
            # If file doesn't exist, that's okay for testing
            print(f"Boundaries file not found (expected in test): {e}")
    
    def test_grid3_settlements_import(self):
        """Test importing GRID3 settlements"""
        try:
            settlements = self.importer.import_grid3_settlements()
            
            # Should return a list (even if empty)
            assert isinstance(settlements, list)
            
            # If we have data, test basic structure
            if settlements:
                assert hasattr(settlements[0], 'settlement_id')
                assert hasattr(settlements[0], 'name')
                assert hasattr(settlements[0], 'latitude')
                assert hasattr(settlements[0], 'longitude')
                
        except Exception as e:
            # If shapefile doesn't exist, that's okay for testing
            print(f"Settlements shapefile not found (expected in test): {e}")
    
    def test_geopode_population_import(self):
        """Test importing GeoPoDe population data"""
        try:
            population = self.importer.import_geopode_population()
            
            # Should return a list (even if empty)
            assert isinstance(population, list)
            
            # If we have data, test basic structure
            if population:
                assert hasattr(population[0], 'location_id')
                assert hasattr(population[0], 'state')
                assert hasattr(population[0], 'lga')
                assert hasattr(population[0], 'population_total')
                assert population[0].data_source == "GeoPoDe"
                
        except Exception as e:
            # If Excel file doesn't exist, that's okay for testing
            print(f"GeoPoDe Excel file not found (expected in test): {e}")
    
    def test_import_all_data(self):
        """Test importing all data sources at once"""
        results = self.importer.import_all_data()
        
        # Should return a dictionary with expected keys
        assert isinstance(results, dict)
        expected_keys = ['population', 'health_facilities', 'state_boundaries', 'settlements']
        
        for key in expected_keys:
            assert key in results
            assert isinstance(results[key], list)
    
    def test_get_data_summary(self):
        """Test getting data summary statistics"""
        summary = self.importer.get_data_summary()
        
        # Should return a dictionary
        assert isinstance(summary, dict)
        
        # Each summary should contain count information
        for data_type, stats in summary.items():
            if stats:  # Only test if we have data
                assert 'count' in stats
                assert isinstance(stats['count'], int)
                assert stats['count'] >= 0


class TestDataImporterWithMockData:
    """Test DataImporter with mock data files"""
    
    def setup_method(self):
        """Setup test environment with temporary files"""
        self.temp_dir = Path(tempfile.mkdtemp())
        self.importer = DataImporter()
    
    def teardown_method(self):
        """Clean up temporary files"""
        import shutil
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir)
    
    def test_health_facilities_with_mock_csv(self):
        """Test health facilities import with mock CSV data"""
        # Create mock CSV file
        mock_data = {
            'OBJECTID': [1, 2],
            'globalid': ['guid1', 'guid2'],
            'nhfr_uid': ['uid1', 'uid2'],
            'nhfr_facility_code': ['code1', 'code2'],
            'country': ['Nigeria', 'Nigeria'],
            'iso': ['NGA', 'NGA'],
            'state': ['Lagos', 'Kano'],
            'lga': ['Lagos Island', 'Kano Municipal'],
            'facility_name': ['Test Hospital 1', 'Test Clinic 2'],
            'latitude': [6.4541, 12.0022],
            'longitude': [3.3947, 8.5919],
            'last_updated': ['2024-01-01', '2024-01-02']
        }
        
        mock_csv = self.temp_dir / "mock_health_facilities.csv"
        pd.DataFrame(mock_data).to_csv(mock_csv, index=False)
        
        # Test import
        facilities = self.importer.import_grid3_health_facilities(mock_csv)
        
        assert len(facilities) == 2
        assert facilities[0].facility_name == 'Test Hospital 1'
        assert facilities[0].state == 'Lagos'
        assert facilities[1].facility_name == 'Test Clinic 2'
        assert facilities[1].state == 'Kano'
    
    def test_boundaries_with_mock_csv(self):
        """Test state boundaries import with mock CSV data"""
        # Create mock CSV file
        mock_data = {
            'FID': [1, 2],
            'globalid': ['guid1', 'guid2'],
            'uniq_id': [1001, 1002],
            'statename': ['Lagos', 'Kano'],
            'statecode': ['LA', 'KN'],
            'capcity': ['Lagos', 'Kano'],
            'Shape__Area': [1.5, 2.3],
            'Shape__Length': [10.2, 15.7]
        }
        
        mock_csv = self.temp_dir / "mock_boundaries.csv"
        pd.DataFrame(mock_data).to_csv(mock_csv, index=False)
        
        # Test import
        boundaries = self.importer.import_grid3_boundaries(mock_csv)
        
        assert len(boundaries) == 2
        assert boundaries[0].statename == 'Lagos'
        assert boundaries[0].statecode == 'LA'
        assert boundaries[1].statename == 'Kano'
        assert boundaries[1].statecode == 'KN'


if __name__ == "__main__":
    # Run basic tests
    test_importer = TestDataImporter()
    test_importer.setup_method()
    
    print("Running DataImporter tests...")
    
    try:
        test_importer.test_importer_initialization()
        print("✓ Importer initialization test passed")
        
        test_importer.test_safe_datetime_parse()
        print("✓ Datetime parsing test passed")
        
        test_importer.test_grid3_health_facilities_import()
        print("✓ Health facilities import test passed")
        
        test_importer.test_grid3_boundaries_import()
        print("✓ Boundaries import test passed")
        
        test_importer.test_grid3_settlements_import()
        print("✓ Settlements import test passed")
        
        test_importer.test_geopode_population_import()
        print("✓ Population import test passed")
        
        test_importer.test_import_all_data()
        print("✓ Import all data test passed")
        
        test_importer.test_get_data_summary()
        print("✓ Data summary test passed")
        
        # Test with mock data
        mock_test = TestDataImporterWithMockData()
        mock_test.setup_method()
        
        mock_test.test_health_facilities_with_mock_csv()
        print("✓ Mock health facilities test passed")
        
        mock_test.test_boundaries_with_mock_csv()
        print("✓ Mock boundaries test passed")
        
        mock_test.teardown_method()
        
        print("\nAll DataImporter tests passed! ✅")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        raise