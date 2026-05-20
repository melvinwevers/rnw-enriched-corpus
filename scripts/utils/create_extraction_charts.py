#!/usr/bin/env python3
"""
Generate music extraction and enrichment visualizations for presentation
"""
import json
import matplotlib.pyplot as plt
import numpy as np
from pathlib import Path
import pandas as pd

output_dir = Path(__file__).parent.parent.parent / "figures"
output_dir.mkdir(exist_ok=True)

# ============================================================================
# Chart 1: Extraction Quality Metrics
# ============================================================================

fig, ax = plt.subplots(figsize=(10, 6))

metrics = ['Recall', 'Precision', 'F1 Score']
values = [103.2, 99.1, 101.0]
colors = ['#2ecc71', '#3498db', '#9b59b6']

bars = ax.bar(metrics, values, color=colors, alpha=0.8, edgecolor='black', linewidth=1.5)

# Add value labels
for bar, value in zip(bars, values):
    height = bar.get_height()
    ax.text(bar.get_x() + bar.get_width()/2., height + 1,
            f'{value:.1f}%',
            ha='center', va='bottom', fontsize=14, fontweight='bold')

# Add 100% reference line
ax.axhline(y=100, color='red', linestyle='--', linewidth=2, alpha=0.5,
           label='Perfect score (100%)')

ax.set_ylabel('Percentage (%)', fontsize=14, fontweight='bold')
ax.set_title('Music Reference Extraction Quality\n(Manual Evaluation: 150 pages, 216 songs)',
             fontsize=16, fontweight='bold', pad=20)
ax.set_ylim(0, 110)
ax.grid(axis='y', alpha=0.3)
ax.legend(loc='lower right', fontsize=11)

plt.tight_layout()
plt.savefig(output_dir / "extraction_quality_metrics.png", dpi=300, bbox_inches='tight')
print(f"✓ Created: extraction_quality_metrics.png")

# ============================================================================
# Chart 2: Error Analysis
# ============================================================================

fig, ax = plt.subplots(figsize=(10, 6))

error_types = ['Title\nErrors', 'Artist\nErrors', 'Label\nErrors', 'False\nPositives']
error_counts = [2, 23, 6, 2]
total_extracted = 223

# Calculate error rates
error_rates = [(count / total_extracted) * 100 for count in error_counts]

colors_errors = ['#e74c3c', '#e67e22', '#f39c12', '#c0392b']
bars = ax.bar(error_types, error_rates, color=colors_errors, alpha=0.8,
              edgecolor='black', linewidth=1.5)

# Add value labels
for bar, rate, count in zip(bars, error_rates, error_counts):
    height = bar.get_height()
    ax.text(bar.get_x() + bar.get_width()/2., height + 0.3,
            f'{rate:.1f}%\n({count} errors)',
            ha='center', va='bottom', fontsize=11, fontweight='bold')

ax.set_ylabel('Error Rate (%)', fontsize=14, fontweight='bold')
ax.set_title('Extraction Error Analysis\n(223 extracted references)',
             fontsize=16, fontweight='bold', pad=20)
ax.set_ylim(0, 12)
ax.grid(axis='y', alpha=0.3)

# Add annotation
ax.text(0.98, 0.97, 'Main challenge:\nComposer vs. Performer\n(classical music)',
        transform=ax.transAxes, fontsize=10,
        verticalalignment='top', horizontalalignment='right',
        bbox=dict(boxstyle='round', facecolor='wheat', alpha=0.8))

plt.tight_layout()
plt.savefig(output_dir / "extraction_error_analysis.png", dpi=300, bbox_inches='tight')
print(f"✓ Created: extraction_error_analysis.png")

# ============================================================================
# Chart 3: Discogs Enrichment Progress
# ============================================================================

fig, ax = plt.subplots(figsize=(12, 6))

# Current progress (as of 2026-05-12 13:11)
total_records = 72093
processed = 27700
matched = 16875
unmatched = processed - matched
remaining = total_records - processed

# Stacked bar showing progress
categories = ['Processed\n(Matched)', 'Processed\n(Unmatched)', 'Remaining']
values = [matched, unmatched, remaining]
colors_progress = ['#2ecc71', '#e67e22', '#95a5a6']

