"""
SpatialAnalyzer for spatial joins, population analysis, and settlement counting
"""

import geopandas as gpd
import pandas as pd
import numpy as np
from shapely.geometry import Point, Polygon
import logging
from typing import List, Dict, Any, Optional, Tuple, Union

try:
    from .interfaces import SpatialAnalyzerInterface
    from .models import (
        GeoPoDe_PopulationRecord,
        GRID3_HealthFacility,
        GRID3_Settlement,
        LGA_AnalysisResult
    )
    from .geospatial_processor import GeospatialProcessor
except ImportError:
    from interfaces import SpatialAnalyzerInterface
    from models import (
        GeoPoDe_PopulationRecord,
        GRID3_HealthFacility,
        GRID3_Settlement,
        LGA_AnalysisResult
    )
    from geospatial_processor import GeospatialProcessor


class SpatialAnalyzer(SpatialAnalyzerInterface):
    """
    Performs spatial joins, population analysis, and settlement counting
    """
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        """Initialize SpatialAnalyzer"""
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
            right_gdf: Right GeoDataFrame (join)
            how: Type of join ('inner', 'left', 'right')
            predicate: Spatial predicate ('intersects', 'contains', 'within')
            
        Returns:
            gpd.GeoDataFrame: Spatially joined GeoDataFrame
        """
        try:
            self.logger.info(f"Performing spatial join: {len(left_gdf)} x {len(right_gdf)} features")
            
            # Ensure both GeoDataFrames have the same CRS
            if left_gdf.crs != right_gdf.crs:
                self.logger.info("Standardizing CRS for spatial join")
                right_gdf = right_gdf.to_crs(left_gdf.crs)
            
            # Perform spatial join
            joined = gpd.sjoin(left_gdf, right_gdf, how=how, predicate=predicate)
            
            self.logger.info(f"Spatial join completed: {len(joined)} resulting features")
            
            return joined
            
        except Exception as e:
            self.logger.error(f"Error in spatial join: {e}")
            return left_gdf
    
    def count_points_in_polygons(self, polygons: gpd.GeoDataFrame, 
                                points: gpd.GeoDataFrame,
                                count_column: str = "Settlement_Count") -> gpd.GeoDataFrame:
        """
        Count points within each polygon
        
        Args:
            polygons: GeoDataFrame with polygon geometries
            points: GeoDataFrame with point geometries
            count_column: Name of column to store counts
            
        Returns:
            gpd.GeoDataFrame: Polygons with point counts
        """
        try:
            self.logger.info(f"Counting {len(points)} points in {len(polygons)} polygons")
            
            # Ensure same CRS
            if polygons.crs != points.crs:
                points = points.to_crs(polygons.crs)
            
            # Perform spatial join to get point-polygon relationships
            joined = gpd.sjoin(points, polygons, how='inner', predicate='within')
            
            # Count points per polygon
            if 'index_right' in joined.columns:
                counts = joined.groupby('index_right').size()
            else:
                # Fallback: use polygon index
                polygon_indices = joined.index.get_level_values(1) if isinstance(joined.index, pd.MultiIndex) else joined.index
                counts = pd.Series(polygon_indices).value_counts()
            
            # Add counts to polygons
            result_polygons = polygons.copy()
            result_polygons[count_column] = 0  # Initialize with 0
            
            # Update counts for polygons that have points
            for idx, count in counts.items():
                if idx < len(result_polygons):
                    result_polygons.loc[idx, count_column] = count
            
            total_counted = result_polygons[count_column].sum()
            self.logger.info(f"Point counting completed: {total_counted} points assigned to polygons")
            
            return result_polygons
            
        except Exception as e:
            self.logger.error(f"Error counting points in polygons: {e}")
            # Return original polygons with zero counts
            result = polygons.copy()
            result[count_column] = 0
            return result
    
    def calculate_population_density(self, gdf: gpd.GeoDataFrame, 
                                   population_col: str, 
                                   area_col: str,
                                   density_col: str = "Pop_Density") -> gpd.GeoDataFrame:
        """
        Calculate population density
        
        Args:
            gdf: GeoDataFrame with population and area data
            population_col: Name of population column
            area_col: Name of area column (in km²)
            density_col: Name of density column to create
            
        Returns:
            gpd.GeoDataFrame: GeoDataFrame with population density
        """
        try:
            result_gdf = gdf.copy()
            
            # Calculate density (population per km²)
            valid_area = (result_gdf[area_col] > 0) & result_gdf[area_col].notna()
            
            result_gdf[density_col] = 0.0
            result_gdf.loc[valid_area, density_col] = (
                result_gdf.loc[valid_area, population_col] / result_gdf.loc[valid_area, area_col]
            )
            
            # Handle infinite or very large values
            result_gdf[density_col] = result_gdf[density_col].replace([np.inf, -np.inf], 0)
            
            density_stats = result_gdf[density_col].describe()
            self.logger.info(f"Population density calculated: min={density_stats['min']:.2f}, "
                           f"max={density_stats['max']:.2f}, mean={density_stats['mean']:.2f} people/km²")
            
            return result_gdf
            
        except Exception as e:
            self.logger.error(f"Error calculating population density: {e}")
            result = gdf.copy()
            result[density_col] = 0.0
            return result
    
    def create_lga_boundaries_from_population_data(self, population_records: List[GeoPoDe_PopulationRecord]) -> gpd.GeoDataFrame:
        """
        Create LGA boundaries from population data (placeholder geometries for each LGA)

        Args:
            population_records: List of population records with LGA information

        Returns:
            gpd.GeoDataFrame: GeoDataFrame with LGA boundary geometries
        """
        try:
            # Extract unique LGA information from population data
            lga_data = []
            for record in population_records:
                lga_data.append({
                    'state': record.state,
                    'lga': record.lga,
                    'population_total': record.population_total,
                    'location_id': record.location_id
                })

            lga_df = pd.DataFrame(lga_data)

            # Create placeholder geometries for each LGA
            # Group by state and create approximate boundaries
            state_centers = {
                'Abia': (7.365, 5.532),
                'Adamawa': (12.276, 9.326),
                'Akwa Ibom': (7.973, 4.905),
                'Anambra': (6.965, 6.220),
                'Bauchi': (10.315, 11.679),
                'Bayelsa': (6.270, 4.922),
                'Benue': (8.129, 7.336),
                'Borno': (11.833, 10.452),
                'Cross River': (8.347, 5.870),
                'Delta': (5.890, 5.673),
                'Ebonyi': (7.957, 6.264),
                'Edo': (6.340, 6.605),
                'Ekiti': (7.719, 7.630),
                'Enugu': (7.486, 6.458),
                'FCT': (7.495, 9.057),
                'Gombe': (10.289, 10.290),
                'Imo': (7.029, 5.572),
                'Jigawa': (9.562, 11.609),
                'Kaduna': (7.440, 10.101),
                'Kano': (8.516, 11.747),
                'Katsina': (7.601, 12.325),
                'Kebbi': (4.199, 11.748),
                'Kogi': (6.726, 7.802),
                'Kwara': (4.540, 8.967),
                'Lagos': (3.379, 6.524),
                'Nasarawa': (8.499, 8.438),
                'Niger': (5.432, 9.930),
                'Ogun': (3.584, 7.160),
                'Ondo': (5.160, 7.250),
                'Osun': (4.540, 7.790),
                'Oyo': (3.947, 7.377),
                'Plateau': (9.929, 9.218),
                'Rivers': (6.920, 4.810),
                'Sokoto': (5.231, 12.915),
                'Taraba': (10.361, 7.873),
                'Yobe': (11.748, 12.228),
                'Zamfara': (6.162, 12.122)
            }

            geometries = []
            for _, row in lga_df.iterrows():
                state_name = row.get('state', '').strip()
                if state_name in state_centers:
                    lon, lat = state_centers[state_name]
                    # Create a small square around the state center as placeholder for LGA
                    size = 0.05  # smaller size for LGAs
                    poly = Polygon([
                        (lon - size, lat - size),
                        (lon + size, lat - size),
                        (lon + size, lat + size),
                        (lon - size, lat + size)
                    ])
                    geometries.append(poly)
                else:
                    # Default placeholder geometry
                    geometries.append(Polygon([(0, 0), (0.1, 0), (0.1, 0.1), (0, 0.1)]))

            gdf = gpd.GeoDataFrame(lga_df, geometry=geometries, crs='EPSG:4326')

            self.logger.info(f"Created {len(gdf)} LGA boundaries from population data")

            return gdf

        except Exception as e:
            self.logger.error(f"Error creating LGA boundaries from population data: {e}")
            return gpd.GeoDataFrame()
    
    def join_population_to_boundaries(self, 
                                    population_records: List[GeoPoDe_PopulationRecord],
                                    boundaries_gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
        """
        Join population data to boundary polygons by LGA name
        
        Args:
            population_records: List of population records
            boundaries_gdf: GeoDataFrame with boundary polygons
            
        Returns:
            gpd.GeoDataFrame: Boundaries with population data
        """
        try:
            # Convert population records to DataFrame
            pop_data = []
            for record in population_records:
                pop_data.append({
                    'state': record.state,
                    'lga': record.lga,
                    'population_total': record.population_total,
                    'location_id': record.location_id
                })
            
            pop_df = pd.DataFrame(pop_data)
            
            # Aggregate population by LGA (in case of duplicates)
            pop_agg = pop_df.groupby(['state', 'lga']).agg({
                'population_total': 'sum',
                'location_id': 'first'
            }).reset_index()
            
            self.logger.info(f"Aggregated population data: {len(pop_agg)} LGAs")
            
            # Join with boundaries
            # First try exact LGA name match
            result_gdf = boundaries_gdf.copy()
            result_gdf['population_total'] = 0
            result_gdf['location_id'] = ''
            
            # Simple name-based join (could be improved with fuzzy matching)
            for idx, boundary_row in result_gdf.iterrows():
                boundary_state = str(boundary_row.get('statename', '')).strip()
                
                # Find matching population data
                state_matches = pop_agg[pop_agg['state'].str.contains(boundary_state, case=False, na=False)]
                
                if len(state_matches) > 0:
                    # Take the first match or sum all matches for the state
                    total_pop = state_matches['population_total'].sum()
                    result_gdf.loc[idx, 'population_total'] = total_pop
                    result_gdf.loc[idx, 'location_id'] = state_matches.iloc[0]['location_id']
            
            matched_count = (result_gdf['population_total'] > 0).sum()
            self.logger.info(f"Population join completed: {matched_count}/{len(result_gdf)} boundaries matched")
            
            return result_gdf
            
        except Exception as e:
            self.logger.error(f"Error joining population to boundaries: {e}")
            result = boundaries_gdf.copy()
            result['population_total'] = 0
            return result
    
    def create_final_analysis_dataset(self,
                                    population_records: List[GeoPoDe_PopulationRecord],
                                    settlement_records: List[GRID3_Settlement]) -> gpd.GeoDataFrame:
        """
        Create final LGA analysis dataset with population, settlements, and boundaries

        Args:
            population_records: Population data
            settlement_records: Settlement data

        Returns:
            gpd.GeoDataFrame: Final analysis dataset
        """
        try:
            self.logger.info("Creating final analysis dataset...")

            # Create LGA boundary geometries from population data
            boundaries_gdf = self.create_lga_boundaries_from_population_data(population_records)

            # Population data is already included in boundaries_gdf
            with_population = boundaries_gdf
            
            # Calculate areas
            with_area = self.processor.calculate_area(with_population)
            
            # Create settlement points
            settlement_data = []
            for settlement in settlement_records[:10000]:  # Sample for performance
                if settlement.latitude != 0 and settlement.longitude != 0:
                    settlement_data.append({
                        'name': settlement.name,
                        'state': settlement.state,
                        'lga': settlement.lga,
                        'geometry': Point(settlement.longitude, settlement.latitude)
                    })
            
            if settlement_data:
                settlements_gdf = gpd.GeoDataFrame(settlement_data, crs='EPSG:4326')
                
                # Count settlements in boundaries
                with_settlements = self.count_points_in_polygons(with_area, settlements_gdf)
            else:
                with_settlements = with_area.copy()
                with_settlements['Settlement_Count'] = 0
            
            # Calculate population density
            final_gdf = self.calculate_population_density(
                with_settlements, 
                'population_total', 
                'Area_sqkm'
            )
            
            # Add health facility count (placeholder)
            final_gdf['health_facility_count'] = 0
            
            self.logger.info(f"Final analysis dataset created: {len(final_gdf)} LGAs")
            
            return final_gdf
            
        except Exception as e:
            self.logger.error(f"Error creating final analysis dataset: {e}")
            return gpd.GeoDataFrame()
    
    def get_analysis_summary(self, analysis_gdf: gpd.GeoDataFrame) -> Dict[str, Any]:
        """
        Get summary statistics of analysis results
        
        Args:
            analysis_gdf: Final analysis GeoDataFrame
            
        Returns:
            Dict[str, Any]: Summary statistics
        """
        try:
            summary = {
                'total_lgas': len(analysis_gdf),
                'total_population': analysis_gdf['population_total'].sum(),
                'total_settlements': analysis_gdf['Settlement_Count'].sum(),
                'total_area_sqkm': analysis_gdf['Area_sqkm'].sum(),
                'population_density_stats': {
                    'min': analysis_gdf['Pop_Density'].min(),
                    'max': analysis_gdf['Pop_Density'].max(),
                    'mean': analysis_gdf['Pop_Density'].mean(),
                    'median': analysis_gdf['Pop_Density'].median()
                },
                'states_covered': analysis_gdf['statename'].nunique() if 'statename' in analysis_gdf.columns else 0
            }
            
            return summary
            
        except Exception as e:
            self.logger.error(f"Error generating analysis summary: {e}")
            return {}


if __name__ == "__main__":
    # Test the SpatialAnalyzer
    analyzer = SpatialAnalyzer()
    
    print("Testing SpatialAnalyzer...")
    
    # Test with sample data
    print("\n1. Testing point counting in polygons...")
    
    # Create sample polygons
    poly1 = Polygon([(0, 0), (2, 0), (2, 2), (0, 2)])
    poly2 = Polygon([(3, 3), (5, 3), (5, 5), (3, 5)])
    
    polygons = gpd.GeoDataFrame({
        'name': ['Polygon A', 'Polygon B'],
        'type': ['Urban', 'Rural']
    }, geometry=[poly1, poly2], crs='EPSG:4326')
    
    # Create sample points
    points = gpd.GeoDataFrame({
        'name': ['Point 1', 'Point 2', 'Point 3', 'Point 4'],
        'value': [1, 2, 3, 4]
    }, geometry=[Point(1, 1), Point(1.5, 1.5), Point(4, 4), Point(6, 6)], crs='EPSG:4326')
    
    with_counts = analyzer.count_points_in_polygons(polygons, points)
    print(f"Point counts: {with_counts['Settlement_Count'].tolist()}")
    
    # Test population density calculation
    print("\n2. Testing population density calculation...")
    
    sample_data = gpd.GeoDataFrame({
        'name': ['Area A', 'Area B'],
        'population': [10000, 5000],
        'area_km2': [100, 50]
    }, geometry=[poly1, poly2], crs='EPSG:4326')
    
    with_density = analyzer.calculate_population_density(sample_data, 'population', 'area_km2')
    print(f"Population densities: {with_density['Pop_Density'].tolist()}")
    
    print("\nSpatialAnalyzer test completed!")