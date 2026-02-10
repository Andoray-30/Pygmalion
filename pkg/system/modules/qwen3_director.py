#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Qwen3-VL 创意决策引擎 - 使用 Qwen3-VL-235B-A22B-Thinking 进行深度多模态理解
替代 DeepSeek 进行更强大的视觉理解和创意决策
"""
import base64
import os
import httpx
import json
from dotenv import load_dotenv

load_dotenv()

class Qwen3VLCreativeDirector:
    """Qwen3-VL 创意决策引擎 - 专业级多模态视觉理解和创意推荐"""
    
    def __init__(self, model="Qwen/Qwen3-VL-235B-A22B-Thinking"):
        """
        初始化 Qwen3-VL 创意决策引擎
        
        Args:
            model: 使用的模型（默认 Qwen3-VL-235B-A22B-Thinking）
        """
        self.api_key = os.getenv("SILICON_KEY")
        self.base_url = "https://api.siliconflow.cn/v1"
        self.model = model
        self.max_retries = 3
        
        # 兼容性属性（与 CreativeDirector 保持一致）
        self.recommended_model = None  # 缓存推荐的模型
        self.theme_category = None     # 缓存主题分类
        
    def encode_image(self, image_path):
        """将图片编码为 Base64"""
        with open(image_path, "rb") as img_file:
            return base64.b64encode(img_file.read()).decode("utf-8")
    
    def analyze_theme_with_vision(self, theme, reference_image_path=None):
        """
        使用 Qwen3-VL 进行深度主题分析（支持参考图）
        
        Args:
            theme: 用户输入的主题
            reference_image_path: 参考图路径（可选）
            
        Returns:
            dict: 包含底模建议、LoRA 建议、参数建议
        """
        
        system_prompt = """You are an expert Stable Diffusion image generation strategist with deep understanding of visual composition, art styles, and diffusion models.

Your task is to analyze the user's creative intent and provide comprehensive generation strategy including:
1. Recommended base model (PREVIEW/RENDER/ANIME)
2. Recommended LoRA combination
3. Parameter suggestions
4. Prompt optimization guidance

Output JSON ONLY (no markdown, no thinking tags):
{
  "base_model": "PREVIEW|RENDER|ANIME",
  "model_reason": "why this model is best",
  "style_lora": {
    "key": "CYBERPUNK|ANIME_LINEART|PHOTOREALISTIC",
    "weight": 0.6-0.9,
    "reason": "why this LoRA matches"
  },
  "enhancer_loras": [
    {
      "key": "ENHANCER_KEY",
      "weight": 0.4-0.7,
      "reason": "why this enhancer helps"
    }
  ],
  "parameters": {
    "cfg_scale": "recommended CFG (0.7-8.0)",
    "steps": "recommended steps (20-40)",
    "sampler": "recommended sampler",
    "emphasis": "key aspect to emphasize"
  },
  "prompt_guidance": "specific guidance for prompt engineering"
}
"""
        
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            # 构建消息内容
            content = []
            
            # 如果有参考图，添加图片
            if reference_image_path and os.path.exists(reference_image_path):
                img_base64 = self.encode_image(reference_image_path)
                content.append({
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/jpeg;base64,{img_base64}"
                    }
                })
                content.append({
                    "type": "text",
                    "text": f"""Analyze this reference image and the user theme for optimal image generation strategy.

User Theme: {theme}

Provide comprehensive strategy considering:
1. Visual style of reference image
2. Thematic intent
3. Optimal LoRA combination
4. Parameter settings

Return JSON ONLY."""
                })
            else:
                content.append({
                    "type": "text",
                    "text": f"""Provide comprehensive image generation strategy for this theme:

Theme: {theme}

Consider:
1. Thematic intent and style
2. Optimal base model
3. Best LoRA combination
4. Parameter settings

Return JSON ONLY."""
                })
            
            payload = {
                "model": self.model,
                "messages": [
                    {
                        "role": "system",
                        "content": system_prompt
                    },
                    {
                        "role": "user",
                        "content": content
                    }
                ],
                "temperature": 0.3,  # 低温度保证稳定输出
                "max_tokens": 1000
            }
            
            with httpx.Client(timeout=120) as client:  # Thinking 模型需要更长时间
                response = client.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=payload
                )
                response.raise_for_status()
                data = response.json()
            
            content_response = data['choices'][0]['message']['content'].strip()
            
            # 清理响应内容
            content_response = content_response.replace("```json", "").replace("```", "").strip()
            
            # 如果响应中包含 <think> 标签，提取主要内容
            if "<think>" in content_response:
                # 提取 </think> 后的内容
                content_response = content_response.split("</think>")[-1].strip()
            
            strategy = json.loads(content_response)
            
            print(f"🧠 [Qwen3-VL] 分析完成")
            print(f"   推荐模型: {strategy.get('base_model')}")
            print(f"   推荐LoRA: {strategy.get('style_lora', {}).get('key')}")
            
            return strategy
            
        except Exception as e:
            print(f"⚠️ Qwen3-VL 分析失败: {e}")
            return None
    
    def recommend_lora_from_reference(self, reference_image_path, user_theme=""):
        """
        基于参考图使用 Qwen3-VL 推荐 LoRA 组合
        
        Args:
            reference_image_path: 参考图路径
            user_theme: 用户主题
            
        Returns:
            dict: LoRA 推荐
        """
        img_base64 = self.encode_image(reference_image_path)
        
        system_prompt = """You are an expert LoRA selector for Stable Diffusion.
