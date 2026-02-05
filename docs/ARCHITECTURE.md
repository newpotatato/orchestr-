# System Architecture

## Overview

Orchestr is a multi-agent system that allocates tasks to teams using a combination of auction theory, machine learning optimization, and intelligent task decomposition.

## Core Components

### 1. Data Pipeline (`data_pipeline.py`)

**Purpose**: Ingests and processes tender/project data

**Key Functions**:
- Parse tender CSV files
- Extract task metadata (budget, deadline, requirements)
- Clean and normalize data
- Handle missing values

**Output**: Structured DataFrame with standardized task format

---

### 2. Task Decomposer (`decomposer.py`)

**Purpose**: Breaks complex projects into manageable subtasks

**Algorithm**:
1. Analyze task description and requirements
2. Identify logical boundaries using pattern matching
3. Split into subtasks with preserved dependencies
4. Estimate subtask difficulty and duration

**Example**:
```
Input: "Build e-commerce platform" (difficulty=9.0)
Output: 
  - "Design database schema" (difficulty=3.5)
  - "Implement REST API" (difficulty=3.0)
  - "Create React frontend" (difficulty=2.5)
```

**Benefits**:
- Reduces task complexity → easier matching
- Enables parallel execution
- Improves predictability (smaller tasks = lower variance)

---

### 3. Task Ranker (`task_ranking.py`)

**Purpose**: Prioritizes tasks based on multiple criteria

**Scoring Formula**:
```
score = w1·urgency + w2·visibility + w3·budget + w4·dependencies + w5·skill_match

where:
  urgency = 1 / (days_until_deadline + 1)
  visibility = escalation_factor ^ round_number
  budget = normalized(task_budget)
  dependencies = count(blocking_tasks)
  skill_match = jaccard_similarity(required_skills, team_skills)
```

**Weights**: Optimized via SPSA

---

### 4. Task Grouper (`task_grouping.py`)

**Purpose**: Clusters related tasks for efficient allocation

**Method**: Agglomerative clustering based on:
- Skill overlap
- Project membership
- Deadline proximity
- Budget range

**Output**: Task groups that can be assigned together

---

### 5. Teams Database (`teams_db.py`)

**Purpose**: Manages team profiles and capabilities

**Data Model**:
```python
{
  'team_id': 'Team_001',
  'skills': ['Python', 'Django', 'PostgreSQL'],
  'reputation': 0.85,  # 0-1 scale
  'capacity': 0.75,    # 0-1 available bandwidth
  'hourly_rate': 65.0
}
```

**Operations**:
- Find teams by skill set
- Calculate skill match scores
- Update team status after assignments

---

### 6. Dynamic Auction (`auction.py`)

**Purpose**: Core allocation mechanism using multi-round Vickrey auctions

#### 6.1 Auction Mechanics

**Type**: Second-price sealed-bid (Vickrey) auction
- Teams bid on tasks privately
- Winner pays second-highest bid
- Incentivizes truthful bidding

**Multi-Round Process**:
1. Round 0: All tasks available
2. Teams submit bids for top N tasks
3. Winners assigned, tasks removed
4. Repeat until all tasks allocated or max rounds reached

**Escalation**:
- Task visibility increases each round: `visibility(r) = base_visibility × (1 + α)^r`
- α = escalation factor (tuned by SPSA)
- Ensures urgent tasks get attention

#### 6.2 Bid Calculation

```python
bid = base_price × (1 + skill_match) × (1 - reputation_discount) × urgency_multiplier

where:
  base_price = estimated_hours × team_hourly_rate
  skill_match = jaccard(required_skills, team_skills)
  reputation_discount = 0.1 × team_reputation  # Good teams bid lower
  urgency_multiplier = 1 + (deadline_proximity × urgency_weight)
```

#### 6.3 SPSA Optimization

**Objective**: Minimize Mean Squared Error (MSE) between predicted and actual task completion times

**Algorithm**: Simultaneous Perturbation Stochastic Approximation

**Pseudocode**:
```
θ = initial_parameters  # [urgency_weight, visibility_factor, reserve_ratio, ...]

for iteration in 1..T:
    # Generate random perturbation
    Δ = random_bernoulli(±1, dimension=len(θ))
    
    # Evaluate at perturbed points
    loss_plus = run_auction(θ + c·Δ)
    loss_minus = run_auction(θ - c·Δ)
    
    # Estimate gradient
    g = (loss_plus - loss_minus) / (2·c·Δ)
    
    # Update parameters
    θ = θ - α·g
    
    # Decay step sizes
    α = α / (1 + k·iteration)
    c = c / (1 + k·iteration)
```

**Key Properties**:
- Only 2 function evaluations per iteration (vs N for finite differences)
- Converges to local optimum under mild conditions
- Handles noisy objective functions

