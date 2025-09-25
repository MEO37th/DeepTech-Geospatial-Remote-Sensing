"""
DataOrganizer class for managing directory structure and data organization
"""

import shutil
import logging
from pathlib import Path
from typing import List, Dict, Optional
import zipfile

try:
    from .config import (
        PROJECT_ROOT,
        RAW_DATA_DIR,
        PROCESSED_DATA_DIR,
        MAP_DOCUMENTS_DIR,
        FINAL_MAPS_DIR,
        DATA_SOURCE_DIR,
        GEOPODE_POPULATION_FILE,
        GRID3_HEALTH_FACILITIES_FILE,
        GRID3_STATE_BOUNDARIES_FILE,
        GRID3_SETTLEMENTS_DIR
    )
except ImportError:
    # For direct execution
    from config import (
        PROJECT_ROOT,
        RAW_DATA_DIR,
        PROCESSED_DATA_DIR,
        MAP_DOCUMENTS_DIR,
        FINAL_MAPS_DIR,
        DATA_SOURCE_DIR,
        GEOPODE_POPULATION_FILE,
        GRID3_HEALTH_FACILITIES_FILE,
        GRID3_STATE_BOUNDARIES_FILE,
        GRID3_SETTLEMENTS_DIR
    )


class DataOrganizer:
    """
    Manages directory structure and data organization for the Nigeria Population Analysis project
    """
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        """Initialize DataOrganizer with optional logger"""
        self.logger = logger or self._setup_logger()
        self.required_directories = [
            RAW_DATA_DIR,
            PROCESSED_DATA_DIR,
            MAP_DOCUMENTS_DIR,
            FINAL_MAPS_DIR
        ]
        
    def _setup_logger(self) -> logging.Logger:
        """Setup basic logger if none provided"""
        logger = logging.getLogger(__name__)
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)
            logger.setLevel(logging.INFO)
        return logger
    
    def ensure_directory_structure(self) -> bool:
        """
        Create all required directories if they don't exist
        
        Returns:
            bool: True if all directories exist or were created successfully
        """
        try:
            for directory in self.required_directories:
                if not directory.exists():
                    directory.mkdir(parents=True, exist_ok=True)
                    self.logger.info(f"Created directory: {directory}")
                else:
                    self.logger.info(f"Directory already exists: {directory}")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error creating directory structure: {e}")
            return False
    
    def validate_directory_structure(self) -> Dict[str, bool]:
        """
        Validate that all required directories exist
        
        Returns:
            Dict[str, bool]: Dictionary mapping directory names to existence status
        """
        validation_results = {}
        
        for directory in self.required_directories:
            exists = directory.exists() and directory.is_dir()
            validation_results[str(directory)] = exists
            
            if exists:
                self.logger.info(f"✓ Directory validated: {directory}")
            else:
                self.logger.warning(f"✗ Directory missing: {directory}")
        
        return validation_results
    
    def copy_source_data_to_raw(self) -> Dict[str, bool]:
        """
        Copy source data files from Data directory to 01_raw_data
        
        Returns:
            Dict[str, bool]: Dictionary mapping file names to copy success status
        """
        copy_results = {}
        
        # Files to copy
        files_to_copy = [
            GEOPODE_POPULATION_FILE,
            GRID3_HEALTH_FACILITIES_FILE,
            GRID3_STATE_BOUNDARIES_FILE
        ]
        
        # Copy individual files
        for filename in files_to_copy:
            source_path = DATA_SOURCE_DIR / filename
            dest_path = RAW_DATA_DIR / filename
            
            try:
                if source_path.exists():
                    shutil.copy2(source_path, dest_path)
                    copy_results[filename] = True
                    self.logger.info(f"Copied: {filename}")
                else:
                    copy_results[filename] = False
                    self.logger.warning(f"Source file not found: {source_path}")
                    
            except Exception as e:
                copy_results[filename] = False
                self.logger.error(f"Error copying {filename}: {e}")
        
        # Copy settlements directory (shapefile)
        settlements_source = DATA_SOURCE_DIR / GRID3_SETTLEMENTS_DIR
        settlements_dest = RAW_DATA_DIR / GRID3_SETTLEMENTS_DIR
        
        try:
            if settlements_source.exists():
                if settlements_dest.exists():
                    shutil.rmtree(settlements_dest)
                shutil.copytree(settlements_source, settlements_dest)
                copy_results[GRID3_SETTLEMENTS_DIR] = True
                self.logger.info(f"Copied settlements directory: {GRID3_SETTLEMENTS_DIR}")
            else:
                copy_results[GRID3_SETTLEMENTS_DIR] = False
                self.logger.warning(f"Settlements directory not found: {settlements_source}")
                
        except Exception as e:
            copy_results[GRID3_SETTLEMENTS_DIR] = False
            self.logger.error(f"Error copying settlements directory: {e}")
        
        return copy_results
    
    def extract_zip_files(self, zip_directory: Optional[Path] = None) -> Dict[str, bool]:
        """
        Extract any ZIP files found in the raw data directory
        
        Args:
            zip_directory: Directory to search for ZIP files (defaults to RAW_DATA_DIR)
            
        Returns:
            Dict[str, bool]: Dictionary mapping ZIP file names to extraction success status
        """
        if zip_directory is None:
            zip_directory = RAW_DATA_DIR
            
        extraction_results = {}
        
        # Find all ZIP files
        zip_files = list(zip_directory.glob("*.zip"))
        
        for zip_file in zip_files:
            try:
                # Create extraction directory
                extract_dir = zip_directory / zip_file.stem
                
                with zipfile.ZipFile(zip_file, 'r') as zip_ref:
                    zip_ref.extractall(extract_dir)
                
                extraction_results[zip_file.name] = True
                self.logger.info(f"Extracted: {zip_file.name} to {extract_dir}")
                
            except Exception as e:
                extraction_results[zip_file.name] = False
                self.logger.error(f"Error extracting {zip_file.name}: {e}")
        
        return extraction_results
    
    def list_raw_data_contents(self) -> Dict[str, List[str]]:
        """
        List contents of the raw data directory
        
        Returns:
            Dict[str, List[str]]: Dictionary with files and directories in raw data
        """
        contents = {
            "files": [],
            "directories": []
        }
        
        if RAW_DATA_DIR.exists():
            for item in RAW_DATA_DIR.iterdir():
                if item.is_file():
                    contents["files"].append(item.name)
                elif item.is_dir():
                    contents["directories"].append(item.name)
        
        return contents
    
    def clean_processed_data(self) -> bool:
        """
        Clean the processed data directory (remove all files)
        
        Returns:
            bool: True if cleaning was successful
        """
        try:
            if PROCESSED_DATA_DIR.exists():
                for item in PROCESSED_DATA_DIR.iterdir():
                    if item.is_file():
                        item.unlink()
                        self.logger.info(f"Removed file: {item.name}")
                    elif item.is_dir():
                        shutil.rmtree(item)
                        self.logger.info(f"Removed directory: {item.name}")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Error cleaning processed data directory: {e}")
            return False
    
    def get_directory_sizes(self) -> Dict[str, int]:
        """
        Get sizes of all project directories in bytes
        
        Returns:
            Dict[str, int]: Dictionary mapping directory names to sizes in bytes
        """
        sizes = {}
        
        for directory in self.required_directories:
            if directory.exists():
                total_size = sum(
                    f.stat().st_size for f in directory.rglob('*') if f.is_file()
                )
                sizes[directory.name] = total_size
            else:
                sizes[directory.name] = 0
        
        return sizes
    
    def organize_all_data(self) -> Dict[str, bool]:
        """
        Complete data organization workflow
        
        Returns:
            Dict[str, bool]: Results of all organization steps
        """
        results = {}
        
        # Step 1: Ensure directory structure
        results["directory_structure"] = self.ensure_directory_structure()
        
        # Step 2: Copy source data
        copy_results = self.copy_source_data_to_raw()
        results["data_copy"] = all(copy_results.values())
        
        # Step 3: Extract any ZIP files
        extraction_results = self.extract_zip_files()
        results["zip_extraction"] = all(extraction_results.values()) if extraction_results else True
        
        # Step 4: Validate final structure
        validation_results = self.validate_directory_structure()
        results["validation"] = all(validation_results.values())
        
        # Log summary
        if all(results.values()):
            self.logger.info("✓ Data organization completed successfully")
        else:
            self.logger.warning("⚠ Data organization completed with some issues")
            for step, success in results.items():
                if not success:
                    self.logger.warning(f"  - {step}: Failed")
        
        return results


if __name__ == "__main__":
    # Test the DataOrganizer
    organizer = DataOrganizer()
    
    print("Testing DataOrganizer...")
    
    # Test directory creation
    print("\n1. Creating directory structure...")
    organizer.ensure_directory_structure()
    
    # Test validation
    print("\n2. Validating directory structure...")
    validation = organizer.validate_directory_structure()
    for dir_name, exists in validation.items():
        status = "✓" if exists else "✗"
        print(f"  {status} {dir_name}")
    
    # Test listing contents
    print("\n3. Raw data contents:")
    contents = organizer.list_raw_data_contents()
    print(f"  Files: {contents['files']}")
    print(f"  Directories: {contents['directories']}")
    
    # Test directory sizes
    print("\n4. Directory sizes:")
    sizes = organizer.get_directory_sizes()
    for dir_name, size in sizes.items():
        size_mb = size / (1024 * 1024)
        print(f"  {dir_name}: {size_mb:.2f} MB")
    
    print("\nDataOrganizer test completed!")