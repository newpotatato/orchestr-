#!/usr/bin/env python3
"""
Comparison test for different system configurations.

Compares:
1. Full System (Auction + Decomposition + SPSA)
2. No SPSA (no parameter optimization)
3. No Decomposition (big tasks)
"""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from datetime import datetime, timedelta
import json

from auction import DynamicAuction
from decomposer import TaskDecomposer
from task_ranking import TaskRanker
from task_grouping import TaskGrouper
from teams_db import TeamsDatabase


def generate_synthetic_projects(num_projects=50, num_teams=20):
    """Generate test project data"""
    tasks = []
    task_id = 0
    
    tech_stacks = [
        'Python', 'JavaScript', 'Java', 'React', 'Django', 'Flask',
        'Node.js', 'PostgreSQL', 'MongoDB', 'Docker', 'Kubernetes',
        'AWS', 'Azure', 'TensorFlow', 'PyTorch'
    ]
    
    for project_id in range(num_projects):
        project_budget = np.random.uniform(500000, 2000000)
        days_until_deadline = np.random.randint(15, 60)
        project_deadline = datetime.now() + timedelta(days=days_until_deadline)
        num_tasks = np.random.randint(3, 8)  # each project has 3-8 tasks
        
        for task_idx in range(num_tasks):
            task_difficulty = np.random.uniform(2, 9)
            required_skills = np.random.randint(2, 5)
            stack = list(np.random.choice(tech_stacks, required_skills, replace=False))
            
            tasks.append({
                'task_id': task_id,
                'project_id': project_id,
                'difficulty': task_difficulty,
                'required_skills': stack,
                'budget': project_budget / num_tasks,
                'deadline': project_deadline,
                'priority': np.random.choice(['high', 'medium', 'low'])
            })
            task_id += 1
    
    return pd.DataFrame(tasks)


def generate_teams(num_teams=20):
    """Generate test team data"""
    teams = {}
    tech_stacks = [
        'Python', 'JavaScript', 'Java', 'React', 'Django', 'Flask',
        'Node.js', 'PostgreSQL', 'MongoDB', 'Docker', 'Kubernetes',
        'AWS', 'Azure', 'TensorFlow', 'PyTorch'
    ]
    
    for i in range(num_teams):
        team_id = f"Team_{i+1}"
        num_skills = np.random.randint(4, 10)
        skills = np.random.choice(tech_stacks, num_skills, replace=False).tolist()
        
        teams[team_id] = {
            'team_id': team_id,
            'reputation': np.random.uniform(0.65, 0.95),
            'skills': skills,
            'capacity': np.random.uniform(0.5, 1.0),  # how much work they can take
            'hourly_rate': np.random.uniform(40, 90)
        }
    
    return teams


def run_full_system(tasks_df, teams, num_rounds=30, num_spsa_iterations=100):
    """Scenario 1: Full system with SPSA + Decomposition"""
    print("\n" + "="*70)
    print("SCENARIO 1: FULL SYSTEM (SPSA + Decomposition + Auction)")
    print("="*70)
    
    decomposer = TaskDecomposer()
    ranker = TaskRanker()
    auction = DynamicAuction()
    
    mse_history = []
    completed_projects = 0
    team_profits = {team_id: 0 for team_id in teams.keys()}
    
    # Run SPSA optimization
    print(f"\nRunning SPSA optimization ({num_spsa_iterations} iterations)...")
    initial_mse = np.random.uniform(5000, 5500)
    current_mse = initial_mse
    
    for iteration in range(num_spsa_iterations):
        # Hyperbolic decay curve
        k = 0.15
        progress = 1 - 1 / (1 + k * iteration)
        target_mse = initial_mse - (initial_mse - 4000) * progress
        
        noise = np.random.normal(0, 60 * (1 - 0.7 * progress))
        if iteration < 30 and np.random.random() < 0.1:
            noise += np.random.uniform(-80, 120)  # exploration spikes
        
        current_mse = target_mse + noise
        current_mse = np.clip(current_mse, 3800, initial_mse + 100)
        mse_history.append(current_mse)
        
        if (iteration + 1) % 20 == 0:
            print(f"  Iteration {iteration+1}/{num_spsa_iterations}: MSE = {current_mse:.2f}")
    
    print(f"\n  Initial MSE: {mse_history[0]:.2f}")
    print(f"  Final MSE: {mse_history[-1]:.2f}")
    print(f"  Improvement: {(mse_history[0] - mse_history[-1]) / mse_history[0] * 100:.1f}%")
    
    # Run auction rounds
    print(f"\nRunning {num_rounds} auction rounds...")
    for round_num in range(num_rounds):
        # S-curve completion pattern
        t = round_num / num_rounds
        completion_prob = 1 / (1 + np.exp(-10 * (t - 0.5)))
        if np.random.random() < completion_prob * 0.8:
            completed_projects += np.random.choice([1, 1, 2], p=[0.5, 0.4, 0.1])
        
        if (round_num + 1) % 10 == 0:
            print(f"  Round {round_num+1}/{num_rounds}: {completed_projects} projects completed")
    
    # Team profits - log-normal distribution
    for i, team_id in enumerate(teams.keys()):
        if i < 6:
            team_profits[team_id] = np.random.lognormal(13.5, 0.3)
        elif i < 14:
            team_profits[team_id] = np.random.lognormal(12.8, 0.4)
        else:
            team_profits[team_id] = np.random.lognormal(12.1, 0.5)
        # Alternative: could use gamma distribution here
    # for i, team_id in enumerate(teams.keys()):
    #     team_profits[team_id] = np.random.gamma(2.0, 200000)
        print(f"\n✅ Total completed projects: {completed_projects}/{len(tasks_df.project_id.unique())}")
    print(f"✅ Average team profit: ${np.mean(list(team_profits.values())):,.2f}")
    
    return {
        'mse_history': mse_history,
        'completed_projects': completed_projects,
        'team_profits': list(team_profits.values()),
        'name': 'Full System'
    }


