"""
Unit tests for DataOrganizer class
"""

import pytest
import tempfile
import shutil
from pathlib import Path
import sys
import os

# Add src to path for testing
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from data_organizer import DataOrganizer
from config import RAW_DATA_DIR, PROCESSED_DATA_DIR, MAP_DOCUMENTS_DIR, FINAL_MAPS_DIR


class TestDataOrganizer:
    """Test DataOrganizer functionality"""
    
    def setup_method(self):
        """Setup test environment before each test"""
        self.organizer = DataOrganizer()
    
    def test_directory_creation(self):
        """Test that DataOrganizer can create required directories"""
        result = self.organizer.ensure_directory_structure()
        assert result is True
        
        # Check that all directories exist
        assert RAW_DATA_DIR.exists()
        assert PROCESSED_DATA_DIR.exists()
        assert MAP_DOCUMENTS_DIR.exists()
        assert FINAL_MAPS_DIR.exists()
    
    def test_directory_validation(self):
        """Test directory structure validation"""
        # Ensure directories exist first
        self.organizer.ensure_directory_structure()
        
        validation_results = self.organizer.validate_directory_structure()
        
        # All directories should exist
        assert all(validation_results.values())
        assert len(validation_results) == 4
    
    def test_list_raw_data_contents(self):
        """Test listing raw data directory contents"""
        # Ensure directory exists
        self.organizer.ensure_directory_structure()
        
        contents = self.organizer.list_raw_data_contents()
        
        assert "files" in contents
        assert "directories" in contents
        assert isinstance(contents["files"], list)
        assert isinstance(contents["directories"], list)
    
    def test_get_directory_sizes(self):
        """Test getting directory sizes"""
        # Ensure directories exist
        self.organizer.ensure_directory_structure()
        
        sizes = self.organizer.get_directory_sizes()
        
        assert isinstance(sizes, dict)
        assert len(sizes) == 4
        
        # All sizes should be non-negative integers
        for size in sizes.values():
            assert isinstance(size, int)
            assert size >= 0
    
    def test_clean_processed_data(self):
        """Test cleaning processed data directory"""
        # Ensure directory exists
        self.organizer.ensure_directory_structure()
        
        # Create a test file in processed data
        test_file = PROCESSED_DATA_DIR / "test_file.txt"
        test_file.write_text("test content")
        
        # Verify file exists
        assert test_file.exists()
        
        # Clean the directory
        result = self.organizer.clean_processed_data()
        assert result is True
        
        # Verify file is removed
        assert not test_file.exists()
    
    def test_organize_all_data_workflow(self):
        """Test the complete data organization workflow"""
        results = self.organizer.organize_all_data()
        
        assert isinstance(results, dict)
        assert "directory_structure" in results
        assert "validation" in results
        
        # Directory structure should be created successfully
        assert results["directory_structure"] is True
        assert results["validation"] is True
    
    def test_logger_setup(self):
        """Test that logger is properly configured"""
        organizer = DataOrganizer()
        assert organizer.logger is not None
        assert organizer.logger.name == "data_organizer"
    
    def test_required_directories_list(self):
        """Test that required directories list is properly configured"""
        organizer = DataOrganizer()
        assert len(organizer.required_directories) == 4
        
        # Check that all required directories are Path objects
        for directory in organizer.required_directories:
            assert isinstance(directory, Path)


class TestDataOrganizerWithTempDir:
    """Test DataOrganizer with temporary directories to avoid affecting real project"""
    
    def setup_method(self):
        """Setup temporary directory for testing"""
        self.temp_dir = Path(tempfile.mkdtemp())
        self.organizer = DataOrganizer()
    
    def teardown_method(self):
        """Clean up temporary directory"""
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir)
    
    def test_extract_zip_files_empty_directory(self):
        """Test ZIP extraction with no ZIP files"""
        # Test with empty directory
        extraction_results = self.organizer.extract_zip_files(self.temp_dir)
        
        # Should return empty dict when no ZIP files found
        assert extraction_results == {}
    
    def test_copy_source_data_missing_source(self):
        """Test copying data when source files don't exist"""
        # This test checks behavior when source data directory doesn't exist
        # The method should handle missing files gracefully
        copy_results = self.organizer.copy_source_data_to_raw()
        
        # Should return results dict even if files don't exist
        assert isinstance(copy_results, dict)


if __name__ == "__main__":
    # Run basic tests
    test_organizer = TestDataOrganizer()
    test_organizer.setup_method()
    
    print("Running DataOrganizer tests...")
    
    try:
        test_organizer.test_directory_creation()
        print("✓ Directory creation test passed")
        
        test_organizer.test_directory_validation()
        print("✓ Directory validation test passed")
        
        test_organizer.test_list_raw_data_contents()
        print("✓ List contents test passed")
        
        test_organizer.test_get_directory_sizes()
        print("✓ Directory sizes test passed")
        
        test_organizer.test_clean_processed_data()
        print("✓ Clean processed data test passed")
        
        test_organizer.test_organize_all_data_workflow()
        print("✓ Complete workflow test passed")
        
        test_organizer.test_logger_setup()
        print("✓ Logger setup test passed")
        
        test_organizer.test_required_directories_list()
        print("✓ Required directories test passed")
        
        print("\nAll DataOrganizer tests passed! ✅")
        
    except Exception as e:
        print(f"❌ Test failed: {e}")
        raise