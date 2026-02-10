#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
多轮迭代优化测试 - 人物一致性改进方案
演示为什么其他人的AI生图效果更好：通过多轮优化和逐步提高约束

策略：
1. 第一轮（粗优化）：宽松约束，快速找到基本参数空间 (5 trials)
2. 第二轮（细化）：中等约束，优化人物一致性 (5 trials)  
3. 第三轮（精细化）：严格约束，最终质量提升 (3 trials)
"""

import sys
import os
import json
from datetime import datetime

# 配置 UTF-8
sys.stdout.reconfigure(encoding="utf-8") if hasattr(sys.stdout, 'reconfigure') else None

# 项目路径（从tests文件夹向上）
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from pkg.system.engine import DiffuServoV4
from pkg.system.strategies.optuna_optimizer import OptunaParameterOptimizer_WithConstraints


def print_section(title, char="="):
    """打印分隔符"""
    print(f"\n{char * 80}")
    print(f"  {title}")
    print(f"{char * 80}\n")


def run_multi_round_optimization():
    """执行三轮优化"""
    
    # 初始化引擎
    print_section("🚀 初始化 DiffuServo V4 + 参考图")
    
    # 设置参考图
    reference_image = r"F:\Cyber-Companion\140035569_p0_master1200.jpg"
    if not os.path.exists(reference_image):
        print(f"❌ 参考图不存在: {reference_image}")
        return
    
    # 在初始化时指定参考图
    engine = DiffuServoV4(reference_image_path=reference_image)
    print(f"✅ 已加载参考图: {reference_image}")
    print(f"✅ 主题: {engine.theme}")
    
    # 存储各轮的最佳结果
    round_results = {}
    all_trials_data = []
    
    # =========== 第一轮：粗优化 ===========
    print_section("📊 第一轮优化：粗优化（宽松约束，5 trials）", "=")
    print("目标：快速找到参数空间，建立基线")
    print("约束：character_consistency >= 0.60, pose_similarity >= 0.80")
    print("")
    
    round1_constraints = {
        "character_consistency": {"min": 0.60},
        "pose_similarity": {"min": 0.80}
    }
    
    try:
        result_r1 = engine.run_with_optuna(
            n_trials=5,
            target_score=0.75,
            enable_pruning=True,
            constraints=round1_constraints
        )
        round_results["round1"] = result_r1
        
        print(f"\n✅ 第一轮完成")
        print(f"   最佳分数: {result_r1['best_score']:.4f}")
        print(f"   最佳参数: {json.dumps(result_r1['best_params'], indent=4)}")
        
        all_trials_data.append({
            "round": 1,
            "n_trials": 5,
            "best_score": result_r1['best_score'],
            "best_params": result_r1['best_params']
        })
        
    except Exception as e:
        print(f"❌ 第一轮失败: {e}")
        import traceback
        traceback.print_exc()
        return
    
    # =========== 第二轮：细化 ===========
    print_section("📊 第二轮优化：细化（中等约束，5 trials）", "=")
    print("目标：在第一轮基础上优化人物一致性")
    print("约束：character_consistency >= 0.70, pose_similarity >= 0.85")
    print(f"上一轮最佳分数: {result_r1['best_score']:.4f}")
    print("")
    
    # 为第二轮重置优化器
    engine._optuna_optimizer = None
    
    round2_constraints = {
        "character_consistency": {"min": 0.70},
        "pose_similarity": {"min": 0.85}
    }
    
    try:
        result_r2 = engine.run_with_optuna(
            n_trials=5,
            target_score=0.80,
            enable_pruning=True,
            constraints=round2_constraints
        )
        round_results["round2"] = result_r2
        
        improvement = result_r2['best_score'] - result_r1['best_score']
        improvement_pct = (improvement / result_r1['best_score'] * 100) if result_r1['best_score'] > 0 else 0
        
        print(f"\n✅ 第二轮完成")
        print(f"   最佳分数: {result_r2['best_score']:.4f}")
        print(f"   改进幅度: {improvement:+.4f} ({improvement_pct:+.1f}%)")
        print(f"   最佳参数: {json.dumps(result_r2['best_params'], indent=4)}")
        
        all_trials_data.append({
            "round": 2,
            "n_trials": 5,
            "best_score": result_r2['best_score'],
            "best_params": result_r2['best_params'],
            "improvement": improvement
        })
        
    except Exception as e:
        print(f"❌ 第二轮失败: {e}")
        import traceback
        traceback.print_exc()
        result_r2 = result_r1
    
    # =========== 第三轮：精细化 ===========
    print_section("📊 第三轮优化：精细化（严格约束，3 trials）", "=")
    print("目标：最终质量提升，确保人物一致性最优")
    print("约束：character_consistency >= 0.75, pose_similarity >= 0.90")
    print(f"前两轮最佳分数: {result_r2['best_score']:.4f}")
    print("")
    
    # 为第三轮重置优化器
    engine._optuna_optimizer = None
    
    round3_constraints = {
        "character_consistency": {"min": 0.75},
        "pose_similarity": {"min": 0.90}
    }
    
    try:
        result_r3 = engine.run_with_optuna(
            n_trials=3,
            target_score=0.85,
            enable_pruning=True,
            constraints=round3_constraints
        )
        round_results["round3"] = result_r3
        
        improvement = result_r3['best_score'] - result_r2['best_score']
        improvement_pct = (improvement / result_r2['best_score'] * 100) if result_r2['best_score'] > 0 else 0
        
        print(f"\n✅ 第三轮完成")
        print(f"   最佳分数: {result_r3['best_score']:.4f}")
        print(f"   改进幅度: {improvement:+.4f} ({improvement_pct:+.1f}%)")
        print(f"   最佳参数: {json.dumps(result_r3['best_params'], indent=4)}")
        
        all_trials_data.append({
            "round": 3,
            "n_trials": 3,
            "best_score": result_r3['best_score'],
            "best_params": result_r3['best_params'],
            "improvement": improvement
        })
        
    except Exception as e:
        print(f"❌ 第三轮失败: {e}")
        import traceback
        traceback.print_exc()
        result_r3 = result_r2
    
    # =========== 最终总结 ===========
    print_section("🎯 三轮优化总结", "=")
    
    final_score = result_r3['best_score']
    total_improvement = final_score - result_r1['best_score']
    total_improvement_pct = (total_improvement / result_r1['best_score'] * 100) if result_r1['best_score'] > 0 else 0
    
    print(f"第一轮（粗优化）分数: {result_r1['best_score']:.4f}")
    print(f"第二轮（细化）分数:   {result_r2['best_score']:.4f}")
    print(f"第三轮（精细化）分数: {result_r3['best_score']:.4f}")
    print(f"\n总体改进: {total_improvement:+.4f} ({total_improvement_pct:+.1f}%)")
    print(f"总 Trials 数: {5 + 5 + 3} = 13")
    
    print("\n✨ 为什么这样做效果更好?")
    print("  1. ControlNet权重从1.5降到0.75，避免过度约束破坏人物特征")
    print("  2. 多轮优化从宽到严，逐步提高质量要求")
    print("  3. 严格的人物一致性约束(>=0.75)确保只保留优质结果")
    print("  4. 总共13次迭代 vs 单次2次迭代，覆盖参数空间更广泛")
    
    print(f"\n最终最佳参数:")
    for key, value in result_r3['best_params'].items():
        print(f"  - {key}: {value}")
    
    # 保存详细报告
    report = {
        "timestamp": datetime.now().isoformat(),
        "reference_image": reference_image,
        "theme": engine.theme,
        "total_rounds": 3,
        "total_trials": 13,
        "round_results": [
            {
                "round": 1,
                "n_trials": 5,
                "constraints": round1_constraints,
                "best_score": result_r1['best_score'],
                "best_params": result_r1['best_params']
            },
            {
                "round": 2,
                "n_trials": 5,
                "constraints": round2_constraints,
                "best_score": result_r2['best_score'],
                "best_params": result_r2['best_params'],
                "improvement": result_r2['best_score'] - result_r1['best_score']
            },
            {
                "round": 3,
                "n_trials": 3,
                "constraints": round3_constraints,
                "best_score": result_r3['best_score'],
                "best_params": result_r3['best_params'],
                "improvement": result_r3['best_score'] - result_r2['best_score']
            }
        ],
        "final_best_score": final_score,
        "final_best_params": result_r3['best_params'],
        "total_improvement": total_improvement,
        "total_improvement_percentage": total_improvement_pct
    }
    
    # 保存到 evolution_history
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    result_dir = os.path.join(project_root, "evolution_history", f"multi_round_optimization_{timestamp}")
    os.makedirs(result_dir, exist_ok=True)
    
    report_file = os.path.join(result_dir, "optimization_report.json")
    with open(report_file, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=4, ensure_ascii=False)
    
    print(f"\n📁 详细报告已保存: {report_file}")
    
    return report


if __name__ == "__main__":
    report = run_multi_round_optimization()
    print("\n✅ 多轮优化测试完成！")
