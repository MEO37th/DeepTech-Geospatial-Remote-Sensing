"""
Improved Nigeria Population Analysis using actual shapefile data
"""

import geopandas as gpd
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
from pathlib import Path
import logging
from typing import Dict, Any, Optional
import contextily as ctx
from matplotlib.colors import LinearSegmentedColormap
import mapclassify

# Setup paths
RAW_DATA_DIR = Path("01_raw_data")
PROCESSED_DATA_DIR = Path("02_processed_data")
FINAL_MAPS_DIR = Path("04_final_maps")

# Ensure directories exist
PROCESSED_DATA_DIR.mkdir(exist_ok=True)
FINAL_MAPS_DIR.mkdir(exist_ok=True)

class ImprovedNigeriaAnalysis:
    """
    Improved analysis using actual shapefile boundaries
    """
    
    def __init__(self):
        self.logger = self._setup_logger()
        self.lga_boundaries = None
        self.health_facilities = None
        self.settlements = None
        self.population_data = None
        self.final_analysis = None
        
    def _setup_logger(self):
        """Setup logger"""
        logging.basicConfig(level=logging.INFO)
        return logging.getLogger(__name__)
    
    def load_all_data(self):
        """Load all datasets using actual shapefiles"""
        self.logger.info("Loading all datasets...")
        
        # Load LGA boundaries (actual shapefile)
        lga_shp_path = RAW_DATA_DIR / "NGA_LGA_Boundaries_2_-5383648833805565856" / "grid3_nga_boundary_vacclgas.shp"
        if lga_shp_path.exists():
            self.lga_boundaries = gpd.read_file(lga_shp_path)
            self.logger.info(f"Loaded {len(self.lga_boundaries)} LGA boundaries")
            self.logger.info(f"LGA columns: {list(self.lga_boundaries.columns)}")
        
        # Load health facilities (actual shapefile)
        health_shp_path = RAW_DATA_DIR / "GRID3_NGA_health_facilities_v2_0_-7782622226219335882" / "GRID3_NGA_health_facilities_v2_0.shp"
        if health_shp_path.exists():
            self.health_facilities = gpd.read_file(health_shp_path)
            self.logger.info(f"Loaded {len(self.health_facilities)} health facilities")
            self.logger.info(f"Health facilities columns: {list(self.health_facilities.columns)}")
        
        # Load settlements (existing shapefile)
        settlements_shp_path = RAW_DATA_DIR / "Settlements_in_Nigeria_-238198433911178935" / "grid3_nga_settlementpt.shp"
        if settlements_shp_path.exists():
            self.settlements = gpd.read_file(settlements_shp_path)
            self.logger.info(f"Loaded {len(self.settlements)} settlements")
            self.logger.info(f"Settlements columns: {list(self.settlements.columns)}")
        
        # Load population data (Excel)
        pop_excel_path = RAW_DATA_DIR / "GeoPoDe_NGA_Population_20250918194840.xlsx"
        if pop_excel_path.exists():
            # Read Excel file, skipping header rows
            pop_df = pd.read_excel(pop_excel_path, skiprows=4)
            self.population_data = self._process_population_data(pop_df)
            self.logger.info(f"Loaded {len(self.population_data)} population records")
    
    def _process_population_data(self, df):
        """Process population data from Excel"""
        processed_data = []
        
        for idx, row in df.iterrows():
            try:
                # Skip rows that don't have valid data
                if pd.isna(row.iloc[0]) or str(row.iloc[0]).strip() == '':
                    continue
                
                # Extract data from columns
                state_code = str(row.iloc[0]) if not pd.isna(row.iloc[0]) else ''
                state_name = str(row.iloc[1]) if len(row) > 1 and not pd.isna(row.iloc[1]) else ''
                lga_code = str(row.iloc[2]) if len(row) > 2 and not pd.isna(row.iloc[2]) else ''
                lga_name = str(row.iloc[3]) if len(row) > 3 and not pd.isna(row.iloc[3]) else ''
                
                # Try to get population from various possible columns
                population = 0
                for col_idx in range(4, min(len(row), 9)):
                    try:
                        if not pd.isna(row.iloc[col_idx]):
                            pop_val = str(row.iloc[col_idx]).replace(',', '').strip()
                            if pop_val.isdigit():
                                population = int(pop_val)
                                break
                    except:
                        continue
                
                if state_name and population > 0:
                    processed_data.append({
                        'state_code': state_code,
                        'state_name': state_name,
                        'lga_code': lga_code,
                        'lga_name': lga_name,
                        'population': population
                    })
                    
            except Exception as e:
                continue
        
        return pd.DataFrame(processed_data)
    
    def perform_spatial_analysis(self):
        """Perform comprehensive spatial analysis"""
        self.logger.info("Performing spatial analysis...")
        
        if self.lga_boundaries is None:
            self.logger.error("LGA boundaries not loaded")
            return
        
        # Start with LGA boundaries
        analysis_gdf = self.lga_boundaries.copy()
        
        # Ensure CRS is set
        if analysis_gdf.crs is None:
            analysis_gdf = analysis_gdf.set_crs('EPSG:4326')
        
        # Calculate area in square kilometers
        analysis_gdf_utm = analysis_gdf.to_crs('EPSG:32632')  # UTM Zone 32N
        analysis_gdf['Area_sqkm'] = analysis_gdf_utm.geometry.area / 1_000_000
        
        # Join population data
        if self.population_data is not None:
            analysis_gdf = self._join_population_data(analysis_gdf)
        
        # Count settlements in each LGA
        if self.settlements is not None:
            analysis_gdf = self._count_settlements(analysis_gdf)
        
        # Count health facilities in each LGA
        if self.health_facilities is not None:
            analysis_gdf = self._count_health_facilities(analysis_gdf)
        
        # Calculate population density
        analysis_gdf['Pop_Density'] = 0.0
        valid_area = (analysis_gdf['Area_sqkm'] > 0) & analysis_gdf['Area_sqkm'].notna()
        if 'Population' in analysis_gdf.columns:
            analysis_gdf.loc[valid_area, 'Pop_Density'] = (
                analysis_gdf.loc[valid_area, 'Population'] / analysis_gdf.loc[valid_area, 'Area_sqkm']
            )
        
        self.final_analysis = analysis_gdf
        self.logger.info(f"Spatial analysis completed for {len(analysis_gdf)} LGAs")
        
        return analysis_gdf
    
    def _join_population_data(self, gdf):
        """Join population data to LGA boundaries"""
        if self.population_data is None:
            return gdf
        
        # Aggregate population by state (since we don't have exact LGA matches)
        state_pop = self.population_data.groupby('state_name')['population'].sum().reset_index()
        
        # Try to match states
        gdf['Population'] = 0
        
        for idx, row in gdf.iterrows():
            state_name = row.get('statename', row.get('state', ''))
            
            # Find matching population data
            matches = state_pop[state_pop['state_name'].str.contains(state_name, case=False, na=False)]
            if len(matches) > 0:
                # Distribute population equally among LGAs in the state
                state_lgas = gdf[gdf.get('statename', gdf.get('state', '')) == state_name]
                pop_per_lga = matches.iloc[0]['population'] / len(state_lgas)
                gdf.loc[idx, 'Population'] = pop_per_lga
        
        return gdf
    
    def _count_settlements(self, gdf):
        """Count settlements in each LGA"""
        if self.settlements is None:
            gdf['Settlement_Count'] = 0
            return gdf
        
        # Ensure same CRS
        settlements = self.settlements.to_crs(gdf.crs)
        
        # Spatial join to count settlements
        joined = gpd.sjoin(settlements, gdf, how='inner', predicate='within')
        settlement_counts = joined.groupby('index_right').size()
        
        gdf['Settlement_Count'] = 0
        for idx, count in settlement_counts.items():
            if idx < len(gdf):
                gdf.loc[idx, 'Settlement_Count'] = count
        
        self.logger.info(f"Counted settlements: {gdf['Settlement_Count'].sum()} total")
        return gdf
    
    def _count_health_facilities(self, gdf):
        """Count health facilities in each LGA"""
        if self.health_facilities is None:
            gdf['Health_Facility_Count'] = 0
            return gdf
        
        # Ensure same CRS
        facilities = self.health_facilities.to_crs(gdf.crs)
        
        # Spatial join to count facilities
        joined = gpd.sjoin(facilities, gdf, how='inner', predicate='within')
        facility_counts = joined.groupby('index_right').size()
        
        gdf['Health_Facility_Count'] = 0
        for idx, count in facility_counts.items():
            if idx < len(gdf):
                gdf.loc[idx, 'Health_Facility_Count'] = count
        
        self.logger.info(f"Counted health facilities: {gdf['Health_Facility_Count'].sum()} total")
        return gdf
    
    def create_comprehensive_maps(self):
        """Create comprehensive maps using the actual boundary data"""
        if self.final_analysis is None:
            self.logger.error("No analysis data available for mapping")
            return
        
        # 1. Population Density Map
        self._create_population_density_map()
        
        # 2. Settlement Distribution Map
        self._create_settlement_map()
        
        # 3. Health Facilities Map
        self._create_health_facilities_map()
        
        # 4. Multi-layer Comprehensive Map
        self._create_comprehensive_map()
        
        # 5. Dashboard with Statistics
        self._create_analysis_dashboard()
    
    def _create_population_density_map(self):
        """Create population density choropleth map"""
        fig, ax = plt.subplots(1, 1, figsize=(16, 12))
        
        # Filter data with population > 0
        data_with_pop = self.final_analysis[self.final_analysis['Pop_Density'] > 0]
        data_no_pop = self.final_analysis[self.final_analysis['Pop_Density'] <= 0]
        
        if len(data_with_pop) > 0:
            # Create classification
            classifier = mapclassify.Quantiles(data_with_pop['Pop_Density'], k=7)
            
            # Plot with classification
            data_with_pop.plot(column='Pop_Density', ax=ax, cmap='YlOrRd', 
                             scheme='quantiles', k=7, legend=True,
                             edgecolor='white', linewidth=0.3, alpha=0.8)
        
        # Plot areas with no population data in gray
        if len(data_no_pop) > 0:
            data_no_pop.plot(ax=ax, color='lightgray', edgecolor='white', 
                           linewidth=0.3, alpha=0.5)
        
        ax.set_title('Nigeria Population Density by LGA', fontsize=16, fontweight='bold', pad=20)
        ax.set_axis_off()
        
        # Add north arrow and scale
        self._add_map_elements(ax)
        
        plt.tight_layout()
        plt.savefig(FINAL_MAPS_DIR / 'Nigeria_Population_Density_Improved.png', 
                   dpi=300, bbox_inches='tight', facecolor='white')
        plt.close()
        
        self.logger.info("Created improved population density map")
    
    def _create_settlement_map(self):
        """Create settlement distribution map"""
        fig, ax = plt.subplots(1, 1, figsize=(16, 12))
        
        # Plot LGA boundaries
        self.final_analysis.plot(column='Settlement_Count', ax=ax, cmap='Greens',
                               legend=True, edgecolor='white', linewidth=0.3)
        
        # Overlay settlement points (sample for performance)
        if self.settlements is not None:
            settlements_sample = self.settlements.sample(min(5000, len(self.settlements)))
            settlements_sample.plot(ax=ax, color='red', markersize=0.5, alpha=0.6)
        
        ax.set_title('Nigeria Settlement Distribution', fontsize=16, fontweight='bold', pad=20)
        ax.set_axis_off()
        
        self._add_map_elements(ax)
        
        plt.tight_layout()
        plt.savefig(FINAL_MAPS_DIR / 'Nigeria_Settlement_Distribution_Improved.png', 
                   dpi=300, bbox_inches='tight', facecolor='white')
        plt.close()
        
        self.logger.info("Created improved settlement distribution map")
    
    def _create_health_facilities_map(self):
        """Create health facilities distribution map"""
        fig, ax = plt.subplots(1, 1, figsize=(16, 12))
        
        # Plot LGA boundaries
        self.final_analysis.plot(column='Health_Facility_Count', ax=ax, cmap='Blues',
                               legend=True, edgecolor='white', linewidth=0.3)
        
        # Overlay health facility points (sample for performance)
        if self.health_facilities is not None:
            facilities_sample = self.health_facilities.sample(min(2000, len(self.health_facilities)))
            facilities_sample.plot(ax=ax, color='darkred', markersize=1, alpha=0.7)
        
        ax.set_title('Nigeria Health Facilities Distribution', fontsize=16, fontweight='bold', pad=20)
        ax.set_axis_off()
        
        self._add_map_elements(ax)
        
        plt.tight_layout()
        plt.savefig(FINAL_MAPS_DIR / 'Nigeria_Health_Facilities_Improved.png', 
                   dpi=300, bbox_inches='tight', facecolor='white')
        plt.close()
        
        self.logger.info("Created improved health facilities map")
    
    def _create_comprehensive_map(self):
        """Create comprehensive multi-layer map"""
        fig, ax = plt.subplots(1, 1, figsize=(20, 16))
        
        # Base layer - LGA boundaries with population density
        data_with_pop = self.final_analysis[self.final_analysis['Pop_Density'] > 0]
        data_no_pop = self.final_analysis[self.final_analysis['Pop_Density'] <= 0]
        
        if len(data_with_pop) > 0:
            data_with_pop.plot(column='Pop_Density', ax=ax, cmap='YlOrRd', 
                             alpha=0.7, edgecolor='white', linewidth=0.2)
        
        if len(data_no_pop) > 0:
            data_no_pop.plot(ax=ax, color='lightgray', alpha=0.5, 
                           edgecolor='white', linewidth=0.2)
        
        # Overlay settlements (sample)
        if self.settlements is not None:
            settlements_sample = self.settlements.sample(min(3000, len(self.settlements)))
            settlements_sample.plot(ax=ax, color='green', markersize=0.3, alpha=0.6, label='Settlements')
        
        # Overlay health facilities (sample)
        if self.health_facilities is not None:
            facilities_sample = self.health_facilities.sample(min(1000, len(self.health_facilities)))
            facilities_sample.plot(ax=ax, color='red', markersize=1, alpha=0.8, label='Health Facilities')
        
        ax.set_title('Nigeria Comprehensive Analysis Map\nPopulation Density, Settlements & Health Facilities', 
                    fontsize=18, fontweight='bold', pad=30)
        ax.set_axis_off()
        
        # Add legend
        ax.legend(loc='lower left', bbox_to_anchor=(0.02, 0.02))
        
        self._add_map_elements(ax)
        
        plt.tight_layout()
        plt.savefig(FINAL_MAPS_DIR / 'Nigeria_Comprehensive_Analysis.png', 
                   dpi=300, bbox_inches='tight', facecolor='white')
        plt.close()
        
        self.logger.info("Created comprehensive analysis map")
    
    def _create_analysis_dashboard(self):
        """Create analysis dashboard with statistics"""
        fig = plt.figure(figsize=(24, 16))
        
        # Main map (left side, larger)
        ax_map = plt.subplot2grid((4, 4), (0, 0), colspan=3, rowspan=4)
        
        # Plot population density
        data_with_pop = self.final_analysis[self.final_analysis['Pop_Density'] > 0]
        data_no_pop = self.final_analysis[self.final_analysis['Pop_Density'] <= 0]
        
        if len(data_with_pop) > 0:
            data_with_pop.plot(column='Pop_Density', ax=ax_map, cmap='YlOrRd', 
                             alpha=0.8, edgecolor='white', linewidth=0.3)
        
        if len(data_no_pop) > 0:
            data_no_pop.plot(ax=ax_map, color='lightgray', alpha=0.5, 
                           edgecolor='white', linewidth=0.3)
        
        ax_map.set_title('Nigeria Population Analysis Dashboard', fontsize=20, fontweight='bold', pad=20)
        ax_map.set_axis_off()
        
        # Statistics panels (right side)
        self._add_stats_panels(fig)
        
        plt.tight_layout()
        plt.savefig(FINAL_MAPS_DIR / 'Nigeria_Analysis_Dashboard_Improved.png', 
                   dpi=300, bbox_inches='tight', facecolor='white')
        plt.close()
        
        self.logger.info("Created improved analysis dashboard")
    
    def _add_stats_panels(self, fig):
        """Add statistics panels to dashboard"""
        # Calculate statistics
        stats = self._calculate_statistics()
        
        # Panel 1: Basic Statistics
        ax1 = plt.subplot2grid((4, 4), (0, 3))
        self._create_stats_panel(ax1, "Basic Statistics", {
            'Total LGAs': f"{len(self.final_analysis):,}",
            'Total Population': f"{stats['total_population']:,}",
            'Total Area': f"{stats['total_area']:.0f} km²"
        })
        
        # Panel 2: Density Statistics
        ax2 = plt.subplot2grid((4, 4), (1, 3))
        self._create_stats_panel(ax2, "Population Density", {
            'Max Density': f"{stats['max_density']:.1f} /km²",
            'Avg Density': f"{stats['avg_density']:.1f} /km²",
            'Min Density': f"{stats['min_density']:.1f} /km²"
        })
        
        # Panel 3: Infrastructure
        ax3 = plt.subplot2grid((4, 4), (2, 3))
        self._create_stats_panel(ax3, "Infrastructure", {
            'Total Settlements': f"{stats['total_settlements']:,}",
            'Health Facilities': f"{stats['total_health_facilities']:,}",
            'Avg per LGA': f"{stats['avg_facilities_per_lga']:.1f}"
        })
        
        # Panel 4: Coverage
        ax4 = plt.subplot2grid((4, 4), (3, 3))
        self._create_stats_panel(ax4, "Coverage Analysis", {
            'States Covered': f"{stats['states_covered']}",
            'LGAs with Data': f"{stats['lgas_with_data']}",
            'Data Completeness': f"{stats['data_completeness']:.1f}%"
        })
    
    def _create_stats_panel(self, ax, title, stats_dict):
        """Create individual statistics panel"""
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        
        # Title
        ax.text(0.5, 0.9, title, ha='center', va='top', fontsize=12, 
               fontweight='bold', transform=ax.transAxes)
        
        # Statistics
        y_pos = 0.7
        for key, value in stats_dict.items():
            ax.text(0.05, y_pos, f"{key}:", ha='left', va='top', 
                   fontsize=10, fontweight='bold', transform=ax.transAxes)
            ax.text(0.95, y_pos, value, ha='right', va='top', 
                   fontsize=10, transform=ax.transAxes)
            y_pos -= 0.15
        
        # Border
        from matplotlib.patches import Rectangle
        rect = Rectangle((0, 0), 1, 1, transform=ax.transAxes, 
                        fill=False, edgecolor='black', linewidth=1)
        ax.add_patch(rect)
        
        ax.set_xticks([])
        ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_visible(False)
    
    def _calculate_statistics(self):
        """Calculate comprehensive statistics"""
        stats = {}
        
        if self.final_analysis is not None:
            stats['total_population'] = self.final_analysis['Population'].sum()
            stats['total_area'] = self.final_analysis['Area_sqkm'].sum()
            stats['max_density'] = self.final_analysis['Pop_Density'].max()
            stats['avg_density'] = self.final_analysis['Pop_Density'].mean()
            stats['min_density'] = self.final_analysis['Pop_Density'].min()
            stats['total_settlements'] = self.final_analysis['Settlement_Count'].sum()
            stats['total_health_facilities'] = self.final_analysis['Health_Facility_Count'].sum()
            stats['avg_facilities_per_lga'] = self.final_analysis['Health_Facility_Count'].mean()
            stats['states_covered'] = self.final_analysis['statename'].nunique() if 'statename' in self.final_analysis.columns else len(self.final_analysis)
            stats['lgas_with_data'] = (self.final_analysis['Population'] > 0).sum()
            stats['data_completeness'] = (stats['lgas_with_data'] / len(self.final_analysis)) * 100
        
        return stats
    
    def _add_map_elements(self, ax):
        """Add north arrow, scale bar, and attribution"""
        # North arrow
        ax.annotate('N', xy=(0.95, 0.95), xycoords='axes fraction',
                   fontsize=14, fontweight='bold', ha='center', va='center',
                   bbox=dict(boxstyle='circle,pad=0.3', facecolor='white', 
                           edgecolor='black', linewidth=1))
        
        ax.annotate('', xy=(0.95, 0.98), xytext=(0.95, 0.92),
                   xycoords='axes fraction', textcoords='axes fraction',
                   arrowprops=dict(arrowstyle='->', lw=2, color='black'))
        
        # Attribution
        ax.text(0.99, 0.01, 'Data: GeoPoDe, GRID3 | Nigeria Population Analysis', 
               transform=ax.transAxes, ha='right', va='bottom', fontsize=8,
               bbox=dict(boxstyle='round,pad=0.3', facecolor='white', alpha=0.8))
    
    def export_results(self):
        """Export analysis results"""
        if self.final_analysis is not None:
            # Export as shapefile
            self.final_analysis.to_file(PROCESSED_DATA_DIR / 'Nigeria_LGA_Analysis_Complete.shp')
            
            # Export as GeoPackage
            self.final_analysis.to_file(PROCESSED_DATA_DIR / 'Nigeria_LGA_Analysis_Complete.gpkg', driver='GPKG')
            
            # Export as CSV (without geometry)
            csv_data = self.final_analysis.drop(columns=['geometry'])
            csv_data.to_csv(PROCESSED_DATA_DIR / 'Nigeria_LGA_Analysis_Complete.csv', index=False)
            
            # Export statistics
            stats = self._calculate_statistics()
            import json
            with open(PROCESSED_DATA_DIR / 'analysis_statistics_complete.json', 'w') as f:
                json.dump(stats, f, indent=2, default=str)
            
            self.logger.info("Exported all analysis results")
    
    def run_complete_analysis(self):
        """Run the complete improved analysis"""
        self.logger.info("Starting improved Nigeria Population Analysis...")
        
        # Load all data
        self.load_all_data()
        
        # Perform spatial analysis
        self.perform_spatial_analysis()
        
        # Create maps
        self.create_comprehensive_maps()
        
        # Export results
        self.export_results()
        
        # Print summary
        self._print_summary()
        
        self.logger.info("Improved analysis completed successfully!")
    
    def _print_summary(self):
        """Print analysis summary"""
        if self.final_analysis is not None:
            stats = self._calculate_statistics()
            
            print("\n" + "="*60)
            print("IMPROVED NIGERIA POPULATION ANALYSIS RESULTS")
            print("="*60)
            print(f"Total LGAs Analyzed: {len(self.final_analysis):,}")
            print(f"Total Population: {stats['total_population']:,}")
            print(f"Total Area: {stats['total_area']:.0f} km²")
            print(f"Average Population Density: {stats['avg_density']:.1f} people/km²")
            print(f"Total Settlements: {stats['total_settlements']:,}")
            print(f"Total Health Facilities: {stats['total_health_facilities']:,}")
            print(f"Data Completeness: {stats['data_completeness']:.1f}%")
            print("="*60)
            print("Generated Maps:")
            print("  - Nigeria_Population_Density_Improved.png")
            print("  - Nigeria_Settlement_Distribution_Improved.png")
            print("  - Nigeria_Health_Facilities_Improved.png")
            print("  - Nigeria_Comprehensive_Analysis.png")
            print("  - Nigeria_Analysis_Dashboard_Improved.png")
            print("="*60)


if __name__ == "__main__":
    # Run the improved analysis
    analysis = ImprovedNigeriaAnalysis()
    analysis.run_complete_analysis()