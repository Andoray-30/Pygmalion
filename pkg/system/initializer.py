#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Engine 初始化模块 - 负责 DiffuServoV4 的初始化逻辑
"""
import re
import datetime
from pkg.system.modules.reference import analyze_reference_style_with_multimodal


class EngineInitializer:
    """Engine 初始化工具类"""

    @staticmethod
    def initialize_reference_model(brain, theme, reference_image_path):
        """
        初始化参考图模型选择和相关属性 - 现在优先使用 Qwen3-VL
        
        Args:
            brain: 创意决策引擎实例（Qwen3VLCreativeDirector 或 CreativeDirector）
            theme: 用户主题
            reference_image_path: 参考图路径
            
        Returns:
            dict: 包含 initial_model_choice, model_locked, locked_model, reference_style_analysis
        """
        result = {
            "initial_model_choice": "PREVIEW",
            "model_locked": False,
            "locked_model": None,
            "reference_style_analysis": None,
        }

        if not reference_image_path:
            # 无参考图时使用 Qwen3-VL 的纯文本分析
            print(f"\n🔍 [Qwen3-VL] 分析主题并选择最佳模型...")
            try:
                strategy = brain.analyze_theme_with_vision(theme, reference_image_path=None)
                if strategy:
                    result["initial_model_choice"] = strategy.get("base_model", "PREVIEW")
                    print(f"✅ 模型选择: {result['initial_model_choice']}")
            except Exception as e:
                print(f"⚠️ Qwen3-VL 分析失败: {e}，使用默认PREVIEW")
            return result

        # 有参考图时优先使用 Qwen3-VL 深度多模态分析
        try:
            print(f"\n🔍 [Qwen3-VL 多模态] 深度分析参考图和主题...")
            strategy = brain.analyze_theme_with_vision(theme, reference_image_path=reference_image_path)
            
            if strategy:
                recommended_model = strategy.get("base_model", "PREVIEW")
                result["initial_model_choice"] = recommended_model
                result["model_locked"] = True  # 基于参考图的推荐通常更可靠
                result["locked_model"] = recommended_model
                
                reason = strategy.get("model_reason", "Qwen3-VL 多模态分析")
                print(f"🔒 [Qwen3-VL 锁定] 模型: {recommended_model}")
                print(f"   理由: {reason}")
                
                # 保存分析结果供后续使用
                result["reference_style_analysis"] = strategy
            else:
                print(f"⚠️ Qwen3-VL 分析返回空结果，回退多模态传统分析...")
                analysis = analyze_reference_style_with_multimodal(reference_image_path)
                result["reference_style_analysis"] = analysis
                recommended_model = analysis.get("recommended_model", "PREVIEW")
                if recommended_model in ["ANIME", "RENDER"]:
                    result["initial_model_choice"] = recommended_model
                    result["model_locked"] = True

        except Exception as e:
            print(f"⚠️ Qwen3-VL 多模态分析失败: {e}，回退传统方式...")
            try:
                analysis = analyze_reference_style_with_multimodal(reference_image_path)
                result["reference_style_analysis"] = analysis
                recommended_model = analysis.get("recommended_model", "PREVIEW")
                if recommended_model in ["ANIME", "RENDER"]:
                    result["initial_model_choice"] = recommended_model
                    result["model_locked"] = True
            except Exception as e2:
                print(f"⚠️ 所有分析均失败，使用默认 PREVIEW: {e2}")

        return result

    @staticmethod
    def generate_project_id(brain, theme):
        """
        生成项目 ID（英文名称 + 时间戳）
        
        Args:
            brain: CreativeDirector 实例
            theme: 用户主题
            
        Returns:
            str: 格式为 "safe_name_YYYYmmdd_HHMMSS"
        """
        raw_name = brain.generate_project_name(theme)
        raw_name = (raw_name or "untitled_project").strip()
        safe_name = re.sub(r"\s+", "_", raw_name)
        safe_name = re.sub(r"[^A-Za-z0-9_]+", "", safe_name)
        if not safe_name:
            safe_name = "untitled_project"
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        return f"{safe_name}_{timestamp}"

    @staticmethod
    def get_default_params(theme):
        """
        获取默认参数字典
        
        Args:
            theme: 用户主题
            
        Returns:
            dict: 默认参数配置
        """
        return {
            "prompt": f"cinematic shot of {theme}, misty sunbeams, lush foliage, volumetric light, 8k, masterpiece, sharp focus, highly detailed",
            "negative_prompt": "text, watermark, blurry, noise, distortion, ugly, low quality, jpeg artifacts, grain, nsfw",
            "steps": 20,
            "cfg_scale": 7.0,
            "width": 832,
            "height": 1216,
            "sampler_name": "Euler a",
            "scheduler": "Simple",
            "seed": -1,
            "enable_hr": False,
            "hr_scale": 1.5,
            "hr_upscaler": "R-ESRGAN 4x+",
            "hr_second_pass_steps": 10,
            "denoising_strength": 0.35,
            "hr_additional_modules": []
        }
