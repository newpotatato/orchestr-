import random
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from itertools import combinations

def compute_shapley_values(v, players):
    """
    Вычисляет значения Шепли для коалиционной игры.
    
    Args:
        v: Характеристическая функция v(S), принимает подмножество игроков
        players: Список игроков (индексы задач + 'reserve')
    
    Returns:
        Dict со значениями Шепли для каждого игрока
    """
    n = len(players)
    shapley = {p: 0.0 for p in players}
    
    # Для каждого игрока
    for i, player in enumerate(players):
        # Перебираем все возможные коалиции без этого игрока
        other_players = [p for j, p in enumerate(players) if j != i]
        
        for r in range(len(other_players) + 1):
            for coalition in combinations(other_players, r):
                coalition = list(coalition)
                
                # Маргинальный вклад: v(S ∪ {i}) - v(S)
                coalition_with = coalition + [player]
                marginal = v(coalition_with) - v(coalition)
                
                # Вес: |S|! * (n - |S| - 1)! / n!
                s = len(coalition)
                weight = 1.0
                if n > 1:
                    # Используем биномиальный коэффициент для стабильности
                    from math import factorial
                    weight = factorial(s) * factorial(n - s - 1) / factorial(n)
                
                shapley[player] += weight * marginal
    
    # Нормализация (сумма должна быть = v(всех игроков))
    total = sum(shapley.values())
    if total > 0:
        v_all = v(players)
        for p in players:
            shapley[p] = shapley[p] / total * v_all
    
    return shapley

def simulate_task_execution(team, task):
    """
    Умная симуляция выполнения задачи на основе probability of success.
    Использует нормальное распределение вокруг вероятности для реалистичности.
    
    Returns:
        success (bool): Успех/неудача
        probability (float): Базовая вероятность успеха
        actual_time (float): Фактическое время выполнения
    """
    # Используем AuctionEngine для расчета probability
    engine = AuctionEngine()
    probability = engine.calculate_probability_of_success(team, task)
    
    # Добавляем случайность через нормальное распределение
    # σ = 0.15 означает, что ~68% результатов в пределах ±15% от probability
    actual_probability = np.clip(np.random.normal(probability, 0.15), 0.05, 0.95)
    
    # Симулируем успех
    success = random.random() < actual_probability
    
    # Фактическое время: базовое время ± случайное отклонение
    estimated_time = task.get('time', task.get('estimated_hours', 80))
    if success:
        # При успехе время близко к оценке (±20%)
        actual_time = estimated_time * np.random.uniform(0.8, 1.2)
    else:
        # При неудаче время больше (требуются доработки): +30% до +100%
        actual_time = estimated_time * np.random.uniform(1.3, 2.0)
    
    return success, probability, actual_time

def update_team_reputation(team, success, task_difficulty=5):
    """
    Умное обновление репутации команды на основе результата и сложности задачи.
    
    Args:
        team: Team object (dict)
        success: Успех/неудача задачи
        task_difficulty: Сложность задачи (1-10)
    
    Returns:
        new_reputation (float)
    """
    old_reputation = team.get('reputation', 0.85)
    
    # Сложность влияет на изменение репутации
    # Сложная задача → больший impact (±)
    difficulty_factor = task_difficulty / 10  # 0.1 - 1.0
    
    if success:
        # Успех: рост репутации
        # Для простых задач +0.01 до +0.03
        # Для сложных задач +0.03 до +0.08
        reputation_change = 0.02 + (difficulty_factor * 0.06)
        new_reputation = min(0.99, old_reputation + reputation_change)
    else:
        # Неудача: падение репутации
        # Для простых задач -0.03 до -0.08
        # Для сложных задач -0.05 до -0.15 (больше репутационный ущерб)
        reputation_change = -(0.05 + (difficulty_factor * 0.10))
        new_reputation = max(0.30, old_reputation + reputation_change)
    
    team['reputation'] = new_reputation
    return new_reputation

def calculate_team_rating(team: dict) -> float:
    """
    Рассчитывает рейтинг команды: крутость + репутация × 50
    
    Крутость = сумма уровней специалистов (junior=1, middle=2, senior=4)
    """
    coolness = 0
    skills = team.get('skills', {})
    
    if isinstance(skills, dict):
        for skill, skill_data in skills.items():
            if isinstance(skill_data, dict):
                levels = skill_data.get('levels', [])
                for level in levels:
                    if level == 'junior':
                        coolness += 1
                    elif level == 'middle':
                        coolness += 2
                    elif level == 'senior':
                        coolness += 4
    
    reputation = team.get('reputation', 0.85)
    rating = coolness + reputation * 50
    return rating

