#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
改进版 Optuna 优化测试
- 降低 ControlNet 权重（0.5-0.9 而不是 1.0-1.5）
- 强化提示词约束：明确"保持人物一致"
- 提高人物一致性阈值：0.70 而不是 0.60
"""

import sys
import os

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# 项目路径（从tests文件夹向上）
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from pkg.system.engine import DiffuServoV4

def main():
    print("\n" + "="*70)
    print("🚀 Improved Optuna Optimization with Better Constraints")
    print("="*70)
    
    # 配置
    reference_image_path = r"F:\Cyber-Companion\140035569_p0_master1200.jpg"
    theme = "参考图保持人物主体不变，衣服从女仆装换成兔女郎装，保持面部一致与姿态一致"
    
    print(f"\n📌 Configuration:")
    print(f"  Theme: {theme}")
    print(f"  Reference: {reference_image_path}")
    
    print(f"\n🔧 Improvements:")
    print(f"  1. ControlNet weight reduced: 0.5-0.9 (was 1.0-1.5)")
    print(f"  2. Prompt constraint enhanced: 'Keep character face UNCHANGED'")
    print(f"  3. Character consistency threshold: 0.70 (was 0.60)")
    print(f"  4. Pose similarity threshold: 0.80 (was 0.85, more flexible)")
    
    # 初始化引擎
    engine = DiffuServoV4(
        theme=theme,
        reference_image_path=reference_image_path
    )
    
    # 运行优化
    print(f"\n⏱️  Starting optimization...")
    result = engine.run_with_optuna(
        n_trials=4,
        target_score=0.85,
        enable_pruning=True
    )
    
    # 输出结果
    print(f"\n{'='*70}")
    print(f"✅ Optimization Complete")
    print(f"{'='*70}")
    print(f"Best Score: {result.get('best_score', 0.0):.3f}")
    print(f"Best Params: {result.get('best_params', {})}")
    
    if 'trials_summary' in result:
        print(f"\n📊 Trials Summary:")
        for trial in result['trials_summary'][-5:]:  # 显示最后5个试验
            print(f"  Trial {trial.get('number', '?')}: "
                  f"score={trial.get('score', 0):.3f}, "
                  f"state={trial.get('state', '?')}")

if __name__ == "__main__":
    main()
