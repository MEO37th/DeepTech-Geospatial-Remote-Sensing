"""
Nigeria Population Analysis Package

A comprehensive geospatial analysis system for processing Nigeria's population data
using GeoPoDe and GRID3 datasets.
"""

__version__ = "1.0.0"
__author__ = "DeepTech Geospatial Team"

from .models import (
    GeoPoDe_PopulationRecord,
    GRID3_HealthFacility,
    GRID3_StateBoundary,
    GRID3_Settlement,
    LGA_AnalysisResult
)

from .config import (
    PROJECT_ROOT,
    RAW_DATA_DIR,
    PROCESSED_DATA_DIR,
    MAP_DOCUMENTS_DIR,
    FINAL_MAPS_DIR,
    ensure_directories
)

try:
    from .data_organizer import DataOrganizer
    from .data_importer import DataImporter
    from .data_validator import DataValidator
except ImportError:
    # For direct execution scenarios
    pass

__all__ = [
    "GeoPoDe_PopulationRecord",
    "GRID3_HealthFacility", 
    "GRID3_StateBoundary",
    "GRID3_Settlement",
    "LGA_AnalysisResult",
    "PROJECT_ROOT",
    "RAW_DATA_DIR",
    "PROCESSED_DATA_DIR",
    "MAP_DOCUMENTS_DIR",
    "FINAL_MAPS_DIR",
    "ensure_directories",
    "DataOrganizer",
    "DataImporter",
    "DataValidator"
]