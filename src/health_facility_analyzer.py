"""
HealthFacilityAnalyzer class for healthcare distribution analysis
"""

import pandas as pd
import geopandas as gpd
import numpy as np
import logging
from typing import Dict, List, Optional, Tuple, Any
from pathlib import Path

try:
    from .geospatial_processor import GeospatialProcessor
    from .models import GRID3_HealthFacility
except ImportError:
    from geospatial_processor import GeospatialProcessor
    from models import GRID3_HealthFacility


class HealthFacilityAnalyzer:
    """
    Analyzes healthcare facility distribution and accessibility using GRID3 data
    """
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        """Initialize HealthFacilityAnalyzer with optional logger"""
        self.logger = logger or self._setup_logger()
        self.processor = GeospatialProcessor(logger)
        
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
    
    def analyze_facility_distribution(self, facilities_gdf: gpd.GeoDataFrame) -> Dict[str, Any]:
        """
        Analyze the distribution of health facilities
        
        Args:
            facilities_gdf: GeoDataFrame with health facility data
            
        Returns:
            Dict[str, Any]: Distribution analysis results
        """
        try:
            if facilities_gdf.empty:
                return {}
            
            analysis = {
                'total_facilities': len(facilities_gdf),
                'geographic_coverage': {},
                'facility_types': {},
                'ownership_analysis': {},
                'spatial_distribution': {}
            }
            
            # Geographic coverage
            if 'state' in facilities_gdf.columns:
                state_counts = facilities_gdf['state'].value_counts()
                analysis['geographic_coverage'] = {
                    'states_covered': len(state_counts),
                    'facilities_per_state': state_counts.to_dict(),
                    'mean_facilities_per_state': float(state_counts.mean()),
                    'max_facilities_state': state_counts.index[0] if len(state_counts) > 0 else None,
                    'min_facilities_state': state_counts.index[-1] if len(state_counts) > 0 else None
                }
            
            # Facility type analysis
            if 'facility_level' in facilities_gdf.columns:
                type_counts = facilities_gdf['facility_level'].value_counts()
                analysis['facility_types'] = {
                    'type_distribution': type_counts.to_dict(),
                    'primary_facilities': int(type_counts.get('Primary', 0)),
                    'secondary_facilities': int(type_counts.get('Secondary', 0)),
                    'tertiary_facilities': int(type_counts.get('Tertiary', 0))
                }
            
            # Ownership analysis
            if 'ownership' in facilities_gdf.columns:
                ownership_counts = facilities_gdf['ownership'].value_counts()
                analysis['ownership_analysis'] = {
                    'ownership_distribution': ownership_counts.to_dict(),
                    'public_facilities': int(ownership_counts.get('Public', 0)),
                    'private_facilities': int(ownership_counts.get('Private', 0))
                }
            
            # Spatial distribution (if coordinates available)
            if 'geometry' in facilities_gdf.columns:
                bounds = facilities_gdf.total_bounds
                analysis['spatial_distribution'] = {
                    'bounding_box': {
                        'min_lon': float(bounds[0]),
                        'min_lat': float(bounds[1]),
                        'max_lon': float(bounds[2]),
                        'max_lat': float(bounds[3])
                    },
                    'geographic_extent': {
                        'lon_range': float(bounds[2] - bounds[0]),
                        'lat_range': float(bounds[3] - bounds[1])
                    }
                }
            
            self.logger.info(f"Facility distribution analysis completed for {analysis['total_facilities']} facilities")
            
            return analysis
            
        except Exception as e:
            self.logger.error(f"Error analyzing facility distribution: {e}")
            return {}
    
    def classify_facility_types(self, facilities_gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """
        Classify and standardize facility types
        
        Args:
            facilities_gdf: GeoDataFrame with health facility data
            
        Returns:
            gpd.GeoDataFrame: GeoDataFrame with standardized facility classifications
        """
        try:
            if facilities_gdf.empty:
                return facilities_gdf
            
            facilities_classified = facilities_gdf.copy()
            
            # Standardize facility levels
            if 'facility_level' in facilities_classified.columns:
                def standardize_facility_level(level):
                    if pd.isna(level):
                        return 'Unknown'
                    
                    level_str = str(level).lower().strip()
                    
                    if 'primary' in level_str:
                        return 'Primary'
                    elif 'secondary' in level_str:
                        return 'Secondary'
                    elif 'tertiary' in level_str:
                        return 'Tertiary'
                    else:
                        return 'Other'
                
                facilities_classified['facility_level_std'] = facilities_classified['facility_level'].apply(standardize_facility_level)
            
            # Standardize ownership types
            if 'ownership' in facilities_classified.columns:
                def standardize_ownership(ownership):
                    if pd.isna(ownership):
                        return 'Unknown'
                    
                    ownership_str = str(ownership).lower().strip()
                    
                    if 'public' in ownership_str or 'government' in ownership_str:
                        return 'Public'
                    elif 'private' in ownership_str:
                        return 'Private'
                    elif 'faith' in ownership_str or 'religious' in ownership_str:
                        return 'Faith-based'
                    else:
                        return 'Other'
                
                facilities_classified['ownership_std'] = facilities_classified['ownership'].apply(standardize_ownership)
            
            # Create facility capacity categories based on facility level
            if 'facility_level_std' in facilities_classified.columns:
                def assign_capacity_category(level):
                    capacity_mapping = {
                        'Primary': 'Small',
                        'Secondary': 'Medium',
                        'Tertiary': 'Large',
                        'Other': 'Unknown',
                        'Unknown': 'Unknown'
                    }
                    return capacity_mapping.get(level, 'Unknown')
                
                facilities_classified['capacity_category'] = facilities_classified['facility_level_std'].apply(assign_capacity_category)
            
            self.logger.info(f"Classified {len(facilities_classified)} health facilities")
            
            return facilities_classified
            
        except Exception as e:
            self.logger.error(f"Error classifying facility types: {e}")
            return facilities_gdf
    
    def calculate_facility_density(self, facilities_gdf: gpd.GeoDataFrame, 
                                 boundaries_gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """
        Calculate health facility density by administrative area
        
        Args:
            facilities_gdf: GeoDataFrame with health facilities
            boundaries_gdf: GeoDataFrame with administrative boundaries
            
        Returns:
            gpd.GeoDataFrame: Boundaries with facility density metrics
        """
        try:
            if facilities_gdf.empty or boundaries_gdf.empty:
                return boundaries_gdf
            
            # Count facilities in each boundary
            from .spatial_join_analyzer import SpatialJoinAnalyzer
            spatial_analyzer = SpatialJoinAnalyzer(self.logger)
            
            boundaries_with_counts = spatial_analyzer.count_points_in_polygons(
                boundaries_gdf, facilities_gdf, "Health_Facility_Count"
            )
            
            # Calculate facility density (facilities per 1000 km²)
            if 'Area_sqkm' in boundaries_with_counts.columns:
                boundaries_with_counts['Facility_Density_per_1000sqkm'] = np.where(
                    boundaries_with_counts['Area_sqkm'] > 0,
                    (boundaries_with_counts['Health_Facility_Count'] / boundaries_with_counts['Area_sqkm']) * 1000,
                    0
                )
            
            # Calculate facilities per population (if population data available)
            if 'population_total' in boundaries_with_counts.columns:
                boundaries_with_counts['Facilities_per_10k_population'] = np.where(
                    boundaries_with_counts['population_total'] > 0,
                    (boundaries_with_counts['Health_Facility_Count'] / boundaries_with_counts['population_total']) * 10000,
                    0
                )
            
            self.logger.info(f"Calculated facility density for {len(boundaries_with_counts)} administrative areas")
            
            return boundaries_with_counts
            
        except Exception as e:
            self.logger.error(f"Error calculating facility density: {e}")
            return boundaries_gdf
    
    def analyze_healthcare_coverage(self, facilities_gdf: gpd.GeoDataFrame,
                                  settlements_gdf: gpd.GeoDataFrame,
                                  max_distance_km: float = 5.0) -> Dict[str, Any]:
        """
        Analyze healthcare coverage and accessibility
        
        Args:
            facilities_gdf: GeoDataFrame with health facilities
            settlements_gdf: GeoDataFrame with settlements
            max_distance_km: Maximum distance for accessibility (km)
            
        Returns:
            Dict[str, Any]: Healthcare coverage analysis
        """
        try:
            if facilities_gdf.empty or settlements_gdf.empty:
                return {}
            
            # Create buffers around health facilities
            facilities_buffered = self.processor.buffer_geometries(
                facilities_gdf, max_distance_km * 1000, 'service_area'
            )
            
            # Find settlements within service areas
            from .spatial_join_analyzer import SpatialJoinAnalyzer
            spatial_analyzer = SpatialJoinAnalyzer(self.logger)
            
            # Create temporary GeoDataFrame with buffer geometries
            service_areas = gpd.GeoDataFrame(
                facilities_buffered[['facility_name', 'facility_level']],
                geometry=facilities_buffered['service_area'],
                crs=facilities_buffered.crs
            )
            
            # Spatial join to find covered settlements
            covered_settlements = spatial_analyzer.spatial_join(
                settlements_gdf, service_areas, how='inner', predicate='within'
            )
            
            # Calculate coverage statistics
            total_settlements = len(settlements_gdf)
            covered_settlements_count = len(covered_settlements.drop_duplicates(subset=['geometry']))
            coverage_percentage = (covered_settlements_count / total_settlements) * 100 if total_settlements > 0 else 0
            
            analysis = {
                'total_settlements': total_settlements,
                'covered_settlements': covered_settlements_count,
                'uncovered_settlements': total_settlements - covered_settlements_count,
                'coverage_percentage': float(coverage_percentage),
                'service_distance_km': max_distance_km,
                'total_facilities': len(facilities_gdf)
            }
            
            # Coverage by facility type
            if 'facility_level' in covered_settlements.columns:
                coverage_by_type = covered_settlements.groupby('facility_level').size().to_dict()
                analysis['coverage_by_facility_type'] = coverage_by_type
            
            # Coverage by state (if available)
            if 'statename' in settlements_gdf.columns:
                state_coverage = {}
                for state in settlements_gdf['statename'].unique():
                    if pd.notna(state):
                        state_settlements = settlements_gdf[settlements_gdf['statename'] == state]
                        state_covered = covered_settlements[covered_settlements['statename'] == state] if 'statename' in covered_settlements.columns else gpd.GeoDataFrame()
                        
                        state_total = len(state_settlements)
                        state_covered_count = len(state_covered.drop_duplicates(subset=['geometry'])) if not state_covered.empty else 0
                        state_coverage_pct = (state_covered_count / state_total) * 100 if state_total > 0 else 0
                        
                        state_coverage[state] = {
                            'total_settlements': state_total,
                            'covered_settlements': state_covered_count,
                            'coverage_percentage': float(state_coverage_pct)
                        }
                
                analysis['coverage_by_state'] = state_coverage
            
            self.logger.info(f"Healthcare coverage analysis completed: {coverage_percentage:.1f}% coverage "
                           f"({covered_settlements_count}/{total_settlements} settlements)")
            
            return analysis
            
        except Exception as e:
            self.logger.error(f"Error analyzing healthcare coverage: {e}")
            return {}
    
    def identify_underserved_areas(self, boundaries_gdf: gpd.GeoDataFrame,
                                 population_threshold: int = 10000,
                                 facility_threshold: int = 1) -> gpd.GeoDataFrame:
        """
        Identify underserved areas based on population and facility availability
        
        Args:
            boundaries_gdf: GeoDataFrame with population and facility data
            population_threshold: Minimum population to be considered
            facility_threshold: Minimum number of facilities expected
            
        Returns:
            gpd.GeoDataFrame: Underserved areas
        """
        try:
            if boundaries_gdf.empty:
                return gpd.GeoDataFrame()
            
            # Check required columns
            required_cols = ['population_total', 'Health_Facility_Count']
            missing_cols = [col for col in required_cols if col not in boundaries_gdf.columns]
            
            if missing_cols:
                self.logger.warning(f"Missing columns for underserved analysis: {missing_cols}")
                return gpd.GeoDataFrame()
            
            # Identify underserved areas
            underserved = boundaries_gdf[
                (boundaries_gdf['population_total'] >= population_threshold) &
                (boundaries_gdf['Health_Facility_Count'] < facility_threshold)
            ].copy()
            
            # Calculate underserved population
            if not underserved.empty:
                underserved['underserved_population'] = underserved['population_total']
                underserved = underserved.sort_values('population_total', ascending=False)
                underserved['underserved_rank'] = range(1, len(underserved) + 1)
            
            total_underserved_pop = underserved['population_total'].sum() if not underserved.empty else 0
            
            self.logger.info(f"Identified {len(underserved)} underserved areas with "
                           f"{total_underserved_pop:,} people (pop≥{population_threshold:,}, facilities<{facility_threshold})")
            
            return underserved
            
        except Exception as e:
            self.logger.error(f"Error identifying underserved areas: {e}")
            return gpd.GeoDataFrame()
    
    def generate_healthcare_report(self, facilities_gdf: gpd.GeoDataFrame,
                                 boundaries_gdf: gpd.GeoDataFrame) -> str:
        """
        Generate comprehensive healthcare analysis report
        
        Args:
            facilities_gdf: GeoDataFrame with health facilities
            boundaries_gdf: GeoDataFrame with administrative boundaries and analysis results
            
        Returns:
            str: Formatted healthcare report
        """
        try:
            # Analyze facility distribution
            distribution = self.analyze_facility_distribution(facilities_gdf)
            
            report = []
            report.append("=" * 60)
            report.append("NIGERIA HEALTHCARE FACILITIES ANALYSIS REPORT")
            report.append("=" * 60)
            report.append(f"Generated: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}")
            report.append("")
            
            # Overview
            report.append("OVERVIEW")
            report.append("-" * 30)
            report.append(f"Total health facilities: {distribution.get('total_facilities', 0):,}")
            
            if 'geographic_coverage' in distribution:
                geo = distribution['geographic_coverage']
                report.append(f"States covered: {geo.get('states_covered', 0)}")
                report.append(f"Average facilities per state: {geo.get('mean_facilities_per_state', 0):.1f}")
            
            report.append("")
            
            # Facility Types
            if 'facility_types' in distribution:
                report.append("FACILITY TYPES")
                report.append("-" * 30)
                types = distribution['facility_types']
                report.append(f"Primary facilities: {types.get('primary_facilities', 0):,}")
                report.append(f"Secondary facilities: {types.get('secondary_facilities', 0):,}")
                report.append(f"Tertiary facilities: {types.get('tertiary_facilities', 0):,}")
                report.append("")
            
            # Ownership
            if 'ownership_analysis' in distribution:
                report.append("OWNERSHIP DISTRIBUTION")
                report.append("-" * 30)
                ownership = distribution['ownership_analysis']
                report.append(f"Public facilities: {ownership.get('public_facilities', 0):,}")
                report.append(f"Private facilities: {ownership.get('private_facilities', 0):,}")
                report.append("")
            
            # Facility Density Analysis
            if not boundaries_gdf.empty and 'Health_Facility_Count' in boundaries_gdf.columns:
                report.append("FACILITY DENSITY ANALYSIS")
                report.append("-" * 30)
                
                facility_stats = boundaries_gdf['Health_Facility_Count'].describe()
                report.append(f"Average facilities per LGA: {facility_stats['mean']:.1f}")
                report.append(f"Maximum facilities in LGA: {facility_stats['max']:.0f}")
                
                # LGAs without facilities
                no_facilities = (boundaries_gdf['Health_Facility_Count'] == 0).sum()
                report.append(f"LGAs without facilities: {no_facilities}")
                
                if 'Facility_Density_per_1000sqkm' in boundaries_gdf.columns:
                    density_stats = boundaries_gdf['Facility_Density_per_1000sqkm'].describe()
                    report.append(f"Average density: {density_stats['mean']:.2f} facilities/1000km²")
                
                report.append("")
            
            # Top States by Facilities
            if 'geographic_coverage' in distribution and 'facilities_per_state' in distribution['geographic_coverage']:
                report.append("TOP STATES BY FACILITY COUNT")
                report.append("-" * 30)
                
                state_facilities = distribution['geographic_coverage']['facilities_per_state']
                sorted_states = sorted(state_facilities.items(), key=lambda x: x[1], reverse=True)
                
                for i, (state, count) in enumerate(sorted_states[:10], 1):
                    report.append(f"{i:2d}. {state}: {count:,} facilities")
                
                report.append("")
            
            return "\n".join(report)
            
        except Exception as e:
            self.logger.error(f"Error generating healthcare report: {e}")
            return "Error generating healthcare report"


if __name__ == "__main__":
    # Test the HealthFacilityAnalyzer
    analyzer = HealthFacilityAnalyzer()
    
    print("Testing HealthFacilityAnalyzer...")
    
    # Create sample health facility data
    print("\n1. Creating sample facility data...")
    facility_data = {
        'facility_name': ['Hospital A', 'Clinic B', 'Health Center C'],
        'facility_level': ['Secondary', 'Primary', 'Primary'],
        'ownership': ['Public', 'Private', 'Public'],
        'state': ['Lagos', 'Lagos', 'Kano']
    }
    
    facility_geom = gpd.points_from_xy([3.35, 3.45, 8.5], [6.45, 6.55, 12.0])
    facilities_gdf = gpd.GeoDataFrame(facility_data, geometry=facility_geom, crs='EPSG:4326')
    
    # Test facility distribution analysis
    print("\n2. Testing facility distribution analysis...")
    distribution = analyzer.analyze_facility_distribution(facilities_gdf)
    print(f"Distribution analysis keys: {list(distribution.keys())}")
    
    # Test facility classification
    print("\n3. Testing facility classification...")
    classified = analyzer.classify_facility_types(facilities_gdf)
    print(f"Classified facilities: {len(classified)}")
    if 'facility_level_std' in classified.columns:
        print(f"Standardized levels: {classified['facility_level_std'].tolist()}")
    
    print("\nHealthFacilityAnalyzer test completed!")