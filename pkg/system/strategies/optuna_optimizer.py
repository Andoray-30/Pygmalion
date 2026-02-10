#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Optuna TPE 参数优化器 - 快速收敛的贝叶斯优化方案
适用于短迭代场景（5-10次试验内收敛）
"""
import optuna
from typing import Dict, Any, Callable, Optional
import logging

# 禁用 Optuna 的冗长日志
optuna.logging.set_verbosity(optuna.logging.WARNING)


class OptunaParameterOptimizer:
    """
    基于 TPE（Tree-structured Parzen Estimator）的参数优化器
    
    核心优势：
    - 5-10 次试验内快速收敛
    - 自动学习"好参数"的分布
    - 支持多参数同时优化
    - 内置智能剪枝（Pruning）
    """
    
    def __init__(
        self,
        n_trials: int = 5,
        n_startup_trials: int = 2,
        seed: int = 42,
        pruning_enabled: bool = True
    ):
        """
        初始化优化器
        
        Args:
            n_trials: 总试验次数（建议 5-10）
            n_startup_trials: 前几次随机探索（建议 2-3）
            seed: 随机种子（保证可复现）
            pruning_enabled: 是否启用剪枝（提前终止差的试验）
        """
        self.n_trials = n_trials
        self.seed = seed
        
        # TPE 采样器：适合连续+离散混合参数
        self.sampler = optuna.samplers.TPESampler(
            seed=seed,
            n_startup_trials=n_startup_trials,  # 前N次随机探索
            multivariate=True,  # 考虑参数间相关性
        )
        
        # 剪枝器：MedianPruner 适合短迭代
        self.pruner = None
        if pruning_enabled:
            self.pruner = optuna.pruners.MedianPruner(
                n_startup_trials=n_startup_trials,
                n_warmup_steps=0,  # 不等待，立即剪枝
            )
        
        self.study = None
        self.best_params = None
        self.best_score = None
    
    def optimize(
        self,
        objective_fn: Callable,
        param_space: Dict[str, Dict[str, Any]],
        direction: str = "maximize",
        study_name: Optional[str] = None,
        show_progress: bool = True
    ) -> Dict[str, Any]:
        """
        执行优化
        
        Args:
            objective_fn: 目标函数，签名 fn(trial) -> float
            param_space: 参数空间定义，格式：
                {
                    "cfg_scale": {"type": "float", "low": 6.0, "high": 10.0},
                    "steps": {"type": "int", "low": 24, "high": 32},
                    "cn_weight": {"type": "float", "low": 0.7, "high": 1.2}
                }
            direction: "maximize" 或 "minimize"
            study_name: 研究名称（用于日志）
            show_progress: 是否显示进度条
        
        Returns:
            dict: {"best_params": {...}, "best_score": 0.85, "trials": [...]}
        """
        # 创建 Study
        self.study = optuna.create_study(
            study_name=study_name or "pygmalion_optimization",
            direction=direction,
            sampler=self.sampler,
            pruner=self.pruner
        )
        
        # 包装目标函数，注入参数空间
        def wrapped_objective(trial):
            # 让 Optuna 建议参数
            suggested_params = self._suggest_params(trial, param_space)
            
            # 调用用户的目标函数
            score = objective_fn(trial, suggested_params)
            
            return score
        
        # 执行优化
        self.study.optimize(
            wrapped_objective,
            n_trials=self.n_trials,
            show_progress_bar=show_progress,
            callbacks=[self._log_callback] if show_progress else None
        )
        
        # 保存最优结果
        self.best_params = self.study.best_params
        self.best_score = self.study.best_value
        
        return {
            "best_params": self.best_params,
            "best_score": self.best_score,
            "n_trials": len(self.study.trials),
            "trials_summary": [
                {
                    "trial_number": t.number,
                    "params": t.params,
                    "score": t.value,
                    "state": t.state.name
                }
                for t in self.study.trials
            ]
        }
    
    def _suggest_params(
        self,
        trial: optuna.Trial,
        param_space: Dict[str, Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        根据参数空间定义，让 Optuna 建议参数
        
        Args:
            trial: Optuna Trial 对象
            param_space: 参数空间定义
        
        Returns:
            dict: 建议的参数字典
        """
        suggested = {}
        
        for param_name, config in param_space.items():
            param_type = config.get("type")
            
            if param_type == "float":
                suggested[param_name] = trial.suggest_float(
                    param_name,
                    config["low"],
                    config["high"],
                    step=config.get("step"),
                    log=config.get("log", False)
                )
            
            elif param_type == "int":
                suggested[param_name] = trial.suggest_int(
                    param_name,
                    config["low"],
                    config["high"],
                    step=config.get("step", 1),
                    log=config.get("log", False)
                )
            
            elif param_type == "categorical":
                suggested[param_name] = trial.suggest_categorical(
                    param_name,
                    config["choices"]
                )
            
            else:
                raise ValueError(f"未知参数类型: {param_type}")
        
        return suggested
    
    def _log_callback(self, study: optuna.Study, trial: optuna.Trial):
        """
        每次试验后的回调（用于日志）
        """
        if trial.state == optuna.trial.TrialState.COMPLETE:
            print(f"✅ Trial {trial.number}: score={trial.value:.3f}, params={trial.params}")
        elif trial.state == optuna.trial.TrialState.PRUNED:
            print(f"✂️ Trial {trial.number}: 已剪枝（提前终止）")
        elif trial.state == optuna.trial.TrialState.FAIL:
            print(f"❌ Trial {trial.number}: 失败")
    
    def get_best_params(self) -> Optional[Dict[str, Any]]:
        """获取最优参数"""
        return self.best_params
    
    def get_best_score(self) -> Optional[float]:
        """获取最优分数"""
        return self.best_score
    
    def get_param_importances(self) -> Dict[str, float]:
        """
        获取参数重要性（需要至少完成 n_trials 次试验）
        
        Returns:
            dict: 参数名 -> 重要性分数（0-1）
        """
        if self.study is None or len(self.study.trials) < self.n_trials:
            return {}
        
        try:
            importances = optuna.importance.get_param_importances(self.study)
            return importances
        except Exception as e:
            print(f"⚠️ 无法计算参数重要性: {e}")
            return {}