def calculate_team_coolness(team: dict, required_skills: list) -> float:
    """
    Рассчитывает крутость команды для конкретной задачи с нужными навыками.
    """
    score = 0
    team_skills = team.get('skills', {})
    
    if isinstance(team_skills, dict):
        for skill in required_skills:
            if skill in team_skills:
                levels = team_skills[skill].get('levels', [])
                for level in levels:
                    if level == 'junior':
                        score += 1
                    elif level == 'middle':
                        score += 2
                    elif level == 'senior':
                        score += 4
    
    score += team.get('reputation', 0.85) * 10
    return score

def calculate_task_attractiveness(team: dict, task: dict) -> float:
    """
    Привлекательность задачи для команды.
    Ожидаемая полезность с учетом горячести и срочности.
    """
    engine = AuctionEngine()
    prob_success = engine.calculate_probability_of_success(team, task)
    prob_failure = 1 - prob_success
    
    base_budget = task.get('budget', task.get('value', 500000))
    rate_per_unit = team.get('rate_per_unit', 50)
    estimated_hours = task.get('estimated_hours', task.get('time', 80))
    cost = rate_per_unit * estimated_hours
    profit = base_budget - cost
    
    rework_cost = cost * 0.3
    reputation_damage = 50 * (1 - team.get('reputation', 0.85))
    penalty = rework_cost + reputation_damage
    
    try:
        deadline = pd.to_datetime(task.get('deadline'))
        days_until = (deadline - datetime.now()).days
        urgency_penalty = 100 / (days_until + 1) if days_until >= 0 else 100
    except:
        urgency_penalty = 10
    
    expected_utility = prob_success * profit - prob_failure * penalty - urgency_penalty
    return max(0, expected_utility)

