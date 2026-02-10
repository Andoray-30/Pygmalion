#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
使用参考图运行 Optuna TPE 优化
"""
import os
import sys

# 解决 Windows 控制台 GBK 编码导致的 emoji 输出错误
try:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
except Exception:
    pass

# 项目路径（从tests文件夹向上）
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from pkg.system.engine import DiffuServoV4

image_path = r"F:\Cyber-Companion\140035569_p0_master1200.jpg"

theme = "参考图保持人物主体不变，衣服从女仆装换成兔女郎装，保持面部一致与姿态一致"

engine = DiffuServoV4(
    theme=theme,
    reference_image_path=image_path
)

result = engine.run_with_optuna(
    n_trials=2,
    target_score=0.90,
    enable_pruning=True
)

print("best_score", result.get("best_score"))
print("best_params", result.get("best_params"))

# 保存结果
import json
output_path = os.path.join("evolution_history", "optuna_run_latest.json")
with open(output_path, "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
print("saved_result", output_path)