class OptunaParameterOptimizer_WithConstraints(OptunaParameterOptimizer):
    """
    增强版优化器：支持约束条件（硬约束剪枝）
    
    适用场景：
    - 人物一致性必须 > 0.7 (提高从0.6)
    - 姿态相似度必须 > 0.80 (降低从0.85，更灵活)
    - 等等
    """
    
    def __init__(self, constraints: Optional[Dict[str, Any]] = None, **kwargs):
        """
        Args:
            constraints: 约束字典，格式：
                {
                    "character_consistency": {"min": 0.7},
                    "pose_similarity": {"min": 0.80}
                }
        """
        super().__init__(**kwargs)
        self.constraints = constraints or {}
    
    def should_prune(self, trial: optuna.Trial, result: Dict[str, float]) -> bool:
        """
        检查是否应该剪枝（基于约束条件）
        
        Args:
            trial: 当前 Trial
            result: 评分结果字典
        
        Returns:
            bool: True 表示应该剪枝
        """
        for metric_name, constraint in self.constraints.items():
            value = result.get(metric_name)
            
            if value is None:
                continue
            
            # 检查最小值约束
            if "min" in constraint and value < constraint["min"]:
                print(f"✂️ 剪枝: {metric_name}={value:.2f} < {constraint['min']}")
                return True
            
            # 检查最大值约束
            if "max" in constraint and value > constraint["max"]:
                print(f"✂️ 剪枝: {metric_name}={value:.2f} > {constraint['max']}")
                return True
        
        return False


# ==================== 使用示例 ====================
if __name__ == "__main__":
    # 示例 1: 基础优化
    def simple_objective(trial, params):
        """简单的目标函数示例"""
        cfg = params["cfg_scale"]
        steps = params["steps"]
        
        # 模拟生成+评分（实际中调用 engine.generate + evaluator）
        score = 1.0 - abs(cfg - 7.5) / 10.0 - abs(steps - 28) / 50.0
        return score
    
    optimizer = OptunaParameterOptimizer(n_trials=5)
    result = optimizer.optimize(
        objective_fn=simple_objective,
        param_space={
            "cfg_scale": {"type": "float", "low": 6.0, "high": 10.0},
            "steps": {"type": "int", "low": 24, "high": 32}
        }
    )
    
    print("\n" + "="*50)
    print(f"最优参数: {result['best_params']}")
    print(f"最优分数: {result['best_score']:.3f}")
    print("="*50)
    
    # 示例 2: 带约束的优化
    def constrained_objective(trial, params):
        """带约束的目标函数"""
        cfg = params["cfg_scale"]
        
        # 模拟评分结果
        result = {
            "final_score": 0.85,
            "character_consistency": 0.65,  # 低于约束
        }
        
        # 检查约束
        optimizer_with_constraints = OptunaParameterOptimizer_WithConstraints(
            constraints={"character_consistency": {"min": 0.7}}
        )
        
        if optimizer_with_constraints.should_prune(trial, result):
            raise optuna.TrialPruned()
        
        return result["final_score"]
    
    print("\n示例 2: 带约束优化（会被剪枝）")
