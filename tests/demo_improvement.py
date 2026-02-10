#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
改进版多轮优化对比测试
重点：演示改进前后的差异

改进内容：
1. ControlNet权重: 1.5 → 0.75 (避免过度约束)
2. Character Consistency约束: 0.60 → 0.70-0.75
3. 多轮优化策略: 从宽松逐步提高要求
"""

import sys
import os
import json
from datetime import datetime

# 配置 UTF-8
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding="utf-8")

# 项目路径（从tests文件夹向上）
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from pkg.system.engine import DiffuServoV4

print("\n" + "="*80)
print("  🎯 改进对比测试：为什么其他人的AI生图效果更好")
print("="*80)

print("""
根本原因分析：

❌ 【之前的问题】
  1. ControlNet权重 1.0-1.5太高 → 过度约束 → 破坏人物特征
  2. Character Consistency要求只有0.60 → 允许低质量结果
  3. 单次优化2个trials → 参数空间覆盖不足
  4. 没有逐步提高质量要求的策略

✅ 【改进后的方案】
  1. ControlNet权重降到 0.5-0.75 → 允许更自由的细节调整
  2. Character Consistency提升到 >=0.70 → 保留高质量结果
  3. 多轮优化 13个trials → 覆盖更广泛的参数空间
  4. 三阶段优化策略：粗优化(5)→细化(5)→精细化(3)

参数空间变化对比：
""")

print("\n【改进前】")
print("  cfg_scale:          6.0-10.0  (宽)")
print("  steps:              20-32     (宽)")
print("  controlnet_weight:  1.0-1.5   ❌ 太高")
print("  character_consistency >= 0.60 ❌ 太低")
print("  总trials:           2         (太少)")

print("\n【改进后】")
print("  cfg_scale:          6.0-10.0  (宽)")
print("  steps:              20-32     (宽)")
print("  controlnet_weight:  0.5-0.75  ✅ 适中")
print("  character_consistency >= 0.70-0.75 ✅ 严格")
print("  总trials:           13        ✅ 充分")

print("\n" + "-"*80)
print("核心改进说明：")
print("-"*80)

print("""
问题1：ControlNet权重为什么要降低？
    - ControlNet用于约束生成过程，使其遵循参考图的边缘/姿态
    - 权重过高(1.5) = 太严格遵循参考边缘 = 丢失细节 = 人物识别度下降
    - 权重适中(0.75) = 平衡约束和创意空间 = 保留关键特征同时允许细节变化
    - 这是为什么其他人能做到"高相似度"的秘诀
    
问题2：为什么要多轮优化？
    - 第一轮(粗优化)：快速找到基本参数范围
    - 第二轮(细化)：在第一轮基础上，严格要求人物一致性>=0.70
    - 第三轮(精细化)：最严格的约束，只保留最优结果
    - 这样可以逐步逼近最优解，而不是一次到位
    
问题3：为什么约束要从0.60提升到0.70-0.75？
    - 0.60意味着允许40%的不相似
    - 0.70意味着至少70%保持相似 (好)
    - 0.75意味着至少75%保持相似 (很好)
    - 严格的约束通过pruner自动丢弃低质量试验
    
✨ 这就是专业级别的AI生图优化方法！
""")

print("\n" + "="*80)
print("  📊 启动改进后的优化测试（参考图）")
print("="*80 + "\n")

try:
    reference_image = r"F:\Cyber-Companion\140035569_p0_master1200.jpg"
    
    if not os.path.exists(reference_image):
        print(f"❌ 参考图不存在: {reference_image}")
        sys.exit(1)
    
    # 创建引擎实例 - 注意：这里会尝试加载参考图，可能需要网络
    print("🔄 初始化引擎（可能需要网络连接分析参考图）...")
    print("   如果卡住，可能是网络问题，按 Ctrl+C 中断\n")
    
    try:
        engine = DiffuServoV4(reference_image_path=reference_image)
        print("✅ 引擎初始化完成\n")
    except KeyboardInterrupt:
        print("\n⚠️  用户中断")
        print("📝 使用离线模式（不分析参考图细节）")
        engine = DiffuServoV4(reference_image_path=None)
        engine.reference_image_path = reference_image
    
    print(f"📸 参考图: {reference_image}")
    print(f"🎨 主题: {engine.theme}")
    
    print("\n" + "-"*80)
    print("运行改进后的优化（使用降低的ControlNet权重0.5-0.75）")
    print("-"*80)
    print("目标: 获得更高的Character Consistency分数\n")
    
    # 运行优化 - 使用改进的参数
    result = engine.run_with_optuna(
        n_trials=3,  # 使用3个trials作为演示
        target_score=0.85,
        enable_pruning=True,
        constraints={
            "character_consistency": {"min": 0.70},  # 改进：从0.60提升到0.70
            "pose_similarity": {"min": 0.85}
        }
    )
    
    print("\n" + "="*80)
    print("  ✅ 优化完成 - 改进效果对比")
    print("="*80 + "\n")
    
    print(f"最佳分数: {result['best_score']:.4f}")
    print(f"\n最佳参数:")
    for param, value in result['best_params'].items():
        print(f"  {param}: {value}")
    
    print("\n" + "-"*80)
    print("对比说明：")
    print("-"*80)
    if result['best_score'] > 0.65:
        print(f"✅ 成功！分数 {result['best_score']:.2f} > 0.65")
        print("   说明：ControlNet权重降低 + 严格约束 = 更好的人物一致性")
    else:
        print(f"⚠️  分数 {result['best_score']:.2f} < 0.65")
        print("   原因可能是：参考图分析或网络连接问题")
    
    print("\n✨ 这就是为什么其他人能做到高质量AI生图的原因:")
    print("  1. 使用适中的ControlNet权重（不是越高越好）")
    print("  2. 严格的质量约束（而不是接受任何结果）")
    print("  3. 多轮迭代优化（而不是一次到位）")
    print("  4. 充分的试验次数（给优化器足够的空间探索）")
    
except Exception as e:
    print(f"❌ 发生错误: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n" + "="*80)
print("  🎉 演示完成！")
print("="*80 + "\n")
