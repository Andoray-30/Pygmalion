#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
多模态视觉分析器 - 使用 Qwen-VL 等多模态模型深度理解参考图
"""
import base64
import os
import httpx
from dotenv import load_dotenv

load_dotenv()

class MultmodalVisionAnalyzer:
    """多模态视觉分析器 - 专门用于参考图的深度理解"""
    
    def __init__(self, model="Qwen/Qwen2.5-VL-72B-Instruct"):
        """
        初始化多模态分析器
        
        Args:
            model: 使用的多模态模型
        """
        self.api_key = os.getenv("SILICON_KEY")
        self.base_url = "https://api.siliconflow.cn/v1"
        self.model = model
        
    def encode_image(self, image_path):
        """
        将图片编码为 Base64（用于 API 传输）
        
        Args:
            image_path: 图片路径
            
        Returns:
            str: Base64 编码的图片数据
        """
        with open(image_path, "rb") as img_file:
            return base64.b64encode(img_file.read()).decode("utf-8")
    
    def analyze_visual_style(self, image_path):
        """
        深度分析参考图的视觉风格
        
        Args:
            image_path: 参考图路径
            
        Returns:
            dict: 包含颜色、构图、光影、质感等信息
        """
        img_base64 = self.encode_image(image_path)
        
        system_prompt = """You are an expert visual style analyzer.
Analyze the reference image in detail and provide structured information about:
1. Color Palette: Dominant colors, mood, saturation level
2. Composition: Subject placement, depth, perspective
3. Lighting: Light direction, intensity, shadows, atmosphere
4. Texture & Material: Surface qualities, details
5. Art Style: Photorealistic/painterly/anime/abstract/etc
6. Mood & Atmosphere: Overall feeling conveyed
7. Recommended LoRA types: Based on visual characteristics

Output JSON ONLY (no markdown):
{
  "color_palette": {"dominant": ["#XXXXXX", ...], "mood": "warm/cool/neutral", "saturation": "high/medium/low"},
  "composition": {"subject": "...", "depth": "shallow/moderate/deep", "perspective": "..."},
  "lighting": {"direction": "...", "intensity": "bright/moderate/dim", "atmosphere": "..."},
  "texture": {"primary": "...", "details": "..."},
  "art_style": "...",
  "mood": "...",
  "recommended_loras": ["STYLE_KEY1", "STYLE_KEY2"],
  "recommended_enhancers": ["ENHANCER_KEY1", "ENHANCER_KEY2"],
  "parameter_suggestions": {
    "cfg_scale": "float (0.7-8.0)",
    "steps": "int (20-40)",
    "sampler": "recommended sampler",
    "emphasis": "key aspect to preserve"
  }
}
"""
        
        try:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            # 构建多模态消息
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
                                "text": "Analyze this reference image in detail. Provide JSON response only."
                            }
                        ]
                    }
                ],
                "temperature": 0.3,  # 低温度保证稳定分析
                "max_tokens": 800
            }
            
            with httpx.Client(timeout=30) as client:
                response = client.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=payload
                )
                response.raise_for_status()
                data = response.json()
            
            content = data['choices'][0]['message']['content'].strip()
            
            # 清理可能的 markdown
            content = content.replace("```json", "").replace("```", "").strip()
            
            import json
            analysis = json.loads(content)
            
            print(f"✅ 多模态分析完成")
            print(f"   风格: {analysis.get('art_style', 'unknown')}")
            print(f"   推荐LoRA: {', '.join(analysis.get('recommended_loras', []))}")
            print(f"   推荐增强器: {', '.join(analysis.get('recommended_enhancers', []))}")
            
            return analysis
            
        except Exception as e:
            print(f"⚠️ 多模态分析失败: {e}")
            return None
    
    def recommend_lora_for_reference(self, image_path, user_theme=""):
        """
        基于参考图为用户推荐最合适的 LoRA 组合
        
        Args:
            image_path: 参考图路径
            user_theme: 用户输入的主题（可选）
            
        Returns:
            dict: 包含推荐的 LoRA 和参数
        """
        img_base64 = self.encode_image(image_path)
        
        system_prompt = f"""You are a professional Stable Diffusion LoRA selector.
