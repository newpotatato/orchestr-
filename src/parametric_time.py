import numpy as np
import random

class ParametricTimeModel:
    def __init__(self, params=None):
        # Параметры: [a_difficulty, b_stack_len, c_synergy, bias]
        self.params = params if params is not None else np.random.uniform(-1, 1, 4)

    def predict_time(self, difficulty: int, stack_len: int, synergy_score: float) -> float:
        """Линейная модель: время = a*difficulty + b*stack_len + c*synergy_score + bias"""
        return max(0.1, self.params[0] * difficulty + self.params[1] * stack_len + self.params[2] * synergy_score + self.params[3])

    def update_params_spsa(self, loss_grad, alpha=0.1, c=0.1):
        """Обновление параметров SPSA: theta = theta - alpha * grad"""
        self.params -= alpha * loss_grad

def calculate_synergy_score(synergy: dict) -> float:
    """Преобразует synergy dict в численный score (сумма процентов)"""
    if not synergy:
        return 0
    return sum(float(v.strip('%')) / 100 for v in synergy.values() if isinstance(v, str) and '%' in v)

def round_robin_select(decomposers: list, index: int) -> object:
    """Выбирает декомпозитора по Round Robin."""
    return decomposers[index % len(decomposers)]

def spsa_optimize(decomposers: list, tasks_data: list, alpha=0.01, c=0.1, gamma=0.01, max_iter=10):
    """
    SPSA-based consensus update по статье (формулы 5-7).
    Каждый декомпозитор j имеет свои параметры θ_j и обменивается с соседями.
    
    Формула (7): θ_j(τ) = θ_j(τ-1) - α_τ * (ĝ_j(τ) + γ_τ * Σ_{j'∈N_j} a^{jj'} * (θ_j - θ_j'))
    
    - Топология сети: ring (кольцо) - каждый связан с 2 соседями
    - Consensus term: γ_τ * Σ(weight * (θ_j - θ_j')) притягивает к соседям
    
    tasks_data: список (difficulty, stack_len, synergy_score, real_time, gamma)
    Возвращает (loss_history, params_history).
    """
    n = len(decomposers)
    loss_history = []
    params_history = []
    
    # Для диагностики
    large_gradient_count = 0
    gradient_norms_history = []
    step_sizes_history = []
    
    # Ring topology: каждый decomposer j связан с (j-1) и (j+1)
    def get_neighbors(j):
        return [(j - 1) % n, (j + 1) % n]
    
    for tau in range(max_iter):
        # Формула decay с log для медленного затухания
        alpha_t = alpha / np.log(tau + 2)      # learning rate
        beta_t = c / np.sqrt(tau + 1)          # perturbation scale
        gamma_t = gamma / np.log(tau + 2)      # consensus weight
        
        # Шаг 1: Для каждого decomposer вычислить SPSA градиент
        gradients = []
        for j, decomposer in enumerate(decomposers):
            # Формула (5): Генерировать случайное возмущение Δ_j(τ)
            delta = np.random.choice([-1, 1], len(decomposer.time_model.params))
            
            # Создать антиподальные точки x_j^+(τ) и x_j^-(τ)
            original_params = decomposer.time_model.params.copy()
            params_plus = original_params + beta_t * delta
            params_minus = original_params - beta_t * delta
            
            # Оценить loss (MSE) в обеих точках
            decomposer.time_model.params = params_plus
            loss_plus = sum((decomposer.time_model.predict_time(d, s, syn) - r)**2 
                          for d, s, syn, r, g in tasks_data)
            
            decomposer.time_model.params = params_minus
            loss_minus = sum((decomposer.time_model.predict_time(d, s, syn) - r)**2 
                           for d, s, syn, r, g in tasks_data)
            
            # Вернуть исходные параметры
            decomposer.time_model.params = original_params
            
            # Формула (6): SPSA gradient surrogate
            # ĝ_j(τ) = (y_j^+ - y_j^-) / (2β_τ) * Δ_j
            g_j = ((loss_plus - loss_minus) / (2 * beta_t)) * delta
            gradients.append(g_j)
        
        # Шаг 2: Consensus update для каждого decomposer (формула 7)
        new_params_list = []
        iteration_gradient_norms = []
        
        for j, decomposer in enumerate(decomposers):
            # Вычислить consensus correction с соседями
            # Σ_{j' ∈ N_j} a^{jj'} * (θ_j(τ-1) - θ_{j'}(τ-1))
            consensus_term = np.zeros_like(decomposer.time_model.params)
            neighbors = get_neighbors(j)
            weight = 1.0 / len(neighbors)  # a^{jj'} = 1/|N_j| для равномерных весов
            
            for j_prime in neighbors:
                consensus_term += weight * (decomposer.time_model.params - 
                                           decomposers[j_prime].time_model.params)
            
            # Формула (7): Обновление с градиентом + консенсусом
            # θ_j(τ) = θ_j(τ-1) - α_τ * (ĝ_j(τ) + γ_τ * consensus_term)
            gradient_update = gradients[j] + gamma_t * consensus_term
            
            # Gradient clipping для стабильности
            gradient_norm = np.linalg.norm(gradient_update)
            iteration_gradient_norms.append(gradient_norm)
            
            if gradient_norm > 100.0:
                gradient_update = gradient_update / gradient_norm * 100.0
                large_gradient_count += 1
            
            # Обновить параметры
            new_params = decomposer.time_model.params - alpha_t * gradient_update
            
            # Parameter clipping
            new_params = np.clip(new_params, -50, 50)
            
            new_params_list.append(new_params)
            
            # Отслеживание размера шага
            step_size = alpha_t * gradient_norm
            step_sizes_history.append(step_size)
        
        # Применить новые параметры
        for j, decomposer in enumerate(decomposers):
            decomposer.time_model.params = new_params_list[j]
        
        # Вычислить MSE
        total_loss = sum(
            sum((d.time_model.predict_time(diff, s, syn) - r)**2 
                for diff, s, syn, r, g in tasks_data)
            for d in decomposers
        )
        avg_loss = total_loss / (len(decomposers) * len(tasks_data))
        loss_history.append(avg_loss)
        
        # Сохранить параметры для визуализации
        params_snapshot = [d.time_model.params.copy() for d in decomposers]
        params_history.append(params_snapshot)
        
        # Диагностика каждые 10 итераций
        avg_grad_norm = np.mean(iteration_gradient_norms)
        gradient_norms_history.append(avg_grad_norm)
        
        if tau % 10 == 0 or tau == max_iter - 1:
            all_params = np.array([d.time_model.params for d in decomposers])
            params_std = np.std(all_params, axis=0)
            params_mean = np.mean(all_params, axis=0)
            
            avg_step = np.mean(step_sizes_history[-len(decomposers):]) if step_sizes_history else 0
            
            print(f"[τ={tau:3d}] MSE: {avg_loss:8.2f} | α={alpha_t:.6f} | γ={gamma_t:.6f} | grad_norm={avg_grad_norm:.2f} | step_size={avg_step:.6f}")
            print(f"        Params std: [{', '.join(f'{s:.3f}' for s in params_std[:4])}] | mean: [{', '.join(f'{m:.3f}' for m in params_mean[:4])}]")
    
    print(f"\n✓ Gradient clipping применён {large_gradient_count} раз(а)")
    print(f"\nДиагностика:")
    print(f"  Средняя норма градиента: {np.mean(gradient_norms_history):.3f}")
    print(f"  Средний размер шага: {np.mean(step_sizes_history):.6f}")
    print(f"  Финальный размер шага: {step_sizes_history[-1] if step_sizes_history else 0:.6f}")
    
    return loss_history, params_history