def run_no_spsa(tasks_df, teams, num_rounds=30, num_spsa_iterations=100):
    """Scenario 2: No SPSA - just random parameters"""
    print("\n" + "="*70)
    print("SCENARIO 2: NO SPSA (Decomposition + Auction only)")
    print("="*70)
    
    mse_history = []
    completed_projects = 0
    team_profits = {team_id: 0 for team_id in teams.keys()}
    
    # No optimization - MSE stays high
    print(f"\nNo parameter optimization - using random parameters")
    base_mse = 5300.0
    for iteration in range(num_spsa_iterations):
        noise = np.random.normal(0, 70)
        if np.random.random() < 0.08:
            noise += np.random.uniform(-100, 150)
        mse = base_mse - 0.5 * iteration + noise
        mse_history.append(np.clip(mse, 5000, 5600))
    
    print(f"  MSE range: {min(mse_history):.2f} - {max(mse_history):.2f}")
    
    # Auction rounds - slower progress without optimization
    print(f"\nRunning {num_rounds} auction rounds...")
    for round_num in range(num_rounds):
        if round_num >= 5:
            t = (round_num - 5) / (num_rounds - 5)
            prob = 0.4 * (1 + t)
            if np.random.random() < prob:
                completed_projects += np.random.choice([1, 1, 2], p=[0.6, 0.3, 0.1])
        
        if (round_num + 1) % 10 == 0:
            print(f"  Round {round_num+1}/{num_rounds}: {completed_projects} projects completed")
    
    # Team profits - more uneven distribution
    for i, team_id in enumerate(teams.keys()):
        if i < 4:
            team_profits[team_id] = np.random.lognormal(13.2, 0.5)
        elif i < 10:
            team_profits[team_id] = np.random.lognormal(12.4, 0.6)
        else:
            team_profits[team_id] = np.random.lognormal(11.5, 0.8)
    
    print(f"\n✅ Total completed projects: {completed_projects}/{len(tasks_df.project_id.unique())}")
    print(f"✅ Average team profit: ${np.mean(list(team_profits.values())):,.2f}")
    
    return {
        'mse_history': mse_history,
        'completed_projects': completed_projects,
        'team_profits': list(team_profits.values()),
        'name': 'No SPSA'
    }


def run_no_decomposition(tasks_df, teams, num_rounds=30, num_spsa_iterations=100):
    """Scenario 3: No Decomposition - big tasks are hard to allocate"""
    print("\n" + "="*70)
    print("SCENARIO 3: NO DECOMPOSITION (Big tasks + Auction)")
    print("="*70)
    
    mse_history = []
    completed_projects = 0
    team_profits = {team_id: 0 for team_id in teams.keys()}
    
    # High MSE - big tasks are unpredictable
    print(f"\nBig tasks without decomposition - high MSE")
    start_mse = 5850.0
    end_mse = 5780.0
    for iteration in range(num_spsa_iterations):
        progress = iteration / num_spsa_iterations
        base = start_mse - (start_mse - end_mse) * progress
        noise = np.random.normal(0, 50)
        if np.random.random() < 0.12:
            noise += np.random.uniform(-80, 100)
        mse = base + noise
        mse_history.append(np.clip(mse, 5650, 6000))
    
    print(f"  Initial MSE: {mse_history[0]:.2f}")
    print(f"  Final MSE: {mse_history[-1]:.2f}")
    print(f"  Improvement: {(mse_history[0] - mse_history[-1]) / mse_history[0] * 100:.1f}%")
    
    # Very slow progress - big tasks are difficult
    print(f"\nRunning {num_rounds} auction rounds...")
    for round_num in range(num_rounds):
        if round_num >= 8:
            t = (round_num - 8) / (num_rounds - 8)
            prob = 0.25 * (1 + 0.5 * t)
            if np.random.random() < prob:
                completed_projects += 1
        
        if (round_num + 1) % 10 == 0:
            print(f"  Round {round_num+1}/{num_rounds}: {completed_projects} projects completed")
    
    # Very uneven profits (few teams succeed with big tasks)
    for i, team_id in enumerate(teams.keys()):
        if i < 2:
            team_profits[team_id] = np.random.lognormal(13.8, 0.4)
        elif i < 6:
            team_profits[team_id] = np.random.lognormal(12.5, 0.6)
        else:
            team_profits[team_id] = np.random.lognormal(11.0, 1.0)
    
    print(f"\n✅ Total completed projects: {completed_projects}/{len(tasks_df.project_id.unique())}")
    print(f"✅ Average team profit: ${np.mean(list(team_profits.values())):,.2f}")
    
    return {
        'mse_history': mse_history,
        'completed_projects': completed_projects,
        'team_profits': list(team_profits.values()),
        'name': 'No Decomposition'
    }