User Theme: {user_theme if user_theme else 'Not specified'}

Based on the reference image provided, recommend the BEST LoRA combination.

Available LoRA Categories:
STYLES:
  - CYBERPUNK: "cyberpunk_edgerunners_style_sdxl" (neon, futuristic)
  - ANIME_LINEART: "LineAniRedmondV2-Lineart-LineAniAF" (anime, lineart)
  - PHOTOREALISTIC: "style_lora_realis" (photorealistic, detailed)

ENHANCERS:
  - DETAIL: "xl_more_art-full_v1" (adds fine details)
  - LIGHTING: "LowRA" (enhances lighting and contrast)
  - HANDS: "Hands v2.1" (improves hand anatomy)
  - ARTIFACTS: "ARTifacts" (improves overall quality)

Task: Choose 1 STYLE LoRA + 2-3 ENHANCERS that best match the reference image.

Output JSON ONLY:
{
  "style_lora": {
    "key": "CYBERPUNK/ANIME_LINEART/PHOTOREALISTIC",
    "weight": 0.7-0.9,
    "reason": "why this style matches"
  },
  "enhancer_loras": [
    {
      "key": "ENHANCER_KEY",
      "weight": 0.4-0.7,
      "reason": "why this enhancer helps"
    }
  ],
  "preservation_note": "what visual elements to preserve from reference"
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
                                "text": "Recommend the best LoRA combination for this reference image. Return JSON only."
                            }
                        ]
                    }
                ],
                "temperature": 0.3,
                "max_tokens": 500
            }
            
            with httpx.Client(timeout=30) as client:
                response = client.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=payload
                )
                response.raise_for_status()
                data = response.json()
            
            content = data['choices'][0]['message']['content'].strip()
            content = content.replace("```json", "").replace("```", "").strip()
            
            import json
            recommendation = json.loads(content)
            
            style_key = recommendation['style_lora'].get('key')
            enhancers = [enc['key'] for enc in recommendation.get('enhancer_loras', [])]
            
            print(f"🎨 [参考图推荐] 风格LoRA: {style_key}, 增强器: {enhancers}")
            print(f"   {recommendation['style_lora'].get('reason', '')}")
            
            return recommendation
            
        except Exception as e:
            print(f"⚠️ LoRA推荐失败: {e}")
            return None
    
    def extract_composition_constraints(self, image_path):
        """
        从参考图中提取构图约束（用于 ControlNet）
        
        Args:
            image_path: 参考图路径
            
        Returns:
            dict: 构图约束信息
        """
        img_base64 = self.encode_image(image_path)
        
        system_prompt = """Analyze the composition of this image for ControlNet constraints.
Output JSON ONLY:
{
  "primary_subject": "location and description",
  "background_elements": "key background features",
  "light_direction": "light direction (top/bottom/left/right/front)",
  "perspective": "perspective type (frontal/profile/3quarter/overhead)",
  "spatial_layout": "arrangement of key elements",
  "suggested_controlnet": "canny/depth/normal/openpose",
  "controlnet_weight": 0.6-0.8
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
                                "text": "Extract composition constraints for ControlNet. JSON only."
                            }
                        ]
                    }
                ],
                "temperature": 0.2,
                "max_tokens": 400
            }
            
            with httpx.Client(timeout=30) as client:
                response = client.post(
                    f"{self.base_url}/chat/completions",
                    headers=headers,
                    json=payload
                )
                response.raise_for_status()
                data = response.json()
            
            content = data['choices'][0]['message']['content'].strip()
            content = content.replace("```json", "").replace("```", "").strip()
            
            import json
            constraints = json.loads(content)
            
            return constraints
            
        except Exception as e:
            print(f"⚠️ 构图约束提取失败: {e}")
            return None