Analyze the reference image and recommend the best LoRA combination.

Available LoRAs:
STYLES: CYBERPUNK, ANIME_LINEART, PHOTOREALISTIC
ENHANCERS: DETAIL, LIGHTING, HANDS, ARTIFACTS

Output JSON ONLY:
{
  "style_lora": {
    "key": "STYLE_KEY",
    "weight": 0.7-0.9,
    "reason": "why this matches"
  },
  "enhancer_loras": [
    {"key": "ENHANCER_KEY", "weight": 0.4-0.7, "reason": "..."}
  ],
  "visual_features": ["key features to preserve"],
  "generation_notes": "specific guidance"
}
"""
        
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "model": self.model,
                "messages": [
                    {
                        "role": "system",
                        "content": system_prompt
                    },
                    {
                        "role": "user",
                        "content": [
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/jpeg;base64,{img_base64}"
                                }
                            },
                            {
                                "type": "text",
                                "text": f"""Recommend the best LoRA combination for this reference image.
Theme: {user_theme if user_theme else 'Not specified'}

Analyze visual features and recommend LoRAs. JSON ONLY."""
                            }
                        ]
                    }
                ],
                "temperature": 0.3,
                "max_tokens": 600
            }
            
            with httpx.Client(timeout=120) as client:  # Thinking 模型需要更长时间
                response = client.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=payload
                )
                response.raise_for_status()
                data = response.json()
            
            content_response = data['choices'][0]['message']['content'].strip()
            content_response = content_response.replace("```json", "").replace("```", "").strip()
            
            if "<think>" in content_response:
                content_response = content_response.split("</think>")[-1].strip()
            
            recommendation = json.loads(content_response)
            
            print(f"🎨 [Qwen3-VL LoRA推荐] {recommendation['style_lora']['key']} + {[e['key'] for e in recommendation.get('enhancer_loras', [])]}")
            
            return recommendation
            
        except Exception as e:
            print(f"⚠️ Qwen3-VL LoRA推荐失败: {e}")
            return None
    
    def recommend_lora(self, theme, available_loras):
        """
        与原 CreativeDirector 兼容的 API - 使用 Qwen3-VL 根据主题推荐最佳 LoRA
        
        Args:
            theme: 用户主题
            available_loras: 可用的 LoRA 列表
            
        Returns:
            dict: {"lora_key": "KEY", "weight": 0.75, "reason": "..."}
        """
        print(f"🧠 [Qwen3-VL] 分析主题并推荐 LoRA...")
        
        system_prompt = f"""You are an expert SDXL LoRA selector with deep visual understanding.
Theme: {theme}
Available LoRAs in our library: {available_loras}

Task: Choose the MOST suitable LoRA from the library for this theme.
Criteria: 
- Matching the visual style (anime vs realistic vs scifi)
- Enhancing the subject matter
- Consider composition and mood

Output JSON ONLY (no markdown, no thinking tags):
{{
  "lora_key": "KEY_OR_NONE",
  "weight": 0.6-0.9,
  "reason": "short explanation"
}}
"""
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            payload = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Recommend a LoRA for: {theme}"}
                ],
                "temperature": 0.3,
                "max_tokens": 150
            }
            
            with httpx.Client(timeout=90) as client:  # Thinking 模型需要更长时间
                response = client.post(f"{self.base_url}/chat/completions", headers=headers, json=payload)
                response.raise_for_status()
                data = response.json()
            
            content = data['choices'][0]['message']['content'].strip()
            content = content.replace("```json", "").replace("```", "").strip()
            
            # 处理 Thinking 模型的输出
            if "<think>" in content:
                content = content.split("</think>")[-1].strip()
            
            result = json.loads(content)
            print(f"✅ [Qwen3-VL LoRA推荐] {result.get('lora_key')} (权重: {result.get('weight')})")
            return result
            
        except Exception as e:
            print(f"⚠️ [Qwen3-VL] 推荐LoRA失败: {e}")
            return {"lora_key": "NONE"}
    
    def analyze_theme_and_recommend_model(self, theme):
        """
        与原 CreativeDirector 兼容的 API - 分析主题并推荐模型
        
        Args:
            theme: 用户主题
            
        Returns:
            dict: {"model": "MODEL_NAME", "reason": "..."}
        """
        strategy = self.analyze_theme_with_vision(theme, reference_image_path=None)
        
        if strategy:
            return {
                "model": strategy.get("base_model", "PREVIEW"),
                "reason": strategy.get("model_reason", "Qwen3-VL 分析")
            }
        
        return {"model": "PREVIEW", "reason": "默认选择"}
    
    def brainstorm_prompt_with_vision(self, theme, reference_image_path=None, feedback_context=""):
        """
        使用 Qwen3-VL 进行高质量的 Prompt 生成
        
        Args:
            theme: 主题
            reference_image_path: 参考图（可选）
            feedback_context: 反馈上下文
            
        Returns:
            str: 生成的 Prompt
        """
        
        system_prompt = """You are a master Stable Diffusion prompt engineer.
