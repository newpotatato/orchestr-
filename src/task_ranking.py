import pandas as pd
import numpy as np
from datetime import datetime

def calculate_urgency_coefficient(deadline, total_remaining_time, hot_threshold: float = 1.5, current_time: float = 0) -> float:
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
        # Конвертируем в дни
        deadline_ts = pd.to_datetime(deadline).timestamp() if isinstance(deadline, (str, pd.Timestamp)) else deadline
        current_ts = pd.to_datetime(current_time).timestamp() if isinstance(current_time, (str, pd.Timestamp)) else current_time
        if current_time == 0:
            current_ts = datetime.now().timestamp()
        
        # Время до дедлайна в днях
        days_until_deadline = (deadline_ts - current_ts) / (24 * 3600)
        
        # Суммарное время оставшихся задач в днях (предполагаем что time в часах, 8 часов = 1 день)
        total_days_needed = total_remaining_time / 8.0 if total_remaining_time > 0 else 1.0
        
        # urgency = (дней до дедлайна) / (дней нужно для выполнения)
        urgency = days_until_deadline / total_days_needed if total_days_needed > 0 else float('inf')
        
        # Коэффициент: если urgency < порога, то множитель > 1
        # coeff = max(1.0, hot_threshold / urgency)
        urgency_coefficient = max(1.0, hot_threshold / max(0.1, urgency))
        
        return min(3.0, urgency_coefficient)  # Максимум 3x множитель
    except Exception as e:
        return 1.0  # Дефолт если ошибка

def calculate_task_rank(grouped_tasks_df: pd.DataFrame, alpha: float = 0.4, beta: float = 0.3, gamma: float = 0.3, 
                        hot_threshold: float = 1.5, sum_time_column: str = 'time') -> pd.DataFrame:
    """
    Рассчитывает ранг для каждой задачи: нормализованная сумма сложности, количества проектов и бюджета,
    умноженная на коэффициент горячести.
    
    Rank = (α × norm_difficulty + β × norm_project_count + γ × norm_value) × urgency_coefficient
    
    urgency_coefficient = max(1.0, hot_threshold / urgency)
    urgency = (дедлайн - текущее_время) / суммарное_время_оставшихся_задач

    :param grouped_tasks_df: DataFrame с сгруппированными задачами.
    :param alpha: Вес сложности.
    :param beta: Вес количества проектов.
    :param gamma: Вес бюджета.
    :param hot_threshold: Порог горячести для расчета urgency_coefficient
    :param sum_time_column: Название колонки с суммарным временем оставшихся задач
    :return: DataFrame с добавленными столбцами 'rank' и 'urgency_coefficient'.
    """
    if grouped_tasks_df.empty:
        return grouped_tasks_df

    # Нормализация сложности (1-10 -> 0-1)
    grouped_tasks_df['norm_difficulty'] = (grouped_tasks_df['difficulty'] - 1) / 9

    # Количество проектов: длина original_task_id
    grouped_tasks_df['project_count'] = grouped_tasks_df['original_task_id'].apply(len)
    max_count = grouped_tasks_df['project_count'].max()
    grouped_tasks_df['norm_project_count'] = grouped_tasks_df['project_count'] / max_count if max_count > 0 else 0

    # Нормализация бюджета
    max_value = grouped_tasks_df['value'].max()
    grouped_tasks_df['norm_value'] = grouped_tasks_df['value'] / max_value if max_value > 0 else 0

    # Базовый ранг (без учета горячести)
    base_rank = alpha * grouped_tasks_df['norm_difficulty'] + beta * grouped_tasks_df['norm_project_count'] + gamma * grouped_tasks_df['norm_value']

    # Коэффициент горячести
    # Если в DataFrame есть колонка с суммарным временем, используем её
    if sum_time_column in grouped_tasks_df.columns:
        total_time = grouped_tasks_df[sum_time_column]
    else:
        # Иначе используем просто time
        total_time = grouped_tasks_df.get('time', grouped_tasks_df.get('duration', 0))
    
    grouped_tasks_df['urgency_coefficient'] = grouped_tasks_df.apply(
        lambda row: calculate_urgency_coefficient(
            row.get('deadline', datetime.now()), 
            total_time.loc[row.name] if hasattr(total_time, 'loc') else total_time,
            hot_threshold
        ), 
        axis=1
    )

    # Финальный ранг с учетом горячести
    grouped_tasks_df['rank'] = base_rank * grouped_tasks_df['urgency_coefficient']

    return grouped_tasks_df