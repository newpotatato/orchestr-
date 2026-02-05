import pandas as pd
import json
import os
from typing import Optional, List, Dict
from decomposer import decomposer
import concurrent.futures
import random
from itertools import cycle
import numpy as np
import math
from auction import compute_shapley_values

CACHE_FILE = os.path.join(os.path.dirname(__file__), "..", "data", "cache", "task_decomposition_cache.json")

def load_cache() -> Dict[str, List]:
    """Загружает кэш из файла."""
    if os.path.exists(CACHE_FILE):
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_cache(cache: Dict[str, List]):
    """Сохраняет кэш в файл."""
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=4)

def get_cached_subtasks(task: str, cache: Dict[str, List]) -> Optional[List]:
    """Проверяет кэш по хэшу задачи."""
    import hashlib
    task_hash = hashlib.md5(task.encode("utf-8")).hexdigest()
    return cache.get(task_hash)

def cache_subtasks(task: str, subtasks: List, cache: Dict[str, List]):
    """Добавляет подзадачи в кэш."""
    import hashlib
    task_hash = hashlib.md5(task.encode("utf-8")).hexdigest()
    cache[task_hash] = [sub["task"] for sub in subtasks]  # Сохраняем только названия для совместимости

def process_tenders(csv_path: str = "combined_tenders.csv", num_rows: Optional[int] = None, use_cache: bool = True, save_output: bool = True, output_path: str = "processed_subtasks.csv", decomposers: list = None) -> pd.DataFrame:
    """
    Обрабатывает тендеры из CSV: разлагает задачи на подзадачи и собирает в DataFrame.

    :param csv_path: Путь к CSV файлу с тендерами.
    :param num_rows: Количество строк для обработки (None - все).
    :param use_cache: Использовать кэширование.
    :param save_output: Сохранить результат в CSV.
    :param output_path: Путь для сохранения.
    :return: DataFrame с подзадачами.
    """
    # Загрузка данных
    data = pd.read_csv(csv_path, encoding="windows-1251")
    if num_rows:
        data = data.head(num_rows)

    # Инициализация decomposer
    if decomposers is None:
        decomposers = [decomposer(
            model_name="meta-llama/Llama-3.3-70B-Instruct:groq",
            api_token=os.getenv("HF_TOKEN", ""),
            num_subtasks=5
        )]

    # Загрузка кэша
    cache = load_cache() if use_cache else {}

    # Round-robin для декомпозиторов
    decomposer_cycle = cycle(decomposers)

    # Функция для обработки одной задачи
    def process_task(row):
        index = row.name
        task_name = row["Наименование закупки"]
        cached = get_cached_subtasks(task_name, cache) if use_cache else None

        if cached:
            subtasks = [{"task": sub, "difficulty": 1, "synergy": {}, "stack": [], "time": 1} for sub in cached]
        else:
            # Выбрать декомпозитор по round-robin
            decomposer_instance = next(decomposer_cycle)
            subtasks = decomposer_instance.decomposer_task(task_name)
            if use_cache:
                cache_subtasks(task_name, subtasks, cache)

        # Сбор данных
        task_subtasks = []
        for subtask in subtasks:
            task_subtasks.append({
                "original_task_id": index,
                "subtask": subtask["task"],
                "difficulty": subtask["difficulty"],
                "value": row["Начальная (максимальная) цена контракта"],
                "stack": subtask["stack"],
                "deadline": row["Дата окончания подачи заявок"],
                "company": row["Наименование Заказчика"],
                "start": row["Дата начала подачи заявок"],
                "synergy": subtask["synergy"],
                "time": subtask["time"]
            })
        return task_subtasks

    # Параллельная обработка
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(decomposers)) as executor:
        futures = [executor.submit(process_task, row) for _, row in data.iterrows()]
        all_subtasks = []
        for future in concurrent.futures.as_completed(futures):
            all_subtasks.extend(future.result())

    subtasks_database = pd.DataFrame(all_subtasks)

    # Сохранение кэша
    if use_cache:
        save_cache(cache)

    # Сохранение результата
    if save_output:
        subtasks_database.to_csv(output_path, index=False, encoding="utf-8")

    return subtasks_database