bars = ax.bar(categories, values, color=colors_progress, alpha=0.8,
              edgecolor='black', linewidth=1.5)

# Add value labels
for bar, value in zip(bars, values):
    height = bar.get_height()
    percentage = (value / total_records) * 100
    ax.text(bar.get_x() + bar.get_width()/2., height + 1000,
            f'{value:,}\n({percentage:.1f}%)',
            ha='center', va='bottom', fontsize=12, fontweight='bold')

ax.set_ylabel('Number of Records', fontsize=14, fontweight='bold')
ax.set_title(f'Discogs Enrichment Progress\nTotal: {total_records:,} music references',
             fontsize=16, fontweight='bold', pad=20)
ax.set_ylim(0, total_records + 5000)
ax.grid(axis='y', alpha=0.3)

# Add match rate annotation
match_rate = (matched / processed) * 100
ax.text(0.02, 0.97, f'Current Match Rate: {match_rate:.1f}%\n'
        f'(16,875 / 27,700 processed)',
        transform=ax.transAxes, fontsize=11, fontweight='bold',
        verticalalignment='top',
        bbox=dict(boxstyle='round', facecolor='lightgreen', alpha=0.8))

# Add estimated completion
ax.text(0.98, 0.97, 'Status: In Progress\n~37 hours remaining\n(Est. ~61% final match rate)',
        transform=ax.transAxes, fontsize=10,
        verticalalignment='top', horizontalalignment='right',
        bbox=dict(boxstyle='round', facecolor='lightblue', alpha=0.8))

plt.tight_layout()
plt.savefig(output_dir / "discogs_enrichment_progress.png", dpi=300, bbox_inches='tight')
print(f"✓ Created: discogs_enrichment_progress.png")

# ============================================================================
# Chart 4: Pipeline Overview (Sankey-style flow)
# ============================================================================

fig, ax = plt.subplots(figsize=(14, 8))

# Define stages
stages = {
    'OCR Pages': 226360,
    'Pages with Music': 12000,  # estimated
    'References Extracted': 72093,
    'Discogs Matched': 44000,  # estimated final
    'High Confidence': 35000,  # estimated (score > 0.9)
}

# Simple flow visualization
stage_names = list(stages.keys())
stage_values = list(stages.values())

# Create boxes for each stage
y_positions = [0.8, 0.6, 0.4, 0.2, 0.0]
colors_flow = ['#3498db', '#2ecc71', '#9b59b6', '#e67e22', '#e74c3c']

for i, (name, value, y, color) in enumerate(zip(stage_names, stage_values, y_positions, colors_flow)):
    # Draw box
    ax.add_patch(plt.Rectangle((0.1, y - 0.05), 0.8, 0.1,
                               facecolor=color, alpha=0.7,
                               edgecolor='black', linewidth=2))
    # Add text
    ax.text(0.5, y, f'{name}\n{value:,}',
            ha='center', va='center', fontsize=13, fontweight='bold',
            color='white')

    # Draw arrow to next stage
    if i < len(stage_names) - 1:
        ax.annotate('', xy=(0.5, y_positions[i+1] + 0.05), xytext=(0.5, y - 0.05),
                   arrowprops=dict(arrowstyle='->', lw=3, color='black', alpha=0.5))

ax.set_xlim(0, 1)
ax.set_ylim(-0.15, 0.95)
ax.axis('off')
ax.set_title('Music Extraction & Enrichment Pipeline\nRadio Nederland Wereldomroep (1950-1966)',
             fontsize=18, fontweight='bold', pad=20)

plt.tight_layout()
plt.savefig(output_dir / "extraction_pipeline_flow.png", dpi=300, bbox_inches='tight')
print(f"✓ Created: extraction_pipeline_flow.png")

# ============================================================================
# Summary
# ============================================================================

print(f"\n{'='*60}")
print("✓ All charts saved to {}/".format(output_dir))
print(f"{'='*60}")
print("\nGenerated visualizations:")
print("1. extraction_quality_metrics.png - Recall, Precision, F1")
print("2. extraction_error_analysis.png - Error breakdown by type")
print("3. discogs_enrichment_progress.png - Current enrichment status")
print("4. extraction_pipeline_flow.png - Full pipeline overview")
print("\nReady for presentation! 📊")
