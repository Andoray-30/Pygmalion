#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Optuna 优化器单元测试（不依赖 Forge）
验证 TPE 优化器核心逻辑是否正确
"""
import sys
import os

# 项目路径（从tests文件夹向上）
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

import optuna
from pkg.system.strategies.optuna_optimizer import (
    OptunaParameterOptimizer,
    OptunaParameterOptimizer_WithConstraints
)

def mock_objective(trial, params):
    """模拟目标函数：cfg_scale 接近 7.0 时得分最高"""
    cfg = params.get('cfg_scale', 7.0)
    steps = params.get('steps', 28)
    
    # 模拟得分：cfg 在 7.0 附近最优
    score = 1.0 - abs(cfg - 7.0) / 10.0
    # 添加 steps 的轻微影响
    score += (steps - 20) / 100.0
    
    return max(0.0, min(1.0, score))

def test_basic_optimizer():
    """测试基础优化器"""
    print("\n" + "="*70)
    print("🧪 测试 1: 基础 OptunaParameterOptimizer")
    print("="*70)
    
    param_space = {
        "cfg_scale": {"type": "float", "low": 5.0, "high": 10.0},
        "steps": {"type": "int", "low": 20, "high": 32}
    }
    
    optimizer = OptunaParameterOptimizer(
        n_trials=5,
        n_startup_trials=2,
        pruning_enabled=False
    )
    
    result = optimizer.optimize(
        objective_fn=mock_objective,
        param_space=param_space,
        direction="maximize",
        study_name="test_basic"
    )
    
    print(f"\n📊 优化结果:")
    print(f"   最优分数: {result['best_score']:.4f}")
    print(f"   最优参数: cfg_scale={result['best_params']['cfg_scale']:.2f}, steps={result['best_params']['steps']}")
    print(f"   试验次数: {len(result['trials_summary'])}")
    
    # 验证 cfg_scale 应该收敛到 7.0 附近
    best_cfg = result['best_params']['cfg_scale']
    assert 6.5 <= best_cfg <= 7.5, f"CFG 应该收敛到 7.0 附近，实际为 {best_cfg}"
    print("   ✅ CFG 正确收敛到 7.0 附近")
    
    return True

def test_constraint_optimizer():
    """测试带约束的优化器"""
    print("\n" + "="*70)
    print("🧪 测试 2: 带约束的 OptunaParameterOptimizer_WithConstraints")
    print("="*70)
    
    param_space = {
        "cfg_scale": {"type": "float", "low": 5.0, "high": 10.0},
        "steps": {"type": "int", "low": 20, "high": 32}
    }
    
    constraints = {
        "min_score": 0.85  # 分数必须 > 0.85，否则剪枝
    }
    
    def constrained_objective(trial, params):
        """带约束检查的目标函数"""
        score = mock_objective(trial, params)
        
        # 模拟约束检查
        if score < constraints['min_score']:
            raise optuna.TrialPruned(f"分数 {score:.4f} 低于阈值 {constraints['min_score']}")
        
        return score
    
    optimizer = OptunaParameterOptimizer_WithConstraints(
        n_trials=10,
        n_startup_trials=2,
        pruning_enabled=True,
        constraints=constraints
    )
    
    result = optimizer.optimize(
        objective_fn=constrained_objective,
        param_space=param_space,
        direction="maximize",
        study_name="test_constraints"
    )
    
    print(f"\n📊 优化结果:")
    print(f"   最优分数: {result['best_score']:.4f}")
    print(f"   最优参数: {result['best_params']}")
    print(f"   完成试验: {len([t for t in result['trials_summary'] if t['state'] == 'COMPLETE'])}")
    print(f"   剪枝试验: {len([t for t in result['trials_summary'] if t['state'] == 'PRUNED'])}")
    
    # 验证最优分数满足约束
    assert result['best_score'] >= constraints['min_score'], f"最优分数应满足约束 >= {constraints['min_score']}"
    print(f"   ✅ 约束满足：分数 {result['best_score']:.4f} >= {constraints['min_score']}")
    
    return True

def test_categorical_params():
    """测试分类参数"""
    print("\n" + "="*70)
    print("🧪 测试 3: 分类参数支持")
    print("="*70)
    
    param_space = {
        "cfg_scale": {"type": "float", "low": 5.0, "high": 10.0},
        "sampler": {"type": "categorical", "choices": ["Euler a", "DPM++ 2M"]}
    }
    
    def categorical_objective(trial, params):
        """包含分类参数的目标函数"""
        score = mock_objective(trial, params)
        # Euler a 稍微好一点
        if params.get('sampler') == "Euler a":
            score += 0.02
        return score
    
    optimizer = OptunaParameterOptimizer(
        n_trials=8,
        n_startup_trials=2,
        pruning_enabled=False
    )
    
    result = optimizer.optimize(
        objective_fn=categorical_objective,
        param_space=param_space,
        direction="maximize",
        study_name="test_categorical"
    )
    
    print(f"\n📊 优化结果:")
    print(f"   最优分数: {result['best_score']:.4f}")
    print(f"   最优参数: {result['best_params']}")
    
    # 验证 sampler 是有效值
    assert result['best_params']['sampler'] in ["Euler a", "DPM++ 2M"]
    print("   ✅ 分类参数正确处理")
    
    return True

def test_parameter_importance():
    """测试参数重要性分析"""
    print("\n" + "="*70)
    print("🧪 测试 4: 参数重要性分析")
    print("="*70)
    
    param_space = {
        "cfg_scale": {"type": "float", "low": 5.0, "high": 10.0},
        "steps": {"type": "int", "low": 20, "high": 32},
        "noise_level": {"type": "float", "low": 0.0, "high": 1.0}  # 无关参数
    }
    
    def importance_objective(trial, params):
        """只有 cfg_scale 和 steps 影响分数"""
        cfg = params.get('cfg_scale', 7.0)
        steps = params.get('steps', 28)
        # noise_level 故意不影响结果
        
        score = 1.0 - abs(cfg - 7.0) / 10.0
        score += (steps - 20) / 100.0
        return max(0.0, min(1.0, score))
    
    optimizer = OptunaParameterOptimizer(
        n_trials=15,
        n_startup_trials=3,
        pruning_enabled=False
    )
    
    result = optimizer.optimize(
        objective_fn=importance_objective,
        param_space=param_space,
        direction="maximize",
        study_name="test_importance"
    )
    
    # 获取参数重要性
    importances = optimizer.get_param_importances()
    
    print(f"\n📊 参数重要性:")
    if importances:  # 如果 sklearn 可用
        for param, importance in sorted(importances.items(), key=lambda x: x[1], reverse=True):
            print(f"   {param}: {importance:.4f}")
        
        # cfg_scale 应该是最重要的
        assert importances['cfg_scale'] > importances.get('noise_level', 0), "cfg_scale 应该比 noise_level 重要"
        print("   ✅ 重要性分析正确")
    else:
        print("   ⚠️ sklearn 未安装，跳过重要性检验")
        print("   ✅ 基础优化功能正常")
    
    return True

def main():
    """运行所有测试"""
    print("\n╔══════════════════════════════════════════════════════════════╗")
    print("║   Optuna 优化器单元测试（无需 Forge）                         ║")
    print("║   验证 TPE 算法核心逻辑                                        ║")
    print("╚══════════════════════════════════════════════════════════════╝")
    
    # 检查 Optuna 版本
    print(f"\n📦 Optuna 版本: {optuna.__version__}")
    
    tests = [
        ("基础优化器", test_basic_optimizer),
        ("约束优化器", test_constraint_optimizer),
        ("分类参数", test_categorical_params),
        ("参数重要性", test_parameter_importance)
    ]
    
    passed = 0
    failed = 0
    
    for name, test_fn in tests:
        try:
            if test_fn():
                passed += 1
                print(f"\n✅ {name} 测试通过")
        except Exception as e:
            failed += 1
            print(f"\n❌ {name} 测试失败: {e}")
            import traceback
            traceback.print_exc()
    
    print("\n" + "="*70)
    print(f"📊 测试汇总: {passed}/{len(tests)} 通过")
    print("="*70)
    
    if failed == 0:
        print("\n🎉 所有单元测试通过！Optuna 集成代码逻辑正确")
        print("   下一步：启动 Forge WebUI 后运行完整集成测试")
        return 0
    else:
        print(f"\n❌ 有 {failed} 个测试失败")
        return 1

if __name__ == "__main__":
    sys.exit(main())
