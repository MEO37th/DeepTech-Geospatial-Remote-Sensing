"""
MapGenerator for creating thematic maps and visualizations
"""

import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import Rectangle
from matplotlib.offsetbox import AnchoredText
import geopandas as gpd
import pandas as pd
import numpy as np
from pathlib import Path
import logging
from typing import Optional, Tuple, Any, Dict, List
import contextily as ctx
from matplotlib.colors import LinearSegmentedColormap
import mapclassify

try:
    from .interfaces import MapGeneratorInterface
    from .config import (
        FINAL_MAPS_DIR,
        POPULATION_DENSITY_COLORMAP,
        POPULATION_DENSITY_CLASSES,
        MAP_DPI,
        MAP_FORMAT
    )
except ImportError:
    from interfaces import MapGeneratorInterface
    from config import (
        FINAL_MAPS_DIR,
        POPULATION_DENSITY_COLORMAP,
        POPULATION_DENSITY_CLASSES,
        MAP_DPI,
        MAP_FORMAT
    )


class MapGenerator(MapGeneratorInterface):
    """
    Creates thematic maps and visualizations for Nigeria population analysis
    """
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        """Initialize MapGenerator"""
        self.logger = logger or self._setup_logger()
        
        # Set up matplotlib for better map rendering
        plt.style.use('default')
        plt.rcParams['figure.dpi'] = 100
        plt.rcParams['savefig.dpi'] = MAP_DPI
        plt.rcParams['font.size'] = 10
        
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
    
    def create_choropleth_map(self, 
                             gdf: gpd.GeoDataFrame, 
                             column: str,
                             title: str = "Nigeria Population Density Map",
                             colormap: str = POPULATION_DENSITY_COLORMAP,
                             classes: int = POPULATION_DENSITY_CLASSES,
                             figsize: Tuple[int, int] = (15, 12)) -> plt.Figure:
        """
        Create a choropleth map
        
        Args:
            gdf: GeoDataFrame with data to map
            column: Column name for choropleth values
            title: Map title
            colormap: Matplotlib colormap name
            classes: Number of classification classes
            figsize: Figure size (width, height)
            
        Returns:
            plt.Figure: Matplotlib figure object
        """
        try:
            self.logger.info(f"Creating choropleth map for column '{column}'")
            
            # Create figure and axis
            fig, ax = plt.subplots(1, 1, figsize=figsize)
            
            # Filter out zero/null values for better classification
            valid_data = gdf[gdf[column] > 0].copy()
            
            if len(valid_data) == 0:
                self.logger.warning(f"No valid data found for column '{column}'")
                # Plot all polygons in gray
                gdf.plot(ax=ax, color='lightgray', edgecolor='white', linewidth=0.5)
            else:
                # Classify data using quantiles for better distribution
                try:
                    classifier = mapclassify.Quantiles(valid_data[column], k=classes)
                    valid_data['classification'] = classifier.yb
                    
                    # Create color map
                    colors = plt.cm.get_cmap(colormap)(np.linspace(0, 1, classes))
                    
                    # Plot classified data
                    for i in range(classes):
                        class_data = valid_data[valid_data['classification'] == i]
                        if len(class_data) > 0:
                            class_data.plot(ax=ax, color=colors[i], edgecolor='white', 
                                          linewidth=0.3, alpha=0.8)
                    
                    # Plot zero/null values in light gray
                    zero_data = gdf[gdf[column] <= 0]
                    if len(zero_data) > 0:
                        zero_data.plot(ax=ax, color='lightgray', edgecolor='white', 
                                     linewidth=0.3, alpha=0.5)
                    
                    # Create legend
                    self._add_choropleth_legend(ax, classifier, colormap, column)
                    
                except Exception as e:
                    self.logger.warning(f"Classification failed, using simple plot: {e}")
                    # Fallback to simple plot
                    gdf.plot(column=column, ax=ax, cmap=colormap, 
                           edgecolor='white', linewidth=0.5, alpha=0.8)
            
            # Set title and clean up axes
            ax.set_title(title, fontsize=16, fontweight='bold', pad=20)
            ax.set_axis_off()
            
            # Set aspect ratio and tight layout
            ax.set_aspect('equal')
            plt.tight_layout()
            
            self.logger.info(f"Choropleth map created successfully")
            
            return fig
            
        except Exception as e:
            self.logger.error(f"Error creating choropleth map: {e}")
            # Return empty figure
            fig, ax = plt.subplots(1, 1, figsize=figsize)
            ax.text(0.5, 0.5, f'Error creating map: {str(e)}', 
                   ha='center', va='center', transform=ax.transAxes)
            return fig
    
    def _add_choropleth_legend(self, ax: plt.Axes, classifier: Any, 
                              colormap: str, column: str) -> None:
        """Add legend to choropleth map"""
        try:
            # Get colors
            colors = plt.cm.get_cmap(colormap)(np.linspace(0, 1, len(classifier.bins)))
            
            # Create legend elements
            legend_elements = []
            for i, (lower, upper, color) in enumerate(zip(classifier.bins[:-1], classifier.bins[1:], colors)):
                if column.lower().contains('density'):
                    label = f'{lower:.0f} - {upper:.0f} people/km²'
                elif column.lower().contains('count'):
                    label = f'{lower:.0f} - {upper:.0f}'
                else:
                    label = f'{lower:.2f} - {upper:.2f}'
                
                legend_elements.append(patches.Patch(color=color, label=label))
            
            # Add legend
            legend = ax.legend(handles=legend_elements, loc='lower left', 
                             bbox_to_anchor=(0.02, 0.02), frameon=True, 
                             fancybox=True, shadow=True, fontsize=9)
            legend.set_title(column.replace('_', ' ').title(), prop={'weight': 'bold'})
            
        except Exception as e:
            self.logger.warning(f"Could not add legend: {e}")
    
    def add_map_elements(self, 
                        ax: plt.Axes, 
                        title: str = "",
                        add_legend: bool = True,
                        add_scalebar: bool = True,
                        add_north_arrow: bool = True) -> plt.Axes:
        """
        Add essential map elements
        
        Args:
            ax: Matplotlib axes object
            title: Map title
            add_legend: Whether to add legend
            add_scalebar: Whether to add scale bar
            add_north_arrow: Whether to add north arrow
            
        Returns:
            plt.Axes: Modified axes object
        """
        try:
            # Add title if provided
            if title:
                ax.set_title(title, fontsize=16, fontweight='bold', pad=20)
            
            # Add north arrow
            if add_north_arrow:
                self._add_north_arrow(ax)
            
            # Add scale bar
            if add_scalebar:
                self._add_scale_bar(ax)
            
            # Add attribution
            self._add_attribution(ax)
            
            return ax
            
        except Exception as e:
            self.logger.error(f"Error adding map elements: {e}")
            return ax
    
    def _add_north_arrow(self, ax: plt.Axes) -> None:
        """Add north arrow to map"""
        try:
            # Simple north arrow using text
            ax.annotate('N', xy=(0.95, 0.95), xycoords='axes fraction',
                       fontsize=14, fontweight='bold', ha='center', va='center',
                       bbox=dict(boxstyle='circle,pad=0.3', facecolor='white', 
                               edgecolor='black', linewidth=1))
            
            # Add arrow
            ax.annotate('', xy=(0.95, 0.98), xytext=(0.95, 0.92),
                       xycoords='axes fraction', textcoords='axes fraction',
                       arrowprops=dict(arrowstyle='->', lw=2, color='black'))
            
        except Exception as e:
            self.logger.warning(f"Could not add north arrow: {e}")
    
    def _add_scale_bar(self, ax: plt.Axes) -> None:
        """Add scale bar to map"""
        try:
            # Simple scale bar (approximate for Nigeria)
            # This is a simplified version - in production, you'd calculate based on map projection
            
            # Add scale bar background
            scale_bar = Rectangle((0.02, 0.02), 0.15, 0.03, 
                                transform=ax.transAxes, facecolor='white', 
                                edgecolor='black', linewidth=1, alpha=0.8)
            ax.add_patch(scale_bar)
            
            # Add scale text
            ax.text(0.095, 0.035, '0        100 km', transform=ax.transAxes,
                   ha='center', va='center', fontsize=8, fontweight='bold')
            
            # Add scale divisions
            for i in range(3):
                x = 0.02 + (i * 0.05)
                ax.axvline(x, ymin=0.02, ymax=0.05, transform=ax.transAxes, 
                          color='black', linewidth=1)
            
        except Exception as e:
            self.logger.warning(f"Could not add scale bar: {e}")
    
    def _add_attribution(self, ax: plt.Axes) -> None:
        """Add data attribution"""
        try:
            attribution_text = ("Data Sources: GeoPoDe (Population), GRID3 (Health Facilities, Settlements, Boundaries)\n"
                              "Generated by Nigeria Population Analysis System")
            
            ax.text(0.99, 0.01, attribution_text, transform=ax.transAxes,
                   ha='right', va='bottom', fontsize=7, style='italic',
                   bbox=dict(boxstyle='round,pad=0.3', facecolor='white', 
                           alpha=0.8, edgecolor='gray'))
            
        except Exception as e:
            self.logger.warning(f"Could not add attribution: {e}")
    
    def export_map(self, 
                  figure: plt.Figure, 
                  output_path: Path,
                  dpi: int = MAP_DPI,
                  format: str = MAP_FORMAT.lower(),
                  bbox_inches: str = 'tight') -> None:
        """
        Export map to file
        
        Args:
            figure: Matplotlib figure to export
            output_path: Path to save the map
            dpi: Resolution in dots per inch
            format: File format ('png', 'pdf', 'svg')
            bbox_inches: Bounding box setting
        """
        try:
            # Ensure output directory exists
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Save figure
            figure.savefig(output_path, dpi=dpi, format=format, 
                          bbox_inches=bbox_inches, facecolor='white', 
                          edgecolor='none', transparent=False)
            
            self.logger.info(f"Map exported to: {output_path}")
            
        except Exception as e:
            self.logger.error(f"Error exporting map: {e}")
    
    def create_multi_layer_map(self, 
                              base_gdf: gpd.GeoDataFrame,
                              points_gdf: Optional[gpd.GeoDataFrame] = None,
                              title: str = "Multi-layer Map",
                              figsize: Tuple[int, int] = (15, 12)) -> plt.Figure:
        """
        Create map with multiple layers
        
        Args:
            base_gdf: Base layer (polygons)
            points_gdf: Points layer (optional)
            title: Map title
            figsize: Figure size
            
        Returns:
            plt.Figure: Matplotlib figure
        """
        try:
            self.logger.info("Creating multi-layer map")
            
            fig, ax = plt.subplots(1, 1, figsize=figsize)
            
            # Plot base layer
            base_gdf.plot(ax=ax, color='lightblue', edgecolor='white', 
                         linewidth=0.5, alpha=0.7)
            
            # Plot points layer if provided
            if points_gdf is not None and len(points_gdf) > 0:
                points_gdf.plot(ax=ax, color='red', markersize=2, alpha=0.6)
                self.logger.info(f"Added {len(points_gdf)} points to map")
            
            # Add map elements
            self.add_map_elements(ax, title)
            
            ax.set_aspect('equal')
            plt.tight_layout()
            
            return fig
            
        except Exception as e:
            self.logger.error(f"Error creating multi-layer map: {e}")
            fig, ax = plt.subplots(1, 1, figsize=figsize)
            ax.text(0.5, 0.5, f'Error creating map: {str(e)}', 
                   ha='center', va='center', transform=ax.transAxes)
            return fig
    
    def create_summary_dashboard(self, 
                               analysis_gdf: gpd.GeoDataFrame,
                               summary_stats: Dict[str, Any]) -> plt.Figure:
        """
        Create summary dashboard with map and statistics
        
        Args:
            analysis_gdf: Analysis results GeoDataFrame
            summary_stats: Summary statistics dictionary
            
        Returns:
            plt.Figure: Dashboard figure
        """
        try:
            self.logger.info("Creating summary dashboard")
            
            # Create figure with subplots
            fig = plt.figure(figsize=(20, 12))
            
            # Main map (left side)
            ax_map = plt.subplot2grid((3, 3), (0, 0), colspan=2, rowspan=3)
            
            # Create choropleth map
            if 'Pop_Density' in analysis_gdf.columns:
                self._plot_choropleth_on_axis(analysis_gdf, 'Pop_Density', ax_map)
            else:
                analysis_gdf.plot(ax=ax_map, color='lightblue', edgecolor='white')
            
            ax_map.set_title('Nigeria Population Density by LGA', fontsize=14, fontweight='bold')
            ax_map.set_axis_off()
            
            # Statistics panels (right side)
            ax_stats1 = plt.subplot2grid((3, 3), (0, 2))
            ax_stats2 = plt.subplot2grid((3, 3), (1, 2))
            ax_stats3 = plt.subplot2grid((3, 3), (2, 2))
            
            # Population statistics
            self._add_stats_panel(ax_stats1, "Population Statistics", {
                'Total Population': f"{summary_stats.get('total_population', 0):,}",
                'Total LGAs': f"{summary_stats.get('total_lgas', 0):,}",
                'States Covered': f"{summary_stats.get('states_covered', 0)}"
            })
            
            # Density statistics
            density_stats = summary_stats.get('population_density_stats', {})
            self._add_stats_panel(ax_stats2, "Density Statistics (people/km²)", {
                'Maximum': f"{density_stats.get('max', 0):.1f}",
                'Average': f"{density_stats.get('mean', 0):.1f}",
                'Minimum': f"{density_stats.get('min', 0):.1f}"
            })
            
            # Settlement statistics
            self._add_stats_panel(ax_stats3, "Settlement Statistics", {
                'Total Settlements': f"{summary_stats.get('total_settlements', 0):,}",
                'Total Area': f"{summary_stats.get('total_area_sqkm', 0):.0f} km²",
                'Avg Density': f"{density_stats.get('mean', 0):.1f} people/km²"
            })
            
            plt.tight_layout()
            
            return fig
            
        except Exception as e:
            self.logger.error(f"Error creating dashboard: {e}")
            fig, ax = plt.subplots(1, 1, figsize=(12, 8))
            ax.text(0.5, 0.5, f'Error creating dashboard: {str(e)}', 
                   ha='center', va='center', transform=ax.transAxes)
            return fig
    
    def _plot_choropleth_on_axis(self, gdf: gpd.GeoDataFrame, column: str, ax: plt.Axes) -> None:
        """Plot choropleth on existing axis"""
        try:
            valid_data = gdf[gdf[column] > 0]
            if len(valid_data) > 0:
                valid_data.plot(column=column, ax=ax, cmap=POPULATION_DENSITY_COLORMAP,
                              edgecolor='white', linewidth=0.3, alpha=0.8)
                
                # Plot zero values in gray
                zero_data = gdf[gdf[column] <= 0]
                if len(zero_data) > 0:
                    zero_data.plot(ax=ax, color='lightgray', edgecolor='white', 
                                 linewidth=0.3, alpha=0.5)
            else:
                gdf.plot(ax=ax, color='lightgray', edgecolor='white')
                
        except Exception as e:
            self.logger.warning(f"Error plotting choropleth: {e}")
            gdf.plot(ax=ax, color='lightblue', edgecolor='white')
    
    def _add_stats_panel(self, ax: plt.Axes, title: str, stats: Dict[str, str]) -> None:
        """Add statistics panel to axis"""
        try:
            ax.set_xlim(0, 1)
            ax.set_ylim(0, 1)
            ax.set_aspect('equal')
            
            # Title
            ax.text(0.5, 0.9, title, ha='center', va='top', fontsize=12, 
                   fontweight='bold', transform=ax.transAxes)
            
            # Statistics
            y_pos = 0.75
            for key, value in stats.items():
                ax.text(0.05, y_pos, f"{key}:", ha='left', va='top', 
                       fontsize=10, fontweight='bold', transform=ax.transAxes)
                ax.text(0.95, y_pos, value, ha='right', va='top', 
                       fontsize=10, transform=ax.transAxes)
                y_pos -= 0.15
            
            # Add border
            rect = Rectangle((0, 0), 1, 1, transform=ax.transAxes, 
                           fill=False, edgecolor='black', linewidth=1)
            ax.add_patch(rect)
            
            ax.set_xticks([])
            ax.set_yticks([])
            ax.spines['top'].set_visible(False)
            ax.spines['right'].set_visible(False)
            ax.spines['bottom'].set_visible(False)
            ax.spines['left'].set_visible(False)
            
        except Exception as e:
            self.logger.warning(f"Error adding stats panel: {e}")


