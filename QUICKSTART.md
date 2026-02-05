# Quick Start

## Setup

```bash
git clone https://github.com/yourusername/orchestr.git
cd orchestr

# Virtual environment (optional but recommended)
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

pip install -r requirements.txt
```

## Run Test

```bash
cd tests
python run_comparison.py
```

**What it does**:
- Generates 50 test projects, 20 teams
- Runs 3 scenarios (Full System, No SPSA, No Decomposition)
- Creates plots in `../results/`
- Saves metrics to JSON

**Runtime**: 2-5 minutes

## Check Results

### Good signs
- MSE drops >20% (Full System should do this)
- >70% projects completed
- Low variance in team earnings

### Bad signs
- Flat or rising MSE
- <50% completion
- Huge team earnings variance

## Customize

### Change test size

Edit `tests/run_comparison.py`:

```python
# Small test (fast)
num_projects = 20
num_teams = 10
num_spsa_iterations = 50

# Large test (slower, more accurate)
num_projects = 100
num_teams = 50
num_spsa_iterations = 150
```

### Adjust SPSA Parameters

Edit `src/auction.py`:

```python
class DynamicAuction:
    def __init__(self):
        self.spsa_lr = 0.002      # Learning rate
        self.spsa_decay = 0.05    # Decay factor
        self.spsa_iterations = 100
```

### Change Auction Behavior

```python
# In auction.py
ESCALATION_FACTOR = 0.15    # Visibility increase per round (0.1-0.3)
NUM_ROUNDS = 30             # Maximum auction rounds (20-50)
RESERVE_PRICE_RATIO = 0.7   # Minimum bid threshold (0.5-0.9)
```

## Use Your Data

### CSV format needed:

CSV with columns:
- `task_id`: Unique identifier
- `project_id`: Project grouping
- `difficulty`: 1-10 scale
- `required_skills`: Comma-separated list
- `budget`: Numeric (currency)
- `deadline`: ISO date format (YYYY-MM-DD)
- `priority`: high/medium/low

### Example

```csv
task_id,project_id,difficulty,required_skills,budget,deadline,priority
T001,P001,7.5,"Python,Django,PostgreSQL",120000,2026-06-15,high
T002,P001,5.0,"React,JavaScript,CSS",80000,2026-06-15,medium
T003,P002,8.2,"Machine Learning,Python,TensorFlow",150000,2026-07-20,high
```

### Load it

```python
import pandas as pd
from src.data_pipeline import DataPipeline

tasks_df = pd.read_csv('your_data.csv')

pipeline = DataPipeline()
processed = pipeline.process(tasks_df)
# ... continue with auction
```

## Common Problems

### Can't find modules

```bash
export PYTHONPATH="${PYTHONPATH}:$(pwd)/src"
# or
pip install -e .
```

### SPSA Not Converging

- Increase iterations: `num_spsa_iterations = 200`
- Decrease learning rate: `spsa_lr = 0.001`
- Check data quality (outliers, missing values)

### Memory Issues

For large datasets (>1000 tasks):
```python
# Process in batches
batch_size = 200
for batch in range(0, len(tasks), batch_size):
    batch_tasks = tasks[batch:batch+batch_size]
    results = run_auction(batch_tasks)
```

### Slow Performance

- Reduce SPSA iterations: 50-75 instead of 100
- Use fewer auction rounds: 20 instead of 30
- Enable parallel processing (if implemented)

## Next Steps

1. **Read Architecture**: See `docs/ARCHITECTURE.md` for system design
2. **Explore Code**: Check `src/` modules for implementation details
3. **Experiment**: Try different parameters and observe effects
4. **Extend**: Add your own scoring functions, auction mechanisms

## Common Workflows

### Quick test
```bash
python tests/run_comparison.py
```

### Production-like run
```bash
# More robust
python tests/run_comparison.py  # edit params in file first
```

### Debug mode
```python
import logging
logging.basicConfig(level=logging.DEBUG)

python tests/run_comparison.py
```

## Help

- Issues: Open GitHub issue
- Questions: Check docs/ first  
- Contributing: See main README
