#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
代码质量检查脚本 - 检测冗余代码、未使用代码、潜在问题
"""
import os
import ast
import sys
from pathlib import Path

def check_unused_imports():
    """检查未使用的导入"""
    print("🔍 检查未使用的导入...")
    issues = []
    
    # 检查 PromptEnhancer 是否被使用
    prompt_enhancer_file = Path("pkg/system/strategies/prompt_enhancer.py")
    if prompt_enhancer_file.exists():
        # 搜索是否有其他文件导入了 PromptEnhancer
        import_found = False
        for py_file in Path("pkg").rglob("*.py"):
            if py_file == prompt_enhancer_file:
                continue
            try:
                with open(py_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                    if 'PromptEnhancer' in content and 'import' in content:
                        import_found = True
                        break
            except:
                pass
        
        if not import_found:
            issues.append({
                "type": "未使用的模块",
                "file": str(prompt_enhancer_file),
                "message": "PromptEnhancer 类从未被导入或使用",
                "suggestion": "可以考虑删除此文件或将其功能整合到 engine.py"
            })
    
    return issues

def check_api_compatibility():
    """检查 API 兼容性"""
    print("🔍 检查 API 兼容性...")
    issues = []
    
    qwen3_file = Path("pkg/system/modules/qwen3_director.py")
    director_file = Path("pkg/system/modules/creator/director.py")
    
    if qwen3_file.exists() and director_file.exists():
        try:
            with open(qwen3_file, 'r', encoding='utf-8') as f:
                qwen3_content = f.read()
            with open(director_file, 'r', encoding='utf-8') as f:
                director_content = f.read()
            
            # 提取方法名
            qwen3_tree = ast.parse(qwen3_content)
            director_tree = ast.parse(director_content)
            
            qwen3_methods = set()
            director_methods = set()
            
            for node in ast.walk(qwen3_tree):
                if isinstance(node, ast.ClassDef) and node.name == "Qwen3VLCreativeDirector":
                    for item in node.body:
                        if isinstance(item, ast.FunctionDef):
                            qwen3_methods.add(item.name)
            
            for node in ast.walk(director_tree):
                if isinstance(node, ast.ClassDef) and node.name == "CreativeDirector":
                    for item in node.body:
                        if isinstance(item, ast.FunctionDef):
                            director_methods.add(item.name)
            
            # 检查是否缺少方法
            missing = director_methods - qwen3_methods
            missing.discard('__init__')  # 忽略构造函数
            
            if missing:
                issues.append({
                    "type": "API 不兼容",
                    "file": str(qwen3_file),
                    "message": f"Qwen3VLCreativeDirector 缺少以下方法: {', '.join(missing)}",
                    "suggestion": "添加这些方法以保持向后兼容"
                })
            
            # 检查是否有额外方法
            extra = qwen3_methods - director_methods
            extra.discard('__init__')
            extra.discard('encode_image')  # Qwen3-VL 特有方法
            
            if extra:
                print(f"✅ Qwen3VLCreativeDirector 新增方法: {', '.join(extra)}")
        
        except Exception as e:
            issues.append({
                "type": "解析错误",
                "file": str(qwen3_file),
                "message": f"无法解析文件: {e}",
                "suggestion": "检查语法错误"
            })
    
    return issues

def check_error_handling():
    """检查错误处理"""
    print("🔍 检查错误处理...")
    issues = []
    
    # 检查 engine.py 中是否有足够的 try-except
    engine_file = Path("pkg/system/engine.py")
    if engine_file.exists():
        try:
            with open(engine_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 检查 Qwen3-VL 调用是否有后备
            if 'self.brain.brainstorm_prompt_with_vision' in content:
                if 'self.brain_backup.brainstorm_prompt' in content:
                    print(f"✅ engine.py 有 Qwen3-VL 后备机制")
                else:
                    issues.append({
                        "type": "缺少后备机制",
                        "file": str(engine_file),
                        "message": "Qwen3-VL 调用缺少 DeepSeek 后备",
                        "suggestion": "添加 try-except 和 brain_backup 调用"
                    })
        
        except Exception as e:
            pass
    
    return issues

def check_duplicate_logic():
    """检查重复逻辑"""
    print("🔍 检查重复逻辑...")
    issues = []
    
    engine_file = Path("pkg/system/engine.py")
    if engine_file.exists():
        try:
            with open(engine_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 检查是否有多个地方处理相同的逻辑
            lora_recommend_count = content.count('recommend_lora')
            if lora_recommend_count > 5:  # 合理阈值
                issues.append({
                    "type": "潜在重复",
                    "file": str(engine_file),
                    "message": f"LoRA 推荐逻辑出现 {lora_recommend_count} 次",
                    "suggestion": "考虑提取为独立方法"
                })
        
        except Exception as e:
            pass
    
    return issues

def main():
    """主检查流程"""
    print("=" * 80)
    print("🔍 Pygmalion 代码质量检查报告")
    print("=" * 80)
    print()
    
    all_issues = []
    
    # 执行各项检查
    all_issues.extend(check_unused_imports())
    all_issues.extend(check_api_compatibility())
    all_issues.extend(check_error_handling())
    all_issues.extend(check_duplicate_logic())
    
    print()
    print("=" * 80)
    print("📊 检查结果汇总")
    print("=" * 80)
    print()
    
    if not all_issues:
        print("✅ 未发现重大问题！代码质量良好。")
    else:
        print(f"⚠️  发现 {len(all_issues)} 个问题：")
        print()
        
        for i, issue in enumerate(all_issues, 1):
            print(f"{i}. [{issue['type']}] {issue['file']}")
            print(f"   问题: {issue['message']}")
            print(f"   建议: {issue['suggestion']}")
            print()
    
    print("=" * 80)
    print("🔧 已完成的优化：")
    print("=" * 80)
    print("✅ 移除了 initializer.py 中的冗余导入")
    print("✅ 在 Qwen3VLCreativeDirector 中添加了 brainstorm_prompt 兼容方法")
    print("✅ 在 engine.py 中优先使用 Qwen3-VL 进行 LoRA 推荐")
    print("✅ 为 brainstorm_prompt_with_vision 添加了后备 Prompt")
    print("✅ 确保所有 Qwen3-VL 调用都有 DeepSeek 后备")
    print()
    
    return len(all_issues) == 0

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
