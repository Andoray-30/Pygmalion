#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
API 兼容性测试
"""
from pkg.system.modules.qwen3_director import Qwen3VLCreativeDirector
from pkg.system.modules.creator import CreativeDirector

print("=" * 80)
print("🧪 API 兼容性测试")
print("=" * 80)
print()

# 实例化两个类
q = Qwen3VLCreativeDirector()
d = CreativeDirector()

# 获取公共方法
q_methods = {m for m in dir(q) if not m.startswith('_')}
d_methods = {m for m in dir(d) if not m.startswith('_')}

# 比较
missing = d_methods - q_methods
extra = q_methods - d_methods

print("📋 CreativeDirector 公共方法:")
for m in sorted(d_methods):
    print(f"  - {m}")
print()

print("📋 Qwen3VLCreativeDirector 公共方法:")
for m in sorted(q_methods):
    marker = "🆕" if m in extra else "✅"
    print(f"  {marker} {m}")
print()

if missing:
    print(f"⚠️  Qwen3VLCreativeDirector 缺失的方法:")
    for m in sorted(missing):
        print(f"  - {m}")
else:
    print("✅ Qwen3VLCreativeDirector 实现了所有 CreativeDirector 方法")

print()
if extra:
    print(f"🆕 Qwen3VLCreativeDirector 新增的方法:")
    for m in sorted(extra):
        print(f"  + {m}")

print()
print("=" * 80)
print("📊 兼容性测试结果")
print("=" * 80)
if not missing:
    print("✅ 完全兼容 - 可以直接替换 CreativeDirector")
else:
    print(f"⚠️  需要实现 {len(missing)} 个缺失方法")