class AuctionEngine:
    def __init__(self):
        self.base_reputation = 0.85
        self.complexity_risk = 0.15
        self.max_rounds = 10
        self.skill_match_threshold = 0.70  # 70% minimum skill match
        self.hot_threshold = 1.5  # Urgency threshold (дни) - горячая если urgency_coeff >= 1.5
        # Reserve is calculated as 1/(n+1) of PROJECT budget in data_pipeline
    
    @staticmethod
    def calculate_urgency_coefficient(deadline, total_remaining_time=None, hot_threshold=1.5, current_time=None):
        """
        Рассчитывает коэффициент горячести задачи.
        urgency = (дедлайн - текущее_время) / суммарное_время_оставшихся_задач
        
        Если urgency < hot_threshold, то задача горячая и коэффициент > 1.
        
        :param deadline: Дата дедлайна (pd.Timestamp или строка)
        :param total_remaining_time: Суммарное время всех оставшихся задач (в часах или днях)
        :param hot_threshold: Порог горячести (urgency < этого значения → горячая)
        :param current_time: Текущее время для расчета (дефолт 0 = сейчас)
        :return: Коэффициент горячести (≥ 1)
        """
        try:
            deadline_ts = pd.to_datetime(deadline).timestamp() if isinstance(deadline, (str, pd.Timestamp)) else deadline
            if current_time is None or current_time == 0:
                current_ts = datetime.now().timestamp()
            else:
                current_ts = pd.to_datetime(current_time).timestamp() if isinstance(current_time, (str, pd.Timestamp)) else current_time
            
            # Время до дедлайна в днях
            days_until_deadline = (deadline_ts - current_ts) / (24 * 3600)
            
            # Суммарное время оставшихся задач в днях (если не задано, используем 5 дней baseline)
            if total_remaining_time is None:
                total_days_needed = 5.0  # Базовое значение
            else:
                total_days_needed = total_remaining_time / 8.0 if total_remaining_time > 0 else 5.0
            
            # urgency = (дней до дедлайна) / (дней нужно для выполнения)
            urgency = days_until_deadline / total_days_needed if total_days_needed > 0 else float('inf')
            
            # Коэффициент: если urgency < порога, то множитель > 1
            urgency_coefficient = max(1.0, hot_threshold / max(0.1, urgency))
            
            return min(3.0, urgency_coefficient)  # Максимум 3x множитель
        except:
            return 1.0  # Дефолт если ошибка
        
    def calculate_probability_of_success(self, team, task):
        """Calculate probability of successful task completion."""
        # 1. Reputation factor
        reputation = team.get('reputation', self.base_reputation)
        
        # 2. Skill match factor
        team_skills = set(team.get('skills', []))
        required_skills = set(task.get('required_skills', []))
        
        if not required_skills:
            skill_match = 1.0
        else:
            matched = len(team_skills & required_skills)
            skill_match = matched / len(required_skills)
        
        # 3. Time factor (working hours 9-12 per day)
        try:
            deadline = pd.to_datetime(task.get('deadline'))
            days_until_deadline = (deadline - datetime.now()).days
        except:
            days_until_deadline = 30
        
        hours_per_day = random.uniform(9, 12)  # Increased from 8-10
        available_hours = days_until_deadline * hours_per_day
        required_time = task.get('estimated_hours', 80)
        
        if available_hours <= 0:
            time_factor = 0.2
        elif available_hours < required_time:
            time_factor = available_hours / required_time
        else:
            time_factor = 1.0
        
        # 4. Complexity factor (reduced penalty: 15% instead of 30%)
        complexity_score = task.get('complexity_score', 0.5)
        complexity_risk = (complexity_score - 0) / 10 * self.complexity_risk
        complexity_factor = 1 - complexity_risk
        
        # 5. Combined probability
        probability = reputation * skill_match * time_factor * complexity_factor
        
        return max(0.05, min(0.95, probability))
    
    def is_task_urgent(self, task, urgency_threshold=1.5):
        """
        Check if task is urgent (hot) using urgency coefficient.
        Task is hot if urgency_coefficient >= hot_threshold (default 1.5)
        """
        try:
            deadline = pd.to_datetime(task.get('deadline'))
            urgency_coeff = self.calculate_urgency_coefficient(deadline, hot_threshold=urgency_threshold)
            return urgency_coeff >= urgency_threshold
        except:
            return False
    
    def update_task_urgency_after_round(self, tasks, time_elapsed=0.5):
        """Update task urgency by reducing deadline after each round."""
        for task in tasks:
            try:
                current_deadline = pd.to_datetime(task['deadline'])
                new_deadline = current_deadline - timedelta(days=time_elapsed)
                task['deadline'] = new_deadline.isoformat()
            except:
                pass
        return tasks
    
    def get_available_tasks_for_team(self, team, tasks, round_mode='all_hot', top_teams_ids=None):
        """
        Filter tasks available for team based on round mode and team rank.
        
        Args:
            team: Team dict
            tasks: Available tasks
            round_mode: 'top10' or 'escalated'
            top_teams_ids: Set of top 10% team IDs
        
        round_mode:
        - 'top10': Phase A - Only hot tasks (urgency_coeff >= 1.5) for TOP 10% teams
        - 'escalated': Phase B - ALL remaining tasks for ALL teams
        """
        available = []
        team_id = team['id']
        is_top_team = top_teams_ids is not None and team_id in top_teams_ids
        
        for task in tasks:
            # Check skill match threshold
            team_skills = set(team.get('skills', {}).keys()) if isinstance(team.get('skills', {}), dict) else set()
            required_skills = set(task.get('required_skills', []))
            
            if required_skills:
                matched = len(team_skills & required_skills)
                match_ratio = matched / len(required_skills)
                
                if match_ratio < self.skill_match_threshold:
                    continue
            
            # Check task visibility based on phase and urgency
            is_hot = self.is_task_urgent(task)
            
            if round_mode == 'top10':
                # Phase 1a: Only top 10% teams see hot tasks
                if is_hot and is_top_team:
                    available.append(task)
            
            elif round_mode == 'all_hot':
                # Phase 1b: All teams see hot tasks
                if is_hot:
                    available.append(task)
            
            else:  # escalated mode (Phase 2+)
                # All tasks visible to all teams
                available.append(task)
        
        return available
    
    def run_auction(self, teams, tasks, num_rounds=10):
        """
        Run 2-phase auction per round with escalation.
        
        Each round has 2 sub-phases:
        - Phase A: Top 10% teams choose from hot tasks
        - Phase B: All teams choose from all remaining tasks
        
        Escalation starts from Round 2+
        
        Returns: (assignments, reputation_history)
        """
        assignments = []
        available_tasks = list(tasks)
        team_workload = {team['id']: 0 for team in teams}  # Track remaining work time (rounds)
        team_current_task = {}  # Track current task info: {team_id: {'task_id': ..., 'probability': ...}}
        completed_tasks = {}  # Track task execution results: {task_id: {'success': bool, 'round': int, ...}}
        
        # Initialize reputation history
        reputation_history = {team['id']: [team.get('reputation', 0.85)] for team in teams}
        
        print(f"\n[AUCTION START] {len(available_tasks)} tasks, {len(teams)} teams")
        
        # Sort teams by reputation (for top 10% selection)
        teams_sorted = sorted(teams, key=lambda t: t.get('reputation', 0.85), reverse=True)
        
        # Identify top 10% teams ("крутые команды")
        top_10_percent_count = max(1, len(teams_sorted) // 10)
        top_teams_ids = set(t['id'] for t in teams_sorted[:top_10_percent_count])
        
        for round_num in range(1, num_rounds + 1):
            if not available_tasks:
                print(f"[ROUND {round_num}] No tasks left. Auction complete.")
                break
            
            print(f"\n[ROUND {round_num}] {len(available_tasks)} tasks available")
            
            # Calculate escalation (starts from round 2)
            if round_num >= 2:
                escalation_multiplier = (round_num - 1) * 0.1  # +10% per round starting from round 2
                print(f"  Escalation: +{escalation_multiplier*100:.0f}% reserve")
            else:
                escalation_multiplier = 0.0
            
            # Update urgency at the START of each round
            available_tasks = self.update_task_urgency_after_round(available_tasks)
            
            # First pass: Apply escalation to budgets and update urgency coefficients
            hot_tasks_count = 0
            regular_tasks_count = 0
            
            for task in available_tasks:
                try:
                    deadline = pd.to_datetime(task.get('deadline'))
                    urgency_coeff = self.calculate_urgency_coefficient(deadline, hot_threshold=self.hot_threshold)
                    task['urgency_coefficient'] = urgency_coeff
                    
                    # Apply escalation to budget (effective budget for this round)
                    base_budget = task.get('budget', task.get('value', 500000))
                    reserve = task.get('reserve', 0)
                    
                    if round_num >= 2:
                        escalation_bonus = reserve * (round_num - 1) * 0.1
                        effective_budget = base_budget + escalation_bonus
                    else:
                        escalation_bonus = 0
                        effective_budget = base_budget
                    
                    task['effective_budget'] = effective_budget
                    task['escalation_bonus'] = escalation_bonus
                    
                    # Count hot vs regular tasks
                    if urgency_coeff >= self.hot_threshold:
                        hot_tasks_count += 1
                        task['budget_increased_for_hotness'] = True
                    else:
                        regular_tasks_count += 1
                        task['budget_increased_for_hotness'] = False
                        
                except:
                    task['urgency_coefficient'] = 1.0
                    task['effective_budget'] = task.get('budget', 500000)
                    task['escalation_bonus'] = 0
                    task['budget_increased_for_hotness'] = False
                    regular_tasks_count += 1
            
            # Second pass: Calculate ranks based on effective budgets
            max_effective_budget = max((t.get('effective_budget', 500000) for t in available_tasks), default=500000)
            
            for task in available_tasks:
                try:
                    urgency_coeff = task.get('urgency_coefficient', 1.0)
                    effective_budget = task.get('effective_budget', 500000)
                    
                    # Budget factor based on EFFECTIVE (escalated) budget
                    budget_factor = (effective_budget / max_effective_budget) * 0.3 if max_effective_budget > 0 else 0.1
                    
                    # Update rank: base_rank × urgency_coeff + budget_factor
                    base_rank = task.get('base_rank', task.get('rank', 0.5))
                    task['rank'] = min(1.0, base_rank * urgency_coeff + budget_factor)
                        
                except:
                    task['rank'] = task.get('rank', 0.5)
            
            print(f"  Task distribution: {hot_tasks_count} 🔥 hot (urgency≥1.5), {regular_tasks_count} ✅ regular (urgency<1.5)")
            
            # Show top 3 tasks by rank (for visibility)
            sorted_tasks = sorted(available_tasks, key=lambda t: t.get('rank', 0), reverse=True)
            print(f"  Top 3 tasks by rank:")
            for i, task in enumerate(sorted_tasks[:3], 1):
                urgency = task.get('urgency_coefficient', 1.0)
                rank = task.get('rank', 0)
                effective_budget = task.get('effective_budget', 0)
                escalation = task.get('escalation_bonus', 0)
                hot_mark = '🔥' if urgency >= self.hot_threshold else '✅'
                if escalation > 0:
                    print(f"    {i}. {hot_mark} Task (rank={rank:.3f}, urgency={urgency:.2f}, budget={effective_budget:,.0f}₽ [+{escalation:,.0f}₽])")
                else:
                    print(f"    {i}. {hot_mark} Task (rank={rank:.3f}, urgency={urgency:.2f}, budget={effective_budget:,.0f}₽)")
            
            # Update team workload: decrease remaining time (1 round = ~1 day of work)
            for team_id in list(team_workload.keys()):
                if team_workload[team_id] > 0:
                    team_workload[team_id] -= 1
                    
                    # Task completed: update reputation using smart simulation
                    if team_workload[team_id] == 0 and team_id in team_current_task:
                        task_info = team_current_task[team_id]
                        
                        # Find team and task objects
                        team_obj = next((t for t in teams if t['id'] == team_id), None)
                        task_obj = next((t for t in tasks if t['id'] == task_info['task_id']), None)
                        
                        if team_obj and task_obj:
                            # Use smart simulation
                            success, probability, actual_time = simulate_task_execution(team_obj, task_obj)
                            
                            # Get task difficulty
                            task_difficulty = task_obj.get('difficulty', task_obj.get('complexity_score', 5))
                            
                            # Update reputation with smart logic
                            old_rep = team_obj.get('reputation', 0.85)
                            new_rep = update_team_reputation(team_obj, success, task_difficulty)
                            
                            status_mark = "✓" if success else "✗"
                            print(f"    [{status_mark}] Team {team_id} {'completed' if success else 'failed'} task {task_info['task_id']} (p={probability:.2f}, actual_time={actual_time:.1f}h). Rep: {old_rep:.2f} → {new_rep:.2f}")
                            
                            # Save completion result
                            completed_tasks[task_info['task_id']] = {
                                'success': success,
                                'round': round_num,
                                'actual_time': actual_time,
                                'probability': probability,
                                'team': team_obj,
                                'task': task_obj
                            }
                            
                            # If failed - return task to available pool for reassignment
                            if not success:
                                print(f"      ⟲ Task {task_info['task_id']} returned to pool (failed)")
                                available_tasks.append(task_obj)
                        
                        # Clear current task
                        del team_current_task[team_id]
            
            # ============================================================
            # PHASE A: Top 10% teams choose from HOT tasks
            # ============================================================
            print(f"\n  Phase A: Top {top_10_percent_count} teams, hot tasks only")
            eligible_teams_a = teams_sorted[:top_10_percent_count]
            round_mode_a = 'top10'
            
            phase_a_assignments = 0
            
            # Try to assign tasks in Phase A
            for team in eligible_teams_a:
                # Check if team is free (no remaining work time)
                if team_workload.get(team['id'], 0) > 0:
                    continue  # Занятая команда не может брать задачу
                
                # Get available tasks for this team
                team_tasks = self.get_available_tasks_for_team(team, available_tasks, round_mode_a, top_teams_ids)
                
                if not team_tasks:
                    continue
                
                # Sort tasks by rank (highest first) - самые горячие первыми
                team_tasks_sorted = sorted(team_tasks, key=lambda t: t.get('rank', 0.5), reverse=True)
                
                # Calculate budget ranks for stronger budget influence
                if team_tasks_sorted:
                    max_budget = max(t.get('effective_budget', t.get('budget', 500000)) for t in team_tasks_sorted)
                    min_budget = min(t.get('effective_budget', t.get('budget', 500000)) for t in team_tasks_sorted)
                    budget_range = max_budget - min_budget if max_budget > min_budget else 1
                
                # Choose best task from sorted (highest rank first)
                best_task = None
                best_utility = -float('inf')
                
                for task in team_tasks_sorted:
                    # Calculate probability
                    prob = self.calculate_probability_of_success(team, task)
                    
                    # Use pre-calculated effective budget (includes escalation)
                    effective_budget = task.get('effective_budget', task.get('budget', 500000))
                    
                    # Budget influence factor: tasks with higher budgets get bonus (0 to +30%)
                    budget_rank = (effective_budget - min_budget) / budget_range if budget_range > 0 else 0.5
                    budget_bonus = 1 + (budget_rank * 0.3)
                    
                    # Enhanced utility: probability * budget * budget_bonus
                    utility = prob * effective_budget * budget_bonus
                    
                    # Decision: accept if probability is acceptable (≥30%) and utility is best
                    if prob >= 0.3 and utility > best_utility:
                        best_utility = utility
                        best_task = task
                
                # Assign best task in Phase A
                if best_task:
                    base_budget = best_task.get('budget', 500000)
                    reserve = best_task.get('reserve', 0)
                    escalation_bonus = best_task.get('escalation_bonus', 0)
                    final_budget = best_task.get('effective_budget', base_budget)
                    
                    prob = self.calculate_probability_of_success(team, best_task)
                    
                    # Calculate task duration in rounds (estimated_hours / hours_per_day)
                    estimated_hours = best_task.get('estimated_hours', 80)
                    hours_per_day = 25  # Increased from 10 to speed up task completion
                    task_duration_rounds = max(1, int(estimated_hours / hours_per_day))
                    
                    # Get hotness info for logging
                    urgency_coeff = best_task.get('urgency_coefficient', 1.0)
                    is_hot = urgency_coeff >= self.hot_threshold
                    hot_mark = '🔥' if is_hot else '  '
                    
                    assignments.append({
                        'task_id': best_task['id'],
                        'assigned_team': team['id'],
                        'round': round_num,
                        'phase': 'A',
                        'probability': prob,
                        'base_budget': base_budget,
                        'reserve': reserve,
                        'escalation_bonus': escalation_bonus,
                        'final_budget': final_budget,
                        'duration_rounds': task_duration_rounds,
                        'urgency_coefficient': urgency_coeff,
                        'is_hot': is_hot
                    })
                    
                    # Detailed budget logging
                    if round_num >= 2 and escalation_bonus > 0:
                        print(f"      {hot_mark} Team {team['id']} took task {best_task['id']} (rank={best_task.get('rank', 0):.2f}, urgency={urgency_coeff:.2f})")
                        print(f"         💰 Budget: {base_budget:,.0f}₽ + {escalation_bonus:,.0f}₽ escalation = {final_budget:,.0f}₽")
                    else:
                        print(f"      {hot_mark} Team {team['id']} took task {best_task['id']} (rank={best_task.get('rank', 0):.2f}, urgency={urgency_coeff:.2f}, budget={final_budget:,.0f}₽)")
                    
                    # Team is now busy for task_duration_rounds
                    team_workload[team['id']] = task_duration_rounds
                    team_current_task[team['id']] = {
                        'task_id': best_task['id'],
                        'probability': prob
                    }
                    available_tasks.remove(best_task)
                    phase_a_assignments += 1
            
            print(f"    Phase A assigned: {phase_a_assignments} tasks")
            
            if not available_tasks:
                print(f"  All tasks assigned in Phase A!")
                continue
            
            # ============================================================
            # PHASE B: All teams choose from ALL remaining tasks
            # ============================================================
            print(f"\n  Phase B: All {len(teams_sorted)} teams, all remaining tasks")
            eligible_teams_b = teams_sorted
            round_mode_b = 'escalated'  # All tasks visible
            
            phase_b_assignments = 0
            
            # Try to assign tasks in Phase B
            for team in eligible_teams_b:
                # Check if team is free (no remaining work time)
                if team_workload.get(team['id'], 0) > 0:
                    continue  # Занятая команда не может брать задачу
                
                # Get available tasks for this team
                team_tasks = self.get_available_tasks_for_team(team, available_tasks, round_mode_b, top_teams_ids)
                
                if not team_tasks:
                    continue
                
                # Sort tasks by rank (highest first)
                team_tasks_sorted = sorted(team_tasks, key=lambda t: t.get('rank', 0.5), reverse=True)
                
                # Calculate budget ranks for stronger budget influence
                if team_tasks_sorted:
                    max_budget = max(t.get('effective_budget', t.get('budget', 500000)) for t in team_tasks_sorted)
                    min_budget = min(t.get('effective_budget', t.get('budget', 500000)) for t in team_tasks_sorted)
                    budget_range = max_budget - min_budget if max_budget > min_budget else 1
                
                # Choose best task from sorted (highest rank first)
                best_task = None
                best_utility = -float('inf')
                
                for task in team_tasks_sorted:
                    # Calculate probability
                    prob = self.calculate_probability_of_success(team, task)
                    
                    # Use pre-calculated effective budget (includes escalation)
                    effective_budget = task.get('effective_budget', task.get('budget', 500000))
                    
                    # Budget influence factor: tasks with higher budgets get bonus (0 to +30%)
                    budget_rank = (effective_budget - min_budget) / budget_range if budget_range > 0 else 0.5
                    budget_bonus = 1 + (budget_rank * 0.3)
                    
                    # Enhanced utility: probability * budget * budget_bonus
                    utility = prob * effective_budget * budget_bonus
                    
                    # Decision: accept if probability is acceptable (≥30%) and utility is best
                    if prob >= 0.3 and utility > best_utility:
                        best_utility = utility
                        best_task = task
                
                # Assign best task in Phase B
                if best_task:
                    base_budget = best_task.get('budget', 500000)
                    reserve = best_task.get('reserve', 0)
                    escalation_bonus = best_task.get('escalation_bonus', 0)
                    final_budget = best_task.get('effective_budget', base_budget)
                    
                    prob = self.calculate_probability_of_success(team, best_task)
                    
                    # Calculate task duration in rounds (estimated_hours / hours_per_day)
                    estimated_hours = best_task.get('estimated_hours', 80)
                    hours_per_day = 25  # Increased from 10 to speed up task completion
                    task_duration_rounds = max(1, int(estimated_hours / hours_per_day))
                    
                    # Get hotness info for logging
                    urgency_coeff = best_task.get('urgency_coefficient', 1.0)
                    is_hot = urgency_coeff >= self.hot_threshold
                    hot_mark = '🔥' if is_hot else '  '
                    
                    assignments.append({
                        'task_id': best_task['id'],
                        'assigned_team': team['id'],
                        'round': round_num,
                        'phase': 'B',
                        'probability': prob,
                        'base_budget': base_budget,
                        'reserve': reserve,
                        'escalation_bonus': escalation_bonus,
                        'final_budget': final_budget,
                        'duration_rounds': task_duration_rounds,
                        'urgency_coefficient': urgency_coeff,
                        'is_hot': is_hot
                    })
                    
                    # Detailed budget logging
                    if round_num >= 2 and escalation_bonus > 0:
                        print(f"      {hot_mark} Team {team['id']} took task {best_task['id']} (rank={best_task.get('rank', 0):.2f}, urgency={urgency_coeff:.2f})")
                        print(f"         💰 Budget: {base_budget:,.0f}₽ + {escalation_bonus:,.0f}₽ escalation = {final_budget:,.0f}₽")
                    else:
                        print(f"      {hot_mark} Team {team['id']} took task {best_task['id']} (rank={best_task.get('rank', 0):.2f}, urgency={urgency_coeff:.2f}, budget={final_budget:,.0f}₽)")
                    
                    # Team is now busy for task_duration_rounds
                    team_workload[team['id']] = task_duration_rounds
                    team_current_task[team['id']] = {
                        'task_id': best_task['id'],
                        'probability': prob
                    }
                    available_tasks.remove(best_task)
                    phase_b_assignments += 1
            
            print(f"    Phase B assigned: {phase_b_assignments} tasks")
            
            total_round_assignments = phase_a_assignments + phase_b_assignments
            print(f"  Total Round {round_num}: {total_round_assignments} tasks assigned")
            
            if total_round_assignments == 0:
                print(f"  [WARNING] No assignments in round {round_num}.")
            
            # Record reputation after each round
            for team in teams:
                reputation_history[team['id']].append(team.get('reputation', 0.85))
        
        # Mark unassigned tasks
        for task in available_tasks:
            assignments.append({
                'task_id': task['id'],
                'assigned_team': None,
                'round': None,
                'probability': 0.0,
                'base_budget': task.get('budget', 0),
                'reserve': task.get('reserve', 0),
                'escalation_bonus': 0,
                'final_budget': 0,
                'is_hot': False
            })
        
        assigned_count = sum(1 for a in assignments if a['assigned_team'] is not None)
        total_count = len(assignments)
        
        print(f"\n[AUCTION END] {assigned_count}/{total_count} tasks assigned ({assigned_count/total_count*100:.1f}%)")
        print(f"  Successfully completed: {len([t for t in completed_tasks.values() if t['success']])}/{len(completed_tasks)}")
        print(f"  Failed (returned to pool): {len([t for t in completed_tasks.values() if not t['success']])}/{len(completed_tasks)}")
        
        return assignments, reputation_history, completed_tasks
