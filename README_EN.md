# EMR Timestamp Contradiction Detector

## Project Overview

The EMR Timestamp Detector is a CLI tool designed for hospital quality control offices, medical affairs departments, and IT departments. It automatically extracts metadata timestamps from medical records (creation time, modification time, signing time, print time), detects contradictions such as time reversal, loops, overlaps, and off-hours anomalies, generating suspicion scores and timeline visualization reports to help quickly identify suspected forged medical records.

## Tech Stack

- **Python 3.8+**
- **pandas** - Data processing and analysis
- **openpyxl** - Excel file support
- **python-dateutil** - Date parsing
- **Jinja2** - HTML report templating

## Core Features

### 5 Types of Contradiction Detection

| Contradiction Type | Description | Severity |
|---------|------|--------|
| Reverse Flow Detection | Modification time earlier than creation time | 1-3 |
| Circular Timeline | Time sequence not monotonically increasing | 1-3 |
| Print Paradox | Print time earlier than modification/creation time | 1-3 |
| Off-Hours Activity | Timestamps falling in abnormal night-time periods | 1-2 |
| Efficiency Anomaly | Too many record operations in a short time | 1-3 |

### Supported Formats

- CSV format import
- Excel (.xlsx/.xls) format import
- JSON format import

### Output Reports

- **CLI Table Report**: Total contradiction count, distribution by type, Top 10 high-risk records
- **HTML Visualization Report**: Overview dashboard, timeline visualization, department distribution bar chart

## Directory Structure

```
emr-timestamp-detector/
├── data/               # Sample data and input data directory
├── reports/            # Output report directory
├── src/
│   ├── adapters/       # Data format adapters
│   ├── models.py       # Data model definitions
│   ├── parser.py       # Timestamp parser
│   ├── loader.py       # Data loading module
│   ├── detector.py     # Contradiction detection engine
│   ├── reporter.py     # CLI report generator
│   └── html_reporter.py # HTML report generator
├── templates/          # HTML report templates
├── buymeacoffee.png    # Donation image
└── .gitignore          # Git ignore configuration
```

## Input Data Format

| Field Name | Description | Format Example |
|--------|------|--------|
| doc_id | Document ID | DOC20240001 |
| patient_id | Patient ID | P12345 |
| dept | Department | Endocrinology |
| author | Author/Operator | Dr. Zhang |
| create_time | Creation Time | 2024-01-15 08:30:00 |
| modify_time | Modification Time | 2024-01-15 09:00:00 |
| sign_time | Signing Time | 2024-01-15 10:00:00 |
| print_time | Print Time | 2024-01-15 11:00:00 |

## Output Examples

### CLI Report Example

```
===== EMR Timestamp Contradiction Detection Report =====
Total Records Checked: 30
Total Contradictions Found: 12

Contradiction Type Distribution:
  Reverse Flow:       3
  Circular Timeline:  2
  Print Paradox:     2
  Off-Hours:          3
  Efficiency:         2

High-Risk Top 10 Records:
+-------+----------+--------+----------+
| Doc ID| PatientID| Type   | Severity |
+-------+----------+--------+----------+
| DOC003| P12345   | Reverse|    3     |
| DOC007| P12346   | Effic. |    3     |
...
```

### HTML Report

Generates an interactive HTML report containing:
- Contradiction type distribution pie chart
- Timeline visualization
- High-risk records table
- Department distribution bar chart

## Installation

### Requirements

- Python 3.8+

### Installation Steps

1. Clone the project or extract to local directory

2. Install dependencies:
```bash
pip install -r requirements.txt
```

## CLI Usage

### Basic Usage

```bash
# Using CSV data
python -m src.main --input data/sample_data.csv --output reports/

# Using Excel data
python -m src.main --input data/sample_data.xlsx --output reports/ --format excel

# Using JSON data
python -m src.main --input data/sample_data.json --output reports/ --format json
```

### Complete Examples

```bash
# Generate CLI report
python -m src.main --input data/sample_data.csv --output reports/ --format cli

# Generate HTML report
python -m src.main --input data/sample_data.csv --output reports/ --format html

# Generate both reports
python -m src.main --input data/sample_data.csv --output reports/ --format both

# Set minimum severity filter (only show contradictions with severity >= 2)
python -m src.main --input data/sample_data.csv --output reports/ --min-severity 2
```

### Command Line Arguments

| Argument | Description | Default |
|------|------|--------|
| `--input` | Input data file path | Required |
| `--output` | Output report directory | reports/ |
| `--format` | Report format: `cli`/`html`/`both` | both |
| `--min-severity` | Minimum severity threshold (1-3) | 1 |