**Consensus Integration**:
- Teams report satisfaction after each round
- High satisfaction → smaller parameter updates
- Low satisfaction → larger exploration

---

## Data Flow

```
Tender Data (CSV)
    ↓
[Data Pipeline]
    ↓
Raw Tasks DataFrame
    ↓
[Task Decomposer]
    ↓
Subtasks DataFrame
    ↓
[Task Ranker] ← [SPSA Optimizer]
    ↓              ↑
Prioritized Tasks  │
    ↓              │
[Task Grouper]     │
    ↓              │
Task Clusters      │
    ↓              │
[Dynamic Auction]  │
    ↓              │
Assignments        │
    ↓              │
Performance Metrics ┘
    ↓
[Evaluation]
    ↓
Completed Projects
```

---

## Performance Characteristics

### Time Complexity

| Component | Complexity | Notes |
|-----------|-----------|-------|
| Data Pipeline | O(N) | N = number of tasks |
| Decomposer | O(N·D) | D = avg decomposition depth |
| Ranker | O(N·log N) | Sorting step |
| Grouper | O(N²) | Agglomerative clustering (can optimize) |
| Auction | O(R·T·M) | R=rounds, T=tasks, M=teams |
| SPSA | O(I·C) | I=iterations, C=auction cost |

**Total**: O(I · R · T · M) dominated by SPSA optimization

### Space Complexity

- Tasks: O(N)
- Teams: O(M)
- SPSA history: O(I · P) where P = number of parameters
- Total: O(N + M + I·P)

**Typical values**: N≈300, M≈20, I≈100, P≈5 → ~60KB memory

---

## Scalability Considerations

### Current Limitations

1. **Auction rounds**: O(T·M) per round → slow for T>1000
   - **Solution**: Batch tasks into groups, run parallel mini-auctions

2. **SPSA iterations**: 100 iterations × 30s per iteration = 50 minutes
   - **Solution**: Warm-start from previous optimal parameters

3. **Task decomposition**: Sequential processing
   - **Solution**: Parallelize across projects

### Recommended Scaling Approach

For N>1000 tasks, M>50 teams:

```python
# Hierarchical assignment
1. Macro-allocation: Assign task groups to team clusters (fast)
2. Micro-allocation: Run SPSA within clusters (parallel)
3. Refinement: Cross-cluster swaps if beneficial

Total time: O(log(N) · R · T/k · M/j)  where k,j = cluster sizes
```

---

## Failure Modes & Mitigation

| Failure | Cause | Mitigation |
|---------|-------|-----------|
| No bids for task | Skills mismatch | Escalation + broader skill matching |
| SPSA divergence | Bad initialization | Bounded parameters, adaptive learning rate |
| Unfair allocation | Gaming by teams | Reputation system, Vickrey pricing |
| Deadline missed | Underestimated complexity | Buffer time in estimates |
| Single team monopoly | High skill concentration | Diversity bonus in scoring |

---

## Configuration Guidelines

### SPSA Tuning

```python
# Conservative (stable, slower)
SPSA_ITERATIONS = 150
SPSA_LEARNING_RATE = 0.001
SPSA_DECAY = 0.03

# Aggressive (faster, riskier)
SPSA_ITERATIONS = 50
SPSA_LEARNING_RATE = 0.005
SPSA_DECAY = 0.10
```

### Auction Parameters

```python
# Tight deadlines → high escalation
ESCALATION_FACTOR = 0.20  # 20% increase per round

# Flexible deadlines → low escalation
ESCALATION_FACTOR = 0.10  # 10% increase per round
```

---

## Testing Strategy

1. **Unit Tests**: Individual component correctness
   - Test decomposer on known task structures
   - Verify ranker scoring logic
   - Check auction winner selection

2. **Integration Tests**: Component interactions
   - End-to-end pipeline on small dataset
   - Verify data flow between components

3. **System Tests**: Full workflow validation
   - Compare to baseline (Round Robin, Random)
   - Statistical significance testing
   - Performance benchmarking

4. **Regression Tests**: Ensure stability
   - Track metrics across versions
   - Alert on >10% performance drop

---

## Future Enhancements

### Short-term (1-3 months)
- [ ] Parallel SPSA evaluation
- [ ] Incremental task updates (streaming)
- [ ] Team learning curves (improve over time)

### Medium-term (3-6 months)
- [ ] Multi-objective optimization (cost + time + quality)
- [ ] Online learning (update during execution)
- [ ] Risk-aware bidding (uncertainty quantification)

### Long-term (6-12 months)
- [ ] Reinforcement learning for bid strategies
- [ ] Cross-organizational auctions (marketplace)
- [ ] Blockchain-based transparency layer

---

## References

For implementation details, see source code comments in `src/`.

For theoretical background, see main README.md.