if __name__ == "__main__":
    # Test the MapGenerator
    generator = MapGenerator()
    
    print("Testing MapGenerator...")
    
    # Create sample data for testing
    from shapely.geometry import Polygon
    
    # Sample polygons
    poly1 = Polygon([(0, 0), (1, 0), (1, 1), (0, 1)])
    poly2 = Polygon([(1, 0), (2, 0), (2, 1), (1, 1)])
    poly3 = Polygon([(0, 1), (1, 1), (1, 2), (0, 2)])
    
    sample_gdf = gpd.GeoDataFrame({
        'name': ['Area A', 'Area B', 'Area C'],
        'Pop_Density': [100, 250, 50],
        'Settlement_Count': [5, 12, 3]
    }, geometry=[poly1, poly2, poly3], crs='EPSG:4326')
    
    print("\n1. Testing choropleth map creation...")
    fig = generator.create_choropleth_map(sample_gdf, 'Pop_Density', 
                                        'Test Population Density Map')
    
    print("✓ Choropleth map created")
    
    print("\n2. Testing multi-layer map...")
    points_gdf = gpd.GeoDataFrame({
        'name': ['Point 1', 'Point 2']
    }, geometry=[Point(0.5, 0.5), Point(1.5, 1.5)], crs='EPSG:4326')
    
    multi_fig = generator.create_multi_layer_map(sample_gdf, points_gdf, 
                                               'Test Multi-layer Map')
    
    print("✓ Multi-layer map created")
    
    print("\n3. Testing summary dashboard...")
    summary_stats = {
        'total_population': 1000000,
        'total_lgas': 774,
        'states_covered': 36,
        'total_settlements': 50000,
        'total_area_sqkm': 923768,
        'population_density_stats': {
            'min': 10.5,
            'max': 2500.0,
            'mean': 150.3,
            'median': 95.7
        }
    }
    
    dashboard_fig = generator.create_summary_dashboard(sample_gdf, summary_stats)
    
    print("✓ Summary dashboard created")
    
    # Clean up
    plt.close('all')
    
    print("\nMapGenerator test completed!")