Create vivid, detailed prompts that maximize image quality and align with user intent.

Rules:
1. Output pure prompt text ONLY (no markdown, no explanations)
2. Format: comma-separated keywords
3. Include specific visual elements, not abstractions
4. Length: 50-80 words for optimal results
5. Emphasize quality: "masterpiece", "best quality", etc.
6. Include lighting/composition details when reference image provided"""
        
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            content = []
            
            if reference_image_path and os.path.exists(reference_image_path):
                img_base64 = self.encode_image(reference_image_path)
                content.append({
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/jpeg;base64,{img_base64}"
                    }
                })
            
            prompt_request = f"Theme: {theme}"
            if feedback_context:
                prompt_request += f"\nFeedback: {feedback_context}"
            if reference_image_path:
                prompt_request += "\nReference image provided - match its visual style and composition"
            
            content.append({
                "type": "text",
                "text": prompt_request + "\n\nGenerate prompt text ONLY (no markdown)."
            })
            
            payload = {
                "model": self.model,
                "messages": [
                    {
                        "role": "system",
                        "content": system_prompt
                    },
                    {
                        "role": "user",
                        "content": content
                    }
                ],
                "temperature": 0.7,
                "max_tokens": 300
            }
            
            with httpx.Client(timeout=120) as client:  # Thinking 模型需要更长时间
                response = client.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=payload
                )
                response.raise_for_status()
                data = response.json()
            
            prompt = data['choices'][0]['message']['content'].strip()
            
            # 清理输出
            prompt = prompt.replace("```", "").replace("**", "").strip()
            if "<think>" in prompt:
                prompt = prompt.split("</think>")[-1].strip()
            
            print(f"✨ [Qwen3-VL Prompt] {prompt[:80]}...")
            
            return prompt
            
        except Exception as e:
            print(f"⚠️ Qwen3-VL Prompt生成失败: {e}")
            # 返回基础 Prompt 而不是 None
            fallback = f"{theme}, masterpiece, best quality, highly detailed"
            print(f"🔄 使用后备 Prompt: {fallback}")
            return fallback
    
    def estimate_model_and_parameters(self, theme, reference_image_path=None):
        """
        综合估计最优的底模和参数
        
        Args:
            theme: 主题
            reference_image_path: 参考图
            
        Returns:
            dict: 模型和参数建议
        """
        strategy = self.analyze_theme_with_vision(theme, reference_image_path)
        
        if strategy:
            return {
                "base_model": strategy.get("base_model", "PREVIEW"),
                "style_lora": strategy.get("style_lora"),
                "enhancers": strategy.get("enhancer_loras", []),
                "parameters": strategy.get("parameters", {}),
                "prompt_guidance": strategy.get("prompt_guidance", "")
            }
        
        return None
    
    def generate_project_name(self, base_theme=""):
        """
        使用 Qwen3-VL 生成简短英文项目名，用于文件命名
        
        Args:
            base_theme: 基础主题
            
        Returns:
            str: 项目名（2-4 英文单词）
        """
        theme = (base_theme or "").strip()
        if not theme:
            return "untitled_project"
        
        system_prompt = """Role: Creative naming assistant.
Task: Generate a short English project name for image generation.

Response Rules:
1. Output name ONLY. No punctuation, no quotes, no thinking.
2. English words only, 2-4 words.
3. Use simple, descriptive nouns/adjectives.
4. Use space between words (no hyphen/underscore)."""
        
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            payload = {
                "model": self.model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"User Concept: \"{theme}\"\nGenerate a short project name."}
                ],
                "temperature": 0.6,
                "max_tokens": 30
            }
            
            with httpx.Client(timeout=60) as client:
                response = client.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=payload
                )
                response.raise_for_status()
                data = response.json()
            
            name = data['choices'][0]['message']['content'].strip()
            name = name.replace("```", "").strip()
            
            # 处理 Thinking 模型输出
            if "<think>" in name:
                name = name.split("</think>")[-1].strip()
            
            # 仅保留英文与空格
            name = "".join(ch for ch in name if ch.isalpha() or ch == " ")
            name = " ".join(name.split())
            
            if name:
                print(f"📁 [Qwen3-VL] 项目名: {name}")
                return name
                
        except Exception as e:
            print(f"⚠️ [Qwen3-VL] 生成项目名失败: {e}")
        
        return "untitled_project"
    
    def brainstorm_prompt(self, base_theme="", feedback_context="", use_random=True):
        """
        向后兼容 API - 纯文本 Prompt 生成（不使用参考图）
        
        Args:
            base_theme: 主题
            feedback_context: 反馈上下文
            use_random: 是否使用随机性（兼容参数，此模型始终保持创造性）
            
        Returns:
            str: 生成的 Prompt
        """
        return self.brainstorm_prompt_with_vision(
            theme=base_theme,
            reference_image_path=None,
            feedback_context=feedback_context
        )
