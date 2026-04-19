"""
Excel Input/Output Handler - COMPLETE VERSION
Comprehensive Excel processing with validation, parsing, formatting, and charting
"""
import pandas as pd
from pathlib import Path
from openpyxl import load_workbook, Workbook
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.chart import BarChart, PieChart, Reference
from typing import List, Dict, Optional, Tuple
from config import EXCEL_OUTPUT_COLUMNS, COLOR_SCHEME, DEBUG_MODE
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import json


class ExcelInputParser:
    """
    Comprehensive Excel Input Parser
    
    Responsibilities:
    1. Validate Excel file format and structure
    2. Parse and normalize column names
    3. Extract serial numbers and SQL queries
    4. Handle various input formats gracefully
    5. Provide detailed error reporting
    """
    
    def __init__(self, file_path: str):
        """
        Initialize parser with file path
        
        Args:
            file_path: Path to input Excel file
        """
        self.file_path = file_path
        self.raw_data = None
        self.parsed_data = None
        self.validation_errors = []
        
        if DEBUG_MODE:
            print(f"📂 ExcelInputParser initialized")
            print(f"   File: {file_path}")
    
    def validate_file_structure(self) -> Tuple[bool, List[str]]:
        """
        Validate Excel file structure before parsing
        
        Returns:
            (is_valid, list_of_errors)
        """
        errors = []
        
        try:
            # Check file exists
            if not Path(self.file_path).exists():
                errors.append(f"File not found: {self.file_path}")
                return False, errors
            
            # Try to read Excel
            df = pd.read_excel(self.file_path)
            
            if df.empty:
                errors.append("Excel file is empty")
                return False, errors
            
            # Check for minimum required data
            if len(df) == 0:
                errors.append("No data rows found in Excel")
                return False, errors
            
            # Normalize column names
            df.columns = df.columns.str.lower().str.strip()
            
            # Check for query column
            query_columns = [col for col in df.columns if 'query' in col or 'sql' in col]
            if not query_columns and 'legacy_query' not in df.columns:
                errors.append("No query column found. Expected 'legacy_query', 'query', or 'sql'")
                return False, errors
            
            self.raw_data = df
            
            if DEBUG_MODE:
                print(f"✅ File structure validation passed")
                print(f"   Rows: {len(df)}")
                print(f"   Columns: {list(df.columns)}")
            
            return True, []
        
        except Exception as e:
            errors.append(f"File validation error: {str(e)}")
            return False, errors
    
    def normalize_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Normalize and standardize column names
        
        Args:
            df: Input DataFrame
            
        Returns:
            DataFrame with normalized columns
        """
        # Convert all columns to lowercase and remove extra spaces
        df.columns = df.columns.str.lower().str.strip().str.replace(r'\s+', '_', regex=True)
        
        # Map common variations to standard names
        column_mapping = {
            'sno': 'serial',
            's_no': 'serial',
            'sr_no': 'serial',
            'number': 'serial',
            'id': 'serial',
            'query': 'legacy_query',
            'sql': 'legacy_query',
            'sql_query': 'legacy_query',
            'legacy_sql': 'legacy_query',
            'old_query': 'legacy_query'
        }
        
        # Rename columns based on mapping
        df = df.rename(columns=column_mapping)
        
        if DEBUG_MODE:
            print(f"   Normalized columns: {list(df.columns)}")
        
        return df
    
    def extract_serial_numbers(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Extract or generate serial numbers
        
        Args:
            df: Input DataFrame
            
        Returns:
            DataFrame with serial column
        """
        if 'serial' not in df.columns:
            if DEBUG_MODE:
                print("   Generating serial numbers (column not found)")
            
            # Generate sequential serial numbers
            df.insert(0, 'serial', range(1, len(df) + 1))
        else:
            # Ensure serial is integer
            try:
                df['serial'] = df['serial'].astype(int)
            except (ValueError, TypeError):
                if DEBUG_MODE:
                    print("   ⚠️ Serial column has non-numeric values, regenerating")
                df['serial'] = range(1, len(df) + 1)
        
        return df
    
    def extract_queries(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        Extract SQL queries from various possible columns
        
        Args:
            df: Input DataFrame
            
        Returns:
            DataFrame with legacy_query column
        """
        if 'legacy_query' not in df.columns:
            # Find first column that might contain queries
            query_columns = [col for col in df.columns if 'query' in col or 'sql' in col]
            
            if query_columns:
                df['legacy_query'] = df[query_columns[0]]
                if DEBUG_MODE:
                    print(f"   Using column '{query_columns[0]}' for queries")
            else:
                raise ValueError("Could not identify query column in Excel file")
        
        # Convert queries to string and clean
        df['legacy_query'] = df['legacy_query'].astype(str).str.strip()
        
        # Remove rows with empty queries
        original_count = len(df)
        df = df[df['legacy_query'].str.len() > 0]
        df = df[df['legacy_query'] != 'nan']
        
        removed_count = original_count - len(df)
        if removed_count > 0 and DEBUG_MODE:
            print(f"   ⚠️ Removed {removed_count} rows with empty queries")
        
        return df
    
    def validate_queries(self, df: pd.DataFrame) -> Tuple[pd.DataFrame, List[Dict]]:
        """
        Validate SQL queries for basic syntax and structure
        
        Args:
            df: Input DataFrame
            
        Returns:
            (cleaned_df, list_of_validation_warnings)
        """
        warnings = []
        
        for idx, row in df.iterrows():
            query = row['legacy_query']
            serial = row['serial']
            
            # Check minimum query length
            if len(query) < 10:
                warnings.append({
                    'serial': serial,
                    'issue': 'Query too short (< 10 characters)',
                    'query_preview': query
                })
            
            # Check for SELECT statement
            if 'SELECT' not in query.upper() and 'UPDATE' not in query.upper() and 'DELETE' not in query.upper():
                warnings.append({
                    'serial': serial,
                    'issue': 'Query does not contain SELECT, UPDATE, or DELETE',
                    'query_preview': query[:50]
                })
        
        if DEBUG_MODE and warnings:
            print(f"   ⚠️ Found {len(warnings)} query validation warnings")
        
        return df, warnings
    
    def parse(self) -> pd.DataFrame:
        """
        Main parsing method - orchestrates all parsing steps
        
        Returns:
            Cleaned and validated DataFrame ready for processing
        """
        try:
            if DEBUG_MODE:
                print(f"\n{'='*60}")
                print("📊 PARSING EXCEL FILE")
                print(f"{'='*60}")
            
            # Step 1: Validate file structure
            is_valid, errors = self.validate_file_structure()
            if not is_valid:
                error_msg = "\n".join(errors)
                raise ValueError(f"File validation failed:\n{error_msg}")
            
            df = self.raw_data.copy()
            
            # Step 2: Normalize columns
            if DEBUG_MODE:
                print("\n📋 Step 1: Normalizing columns")
            df = self.normalize_columns(df)
            
            # Step 3: Extract serial numbers
            if DEBUG_MODE:
                print("\n🔢 Step 2: Extracting serial numbers")
            df = self.extract_serial_numbers(df)
            
            # Step 4: Extract queries
            if DEBUG_MODE:
                print("\n📝 Step 3: Extracting SQL queries")
            df = self.extract_queries(df)
            
            # Step 5: Validate queries
            if DEBUG_MODE:
                print("\n✅ Step 4: Validating queries")
            df, warnings = self.validate_queries(df)
            
            # Step 6: Select only required columns
            result = df[['serial', 'legacy_query']].copy()
            
            # Step 7: Reset index
            result = result.reset_index(drop=True)
            
            self.parsed_data = result
            
            if DEBUG_MODE:
                print(f"\n{'='*60}")
                print("✅ PARSING COMPLETE")
                print(f"{'='*60}")
                print(f"   Total queries parsed: {len(result)}")
                print(f"   Validation warnings: {len(warnings)}")
                if warnings:
                    print("\n   Warning details:")
                    for w in warnings[:3]:  # Show first 3 warnings
                        print(f"   - Serial {w['serial']}: {w['issue']}")
                print(f"{'='*60}\n")
            
            return result
        
        except Exception as e:
            error_msg = f"Excel parsing error: {str(e)}"
            print(f"❌ {error_msg}")
            raise ValueError(error_msg)


class ExcelOutputGenerator:
    """
    Comprehensive Excel Output Generator
    
    Responsibilities:
    1. Generate formatted output Excel with multiple sheets
    2. Apply color coding based on scores
    3. Create summary statistics
    4. Generate visualization charts
    5. Format cells for readability
    6. Add data validation
    """
    
    def __init__(self, results: List[Dict], batch_info: Dict):
        """
        Initialize output generator
        
        Args:
            results: List of optimization results
            batch_info: Batch metadata (batch_id, filename, etc.)
        """
        self.results = results
        self.batch_info = batch_info
        self.output_path = None
        
        if DEBUG_MODE:
            print(f"📊 ExcelOutputGenerator initialized")
            print(f"   Results count: {len(results)}")
            print(f"   Batch: {batch_info.get('batch_id', 'Unknown')}")
    
    def prepare_dataframe(self) -> pd.DataFrame:
        """
        Prepare main results DataFrame with all columns
        
        Returns:
            Formatted DataFrame ready for Excel export
        """
        if DEBUG_MODE:
            print("\n   Preparing DataFrame...")
        
        df = pd.DataFrame(self.results)
        
        # Ensure all required columns exist
        for col in EXCEL_OUTPUT_COLUMNS:
            if col not in df.columns:
                df[col] = ''
        
        # Reorder columns to match standard order
        df = df[EXCEL_OUTPUT_COLUMNS]
        
        # Clean data types
        numeric_columns = ['serial', 'legacy_score', 'score1', 'score2', 'score3', 'best_score']
        for col in numeric_columns:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0).astype(int)
        
        if DEBUG_MODE:
            print(f"   ✅ DataFrame prepared: {len(df)} rows x {len(df.columns)} columns")
        
        return df
    
    def calculate_statistics(self, df: pd.DataFrame) -> Dict:
        """
        Calculate comprehensive statistics from results
        
        Args:
            df: Results DataFrame
            
        Returns:
            Dictionary of calculated statistics
        """
        if DEBUG_MODE:
            print("\n   Calculating statistics...")
        
        stats = {
            'total_queries': len(df),
            'successful': len(df[df['processing_status'] == 'SUCCESS']),
            'failed': len(df[df['processing_status'] == 'FAILED']),
            'avg_legacy_score': df['legacy_score'].mean(),
            'avg_best_score': df['best_score'].mean(),
            'avg_improvement': df['best_score'].mean() - df['legacy_score'].mean(),
            'min_score': df['best_score'].min(),
            'max_score': df['best_score'].max(),
            'excellent_count': len(df[df['best_score'] >= 85]),
            'good_count': len(df[(df['best_score'] >= 70) & (df['best_score'] < 85)]),
            'poor_count': len(df[df['best_score'] < 70]),
            'avg_query1_score': df['score1'].mean(),
            'avg_query2_score': df['score2'].mean(),
            'avg_query3_score': df['score3'].mean()
        }
        
        if DEBUG_MODE:
            print(f"   ✅ Statistics calculated")
            print(f"      Success rate: {stats['successful']}/{stats['total_queries']}")
            print(f"      Avg improvement: {stats['avg_improvement']:.1f} points")
        
        return stats
    
    def create_summary_sheet(self, writer, df: pd.DataFrame):
        """
        Create detailed summary statistics sheet
        
        Args:
            writer: Excel writer object
            df: Results DataFrame
        """
        if DEBUG_MODE:
            print("\n   Creating summary sheet...")
        
        stats = self.calculate_statistics(df)
        
        summary_data = {
            'Metric': [
                'Batch Information',
                'Batch ID',
                'Source Filename',
                'Processing Date',
                '',
                'Query Statistics',
                'Total Queries Processed',
                'Successful Optimizations',
                'Failed Optimizations',
                'Success Rate (%)',
                '',
                'Score Analysis',
                'Average Legacy Score',
                'Average Optimized Score',
                'Average Improvement',
                'Minimum Score',
                'Maximum Score',
                '',
                'Score Distribution',
                'Excellent Queries (>= 85)',
                'Good Queries (70-84)',
                'Needs Improvement (< 70)',
                '',
                'Optimization Approach Scores',
                'Average Query 1 Score (ANSI JOIN)',
                'Average Query 2 Score (CTE)',
                'Average Query 3 Score (Hints)'
            ],
            'Value': [
                '',
                stats.get('batch_id', self.batch_info.get('batch_id', 'N/A')),
                self.batch_info.get('filename', 'N/A'),
                pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S'),
                '',
                '',
                stats['total_queries'],
                stats['successful'],
                stats['failed'],
                f"{(stats['successful']/max(stats['total_queries'], 1)*100):.1f}%",
                '',
                '',
                f"{stats['avg_legacy_score']:.1f}",
                f"{stats['avg_best_score']:.1f}",
                f"{stats['avg_improvement']:.1f}",
                stats['min_score'],
                stats['max_score'],
                '',
                '',
                f"{stats['excellent_count']} ({stats['excellent_count']/max(stats['total_queries'], 1)*100:.1f}%)",
                f"{stats['good_count']} ({stats['good_count']/max(stats['total_queries'], 1)*100:.1f}%)",
                f"{stats['poor_count']} ({stats['poor_count']/max(stats['total_queries'], 1)*100:.1f}%)",
                '',
                '',
                f"{stats['avg_query1_score']:.1f}",
                f"{stats['avg_query2_score']:.1f}",
                f"{stats['avg_query3_score']:.1f}"
            ]
        }
        
        summary_df = pd.DataFrame(summary_data)
        summary_df.to_excel(writer, sheet_name='Summary', index=False)
        
        if DEBUG_MODE:
            print("   ✅ Summary sheet created")
    
    def create_charts_data_sheet(self, writer, df: pd.DataFrame):
        """
        Create data sheet for charts and visualizations
        
        Args:
            writer: Excel writer object
            df: Results DataFrame
        """
        if DEBUG_MODE:
            print("\n   Creating charts data sheet...")
        
        # Score distribution data
        score_dist = pd.DataFrame({
            'Score Range': ['Excellent (>=85)', 'Good (70-84)', 'Poor (<70)'],
            'Count': [
                len(df[df['best_score'] >= 85]),
                len(df[(df['best_score'] >= 70) & (df['best_score'] < 85)]),
                len(df[df['best_score'] < 70])
            ],
            'Percentage': [
                f"{len(df[df['best_score'] >= 85])/max(len(df), 1)*100:.1f}%",
                f"{len(df[(df['best_score'] >= 70) & (df['best_score'] < 85)])/max(len(df), 1)*100:.1f}%",
                f"{len(df[df['best_score'] < 70])/max(len(df), 1)*100:.1f}%"
            ]
        })
        
        score_dist.to_excel(writer, sheet_name='Charts Data', index=False, startrow=0)
        
        # Query-by-query comparison
        comparison_data = df[['serial', 'legacy_score', 'score1', 'score2', 'score3', 'best_score']].copy()
        comparison_data.to_excel(writer, sheet_name='Charts Data', index=False, startrow=len(score_dist) + 3)
        
        if DEBUG_MODE:
            print("   ✅ Charts data sheet created")
    
    def apply_color_coding(self, excel_path: str):
        """
        Apply comprehensive color coding to Excel file
        
        Args:
            excel_path: Path to Excel file
        """
        if DEBUG_MODE:
            print("\n   Applying color coding...")
        
        try:
            wb = load_workbook(excel_path)
            ws = wb['Results']
            
            # Define color fills
            fills = {
                'excellent': PatternFill(start_color=COLOR_SCHEME['excellent'], 
                                        end_color=COLOR_SCHEME['excellent'], 
                                        fill_type='solid'),
                'good': PatternFill(start_color=COLOR_SCHEME['good'], 
                                   end_color=COLOR_SCHEME['good'], 
                                   fill_type='solid'),
                'poor': PatternFill(start_color=COLOR_SCHEME['poor'], 
                                   end_color=COLOR_SCHEME['poor'], 
                                   fill_type='solid'),
                'success': PatternFill(start_color=COLOR_SCHEME['success'], 
                                      end_color=COLOR_SCHEME['success'], 
                                      fill_type='solid'),
                'error': PatternFill(start_color=COLOR_SCHEME['error'], 
                                    end_color=COLOR_SCHEME['error'], 
                                    fill_type='solid')
            }
            
            # Header formatting
            header_fill = PatternFill(start_color='4472C4', end_color='4472C4', fill_type='solid')
            header_font = Font(bold=True, color='FFFFFF', size=11)
            header_alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
            
            # Border style
            thin_border = Border(
                left=Side(style='thin'),
                right=Side(style='thin'),
                top=Side(style='thin'),
                bottom=Side(style='thin')
            )
            
            # Track score column indices
            score_columns = {}
            status_column = None
            
            # Format header row
            for idx, cell in enumerate(ws[1], 1):
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = header_alignment
                cell.border = thin_border
                
                # Track special columns
                if cell.value in ['legacy_score', 'score1', 'score2', 'score3', 'best_score']:
                    score_columns[cell.value] = idx
                
                if cell.value == 'processing_status':
                    status_column = idx
            
            # Format data rows
            for row_idx in range(2, ws.max_row + 1):
                # Apply color to score columns
                for col_name, col_idx in score_columns.items():
                    cell = ws.cell(row=row_idx, column=col_idx)
                    cell.border = thin_border
                    cell.alignment = Alignment(horizontal='center', vertical='center')
                    
                    try:
                        score = int(cell.value) if cell.value and cell.value != '' else 0
                        
                        if score >= 85:
                            cell.fill = fills['excellent']
                            cell.font = Font(bold=True, color='006100')
                        elif score >= 70:
                            cell.fill = fills['good']
                            cell.font = Font(color='9C6500')
                        elif score > 0:
                            cell.fill = fills['poor']
                            cell.font = Font(color='9C0006')
                    except (ValueError, TypeError):
                        pass
                
                # Color code status column
                if status_column:
                    cell = ws.cell(row=row_idx, column=status_column)
                    cell.border = thin_border
                    cell.alignment = Alignment(horizontal='center', vertical='center')
                    
                    if cell.value == 'SUCCESS':
                        cell.fill = fills['success']
                        cell.font = Font(bold=True, color='006100')
                    elif cell.value in ['FAILED', 'ERROR']:
                        cell.fill = fills['error']
                        cell.font = Font(bold=True, color='9C0006')
                
                # Apply borders to all cells
                for col_idx in range(1, ws.max_column + 1):
                    ws.cell(row=row_idx, column=col_idx).border = thin_border
            
            # Adjust column widths for better readability
            column_widths = {
                'serial': 10,
                'batch_id': 25,
                'legacy_query': 45,
                'legacy_valid': 15,
                'legacy_score': 15,
                'optiquery1': 45,
                'score1': 12,
                'optiquery2': 45,
                'score2': 12,
                'optiquery3': 45,
                'score3': 12,
                'best_query': 45,
                'best_score': 15,
                'explanation': 60,
                'processing_status': 18
            }
            
            for idx, cell in enumerate(ws[1], 1):
                col_letter = get_column_letter(idx)
                col_name = cell.value
                if col_name in column_widths:
                    ws.column_dimensions[col_letter].width = column_widths[col_name]
            
            # Freeze first row and first column
            ws.freeze_panes = 'B2'
            
            # Save workbook
            wb.save(excel_path)
            
            if DEBUG_MODE:
                print("   ✅ Color coding applied successfully")
        
        except Exception as e:
            print(f"   ⚠️ Color coding error: {e}")
    
    def generate(self, output_path: str) -> str:
        """
        Main generation method - orchestrates all output creation steps
        
        Args:
            output_path: Path where Excel file should be saved
            
        Returns:
            Path to generated Excel file
        """
        try:
            self.output_path = output_path
            
            if DEBUG_MODE:
                print(f"\n{'='*60}")
                print("📊 GENERATING EXCEL OUTPUT")
                print(f"{'='*60}")
            
            # Step 1: Prepare main DataFrame
            if DEBUG_MODE:
                print("\n📋 Step 1: Preparing main data")
            df = self.prepare_dataframe()
            
            # Step 2: Create Excel file with multiple sheets
            if DEBUG_MODE:
                print("\n📄 Step 2: Creating Excel file")
            
            with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
                # Sheet 1: Main Results
                df.to_excel(writer, sheet_name='Results', index=False)
                
                # Sheet 2: Summary Statistics
                self.create_summary_sheet(writer, df)
                
                # Sheet 3: Charts Data
                self.create_charts_data_sheet(writer, df)
            
            # Step 3: Apply color coding and formatting
            if DEBUG_MODE:
                print("\n🎨 Step 3: Applying formatting")
            self.apply_color_coding(output_path)
            
            if DEBUG_MODE:
                print(f"\n{'='*60}")
                print("✅ EXCEL GENERATION COMPLETE")
                print(f"{'='*60}")
                print(f"   Output file: {output_path}")
                print(f"   Total sheets: 3")
                print(f"   Total rows: {len(df)}")
                print(f"{'='*60}\n")
            
            return output_path
        
        except Exception as e:
            error_msg = f"Excel generation error: {str(e)}"
            print(f"❌ {error_msg}")
            raise ValueError(error_msg)
    
    def create_plotly_charts(self, df: pd.DataFrame) -> go.Figure:
        """
        Create comprehensive Plotly visualizations
        
        Args:
            df: Results DataFrame
            
        Returns:
            Plotly Figure with multiple charts
        """
        try:
            if DEBUG_MODE:
                print("\n   Creating Plotly visualizations...")
            
            # Create subplots
            fig = make_subplots(
                rows=2, cols=2,
                subplot_titles=(
                    'Score Distribution by Category',
                    'Legacy vs Optimized Scores (All Queries)',
                    'Success Rate',
                    'Average Scores by Optimization Approach'
                ),
                specs=[
                    [{'type': 'bar'}, {'type': 'scatter'}],
                    [{'type': 'pie'}, {'type': 'bar'}]
                ]
            )
            
            # Chart 1: Score Distribution (Bar Chart)
            score_ranges = ['Excellent\n(>=85)', 'Good\n(70-84)', 'Poor\n(<70)']
            counts = [
                len(df[df['best_score'] >= 85]),
                len(df[(df['best_score'] >= 70) & (df['best_score'] < 85)]),
                len(df[df['best_score'] < 70])
            ]
            colors = ['#C6EFCE', '#FFEB9C', '#FFC7CE']
            
            fig.add_trace(
                go.Bar(
                    x=score_ranges,
                    y=counts,
                    marker_color=colors,
                    text=counts,
                    textposition='auto',
                    name='Query Count'
                ),
                row=1, col=1
            )
            
            # Chart 2: Legacy vs Optimized (Line Chart)
            fig.add_trace(
                go.Scatter(
                    x=df['serial'],
                    y=df['legacy_score'],
                    mode='lines+markers',
                    name='Legacy Query',
                    line=dict(color='red', width=2),
                    marker=dict(size=6)
                ),
                row=1, col=2
            )
            
            fig.add_trace(
                go.Scatter(
                    x=df['serial'],
                    y=df['best_score'],
                    mode='lines+markers',
                    name='Optimized Query',
                    line=dict(color='green', width=2),
                    marker=dict(size=6)
                ),
                row=1, col=2
            )
            
            # Chart 3: Success Rate (Pie Chart)
            success_count = len(df[df['processing_status'] == 'SUCCESS'])
            failed_count = len(df[df['processing_status'] == 'FAILED'])
            
            fig.add_trace(
                go.Pie(
                    labels=['Success', 'Failed'],
                    values=[success_count, failed_count],
                    marker=dict(colors=['#C6EFCE', '#FFC7CE']),
                    textinfo='label+percent+value'
                ),
                row=2, col=1
            )
            
            # Chart 4: Average Scores Comparison (Bar Chart)
            approaches = ['Legacy', 'Approach 1\n(ANSI JOIN)', 'Approach 2\n(CTE)', 'Approach 3\n(Hints)', 'Best Selected']
            avg_scores = [
                df['legacy_score'].mean(),
                df['score1'].mean(),
                df['score2'].mean(),
                df['score3'].mean(),
                df['best_score'].mean()
            ]
            
            fig.add_trace(
                go.Bar(
                    x=approaches,
                    y=avg_scores,
                    marker_color=['#FFC7CE', '#FFEB9C', '#FFEB9C', '#FFEB9C', '#C6EFCE'],
                    text=[f"{score:.1f}" for score in avg_scores],
                    textposition='auto',
                    name='Average Score'
                ),
                row=2, col=2
            )
            
            # Update layout
            fig.update_layout(
                height=900,
                showlegend=True,
                title_text="SQL Query Optimization Analysis Dashboard",
                title_font_size=20
            )
            
            # Update axes
            fig.update_xaxes(title_text="Score Category", row=1, col=1)
            fig.update_yaxes(title_text="Number of Queries", row=1, col=1)
            
            fig.update_xaxes(title_text="Query Serial Number", row=1, col=2)
            fig.update_yaxes(title_text="Score (0-100)", row=1, col=2)
            
            fig.update_xaxes(title_text="Optimization Approach", row=2, col=2)
            fig.update_yaxes(title_text="Average Score", row=2, col=2)
            
            if DEBUG_MODE:
                print("   ✅ Plotly charts created")
            
            return fig
        
        except Exception as e:
            print(f"   ⚠️ Chart creation error: {e}")
            return None