def process_batch_projects(csv_path: str = "combined_tenders.csv", batch_size: int = 50, use_cache: bool = True, save_output: bool = True, output_path: str = "processed_subtasks.csv", decomposers: list = None) -> pd.DataFrame:
    """
    Обрабатывает батч проектов из CSV: параллельно разлагает каждый проект на подзадачи.

    :param csv_path: Путь к CSV файлу с тендерами.
    :param batch_size: Размер батча (число проектов).
    :param use_cache: Использовать кэширование.
    :param save_output: Сохранить результат в CSV.
    :param output_path: Путь для сохранения.
    :param decomposers: Список декомпозиторов с разными time_params.
    :return: DataFrame с подзадачами.
    """
    # Загрузка данных
    data = pd.read_csv(csv_path, encoding="windows-1251")
    data = data.head(batch_size)  # Батч из batch_size проектов

    # Инициализация decomposer с разными time_params
    if decomposers is None:
        time_params_variations = [
            [0.5, 0.1],  # Вариация 1
            [1.0, 0.2],  # Вариация 2
            [0.8, 0.15], # Вариация 3
            [0.3, 0.05]  # Вариация 4
        ]
        decomposers = []
        for i, params in enumerate(time_params_variations):
            decomposers.append(decomposer(
                model_name="meta-llama/Llama-3.3-70B-Instruct:groq",
                api_token=os.getenv("HF_TOKEN", ""),
                num_subtasks=5,
                time_params=params
            ))

    # Загрузка кэша
    cache = load_cache() if use_cache else {}

    # Функция для декомпозиции одного проекта
    def decompose_project(row):
        index = row.name
        task_name = row["Наименование закупки"]
        project_budget = row["Начальная (максимальная) цена контракта"]
        cached = get_cached_subtasks(task_name, cache) if use_cache else None

        if cached:
            subtasks = [{"task": sub, "difficulty": 1, "synergy": {}, "stack": [], "time": 1} for sub in cached]
        else:
            # Выбрать декомпозитор случайно
            decomposer_instance = random.choice(decomposers)
            subtasks = decomposer_instance.decomposer_task(task_name)
            if use_cache:
                cache_subtasks(task_name, subtasks, cache)

        # Распределить бюджет с Shapley
        n = len(subtasks)
        if n > 0:
            players = list(range(n)) + ['reserve']  # Индексы субтасок + резерв
            def v(S):
                task_value = sum(subtasks[i]['difficulty'] for i in S if isinstance(i, int))
                reserve_value = 1 if 'reserve' in S else 0  # Фиксированная ценность резерва
                return task_value + reserve_value
            shapley = compute_shapley_values(v, players)
            total_budget = project_budget
            for i in range(n):
                subtasks[i]['value'] = shapley[i] * total_budget
            reserve_total = shapley['reserve'] * total_budget
            for sub in subtasks:
                sub['reserve'] = reserve_total / n  # Резерв порционно на каждую
        else:
            for sub in subtasks:
                sub['value'] = project_budget
                sub['reserve'] = 0

        # Сбор данных
        project_subtasks = []
        for subtask in subtasks:
            project_subtasks.append({
                "original_task_id": [index],  # Список для совместимости с группировкой
                "subtask": subtask["task"],
                "difficulty": subtask["difficulty"],
                "value": subtask["value"],
                "reserve": subtask["reserve"],
                "stack": subtask["stack"],
                "deadline": row["Дата окончания подачи заявок"],
                "company": row["Наименование Заказчика"],
                "start": row["Дата начала подачи заявок"],
                "synergy": subtask["synergy"],
                "time": subtask["time"]
            })
        return project_subtasks

    # Параллельная декомпозиция
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(decomposers)) as executor:
        futures = [executor.submit(decompose_project, row) for _, row in data.iterrows()]
        all_subtasks = []
        for future in concurrent.futures.as_completed(futures):
            all_subtasks.extend(future.result())

    subtasks_df = pd.DataFrame(all_subtasks)

    # Группировка похожих задач
    from task_grouping import group_similar_tasks
    grouped_df = group_similar_tasks(subtasks_df)

    # Ранжирование
    from task_ranking import calculate_task_rank
    ranked_df = calculate_task_rank(grouped_df, alpha=0.4, beta=0.3, gamma=0.3, hot_threshold=1.5)

    # Сохранение кэша
    if use_cache:
        save_cache(cache)

    # Сохранение результата
    if save_output:
        ranked_df.to_csv(output_path, index=False, encoding="utf-8")

    return ranked_df

if __name__ == "__main__":
    # Пример запуска: обработка первых 10 строк
    result = process_tenders(num_rows=10)
    print(f"Обработано {len(result)} подзадач")
    print(result.head())
