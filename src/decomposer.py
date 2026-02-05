import json
import requests
from typing import List
from parametric_time import ParametricTimeModel, calculate_synergy_score

class decomposer:
    def __init__(self, model_name: str, api_token: str, num_subtasks: int = 5, time_params=None):
        self.model = model_name
        self.api_token = api_token
        self.headers = {
            "Authorization": f"Bearer {self.api_token}",
            "Content-Type": "application/json"
        }
        self.base_url = "https://api.openai.com/v1/chat/completions"
        self.num_subtasks = num_subtasks
        self.time_model = ParametricTimeModel(time_params)

    def _parse_subtask(self, s: str) -> dict:
        """Парсит строку подзадачи в структурированный словарь"""
        s = s.strip()
        if not s:
            return {
                'task': '',
                'difficulty': 0,
                'synergy': {},
                'stack': [],
                'time': 0
            }

        try:
            # Извлекаем название задачи
            task_part, _, rest = s.partition(', оценка сложности: ')
            task = task_part.strip()
            
            # Извлекаем сложность и следующий остаток
            difficulty_part, _, rest = rest.partition(', синергия: ')
            difficulty = int(''.join(filter(str.isdigit, difficulty_part)))
            
            # Извлекаем синергию и стек
            synergy_part, _, rest = rest.partition(', стек: ')
            
            # Обрабатываем строку синергии
            synergy_str = synergy_part.strip()
            synergy = {}
            if synergy_str and synergy_str != '{}':
                try:
                    if synergy_str.startswith('"') and synergy_str.endswith('"'):
                        synergy_str = synergy_str[1:-1]
                    synergy = json.loads(synergy_str)
                except json.JSONDecodeError:
                    synergy_items = {}
                    for item in synergy_str.strip('{}').split(','):
                        if ':' in item:
                            key, value = item.split(':', 1)
                            key = key.strip().strip('"')
                            value = value.strip().strip('"')
                            synergy_items[key] = value
                    synergy = synergy_items
            
            # Извлекаем стек и время
            stack_part, _, time_part = rest.partition(', время: ')
            stack = [tech.strip() for tech in stack_part.split(',') if tech.strip()]
            time = int(''.join(filter(str.isdigit, time_part))) if time_part else 0

            return {
                'task': task,
                'difficulty': difficulty,
                'synergy': synergy,
                'stack': stack,
                'time': time
            }
        except Exception as e:
            print(f"Ошибка при парсинге подзадачи '{s}': {str(e)}")
            return {
                'task': '',
                'difficulty': 0,
                'synergy': {},
                'stack': [],
                'time': 0
            }

    def decomposer_task(self, task: str) -> List:
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": "Твоя задача - разбить задачу на подзадачи, также определить их сложность (оценка сложности происходит по шкале от 1 до 10, где 1 - самая простая, а 10 - самая сложная), указать синергию с другими подзадачами (формат: {\"Задача X\": \"+15%\", \"Задача Y\": \"-5%\"}) и списком указать необходимый технический стек для выполнения этой задачи. Подзадачи должны быть конкретными и измеримыми. Ответь только в формате JSON массива объектов без дополнительного текста. Пример ответа: [{\"task\": \"Подзадача 1\", \"difficulty\": 3, \"synergy\": {\"Подзадача 2\": \"+10%\"}, \"stack\": [\"JavaScript\", \"frontend\"]}, {\"task\": \"Подзадача 2\", \"difficulty\": 7, \"synergy\": {\"Подзадача 1\": \"+10%\", \"Подзадача 3\": \"-5%\"}, \"stack\": [\"Python\", \"backend\"]}]"
                },
                {
                    "role": "user",
                    "content": f"Раздели на {self.num_subtasks} подзадач следующую задачу: {task}"
                }
            ],
        }
        
        try:
            response = requests.post(self.base_url, headers=self.headers, json=payload)
            if response.status_code == 200:
                response_data = response.json()
                generated_text = response_data['choices'][0]['message']['content']
                try:
                    subtasks = json.loads(generated_text)
                    if isinstance(subtasks, list) and all(isinstance(s, dict) for s in subtasks):
                        # Добавить время через модель
                        for sub in subtasks:
                            stack_len = len(sub.get('stack', []))
                            synergy_score = calculate_synergy_score(sub.get('synergy', {}))
                            sub['time'] = int(self.time_model.predict_time(sub['difficulty'], stack_len, synergy_score))
                        return subtasks
                except json.JSONDecodeError as e:
                    print(f"Ошибка при разборе JSON ответа: {str(e)}")
                    print(f"Полученный текст: {generated_text}")
                    return []
            else:
                print(f"Ошибка API {response.status_code}: {response.text}")
                # Synthetic fallback
                subtasks = []
                for i in range(self.num_subtasks):
                    sub = {
                        'task': f"Подзадача {i+1} для {task[:20]}...",
                        'difficulty': (i % 5) + 1,
                        'synergy': {},
                        'stack': ['Python', 'AI'] if i % 2 == 0 else ['JavaScript', 'Web'],
                        'time': 1
                    }
                    subtasks.append(sub)
                return subtasks
        except requests.exceptions.RequestException as e:
            print(f"Ошибка сети при запросе к API: {str(e)}")
            # Synthetic fallback
            subtasks = []
            for i in range(self.num_subtasks):
                sub = {
                    'task': f"Подзадача {i+1} для {task[:20]}...",
                    'difficulty': (i % 5) + 1,
                    'synergy': {},
                    'stack': ['Python', 'AI'] if i % 2 == 0 else ['JavaScript', 'Web'],
                    'time': 1
                }
                subtasks.append(sub)
            return subtasks