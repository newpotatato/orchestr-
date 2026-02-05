import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import AgglomerativeClustering
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np

def group_similar_tasks(subtasks_df: pd.DataFrame, similarity_threshold: float = 0.7) -> pd.DataFrame:
    """
    Группирует похожие подзадачи в одну большую задачу.
    Параметры суммированной задачи: средняя сложность, суммарное время, объединенный стек, средний бюджет и т.д.

    :param subtasks_df: DataFrame с подзадачами.
    :param similarity_threshold: Порог схожести для группировки.
    :return: DataFrame с сгруппированными задачами.
    """
    if subtasks_df.empty:
        return subtasks_df

    # Создаем текстовые фичи для схожести: task + stack
    subtasks_df['text'] = subtasks_df['subtask'] + ' ' + subtasks_df['stack'].apply(lambda x: ' '.join(x) if isinstance(x, list) else str(x))

    # TF-IDF векторизация
    vectorizer = TfidfVectorizer()
    tfidf_matrix = vectorizer.fit_transform(subtasks_df['text'])

    # Кластеризация по схожести
    clustering = AgglomerativeClustering(n_clusters=None, distance_threshold=1-similarity_threshold, linkage='average')
    clusters = clustering.fit_predict(tfidf_matrix.toarray())

    subtasks_df['cluster'] = clusters

    # Группировка по кластерам
    grouped = subtasks_df.groupby('cluster').agg({
        'subtask': lambda x: ' | '.join(x),  # Объединить названия
        'difficulty': 'mean',  # Средняя сложность
        'time': 'sum',  # Суммарное время
        'value': 'mean',  # Средний бюджет
        'reserve': 'sum',  # Суммарный резерв
        'stack': lambda x: list(set(sum(x, []))),  # Объединенный стек
        'deadline': 'first',  # Первый дедлайн
        'company': lambda x: list(set(x)),  # Компании
        'start': 'first',  # Первый старт
        'synergy': lambda x: {},  # Пустая синергия для группы
        'original_task_id': lambda x: list(set(sum(x, [])))  # Список всех ID
    }).reset_index(drop=True)

    grouped.rename(columns={'subtask': 'task'}, inplace=True)
    return grouped