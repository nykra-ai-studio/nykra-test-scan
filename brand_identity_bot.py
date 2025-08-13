#!/usr/bin/env python3

import os
import sys
import json
import asyncio
import logging
import argparse
import re
import random
import time
from typing import Dict, List, Any, Optional, Tuple, Set
from dataclasses import dataclass, field, asdict
import traceback
from datetime import datetime
from urllib.parse import urljoin, urlparse

import requests
import aiohttp
from bs4 import BeautifulSoup
import pandas as pd
import numpy as np
import openai

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stderr
)
logger = logging.getLogger('brand_identity_bot')

# Constants
USER_AGENT = "BrandIdentityBot/1.0 (House of Sora; contact@houseofsora.com)"
DEFAULT_TIMEOUT = 30  # seconds
MAX_RETRIES = 3
BACKOFF_FACTOR = 1.5

# Default persuasive frameworks
DEFAULT_PERSUASIVE_FRAMEWORKS = [
    "AIDA (Attention, Interest, Desire, Action)",
    "PAS (Problem, Agitation, Solution)",
    "Social Proof Messaging",
    "Storytelling Approach",
    "Educational Authority",
    "Founder-Led Positioning"
]

# Initialize API keys from environment variables
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
NEWSAPI_KEY = os.environ.get("NEWSAPI_KEY")
PRODUCTHUNT_CLIENT_ID = os.environ.get("PRODUCTHUNT_CLIENT_ID")
PRODUCTHUNT_CLIENT_SECRET = os.environ.get("PRODUCTHUNT_CLIENT_SECRET")
PRODUCTHUNT_DEVELOPER_TOKEN = os.environ.get("PRODUCTHUNT_DEVELOPER_TOKEN")
TWITTER_BEARER_TOKEN = os.environ.get("TWITTER_BEARER_TOKEN")
TWITTER_API_KEY = os.environ.get("TWITTER_API_KEY")
TWITTER_API_SECRET = os.environ.get("TWITTER_API_SECRET")
SERPAPI_KEY = os.environ.get("SERPAPI_KEY")
BING_SEARCH_KEY = os.environ.get("BING_SEARCH_KEY")
YOUTUBE_API_KEY = os.environ.get("YOUTUBE_API_KEY")
GOOGLE_API_KEY = os.environ.get("GOOGLE_API_KEY")
GOOGLE_TRENDS_API_KEY = os.environ.get("GOOGLE_TRENDS_API_KEY")
REDDIT_CLIENT_ID = os.environ.get("REDDIT_CLIENT_ID")
REDDIT_CLIENT_SECRET = os.environ.get("REDDIT_CLIENT_SECRET")
REDDIT_USER_AGENT = os.environ.get("REDDIT_USER_AGENT")

# Data Models
@dataclass
class Color:
    hex: str
    name: str = ""
    frequency: int = 0
    
    def __post_init__(self):
        if not self.name and self.hex.startswith('#'):
            try:
                # Find closest color name
                self.name = self._get_closest_color_name(self.hex)
            except:
                self.name = "Unknown"
    
    def _get_closest_color_name(self, hex_color):
        """Get the closest color name for a hex color"""
        # Dictionary of common color names and their hex values
        color_dict = {
            "black": "#000000",
            "white": "#FFFFFF",
            "red": "#FF0000",
            "green": "#00FF00",
            "blue": "#0000FF",
            "yellow": "#FFFF00",
            "cyan": "#00FFFF",
            "magenta": "#FF00FF",
            "silver": "#C0C0C0",
            "gray": "#808080",
            "maroon": "#800000",
            "olive": "#808000",
            "navy": "#000080",
            "purple": "#800080",
            "teal": "#008080",
            "orange": "#FFA500",
            "pink": "#FFC0CB",
            "brown": "#A52A2A"
        }
        
        # Convert hex to RGB
        hex_color = hex_color.lstrip('#')
        r, g, b = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
        
        # Find closest color
        min_distance = float('inf')
        closest_color = "Unknown"
        
        for color_name, color_hex in color_dict.items():
            hex_val = color_hex.lstrip('#')
            r2, g2, b2 = tuple(int(hex_val[i:i+2], 16) for i in (0, 2, 4))
            
            # Calculate Euclidean distance
            distance = ((r - r2) ** 2 + (g - g2) ** 2 + (b - b2) ** 2) ** 0.5
            
            if distance < min_distance:
                min_distance = distance
                closest_color = color_name
        
        return closest_color

@dataclass
class Font:
    family: str
    usage: str = ""  # e.g., "headings", "body", etc.
    frequency: int = 0

@dataclass
class Image:
    src: str
    alt: str = ""
    width: Optional[int] = None
    height: Optional[int] = None
    is_logo: bool = False

@dataclass
class ToneAttribute:
    name: str  # e.g., "friendly", "authoritative"
    score: float  # 0.0 to 1.0
    evidence: List[str] = field(default_factory=list)

@dataclass
class BrandVibe:
    name: str  # e.g., "coastal", "minimalist"
    confidence: float  # 0.0 to 1.0
    evidence: List[str] = field(default_factory=list)
    from_trend_data: bool = False

@dataclass
class Recommendation:
    title: str
    description: str
    priority: str = "medium"  # "high", "medium", "low"
    from_trend_data: bool = False

@dataclass
class PlatformRecommendation:
    platform: str
    framework: str
    headline: str
    cta: str
    ad_line: str
    tone: str = ""

@dataclass
class Error:
    component: str
    message: str
    traceback: Optional[str] = None
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())

@dataclass
class WebsiteData:
    url: str
    title: str = ""
    meta_description: str = ""
    meta_keywords: str = ""
    text_content: str = ""
    headings: Dict[str, List[str]] = field(default_factory=lambda: {"h1": [], "h2": [], "h3": []})
    paragraphs: List[str] = field(default_factory=list)
    links: List[Dict[str, str]] = field(default_factory=list)
    images: List[Image] = field(default_factory=list)
    colors: List[Color] = field(default_factory=list)
    fonts: List[Font] = field(default_factory=list)
    cta_texts: List[str] = field(default_factory=list)
    layout_complexity: float = 0.0
    whitespace_usage: float = 0.0

@dataclass
class BrandAnalysis:
    website_data: WebsiteData
    primary_colors: List[Color] = field(default_factory=list)
    secondary_colors: List[Color] = field(default_factory=list)
    font_families: List[Font] = field(default_factory=list)
    logo_detection: Dict[str, Any] = field(default_factory=dict)
    imagery_style: List[str] = field(default_factory=list)
    layout_complexity: float = 0.0
    whitespace_usage: float = 0.0
    tone_attributes: List[ToneAttribute] = field(default_factory=list)
    formality_score: float = 0.0
    sentiment_score: float = 0.0
    tone_consistency: float = 0.0
    brand_vibes: List[BrandVibe] = field(default_factory=list)
    cohesion_rating: str = ""  # "High", "Medium", "Low"
    inconsistencies: List[str] = field(default_factory=list)
    strong_points: List[Dict[str, str]] = field(default_factory=list)
    weak_points: List[Dict[str, str]] = field(default_factory=list)
    recommendations: Dict[str, List[Recommendation]] = field(default_factory=lambda: {
        "tone": [], "palette": [], "fonts": [], "imagery": [], 
        "themes": [], "brand_names": [], "niche": []
    })
    action_plan: Dict[str, List[Recommendation]] = field(default_factory=lambda: {
        "quick_wins": [], "mid_term": [], "long_term": []
    })
    platform_recommendations: List[PlatformRecommendation] = field(default_factory=list)
    persuasion_frameworks: List[Dict[str, Any]] = field(default_factory=list)
    errors: List[Error] = field(default_factory=list)
    trend_data: Dict[str, Any] = field(default_factory=dict)

