"""
Test basic project setup and configuration
"""

import pytest
from pathlib import Path
import sys
import os

# Add src to path for testing
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from config import (
    PROJECT_ROOT, 
    RAW_DATA_DIR, 
    PROCESSED_DATA_DIR, 
    MAP_DOCUMENTS_DIR, 
    FINAL_MAPS_DIR,
    ensure_directories
)
from models import GeoPoDe_PopulationRecord, GRID3_HealthFacility


class TestProjectSetup:
    """Test project structure and basic functionality"""
    
    def test_directory_structure(self):
        """Test that all required directories exist"""
        ensure_directories()
        
        assert RAW_DATA_DIR.exists()
        assert PROCESSED_DATA_DIR.exists()
        assert MAP_DOCUMENTS_DIR.exists()
        assert FINAL_MAPS_DIR.exists()
    
    def test_project_root_path(self):
        """Test that project root is correctly identified"""
        assert PROJECT_ROOT.exists()
        assert (PROJECT_ROOT / "src").exists()
    
    def test_data_models_creation(self):
        """Test that data models can be instantiated"""
        # Test GeoPoDe population record
        pop_record = GeoPoDe_PopulationRecord(
            location_id="TEST001",
            state="Lagos",
            lga="Lagos Island",
            population_total=100000,
            latitude=6.4541,
            longitude=3.3947
        )
        
        assert pop_record.state == "Lagos"
        assert pop_record.data_source == "GeoPoDe"
        
        # Test GRID3 health facility
        facility = GRID3_HealthFacility(
            objectid=1,
            globalid="test-guid",
            nhfr_uid="12345",
            nhfr_facility_code="TEST/001",
            state="Lagos",
            lga="Lagos Island",
            facility_name="Test Health Center"
        )
        
        assert facility.country == "Nigeria"
        assert facility.iso == "NGA"
    
    def test_config_file_paths(self):
        """Test configuration file path functions"""
        from config import get_output_file_path
        
        processed_path = get_output_file_path("test.shp", "processed")
        assert processed_path.parent == PROCESSED_DATA_DIR
        
        maps_path = get_output_file_path("test.png", "maps")
        assert maps_path.parent == FINAL_MAPS_DIR


if __name__ == "__main__":
    # Run basic tests
    test = TestProjectSetup()
    test.test_directory_structure()
    test.test_project_root_path()
    test.test_data_models_creation()
    test.test_config_file_paths()
    print("All setup tests passed!")