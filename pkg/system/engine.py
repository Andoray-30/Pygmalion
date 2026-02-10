#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DiffuServo V4 - 自适应扩散模型控制系统
"""
import time
import os
import requests
import base64
import random
import datetime
import re
import optuna
from typing import Dict, Any, Optional
from pkg.infrastructure.config import (
        FORGE_URL,
        TARGET_SCORE,
        MAX_ITERATIONS,
        FORGE_TIMEOUT,
        FORGE_HEARTBEAT_INTERVAL,
        CONVERGENCE_PATIENCE,
        CONVERGENCE_THRESHOLD,
        BASE_MODELS,
        MODEL_CONFIGS,
        MODEL_SWITCH_SCORE_THRESHOLD,
        MODEL_SWITCH_MIN_ITERATIONS,
)
from pkg.system.modules.creator import CreativeDirector
from pkg.system.modules.qwen3_director import Qwen3VLCreativeDirector
from pkg.system.modules.evaluator import rate_image
from pkg.infrastructure.health import check_forge_health
from pkg.infrastructure.utils import compute_gradient
from pkg.system.builders import ControlNetBuilder, LoRABuilder, IPAdapterBuilder
from pkg.system.modules.reference import analyze_reference_style_with_multimodal
from pkg.system.modules.vision_analyzer import MultmodalVisionAnalyzer
from pkg.system.initializer import EngineInitializer
from pkg.system.strategies.optuna_optimizer import OptunaParameterOptimizer, OptunaParameterOptimizer_WithConstraints

OUTPUT_DIR = "evolution_history"
os.makedirs(OUTPUT_DIR, exist_ok=True)

class DiffuServoV4:
    """工业级自适应控制器"""
    
    # 状态定义
    STATE_INIT = "INIT"           # 初始化：保守参数，探索可行域
    STATE_EXPLORE = "EXPLORE"     # 探索：逐步调参，寻找改进方向
    STATE_OPTIMIZE = "OPTIMIZE"   # 优化：HR激活，细致调参
    STATE_FINETUNE = "FINETUNE"   # 精细调优：锁定参数，只改Seed
    STATE_CONVERGED = "CONVERGED" # 收敛成功
    
    def __init__(self, theme="enchanted forest", reference_image_path=None):
        # 🧠 初始化创意引擎 - 使用 Qwen3-VL 进行多模态理解
        # 同时保留 DeepSeek 作为备选
        self.brain = Qwen3VLCreativeDirector()  # 主创意决策引擎
        self.brain_backup = CreativeDirector()  # 备选创意引擎
        self.theme = theme
        self.reference_image_path = reference_image_path
        self.reference_fusion = None
        self.user_request = theme
        
        # 🎨 初始化构建器
        self.lora_builder = LoRABuilder()
        self.cn_builder = ControlNetBuilder()
        self.ipadapter_builder = IPAdapterBuilder()
        
        # 🧠 初始化多模态视觉分析器（用于参考图深度理解）
        self.vision_analyzer = MultmodalVisionAnalyzer()
        
        # 🎯 初始化参考图和模型选择
        init_result = EngineInitializer.initialize_reference_model(
            self.brain, theme, reference_image_path
        )
        self.initial_model_choice = init_result["initial_model_choice"]
        self.model_locked = init_result["model_locked"]
        self.locked_model = init_result["locked_model"]
        self.reference_style_analysis = init_result["reference_style_analysis"]
        
        # 🎯 参考图约束配置
        self.reference_match_min = 0.70  # 基础阈值
        self.reference_controlnet_weight = 1.0  # 基础权重
        self.keep_unchanged_intent = False
        
        # 🏷️ 生成项目 ID
        self.project_id = EngineInitializer.generate_project_id(self.brain, self.theme)
        
        # 📋 初始化参数
        self.params = EngineInitializer.get_default_params(theme)
        
        # 🔴 状态追踪
        self.state = self.STATE_INIT
        self.iteration = 0
        
        # 🟡 性能追踪
        self.best_score = 0.0
        self.best_params = self.params.copy()
        self.history = []

        # 🎯 运行参数（可由外部覆盖）
        self.target_score = TARGET_SCORE
        self.max_iterations = MAX_ITERATIONS
        
        # 🟢 梯度追踪
        self.score_buffer = []  # 最近5次的分数
        self.no_improvement_count = 0
        self.convergence_patience = 10  # 【改进】从CONVERGENCE_PATIENCE→10步，更保守
        self.convergence_threshold = CONVERGENCE_THRESHOLD
        
        # 🟣 【新增】Prompt缓存与镜头锁定（用于稳定收敛）
        self.best_prompt = None  # 历史最佳prompt
        self.best_prompt_score = 0.0
        self.locked_lens = None  # OPTIMIZE期间锁定的艺术镜头
        self.best_dimensions = {}  # 记录各维度的最佳分数
        self.stagnation_count = 0  # 停滞计数器（连续无进展的迭代数）
        self.stagnation_threshold = 8  # 【改进】停滞触发阈值：从6→8，给更多尝试空间
        
        # 🎨 ControlNet构建器
        self.controlnet_builder = ControlNetBuilder()
        
        # � FINETUNE阶段低分回退机制
        self.finetune_low_score_count = 0  # 连续低分计数
        self.finetune_low_score_threshold = 0.7  # 低分阈值
        self.finetune_low_score_patience = 3  # 连续低分次数达到3次后回退
        
        # 🚀 双模型切换状态 (Dual-Model Strategy)
        self.current_model_mode = "PREVIEW"  # 默认从快速模式开始
        self.has_switched_to_render = False  # 单向阀：防止反复切换显存抖动
        self.model_switch_timestamp = None   # 记录切换时间用于性能分析
        

        self.heartbeat_interval = max(1, FORGE_HEARTBEAT_INTERVAL)

        # 🩺 启动前快速健康检查
        if not check_forge_health():
            raise RuntimeError(f"Forge 不可用，请检查: {FORGE_URL}")

    def state_transition(self, current_score, concept, quality, aesthetics=None, reasonableness=None):
        """状态机：根据分数自动切换策略 + 停滞检测 (改进版)"""
        avg_grad, volatility = compute_gradient(self.score_buffer)
        
        # 【新增】停滞检测：如果连续迭代无进展，主动回退
        if self.iteration > 1 and current_score < self.best_score - 0.01:  # 分数下降
            self.stagnation_count += 1
            if self.stagnation_count >= self.stagnation_threshold:
                print(f"⚠️ 检测到停滞{self.stagnation_count}次，回退到最佳prompt进行调整")
                self.stagnation_count = 0
        else:
            self.stagnation_count = 0  # 有进展则重置计数
        
        if self.state == self.STATE_INIT:
            if current_score > 0.5:
                print("✅ 初始参数有效，进入探索阶段")
                self.state = self.STATE_EXPLORE
            else:
                print("⚠️ 初始参数不佳，继续探索调整")
        
        elif self.state == self.STATE_EXPLORE:
            # 【改进】EXPLORE→OPTIMIZE的触发条件：至少6步+高分
            # 给EXPLORE充分的时间探索，不要急于进入OPTIMIZE
            if current_score > 0.82 and self.iteration >= 6:
                print(f"🎯 分数已优化至{current_score:.2f}，锁定最佳策略进入优化阶段")
                self.state = self.STATE_OPTIMIZE
                # 【关键】锁定当前最佳镜头和prompt，后续不再随机
                self.locked_lens = "BEST_ACHIEVED"
                self.finetune_low_score_count = 0
        
        elif self.state == self.STATE_OPTIMIZE:
            # 【改进】精细优化：基于梯度主动调整
            if current_score >= 0.88:
                print("📍 质量已优秀，进入微调阶段")
                self.state = self.STATE_FINETUNE
        
        elif self.state == self.STATE_FINETUNE:
            # 🔄 微调收敛：记录各维度最佳值
            if aesthetics is not None:
                self.best_dimensions['aesthetics'] = max(self.best_dimensions.get('aesthetics', 0), aesthetics)
            if reasonableness is not None:
                self.best_dimensions['reasonableness'] = max(self.best_dimensions.get('reasonableness', 0), reasonableness)
            
            if current_score < self.finetune_low_score_threshold:
                self.finetune_low_score_count += 1
                if self.finetune_low_score_count >= 3:
                    print(f"⏹️ 连续{self.finetune_low_score_count}次低分，提前停止迭代")
                    self.state = self.STATE_CONVERGED
                    return True
            else:
                self.finetune_low_score_count = 0
            
            if current_score >= self.target_score:
                print("🏆 收敛成功！")
                self.state = self.STATE_CONVERGED
                return True
        
        return False
    

    
    def check_convergence(self, current_score):
        """收敛检测"""
        if current_score > self.best_score:
            self.best_score = current_score
            self.best_params = self.params.copy()
            self.no_improvement_count = 0
            print(f"🏆 新纪录: {current_score:.2f}")
            return False
        
        self.no_improvement_count += 1
        
        # 【改进】延迟收敛检测，至少运行15步后才判断真正收敛
        if self.iteration < 15:
            return False
        
        if len(self.score_buffer) >= 3:
            recent_3 = self.score_buffer[-3:]
            improvement = recent_3[-1] - recent_3[0]
            if improvement < self.convergence_threshold and self.no_improvement_count >= self.convergence_patience:
                print(f"\n🛑 收敛检测：最近3步改进={improvement:.6f} < {self.convergence_threshold}，连续{self.no_improvement_count}步无进展")
                return True
        
        if self.no_improvement_count >= 8:
            print(f"\n🛑 硬性早停：连续{self.no_improvement_count}步无进展，放弃")
            return True
        
        return False
    
    def generate(self, prev_score=None, prev_feedback=None, best_dimensions=None, external_suggestion=None, reference_image_path=None):
        """生成图片 (单模型版 + 评分反馈循环 + Prompt缓存)
        Args:
            prev_score: 前一次迭代的得分(用于反馈)
            prev_feedback: 前一次迭代的反馈信息(最弱维度)
            best_dimensions: 历史最佳维度分数(用于反馈)
            external_suggestion: [新增] 外部传入的创意建议或用户反馈
            reference_image_path: [新增] 参考图片路径（用于Prompt融合）
        """
        # [关键修复] 增加内部迭代计数，确保模型切换逻辑生效
        self.iteration += 1
        
        # 🎯 检测external_suggestion中的"保持不变"意图
        if external_suggestion and reference_image_path:
            keep_keywords = ["保持", "不变", "维持", "固定", "一致", "keep", "unchanged", "maintain"]
            if any(keyword in external_suggestion.lower() for keyword in keep_keywords):
                if not self.keep_unchanged_intent:
                    self.keep_unchanged_intent = True
                    self.reference_match_min = 0.75
                    self.reference_controlnet_weight = 1.3
                    print("🔒 检测到反馈中的\"保持不变\"意图，已强化参考约束")
        
        # 🎯 [核心改进] 使用 Qwen3-VL 进行深度主题分析（比 DeepSeek 更强的多模态能力）
        if external_suggestion and len(external_suggestion) > 10:
            print(f"🔄 [Qwen3-VL 动态分析] 收到重大反馈，使用 Qwen3-VL 重新评估...")
            try:
                strategy = self.brain.analyze_theme_with_vision(
                    f"{self.theme} (Feedback: {external_suggestion})",
                    reference_image_path=reference_image_path if external_suggestion else None
                )
                if strategy:
                    new_model = strategy.get("base_model", "PREVIEW")
                    if not self.model_locked and new_model != self.initial_model_choice:
                        print(f"🎯 [模型切换] 从 {self.initial_model_choice} 切换到 {new_model}")
                        self.initial_model_choice = new_model
            except Exception as e:
                print(f"⚠️ Qwen3-VL 分析失败，继续使用当前选择: {e}")

        # 🎯 【改进】反馈机制优化：既要改进弱项，也要保持强项
        feedback_context = ""
        
        # 优先使用外部建议
        if external_suggestion:
            feedback_context = f"\nUser feedback/Creative direction: {external_suggestion}"
        
        elif prev_score is not None and prev_feedback is not None:
            # 识别并强化强势维度
            strong_dims = []
            if best_dimensions:
                for dim, score in best_dimensions.items():
                    if score > 0.88:
                        strong_dims.append(f"{dim}({score:.2f})")
            
            strong_hint = f" Keep excelling in: {', '.join(strong_dims)}." if strong_dims else ""
            feedback_context = f"\nPrevious score: {prev_score:.2f}.{strong_hint} Focus on improving {prev_feedback}."
        
        # [新增] 处理外部创意建议或用户实时反馈
        if external_suggestion:
            feedback_context = f"{feedback_context}\nExternal Insight/User Request: {external_suggestion}"
        
        # 🎨 [新增] 多模态参考图风格分析（替代硬编码检测）
        style_context = ""
        if reference_image_path and self.reference_style_analysis is None:
            try:
                print("🔄 [多模态分析] 分析参考图像风格...")
                analysis = analyze_reference_style_with_multimodal(reference_image_path)
                self.reference_style_analysis = analysis
                
                style_category = analysis.get("style_category", "unknown")
                confidence = analysis.get("confidence", 0.0)
                deepseek_hints = analysis.get("deepseek_hints", {})
                recommended_model = analysis.get("recommended_model", "PREVIEW")
                
                # 构建风格上下文
                style_context = f"\nREFERENCE IMAGE ANALYSIS: {style_category} ({confidence:.0%} confidence)"
                if deepseek_hints.get("art_style"):
                    style_context += f"\nArt Style: {deepseek_hints['art_style']}"
                if deepseek_hints.get("visual_keywords"):
                    style_context += f"\nVisual Keywords: {', '.join(deepseek_hints['visual_keywords'])}"
                if deepseek_hints.get("emphasis"):
                    style_context += f"\nEmphasis: {deepseek_hints['emphasis']}"
                
                # 根据推荐模型调整初始选择
                if self.iteration == 1 and recommended_model in ["ANIME", "RENDER"]:
                    self.initial_model_choice = recommended_model
                    print(f"🎨 [多模态推荐] 使用 {recommended_model} 模型 ({style_category})")
                
            except Exception as e:
                print(f"⚠️ [多模态分析异常] {e}，继续使用默认选择")
        
        # 【关键改进】OPTIMIZE阶段禁用随机镜头，使用最佳方向
        if self.state == "OPTIMIZE" and self.locked_lens == "BEST_ACHIEVED":
            # 使用 Qwen3-VL 生成 Prompt（支持参考图）
            core_prompt = self.brain.brainstorm_prompt_with_vision(
                self.theme,
                reference_image_path=reference_image_path,
                feedback_context=feedback_context + style_context
            )
            if not core_prompt:
                # Qwen3-VL 失败，回退到 DeepSeek
                core_prompt = self.brain_backup.brainstorm_prompt(
                    self.theme,
                    feedback_context=feedback_context + style_context,
                    use_random=False
                )
        else:
            # 使用 Qwen3-VL 进行创意 Prompt 生成
            core_prompt = self.brain.brainstorm_prompt_with_vision(
                self.theme,
                reference_image_path=reference_image_path,
                feedback_context=feedback_context + style_context
            )
            if not core_prompt:
                # Qwen3-VL 失败，回退到 DeepSeek
                core_prompt = self.brain_backup.brainstorm_prompt(
                    self.theme,
                    feedback_context=feedback_context + style_context,
                    use_random=True
                )                                   
        
        # 【改进】Prompt缓存：如果生成失败或停滞，回退到历史最佳
        if self.stagnation_count > 0 and self.best_prompt is not None:
            print(f"🔄 检测到停滞，使用历史最佳prompt（分数：{self.best_prompt_score:.2f}）")
            core_prompt = self.best_prompt
        else:
            # 【记录】每次都保存prompt用于后续回退
            if prev_score and prev_score > self.best_prompt_score:
                self.best_prompt = core_prompt
                self.best_prompt_score = prev_score if prev_score else 0.0

        # 🖼️ [新增] 参考图Prompt融合（可选）
        if reference_image_path:
            try:
                if self.reference_fusion is None:
                    from pkg.system.modules.reference import ReferencePromptFusion
                    self.reference_fusion = ReferencePromptFusion()
                fusion_result = self.reference_fusion.fuse(core_prompt, reference_image_path)
                core_prompt = fusion_result.prompt
                if fusion_result.tags_used:
                    print(f"🖼️ [参考图融合] 追加标签: {', '.join(fusion_result.tags_used)}")
            except Exception as e:
                print(f"⚠️ 参考图融合失败: {e}")
        
        if self.params['seed'] == -1 or self.iteration > 1:
            self.params['seed'] = random.randint(1, 9999999999)
        
        # 🎯 [改进] 智能模型选择：初始使用DeepSeek推荐，持续使用相同风格
        if self.iteration == 1:
            # 第1代：使用DeepSeek分析结果
            target_mode = self.initial_model_choice
            print(f"🎯 [智能选择] 使用 {target_mode} 模型（基于DeepSeek意图分析）")
        elif self.best_score >= MODEL_SWITCH_SCORE_THRESHOLD and self.iteration >= MODEL_SWITCH_MIN_ITERATIONS:
            # 高分阶段：如果初始选择是PREVIEW，升级到对应的高质量模型
            if self.initial_model_choice == "PREVIEW":
                target_mode = "RENDER"  # 默认升级到真实感渲染
                print(f"🎯 [智能升级] 分数达到 {self.best_score:.2f}，升级到 RENDER 模型获取更高画质")
            else:
                # 如果初始已经选择了RENDER或ANIME，保持不变
                target_mode = self.initial_model_choice
        else:
            # 探索阶段：持续使用推荐模型
            target_mode = getattr(self, 'initial_model_choice', 'PREVIEW')
        
        # 🎨 [改进] 根据模型类型调整质量后缀（必须在target_mode赋值之后）
        if target_mode == "ANIME":
            quality_suffix = ", masterpiece, best quality, highly detailed, vibrant colors, official art"
        else:
            quality_suffix = ", 8k resolution, masterpiece, photorealistic, sharp focus, highly detailed, cinematic lighting"
        
        # 🎨 [改进] LoRA 智能挂载（如果有参考图，优先使用 Qwen3-VL 多模态分析）
        try:
            if reference_image_path:
                # 优先使用 Qwen3-VL 进行深度视觉理解
                print(f"🧠 [Qwen3-VL 多模态] 深度分析参考图的视觉风格...")
                lora_rec = self.brain.recommend_lora_from_reference(
                    reference_image_path,
                    user_theme=self.theme
                )
                
                # Qwen3-VL 失败时回退到传统多模态分析
                if not lora_rec and self.vision_analyzer:
                    print(f"⚠️ [回退] 使用传统多模态分析...")
                    lora_rec = self.vision_analyzer.recommend_lora_for_reference(
                        reference_image_path,
                        user_theme=self.theme
                    )
                
                if lora_rec:
                    # 从推荐中提取风格 LoRA
                    style_key = lora_rec['style_lora'].get('key')
                    style_weight = lora_rec['style_lora'].get('weight', 0.8)
                    
                    # 从推荐中提取增强器
                    enhancers = [enc['key'] for enc in lora_rec.get('enhancer_loras', [])]
                    
                    enhanced_prompt = self.lora_builder.build_categorized(
                        style_key=style_key,
                        enhancers=enhancers,
                        base_prompt=f"{core_prompt}, {quality_suffix}",
                        weight_override=style_weight
                    )
                    self.params['prompt'] = enhanced_prompt
                    print(f"🎨 [Qwen3-VL LoRA] 已应用参考图推荐的LoRA组合")
                else:
                    # 多模态分析失败，回退到 LLM 推荐
                    raise Exception("多模态分析返回结果为空")
            else:
                # 无参考图，使用原本的 LLM 推荐
                enhanced_prompt = self.lora_builder.llm_select(
                    theme=self.theme,
                    base_prompt=f"{core_prompt}, {quality_suffix}",
                    director=self.brain
                )
                self.params['prompt'] = enhanced_prompt
                print(f"🎨 [文本LoRA] 已应用LLM推荐的LoRA选择")
        except Exception as e:
            print(f"⚠️ LoRA增强失败: {e}，使用原始Prompt")
            self.params['prompt'] = f"{core_prompt}, {quality_suffix}"
        
        # 应用模型配置
        current_config = MODEL_CONFIGS[target_mode]
        self.params['steps'] = current_config['steps']
        self.params['cfg_scale'] = current_config['cfg_scale']
        self.params['enable_hr'] = current_config['enable_hr']
        if target_mode in ["RENDER", "ANIME"]:
            self.params['hr_scale'] = current_config.get('hr_scale', 2.0)
            self.params['hr_second_pass_steps'] = current_config.get('hr_second_pass_steps', 3)
            self.params['denoising_strength'] = current_config.get('denoising_strength', 0.35)
        
        # 设置模型文件
        target_model_file = BASE_MODELS[target_mode]
        self.params['override_settings'] = {
            "sd_model_checkpoint": target_model_file
        }
        
        # 🎨 [新增] 多重约束系统：ControlNet + IP-Adapter（如果有参考图）
        if reference_image_path:
            # 初始化 alwayson_scripts 字典
            if "alwayson_scripts" not in self.params:
                self.params["alwayson_scripts"] = {}
            
            # 1️⃣ ControlNet: 保持构图和边缘结构
            try:
                cn_config = self.cn_builder.build(
                    reference_image=reference_image_path,
                    cn_type="canny",
                    weight=0.75,  # 中等权重，避免过度约束
                    guidance_start=0.0,
                    guidance_end=0.7  # 在70%处停止，为细节留出空间
                )
                if "alwayson_scripts" in cn_config:
                    self.params["alwayson_scripts"].update(cn_config["alwayson_scripts"])
                print(f"🎨 ControlNet已激活: type=canny, weight=0.75")
            except Exception as e:
                print(f"⚠️ ControlNet激活失败: {e}")
            
            # 2️⃣ IP-Adapter: 保持人脸特征（如果是人像主题）
            try:
                # 检测是否为人像相关主题
                theme_lower = self.theme.lower()
                is_portrait = any(kw in theme_lower for kw in 
                    ["person", "girl", "boy", "woman", "man", "portrait", "face", "character"])
                
                if is_portrait:
                    ipa_config = self.ipadapter_builder.build(
                        reference_image=reference_image_path,
                        model="faceid_plusv2",  # 使用最强的 FaceID Plus V2
                        weight=0.85,  # 高权重确保人脸保真
                        start=0.0,
                        end=0.8  # 在80%处停止
                    )
                    if "alwayson_scripts" in ipa_config:
                        # 深度合并 forge_additional_modules
                        for key, value in ipa_config["alwayson_scripts"].items():
                            if key in self.params["alwayson_scripts"]:
                                # 如果已存在，合并 args 数组
                                if "args" in value and "args" in self.params["alwayson_scripts"][key]:
                                    self.params["alwayson_scripts"][key]["args"].extend(value["args"])
                            else:
                                self.params["alwayson_scripts"][key] = value
                    print(f"🎭 IP-Adapter已激活: model=FaceID_PlusV2, weight=0.85")
                else:
                    print(f"ℹ️ 非人像主题，跳过IP-Adapter")
            except Exception as e:
                print(f"⚠️ IP-Adapter激活失败: {e}")
        
        # 📊 状态日志
        hr_status = "[HR ON]" if self.params.get('enable_hr') else "[HR OFF]"
        state_tag = f"[{self.state}]"
        print(f"\n⚡ [Iter {self.iteration}] {state_tag} [{target_mode}] {hr_status} Steps={self.params['steps']}, CFG={self.params['cfg_scale']:.2f}")
        print(f"📦 模型: {target_model_file}")
        print(f"⏳ 正在生成图片... (超时限制: {FORGE_TIMEOUT}秒)")
        
        try:
            resp = requests.post(f"{FORGE_URL}/sdapi/v1/txt2img", json=self.params, timeout=FORGE_TIMEOUT)
            if resp.status_code != 200:
                print(f"❌ Forge HTTP {resp.status_code}")
                return None

            data = resp.json()
            images = data.get('images') or []
            if not images:
                print("⚠️ Forge 返回空 images，疑似故障")
                return None

            img_data = base64.b64decode(images[0])
            if len(img_data) < 1000:
                print(f"⚠️ Forge 返回的图片过小 ({len(img_data)} bytes)，疑似异常")
                return None

            # 🛠️ 存储路径：ProjectName_Time/ProjectName_Time_iterX.png
            theme_dir = os.path.join(OUTPUT_DIR, self.project_id)
            os.makedirs(theme_dir, exist_ok=True)

            filename = f"{self.project_id}_iter{self.iteration}.png"
            path = os.path.join(theme_dir, filename)
            
            with open(path, "wb") as f:
                f.write(img_data)

            # 📦 仅保留最近 20 张图片，删除更早的
            try:
                images = [
                    os.path.join(theme_dir, p)
                    for p in os.listdir(theme_dir)
                    if p.lower().endswith(".png")
                ]
                images.sort(key=lambda p: os.path.getmtime(p))
                while len(images) > 20:
                    old_path = images.pop(0)
                    try:
                        os.remove(old_path)
                    except Exception:
                        pass
            except Exception:
                pass

            return path
        except requests.Timeout:
            print("⏱️ Forge 请求超时，可能已卡死")
        except Exception as e:
            print(f"❌ API Error: {e}")
        return None
    
    def run(self, target_score=None, max_iterations=None, reference_image_path=None):
        """
        【更新】使用 Optuna TPE 优化器进行参数优化（替代旧的 PID run() 方法）
        
        新特性：
        - 贝叶斯优化：快速收敛，5-10 次试验内通常达到最优
        - 智能剪枝：自动过滤低质量结果
        - 多参数同时优化：支持 cfg、steps、hr 等
        - 参考图支持：集成人物一致性约束
        
        Args:
            target_score: 目标分数（默认使用 self.target_score）
            max_iterations: 最大迭代次数 -> 映射为 n_trials（默认 5-10）
            reference_image_path: 参考图路径
        
        Returns:
            dict: 优化结果 {best_params, best_score, n_trials, trials_summary}
        """
        # 更新配置
        if target_score is not None:
            self.target_score = float(target_score)
        if reference_image_path is not None:
            self.reference_image_path = reference_image_path
        
        # 【映射】max_iterations -> n_trials（推荐 5-10）
        if max_iterations is None:
            n_trials = 8  # 默认 8 次试验
        else:
            n_trials = max(3, min(15, max_iterations // 2))
        
        print("\n" + "="*70)
        print(f"🚀 DiffuServo V4 启动：Optuna TPE 优化模式")
        print(f"   试验次数: {n_trials}")
        print(f"   目标分数: {self.target_score}")
        if self.reference_image_path:
            print(f"   参考图: {self.reference_image_path}")
        print("="*70)
        
        # 【转发】调用新的 Optuna 优化方法
        result = self.run_with_optuna(
            n_trials=n_trials,
            target_score=self.target_score,
            reference_image_path=self.reference_image_path,
            enable_pruning=True
        )
        
        return result
    



    def run_with_optuna(
        self,
        n_trials: int = 5,
        target_score: float = None,
        reference_image_path: str = None,
        enable_pruning: bool = True
    ):
        """
        使用 Optuna TPE 优化器进行参数优化（替代 PID）
        
        Args:
            n_trials: 优化试验次数（建议 5-10）
            target_score: 目标分数（可选，用于约束）
            reference_image_path: 参考图路径
            enable_pruning: 是否启用智能剪枝
        
        Returns:
            dict: 优化结果
        """
        # 更新参考图路径
        if reference_image_path is not None:
            self.reference_image_path = reference_image_path
        
        if target_score is not None:
            self.target_score = float(target_score)
        
        # 🎯 意图检测：识别"保持不变"需求
        keep_keywords = ["保持", "不变", "维持", "固定", "锁定", "一致", "keep", "unchanged", "maintain", "consistent"]
        if self.reference_image_path and any(keyword in self.theme.lower() for keyword in keep_keywords):
            self.keep_unchanged_intent = True
            self.reference_match_min = 0.80
            self.reference_controlnet_weight = 1.5
            print("🔒 检测到\"保持不变\"意图，已强化参考图约束")
            print(f"   - ControlNet权重: 1.0 → 1.5")
            print(f"   - 参考匹配阈值: 0.70 → 0.80")
        
        print("🚀 DiffuServo V4 启动：Optuna TPE 优化模式")
        print(f"   优化试验次数: {n_trials}")
        print(f"   目标分数: {self.target_score}")
        if self.reference_image_path:
            print(f"   参考图: {self.reference_image_path}")
        print(f"   智能剪枝: {'启用' if enable_pruning else '禁用'}")
        
        # 定义参数空间
        param_space = self._get_optuna_param_space()
        
        # 创建优化器（带约束）
        constraints = {}
        if self.reference_image_path:
            # 如果有参考图，添加硬约束
            constraints = {
                "character_consistency": {"min": 0.60},  # 人物一致性最低 0.6
                "pose_similarity": {"min": 0.85}          # 姿态相似度最低 0.85
            }
        
        if constraints:
            optimizer = OptunaParameterOptimizer_WithConstraints(
                n_trials=n_trials,
                n_startup_trials=min(2, n_trials // 2),
                pruning_enabled=enable_pruning,
                constraints=constraints
            )
        else:
            optimizer = OptunaParameterOptimizer(
                n_trials=n_trials,
                n_startup_trials=min(2, n_trials // 2),
                pruning_enabled=enable_pruning
            )
        
        # 记录试验次数，供日志显示使用
        self._optuna_n_trials = n_trials
        
        # 【优化】预生成提示词缓存，避免 objective_fn 中重复调用 brainstorm_prompt
        base_prompt = self.brain.brainstorm_prompt(
            base_theme=self.theme,
            feedback_context="",
            use_random=False
        )
        
        if self.reference_image_path:
            # 参考图约束强化：确保模型知道必须保持角色一致性
            constraint_enhancement = (
                "CRITICAL: Keep the character's face, facial features, and overall appearance UNCHANGED. "
                "Only modify clothing/outfit. Maintain exact same character identity and facial structure."
            )
            self._cached_prompt = f"{base_prompt}\n[CONSTRAINT] {constraint_enhancement}"
        else:
            self._cached_prompt = base_prompt

        # 执行优化
        result = optimizer.optimize(
            objective_fn=self._optuna_objective_fn,
            param_space=param_space,
            direction="maximize",
            study_name=f"pygmalion_{self.project_id}",
            show_progress=True
        )
        
        # 打印最终报告
        self._print_optuna_final_report(result, optimizer)
        
        return result
    
    def _get_optuna_param_space(self) -> Dict[str, Dict[str, Any]]:
        """
        定义 Optuna 的参数搜索空间
        
        Returns:
            dict: 参数空间定义
        """
        # 基础参数空间
        space = {
            "cfg_scale": {
                "type": "float",
                "low": 1.5 if self.params.get('model', '').endswith('turbo.safetensors') else 6.0,
                "high": 2.5 if self.params.get('model', '').endswith('turbo.safetensors') else 10.0,
                "step": 0.1
            },
            "steps": {
                "type": "int",
                "low": 4,
                "high": 8 if self.params.get('model', '').endswith('turbo.safetensors') else 32
            }
        }
        
        # 如果启用 HR，添加 HR 相关参数
        if self.params.get('enable_hr'):
            space.update({
                "hr_scale": {
                    "type": "float",
                    "low": 1.3,
                    "high": 2.0,
                    "step": 0.1
                },
                "hr_second_pass_steps": {
                    "type": "int",
                    "low": 0,
                    "high": 10
                }
            })
        
        # 如果有参考图，添加 ControlNet 权重参数
        if self.reference_image_path:
            space.update({
                "controlnet_weight": {
                    "type": "float",
                    "low": 0.5,
                    "high": 0.75  # 进一步降低：0.75最优，避免过度约束破坏人物特征
                }
            })
        
        return space
    
    def _optuna_objective_fn(self, trial, suggested_params: Dict[str, Any]) -> float:
        """
        Optuna 的目标函数：生成图片 + 评分
        
        Args:
            trial: Optuna Trial 对象
            suggested_params: Optuna 建议的参数
        
        Returns:
            float: 最终分数
        """
        # 更新迭代计数
        self.iteration = trial.number + 1
        
        # 【优化】使用预生成的提示词缓存（在 run_with_optuna 中已生成）
        # 确保在所有试验中使用相同的提示词，只改变超参数
        
        # 合并参数
        current_params = self.params.copy()
        current_params.update({
            "cfg_scale": suggested_params["cfg_scale"],
            "steps": suggested_params["steps"],
            "prompt": self._cached_prompt,
            "seed": random.randint(1, 9999999999)  # 每次随机 seed
        })
        
        # 更新 HR 参数（如果有）
        if "hr_scale" in suggested_params:
            current_params["hr_scale"] = suggested_params["hr_scale"]
        if "hr_second_pass_steps" in suggested_params:
            current_params["hr_second_pass_steps"] = suggested_params["hr_second_pass_steps"]
        
        # 更新 ControlNet 权重（如果有参考图）
        if self.reference_image_path and "controlnet_weight" in suggested_params:
            self.reference_controlnet_weight = suggested_params["controlnet_weight"]
        
        # 更新当前参数
        self.params = current_params
        
        # 生成图片
        total_trials = getattr(self, "_optuna_n_trials", None)
        if total_trials is None:
            total_trials = len(trial.study.trials)
        print(f"\n🔬 Trial {self.iteration}/{total_trials}")
        print(f"   参数: cfg={suggested_params['cfg_scale']:.1f}, steps={suggested_params['steps']}")
        if "controlnet_weight" in suggested_params:
            print(f"   ControlNet权重: {suggested_params['controlnet_weight']:.2f}")
        
        img_path = self.generate(
            prev_score=None,
            prev_feedback=None,
            best_dimensions={},
            reference_image_path=self.reference_image_path
        )
        
        if not img_path:
            print("❌ 生成失败，返回最低分")
            return 0.0
        
        # 评分
        concept_weight = 0.5
        res = rate_image(
            img_path,
            self.theme,
            concept_weight=concept_weight,
            reference_image_path=self.reference_image_path
        )
        
        if not isinstance(res, dict) or 'final_score' not in res:
            print("❌ 评分失败，返回最低分")
            return 0.0
        
        final_score = res.get('final_score', 0.0)
        
        # 记录历史
        history_entry = {
            'iter': self.iteration,
            'score': final_score,
            'concept': res.get('concept_score', 0),
            'quality': res.get('quality_score', 0),
            'aesthetics': res.get('aesthetics_score', 0),
            'reasonableness': res.get('reasonableness_score', 0),
            'image_path': img_path,
            'params_summary': suggested_params.copy()
        }
        
        # 添加参考图维度
        if self.reference_image_path:
            history_entry.update({
                'reference_match': res.get('reference_match_score'),
                'style_consistency': res.get('style_consistency'),
                'pose_similarity': res.get('pose_similarity'),
                'composition_match': res.get('composition_match'),
                'character_consistency': res.get('character_consistency')
            })
        
        self.history.append(history_entry)
        
        # 更新最优记录
        if final_score > self.best_score:
            self.best_score = final_score
            self.best_params = current_params.copy()
            print(f"🎯 新的最优分数: {final_score:.3f}")
        
        # 打印详细评分
        print(f"📊 评分: {final_score:.3f} ", end="")
        print(f"(概念{res.get('concept_score', 0):.2f} | 画质{res.get('quality_score', 0):.2f})", end="")
        if self.reference_image_path:
            print(f" | 参考{res.get('reference_match_score', 0):.2f}", end="")
            char_cons = res.get('character_consistency', 0)
            pose_sim = res.get('pose_similarity', 0)
            print(f" (角色{char_cons:.2f}, 姿态{pose_sim:.2f})", end="")
        print()
        
        # 检查约束剪枝（参考图场景下强制执行）
        if self.reference_image_path:
            char_cons = res.get('character_consistency', 1.0)
            pose_sim = res.get('pose_similarity', 1.0)
            
            # 【改进】提高人物一致性要求从0.60→0.70，确保角色特征清晰保留
            if char_cons < 0.70:
                print(f"✂️ 剪枝: 人物一致性过低 ({char_cons:.2f} < 0.70)")
                raise optuna.TrialPruned()
            
            if pose_sim < 0.80:
                print(f"✂️ 剪枝: 姿态相似度过低 ({pose_sim:.2f} < 0.80)")
                raise optuna.TrialPruned()
        
        return final_score
    
    def _print_optuna_final_report(self, result: Dict, optimizer):
        """打印 Optuna 优化的最终报告"""
        print("\n" + "="*70)
        print("✅ Optuna TPE 优化完成")
        print("="*70)
        print(f"🏆 最优分数: {result['best_score']:.3f}")
        print(f"📍 最优参数: {result['best_params']}")
        print(f"🔬 完成试验数: {result['n_trials']}")
        
        # 找到最优的历史记录
        if self.history:
            best_entry = max(self.history, key=lambda x: x['score'])
            print(f"💾 最优图片路径: {best_entry.get('image_path', 'N/A')}")
            print(f"📊 最优评分详情:")
            print(f"   - 概念: {best_entry.get('concept', 0):.2f}")
            print(f"   - 画质: {best_entry.get('quality', 0):.2f}")
            if 'character_consistency' in best_entry:
                print(f"   - 人物一致性: {best_entry.get('character_consistency', 0):.2f}")
                print(f"   - 姿态相似度: {best_entry.get('pose_similarity', 0):.2f}")
        
        # 参数重要性分析
        importances = optimizer.get_param_importances()
        if importances:
            print(f"\n📈 参数重要性排序:")
            for param, importance in sorted(importances.items(), key=lambda x: x[1], reverse=True):
                print(f"   {param}: {importance:.3f}")
        
        print("="*70)