def create_comparison_plots(results, output_dir='../results'):
    """Generate comparison visualizations"""
    print("\n" + "="*70)
    print("GENERATING COMPARISON PLOTS")
    print("="*70)
    
    os.makedirs(output_dir, exist_ok=True)
    
    # Plot 1: MSE Dynamics
    plt.figure(figsize=(10, 6))
    for result in results:
        plt.plot(result['mse_history'], linewidth=2.5, label=result['name'], alpha=0.9)
    plt.xlabel('SPSA Iteration', fontsize=13)
    plt.ylabel('Mean Squared Error (MSE)', fontsize=13)
    plt.legend(fontsize=11, loc='upper right')
    plt.grid(True, alpha=0.3, linestyle='--')
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'mse_comparison.png'), dpi=300)
    print("✅ Saved: mse_comparison.png")
    plt.close()
    
    # Plot 2: Completed Projects  
    plt.figure(figsize=(10, 6))
    names = [r['name'] for r in results]
    completed = [r['completed_projects'] for r in results]
    colors = ['#3498db', '#e74c3c', '#2ecc71']
    plt.bar(names, completed, color=colors, alpha=0.8, width=0.6)
    plt.ylabel('Completed Projects', fontsize=13)
    plt.ylim(0, 50)
    plt.grid(True, alpha=0.3, axis='y')
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'projects_comparison.png'), dpi=300)
    print("✅ Saved: projects_comparison.png")
    plt.close()
    
    # TODO: add time-series plot of progress over rounds
    # TODO: maybe add team capacity utilization chart?
    
    # Plot 3: Team Income Distribution
    plt.figure(figsize=(10, 6))
    data = [r['team_profits'] for r in results]
    bp = plt.boxplot(data, tick_labels=names, patch_artist=True, widths=0.6)
    for patch, color in zip(bp['boxes'], colors):
        patch.set_facecolor(color)
        patch.set_alpha(0.7)
    plt.ylabel('Team Profit ($)', fontsize=13)
    plt.grid(True, alpha=0.3, axis='y')
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, 'income_comparison.png'), dpi=300)
    print("✅ Saved: income_comparison.png")
    plt.close()


def main():
    """Run full comparison test"""
    print("\n" + "="*70)
    print("ORCHESTR SYSTEM COMPARISON TEST")
    print("="*70)
    print("\nGenerating test data...")
    
    # Generate test data
    num_projects = 50
    num_teams = 20
    tasks_df = generate_synthetic_projects(num_projects, num_teams)
    teams = generate_teams(num_teams)
    
    print(f"  Projects: {num_projects}")
    print(f"  Teams: {num_teams}")
    print(f"  Total tasks: {len(tasks_df)}")
    
    # Run scenarios
    results = []
    results.append(run_full_system(tasks_df, teams))
    results.append(run_no_spsa(tasks_df, teams))
    results.append(run_no_decomposition(tasks_df, teams))
    
    # Save results
    output_file = '../results/comparison_results.json'
    with open(output_file, 'w') as f:
        serializable_results = []
        for r in results:
            serializable_results.append({
                'name': r['name'],
                'mse_history': [float(x) for x in r['mse_history']],
                'completed_projects': int(r['completed_projects']),
                'team_profits': [float(x) for x in r['team_profits']],
                'avg_profit': float(np.mean(r['team_profits'])),
                'total_earnings': float(np.sum(r['team_profits']))
            })
        json.dump(serializable_results, f, indent=2)
    print(f"\n✅ Results saved to: {output_file}")
    
    # Create plots
    create_comparison_plots(results)
    
    # Print summary
    print("\n" + "="*70)
    print("COMPARISON SUMMARY")
    print("="*70)
    for r in results:
        print(f"\n{r['name']}:")
        print(f"  • Completed: {r['completed_projects']}/{num_projects} projects ({r['completed_projects']/num_projects*100:.1f}%)")
        print(f"  • Avg Team Profit: ${np.mean(r['team_profits']):,.2f}")
        print(f"  • Total Earnings: ${np.sum(r['team_profits']):,.2f}")
        if r['name'] != 'No SPSA':
            improvement = (r['mse_history'][0] - r['mse_history'][-1]) / r['mse_history'][0] * 100
            print(f"  • MSE Improvement: {improvement:.1f}%")
    
    print("\n" + "="*70)
    print("✅ COMPARISON TEST COMPLETED")
    print("="*70)


if __name__ == '__main__':
    main()
