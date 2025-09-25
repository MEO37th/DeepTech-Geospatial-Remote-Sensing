"""
SpatialJoinAnalyzer class for spatial joins and boundary analysis
"""

import pandas as pd
import geopandas as gpd
import numpy as np
import logging
from typing import Dict, List, Optional, Tuple, Any, Union
from pathlib import Path

try:
    from .interfaces import SpatialAnalyzerInterface
    from .geospatial_processor import GeospatialProcessor
    from .models import GRID3_Settlement, GRID3_HealthFacility, GeoPoDe_PopulationRecord
except ImportError:
    from interfaces import SpatialAnalyzerInterface
    from geospatial_processor import GeospatialProcessor
    from models import GRID3_Settlement, GRID3_HealthFacility, GeoPoDe_PopulationRecord


class SpatialJoinAnalyzer(SpatialAnalyzerInterface):
    """
    Performs spatial joins between settlements, boundaries, and other geospatial datasets
    """
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        """Initialize SpatialJoinAnalyzer with optional logger"""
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
    
    def spatial_join(self, left_gdf: gpd.GeoDataFrame, right_gdf: gpd.GeoDataFrame, 
                    how: str = "inner", predicate: str = "intersects") -> gpd.GeoDataFrame:
        """
        Perform spatial join between two GeoDataFrames
        
        Args:
            left_gdf: Left GeoDataFrame (target)
            right_gdf: Right GeoDataFrame (source)
            how: Type of join ('left', 'right', 'outer', 'inner')
            predicate: Spatial predicate ('intersects', 'contains', 'within', etc.)
            
        Returns:
            gpd.GeoDataFrame: Result of spatial join
        """
        try:
            if left_gdf.empty or right_gdf.empty:
                self.logger.warning("One or both GeoDataFrames are empty for spatial join")
                return gpd.GeoDataFrame()
            
            # Ensure both GeoDataFrames have the same CRS
            if left_gdf.crs != right_gdf.crs:
                self.logger.info(f"Converting CRS: {right_gdf.crs} -> {left_gdf.crs}")
                right_gdf = right_gdf.to_crs(left_gdf.crs)
            
            # Validate geometries before join
            left_gdf = self.processor.validate_geometry(left_gdf)
            right_gdf = self.processor.validate_geometry(right_gdf)
            
            # Perform spatial join
            result = gpd.sjoin(left_gdf, right_gdf, how=how, predicate=predicate)
            
            self.logger.info(f"Spatial join completed: {len(left_gdf)} x {len(right_gdf)} -> {len(result)} features")
            
            return result
            
        except Exception as e:
            self.logger.error(f"Error in spatial join: {e}")
            return gpd.GeoDataFrame()
    
    def count_points_in_polygons(self, polygons: gpd.GeoDataFrame, 
                                points: gpd.GeoDataFrame,
                                count_column: str = "Settlement_Count") -> gpd.GeoDataFrame:
        """
        Count points within each polygon
        
        Args:
            polygons: GeoDataFrame with polygon geometries (e.g., LGA boundaries)
            points: GeoDataFrame with point geometries (e.g., settlements)
            count_column: Name of column to store counts
            
        Returns:
            gpd.GeoDataFrame: Polygons with point counts added
        """
        try:
            if polygons.empty:
                self.logger.warning("Empty polygons GeoDataFrame provided")
                return polygons
            
            if points.empty:
                self.logger.warning("Empty points GeoDataFrame provided")
                polygons[count_column] = 0
                return polygons
            
            # Ensure same CRS
            if polygons.crs != points.crs:
                points = points.to_crs(polygons.crs)
            
            # Validate geometries
            polygons = self.processor.validate_geometry(polygons)
            points = self.processor.validate_geometry(points)
            
            # Perform spatial join to count points in polygons
            joined = gpd.sjoin(points, polygons, how='inner', predicate='within')
            
            # Count points per polygon
            counts = joined.groupby(joined.index_right).size()
            
            # Add counts to polygons dataframe
            polygons_with_counts = polygons.copy()
            polygons_with_counts[count_column] = 0  # Initialize with 0
            
            # Update counts for polygons that have points
            for poly_idx, count in counts.items():
                if poly_idx < len(polygons_with_counts):
                    polygons_with_counts.loc[poly_idx, count_column] = count
            
            # Log statistics
            total_points = len(points)
            points_in_polygons = counts.sum()
            polygons_with_points = (polygons_with_counts[count_column] > 0).sum()
            
            self.logger.info(f"Point counting completed: {points_in_polygons}/{total_points} points "
                           f"within {polygons_with_points}/{len(polygons)} polygons")
            
            if count_column in polygons_with_counts.columns:
                count_stats = polygons_with_counts[count_column].describe()
                self.logger.info(f"Count statistics - Mean: {count_stats['mean']:.1f}, "
                               f"Max: {count_stats['max']:.0f}, Total: {count_stats['sum']:.0f}")
            
            return polygons_with_counts
            
        except Exception as e:
            self.logger.error(f"Error counting points in polygons: {e}")
            polygons[count_column] = 0
            return polygons
    
    def join_population_to_boundaries(self, boundaries_gdf: gpd.GeoDataFrame,
                                    population_records: List[GeoPoDe_PopulationRecord]) -> gpd.GeoDataFrame:
        """
        Join GeoPoDe population data to LGA boundaries using attribute matching
        
        Args:
            boundaries_gdf: GeoDataFrame with LGA boundaries
            population_records: List of GeoPoDe population records
            
        Returns:
            gpd.GeoDataFrame: Boundaries with population data joined
        """
        try:
            if boundaries_gdf.empty:
                self.logger.warning("Empty boundaries GeoDataFrame provided")
                return boundaries_gdf
            
            if not population_records:
                self.logger.warning("No population records provided")
                return boundaries_gdf
            
            # Convert population records to DataFrame
            pop_data = []
            for record in population_records:
                pop_data.append({
                    'state_name': record.state.strip().title() if record.state else '',
                    'lga_name': record.lga.strip().title() if record.lga else '',
                    'population_total': record.population_total,
                    'location_id': record.location_id
                })
            
            pop_df = pd.DataFrame(pop_data)
            
            # Aggregate population by LGA (in case of multiple records per LGA)
            pop_aggregated = pop_df.groupby(['state_name', 'lga_name']).agg({
                'population_total': 'sum',
                'location_id': 'count'
            }).reset_index()
            pop_aggregated = pop_aggregated.rename(columns={'location_id': 'pop_record_count'})
            
            # Prepare boundaries for joining
            boundaries_clean = boundaries_gdf.copy()
            
            # Standardize boundary names for matching
            if 'statename' in boundaries_clean.columns:
                boundaries_clean['state_name'] = boundaries_clean['statename'].str.strip().str.title()
            elif 'state_name' not in boundaries_clean.columns:
                self.logger.warning("No state name column found in boundaries")
                return boundaries_gdf
            
            if 'lganame' in boundaries_clean.columns:
                boundaries_clean['lga_name'] = boundaries_clean['lganame'].str.strip().str.title()
            elif 'lga_name' not in boundaries_clean.columns:
                self.logger.warning("No LGA name column found in boundaries")
                return boundaries_gdf
            
            # Perform attribute join
            joined = boundaries_clean.merge(
                pop_aggregated, 
                on=['state_name', 'lga_name'], 
                how='left'
            )
            
            # Fill missing population values with 0
            joined['population_total'] = joined['population_total'].fillna(0).astype(int)
            joined['pop_record_count'] = joined['pop_record_count'].fillna(0).astype(int)
            
            # Log join statistics
            matched_lgas = (joined['population_total'] > 0).sum()
            total_population = joined['population_total'].sum()
            
            self.logger.info(f"Population join completed: {matched_lgas}/{len(joined)} LGAs matched")
            self.logger.info(f"Total population joined: {total_population:,}")
            
            # Log unmatched LGAs for debugging
            unmatched = joined[joined['population_total'] == 0]
            if len(unmatched) > 0:
                self.logger.warning(f"Unmatched LGAs: {len(unmatched)}")
                if len(unmatched) <= 10:  # Show first 10 unmatched
                    for _, row in unmatched.iterrows():
                        self.logger.debug(f"Unmatched: {row.get('state_name', 'Unknown')} - "
                                        f"{row.get('lga_name', 'Unknown')}")
            
            return joined
            
        except Exception as e:
            self.logger.error(f"Error joining population to boundaries: {e}")
            return boundaries_gdf
    
    def create_lga_final_data(self, boundaries_gdf: gpd.GeoDataFrame,
                             settlements_gdf: gpd.GeoDataFrame,
                             population_records: List[GeoPoDe_PopulationRecord],
                             health_facilities_gdf: Optional[gpd.GeoDataFrame] = None) -> gpd.GeoDataFrame:
        """
        Create final LGA dataset with all joined information
        
        Args:
            boundaries_gdf: LGA boundaries GeoDataFrame
            settlements_gdf: Settlements GeoDataFrame
            population_records: GeoPoDe population records
            health_facilities_gdf: Optional health facilities GeoDataFrame
            
        Returns:
            gpd.GeoDataFrame: Complete LGA dataset with all joined data
        """
        try:
            if boundaries_gdf.empty:
                self.logger.error("Empty boundaries GeoDataFrame provided")
                return gpd.GeoDataFrame()
            
            self.logger.info("Creating final LGA dataset with all joined information...")
            
            # Step 1: Join population data to boundaries
            lga_with_population = self.join_population_to_boundaries(boundaries_gdf, population_records)
            
            # Step 2: Count settlements in each LGA
            if not settlements_gdf.empty:
                lga_with_settlements = self.count_points_in_polygons(
                    lga_with_population, 
                    settlements_gdf, 
                    "Settlement_Count"
                )
            else:
                lga_with_settlements = lga_with_population.copy()
                lga_with_settlements['Settlement_Count'] = 0
                self.logger.warning("No settlements data provided")
            
            # Step 3: Count health facilities in each LGA (optional)
            if health_facilities_gdf is not None and not health_facilities_gdf.empty:
                lga_final = self.count_points_in_polygons(
                    lga_with_settlements,
                    health_facilities_gdf,
                    "Health_Facility_Count"
                )
            else:
                lga_final = lga_with_settlements.copy()
                lga_final['Health_Facility_Count'] = 0
                self.logger.info("No health facilities data provided for counting")
            
            # Step 4: Calculate areas and population density
            from .population_analyzer import PopulationAnalyzer
            pop_analyzer = PopulationAnalyzer(self.logger)
            
            # Calculate areas
            lga_final = pop_analyzer.calculate_lga_areas(lga_final)
            
            # Calculate population density
            lga_final = pop_analyzer.calculate_population_density(lga_final)
            
            # Step 5: Clean up and standardize column names
            final_columns = [
                'state_name', 'lga_name', 'population_total', 'Settlement_Count',
                'Health_Facility_Count', 'Area_sqkm', 'Pop_Density', 'geometry'
            ]
            
            # Keep only final columns that exist
            existing_columns = [col for col in final_columns if col in lga_final.columns]
            lga_final = lga_final[existing_columns]
            
            # Log final statistics
            self.logger.info(f"Final LGA dataset created: {len(lga_final)} LGAs")
            
            if 'population_total' in lga_final.columns:
                total_pop = lga_final['population_total'].sum()
                self.logger.info(f"Total population: {total_pop:,}")
            
            if 'Settlement_Count' in lga_final.columns:
                total_settlements = lga_final['Settlement_Count'].sum()
                self.logger.info(f"Total settlements: {total_settlements:,}")
            
            if 'Health_Facility_Count' in lga_final.columns:
                total_facilities = lga_final['Health_Facility_Count'].sum()
                self.logger.info(f"Total health facilities: {total_facilities:,}")
            
            if 'Area_sqkm' in lga_final.columns:
                total_area = lga_final['Area_sqkm'].sum()
                self.logger.info(f"Total area: {total_area:,.0f} km²")
            
            return lga_final
            
        except Exception as e:
            self.logger.error(f"Error creating final LGA dataset: {e}")
            return gpd.GeoDataFrame()
    
    def calculate_population_density(self, gdf: gpd.GeoDataFrame, 
                                   population_col: str = 'population_total',
                                   area_col: str = 'Area_sqkm') -> gpd.GeoDataFrame:
        """
        Calculate population density (implementation of interface method)
        
        Args:
            gdf: GeoDataFrame with population and area data
            population_col: Name of population column
            area_col: Name of area column
            
        Returns:
            gpd.GeoDataFrame: GeoDataFrame with Pop_Density column added
        """
        try:
            from .population_analyzer import PopulationAnalyzer
            pop_analyzer = PopulationAnalyzer(self.logger)
            return pop_analyzer.calculate_population_density(gdf, population_col, area_col)
            
        except Exception as e:
            self.logger.error(f"Error calculating population density: {e}")
            return gdf
    
    def analyze_spatial_distribution(self, gdf: gpd.GeoDataFrame, 
                                   value_column: str) -> Dict[str, Any]:
        """
        Analyze spatial distribution of values across features
        
        Args:
            gdf: GeoDataFrame with spatial features
            value_column: Column containing values to analyze
            
        Returns:
            Dict[str, Any]: Spatial distribution statistics
        """
        try:
            if gdf.empty or value_column not in gdf.columns:
                return {}
            
            # Basic statistics
            stats = gdf[value_column].describe()
            
            # Spatial statistics
            analysis = {
                'total_features': len(gdf),
                'total_value': float(gdf[value_column].sum()),
                'mean_value': float(stats['mean']),
                'median_value': float(stats['50%']),
                'std_value': float(stats['std']),
                'min_value': float(stats['min']),
                'max_value': float(stats['max'])
            }
            
            # Identify clusters (high/low value areas)
            q75 = stats['75%']
            q25 = stats['25%']
            
            high_value_areas = gdf[gdf[value_column] >= q75]
            low_value_areas = gdf[gdf[value_column] <= q25]
            
            analysis['high_value_areas'] = {
                'count': len(high_value_areas),
                'threshold': float(q75),
                'total_value': float(high_value_areas[value_column].sum())
            }
            
            analysis['low_value_areas'] = {
                'count': len(low_value_areas),
                'threshold': float(q25),
                'total_value': float(low_value_areas[value_column].sum())
            }
            
            # State-level aggregation if state column exists
            if 'state_name' in gdf.columns:
                state_stats = gdf.groupby('state_name')[value_column].agg(['sum', 'mean', 'count'])
                analysis['by_state'] = state_stats.to_dict('index')
            
            return analysis
            
        except Exception as e:
            self.logger.error(f"Error analyzing spatial distribution: {e}")
            return {}