## Output Report Interpretation

### CLI Report

The CLI report contains the following sections:

1. **Overview Summary**: Total records checked, total contradictions found
2. **Type Distribution**: Statistics for each contradiction type
3. **High-Risk Records**: Top 10 records sorted by severity

### HTML Report

The HTML report contains interactive visualizations:

1. **Overview Dashboard**: Total contradictions, pie chart of type proportions
2. **Timeline Visualization**: Time distribution of contradiction records
3. **High-Risk Table**: Sortable detailed contradiction records
4. **Department Distribution**: Bar chart of contradictions by department

## Contradiction Types and Severity Explanation

This tool uses a rule engine to detect 5 types of contradictions in medical record timestamps, with severity scores ranging from 1–3. Higher scores indicate more severe contradictions that require priority attention.

### Severity Grading Standards

| Severity | Meaning | Recommended Action |
|--------|------|---------|
| 3 | Major contradiction, suspected forgery or serious operational error | Verify immediately, report to quality control office if necessary |
| 2 | Moderate contradiction, possible non-standard operation | Submit for department self-inspection |
| 1 | Minor anomaly, possibly system time error or occasional occurrence | Record for archive, continue monitoring |

### 1. Reverse Flow Detection

**Detection Logic**: Triggered when `modify_time < create_time`.

**Severity Calculation**:
- Severity = `min(3, abs(time_diff_days) / 3 + 1)`
- Larger time difference = higher severity
- Maximum is 3

**Typical Scenarios**:
- Record created 2024-01-15 08:30, modified 2024-01-14 22:00 → 1 day reverse, severity 2
- Record created 2024-01-15 08:30, modified 2024-01-10 10:00 → 5 days reverse, severity 3

### 2. Circular Timeline Detection (Time Loop)

**Detection Logic**: For the same `doc_id`, sort multiple modification records by time and detect if there are non-monotonically increasing patterns (e.g., A→B→A).

**Severity Calculation**:
- Circular return to an earlier point → severity 3
- Time sequence has obvious non-monotonic but not forming a complete loop → severity 2

**Typical Scenarios**:
- Modification time sequence: [08:00, 10:00, 09:30] → Backward occurrence, severity 3
- Modification time sequence: [08:00, 09:00, 09:30, 09:15] → Backward but small span, severity 2

### 3. Print Paradox Detection

**Detection Logic**:
- `print_time < modify_time` → Printing occurred before modification
- `print_time < create_time` → Printing occurred before creation

**Severity Calculation**:
- Print time earlier than creation time → severity 3
- Print time earlier than modification time but after creation time → severity 2

**Typical Scenarios**:
- Record created 08:00, print time 07:30 → Paradox, severity 3
- Record created 08:00, modified 10:00, printed 09:30 → Paradox, severity 2

### 4. Off-Hours Activity Detection

**Detection Logic**:
- Detect if `create_time` or `modify_time` falls in night hours (00:00–06:00)
- Calculate the proportion of night operations per author
- Authors with >30% night operations are flagged as anomalous

**Severity Calculation**:
- Single record occurring at night → severity 1
- Single record occurring at night AND author's night ratio > 30% → severity 2
- Occurring during non-working hours (22:00–06:00) with abnormally high ratio → severity 2

**Note**: Night operations do not necessarily equal violations. They may involve emergency cases, on-call duty, or other normal operations. Judge based on actual circumstances.

### 5. Efficiency Anomaly Detection

**Detection Logic**:
- Same author creating more than 20 medical records within 10 minutes
- Same record modified more than 10 times within 1 minute

**Severity Calculation**:
- Creating 21–30 records in 10 minutes → severity 2
- Creating 31+ records in 10 minutes → severity 3
- Modifying 11–20 times in 1 minute → severity 2
- Modifying 21+ times in 1 minute → severity 3

**Typical Scenarios**:
- Dr. Zhang created 25 medical records between 08:00–08:10 → Efficiency anomaly, severity 2
- DOC001 was modified 15 times within 1 minute → Efficiency anomaly, severity 2

### Composite Suspicion Score

Each contradiction record is accompanied by a `suspicion_score` (composite suspicion score), calculated as:

```
suspicion_score = base_score_by_type × severity_factor

Base scores by type:
- Reverse Flow: 10
- Circular Timeline: 15
- Print Paradox: 12
- Off-Hours: 5
- Efficiency Anomaly: 8
```

Final output is sorted by `suspicion_score` in descending order, facilitating the quality control office to prioritize high-risk records.
