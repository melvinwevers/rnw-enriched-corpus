#!/usr/bin/env python3
"""
Generate year-by-year OCR quality (CER) visualization for presentation
"""
import json
import matplotlib.pyplot as plt
import numpy as np
from pathlib import Path

# Load OCR evaluation results
results_path = Path(__file__).parent.parent.parent / "evaluation/ocr/results.json"
with open(results_path) as f:
    data = json.load(f)

# Extract year-by-year data
years = []
cer_values = []
counts = []

for year, stats in sorted(data['by_year'].items()):
    years.append(year)
    cer_values.append(stats['mean_cer'] * 100)  # Convert to percentage
    counts.append(stats['count'])

# Create figure with presentation-quality settings
fig, ax = plt.subplots(figsize=(12, 6))

# Color coding based on quality
colors = []
for cer in cer_values:
    if cer < 5:
        colors.append('#2ecc71')  # Green - Excellent
    elif cer < 10:
        colors.append('#f39c12')  # Orange - Acceptable
    else:
        colors.append('#e74c3c')  # Red - Poor

# Create bar chart
bars = ax.bar(years, cer_values, color=colors, alpha=0.8, edgecolor='black', linewidth=1.2)

# Add value labels on bars
for i, (bar, cer, count) in enumerate(zip(bars, cer_values, counts)):
    height = bar.get_height()
    ax.text(bar.get_x() + bar.get_width()/2., height + 0.5,
            f'{cer:.1f}%',
            ha='center', va='bottom', fontsize=10, fontweight='bold')
    # Add sample size below x-axis label
    ax.text(bar.get_x() + bar.get_width()/2., -1.5,
            f'(n={count})',
            ha='center', va='top', fontsize=8, color='gray')

# Add horizontal lines for quality thresholds
ax.axhline(y=5, color='green', linestyle='--', linewidth=1.5, alpha=0.5,
           label='Excellent threshold (5%)')
ax.axhline(y=10, color='orange', linestyle='--', linewidth=1.5, alpha=0.5,
           label='Acceptable threshold (10%)')

# Add overall average line
overall_cer = data['overall_cer'] * 100
ax.axhline(y=overall_cer, color='blue', linestyle='-', linewidth=2, alpha=0.7,
           label=f'Overall average ({overall_cer:.2f}%)')

# Styling
ax.set_xlabel('Year', fontsize=14, fontweight='bold')
ax.set_ylabel('Character Error Rate (%)', fontsize=14, fontweight='bold')
ax.set_title('OCR Quality by Year (1950-1965)\nRadio Nederland Wereldomroep Archives',
             fontsize=16, fontweight='bold', pad=20)
ax.set_ylim(0, max(cer_values) + 5)
ax.grid(axis='y', alpha=0.3, linestyle='-', linewidth=0.5)
ax.legend(loc='upper right', fontsize=10, framealpha=0.9)

# Rotate x-axis labels if needed
plt.xticks(rotation=45, ha='right')

# Add annotation for 1956 outlier
if '1956' in years:
    idx = years.index('1956')
    ax.annotate('Form layout\nchallenges',
                xy=(idx, cer_values[idx]),
                xytext=(idx + 1.5, cer_values[idx] + 5),
                arrowprops=dict(arrowstyle='->', color='red', lw=1.5),
                fontsize=9, color='red', fontweight='bold',
                bbox=dict(boxstyle='round,pad=0.3', facecolor='white',
                         edgecolor='red', alpha=0.8))

plt.tight_layout()

# Save in multiple formats
output_dir = Path(__file__).parent.parent.parent / "figures"
output_dir.mkdir(exist_ok=True)

plt.savefig(output_dir / "ocr_cer_by_year.png", dpi=300, bbox_inches='tight')
plt.savefig(output_dir / "ocr_cer_by_year.pdf", bbox_inches='tight')
print(f"✓ Charts saved to {output_dir}/")
print(f"  - ocr_cer_by_year.png (300 DPI, for presentations)")
print(f"  - ocr_cer_by_year.pdf (vector, for publications)")

# Also create a summary table
print("\n=== Year-by-Year CER Summary ===")
print(f"{'Year':<6} {'CER %':<8} {'Sample Size':<12} {'Quality'}")
print("-" * 45)
for year, cer, count in zip(years, cer_values, counts):
    if cer < 5:
        quality = "Excellent"
    elif cer < 10:
        quality = "Acceptable"
    else:
        quality = "Poor"
    print(f"{year:<6} {cer:>6.2f}% {count:>6} pages    {quality}")
print("-" * 45)
print(f"{'Overall':<6} {overall_cer:>6.2f}% {data['total_evaluated']:>6} pages    Excellent")
