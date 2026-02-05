import pandas as pd
import numpy as np
import random

def generate_teams_db(num_teams: int = 100, skills_pool: list = None) -> pd.DataFrame:
    """
    Генерирует синтетическую БД команд.

    Каждая команда имеет:
    - team_id
    - skills: dict {skill: {'count': int, 'levels': list of 'junior'/'middle'/'senior'}}
    - reputation: float 0-1
    - rate_per_unit: float, ставка за единицу времени
    - decision_time: float, время принятия решения (единицы времени)

    :param num_teams: Количество команд.
    :param skills_pool: Список возможных навыков.
    :return: DataFrame с командами.
    """
    if skills_pool is None:
        skills_pool = ['Python', 'JavaScript', 'Java', 'C++', 'SQL', 'React', 'Django', 'Flask', 
                       'Angular', 'Vue', 'Node.js', 'Go', 'Rust', 'TypeScript', 'Kotlin', 'Swift',
                       'frontend', 'backend', 'fullstack', 'AI', 'ML', 'DevOps', 'QA', 'Data Science']

    teams = []
    for i in range(num_teams):
        # Разнообразие в размере команды: малые (1-3), средние (4-7), крупные (8-12 навыков)
        team_size_category = random.choices(
            ['small', 'medium', 'large'],
            weights=[0.4, 0.4, 0.2],  # 40% малые, 40% средние, 20% крупные
            k=1
        )[0]
        
        if team_size_category == 'small':
            num_skills = random.randint(1, 3)
        elif team_size_category == 'medium':
            num_skills = random.randint(4, 7)
        else:  # large
            num_skills = random.randint(8, min(12, len(skills_pool)))
        
        selected_skills = random.sample(skills_pool, num_skills)
        
        skills = {}
        for skill in selected_skills:
            # Разнообразие в количестве специалистов: от 1 до 15
            count = random.choices(
                [random.randint(1, 3), random.randint(4, 8), random.randint(9, 15)],
                weights=[0.6, 0.3, 0.1],  # 60% малые группы, 30% средние, 10% крупные
                k=1
            )[0]
            
            # Разнообразие в уровне специалистов
            # Молодые команды: больше junior
            # Опытные команды: больше middle/senior
            team_maturity = random.random()
            if team_maturity < 0.3:  # Молодая команда
                weights = [0.7, 0.25, 0.05]
            elif team_maturity < 0.7:  # Средняя команда
                weights = [0.4, 0.4, 0.2]
            else:  # Опытная команда
                weights = [0.2, 0.4, 0.4]
            
            levels = random.choices(['junior', 'middle', 'senior'], weights=weights, k=count)
            skills[skill] = {'count': count, 'levels': levels}

        reputation = 0.85  # Все команды начинают с одинаковой репутации (85% базовый шанс)
        
        # Разнообразие в ставках: бюджетные (10-40), средние (40-80), премиум (80-150)
        rate_category = random.choices(
            ['budget', 'standard', 'premium'],
            weights=[0.3, 0.5, 0.2],  # 30% бюджетные, 50% средние, 20% премиум
            k=1
        )[0]
        
        if rate_category == 'budget':
            rate_per_unit = random.uniform(10, 40)
        elif rate_category == 'standard':
            rate_per_unit = random.uniform(40, 80)
        else:  # premium
            rate_per_unit = random.uniform(80, 150)
        
        # Разнообразие в gamma: от очень эффективных (0.3) до медленных (2.5)
        gamma = random.triangular(0.3, 2.5, 1.2)  # Треугольное распределение с пиком в 1.2
        
        # Время принятия решения: зависит от репутации и размера команды
        # Более опытные команды (высокая репутация) принимают решения быстрее
        # Но большие команды могут принимать решения медленнее (больше согласований)
        base_decision_time = random.uniform(2.0, 8.0)
        reputation_factor = 1 - (reputation * 0.3)  # Высокая репутация снижает время на 30%
        size_factor = 1 + (num_skills * 0.05)  # Больше навыков = больше команда = медленнее
        decision_time = base_decision_time * reputation_factor * size_factor
        decision_time = max(1.0, min(10.0, decision_time))  # Диапазон [1, 10]

        teams.append({
            'team_id': i,
            'skills': skills,
            'reputation': reputation,
            'rate_per_unit': rate_per_unit,
            'gamma': gamma,
            'decision_time': decision_time,
            'busy': False
        })

    return pd.DataFrame(teams)

def calculate_team_coolness(team: dict, required_skills: list) -> float:
    """
    Рассчитывает крутость команды для задачи: сумма специалистов по нужным навыкам + репутация.

    junior=1, middle=2, senior=4
    """
    score = 0
    for skill in required_skills:
        if skill in team['skills']:
            levels = team['skills'][skill]['levels']
            for level in levels:
                if level == 'junior':
                    score += 1
                elif level == 'middle':
                    score += 2
                elif level == 'senior':
                    score += 4
    score += team['reputation'] * 10  # Вес репутации
    return score