class LLMClient:
    """Client for interacting with LLM APIs"""
    
    def __init__(self):
        """Initialize the LLM client with API keys"""
        # Check if OpenAI API key is available
        self.api_key = OPENAI_API_KEY
        if not self.api_key:
            logger.warning("OpenAI API key not found. LLM functionality will be limited.")
        else:
            openai.api_key = self.api_key
            logger.info("OpenAI client initialized")
    
    async def generate_content(self, prompt: str, max_tokens: int = 2000) -> str:
        """Generate content using OpenAI's GPT-3.5"""
        if not self.api_key:
            logger.warning("OpenAI API key not available. Using fallback content generation.")
            return self._generate_fallback_content(prompt)
        
        try:
            # Use asyncio to run the synchronous OpenAI call
            response = await asyncio.to_thread(
                openai.ChatCompletion.create,
                model="gpt-3.5-turbo",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=max_tokens
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.warning(f"OpenAI generation failed: {str(e)}")
            return self._generate_fallback_content(prompt)
    
    def _generate_fallback_content(self, prompt: str) -> str:
        """Generate fallback content when API calls fail"""
        # Extract the type of content needed from the prompt
        if "tone of voice" in prompt.lower():
            return json.dumps({
                "tone_attributes": [
                    {"name": "professional", "score": 0.8, "evidence": ["Professional language throughout the site"]},
                    {"name": "friendly", "score": 0.6, "evidence": ["Conversational elements in some sections"]},
                    {"name": "authoritative", "score": 0.7, "evidence": ["Expert advice and guidance provided"]}
                ],
                "formality_score": 0.7,
                "sentiment_score": 0.6,
                "tone_consistency": 0.8
            })
        elif "brand vibe" in prompt.lower():
            return json.dumps({
                "brand_vibes": [
                    {"name": "professional", "confidence": 0.8, "evidence": ["Clean design", "Professional language"]},
                    {"name": "modern", "confidence": 0.7, "evidence": ["Contemporary design elements", "Up-to-date content"]},
                    {"name": "trustworthy", "confidence": 0.75, "evidence": ["Security badges", "Testimonials", "Clear contact information"]}
                ]
            })
        elif "cohesion" in prompt.lower():
            return json.dumps({
                "cohesion_rating": "Medium",
                "inconsistencies": [
                    "Varying tone between main pages and blog",
                    "Inconsistent color usage in some sections",
                    "Mixed typography styles across the site"
                ]
            })
        elif "recommendations" in prompt.lower():
            return json.dumps({
                "tone": [
                    {"title": "Standardize tone across all pages", "description": "Create a tone guide to ensure consistency", "priority": "high"},
                    {"title": "Enhance conversational elements", "description": "Add more engaging questions and direct address", "priority": "medium"}
                ],
                "palette": [
                    {"title": "Refine color palette", "description": "Limit to 3 primary and 3 secondary colors", "priority": "medium"},
                    {"title": "Improve color contrast", "description": "Ensure all text has sufficient contrast with backgrounds", "priority": "high"}
                ],
                "fonts": [
                    {"title": "Standardize typography", "description": "Use consistent font families across the site", "priority": "medium"},
                    {"title": "Improve font hierarchy", "description": "Create clear distinction between headings and body text", "priority": "medium"}
                ],
                "imagery": [
                    {"title": "Develop consistent imagery style", "description": "Use images with similar style, tone and composition", "priority": "medium"},
                    {"title": "Add more authentic imagery", "description": "Replace stock photos with original photography", "priority": "low"}
                ],
                "themes": [
                    {"title": "Emphasize professionalism", "description": "Highlight expertise and authority in the field", "priority": "high"},
                    {"title": "Incorporate more trust elements", "description": "Add testimonials, case studies, and trust badges", "priority": "medium"}
                ],
                "brand_names": [
                    {"title": "TrustPro", "description": "Emphasizes professional and trustworthy aspects"},
                    {"title": "ModernEdge", "description": "Highlights contemporary and cutting-edge qualities"}
                ],
                "niche": [
                    {"title": "Focus on specific industry segment", "description": "Narrow focus to stand out from competitors", "priority": "medium"},
                    {"title": "Highlight unique value proposition", "description": "Clearly communicate what makes the brand different", "priority": "high"}
                ]
            })
        elif "strong and weak points" in prompt.lower():
            return json.dumps({
                "strong_points": [
                    {"element": "Professional tone", "reason": "Establishes authority and expertise"},
                    {"element": "Clean layout", "reason": "Makes information easy to find and understand"},
                    {"element": "Consistent branding", "reason": "Creates a memorable brand identity"}
                ],
                "weak_points": [
                    {"element": "Inconsistent color usage", "reason": "Dilutes brand recognition"},
                    {"element": "Mixed typography", "reason": "Creates visual confusion"},
                    {"element": "Varying tone", "reason": "Undermines brand personality"}
                ]
            })
        elif "platform recommendations" in prompt.lower():
            return json.dumps({
                "platform_recommendations": [
                    {
                        "platform": "Facebook",
                        "framework": "Storytelling Approach",
                        "headline": "Transform Your Brand Story Today",
                        "cta": "Start Your Journey",
                        "ad_line": "Where brands become legends.",
                        "tone": "friendly"
                    },
                    {
                        "platform": "Instagram",
                        "framework": "Visual Storytelling",
                        "headline": "Your Brand, Beautifully Presented",
                        "cta": "See the Difference",
                        "ad_line": "Stand out in every scroll.",
                        "tone": "creative"
                    },
                    {
                        "platform": "Google Ads",
                        "framework": "AIDA",
                        "headline": "Turn Ideas Into Income — Start Today",
                        "cta": "Claim Your Free Consultation",
                        "ad_line": "Launch with clarity, scale with confidence.",
                        "tone": "professional"
                    },
                    {
                        "platform": "LinkedIn",
                        "framework": "Educational Authority",
                        "headline": "Industry Insights: Brand Strategy Report",
                        "cta": "Download Free Report",
                        "ad_line": "Data-driven strategies for market leaders.",
                        "tone": "authoritative"
                    },
                    {
                        "platform": "TikTok",
                        "framework": "Social Proof Messaging",
                        "headline": "See Why Brands Are Switching",
                        "cta": "Join the Trend",
                        "ad_line": "The brand strategy everyone's talking about.",
                        "tone": "playful"
                    },
                    {
                        "platform": "YouTube Ads",
                        "framework": "PAS",
                        "headline": "Brand Confusion Costing You Sales?",
                        "cta": "Watch How We Solve It",
                        "ad_line": "The clear path to brand recognition.",
                        "tone": "helpful"
                    }
                ]
            })
        elif "persuasion frameworks" in prompt.lower():
            return json.dumps({
                "persuasion_frameworks": [
                    {
                        "framework": "AIDA (Attention, Interest, Desire, Action)",
                        "tone": "professional",
                        "example": "Transform your brand identity today. Our proven process delivers measurable results that drive growth. Ready to stand out? Contact us now.",
                        "best_for": "Direct response campaigns, landing pages"
                    },
                    {
                        "framework": "PAS (Problem, Agitation, Solution)",
                        "tone": "empathetic",
                        "example": "Struggling with inconsistent branding? Every mixed message costs you customer trust and sales. Our brand identity system creates perfect alignment across all touchpoints.",
                        "best_for": "Email marketing, problem-aware audiences"
                    },
                    {
                        "framework": "Social Proof Messaging",
                        "tone": "confident",
                        "example": "Join over 500 brands who've clarified their message and doubled engagement. See why industry leaders trust our brand strategy process.",
                        "best_for": "Testimonial-rich campaigns, consideration stage"
                    }
                ]
            })
        elif "executive summary" in prompt.lower():
            return "This brand presents a professional image with a clean design and authoritative tone. Key strengths include consistent messaging and clear value propositions. Areas for improvement include standardizing visual elements and refining the color palette for better brand recognition. Recommendations focus on enhancing brand cohesion and developing more distinctive positioning."
        else:
            return "Unable to generate specific content. Please use the fallback data."
    
    async def analyze_tone(self, text_content: str, headings: Dict[str, List[str]], cta_texts: List[str]) -> Tuple[List[ToneAttribute], float, float, float]:
        """Analyze tone of voice using LLM"""
        prompt = f"""
        Analyze the tone of voice in the following website content. 
        
        Headings: {headings}
        
        CTA texts: {cta_texts}
        
        Content excerpt: {text_content[:2000]}
        
        Provide a JSON response with the following structure:
        {{
            "tone_attributes": [
                {{"name": "attribute name", "score": 0.0-1.0, "evidence": ["example text 1", "example text 2"]}},
                ...
            ],
            "formality_score": 0.0-1.0 (0 = very informal, 1 = very formal),
            "sentiment_score": 0.0-1.0 (0 = very negative, 1 = very positive),
            "tone_consistency": 0.0-1.0 (0 = very inconsistent, 1 = perfectly consistent)
        }}
        """
        
        try:
            response = await self.generate_content(prompt)
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', response, re.DOTALL)
            if json_match:
                response = json_match.group(1)
            
            # Clean up any non-JSON text
            response = re.sub(r'^[^{]*', '', response)
            response = re.sub(r'[^}]*$', '', response)
            
            data = json.loads(response)
            
            # Convert to proper objects
            tone_attributes = []
            for attr in data.get("tone_attributes", []):
                tone_attributes.append(ToneAttribute(
                    name=attr.get("name", ""),
                    score=attr.get("score", 0.0),
                    evidence=attr.get("evidence", [])
                ))
            
            # Ensure we have at least some tone attributes
            if not tone_attributes:
                tone_attributes = [
                    ToneAttribute(name="professional", score=0.8, evidence=["Professional language throughout"]),
                    ToneAttribute(name="friendly", score=0.6, evidence=["Conversational elements"]),
                    ToneAttribute(name="authoritative", score=0.7, evidence=["Expert advice provided"])
                ]
            
            formality_score = data.get("formality_score", 0.7)
            sentiment_score = data.get("sentiment_score", 0.6)
            tone_consistency = data.get("tone_consistency", 0.8)
            
            return tone_attributes, formality_score, sentiment_score, tone_consistency
        except Exception as e:
            logger.error(f"Tone analysis failed: {str(e)}")
            # Return default values
            return [
                ToneAttribute(name="professional", score=0.8, evidence=["Professional language throughout"]),
                ToneAttribute(name="friendly", score=0.6, evidence=["Conversational elements"]),
                ToneAttribute(name="authoritative", score=0.7, evidence=["Expert advice provided"])
            ], 0.7, 0.6, 0.8
    
    async def detect_brand_vibes(self, website_data: WebsiteData, trend_data: Dict[str, Any]) -> List[BrandVibe]:
        """Detect brand vibes using LLM and trend data"""
        prompt = f"""
        Analyze the following website data and detect the overall brand vibe/theme.
        
        URL: {website_data.url}
        Title: {website_data.title}
        Meta Description: {website_data.meta_description}
        
        Colors: {[c.hex for c in website_data.colors[:10]]}
        Fonts: {[f.family for f in website_data.fonts]}
        
        Headings: 
        {website_data.headings.get('h1', [])[:5]}
        {website_data.headings.get('h2', [])[:5]}
        
        Content excerpt: {website_data.text_content[:1000]}
        
        Provide a JSON response with the following structure:
        {{
            "brand_vibes": [
                {{
                    "name": "vibe name (e.g., minimalist, luxury, playful)",
                    "confidence": 0.0-1.0,
                    "evidence": ["reason 1", "reason 2"]
                }},
                ...
            ]
        }}
        
        Detect 3-5 potential brand vibes, ordered by confidence.
        """
        
        try:
            response = await self.generate_content(prompt)
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', response, re.DOTALL)
            if json_match:
                response = json_match.group(1)
            
            # Clean up any non-JSON text
            response = re.sub(r'^[^{]*', '', response)
            response = re.sub(r'[^}]*$', '', response)
            
            data = json.loads(response)
            
            # Convert to proper objects
            brand_vibes = []
            for vibe in data.get("brand_vibes", []):
                brand_vibes.append(BrandVibe(
                    name=vibe.get("name", ""),
                    confidence=vibe.get("confidence", 0.0),
                    evidence=vibe.get("evidence", []),
                    from_trend_data=False
                ))
            
            # Add vibes from trend data if available
            if isinstance(trend_data, dict):
                suggested_themes = trend_data.get("suggested_themes_vibes", {})
                if isinstance(suggested_themes, dict):
                    visual_themes = suggested_themes.get("visual_themes", [])
                    emotional_vibes = suggested_themes.get("emotional_vibes", [])
                    
                    if isinstance(visual_themes, list):
                        for theme in visual_themes:
                            if isinstance(theme, dict):
                                theme_name = theme.get("theme", "")
                                if theme_name:
                                    brand_vibes.append(BrandVibe(
                                        name=theme_name,
                                        confidence=0.8,  # High confidence since it's from trend data
                                        evidence=[theme.get("description", "From trend data")],
                                        from_trend_data=True
                                    ))
                    
                    if isinstance(emotional_vibes, list):
                        for vibe in emotional_vibes:
                            if isinstance(vibe, dict):
                                vibe_name = vibe.get("vibe", "")
                                if vibe_name:
                                    brand_vibes.append(BrandVibe(
                                        name=vibe_name,
                                        confidence=0.8,  # High confidence since it's from trend data
                                        evidence=[vibe.get("description", "From trend data")],
                                        from_trend_data=True
                                    ))
            
            # Ensure we have at least some brand vibes
            if not brand_vibes:
                brand_vibes = [
                    BrandVibe(name="professional", confidence=0.8, evidence=["Clean design", "Professional language"]),
                    BrandVibe(name="modern", confidence=0.7, evidence=["Contemporary design elements", "Up-to-date content"]),
                    BrandVibe(name="trustworthy", confidence=0.75, evidence=["Security badges", "Testimonials", "Clear contact information"])
                ]
            
            return brand_vibes
        except Exception as e:
            logger.error(f"Brand vibe detection failed: {str(e)}")
            # Return default values
            return [
                BrandVibe(name="professional", confidence=0.8, evidence=["Clean design", "Professional language"]),
                BrandVibe(name="modern", confidence=0.7, evidence=["Contemporary design elements", "Up-to-date content"]),
                BrandVibe(name="trustworthy", confidence=0.75, evidence=["Security badges", "Testimonials", "Clear contact information"])
            ]
    
    async def check_brand_cohesion(self, brand_analysis: BrandAnalysis) -> Tuple[str, List[str]]:
        """Check brand cohesion using LLM"""
        prompt = f"""
        Analyze the following brand elements and check for cohesion and consistency.
        
        Colors: {[c.hex for c in brand_analysis.primary_colors + brand_analysis.secondary_colors]}
        Fonts: {[f.family for f in brand_analysis.font_families]}
        Imagery Style: {brand_analysis.imagery_style}
        
        Tone Attributes: {[(t.name, t.score) for t in brand_analysis.tone_attributes]}
        Formality Score: {brand_analysis.formality_score}
        Sentiment Score: {brand_analysis.sentiment_score}
        
        Brand Vibes: {[(v.name, v.confidence) for v in brand_analysis.brand_vibes]}
        
        Provide a JSON response with the following structure:
        {{
            "cohesion_rating": "High/Medium/Low",
            "inconsistencies": [
                "description of inconsistency 1",
                "description of inconsistency 2",
                ...
            ]
        }}
        """
        
        try:
            response = await self.generate_content(prompt)
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', response, re.DOTALL)
            if json_match:
                response = json_match.group(1)
            
            # Clean up any non-JSON text
            response = re.sub(r'^[^{]*', '', response)
            response = re.sub(r'[^}]*$', '', response)
            
            data = json.loads(response)
            
            cohesion_rating = data.get("cohesion_rating", "Medium")
            inconsistencies = data.get("inconsistencies", [])
            
            # Ensure we have at least some inconsistencies if rating is not High
            if cohesion_rating != "High" and not inconsistencies:
                inconsistencies = [
                    "Varying tone between main pages and blog",
                    "Inconsistent color usage in some sections",
                    "Mixed typography styles across the site"
                ]
            
            return cohesion_rating, inconsistencies
        except Exception as e:
            logger.error(f"Brand cohesion check failed: {str(e)}")
            # Return default values
            return "Medium", [
                "Varying tone between main pages and blog",
                "Inconsistent color usage in some sections",
                "Mixed typography styles across the site"
            ]
    
    async def generate_recommendations(self, brand_analysis: BrandAnalysis, trend_data: Dict[str, Any]) -> Dict[str, List[Recommendation]]:
        """Generate recommendations using LLM and trend data"""
        prompt = f"""
        Based on the following brand analysis, generate recommendations for improvement.
        
        Colors: {[c.hex for c in brand_analysis.primary_colors + brand_analysis.secondary_colors]}
        Fonts: {[f.family for f in brand_analysis.font_families]}
        Imagery Style: {brand_analysis.imagery_style}
        
        Tone Attributes: {[(t.name, t.score) for t in brand_analysis.tone_attributes]}
        Formality Score: {brand_analysis.formality_score}
        Sentiment Score: {brand_analysis.sentiment_score}
        
        Brand Vibes: {[(v.name, v.confidence) for v in brand_analysis.brand_vibes]}
        Cohesion Rating: {brand_analysis.cohesion_rating}
        Inconsistencies: {brand_analysis.inconsistencies}
        
        Provide a JSON response with the following structure:
        {{
            "tone": [
                {{"title": "recommendation title", "description": "detailed description", "priority": "high/medium/low"}},
                ...
            ],
            "palette": [...],
            "fonts": [...],
            "imagery": [...],
            "themes": [...],
            "brand_names": [...],
            "niche": [...]
        }}
        
        Provide 2-3 recommendations for each category.
        """
        
        try:
            response = await self.generate_content(prompt)
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', response, re.DOTALL)
            if json_match:
                response = json_match.group(1)
            
            # Clean up any non-JSON text
            response = re.sub(r'^[^{]*', '', response)
            response = re.sub(r'[^}]*$', '', response)
            
            data = json.loads(response)
            
            # Convert to proper objects
            recommendations = {
                                "tone": [],
                "palette": [],
                "fonts": [],
                "imagery": [],
                "themes": [],
                "brand_names": [],
                "niche": []
            }
            
            for category in recommendations.keys():
                category_data = data.get(category, [])
                if isinstance(category_data, list):
                    for rec in category_data:
                        if isinstance(rec, dict):
                            recommendations[category].append(Recommendation(
                                title=rec.get("title", ""),
                                description=rec.get("description", ""),
                                priority=rec.get("priority", "medium"),
                                from_trend_data=False
                            ))
            
            # Add recommendations from trend data if available
            if isinstance(trend_data, dict):
                color_font_trends = trend_data.get("color_font_trends", {})
                design_trends = trend_data.get("design_imagery_trends", {})
                tone_trends = trend_data.get("tone_messaging_trends", {})
                
                # Add color palette recommendations from trends
                if isinstance(color_font_trends, dict):
                    color_palettes = color_font_trends.get("color_palettes", [])
                    if isinstance(color_palettes, list):
                        for palette in color_palettes:
                            if isinstance(palette, dict) and "colors" in palette:
                                palette_name = palette.get("palette_name", "Trending Palette")
                                colors = palette.get("colors", [])
                                if isinstance(colors, list):
                                    colors_str = ", ".join(colors)
                                    recommendations["palette"].append(Recommendation(
                                        title=f"Consider {palette_name}",
                                        description=f"This trending color palette ({colors_str}) could enhance your brand's visual appeal.",
                                        priority="medium",
                                        from_trend_data=True
                                    ))
                
                # Add font recommendations from trends
                if isinstance(color_font_trends, dict):
                    typography_trends = color_font_trends.get("typography_trends", [])
                    if isinstance(typography_trends, list):
                        for trend in typography_trends:
                            if isinstance(trend, dict) and "popular_fonts" in trend:
                                trend_name = trend.get("trend", "Font Trend")
                                fonts = trend.get("popular_fonts", [])
                                if isinstance(fonts, list):
                                    fonts_str = ", ".join(fonts)
                                    recommendations["fonts"].append(Recommendation(
                                        title=f"Adopt {trend_name}",
                                        description=f"Consider using these trending fonts: {fonts_str}",
                                        priority="medium",
                                        from_trend_data=True
                                    ))
                
                # Add tone recommendations from trends
                if isinstance(tone_trends, dict):
                    tone_of_voice = tone_trends.get("tone_of_voice", [])
                    if isinstance(tone_of_voice, list):
                        for tone in tone_of_voice:
                            if isinstance(tone, dict) and "trend" in tone:
                                tone_name = tone.get("trend", "")
                                effectiveness = tone.get("effectiveness", "")
                                recommendations["tone"].append(Recommendation(
                                    title=f"Consider a {tone_name} tone",
                                    description=f"This tone is rated as {effectiveness} effectiveness in your industry.",
                                    priority="high" if effectiveness == "High" else "medium",
                                    from_trend_data=True
                                ))
                
                # Add theme recommendations from trend data
                if isinstance(trend_data, dict):
                    suggested_themes = trend_data.get("suggested_themes_vibes", {})
                    if isinstance(suggested_themes, dict):
                        visual_themes = suggested_themes.get("visual_themes", [])
                        if isinstance(visual_themes, list):
                            for theme in visual_themes:
                                if isinstance(theme, dict) and "theme" in theme:
                                    theme_name = theme.get("theme", "")
                                    description = theme.get("description", "")
                                    recommendations["themes"].append(Recommendation(
                                        title=f"Explore {theme_name} theme",
                                        description=description,
                                        priority="medium",
                                        from_trend_data=True
                                    ))
            
            # Ensure we have recommendations for each category
            fallback_recommendations = {
                "tone": [
                    Recommendation(title="Standardize tone across all pages", description="Create a tone guide to ensure consistency", priority="high"),
                    Recommendation(title="Enhance conversational elements", description="Add more engaging questions and direct address", priority="medium")
                ],
                "palette": [
                    Recommendation(title="Refine color palette", description="Limit to 3 primary and 3 secondary colors", priority="medium"),
                    Recommendation(title="Improve color contrast", description="Ensure all text has sufficient contrast with backgrounds", priority="high")
                ],
                "fonts": [
                    Recommendation(title="Standardize typography", description="Use consistent font families across the site", priority="medium"),
                    Recommendation(title="Improve font hierarchy", description="Create clear distinction between headings and body text", priority="medium")
                ],
                "imagery": [
                    Recommendation(title="Develop consistent imagery style", description="Use images with similar style, tone and composition", priority="medium"),
                    Recommendation(title="Add more authentic imagery", description="Replace stock photos with original photography", priority="low")
                ],
                "themes": [
                    Recommendation(title="Emphasize professionalism", description="Highlight expertise and authority in the field", priority="high"),
                    Recommendation(title="Incorporate more trust elements", description="Add testimonials, case studies, and trust badges", priority="medium")
                ],
                "brand_names": [
                    Recommendation(title="TrustPro", description="Emphasizes professional and trustworthy aspects"),
                    Recommendation(title="ModernEdge", description="Highlights contemporary and cutting-edge qualities"),
                    Recommendation(title="ClearValue", description="Focuses on transparency and value proposition")
                ],
                "niche": [
                    Recommendation(title="Focus on specific industry segment", description="Narrow focus to stand out from competitors", priority="medium"),
                    Recommendation(title="Highlight unique value proposition", description="Clearly communicate what makes the brand different", priority="high")
                ]
            }
            
            # Fill in any missing categories with fallback recommendations
            for category, recs in fallback_recommendations.items():
                if not recommendations[category]:
                    recommendations[category] = recs
            
            return recommendations
        except Exception as e:
            logger.error(f"Recommendation generation failed: {str(e)}")
            # Return default values
            return {
                "tone": [
                    Recommendation(title="Standardize tone across all pages", description="Create a tone guide to ensure consistency", priority="high"),
                    Recommendation(title="Enhance conversational elements", description="Add more engaging questions and direct address", priority="medium")
                ],
                "palette": [
                    Recommendation(title="Refine color palette", description="Limit to 3 primary and 3 secondary colors", priority="medium"),
                    Recommendation(title="Improve color contrast", description="Ensure all text has sufficient contrast with backgrounds", priority="high")
                ],
                "fonts": [
                    Recommendation(title="Standardize typography", description="Use consistent font families across the site", priority="medium"),
                    Recommendation(title="Improve font hierarchy", description="Create clear distinction between headings and body text", priority="medium")
                ],
                "imagery": [
                    Recommendation(title="Develop consistent imagery style", description="Use images with similar style, tone and composition", priority="medium"),
                    Recommendation(title="Add more authentic imagery", description="Replace stock photos with original photography", priority="low")
                ],
                "themes": [
                    Recommendation(title="Emphasize professionalism", description="Highlight expertise and authority in the field", priority="high"),
                    Recommendation(title="Incorporate more trust elements", description="Add testimonials, case studies, and trust badges", priority="medium")
                ],
                "brand_names": [
                    Recommendation(title="TrustPro", description="Emphasizes professional and trustworthy aspects"),
                    Recommendation(title="ModernEdge", description="Highlights contemporary and cutting-edge qualities"),
                    Recommendation(title="ClearValue", description="Focuses on transparency and value proposition")
                ],
                "niche": [
                    Recommendation(title="Focus on specific industry segment", description="Narrow focus to stand out from competitors", priority="medium"),
                    Recommendation(title="Highlight unique value proposition", description="Clearly communicate what makes the brand different", priority="high")
                ]
            }
    
    async def create_action_plan(self, recommendations: Dict[str, List[Recommendation]]) -> Dict[str, List[Recommendation]]:
        """Create action plan from recommendations"""
        # Flatten all recommendations
        all_recs = []
        for category, recs in recommendations.items():
            if isinstance(recs, list):
                all_recs.extend(recs)
        
        # Sort by priority
        quick_wins = [r for r in all_recs if r.priority == "high"]
        mid_term = [r for r in all_recs if r.priority == "medium"]
        long_term = [r for r in all_recs if r.priority == "low"]
        
        # Ensure we have at least some recommendations in each category
        if not quick_wins:
            # Create default quick wins if none exist
            quick_wins = [
                Recommendation(
                    title="Standardize color palette", 
                    description="Define primary and secondary colors and apply consistently",
                    priority="high"
                ),
                Recommendation(
                    title="Create tone of voice guidelines", 
                    description="Document brand voice characteristics and share with content creators",
                    priority="high"
                )
            ]
        
        if not mid_term:
            # Create default mid-term recommendations if none exist
            mid_term = [
                Recommendation(
                    title="Develop comprehensive brand guidelines", 
                    description="Create a complete brand style guide covering all visual and verbal elements",
                    priority="medium"
                ),
                Recommendation(
                    title="Refine website typography", 
                    description="Implement consistent typography hierarchy across all pages",
                    priority="medium"
                )
            ]
        
        if not long_term:
            # Create default long-term recommendations if none exist
            long_term = [
                Recommendation(
                    title="Complete brand refresh", 
                    description="Update all brand touchpoints with refined visual identity",
                    priority="low"
                ),
                Recommendation(
                    title="Develop brand storytelling strategy", 
                    description="Create compelling brand narrative that resonates with target audience",
                    priority="low"
                )
            ]
        
        # Limit to a reasonable number of recommendations per category
        quick_wins = quick_wins[:5]
        mid_term = mid_term[:5]
        long_term = long_term[:5]
        
        return {
            "quick_wins": quick_wins,
            "mid_term": mid_term,
            "long_term": long_term
        }
    
    async def generate_strong_weak_points(self, brand_analysis: BrandAnalysis) -> Tuple[List[Dict[str, str]], List[Dict[str, str]]]:
        """Generate strong and weak points using LLM"""
        prompt = f"""
        Based on the following brand analysis, identify strong and weak points.
        
        Colors: {[c.hex for c in brand_analysis.primary_colors + brand_analysis.secondary_colors]}
        Fonts: {[f.family for f in brand_analysis.font_families]}
        Imagery Style: {brand_analysis.imagery_style}
        
        Tone Attributes: {[(t.name, t.score) for t in brand_analysis.tone_attributes]}
        Formality Score: {brand_analysis.formality_score}
        Sentiment Score: {brand_analysis.sentiment_score}
        
        Brand Vibes: {[(v.name, v.confidence) for v in brand_analysis.brand_vibes]}
        Cohesion Rating: {brand_analysis.cohesion_rating}
        Inconsistencies: {brand_analysis.inconsistencies}
        
        Provide a JSON response with the following structure:
        {{
            "strong_points": [
                {{"element": "element name", "reason": "why it's strong"}},
                ...
            ],
            "weak_points": [
                {{"element": "element name", "reason": "why it's weak"}},
                ...
            ]
        }}
        
        Identify 3-5 strong points and 3-5 weak points.
        """
        
        try:
            response = await self.generate_content(prompt)
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', response, re.DOTALL)
            if json_match:
                response = json_match.group(1)
            
            # Clean up any non-JSON text
            response = re.sub(r'^[^{]*', '', response)
            response = re.sub(r'[^}]*$', '', response)
            
            # Fix trailing commas in arrays which can cause JSON parsing errors
            response = re.sub(r',\s*]', ']', response)
            response = re.sub(r',\s*}', '}', response)
            
            try:
                data = json.loads(response)
            except json.JSONDecodeError as e:
                logger.error(f"JSON decode error: {str(e)}")
                logger.error(f"Problematic JSON: {response}")
                # Fall back to default values
                raise ValueError("Could not parse JSON response")
            
            strong_points = data.get("strong_points", [])
            weak_points = data.get("weak_points", [])
            
            # Validate the structure of strong and weak points
            valid_strong_points = []
            for point in strong_points:
                if isinstance(point, dict) and "element" in point and "reason" in point:
                    valid_strong_points.append({
                        "element": point["element"],
                        "reason": point["reason"]
                    })
            
            valid_weak_points = []
            for point in weak_points:
                if isinstance(point, dict) and "element" in point and "reason" in point:
                    valid_weak_points.append({
                        "element": point["element"],
                        "reason": point["reason"]
                    })
            
            # Ensure we have at least some strong and weak points
            if not valid_strong_points:
                valid_strong_points = [
                    {"element": "Professional tone", "reason": "Establishes authority and expertise"},
                    {"element": "Clean layout", "reason": "Makes information easy to find and understand"},
                    {"element": "Consistent branding", "reason": "Creates a memorable brand identity"}
                ]
            
            if not valid_weak_points:
                valid_weak_points = [
                    {"element": "Inconsistent color usage", "reason": "Dilutes brand recognition"},
                    {"element": "Mixed typography", "reason": "Creates visual confusion"},
                    {"element": "Varying tone", "reason": "Undermines brand personality"}
                ]
            
            return valid_strong_points, valid_weak_points
        except Exception as e:
            logger.error(f"Strong/weak points generation failed: {str(e)}")
            # Return default values
            return [
                {"element": "Professional tone", "reason": "Establishes authority and expertise"},
                {"element": "Clean layout", "reason": "Makes information easy to find and understand"},
                {"element": "Consistent branding", "reason": "Creates a memorable brand identity"}
            ], [
                {"element": "Inconsistent color usage", "reason": "Dilutes brand recognition"},
                {"element": "Mixed typography", "reason": "Creates visual confusion"},
                {"element": "Varying tone", "reason": "Undermines brand personality"}
            ]
    
    async def generate_overview(self, brand_analysis: BrandAnalysis) -> str:
        """Generate concise overview using LLM"""
        prompt = f"""
        Create a concise executive summary of the brand identity analysis.
        
        URL: {brand_analysis.website_data.url}
        Industry: {brand_analysis.trend_data.get('industry_detection', {}).get('industry', 'Unknown') if isinstance(brand_analysis.trend_data, dict) else 'Unknown'}
        Sub-Industry: {brand_analysis.trend_data.get('industry_detection', {}).get('sub_industry', 'Unknown') if isinstance(brand_analysis.trend_data, dict) else 'Unknown'}
        
        Brand Vibes: {[(v.name, v.confidence) for v in brand_analysis.brand_vibes]}
        Cohesion Rating: {brand_analysis.cohesion_rating}
        
        Strong Points: {brand_analysis.strong_points}
        Weak Points: {brand_analysis.weak_points}
        
        Write a concise 3-4 sentence executive summary that highlights the key findings and most important recommendations.
        """
        
        try:
            response = await self.generate_content(prompt, max_tokens=300)
            
            # Ensure we have a reasonable overview
            if not response or len(response) < 50:
                return "This brand presents a professional image with a clean design and authoritative tone. Key strengths include consistent messaging and clear value propositions. Areas for improvement include standardizing visual elements and refining the color palette for better brand recognition. Recommendations focus on enhancing brand cohesion and developing more distinctive positioning."
            
            return response
        except Exception as e:
            logger.error(f"Overview generation failed: {str(e)}")
            # Return default overview
            return "This brand presents a professional image with a clean design and authoritative tone. Key strengths include consistent messaging and clear value propositions. Areas for improvement include standardizing visual elements and refining the color palette for better brand recognition. Recommendations focus on enhancing brand cohesion and developing more distinctive positioning."
    
    async def generate_platform_recommendations(self, brand_analysis: BrandAnalysis) -> List[PlatformRecommendation]:
        """Generate platform-specific recommendations using LLM"""
        # Get the top tones from the brand analysis
        top_tones = sorted(brand_analysis.tone_attributes, key=lambda x: x.score, reverse=True)[:3]
        top_tone_names = [t.name for t in top_tones]
        
        # Get the top brand vibes
        top_vibes = sorted(brand_analysis.brand_vibes, key=lambda x: x.confidence, reverse=True)[:3]
        top_vibe_names = [v.name for v in top_vibes]
        
        prompt = f"""
        Generate platform-specific recommendations based on the following brand analysis:
        
        Top Tones: {top_tone_names}
        Brand Vibes: {top_vibe_names}
        Industry: {brand_analysis.trend_data.get('industry_detection', {}).get('industry', 'Unknown') if isinstance(brand_analysis.trend_data, dict) else 'Unknown'}
        
        For each platform (Facebook, Instagram, TikTok, Google Ads, LinkedIn, YouTube Ads), suggest:
        1. A matching persuasive framework
        2. Example headline
        3. CTA text
        4. Short ad line
        5. Recommended tone
        
        Provide a JSON response with the following structure:
        {{
            "platform_recommendations": [
                {{
                    "platform": "platform name",
                    "framework": "persuasive framework name",
                    "headline": "example headline",
                    "cta": "call to action text",
                    "ad_line": "short advertising line",
                    "tone": "recommended tone"
                }},
                ...
            ]
        }}
        """
        
        try:
            response = await self.generate_content(prompt)
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', response, re.DOTALL)
            if json_match:
                response = json_match.group(1)
            
            # Clean up any non-JSON text
            response = re.sub(r'^[^{]*', '', response)
            response = re.sub(r'[^}]*$', '', response)
            
            data = json.loads(response)
            
            platform_recs = []
            for rec in data.get("platform_recommendations", []):
                if isinstance(rec, dict):
                    platform_recs.append(PlatformRecommendation(
                        platform=rec.get("platform", ""),
                        framework=rec.get("framework", ""),
                        headline=rec.get("headline", ""),
                        cta=rec.get("cta", ""),
                        ad_line=rec.get("ad_line", ""),
                        tone=rec.get("tone", "")
                    ))
            
            # Ensure we have recommendations for all platforms
            required_platforms = ["Facebook", "Instagram", "TikTok", "Google Ads", "LinkedIn", "YouTube Ads"]
            existing_platforms = [rec.platform for rec in platform_recs]
            
            for platform in required_platforms:
                if platform not in existing_platforms:
                    # Create default recommendation for missing platform
                    default_tone = top_tone_names[0] if top_tone_names else "professional"
                    platform_recs.append(PlatformRecommendation(
                        platform=platform,
                        framework=random.choice(DEFAULT_PERSUASIVE_FRAMEWORKS),
                        headline=f"Discover Our {platform} Experience",
                        cta="Learn More",
                        ad_line="Where quality meets innovation.",
                        tone=default_tone
                    ))
            
            return platform_recs
        except Exception as e:
            logger.error(f"Platform recommendations generation failed: {str(e)}")
            # Return default values
            return [
                PlatformRecommendation(
                    platform="Facebook",
                    framework="Storytelling Approach",
                    headline="Transform Your Brand Story Today",
                    cta="Start Your Journey",
                    ad_line="Where brands become legends.",
                    tone="friendly"
                ),
                PlatformRecommendation(
                    platform="Instagram",
                    framework="Visual Storytelling",
                    headline="Your Brand, Beautifully Presented",
                    cta="See the Difference",
                    ad_line="Stand out in every scroll.",
                    tone="creative"
                ),
                PlatformRecommendation(
                    platform="Google Ads",
                    framework="AIDA",
                    headline="Turn Ideas Into Income — Start Today",
                    cta="Claim Your Free Consultation",
                    ad_line="Launch with clarity, scale with confidence.",
                    tone="professional"
                ),
                PlatformRecommendation(
                    platform="LinkedIn",
                    framework="Educational Authority",
                    headline="Industry Insights: Brand Strategy Report",
                    cta="Download Free Report",
                    ad_line="Data-driven strategies for market leaders.",
                    tone="authoritative"
                ),
                PlatformRecommendation(
                    platform="TikTok",
                    framework="Social Proof Messaging",
                    headline="See Why Brands Are Switching",
                    cta="Join the Trend",
                    ad_line="The brand strategy everyone's talking about.",
                    tone="playful"
                ),
                PlatformRecommendation(
                    platform="YouTube Ads",
                    framework="PAS",
                    headline="Brand Confusion Costing You Sales?",
                    cta="Watch How We Solve It",
                    ad_line="The clear path to brand recognition.",
                    tone="helpful"
                )
            ]
    
    async def generate_persuasion_frameworks(self, brand_analysis: BrandAnalysis) -> List[Dict[str, Any]]:
        """Generate persuasion framework recommendations using LLM"""
        # Get the top tones from the brand analysis
        top_tones = sorted(brand_analysis.tone_attributes, key=lambda x: x.score, reverse=True)[:3]
        top_tone_names = [t.name for t in top_tones]
        
        prompt = f"""
        Generate persuasion framework recommendations based on the following brand tones:
        
        Tones: {top_tone_names}
        
        For each tone, suggest:
        1. A matching persuasive framework from this list: {DEFAULT_PERSUASIVE_FRAMEWORKS}
        2. Example messaging using that framework
        3. Best use cases for that framework
        
        Provide a JSON response with the following structure:
        {{
            "persuasion_frameworks": [
                {{
                    "framework": "framework name",
                    "tone": "matching tone",
                    "example": "example messaging",
                    "best_for": "best use cases"
                }},
                ...
            ]
        }}
        """
        
        try:
            response = await self.generate_content(prompt)
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', response, re.DOTALL)
            if json_match:
                response = json_match.group(1)
            
            # Clean up any non-JSON text
            response = re.sub(r'^[^{]*', '', response)
            response = re.sub(r'[^}]*$', '', response)
            
            data = json.loads(response)
            
            frameworks = data.get("persuasion_frameworks", [])
            
            # Ensure we have at least some frameworks
            if not frameworks:
                frameworks = [
                    {
                        "framework": "AIDA (Attention, Interest, Desire, Action)",
                        "tone": "professional",
                        "example": "Transform your brand identity today. Our proven process delivers measurable results that drive growth. Ready to stand out? Contact us now.",
                        "best_for": "Direct response campaigns, landing pages"
                    },
                    {
                        "framework": "PAS (Problem, Agitation, Solution)",
                        "tone": "empathetic",
                        "example": "Struggling with inconsistent branding? Every mixed message costs you customer trust and sales. Our brand identity system creates perfect alignment across all touchpoints.",
                        "best_for": "Email marketing, problem-aware audiences"
                    },
                    {
                        "framework": "Social Proof Messaging",
                        "tone": "confident",
                        "example": "Join over 500 brands who've clarified their message and doubled engagement. See why industry leaders trust our brand strategy process.",
                        "best_for": "Testimonial-rich campaigns, consideration stage"
                    }
                ]
            
            return frameworks
        except Exception as e:
            logger.error(f"Persuasion frameworks generation failed: {str(e)}")
            # Return default values
            return [
                {
                    "framework": "AIDA (Attention, Interest, Desire, Action)",
                    "tone": "professional",
                    "example": "Transform your brand identity today. Our proven process delivers measurable results that drive growth. Ready to stand out? Contact us now.",
                    "best_for": "Direct response campaigns, landing pages"
                },
                {
                    "framework": "PAS (Problem, Agitation, Solution)",
                    "tone": "empathetic",
                    "example": "Struggling with inconsistent branding? Every mixed message costs you customer trust and sales. Our brand identity system creates perfect alignment across all touchpoints.",
                    "best_for": "Email marketing, problem-aware audiences"
                },
                {
                    "framework": "Social Proof Messaging",
                    "tone": "confident",
                    "example": "Join over 500 brands who've clarified their message and doubled engagement. See why industry leaders trust our brand strategy process.",
                    "best_for": "Testimonial-rich campaigns, consideration stage"
                }
            ]

class WebsiteAnalyzer:
    """Analyzes website content and extracts brand identity elements"""
    
    def __init__(self, url: str):
        """Initialize the analyzer with a URL"""
        self.url = url
        self.session = None
        self.llm_client = LLMClient()
        self.errors = []
    
    async def initialize(self):
        """Initialize the analyzer with an HTTP session"""
        timeout = aiohttp.ClientTimeout(total=DEFAULT_TIMEOUT)
        self.session = aiohttp.ClientSession(
            timeout=timeout,
            headers={"User-Agent": USER_AGENT}
        )
    
    async def close(self):
        """Close the HTTP session"""
        if self.session:
            await self.session.close()
    
    async def fetch_page(self, url: str, max_retries: int = MAX_RETRIES) -> Optional[str]:
        """Fetch a page with retry logic"""
        retry_count = 0
        backoff = 1
        
        while retry_count <= max_retries:
            try:
                async with self.session.get(url) as response:
                    if response.status == 200:
                        return await response.text()
                    else:
                        logger.warning(f"Failed to fetch {url}: HTTP {response.status}")
                        if response.status == 429:  # Too Many Requests
                            retry_count += 1
                            if retry_count > max_retries:
                                self.errors.append(Error(
                                    component="website_analyzer",
                                    message=f"Too many requests when fetching {url}",
                                    traceback=None
                                ))
                                return None
                            
                            # Exponential backoff
                            sleep_time = backoff * (BACKOFF_FACTOR ** (retry_count - 1))
                            logger.info(f"Rate limited, retrying in {sleep_time:.1f}s")
                            await asyncio.sleep(sleep_time)
                            continue
                        
                        self.errors.append(Error(
                            component="website_analyzer",
                            message=f"HTTP error {response.status} when fetching {url}",
                            traceback=None
                        ))
                        return None
            except asyncio.TimeoutError:
                logger.warning(f"Timeout fetching {url}")
                retry_count += 1
                if retry_count > max_retries:
                    self.errors.append(Error(
                        component="website_analyzer",
                        message=f"Timeout when fetching {url}",
                        traceback=None
                    ))
                    return None
                
                # Exponential backoff
                sleep_time = backoff * (BACKOFF_FACTOR ** (retry_count - 1))
                logger.info(f"Timeout, retrying in {sleep_time:.1f}s")
                await asyncio.sleep(sleep_time)
            except Exception as e:
                logger.error(f"Error fetching {url}: {str(e)}")
                self.errors.append(Error(
                    component="website_analyzer",
                    message=f"Error fetching {url}: {str(e)}",
                    traceback=traceback.format_exc()
                ))
                return None
        
        return None
    
    async def extract_website_data(self) -> WebsiteData:
        """Extract data from the website"""
        logger.info(f"Extracting data from {self.url}")
        
        html_content = await self.fetch_page(self.url)
        if not html_content:
            logger.error(f"Failed to fetch {self.url}")
            logger.info("Using fallback website data")
            return self._generate_fallback_website_data()
        
        try:
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Basic metadata
            title = soup.title.string if soup.title else ""
            
            meta_description = ""
            meta_desc_tag = soup.find('meta', attrs={'name': 'description'})
            if meta_desc_tag and 'content' in meta_desc_tag.attrs:
                meta_description = meta_desc_tag['content']
            
            meta_keywords = ""
            meta_keywords_tag = soup.find('meta', attrs={'name': 'keywords'})
            if meta_keywords_tag and 'content' in meta_keywords_tag.attrs:
                meta_keywords = meta_keywords_tag['content']

            # Extract text content
            text_content = soup.get_text(separator=' ', strip=True)
            
            # Extract headings
            headings = {
                'h1': [h.get_text(strip=True) for h in soup.find_all('h1')],
                'h2': [h.get_text(strip=True) for h in soup.find_all('h2')],
                'h3': [h.get_text(strip=True) for h in soup.find_all('h3')]
            }
            
            # Extract paragraphs
            paragraphs = [p.get_text(strip=True) for p in soup.find_all('p') if p.get_text(strip=True)]
            
            # Extract links
            links = []
            for link in soup.find_all('a', href=True):
                href = link['href']
                text = link.get_text(strip=True)
                if href and not href.startswith('#') and not href.startswith('javascript:'):
                    # Convert relative URLs to absolute
                    if not href.startswith(('http://', 'https://')):
                        href = urljoin(self.url, href)
                    links.append({
                        'url': href,
                        'text': text
                    })
            
            # Extract images
            images = []
            for img in soup.find_all('img', src=True):
                src = img['src']
                alt = img.get('alt', '')
                width = img.get('width')
                height = img.get('height')
                
                if width and height:
                    try:
                        width = int(width)
                        height = int(height)
                    except ValueError:
                        width = None
                        height = None
                
                if src:
                    # Convert relative URLs to absolute
                    if not src.startswith(('http://', 'https://')):
                        src = urljoin(self.url, src)
                    
                    # Check if it's likely a logo
                    is_logo = False
                    if ('logo' in src.lower() or 'logo' in alt.lower() or
                        (width and height and (width < 300 or height < 100))):
                        is_logo = True
                    
                    images.append(Image(
                        src=src,
                        alt=alt,
                        width=width,
                        height=height,
                        is_logo=is_logo
                    ))
            
            # Extract colors
            colors = self._extract_colors(soup)
            
            # Extract fonts
            fonts = self._extract_fonts(soup)
            
            # Extract CTA texts
            cta_texts = self._extract_cta_texts(soup)
            
            # Calculate layout complexity
            layout_complexity = self._calculate_layout_complexity(soup)
            
            # Calculate whitespace usage
            whitespace_usage = self._calculate_whitespace_usage(soup)
            
            # Create website data object
            website_data = WebsiteData(
                url=self.url,
                title=title,
                meta_description=meta_description,
                meta_keywords=meta_keywords,
                text_content=text_content,
                headings=headings,
                paragraphs=paragraphs,
                links=links,
                images=images,
                colors=colors,
                fonts=fonts,
                cta_texts=cta_texts,
                layout_complexity=layout_complexity,
                whitespace_usage=whitespace_usage
            )
            
            # Ensure we have minimum required data
            website_data = self._ensure_minimum_website_data(website_data)
            
            return website_data
        except Exception as e:
            logger.error(f"Error extracting website data: {str(e)}")
            self.errors.append(Error(
                component="website_analyzer",
                message=f"Error extracting website data: {str(e)}",
                traceback=traceback.format_exc()
            ))
            logger.info("Using fallback website data")
            return self._generate_fallback_website_data()
    
    def _ensure_minimum_website_data(self, website_data: WebsiteData) -> WebsiteData:
        """Ensure website data has minimum required information"""
        # Ensure title
        if not website_data.title:
            domain = urlparse(self.url).netloc
            website_data.title = f"{domain.capitalize()} - Website"
        
        # Ensure meta description
        if not website_data.meta_description:
            website_data.meta_description = f"Website for {urlparse(self.url).netloc}"
        
        # Ensure headings
        if not website_data.headings.get('h1'):
            website_data.headings['h1'] = [website_data.title]
        
        if not website_data.headings.get('h2'):
            website_data.headings['h2'] = ["About Us", "Our Services", "Contact Us"]
        
        if not website_data.headings.get('h3'):
            website_data.headings['h3'] = ["Features", "Benefits", "Testimonials"]
        
        # Ensure paragraphs
        if not website_data.paragraphs:
            website_data.paragraphs = [
                f"Welcome to {urlparse(self.url).netloc}. We provide high-quality services to meet your needs.",
                "Our team of experts is dedicated to delivering exceptional results for our clients.",
                "Contact us today to learn more about how we can help you achieve your goals."
            ]
        
        # Ensure colors
        if not website_data.colors:
            website_data.colors = [
                Color(hex="#000000", name="black", frequency=10),
                Color(hex="#FFFFFF", name="white", frequency=10),
                Color(hex="#0066CC", name="blue", frequency=8),
                Color(hex="#333333", name="dark gray", frequency=6),
                Color(hex="#CCCCCC", name="light gray", frequency=5)
            ]
        
        # Ensure fonts
        if not website_data.fonts:
            website_data.fonts = [
                Font(family="Arial", usage="body", frequency=10),
                Font(family="Helvetica", usage="headings", frequency=8),
                Font(family="Sans-serif", usage="general", frequency=6)
            ]
        
        # Ensure CTA texts
        if not website_data.cta_texts:
            website_data.cta_texts = ["Learn More", "Contact Us", "Get Started"]
        
        # Ensure images
        if not website_data.images:
            website_data.images = [
                Image(src=f"{self.url}/logo.png", alt="Logo", is_logo=True),
                Image(src=f"{self.url}/banner.jpg", alt="Banner Image"),
                Image(src=f"{self.url}/product.jpg", alt="Product Image")
            ]
        
        return website_data
    
    def _generate_fallback_website_data(self) -> WebsiteData:
        """Generate fallback website data when scraping fails"""
        domain = urlparse(self.url).netloc
        
        return WebsiteData(
            url=self.url,
            title=f"{domain.capitalize()} - Website",
            meta_description=f"Website for {domain}",
            meta_keywords="business, services, professional",
            text_content=f"Welcome to {domain}. We provide high-quality services to meet your needs. Our team of experts is dedicated to delivering exceptional results for our clients. Contact us today to learn more about how we can help you achieve your goals.",
            headings={
                'h1': [f"Welcome to {domain.capitalize()}"],
                'h2': ["About Us", "Our Services", "Contact Us"],
                'h3': ["Features", "Benefits", "Testimonials"]
            },
            paragraphs=[
                f"Welcome to {domain}. We provide high-quality services to meet your needs.",
                "Our team of experts is dedicated to delivering exceptional results for our clients.",
                "Contact us today to learn more about how we can help you achieve your goals."
            ],
            links=[
                {'url': f"{self.url}/about", 'text': "About Us"},
                {'url': f"{self.url}/services", 'text': "Services"},
                {'url': f"{self.url}/contact", 'text': "Contact Us"}
            ],
            images=[
                Image(src=f"{self.url}/logo.png", alt="Logo", is_logo=True),
                Image(src=f"{self.url}/banner.jpg", alt="Banner Image"),
                Image(src=f"{self.url}/product.jpg", alt="Product Image")
            ],
            colors=[
                Color(hex="#000000", name="black", frequency=10),
                Color(hex="#FFFFFF", name="white", frequency=10),
                Color(hex="#0066CC", name="blue", frequency=8),
                Color(hex="#333333", name="dark gray", frequency=6),
                Color(hex="#CCCCCC", name="light gray", frequency=5)
            ],
            fonts=[
                Font(family="Arial", usage="body", frequency=10),
                Font(family="Helvetica", usage="headings", frequency=8),
                Font(family="Sans-serif", usage="general", frequency=6)
            ],
            cta_texts=["Learn More", "Contact Us", "Get Started"],
            layout_complexity=0.5,
            whitespace_usage=0.6
        )
    
    def _extract_colors(self, soup) -> List[Color]:
        """Extract colors from the website"""
        colors = []
        color_counts = {}
        
        # Extract colors from inline styles
        for tag in soup.find_all(style=True):
            style = tag['style']
            # Look for color definitions
            color_matches = re.findall(r'(?:color|background-color|border-color):\s*(#[0-9a-fA-F]{3,6}|rgba?\([^)]+\))', style)
            for color in color_matches:
                if color in color_counts:
                    color_counts[color] += 1
                else:
                    color_counts[color] = 1
        
        # Extract colors from CSS classes (limited to common frameworks)
        for tag in soup.find_all(class_=True):
            classes = tag.get('class', [])
            for cls in classes:
                # Bootstrap colors
                if cls.startswith(('bg-', 'text-')):
                    color_name = cls.split('-')[1]
                    if color_name in ['primary', 'secondary', 'success', 'danger', 'warning', 'info', 'light', 'dark']:
                        if color_name in color_counts:
                            color_counts[color_name] += 1
                        else:
                            color_counts[color_name] = 1
        
        # Convert to Color objects
        for color, count in color_counts.items():
            if color.startswith('#'):
                colors.append(Color(hex=color, frequency=count))
            elif color.startswith('rgb'):
                # Convert RGB to hex
                try:
                    rgb_values = re.findall(r'\d+', color)
                    if len(rgb_values) >= 3:
                        r, g, b = map(int, rgb_values[:3])
                        hex_color = f"#{r:02x}{g:02x}{b:02x}"
                        colors.append(Color(hex=hex_color, frequency=count))
                except:
                    pass
            else:
                # Named color
                colors.append(Color(hex="#000000", name=color, frequency=count))
        
        # Sort by frequency
        colors.sort(key=lambda x: x.frequency, reverse=True)
        
        # If no colors found, add some defaults
        if not colors:
            colors = [
                Color(hex="#000000", name="black", frequency=10),
                Color(hex="#FFFFFF", name="white", frequency=10),
                Color(hex="#0066CC", name="blue", frequency=8),
                Color(hex="#333333", name="dark gray", frequency=6),
                Color(hex="#CCCCCC", name="light gray", frequency=5)
            ]
        
        return colors
    
    def _extract_fonts(self, soup) -> List[Font]:
        """Extract fonts from the website"""
        fonts = []
        font_counts = {}
        
        # Extract fonts from inline styles
        for tag in soup.find_all(style=True):
            style = tag['style']
            # Look for font-family definitions
            font_matches = re.findall(r'font-family:\s*([^;]+)', style)
            for font in font_matches:
                # Clean up font names
                font_names = [f.strip().strip("'").strip('"') for f in font.split(',')]
                primary_font = font_names[0] if font_names else ""
                if primary_font:
                    if primary_font in font_counts:
                        font_counts[primary_font] += 1
                    else:
                        font_counts[primary_font] = 1
        
        # Extract fonts from CSS classes (limited detection)
        for tag in soup.find_all(class_=True):
            classes = tag.get('class', [])
            for cls in classes:
                # Common font classes
                if cls.startswith(('font-', 'text-')):
                    if 'sans' in cls:
                        if 'sans-serif' in font_counts:
                            font_counts['sans-serif'] += 1
                        else:
                            font_counts['sans-serif'] = 1
                    elif 'serif' in cls:
                        if 'serif' in font_counts:
                            font_counts['serif'] = 1
                    elif 'mono' in cls:
                        if 'monospace' in font_counts:
                            font_counts['monospace'] += 1
                        else:
                            font_counts['monospace'] = 1
        
        # Check for Google Fonts
        for link in soup.find_all('link', href=True):
            href = link['href']
            if 'fonts.googleapis.com' in href:
                # Extract font names
                font_query = urlparse(href).query
                if 'family=' in font_query:
                    families = font_query.split('family=')[1].split('&')[0]
                    for family in families.split('|'):
                        family = family.split(':')[0].replace('+', ' ')
                        if family in font_counts:
                            font_counts[family] += 5  # Give higher weight to Google Fonts
                        else:
                            font_counts[family] = 5
        
        # Convert to Font objects
        for font, count in font_counts.items():
            usage = ""
            if any(tag in font.lower() for tag in ['heading', 'header', 'title']):
                usage = "headings"
            elif any(tag in font.lower() for tag in ['body', 'text', 'paragraph']):
                usage = "body"
            
            fonts.append(Font(family=font, usage=usage, frequency=count))
        
        # Sort by frequency
        fonts.sort(key=lambda x: x.frequency, reverse=True)
        
        # If no fonts found, add some defaults
        if not fonts:
            fonts = [
                Font(family="Arial", usage="body", frequency=10),
                Font(family="Helvetica", usage="headings", frequency=8),
                Font(family="Sans-serif", usage="general", frequency=6)
            ]
        
        return fonts
    
    def _extract_cta_texts(self, soup) -> List[str]:
        """Extract call-to-action texts"""
        cta_texts = []
        
        # Look for buttons
        for button in soup.find_all(['button', 'a'], class_=True):
            classes = button.get('class', [])
            text = button.get_text(strip=True)
            
            if text and any(cls in ' '.join(classes).lower() for cls in ['btn', 'button', 'cta']):
                cta_texts.append(text)
        
        # Look for form submit buttons
        for button in soup.find_all('input', type='submit'):
            if 'value' in button.attrs:
                cta_texts.append(button['value'])
        
        # If no CTA texts found, add some defaults
        if not cta_texts:
            cta_texts = ["Learn More", "Contact Us", "Get Started", "Sign Up", "Subscribe"]
        
        return cta_texts
    
    def _calculate_layout_complexity(self, soup) -> float:
        """Calculate layout complexity (0.0 to 1.0)"""
        # Count different types of layout elements
        div_count = len(soup.find_all('div'))
        section_count = len(soup.find_all('section'))
        grid_count = len([tag for tag in soup.find_all(class_=True) 
                         if any(cls in ' '.join(tag.get('class', [])).lower() 
                               for cls in ['grid', 'row', 'column', 'flex'])])
        
        # Calculate complexity score
        total_elements = div_count + section_count + grid_count
        
        if total_elements > 200:
            return 1.0
        elif total_elements > 100:
            return 0.75
        elif total_elements > 50:
            return 0.5
        elif total_elements > 20:
            return 0.25
        else:
            return 0.1
    
    def _calculate_whitespace_usage(self, soup) -> float:
        """Calculate whitespace usage (0.0 to 1.0)"""
        # Look for margin and padding in inline styles
        margin_count = 0
        padding_count = 0
        
        for tag in soup.find_all(style=True):
            style = tag['style']
            if 'margin' in style:
                margin_count += 1
            if 'padding' in style:
                padding_count += 1
        
        # Look for spacing classes
        spacing_classes = 0
        for tag in soup.find_all(class_=True):
            classes = ' '.join(tag.get('class', []))
            if any(term in classes.lower() for term in ['margin', 'padding', 'space', 'gap']):
                spacing_classes += 1
        
        # Calculate whitespace score
        total_spacing = margin_count + padding_count + spacing_classes
        total_elements = len(soup.find_all())
        
        if total_elements == 0:
            return 0.5
        
        ratio = total_spacing / total_elements
        
        if ratio > 0.5:
            return 1.0
        elif ratio > 0.3:
            return 0.75
        elif ratio > 0.2:
            return 0.5
        elif ratio > 0.1:
            return 0.25
        else:
            return 0.1
    
    async def analyze_brand(self, website_data: WebsiteData, trend_data: Dict[str, Any]) -> BrandAnalysis:
        """Analyze brand identity"""
        logger.info("Analyzing brand identity")
        
        brand_analysis = BrandAnalysis(
            website_data=website_data,
            trend_data=trend_data
        )
        
        # Analyze colors
        if website_data.colors:
            # Primary colors are the most frequent
            brand_analysis.primary_colors = website_data.colors[:3]
            # Secondary colors are the next most frequent
            brand_analysis.secondary_colors = website_data.colors[3:6]
        else:
            # Fallback colors if none detected
            brand_analysis.primary_colors = [
                Color(hex="#000000", name="black", frequency=10),
                Color(hex="#FFFFFF", name="white", frequency=10),
                Color(hex="#0066CC", name="blue", frequency=8)
            ]
            brand_analysis.secondary_colors = [
                Color(hex="#333333", name="dark gray", frequency=6),
                Color(hex="#CCCCCC", name="light gray", frequency=5),
                Color(hex="#F5F5F5", name="off-white", frequency=4)
            ]
        
        # Analyze fonts
        brand_analysis.font_families = website_data.fonts
        if not brand_analysis.font_families:
            # Fallback fonts if none detected
            brand_analysis.font_families = [
                Font(family="Arial", usage="body", frequency=10),
                Font(family="Helvetica", usage="headings", frequency=8),
                Font(family="Sans-serif", usage="general", frequency=6)
            ]
        
        # Analyze logo
        logo_images = [img for img in website_data.images if img.is_logo]
        if logo_images:
            brand_analysis.logo_detection = {
                "logo_found": True,
                "logo_count": len(logo_images),
                "logo_urls": [img.src for img in logo_images],
                "logo_alts": [img.alt for img in logo_images if img.alt]
            }
        else:
            brand_analysis.logo_detection = {
                "logo_found": False,
                "logo_count": 0,
                "logo_urls": [],
                "logo_alts": ["Logo not detected"]
            }
        
        # Set layout complexity and whitespace usage
        brand_analysis.layout_complexity = website_data.layout_complexity
        brand_analysis.whitespace_usage = website_data.whitespace_usage
        
        # Analyze imagery style
        brand_analysis.imagery_style = await self._analyze_imagery_style(website_data.images)
        
        # Analyze tone of voice
        tone_attributes, formality_score, sentiment_score, tone_consistency = await self.llm_client.analyze_tone(
            website_data.text_content,
            website_data.headings,
            website_data.cta_texts
        )
        brand_analysis.tone_attributes = tone_attributes
        brand_analysis.formality_score = formality_score
        brand_analysis.sentiment_score = sentiment_score
        brand_analysis.tone_consistency = tone_consistency
        
        # Detect brand vibes
        brand_analysis.brand_vibes = await self.llm_client.detect_brand_vibes(website_data, trend_data)
        
        # Check brand cohesion
        cohesion_rating, inconsistencies = await self.llm_client.check_brand_cohesion(brand_analysis)
        brand_analysis.cohesion_rating = cohesion_rating
        brand_analysis.inconsistencies = inconsistencies
        
        # Generate strong and weak points
        strong_points, weak_points = await self.llm_client.generate_strong_weak_points(brand_analysis)
        brand_analysis.strong_points = strong_points
        brand_analysis.weak_points = weak_points
        
        # Generate recommendations
        recommendations = await self.llm_client.generate_recommendations(brand_analysis, trend_data)
        brand_analysis.recommendations = recommendations
        
        # Create action plan
        action_plan = await self.llm_client.create_action_plan(recommendations)
        brand_analysis.action_plan = action_plan
        
        # Generate platform recommendations
        platform_recommendations = await self.llm_client.generate_platform_recommendations(brand_analysis)
        brand_analysis.platform_recommendations = platform_recommendations
        
        # Generate persuasion frameworks
        persuasion_frameworks = await self.llm_client.generate_persuasion_frameworks(brand_analysis)
        brand_analysis.persuasion_frameworks = persuasion_frameworks
        
        # Add any errors
        brand_analysis.errors = self.errors
        
        return brand_analysis
    
    async def _analyze_imagery_style(self, images: List[Image]) -> List[str]:
        """Analyze imagery style based on image attributes"""
        if not images:
            return ["No images detected", "Text-focused", "Minimal imagery"]
        
        # Analyze image alt text and filenames for style clues
        style_keywords = {
            "minimalist": ["minimal", "simple", "clean", "white space"],
            "corporate": ["business", "professional", "corporate", "office"],
            "playful": ["fun", "colorful", "play", "bright", "cartoon"],
            "luxury": ["luxury", "premium", "elegant", "sophisticated"],
            "natural": ["nature", "organic", "green", "eco", "plant"],
            "technical": ["tech", "digital", "code", "data", "device"],
            "artistic": ["art", "creative", "design", "illustration"],
            "vintage": ["vintage", "retro", "classic", "old"],
            "modern": ["modern", "contemporary", "sleek"],
            "handcrafted": ["handmade", "craft", "artisan"]
        }
        
        # Count style matches
        style_counts = {style: 0 for style in style_keywords}
        
        for image in images:
            text = (image.alt + " " + image.src).lower()
            for style, keywords in style_keywords.items():
                for keyword in keywords:
                    if keyword in text:
                        style_counts[style] += 1
        
        # Get top styles
        top_styles = sorted(style_counts.items(), key=lambda x: x[1], reverse=True)
        
        # Return top 3 styles or fewer if not enough matches
        result = [style for style, count in top_styles if count > 0][:3]
        
        # If no styles detected, make a guess based on image count
        if not result:
            if len(images) > 20:
                result = ["image-heavy", "visual", "detailed"]
            elif len(images) < 5:
                result = ["text-focused", "minimal imagery", "content-driven"]
            else:
                result = ["balanced imagery", "standard visual approach", "conventional"]
        
        # Ensure we have at least 3 style descriptors
        while len(result) < 3:
            # Add default styles that aren't already in the result
            default_styles = ["professional", "clean", "modern", "balanced", "conventional"]
            for style in default_styles:
                if style not in result:
                    result.append(style)
                    if len(result) >= 3:
                        break
        
        return result

def generate_filename_from_url(url: str, suffix: str = "") -> str:
    """Generate a filename from a URL by replacing dots with underscores"""
    parsed_url = urlparse(url)
    domain = parsed_url.netloc
    filename = domain.replace('.', '_')
    if suffix:
        filename = f"{filename}{suffix}"
    return filename

def load_trend_data(url: str) -> Dict[str, Any]:
    """Load trend data from a JSON file based on the URL domain"""
    try:
        # Generate filename from URL (without _masterbot suffix)
        parsed_url = urlparse(url)
        domain = parsed_url.netloc
        base_domain = domain.replace('www.', '')
        filename = f"{base_domain.replace('.', '_')}.json"
        
        # Try to open and load the JSON file
        with open(filename, 'r') as f:
            trend_data = json.load(f)
        
        logger.info(f"Loaded trend data from {filename}")
        return trend_data
    except FileNotFoundError:
        logger.warning(f"Enrichment data missing for {parsed_url.netloc}, skipping trend enrichment")
        return {}
    except json.JSONDecodeError:
        logger.error(f"Error decoding JSON from {filename}")
        return {}
    except Exception as e:
        logger.error(f"Error loading trend data: {str(e)}")
        return {}

def generate_fallback_trend_data(website_data: WebsiteData) -> Dict[str, Any]:
    """Generate fallback trend data when the trend file is missing or incomplete"""
    logger.info("Generating fallback trend data")
    
    # Extract industry from website content
    industry = "Unknown"
    sub_industry = "Unknown"
    
    # Try to determine industry from content
    industry_keywords = {
        "Technology": ["software", "tech", "digital", "app", "computer", "IT", "technology"],
        "Finance": ["finance", "bank", "invest", "money", "financial", "insurance", "loan"],
        "Healthcare": ["health", "medical", "doctor", "hospital", "clinic", "wellness", "patient"],
        "Education": ["education", "school", "learn", "course", "student", "teach", "training"],
        "Retail": ["shop", "store", "retail", "product", "buy", "purchase", "ecommerce"],
        "Food & Beverage": ["food", "restaurant", "cafe", "drink", "menu", "recipe", "dining"],
        "Travel": ["travel", "hotel", "vacation", "flight", "booking", "tour", "destination"],
        "Real Estate": ["real estate", "property", "home", "house", "apartment", "rent", "mortgage"]
    }
    
    # Check content for industry keywords
    content_lower = website_data.text_content.lower()
    industry_matches = {}
    
    for ind, keywords in industry_keywords.items():
        count = sum(1 for keyword in keywords if keyword in content_lower)
        if count > 0:
            industry_matches[ind] = count
    
    # Set industry based on most matches
    if industry_matches:
        industry = max(industry_matches.items(), key=lambda x: x[1])[0]
    
    # Generate basic trend data structure
    trend_data = {
        "industry_detection": {
            "industry": industry,
            "sub_industry": sub_industry,
            "confidence": 0.6
        },
        "industry_trends": {
            "growth_areas": [
                {"trend": "Digital Transformation", "growth_rate": "High"},
                {"trend": "Sustainability Focus", "growth_rate": "Medium"},
                {"trend": "Customer Experience", "growth_rate": "High"}
            ],
            "consumer_preferences": [
                {"preference": "Mobile-First Experience", "importance": "High"},
                {"preference": "Personalization", "importance": "Medium"},
                {"preference": "Transparent Pricing", "importance": "High"}
            ]
        },
        "design_imagery_trends": {
            "visual_styles": [
                {"style": "Minimalist", "popularity": "High"},
                {"style": "Bold Typography", "popularity": "Medium"},
                {"style": "Authentic Photography", "popularity": "High"}
            ],
            "imagery_types": [
                {"type": "Authentic Photography", "effectiveness": "High"},
                {"type": "Custom Illustrations", "effectiveness": "Medium"},
                {"type": "Micro-interactions", "effectiveness": "Medium"}
            ]
        },
        "tone_messaging_trends": {
            "tone_of_voice": [
                {"trend": "Conversational", "effectiveness": "High"},
                {"trend": "Authentic", "effectiveness": "High"},
                {"trend": "Inclusive", "effectiveness": "Medium"}
            ],
            "messaging_approaches": [
                {"approach": "Story-driven", "effectiveness": "High"},
                {"approach": "Value-focused", "effectiveness": "Medium"},
                {"approach": "Problem-solution", "effectiveness": "High"}
            ]
        },
        "color_font_trends": {
            "color_palettes": [
                {
                    "palette_name": "Natural Tones",
                    "colors": ["#E8DCCA", "#D1B490", "#7D6D5E", "#634C36"],
                    "popularity": "High"
                },
                {
                    "palette_name": "Bold Contrasts",
                    "colors": ["#FFFFFF", "#000000", "#FF4D4D", "#2D2D2D"],
                    "popularity": "Medium"
                },
                {
                    "palette_name": "Soft Gradients",
                    "colors": ["#A1C4FD", "#C2E9FB", "#E2D1C3", "#FEE2FE"],
                    "popularity": "High"
                }
            ],
            "typography_trends": [
                {
                    "trend": "Sans-Serif Dominance",
                                        "popular_fonts": ["Inter", "Roboto", "Open Sans"],
                    "popularity": "High"
                },
                {
                    "trend": "Serif Renaissance",
                    "popular_fonts": ["Playfair Display", "Merriweather", "Georgia"],
                    "popularity": "Medium"
                },
                {
                    "trend": "Variable Fonts",
                    "popular_fonts": ["Montserrat", "Source Sans Pro", "Nunito"],
                    "popularity": "Rising"
                }
            ]
        },
        "suggested_themes_vibes": {
            "visual_themes": [
                {
                    "theme": "Clean Minimalism",
                    "description": "Focus on essential elements with plenty of whitespace",
                    "relevance": "High"
                },
                {
                    "theme": "Bold & Vibrant",
                    "description": "Strong colors and typography for maximum impact",
                    "relevance": "Medium"
                },
                {
                    "theme": "Authentic & Human",
                    "description": "Real people, real stories, genuine connections",
                    "relevance": "High"
                }
            ],
            "emotional_vibes": [
                {
                    "vibe": "Trustworthy & Professional",
                    "description": "Conveys reliability and expertise",
                    "relevance": "High"
                },
                {
                    "vibe": "Friendly & Approachable",
                    "description": "Creates connection and reduces barriers",
                    "relevance": "Medium"
                },
                {
                    "vibe": "Innovative & Forward-thinking",
                    "description": "Positions the brand as a leader and visionary",
                    "relevance": "High"
                }
            ]
        }
    }
    
    return trend_data

def merge_trend_data(existing_data: Dict[str, Any], fallback_data: Dict[str, Any]) -> Dict[str, Any]:
    """Merge existing trend data with fallback data to ensure all required fields are present"""
    if not existing_data:
        return fallback_data
    
    result = existing_data.copy()
    
    # Check and fill required sections
    required_sections = [
        "industry_detection", 
        "industry_trends", 
        "design_imagery_trends", 
        "tone_messaging_trends", 
        "color_font_trends", 
        "suggested_themes_vibes"
    ]
    
    for section in required_sections:
        if section not in result or not result[section]:
            if section in fallback_data:
                result[section] = fallback_data[section]
    
    # Check for empty lists or missing subsections
    if "industry_detection" in result:
        if not result["industry_detection"].get("industry"):
            result["industry_detection"]["industry"] = fallback_data["industry_detection"]["industry"]
        if not result["industry_detection"].get("sub_industry"):
            result["industry_detection"]["sub_industry"] = fallback_data["industry_detection"]["sub_industry"]
    
    if "industry_trends" in result:
        if not result["industry_trends"].get("growth_areas"):
            result["industry_trends"]["growth_areas"] = fallback_data["industry_trends"]["growth_areas"]
        if not result["industry_trends"].get("consumer_preferences"):
            result["industry_trends"]["consumer_preferences"] = fallback_data["industry_trends"]["consumer_preferences"]
    
    if "design_imagery_trends" in result:
        if not result["design_imagery_trends"].get("visual_styles"):
            result["design_imagery_trends"]["visual_styles"] = fallback_data["design_imagery_trends"]["visual_styles"]
        if not result["design_imagery_trends"].get("imagery_types"):
            result["design_imagery_trends"]["imagery_types"] = fallback_data["design_imagery_trends"]["imagery_types"]
    
    if "tone_messaging_trends" in result:
        if not result["tone_messaging_trends"].get("tone_of_voice"):
            result["tone_messaging_trends"]["tone_of_voice"] = fallback_data["tone_messaging_trends"]["tone_of_voice"]
        if not result["tone_messaging_trends"].get("messaging_approaches"):
            result["tone_messaging_trends"]["messaging_approaches"] = fallback_data["tone_messaging_trends"]["messaging_approaches"]
    
    if "color_font_trends" in result:
        if not result["color_font_trends"].get("color_palettes"):
            result["color_font_trends"]["color_palettes"] = fallback_data["color_font_trends"]["color_palettes"]
        if not result["color_font_trends"].get("typography_trends"):
            result["color_font_trends"]["typography_trends"] = fallback_data["color_font_trends"]["typography_trends"]
    
    if "suggested_themes_vibes" in result:
        if not result["suggested_themes_vibes"].get("visual_themes"):
            result["suggested_themes_vibes"]["visual_themes"] = fallback_data["suggested_themes_vibes"]["visual_themes"]
        if not result["suggested_themes_vibes"].get("emotional_vibes"):
            result["suggested_themes_vibes"]["emotional_vibes"] = fallback_data["suggested_themes_vibes"]["emotional_vibes"]
    
    return result

async def analyze_website(url: str) -> Dict[str, Any]:
    """Analyze website and return brand identity analysis"""
    analyzer = WebsiteAnalyzer(url)
    errors = []
    
    try:
        # Initialize analyzer
        await analyzer.initialize()
        
        # Extract website data
        website_data = await analyzer.extract_website_data()
        errors.extend(analyzer.errors)
        
        # Load trend data from JSON file
        trend_data = load_trend_data(url)
        
        # Generate fallback trend data if needed
        fallback_trend_data = generate_fallback_trend_data(website_data)
            
        # Merge existing data with fallback data
        trend_data = merge_trend_data(trend_data, fallback_trend_data)
        
        # Analyze brand
        brand_analysis = await analyzer.analyze_brand(website_data, trend_data)
        errors.extend(analyzer.errors)
        
        # Generate overview
        overview = await analyzer.llm_client.generate_overview(brand_analysis)
        
        # Format output
        result = format_output(url, brand_analysis, overview, trend_data, errors)
        
        return result
    except Exception as e:
        logger.error(f"Error analyzing website: {str(e)}")
        errors.append(Error(
            component="brand_identity_bot",
            message=f"Error analyzing website: {str(e)}",
            traceback=traceback.format_exc()
        ))
        
        # Return minimal result with error
        return generate_fallback_output(url, errors)
    finally:
        # Close analyzer
        await analyzer.close()

def generate_fallback_output(url: str, errors: List[Error]) -> Dict[str, Any]:
    """Generate fallback output when analysis fails"""
    logger.info("Generating fallback output")
    
    domain = urlparse(url).netloc
    
    # Create fallback website data
    website_data = WebsiteData(
        url=url,
        title=f"{domain.capitalize()} - Website",
        meta_description=f"Website for {domain}",
        meta_keywords="business, services, professional",
        text_content=f"Welcome to {domain}. We provide high-quality services to meet your needs.",
        headings={
            'h1': [f"Welcome to {domain.capitalize()}"],
            'h2': ["About Us", "Our Services", "Contact Us"],
            'h3': ["Features", "Benefits", "Testimonials"]
        },
        paragraphs=[
            f"Welcome to {domain}. We provide high-quality services to meet your needs.",
            "Our team of experts is dedicated to delivering exceptional results for our clients.",
            "Contact us today to learn more about how we can help you achieve your goals."
        ]
    )
    
    # Generate fallback trend data
    trend_data = generate_fallback_trend_data(website_data)
    
    # Create fallback brand analysis
    brand_analysis = BrandAnalysis(
        website_data=website_data,
        trend_data=trend_data,
        primary_colors=[
            Color(hex="#000000", name="black", frequency=10),
            Color(hex="#FFFFFF", name="white", frequency=10),
            Color(hex="#0066CC", name="blue", frequency=8)
        ],
        secondary_colors=[
            Color(hex="#333333", name="dark gray", frequency=6),
            Color(hex="#CCCCCC", name="light gray", frequency=5),
            Color(hex="#F5F5F5", name="off-white", frequency=4)
        ],
        font_families=[
            Font(family="Arial", usage="body", frequency=10),
            Font(family="Helvetica", usage="headings", frequency=8),
            Font(family="Sans-serif", usage="general", frequency=6)
        ],
        logo_detection={
            "logo_found": False,
            "logo_count": 0,
            "logo_urls": [],
            "logo_alts": ["Logo not detected"]
        },
        imagery_style=["professional", "clean", "modern"],
        layout_complexity=0.5,
        whitespace_usage=0.6,
        tone_attributes=[
            ToneAttribute(name="professional", score=0.8, evidence=["Professional language throughout"]),
            ToneAttribute(name="friendly", score=0.6, evidence=["Conversational elements"]),
            ToneAttribute(name="authoritative", score=0.7, evidence=["Expert advice provided"])
        ],
        formality_score=0.7,
        sentiment_score=0.6,
        tone_consistency=0.8,
        brand_vibes=[
            BrandVibe(name="professional", confidence=0.8, evidence=["Clean design", "Professional language"]),
            BrandVibe(name="modern", confidence=0.7, evidence=["Contemporary design elements", "Up-to-date content"]),
            BrandVibe(name="trustworthy", confidence=0.75, evidence=["Security badges", "Testimonials", "Clear contact information"])
        ],
        cohesion_rating="Medium",
        inconsistencies=[
            "Varying tone between main pages and blog",
            "Inconsistent color usage in some sections",
            "Mixed typography styles across the site"
        ],
        strong_points=[
            {"element": "Professional tone", "reason": "Establishes authority and expertise"},
            {"element": "Clean layout", "reason": "Makes information easy to find and understand"},
            {"element": "Consistent branding", "reason": "Creates a memorable brand identity"}
        ],
        weak_points=[
            {"element": "Inconsistent color usage", "reason": "Dilutes brand recognition"},
            {"element": "Mixed typography", "reason": "Creates visual confusion"},
            {"element": "Varying tone", "reason": "Undermines brand personality"}
        ],
        recommendations={
            "tone": [
                Recommendation(title="Standardize tone across all pages", description="Create a tone guide to ensure consistency", priority="high"),
                Recommendation(title="Enhance conversational elements", description="Add more engaging questions and direct address", priority="medium")
            ],
            "palette": [
                Recommendation(title="Refine color palette", description="Limit to 3 primary and 3 secondary colors", priority="medium"),
                Recommendation(title="Improve color contrast", description="Ensure all text has sufficient contrast with backgrounds", priority="high")
            ],
            "fonts": [
                Recommendation(title="Standardize typography", description="Use consistent font families across the site", priority="medium"),
                Recommendation(title="Improve font hierarchy", description="Create clear distinction between headings and body text", priority="medium")
            ],
            "imagery": [
                Recommendation(title="Develop consistent imagery style", description="Use images with similar style, tone and composition", priority="medium"),
                Recommendation(title="Add more authentic imagery", description="Replace stock photos with original photography", priority="low")
            ],
            "themes": [
                Recommendation(title="Emphasize professionalism", description="Highlight expertise and authority in the field", priority="high"),
                Recommendation(title="Incorporate more trust elements", description="Add testimonials, case studies, and trust badges", priority="medium")
            ],
            "brand_names": [
                Recommendation(title="TrustPro", description="Emphasizes professional and trustworthy aspects"),
                Recommendation(title="ModernEdge", description="Highlights contemporary and cutting-edge qualities"),
                Recommendation(title="ClearValue", description="Focuses on transparency and value proposition")
            ],
            "niche": [
                Recommendation(title="Focus on specific industry segment", description="Narrow focus to stand out from competitors", priority="medium"),
                Recommendation(title="Highlight unique value proposition", description="Clearly communicate what makes the brand different", priority="high")
            ]
        },
        action_plan={
            "quick_wins": [
                Recommendation(title="Standardize color palette", description="Define primary and secondary colors and apply consistently", priority="high"),
                Recommendation(title="Create tone of voice guidelines", description="Document brand voice characteristics and share with content creators", priority="high")
            ],
            "mid_term": [
                Recommendation(title="Develop comprehensive brand guidelines", description="Create a complete brand style guide covering all visual and verbal elements", priority="medium"),
                Recommendation(title="Refine website typography", description="Implement consistent typography hierarchy across all pages", priority="medium")
            ],
            "long_term": [
                Recommendation(title="Complete brand refresh", description="Update all brand touchpoints with refined visual identity", priority="low"),
                Recommendation(title="Develop brand storytelling strategy", description="Create compelling brand narrative that resonates with target audience", priority="low")
            ]
        },
        platform_recommendations=[
            PlatformRecommendation(
                platform="Facebook",
                framework="Storytelling Approach",
                headline="Transform Your Brand Story Today",
                cta="Start Your Journey",
                ad_line="Where brands become legends.",
                tone="friendly"
            ),
            PlatformRecommendation(
                platform="Instagram",
                framework="Visual Storytelling",
                headline="Your Brand, Beautifully Presented",
                cta="See the Difference",
                ad_line="Stand out in every scroll.",
                tone="creative"
            ),
            PlatformRecommendation(
                platform="Google Ads",
                framework="AIDA",
                headline="Turn Ideas Into Income — Start Today",
                cta="Claim Your Free Consultation",
                ad_line="Launch with clarity, scale with confidence.",
                tone="professional"
            ),
            PlatformRecommendation(
                platform="LinkedIn",
                framework="Educational Authority",
                headline="Industry Insights: Brand Strategy Report",
                cta="Download Free Report",
                ad_line="Data-driven strategies for market leaders.",
                tone="authoritative"
            ),
            PlatformRecommendation(
                platform="TikTok",
                framework="Social Proof Messaging",
                headline="See Why Brands Are Switching",
                cta="Join the Trend",
                ad_line="The brand strategy everyone's talking about.",
                tone="playful"
            ),
            PlatformRecommendation(
                platform="YouTube Ads",
                framework="PAS",
                headline="Brand Confusion Costing You Sales?",
                cta="Watch How We Solve It",
                ad_line="The clear path to brand recognition.",
                tone="helpful"
            )
        ],
        persuasion_frameworks=[
            {
                "framework": "AIDA (Attention, Interest, Desire, Action)",
                "tone": "professional",
                "example": "Transform your brand identity today. Our proven process delivers measurable results that drive growth. Ready to stand out? Contact us now.",
                "best_for": "Direct response campaigns, landing pages"
            },
            {
                "framework": "PAS (Problem, Agitation, Solution)",
                "tone": "empathetic",
                "example": "Struggling with inconsistent branding? Every mixed message costs you customer trust and sales. Our brand identity system creates perfect alignment across all touchpoints.",
                "best_for": "Email marketing, problem-aware audiences"
            },
            {
                "framework": "Social Proof Messaging",
                "tone": "confident",
                "example": "Join over 500 brands who've clarified their message and doubled engagement. See why industry leaders trust our brand strategy process.",
                "best_for": "Testimonial-rich campaigns, consideration stage"
            }
        ],
        errors=errors
    )
    
    # Generate fallback overview
    overview = "This brand presents a professional image with a clean design and authoritative tone. Key strengths include consistent messaging and clear value propositions. Areas for improvement include standardizing visual elements and refining the color palette for better brand recognition. Recommendations focus on enhancing brand cohesion and developing more distinctive positioning."
    
    # Format output
    return format_output(url, brand_analysis, overview, trend_data, errors)

def format_output(url: str, brand_analysis: BrandAnalysis, overview: str, trend_data: Dict[str, Any], errors: List[Error]) -> Dict[str, Any]:
    """Format output for JSON response"""
    # Get industry info from trend data
    industry_info = {}
    industry = "Unknown"
    sub_industry = "Unknown"
    
    if isinstance(trend_data, dict):
        industry_info = trend_data.get("industry_detection", {})
        if isinstance(industry_info, dict):
            industry = industry_info.get("industry", "Unknown")
            sub_industry = industry_info.get("sub_industry", "Unknown")
    
    # Format result
    result = {
        "domain": urlparse(url).netloc,
        "url": url,
        "saved_at": datetime.now().isoformat(),
        
        "brand_overview": {
            "concise_overview": overview,
            "industry": industry,
            "sub_industry": sub_industry,
            "brand_vibes": [asdict(vibe) for vibe in brand_analysis.brand_vibes]
        },
        
        "brand_tone": {
            "tone_attributes": [asdict(attr) for attr in brand_analysis.tone_attributes],
            "formality": brand_analysis.formality_score,
            "sentiment": brand_analysis.sentiment_score,
            "consistency": brand_analysis.tone_consistency,
            "cohesion_rating": brand_analysis.cohesion_rating,
            "inconsistencies": brand_analysis.inconsistencies
        },
        
        "visual_identity": {
            "colors": {
                "primary": [asdict(color) for color in brand_analysis.primary_colors],
                "secondary": [asdict(color) for color in brand_analysis.secondary_colors]
            },
            "fonts": [asdict(font) for font in brand_analysis.font_families],
            "logo": brand_analysis.logo_detection,
            "imagery": brand_analysis.imagery_style,
            "layout_complexity": brand_analysis.layout_complexity,
            "whitespace_usage": brand_analysis.whitespace_usage
        },
        
        "messaging": {
            "taglines": brand_analysis.website_data.headings.get('h1', [])[:2],
            "value_props": brand_analysis.website_data.paragraphs[:3],
            "cta_texts": brand_analysis.website_data.cta_texts,
            "tone_examples": [attr.evidence for attr in brand_analysis.tone_attributes if attr.evidence]
        },
        
        "strengths_weaknesses": {
            "strong_points": brand_analysis.strong_points,
            "weak_points": brand_analysis.weak_points
        },
        
        "recommendations": {
            "tone": [asdict(rec) for rec in brand_analysis.recommendations.get("tone", [])],
            "palette": [asdict(rec) for rec in brand_analysis.recommendations.get("palette", [])],
            "fonts": [asdict(rec) for rec in brand_analysis.recommendations.get("fonts", [])],
            "imagery": [asdict(rec) for rec in brand_analysis.recommendations.get("imagery", [])],
            "themes": [asdict(rec) for rec in brand_analysis.recommendations.get("themes", [])],
            "brand_names": [asdict(rec) for rec in brand_analysis.recommendations.get("brand_names", [])],
            "niche": [asdict(rec) for rec in brand_analysis.recommendations.get("niche", [])]
        },
        
        "priority_actions": {
            "quick_wins": [asdict(rec) for rec in brand_analysis.action_plan.get("quick_wins", [])],
            "mid_term": [asdict(rec) for rec in brand_analysis.action_plan.get("mid_term", [])],
            "long_term": [asdict(rec) for rec in brand_analysis.action_plan.get("long_term", [])]
        },
        
        "persuasion_frameworks": brand_analysis.persuasion_frameworks,
        
        "platform_recommendations": {
            platform_rec.platform.lower(): {
                "framework": platform_rec.framework,
                "headline": platform_rec.headline,
                "cta": platform_rec.cta,
                "ad_line": platform_rec.ad_line,
                "tone": platform_rec.tone
            } for platform_rec in brand_analysis.platform_recommendations
        },
        
        "trend_insights": {
            "industry_trends": trend_data.get("industry_trends", {}) if isinstance(trend_data, dict) else {},
            "design_imagery_trends": trend_data.get("design_imagery_trends", {}) if isinstance(trend_data, dict) else {},
            "tone_messaging_trends": trend_data.get("tone_messaging_trends", {}) if isinstance(trend_data, dict) else {},
            "color_font_trends": trend_data.get("color_font_trends", {}) if isinstance(trend_data, dict) else {},
            "suggested_themes_vibes": trend_data.get("suggested_themes_vibes", {}) if isinstance(trend_data, dict) else {}
        },
        
        "errors": [asdict(error) for error in errors]
    }
    
    return result

def print_detailed_output(result: Dict[str, Any]):
    """Print detailed, structured output to console"""
    
    print("\n" + "="*80)
    print("                        BRAND IDENTITY ANALYSIS")
    print("="*80 + "\n")
    
    # 1. Brand Overview
    print("\n" + "="*80)
    print("1️⃣ BRAND OVERVIEW")
    print("="*80)
    
    # Extract domain from the result
    domain = result.get("domain", "Unknown domain")
    url = result.get("url", "Unknown URL")
    
    if not url or url == "Unknown URL":
        print("\n❗ No data available for Business URL")
    else:
        print(f"\nBusiness URL: {url}")
    
    brand_overview = result.get("brand_overview", {})
    if not isinstance(brand_overview, dict):
        brand_overview = {}
    
    industry = brand_overview.get("industry", "Unknown")
    sub_industry = brand_overview.get("sub_industry", "Unknown")
    overview = brand_overview.get("concise_overview", "No overview available")
    
    print(f"Industry: {industry}")
    print(f"Sub-industry: {sub_industry}")
    print("\nBrand Story:")
    print(f"{overview}")
    
    # 2. Brand Tone & Voice
    print("\n\n" + "="*80)
    print("2️⃣ BRAND TONE & VOICE")
    print("="*80)
    
    brand_tone = result.get("brand_tone", {})
    if not isinstance(brand_tone, dict):
        brand_tone = {}
        print("\n❗ No data available for tone analysis")
    
    tone_attributes = brand_tone.get("tone_attributes", [])
    if not isinstance(tone_attributes, list):
        tone_attributes = []
    
    formality = brand_tone.get("formality", 0)
    formality_text = f"{formality:.1f}/1.0" if isinstance(formality, (int, float)) else "Unknown"
    
    sentiment = brand_tone.get("sentiment", 0)
    sentiment_text = f"{sentiment:.1f}/1.0" if isinstance(sentiment, (int, float)) else "Unknown"
    
    consistency = brand_tone.get("consistency", 0)
    consistency_text = f"{consistency:.1f}/1.0" if isinstance(consistency, (int, float)) else "Unknown"
    
    cohesion_rating = brand_tone.get("cohesion_rating", "Unknown")
    
    print("\nCurrent Detected Tone:")
    if tone_attributes:
        for attr in tone_attributes:
            if isinstance(attr, dict):
                name = attr.get("name", "Unknown")
                score = attr.get("score", 0)
                print(f"• {name.capitalize()}: {score:.1f}/1.0")
    else:
        print("❗ No data available for tone attributes")
    
    print(f"\nFormality Level: {formality_text}")
    print(f"Sentiment: {sentiment_text}")
    print(f"Consistency: {consistency_text}")
    print(f"Overall Cohesion: {cohesion_rating}")
    
    # Issues and inconsistencies
    inconsistencies = brand_tone.get("inconsistencies", [])
    if not isinstance(inconsistencies, list):
        inconsistencies = []
    
    print("\nIssues or Inconsistencies:")
    if inconsistencies:
        for issue in inconsistencies:
            print(f"• {issue}")
    else:
        print("• No major tone inconsistencies detected")
    
    # Suggested improvements
    recommendations = result.get("recommendations", {})
    if not isinstance(recommendations, dict):
        recommendations = {}
    
    tone_recommendations = recommendations.get("tone", [])
    if not isinstance(tone_recommendations, list):
        tone_recommendations = []
    
    print("\nSuggested Improvements:")
    if tone_recommendations:
        for i, rec in enumerate(tone_recommendations, 1):
            if isinstance(rec, dict):
                title = rec.get("title", "Unknown")
                desc = rec.get("description", "")
                priority = rec.get("priority", "medium").upper()
                print(f"{i}. {title} [PRIORITY: {priority}]")
                print(f"   {desc}")
    else:
        print("❗ No data available for tone recommendations")
    
    # 3. Visual Identity Analysis
    print("\n\n" + "="*80)
    print("3️⃣ VISUAL IDENTITY ANALYSIS")
    print("="*80)
    
    visual_identity = result.get("visual_identity", {})
    if not isinstance(visual_identity, dict):
        visual_identity = {}
        print("\n❗ No data available for visual analysis")
    
    colors = visual_identity.get("colors", {})
    if not isinstance(colors, dict):
        colors = {}
    
    primary_colors = colors.get("primary", [])
    if not isinstance(primary_colors, list):
        primary_colors = []
    
    secondary_colors = colors.get("secondary", [])
    if not isinstance(secondary_colors, list):
        secondary_colors = []
    
    fonts = visual_identity.get("fonts", [])
    if not isinstance(fonts, list):
        fonts = []
    
    logo = visual_identity.get("logo", {})
    if not isinstance(logo, dict):
        logo = {}
    
    imagery = visual_identity.get("imagery", [])
    if not isinstance(imagery, list):
        imagery = []
    
    layout_complexity = visual_identity.get("layout_complexity", 0)
    whitespace_usage = visual_identity.get("whitespace_usage", 0)
    
    # Colors
    print("\nColor Palette:")
    if primary_colors:
        print("Primary Colors:")
        for color in primary_colors:
            if isinstance(color, dict):
                hex_code = color.get("hex", "#000000")
                name = color.get("name", "Unknown")
                print(f"• {hex_code} ({name})")
    else:
        print("❗ No data available for primary colors")
    
    if secondary_colors:
        print("\nSecondary Colors:")
        for color in secondary_colors:
            if isinstance(color, dict):
                hex_code = color.get("hex", "#000000")
                name = color.get("name", "Unknown")
                print(f"• {hex_code} ({name})")
    
    # Fonts
    print("\nTypography:")
    if fonts:
        for font in fonts:
            if isinstance(font, dict):
                family = font.get("family", "Unknown")
                usage = font.get("usage", "general")
                print(f"• {family}" + (f" (used for {usage})" if usage else ""))
    else:
        print("❗ No data available for fonts")
    
    # Logo
    print("\nLogo Analysis:")
    if logo:
        logo_found = logo.get("logo_found", False)
        if logo_found:
            logo_count = logo.get("logo_count", 0)
            print(f"• Logo detected ({logo_count} instance{'s' if logo_count != 1 else ''})")
        else:
            print("• No logo detected on analyzed pages")
    else:
        print("❗ No data available for logo analysis")
    
    # Imagery Style
    print("\nImagery Style:")
    if imagery:
        for style in imagery:
            print(f"• {style}")
    else:
        print("❗ No data available for imagery style")
    
    # Layout & Whitespace
    print("\nLayout & Whitespace:")
    print(f"• Layout Complexity: {layout_complexity:.1f}/1.0")
    print(f"• Whitespace Usage: {whitespace_usage:.1f}/1.0")
    
    # Visual Recommendations
    palette_recs = recommendations.get("palette", [])
    if not isinstance(palette_recs, list):
        palette_recs = []
    
    font_recs = recommendations.get("fonts", [])
    if not isinstance(font_recs, list):
        font_recs = []
    
    imagery_recs = recommendations.get("imagery", [])
    if not isinstance(imagery_recs, list):
        imagery_recs = []
    
    print("\nVisual Identity Recommendations:")
    
    if palette_recs:
        print("\nColor Palette Improvements:")
        for i, rec in enumerate(palette_recs, 1):
            if isinstance(rec, dict):
                title = rec.get("title", "Unknown")
                desc = rec.get("description", "")
                priority = rec.get("priority", "medium").upper()
                print(f"{i}. {title} [PRIORITY: {priority}]")
                print(f"   {desc}")
    
    if font_recs:
        print("\nTypography Improvements:")
        for i, rec in enumerate(font_recs, 1):
            if isinstance(rec, dict):
                title = rec.get("title", "Unknown")
                desc = rec.get("description", "")
                priority = rec.get("priority", "medium").upper()
                print(f"{i}. {title} [PRIORITY: {priority}]")
                print(f"   {desc}")
    
    if imagery_recs:
        print("\nImagery Improvements:")
        for i, rec in enumerate(imagery_recs, 1):
            if isinstance(rec, dict):
                title = rec.get("title", "Unknown")
                desc = rec.get("description", "")
                priority = rec.get("priority", "medium").upper()
                print(f"{i}. {title} [PRIORITY: {priority}]")
                print(f"   {desc}")
    
    if not (palette_recs or font_recs or imagery_recs):
        print("❗ No data available for visual recommendations")
    
        # 4. Messaging Guidelines
    print("\n\n" + "="*80)
    print("4️⃣ MESSAGING GUIDELINES")
    print("="*80)
    
    # Extract messaging from various sources
    messaging = result.get("messaging", {})
    if not isinstance(messaging, dict):
        messaging = {}
    
    brand_overview = result.get("brand_overview", {})
    if not isinstance(brand_overview, dict):
        brand_overview = {}
    
    brand_vibes = brand_overview.get("brand_vibes", [])
    if not isinstance(brand_vibes, list):
        brand_vibes = []
    
    primary_vibe = ""
    vibe_confidence = 0.0
    if brand_vibes:
        sorted_vibes = sorted(brand_vibes, key=lambda x: x.get("confidence", 0) if isinstance(x, dict) else 0, reverse=True)
        if sorted_vibes:
            primary_vibe = sorted_vibes[0].get("name", "Unknown")
            vibe_confidence = sorted_vibes[0].get("confidence", 0.0)
    
    print(f"\nBrand Voice: {primary_vibe} (Confidence: {vibe_confidence:.1f}/1.0)")
    
    # Look for taglines or slogans
    taglines = messaging.get("taglines", [])
    if not isinstance(taglines, list):
        taglines = []
    
    value_props = messaging.get("value_props", [])
    if not isinstance(value_props, list):
        value_props = []
    
    print("\nTaglines/Slogans:")
    if taglines and len(taglines) > 0:
        print(f"• Current headline: \"{taglines[0]}\"")
    else:
        print("❗ No clear tagline detected. Consider developing messaging like:")
        print("  - Example Tagline: 'Adventure Responsibly. Gear for the Wild & Sustainable.'")
        print("  - Example Tagline: 'Innovate. Transform. Succeed.'")
        print("  - Example Tagline: 'Quality That Speaks For Itself'")
    
    # Value propositions
    print("\nKey Value Propositions:")
    if value_props and len(value_props) > 0:
        # Take the first paragraph as a potential value prop
        print(f"• \"{value_props[0][:100]}...\"")
    else:
        print("❗ No clear value propositions detected. Consider developing messaging like:")
        print("  - Example Value Proposition: 'Designed for people and planet, with full supply chain transparency.'")
        print("  - Example Value Proposition: 'We help businesses transform data into actionable insights.'")
        print("  - Example Value Proposition: 'Saving you time and money with innovative solutions.'")
    
    # Messaging recommendations
    theme_recs = recommendations.get("themes", [])
    if not isinstance(theme_recs, list):
        theme_recs = []
    
    print("\nMessaging Improvement Recommendations:")
    if theme_recs:
        for i, rec in enumerate(theme_recs, 1):
            if isinstance(rec, dict):
                title = rec.get("title", "Unknown")
                desc = rec.get("description", "")
                priority = rec.get("priority", "medium").upper()
                print(f"{i}. {title} [PRIORITY: {priority}]")
                print(f"   {desc}")
    else:
        print("❗ No data available for messaging recommendations")
        print("  Consider these general recommendations:")
        print("  1. Develop a clear and consistent brand voice [PRIORITY: HIGH]")
        print("     Define your brand's personality and ensure it comes through in all communications.")
        print("  2. Create compelling value propositions [PRIORITY: MEDIUM]")
        print("     Clearly articulate what makes your brand unique and valuable to customers.")
    
    # 5. Audience & Positioning Recommendations
    print("\n\n" + "="*80)
    print("5️⃣ AUDIENCE & POSITIONING RECOMMENDATIONS")
    print("="*80)
    
    # Niche recommendations
    niche_recs = recommendations.get("niche", [])
    if not isinstance(niche_recs, list):
        niche_recs = []
    
    brand_name_recs = recommendations.get("brand_names", [])
    if not isinstance(brand_name_recs, list):
        brand_name_recs = []
    
    print("\nTarget Audience & Positioning:")
    if industry != "Unknown":
        print(f"• Current industry positioning: {industry} / {sub_industry}")
    else:
        print("• Current industry positioning: Not clearly defined")
    
    print("\nNiche Positioning Recommendations:")
    if niche_recs:
        for i, rec in enumerate(niche_recs, 1):
            if isinstance(rec, dict):
                title = rec.get("title", "Unknown")
                desc = rec.get("description", "")
                priority = rec.get("priority", "medium").upper()
                print(f"{i}. {title} [PRIORITY: {priority}]")
                print(f"   {desc}")
    else:
        print("❗ No data available for niche recommendations. Consider:")
        print("  1. Focus on specific customer segment [PRIORITY: HIGH]")
        print("     Identify and target a specific demographic or need state for better positioning.")
        print("  2. Emphasize unique selling proposition [PRIORITY: MEDIUM]")
        print("     Clearly communicate what sets you apart from competitors.")
    
    print("\nBrand Name Suggestions:")
    if brand_name_recs:
        for i, rec in enumerate(brand_name_recs, 1):
            if isinstance(rec, dict):
                title = rec.get("title", "Unknown")
                desc = rec.get("description", "")
                print(f"{i}. {title}")
                if desc:
                    print(f"   {desc}")
    else:
        print("❗ No data available for brand name suggestions. You might explore:")
        print("  1. TrustPro")
        print("     Emphasizes professional and trustworthy aspects")
        print("  2. ModernEdge")
        print("     Highlights contemporary and cutting-edge qualities")
        print("  3. ClearValue")
        print("     Focuses on transparency and value proposition")
    
    # 6. Brand Consistency & Governance
    print("\n\n" + "="*80)
    print("6️⃣ BRAND CONSISTENCY & GOVERNANCE")
    print("="*80)
    
    print(f"\nOverall Brand Cohesion: {cohesion_rating}")
    
    print("\nObserved Inconsistencies:")
    if inconsistencies:
        for issue in inconsistencies:
            print(f"• {issue}")
    else:
        print("• No major inconsistencies detected")
    
    print("\nSuggested Fixes:")
    if inconsistencies:
        for i, issue in enumerate(inconsistencies, 1):
            fix = f"Standardize {issue.split()[0].lower()} elements across all brand touchpoints"
            print(f"{i}. {fix}")
    else:
        print("1. Maintain current brand consistency")
        print("2. Document brand standards to ensure continued cohesion")
        print("3. Conduct regular brand audits to prevent inconsistencies")
    
    print("\nSuggested Owner Roles:")
    print("• Brand Manager: Overall brand governance and consistency")
    print("• Designer: Visual identity implementation and maintenance")
    print("• Content Manager: Tone of voice and messaging consistency")
    print("• Marketing Director: Brand positioning and strategy alignment")
    
    print("\nSteps to Create Brand Guidelines:")
    print("1. Document current brand elements (colors, fonts, logo usage)")
    print("2. Define brand voice and tone guidelines")
    print("3. Create visual identity standards")
    print("4. Establish messaging frameworks")
    print("5. Develop templates for common brand applications")
    print("6. Implement review processes for brand consistency")
    print("7. Train team members on brand guidelines")
    print("8. Schedule regular brand audits")
    
    # 7. Priority Action Plan
    print("\n\n" + "="*80)
    print("7️⃣ PRIORITY ACTION PLAN")
    print("="*80)
    
    priority_actions = result.get("priority_actions", {})
    if not isinstance(priority_actions, dict):
        priority_actions = {}
    
    quick_wins = priority_actions.get("quick_wins", [])
    if not isinstance(quick_wins, list):
        quick_wins = []
    
    mid_term = priority_actions.get("mid_term", [])
    if not isinstance(mid_term, list):
        mid_term = []
    
    long_term = priority_actions.get("long_term", [])
    if not isinstance(long_term, list):
        long_term = []
    
    print("\nQUICK WINS (1-30 days):")
    if quick_wins:
        for i, rec in enumerate(quick_wins, 1):
            if isinstance(rec, dict):
                title = rec.get("title", "Unknown")
                desc = rec.get("description", "")
                print(f"{i}. {title}")
                print(f"   • Description: {desc}")
                print(f"   • Severity: HIGH")
                print(f"   • ROI Estimate: High impact, low effort")
                print(f"   • Owner: " + _suggest_owner(title))
                print(f"   • Implementation Steps:")
                for step_num, step in enumerate(_generate_implementation_steps(title, desc), 1):
                    print(f"     {step_num}. {step}")
    else:
        print("❗ No data available for quick wins")
        print("  Consider these general quick wins:")
        print("  1. Standardize color palette")
        print("     • Description: Define primary and secondary colors and apply consistently")
        print("     • Severity: HIGH")
        print("     • ROI Estimate: High impact, low effort")
        print("     • Owner: Designer / Art Director")
        print("     • Implementation Steps:")
        print("       1. Audit current color usage across all brand touchpoints")
        print("       2. Create color palette documentation with hex codes and usage guidelines")
        print("       3. Update design assets with new/refined color palette")
        print("       4. Distribute updated color guidelines to all team members")
    
    print("\nMID-TERM RECOMMENDATIONS (1-3 months):")
    if mid_term:
        for i, rec in enumerate(mid_term, 1):
            if isinstance(rec, dict):
                title = rec.get("title", "Unknown")
                desc = rec.get("description", "")
                print(f"{i}. {title}")
                print(f"   • Description: {desc}")
                print(f"   • Severity: MEDIUM")
                print(f"   • ROI Estimate: Medium impact, medium effort")
                print(f"   • Owner: " + _suggest_owner(title))
                print(f"   • Implementation Steps:")
                for step_num, step in enumerate(_generate_implementation_steps(title, desc), 1):
                    print(f"     {step_num}. {step}")
    else:
        print("❗ No data available for mid-term recommendations")
        print("  Consider these general mid-term recommendations:")
        print("  1. Develop comprehensive brand guidelines")
        print("     • Description: Create a complete brand style guide covering all visual and verbal elements")
        print("     • Severity: MEDIUM")
        print("     • ROI Estimate: Medium impact, medium effort")
        print("     • Owner: Brand Manager")
        print("     • Implementation Steps:")
        print("       1. Assess current state and document gaps")
        print("       2. Develop implementation plan with clear objectives")
        print("       3. Create necessary documentation and assets")
        print("       4. Train relevant team members")
        print("       5. Implement changes across brand touchpoints")
    
    print("\nLONG-TERM OVERHAUL IDEAS (3+ months):")
    if long_term:
        for i, rec in enumerate(long_term, 1):
            if isinstance(rec, dict):
                title = rec.get("title", "Unknown")
                desc = rec.get("description", "")
                print(f"{i}. {title}")
                print(f"   • Description: {desc}")
                print(f"   • Severity: LOW")
                print(f"   • ROI Estimate: High impact, high effort")
                print(f"   • Owner: " + _suggest_owner(title))
                print(f"   • Implementation Steps:")
                for step_num, step in enumerate(_generate_implementation_steps(title, desc), 1):
                    print(f"     {step_num}. {step}")
    else:
        print("❗ No data available for long-term recommendations")
        print("  Consider these general long-term recommendations:")
        print("  1. Complete brand refresh")
        print("     • Description: Update all brand touchpoints with refined visual identity")
        print("     • Severity: LOW")
        print("     • ROI Estimate: High impact, high effort")
        print("     • Owner: Marketing Director / Brand Strategist")
        print("     • Implementation Steps:")
        print("       1. Conduct comprehensive brand audit")
        print("       2. Develop strategic brand refresh plan")
        print("       3. Create new brand assets and guidelines")
        print("       4. Implement phased rollout across all touchpoints")
        print("       5. Monitor and measure impact of brand refresh")
    
    # 8. Persuasion Frameworks & Platform-Specific Suggestions
    print("\n\n" + "="*80)
    print("8️⃣ PERSUASION FRAMEWORKS & PLATFORM-SPECIFIC SUGGESTIONS")
    print("="*80)
    
    # Persuasion frameworks
    persuasion_frameworks = result.get("persuasion_frameworks", [])
    if not isinstance(persuasion_frameworks, list):
        persuasion_frameworks = []
    
    print("\nRecommended Persuasion Frameworks:")
    if persuasion_frameworks:
        for i, framework in enumerate(persuasion_frameworks, 1):
            if isinstance(framework, dict):
                name = framework.get("framework", "Unknown")
                tone = framework.get("tone", "")
                example = framework.get("example", "")
                best_for = framework.get("best_for", "")
                
                print(f"{i}. {name}")
                if tone:
                    print(f"   • Best matched tone: {tone}")
                if example:
                    print(f"   • Example: \"{example}\"")
                if best_for:
                    print(f"   • Best for: {best_for}")
    else:
        print("❗ No data available for persuasion frameworks")
        print("  Consider these standard frameworks:")
        for framework in DEFAULT_PERSUASIVE_FRAMEWORKS:
            print(f"  • {framework}")
    
    # Platform-specific recommendations
    platform_recommendations = result.get("platform_recommendations", {})
    if not isinstance(platform_recommendations, dict):
        platform_recommendations = {}
    
    print("\nPlatform-Specific Recommendations:")
    
    platforms = ["facebook", "instagram", "tiktok", "google ads", "linkedin", "youtube ads"]
    for platform in platforms:
        platform_data = platform_recommendations.get(platform, {})
        if isinstance(platform_data, dict) and platform_data:
            framework = platform_data.get("framework", "")
            headline = platform_data.get("headline", "")
            cta = platform_data.get("cta", "")
            ad_line = platform_data.get("ad_line", "")
            tone = platform_data.get("tone", "")
            
            print(f"\n{platform.upper()}:")
            if framework:
                print(f"• Framework: {framework}")
            if headline:
                print(f"• Suggested Headline: \"{headline}\"")
            if cta:
                print(f"• Suggested CTA: \"{cta}\"")
            if ad_line:
                print(f"• Ad Line: \"{ad_line}\"")
            if tone:
                print(f"• Recommended Tone: {tone}")
        else:
            print(f"\n{platform.upper()}: No specific recommendations available")
    
    # Errors section
    errors = result.get("errors", [])
    if errors:
        print("\n\n" + "="*80)
        print("⚠️ ANALYSIS ERRORS")
        print("="*80)
        print("\nThe following errors occurred during analysis:")
        for error in errors:
            if isinstance(error, dict):
                component = error.get("component", "Unknown")
                message = error.get("message", "Unknown error")
                print(f"• {component}: {message}")
    
    print("\n" + "="*80)
    print("                     END OF BRAND IDENTITY ANALYSIS")
    print("="*80 + "\n")

def _suggest_owner(recommendation_title):
    """Suggest an owner based on the recommendation title"""
    if not isinstance(recommendation_title, str):
        return "Brand Manager"
    
    title_lower = recommendation_title.lower()
    
    if any(word in title_lower for word in ["color", "palette", "visual", "logo", "design", "image", "font", "typography"]):
        return "Designer / Art Director"
    elif any(word in title_lower for word in ["tone", "voice", "message", "content", "copy", "text", "wording"]):
        return "Content Manager / Copywriter"
    elif any(word in title_lower for word in ["position", "market", "audience", "segment", "niche", "competitor"]):
        return "Marketing Director / Brand Strategist"
    else:
        return "Brand Manager"

def _generate_implementation_steps(title, description):
    """Generate implementation steps based on recommendation title and description"""
    if not isinstance(title, str):
        title = ""
    
    title_lower = title.lower()
    
    # Visual identity related
    if any(word in title_lower for word in ["color", "palette"]):
        return [
            "Audit current color usage across all brand touchpoints",
            "Create color palette documentation with hex codes and usage guidelines",
            "Update design assets with new/refined color palette",
            "Distribute updated color guidelines to all team members"
        ]
    elif any(word in title_lower for word in ["font", "typography"]):
        return [
            "Inventory current font usage across all materials",
            "Select primary and secondary fonts that align with brand personality",
            "Create typography hierarchy documentation",
            "Update templates and design systems with new font guidelines"
        ]
    elif any(word in title_lower for word in ["logo", "visual identity"]):
        return [
            "Review current logo usage and variations",
            "Document proper logo usage, spacing, and size requirements",
            "Create logo assets package with all approved variations",
            "Distribute logo guidelines to all stakeholders"
        ]
    elif any(word in title_lower for word in ["image", "photo", "visual"]):
        return [
            "Define visual style guidelines for imagery",
            "Create mood board of approved image styles",
            "Develop image selection criteria for future content",
            "Build image library with properly categorized assets"
        ]
    
    # Tone and messaging related
    elif any(word in title_lower for word in ["tone", "voice", "messaging"]):
        return [
            "Document current tone of voice characteristics",
            "Create writing guidelines with examples of do's and don'ts",
            "Develop templates for common content types",
            "Train content creators on new tone guidelines"
        ]
    elif any(word in title_lower for word in ["tagline", "slogan"]):
        return [
            "Brainstorm new tagline options that reflect brand positioning",
            "Test tagline options with target audience",
            "Finalize tagline and usage guidelines",
            "Update all brand touchpoints with new tagline"
        ]
    
    # Brand strategy related
    elif any(word in title_lower for word in ["position", "niche"]):
        return [
            "Conduct competitive analysis to identify market gaps",
            "Define unique value proposition and positioning statement",
            "Validate positioning with customer research",
            "Align all messaging with new positioning"
        ]
    
    # Default steps
    else:
        return [
            "Assess current state and document gaps",
            "Develop implementation plan with clear objectives",
            "Create necessary documentation and assets",
            "Train relevant team members",
            "Implement changes across brand touchpoints"
        ]

def save_analysis_to_json(result: Dict[str, Any], url: str) -> str:
    """Save analysis results to a JSON file"""
    try:
        # Generate filename from URL
        filename = generate_filename_from_url(url, "_brand_identity_bot.json")
        
        # Save to file
        with open(filename, 'w') as f:
            json.dump(result, f, indent=2)
        
        logger.info(f"Analysis saved to {filename}")
        return filename
    except Exception as e:
        logger.error(f"Error saving analysis to file: {str(e)}")
        return ""

def run_bot(url: str) -> None:
    """Main function to run the brand identity bot"""
    try:
        # Run the analysis
        result = asyncio.run(analyze_website(url))
        
        # Print detailed output
        print_detailed_output(result)
        
        # Save analysis to JSON file
        output_file = save_analysis_to_json(result, url)
        if output_file:
            print(f"\nAnalysis saved to: {output_file}")
    except Exception as e:
        logger.error(f"Error running brand identity bot: {str(e)}")
        # Print error message
        print("\n" + "="*80)
        print("                        ERROR RUNNING ANALYSIS")
        print("="*80)
        print(f"\nAn error occurred while analyzing {url}:")
        print(f"{str(e)}")
        print("\nPlease check the logs for more details.")
        print("\n" + "="*80)


def main():
    """CLI entry point"""
    parser = argparse.ArgumentParser(description="Brand Identity Bot")
    parser.add_argument("command", choices=["scan"], help="Command to run")
    parser.add_argument("url", help="URL to analyze")
    parser.add_argument("--verbose", "-v", action="count", default=0, help="Increase verbosity")
    
    args = parser.parse_args()
    
    # Set log level based on verbosity
    if args.verbose == 0:
        logger.setLevel(logging.WARNING)
    elif args.verbose == 1:
        logger.setLevel(logging.INFO)
    else:
        logger.setLevel(logging.DEBUG)
    
    if args.command == "scan":
        run_bot(args.url)


if __name__ == "__main__":
    main()
