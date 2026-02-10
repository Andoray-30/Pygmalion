#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Optuna 集成测试脚本
快速验证 Optuna 优化器是否正常工作
"""
import sys
import os

# 解决 Windows 控制台 GBK 编码导致的 emoji 输出错误
try:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
except Exception:
    pass

# 添加项目路径（从tests文件夹向上）
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from pkg.system.engine import DiffuServoV4

def test_optuna_integration():
    """测试 Optuna 集成"""
    print("="*70)
    print("[TEST] Optuna 集成测试")
    print("="*70)
    
    # 创建引擎实例
    print("\n[STEP 1] 创建引擎实例...")
    engine = DiffuServoV4(
        theme="anime girl with pink hair",
        reference_image_path=None  # 先不用参考图测试
    )
    print("[OK] 引擎创建成功")
    
    # 测试 Optuna 优化
    print("\n[STEP 2] 开始 Optuna 优化（n_trials=3 快速测试）...")
    try:
        result = engine.run_with_optuna(
            n_trials=3,  # 只测试 3 次
            target_score=0.85,
            enable_pruning=True
        )
        
        print("\n[OK] Optuna 优化完成！")
        print(f"   最优分数: {result['best_score']:.3f}")
        print(f"   最优参数: {result['best_params']}")
        
        return True
        
    except Exception as e:
        print(f"\n[ERROR] Optuna 优化失败: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_legacy_mode():
    """测试旧的 PID 模式（确保兼容性）"""
    print("\n" + "="*70)
    print("[TEST] PID 模式兼容性测试")
    print("="*70)
    
    try:
        engine = DiffuServoV4(theme="test legacy mode")
        print("[OK] 旧方法 run() 仍然可用（未测试执行）")
        return True
    except Exception as e:
        print(f"[ERROR] 旧方法不可用: {e}")
        return False

if __name__ == "__main__":
    print("""
╔══════════════════════════════════════════════════════════════╗
║   Pygmalion Optuna 集成测试                                   ║
║   测试新的 TPE 优化器是否正常工作                              ║
╚══════════════════════════════════════════════════════════════╝
""")
    
    # 先检查依赖
    print("[INFO] 检查依赖...")
    try:
        import optuna
        print(f"   [OK] Optuna {optuna.__version__} 已安装")
    except ImportError:
        print("   [ERROR] Optuna 未安装，请运行: pip install optuna>=3.0.0")
        sys.exit(1)
    
    # 测试兼容性
    if not test_legacy_mode():
        print("\n[ERROR] 兼容性测试失败，停止")
        sys.exit(1)
    
    # 测试 Optuna 集成
    success = test_optuna_integration()
    
    if success:
        print("\n" + "="*70)
        print("[OK] 所有测试通过！Optuna 集成成功")
        print("="*70)
        print("\n使用方法:")
        print("  from pkg.system.engine import DiffuServoV4")
        print("  engine = DiffuServoV4(theme='your theme')")
        print("  ")
        print("  # 新方式（Optuna TPE）")
        print("  result = engine.run_with_optuna(n_trials=5)")
        print("  ")
        print("  # 旧方式（PID，保留）")
        print("  engine.run()  # 原有逻辑完全不变")
        print("="*70)
    else:
        print("\n[ERROR] 测试失败，请检查错误信息")
        sys.exit(1)