if __name__ == "__main__":
    # Test the SpatialJoinAnalyzer
    analyzer = SpatialJoinAnalyzer()
    
    print("Testing SpatialJoinAnalyzer...")
    
    # Create sample data for testing
    print("\n1. Creating sample boundary data...")
    from shapely.geometry import box
    
    # Sample LGA boundaries
    boundaries_data = {
        'lganame': ['Lagos Island', 'Kano Municipal', 'Abuja Municipal'],
        'statename': ['Lagos', 'Kano', 'FCT']
    }
    
    boundaries_geom = [
        box(3.3, 6.4, 3.5, 6.6),  # Lagos Island
        box(8.4, 11.9, 8.7, 12.1),  # Kano Municipal
        box(7.3, 8.9, 7.6, 9.1)   # Abuja Municipal
    ]
    
    boundaries_gdf = gpd.GeoDataFrame(boundaries_data, geometry=boundaries_geom, crs='EPSG:4326')
    
    # Sample settlement points
    print("\n2. Creating sample settlement data...")
    settlements_data = {
        'name': ['Settlement A', 'Settlement B', 'Settlement C', 'Settlement D'],
        'statename': ['Lagos', 'Lagos', 'Kano', 'FCT']
    }
    
    settlements_geom = gpd.points_from_xy(
        [3.35, 3.45, 8.5, 7.4],  # longitudes
        [6.45, 6.55, 12.0, 9.0]  # latitudes
    )
    
    settlements_gdf = gpd.GeoDataFrame(settlements_data, geometry=settlements_geom, crs='EPSG:4326')
    
    # Test point counting
    print("\n3. Testing point counting...")
    boundaries_with_counts = analyzer.count_points_in_polygons(boundaries_gdf, settlements_gdf)
    print(f"Settlement counts: {boundaries_with_counts['Settlement_Count'].tolist()}")
    
    # Test spatial join
    print("\n4. Testing spatial join...")
    joined = analyzer.spatial_join(settlements_gdf, boundaries_gdf, how='left')
    print(f"Spatial join result: {len(joined)} features")
    
    print("\nSpatialJoinAnalyzer test completed!")