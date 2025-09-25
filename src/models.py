"""
Core data models for Nigeria Population Analysis
Based on actual GeoPoDe and GRID3 data structures
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List
from shapely.geometry import Point, Polygon


@dataclass
class GeoPoDe_PopulationRecord:
    """Based on GeoPoDe_NGA_Population_20250918194840.xlsx structure"""
    location_id: str
    state: str
    lga: str
    population_total: int
    latitude: float
    longitude: float
    data_source: str = "GeoPoDe"
    collection_date: Optional[datetime] = None


@dataclass
class GRID3_HealthFacility:
    """Based on GRID3_NGA_health_facilities_v2_0 structure"""
    objectid: int
    globalid: str
    nhfr_uid: str
    nhfr_facility_code: str
    country: str = "Nigeria"
    iso: str = "NGA"
    state: str = ""
    lga: str = ""
    lga_name_disagreement: int = 0
    ward: str = ""
    ward_name_disagreement: int = 0
    facility_name: str = ""
    facility_name_source: str = ""
    ownership: str = ""
    ownership_type: str = ""
    facility_level: str = ""
    facility_level_option: str = ""
    latitude: float = 0.0
    longitude: float = 0.0
    geocoordinates_source: str = ""
    last_updated: Optional[datetime] = None
    x: float = 0.0
    y: float = 0.0


@dataclass
class GRID3_StateBoundary:
    """Based on NGA_State_Boundaries_V2 structure"""
    fid: int
    globalid: str
    uniq_id: int
    timestamp: Optional[datetime]
    editor: str
    statename: str
    statecode: str
    capcity: str  # capital city
    source: str
    geozone: str
    shape_area: float
    shape_length: float
    geometry: Optional[Polygon] = None


@dataclass
class GRID3_Settlement:
    """Based on Settlements_in_Nigeria shapefile structure"""
    settlement_id: str
    name: str
    settlement_type: str
    state: str
    lga: str
    population_estimate: Optional[int]
    latitude: float
    longitude: float
    geometry: Optional[Point] = None


@dataclass
class LGA_AnalysisResult:
    """Final analysis result combining all data sources"""
    lga_name: str
    state_name: str
    population_total: int
    area_sqkm: float
    pop_density: float
    settlement_count: int
    health_facility_count: int
    geometry: Optional[Polygon] = None
    
    def __post_init__(self):
        """Calculate population density if not provided"""
        if self.pop_density == 0 and self.area_sqkm > 0:
            self.pop_density = self.population_total / self.area_sqkm