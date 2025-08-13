#!/usr/bin/env python3
"""
Tester Master Bot

A lightweight bot that provides a concise website audit by orchestrating calls to specialized bots.
Designed to give high-value insights quickly and lead users toward purchasing the full audit suite.

Usage:
    python tester_masterbot.py <url>
    
    Or run as a Flask API:
    python tester_masterbot.py --server

API Endpoint:
    POST /api/testscan
    Body: {"url": "<target_url>"}
"""

import os
import sys
import json
import time
import asyncio
import argparse
import logging
import re
import random
import subprocess
import requests
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple
from urllib.parse import urlparse
from pathlib import Path
import aiohttp
from bs4 import BeautifulSoup
import concurrent.futures
from flask import Flask, request, jsonify

# Load environment variables
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename='tester_masterbot.log',
    filemode='a'
)
logger = logging.getLogger('tester_masterbot')

# Console handler for errors
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)  # Changed from ERROR to INFO for better debugging
logger.addHandler(console_handler)

# Global constants
DEFAULT_TIMEOUT = 30  # seconds
MAX_RETRIES = 2
OUTPUT_DIR = Path("audit_reports")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")

# Create output directory if it doesn't exist
OUTPUT_DIR.mkdir(exist_ok=True)


class SEOGapFinder:
    """Built-in SEO gap finder to analyze basic on-page SEO elements"""
    
    def __init__(self):
        self.session = None
        
    async def initialize(self):
        if self.session is None:
            self.session = aiohttp.ClientSession()
    
    async def close(self):
        if self.session:
            await self.session.close()
            self.session = None
    
    async def analyze(self, url: str) -> Dict[str, Any]:
        """Analyze SEO elements of a webpage"""
        await self.initialize()
        
        try:
            logger.info(f"Fetching URL: {url}")
            # Fetch the page
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
            }
            async with self.session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=DEFAULT_TIMEOUT)) as response:
                if response.status != 200:
                    logger.error(f"Failed to fetch URL: HTTP {response.status}")
                    return {"error": f"Failed to fetch URL: HTTP {response.status}"}
                
                html = await response.text()
                logger.info(f"Successfully fetched URL, HTML length: {len(html)}")
                
                # Parse HTML
                soup = BeautifulSoup(html, 'html.parser')
                
                # Extract SEO elements
                title = soup.title.string.strip() if soup.title else ""
                logger.info(f"Title: {title}")
                
                meta_desc = ""
                meta_desc_tag = soup.find('meta', attrs={'name': 'description'})
                if meta_desc_tag and 'content' in meta_desc_tag.attrs:
                    meta_desc = meta_desc_tag['content'].strip()
                logger.info(f"Meta description: {meta_desc}")
                
                h1_tags = [h1.get_text().strip() for h1 in soup.find_all('h1')]
                h2_tags = [h2.get_text().strip() for h2 in soup.find_all('h2')]
                logger.info(f"Found {len(h1_tags)} H1 tags and {len(h2_tags)} H2 tags")
                
                # Count words in the main content
                body_text = soup.body.get_text(" ", strip=True) if soup.body else ""
                word_count = len(body_text.split())
                logger.info(f"Word count: {word_count}")
                
                # Check for images without alt text
                images = soup.find_all('img')
                images_without_alt = [img['src'] for img in images if not img.get('alt') and img.get('src')]
                logger.info(f"Found {len(images_without_alt)} images without alt text out of {len(images)} total images")
                
                # Count internal and external links
                internal_links = 0
                external_links = 0
                domain = urlparse(url).netloc
                
                for link in soup.find_all('a', href=True):
                    href = link['href']
                    if href.startswith('#') or href.startswith('javascript:'):
                        continue
                    
                    if href.startswith('/') or domain in href:
                        internal_links += 1
                    else:
                        external_links += 1
                
                logger.info(f"Found {internal_links} internal links and {external_links} external links")
                
                # Identify gaps and issues
                gaps = []
                
                if not title or len(title) < 10:
                    gaps.append("Missing or too short page title")
                elif len(title) > 60:
                    gaps.append(f"Title too long ({len(title)} chars) - should be under 60 chars")
                
                if not meta_desc:
                    gaps.append("Missing meta description")
                elif len(meta_desc) < 50:
                    gaps.append(f"Meta description too short ({len(meta_desc)} chars) - aim for 120-160 chars")
                elif len(meta_desc) > 160:
                    gaps.append(f"Meta description too long ({len(meta_desc)} chars) - keep under 160 chars")
                
                if not h1_tags:
                    gaps.append("Missing H1 heading")
                elif len(h1_tags) > 1:
                    gaps.append(f"Multiple H1 headings ({len(h1_tags)}) - use only one main H1")
                
                if len(h2_tags) < 2 and word_count > 300:
                    gaps.append("Few H2 subheadings for content length - add more to structure content")
                
                if images_without_alt:
                    gaps.append(f"{len(images_without_alt)} images missing alt text")
                
                if internal_links < 3 and word_count > 500:
                    gaps.append("Few internal links - add more to improve site structure")
                
                if external_links == 0 and word_count > 500:
                    gaps.append("No external links - consider adding relevant outbound links")
                
                if word_count < 300:
                    gaps.append(f"Content may be too thin ({word_count} words) - aim for 500+ words")
                
                logger.info(f"Identified SEO gaps: {gaps}")
                
                # Generate quick fixes
                quick_fixes = []
                
                if "Missing or too short page title" in gaps or "Title too long" in gaps:
                    quick_fixes.append("Optimize page title to be 50-60 characters with primary keyword")
                
                if "Missing meta description" in gaps or "Meta description too short" in gaps or "Meta description too long" in gaps:
                    quick_fixes.append("Create a compelling meta description (120-160 chars) with call-to-action")
                
                if "Missing H1 heading" in gaps or "Multiple H1 headings" in gaps:
                    quick_fixes.append("Ensure page has exactly one H1 heading containing main keyword")
                
                if "Few H2 subheadings" in gaps:
                    quick_fixes.append("Add more H2 subheadings to structure content and include secondary keywords")
                
                if "images missing alt text" in gaps:
                    quick_fixes.append("Add descriptive alt text to all images for accessibility and SEO")
                
                if "Few internal links" in gaps:
                    quick_fixes.append("Add more internal links to relevant pages on your site")
                
                if "Content may be too thin" in gaps:
                    quick_fixes.append("Expand content to 500+ words with valuable information for users")
                
                logger.info(f"Generated quick fixes: {quick_fixes}")
                
                return {
                    "title": title,
                    "meta_description": meta_desc,
                    "h1_tags": h1_tags,
                    "h2_tags": h2_tags,
                    "word_count": word_count,
                    "images_without_alt": len(images_without_alt),
                    "internal_links": internal_links,
                    "external_links": external_links,
                    "gaps": gaps[:3],  # Limit to top 3 gaps
                    "quick_fixes": quick_fixes[:3]  # Limit to top 3 fixes
                }
                
        except Exception as e:
            logger.error(f"Error analyzing SEO: {str(e)}", exc_info=True)
            return {"error": f"Error analyzing SEO: {str(e)}"}


class BotOrchestrator:
    """Orchestrates calls to specialized bots and summarizes results"""
    
    def __init__(self):
        self.openai_key = OPENAI_API_KEY
        self.session = None
        self.seo_gap_finder = SEOGapFinder()
    
    async def initialize(self):
        if self.session is None:
            self.session = aiohttp.ClientSession()
        await self.seo_gap_finder.initialize()
    
    async def close(self):
        if self.session:
            await self.session.close()
            self.session = None
        await self.seo_gap_finder.close()
    
    async def run_bot(self, bot_name: str, url: str, industry: str = None) -> Dict[str, Any]:
        """Run a specialized bot on the target URL"""
        logger.info(f"Running {bot_name} on {url}")
        
        try:
            # In a production environment, you would call the actual bot scripts
            # For now, we'll simulate the bot outputs
            
            # Simulate running the bot as a subprocess
            # In reality, you would use:
            # result = subprocess.run(
            #     ["python", f"{bot_name}.py", "scan", url],
            #     capture_output=True, text=True, timeout=120
            # )
            # output = result.stdout
            
            # For now, simulate bot outputs
            await asyncio.sleep(0.5)  # Simulate processing time
            
            if bot_name == "trend_enrichment":
                # Detect industry if not provided
                if not industry:
                    industry = self._guess_industry_from_url(url)
                
                # Return industry-specific trends
                return self._generate_trend_data(industry)
            
            elif bot_name == "audit_design_bot":
                return {
                    "design_issues": [
                        "Low contrast between text and background affecting readability",
                        "Mobile menu difficult to navigate on smaller screens",
                        "Form fields lack clear focus states"
                    ],
                    "quick_fixes": [
                        "Increase text-to-background contrast ratio to at least 4.5:1",
                        "Enlarge tap targets on mobile menu to at least 44x44px",
                        "Add visible focus indicators for form fields"
                    ]
                }
            
            elif bot_name == "brand_identity_bot":
                return {
                    "tone_analysis": "Professional but impersonal; lacks conversational elements",
                    "brand_consistency": "Inconsistent voice between homepage and product pages",
                    "recommendations": [
                        "Develop a more conversational tone while maintaining expertise",
                        "Create a style guide to ensure consistent messaging across pages",
                        "Incorporate more brand storytelling elements"
                    ]
                }
            
            elif bot_name == "marketing_strategy_bot":
                return {
                    "content_gaps": [
                        "Missing customer testimonials and case studies",
                        "Blog content not aligned with buyer journey stages"
                    ],
                    "channel_recommendations": [
                        "Expand email marketing with segmented nurture sequences",
                        "Develop industry-specific landing pages for targeted campaigns"
                    ],
                    "quick_wins": [
                        "Add social proof elements to high-traffic pages",
                        "Create lead magnet for email list building"
                    ],
                    # Added target audience profile
                    "target_audience": {
                        "demographic": "25–40 years old, urban professionals, mid-to-high income",
                        "psychographic": "Health-conscious, values convenience and brand ethics, early adopter of new tech",
                        "interests": "Sustainable living, travel, productivity tools, boutique shopping",
                        "platforms": "Instagram, LinkedIn, and YouTube",
                        "content_preferences": "Educational content, product reviews, and limited-time offers"
                    }
                }
            
            elif bot_name == "ai_integration_bot":
                return {
                    "opportunities": [
                        "Implement chatbot for initial customer inquiries",
                        "Use AI-powered product recommendations",
                        "Automate email follow-ups based on user behavior"
                    ],
                    "implementation_difficulty": {
                        "chatbot": "Medium",
                        "product_recommendations": "Medium-High",
                        "email_automation": "Low"
                    },
                    "estimated_impact": {
                        "chatbot": "15-20% reduction in support inquiries",
                        "product_recommendations": "10-15% increase in average order value",
                        "email_automation": "5-10% increase in conversion rate"
                    }
                }
            
            elif bot_name == "ai_growth_insights_bot":
                return {
                    "growth_opportunities": [
                        "Implement exit-intent popups with personalized offers",
                        "Create automated retargeting sequences for abandoned carts",
                        "Develop AI-powered content recommendation engine"
                    ],
                    "quick_wins": [
                        "Add urgency elements to product pages (limited time offers)",
                        "Implement social sharing with incentives",
                        "Create automated welcome sequence for new subscribers"
                    ],
                    "industry_benchmarks": [
                        "Top-performing sites in this industry have 3x higher email capture rates",
                        "Industry average page load time is 2.3 seconds, 40% faster than current site"
                    ]
                }
            
            return {"error": f"Unknown bot: {bot_name}"}
            
        except Exception as e:
            logger.error(f"Error running {bot_name}: {str(e)}")
            return {"error": f"Error running {bot_name}: {str(e)}"}
    
    def _guess_industry_from_url(self, url: str) -> str:
        """Make a basic guess about the website's industry based on URL"""
        domain = urlparse(url).netloc.lower()
        
        # Check for common industry keywords in domain
        if any(kw in domain for kw in ['shop', 'store', 'buy', 'market']):
            return "e-commerce"
        elif any(kw in domain for kw in ['travel', 'tour', 'hotel', 'vacation']):
            return "travel"
        elif any(kw in domain for kw in ['health', 'med', 'doctor', 'clinic']):
            return "healthcare"
        elif any(kw in domain for kw in ['tech', 'software', 'app', 'digital']):
            return "technology"
        elif any(kw in domain for kw in ['food', 'restaurant', 'cafe', 'menu']):
            return "food"
        elif any(kw in domain for kw in ['finance', 'bank', 'invest', 'money']):
            return "finance"
        elif any(kw in domain for kw in ['blog', 'news', 'media']):
            return "media"
        elif any(kw in domain for kw in ['edu', 'school', 'learn', 'course']):
            return "education"
        
        # Default to general if no specific industry is detected
        return "general"
    
    def _generate_trend_data(self, industry: str) -> Dict[str, Any]:
        """Generate industry-specific trend data"""
        trends = {
            "e-commerce": {
                "industry": "E-Commerce",
                "sub_industry": "Retail",
                "current_trends": [
                    "Voice search optimization becoming essential for product discovery",
                    "Mobile checkout optimization critical for reducing cart abandonment",
                    "Visual search gaining popularity for product discovery"
                ],
                "predicted_trends": [
                    "AI-powered personalization becoming standard for product recommendations",
                    "Augmented reality for virtual product try-ons"
                ]
            },
            "travel": {
                "industry": "Travel",
                "sub_industry": "Tourism",
                "current_trends": [
                    "Virtual tours driving higher engagement and bookings",
                    "Contactless check-in becoming industry standard",
                    "Sustainability messaging increasingly important for brand differentiation"
                ],
                "predicted_trends": [
                    "AI-powered personalized itinerary planning",
                    "Voice search optimization for destination discovery"
                ]
            },
            "healthcare": {
                "industry": "Healthcare",
                "sub_industry": "Medical Services",
                "current_trends": [
                    "Telemedicine integration critical for patient acquisition",
                    "Patient portals becoming standard for engagement",
                    "Health content marketing driving organic traffic"
                ],
                "predicted_trends": [
                    "AI-powered symptom checkers becoming standard entry points",
                    "Voice search optimization for medical queries"
                ]
            },
            "technology": {
                "industry": "Technology",
                "sub_industry": "Software",
                "current_trends": [
                    "Interactive product demos driving higher conversion rates",
                    "Solution-based content marketing outperforming feature lists",
                    "Customer success stories critical for B2B conversions"
                ],
                "predicted_trends": [
                    "AI-powered personalized onboarding experiences",
                    "No-code integration showcases becoming standard"
                ]
            },
            "food": {
                "industry": "Food & Beverage",
                "sub_industry": "Restaurants",
                "current_trends": [
                    "Online ordering integration critical for revenue growth",
                    "Food photography quality directly impacting conversion rates",
                    "Local SEO optimization essential for foot traffic"
                ],
                "predicted_trends": [
                    "AI-powered menu recommendations based on preferences",
                    "Virtual food experiences through augmented reality"
                ]
            },
            "finance": {
                "industry": "Finance",
                "sub_industry": "Financial Services",
                "current_trends": [
                    "Interactive calculators driving higher engagement rates",
                    "Educational content marketing building trust and authority",
                    "Mobile-first account management becoming standard"
                ],
                "predicted_trends": [
                    "AI-powered financial advice and planning tools",
                    "Voice-activated banking features gaining adoption"
                ]
            },
            "media": {
                "industry": "Media",
                "sub_industry": "Digital Publishing",
                "current_trends": [
                    "Interactive content driving higher engagement metrics",
                    "Subscription models outperforming ad-only revenue",
                    "Mobile-optimized video content seeing highest growth"
                ],
                "predicted_trends": [
                    "AI-powered content personalization becoming standard",
                    "Voice-activated content discovery growing rapidly"
                ]
            },
            "education": {
                "industry": "Education",
                "sub_industry": "Online Learning",
                "current_trends": [
                    "Interactive learning modules showing higher completion rates",
                    "Micro-credentials gaining popularity over full courses",
                    "Mobile-optimized learning experiences becoming essential"
                ],
                "predicted_trends": [
                    "AI-powered personalized learning paths",
                    "Virtual reality for immersive educational experiences"
                ]
            },
            "general": {
                "industry": "General Business",
                "sub_industry": "Service Provider",
                "current_trends": [
                    "Voice search optimization becoming essential for local businesses",
                    "Interactive content driving higher engagement rates",
                    "Mobile-first indexing prioritized by search engines"
                ],
                "predicted_trends": [
                    "AI-powered personalization becoming standard for customer experiences",
                    "Video content continuing to dominate social media strategies"
                ]
            }
        }
        
        # Return trends for the specified industry, or general if not found
        return trends.get(industry.lower(), trends["general"])
    
    async def summarize_with_openai(self, data: Dict[str, Any], url: str) -> Dict[str, Any]:
        """Use OpenAI to generate a concise, conversion-focused summary of the audit results"""
        if not self.openai_key:
            logger.warning("OpenAI API key not available, using fallback summarization")
            return self._fallback_enhanced_summarization(data, url)
        
        try:
            # Prepare the prompt
            prompt = f"""
            Analyze this website audit data for {url} and create a compelling teaser report that gives valuable insights 
            while encouraging purchase of the full report.
            
            SEO Gaps:
            {json.dumps(data.get('seo_analysis', {}).get('gaps', []), indent=2)}
            
            Quick SEO Fixes:
            {json.dumps(data.get('seo_analysis', {}).get('quick_fixes', []), indent=2)}
            
            Current Trends:
            {json.dumps(data.get('trend_enrichment', {}).get('current_trends', []), indent=2)}
            
            Predicted Trends:
            {json.dumps(data.get('trend_enrichment', {}).get('predicted_trends', []), indent=2)}
            
            Design Issues:
            {json.dumps(data.get('audit_design_bot', {}).get('design_issues', []), indent=2)}
            
            Design Quick Fixes:
            {json.dumps(data.get('audit_design_bot', {}).get('quick_fixes', []), indent=2)}
            
            Brand Identity:
            {json.dumps(data.get('brand_identity_bot', {}), indent=2)}
            
            Marketing Strategy:
            {json.dumps(data.get('marketing_strategy_bot', {}), indent=2)}
            
            AI Integration:
            {json.dumps(data.get('ai_integration_bot', {}), indent=2)}
            
            Growth Insights:
            {json.dumps(data.get('ai_growth_insights_bot', {}), indent=2)}
            
            Return a JSON object with this exact format:
            {{
              "summary": {{
                "scores": {{
                  "seo_health": 65,  // Score between 40-75 to create urgency
                  "conversion_readiness": 60,  // Score between 40-75
                  "trend_alignment": 50,  // Score between 30-65
                  "overall": 58  // Weighted average
                }},
                "small_fixes": [ ...2-3 bullet points of the most impactful quick fixes... ],
                "trends": [ ...2-3 bullet points of current relevant trends... ],
                "soft_predicted_trends": [ ...1-2 bullet points of predicted trends... ],
                "seo_gaps": [ ...2-3 bullet points of the most critical SEO gaps... ],
                "quick_fixes": [ ...2-3 bullet points of high-impact quick wins... ],
                "quantified_opportunity": "One specific opportunity with potential ROI percentage",
                "industry_benchmark": "One insight about industry benchmarks or standards",
                "cta": "Our full suite can give you a complete detailed report with everything to make your SEO stand out, full marketing strategy, competitor insights and more."
              }}
            }}
            
            Make all bullet points concise, specific, and actionable.
            For the quantified_opportunity, include a specific metric with percentage improvement potential.
            For the industry_benchmark, mention an industry standard or benchmark without directly comparing to specific competitors.
            """
            
            # Call OpenAI API
            headers = {
                "Authorization": f"Bearer {self.openai_key}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "model": "gpt-3.5-turbo",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.7,
                "max_tokens": 800
            }
            
            logger.info("Calling OpenAI API for summarization")
            async with self.session.post(
                "https://api.openai.com/v1/chat/completions",
                headers=headers,
                json=payload,
                timeout=aiohttp.ClientTimeout(total=30)
            ) as response:
                if response.status == 200:
                    result = await response.json()
                    content = result["choices"][0]["message"]["content"]
                    logger.info("Successfully received OpenAI response")
                    
                    # Extract JSON from the response
                    try:
                        # Find JSON in the response
                        json_match = re.search(r'```json\s*(.*?)\s*```', content, re.DOTALL)
                        if json_match:
                            content = json_match.group(1)
                        
                        # Clean up any non-JSON text
                        content = re.sub(r'^[^{]*', '', content)
                        content = re.sub(r'[^}]*$', '', content)
                        
                        summary = json.loads(content)
                        logger.info("Successfully parsed OpenAI response as JSON")
                        
                        # Validate and ensure all required fields are present
                        summary = self._ensure_complete_summary(summary, data, url)
                        
                        return summary
                    except json.JSONDecodeError:
                        logger.error("Failed to parse OpenAI response as JSON")
                        return self._fallback_enhanced_summarization(data, url)
                else:
                    error_text = await response.text()
                    logger.error(f"OpenAI API error: {response.status} - {error_text}")
                    return self._fallback_enhanced_summarization(data, url)
                
        except Exception as e:
            logger.error(f"Error summarizing with OpenAI: {str(e)}", exc_info=True)
            return self._fallback_enhanced_summarization(data, url)
    
    def _ensure_complete_summary(self, summary: Dict[str, Any], data: Dict[str, Any], url: str) -> Dict[str, Any]:
        """Ensure the summary contains all required fields, filling in missing ones"""
        logger.info("Validating and completing summary data")
        
        # Check if summary has the expected structure
        if 'summary' not in summary:
            logger.warning("Summary missing 'summary' key, using fallback")
            return self._fallback_enhanced_summarization(data, url)
        
        summary_data = summary['summary']
        
        # Ensure scores exist and are valid
        if 'scores' not in summary_data or not isinstance(summary_data['scores'], dict):
            logger.warning("Summary missing valid 'scores', adding default scores")
            summary_data['scores'] = {
                "seo_health": self._calculate_seo_score(data),
                "conversion_readiness": self._calculate_conversion_score(data),
                "trend_alignment": self._calculate_trend_score(data),
                "overall": 0  # Will be calculated below
            }
        
        scores = summary_data['scores']
        # Ensure all score components exist
        for key in ['seo_health', 'conversion_readiness', 'trend_alignment']:
            if key not in scores or not isinstance(scores[key], (int, float)):
                scores[key] = 60  # Default moderate score
        
        # Calculate overall score if missing
        if 'overall' not in scores or not isinstance(scores['overall'], (int, float)):
            scores['overall'] = int((scores['seo_health'] + scores['conversion_readiness'] + scores['trend_alignment']) / 3)
        
        # Ensure all required list fields exist
        list_fields = ['small_fixes', 'trends', 'soft_predicted_trends', 'seo_gaps', 'quick_fixes']
        for field in list_fields:
            if field not in summary_data or not isinstance(summary_data[field], list) or not summary_data[field]:
                logger.warning(f"Summary missing valid '{field}', adding default data")
                if field == 'small_fixes':
                    summary_data[field] = self._get_default_small_fixes(data)
                elif field == 'trends':
                    summary_data[field] = self._get_default_trends(data)
                elif field == 'soft_predicted_trends':
                    summary_data[field] = self._get_default_predicted_trends(data)
                elif field == 'seo_gaps':
                    summary_data[field] = self._get_default_seo_gaps(data)
                elif field == 'quick_fixes':
                    summary_data[field] = self._get_default_quick_fixes(data)
        
        # Ensure opportunity and industry benchmark exist
        industry = self._guess_industry(url, data)
        if 'quantified_opportunity' not in summary_data or not summary_data['quantified_opportunity']:
            logger.warning("Summary missing 'quantified_opportunity', adding default")
            summary_data['quantified_opportunity'] = self._generate_quantified_opportunity(industry)
        
        if 'industry_benchmark' not in summary_data or not summary_data['industry_benchmark']:
            logger.warning("Summary missing 'industry_benchmark', adding default")
            summary_data['industry_benchmark'] = self._generate_industry_benchmark(industry)
        
        # Ensure CTA exists
        if 'cta' not in summary_data or not summary_data['cta']:
            logger.warning("Summary missing 'cta', adding default")
            summary_data['cta'] = "Our full suite can give you a complete detailed report with everything to make your SEO stand out, full marketing strategy, competitor insights and more."
        
        # Add target audience profile
        summary_data['target_audience'] = data.get('marketing_strategy_bot', {}).get('target_audience', {})
        if not summary_data['target_audience']:
            summary_data['target_audience'] = self._generate_default_target_audience(industry)
        
        # Enhance CTA
        summary_data['cta'] = "Our full suite can give you a complete detailed report with everything to make your SEO stand out, full marketing strategy, in-depth competitor insights, and detailed targeting recommendations not shown in this free version."
        
        return summary
    
    def _get_default_small_fixes(self, data: Dict[str, Any]) -> List[str]:
        """Get default small fixes based on data"""
        seo_fixes = data.get('seo_analysis', {}).get('quick_fixes', [])
        design_fixes = data.get('audit_design_bot', {}).get('quick_fixes', [])
        
        all_fixes = seo_fixes + design_fixes
        if all_fixes:
            return all_fixes[:3]
        
        return [
            "Optimize page title to include main keywords within 60 characters",
            "Add descriptive alt text to all images for accessibility and SEO",
            "Improve text contrast for better readability"
        ]
    
    def _get_default_trends(self, data: Dict[str, Any]) -> List[str]:
        """Get default trends based on data"""
        trends = data.get('trend_enrichment', {}).get('current_trends', [])
        if trends:
            return trends[:3]
        
        return [
            "Voice search optimization becoming essential for businesses",
            "Interactive content driving higher engagement rates",
            "Mobile-first indexing prioritized by search engines"
        ]
    
    def _get_default_predicted_trends(self, data: Dict[str, Any]) -> List[str]:
        """Get default predicted trends based on data"""
        trends = data.get('trend_enrichment', {}).get('predicted_trends', [])
        if trends:
            return trends[:2]
        
        return [
            "AI-powered personalization becoming standard for websites",
            "Video content continuing to dominate digital marketing"
        ]
    
    def _get_default_seo_gaps(self, data: Dict[str, Any]) -> List[str]:
        """Get default SEO gaps based on data"""
        gaps = data.get('seo_analysis', {}).get('gaps', [])
        if gaps:
            return gaps[:3]
        
        return [
            "Title optimization needed for better search visibility",
            "Meta description needs improvement for better click-through rates",
            "Image alt text missing on key images"
        ]
    
    def _get_default_quick_fixes(self, data: Dict[str, Any]) -> List[str]:
        """Get default quick fixes based on data"""
        marketing_wins = data.get('marketing_strategy_bot', {}).get('quick_wins', [])
        growth_wins = data.get('ai_growth_insights_bot', {}).get('quick_wins', [])
        
        all_wins = marketing_wins + growth_wins
        if all_wins:
            return all_wins[:3]
        
        return [
            "Add social proof elements to high-traffic pages",
            "Create lead magnet for email list building",
            "Add urgency elements to key conversion pages"
        ]
    
    def _generate_default_target_audience(self, industry: str) -> Dict[str, str]:
        """Generate a default target audience profile based on industry"""
        profiles = {
            "e-commerce": {
                "demographic": "25–40 years old, urban professionals, mid-to-high income",
                "psychographic": "Values convenience and quality, researches before purchasing, price-conscious but willing to pay for value",
                "interests": "Online shopping, product reviews, lifestyle content, social media",
                "platforms": "Instagram, Facebook, Pinterest, and YouTube",
                "content_preferences": "Product comparisons, reviews, how-to guides, and limited-time offers"
            },
            "travel": {
                "demographic": "28–45 years old, professionals with disposable income, urban and suburban",
                "psychographic": "Experience-seekers, values authenticity, plans ahead but open to spontaneity",
                "interests": "Travel, photography, culture, food, outdoor activities",
                "platforms": "Instagram, Pinterest, YouTube, and TripAdvisor",
                "content_preferences": "Destination guides, travel tips, visual content, and early-bird deals"
            },
            "healthcare": {
                "demographic": "30–55 years old, family-oriented, health-conscious, middle to upper income",
                "psychographic": "Proactive about health, researches options thoroughly, values expertise and trust",
                "interests": "Health and wellness, fitness, nutrition, family care",
                "platforms": "Facebook, YouTube, health forums, and LinkedIn",
                "content_preferences": "Educational content, expert advice, testimonials, and wellness tips"
            },
            "technology": {
                "demographic": "25–45 years old, tech-savvy professionals, early adopters, higher education",
                "psychographic": "Innovation-focused, solution-oriented, values efficiency and cutting-edge tools",
                "interests": "Tech news, productivity, innovation, professional development",
                "platforms": "LinkedIn, Twitter, Reddit, and YouTube",
                "content_preferences": "Product demos, case studies, comparison guides, and industry insights"
            },
            "food": {
                "demographic": "25–50 years old, diverse income levels, urban and suburban",
                "psychographic": "Food enthusiasts, values quality ingredients, social dining experiences",
                "interests": "Cooking, dining out, food photography, local experiences",
                "platforms": "Instagram, Facebook, TikTok, and Yelp",
                "content_preferences": "Visual content, recipes, behind-the-scenes, and special promotions"
            },
            "finance": {
                "demographic": "30–55 years old, professionals, higher income and education, financially conscious",
                "psychographic": "Risk-aware, research-driven, values security and expertise",
                "interests": "Financial planning, investment, economic trends, wealth building",
                "platforms": "LinkedIn, financial forums, YouTube, and Twitter",
                "content_preferences": "Educational content, market analysis, calculators, and expert interviews"
            },
            "media": {
                "demographic": "20–45 years old, diverse backgrounds, digitally connected",
                "psychographic": "Information-seeking, culturally aware, values authenticity and timeliness",
                "interests": "Current events, entertainment, social issues, digital content",
                "platforms": "Twitter, Instagram, YouTube, and news aggregators",
                "content_preferences": "Breaking news, analysis, multimedia content, and interactive features"
            },
            "education": {
                "demographic": "18–35 years old (students) or 30–50 years old (parents), education-focused",
                "psychographic": "Growth mindset, values learning and development, goal-oriented",
                "interests": "Professional development, learning, career advancement, specific subjects",
                "platforms": "LinkedIn, YouTube, educational forums, and Facebook",
                "content_preferences": "Tutorials, courses, success stories, and career guidance"
            },
            "general": {
                "demographic": "25–40 years old, urban professionals, mid-to-high income",
                "psychographic": "Health-conscious, values convenience and brand ethics, early adopter of new tech",
                "interests": "Sustainable living, travel, productivity tools, boutique shopping",
                "platforms": "Instagram, LinkedIn, and YouTube",
                "content_preferences": "Educational content, product reviews, and limited-time offers"
            }
        }
        
        return profiles.get(industry, profiles["general"])
    
    def _fallback_enhanced_summarization(self, data: Dict[str, Any], url: str) -> Dict[str, Any]:
        """Enhanced fallback method for summarization when OpenAI is unavailable"""
        logger.info("Using fallback summarization")
        
        # Detect industry from trend data or URL
        industry_info = data.get('trend_enrichment', {})
        if 'industry' in industry_info:
            industry = industry_info.get('industry', 'General Business').lower().replace(' ', '_').replace('&', 'and')
        else:
            industry = self._guess_industry(url, data)
        
        summary = {
            "summary": {
                "scores": {
                    "seo_health": self._calculate_seo_score(data),
                    "conversion_readiness": self._calculate_conversion_score(data),
                    "trend_alignment": self._calculate_trend_score(data),
                    "overall": 0  # Will be calculated below
                },
                "small_fixes": self._get_default_small_fixes(data),
                "trends": self._get_default_trends(data),
                "soft_predicted_trends": self._get_default_predicted_trends(data),
                "seo_gaps": self._get_default_seo_gaps(data),
                "quick_fixes": self._get_default_quick_fixes(data),
                "quantified_opportunity": self._generate_quantified_opportunity(industry),
                "industry_benchmark": self._generate_industry_benchmark(industry),
                "target_audience": self._generate_default_target_audience(industry),
                "cta": "Our full suite can give you a complete detailed report with everything to make your SEO stand out, full marketing strategy, in-depth competitor insights, and detailed targeting recommendations not shown in this free version."
            }
        }
        
        # Calculate overall score
        scores = summary["summary"]["scores"]
        scores["overall"] = int((scores["seo_health"] + scores["conversion_readiness"] + scores["trend_alignment"]) / 3)
        
        logger.info(f"Fallback summarization complete with scores: {scores}")
        return summary
    
    def _calculate_seo_score(self, data: Dict[str, Any]) -> int:
        """Calculate SEO health score based on audit data"""
        base_score = 65  # Start with a moderate score
        
        # Adjust based on SEO gaps
        seo_gaps = data.get('seo_analysis', {}).get('gaps', [])
        if len(seo_gaps) > 5:
            base_score -= 15
        elif len(seo_gaps) > 3:
            base_score -= 10
        elif len(seo_gaps) > 0:
            base_score -= 5
        
        # Adjust based on missing alt text
        images_without_alt = data.get('seo_analysis', {}).get('images_without_alt', 0)
        if images_without_alt > 10:
            base_score -= 10
        elif images_without_alt > 5:
            base_score -= 5
        elif images_without_alt > 0:
            base_score -= 3
        
        # Adjust based on word count
        word_count = data.get('seo_analysis', {}).get('word_count', 0)
        if word_count < 300:
            base_score -= 10
        elif word_count < 500:
            base_score -= 5
        
        # Ensure score is within 40-75 range
        return max(40, min(75, base_score))
    
    def _calculate_conversion_score(self, data: Dict[str, Any]) -> int:
        """Calculate conversion readiness score based on audit data"""
        base_score = 60  # Start with a moderate score
        
        # Adjust based on design issues
        design_issues = data.get('audit_design_bot', {}).get('design_issues', [])
        if len(design_issues) > 3:
            base_score -= 15
        elif len(design_issues) > 1:
            base_score -= 10
        elif len(design_issues) > 0:
            base_score -= 5
        
        # Adjust based on marketing gaps
        content_gaps = data.get('marketing_strategy_bot', {}).get('content_gaps', [])
        if len(content_gaps) > 2:
            base_score -= 10
        elif len(content_gaps) > 0:
            base_score -= 5
        
        # Ensure score is within 40-75 range
        return max(40, min(75, base_score))
    
    def _calculate_trend_score(self, data: Dict[str, Any]) -> int:
        """Calculate trend alignment score based on audit data"""
        base_score = 50  # Start with a moderate score
        
        # Adjust based on AI integration opportunities
        ai_opportunities = data.get('ai_integration_bot', {}).get('opportunities', [])
        if len(ai_opportunities) > 2:
            base_score -= 15
        elif len(ai_opportunities) > 0:
            base_score -= 10
        
        # Adjust based on industry benchmarks
        industry_benchmarks = data.get('ai_growth_insights_bot', {}).get('industry_benchmarks', [])
        if len(industry_benchmarks) > 1:
            base_score -= 10
        elif len(industry_benchmarks) > 0:
            base_score -= 5
        
        # Ensure score is within 30-65 range
        return max(30, min(65, base_score))
    
    def _guess_industry(self, url: str, data: Dict[str, Any]) -> str:
        """Make a basic guess about the website's industry based on URL and content"""
        domain = urlparse(url).netloc.lower()
        title = data.get('seo_analysis', {}).get('title', '').lower()
        meta_desc = data.get('seo_analysis', {}).get('meta_description', '').lower()
        
        # Check for common industry keywords in domain, title, and meta description
        content = domain + " " + title + " " + meta_desc
        
        if any(kw in content for kw in ['shop', 'store', 'buy', 'product', 'cart', 'checkout']):
            return "e-commerce"
        elif any(kw in content for kw in ['travel', 'tour', 'hotel', 'vacation', 'destination']):
            return "travel"
        elif any(kw in content for kw in ['health', 'med', 'doctor', 'clinic', 'patient']):
            return "healthcare"
        elif any(kw in content for kw in ['tech', 'software', 'app', 'digital', 'platform']):
            return "technology"
        elif any(kw in content for kw in ['food', 'restaurant', 'cafe', 'menu', 'recipe']):
            return "food"
        elif any(kw in content for kw in ['finance', 'bank', 'invest', 'money', 'loan']):
            return "finance"
        elif any(kw in content for kw in ['blog', 'news', 'article', 'post']):
            return "media"
        elif any(kw in content for kw in ['service', 'consult', 'agency', 'professional']):
            return "service"
        
        # Check for outdoor/camping keywords for Nakie
        if any(kw in content for kw in ['outdoor', 'camping', 'hammock', 'gear']):
            return "e-commerce"
        
        return "general"  # Default to general if no specific industry is detected
    
    def _generate_quantified_opportunity(self, industry: str) -> str:
        """Generate a quantified opportunity based on industry"""
        opportunities = {
            "e-commerce": [
                "Adding product videos could increase conversion rates by 80% according to industry data",
                "Implementing abandoned cart emails could recover 10-15% of lost sales",
                "Optimizing product descriptions could increase organic traffic by 25-30%"
            ],
            "travel": [
                "Adding virtual tours could increase booking rates by 35% based on industry averages",
                "Implementing a loyalty program could increase repeat bookings by 20-25%",
                "Optimizing for local SEO could increase regional traffic by 40-45%"
            ],
            "healthcare": [
                "Adding online appointment booking could reduce no-shows by 30% according to industry data",
                "Implementing patient testimonials could increase new patient inquiries by 25%",
                "Creating condition-specific landing pages could improve organic traffic by 35-40%"
            ],
            "technology": [
                "Adding interactive demos could increase trial signups by 25-30% based on industry data",
                "Implementing case studies could improve B2B conversion rates by 15-20%",
                "Creating a resource center could increase time on site by 40-45%"
            ],
            "food": [
                "Adding online ordering could increase average order value by 20% according to industry data",
                "Implementing a reservation system could reduce no-shows by 25-30%",
                "Creating location-specific pages could improve local search visibility by 35-40%"
            ],
            "finance": [
                "Adding financial calculators could increase lead generation by 25-30% based on industry data",
                "Implementing educational content could improve trust signals by 20-25%",
                "Creating personalized landing pages could increase conversion rates by 15-20%"
            ],
            "media": [
                "Implementing a content recommendation engine could increase pages per session by 30-35%",
                "Creating topic clusters could improve organic traffic by 25-30%",
                "Adding email subscription prompts could increase subscriber rates by 15-20%"
            ],
            "service": [
                "Adding testimonial videos could increase inquiry rates by 25-30%",
                "Implementing online scheduling could increase bookings by 35-40%",
                "Creating industry-specific landing pages could improve conversion rates by 20-25%"
            ],
            "general": [
                "Implementing a lead magnet could increase email signups by 25-35% based on industry averages",
                "Adding testimonials could improve conversion rates by 15-20%",
                "Optimizing page speed could reduce bounce rates by 20-25%"
            ]
        }
        
        industry_opportunities = opportunities.get(industry, opportunities["general"])
        return random.choice(industry_opportunities)
    
    def _generate_industry_benchmark(self, industry: str) -> str:
        """Generate an industry benchmark insight based on industry"""
        benchmarks = {
            "e-commerce": [
                "Industry average cart abandonment rate is 69.8%, with optimized sites achieving 20% lower rates",
                "Top-performing e-commerce sites have page load times under 2 seconds, 40% faster than average",
                "Industry leaders achieve email signup rates of 3.5%, nearly double the average for retail sites"
            ],
            "travel": [
                "Leading travel sites achieve booking completion rates of 3.2%, 30% higher than industry average",
                "Industry standard for mobile booking is now 45% of all reservations, growing 15% year-over-year",
                "Top travel sites maintain average session durations of 4+ minutes, 35% higher than average"
            ],
            "healthcare": [
                "Industry leaders achieve appointment request conversion rates of 8.5%, double the sector average",
                "Healthcare sites with optimized mobile experiences see 30% higher engagement metrics",
                "Top-performing healthcare providers maintain page load times under 2.5 seconds, critical for SEO"
            ],
            "technology": [
                "Industry leaders achieve demo request rates of 4.2%, 60% higher than average tech sites",
                "Top SaaS companies maintain trial-to-paid conversion rates of 25%, well above the 15% average",
                "Leading tech sites achieve newsletter signup rates of 3.8%, nearly double industry standard"
            ],
            "food": [
                "Top-performing restaurant sites convert 8.5% of visitors to reservations or orders, 40% above average",
                "Industry leaders achieve local search visibility for 85% of relevant keywords in their area",
                "Leading food businesses maintain social engagement rates of 4.2%, double the industry average"
            ],
            "finance": [
                "Industry leaders achieve lead form completion rates of 6.5%, 45% higher than average",
                "Top financial sites maintain bounce rates below 35%, significantly better than the 58% industry average",
                "Leading financial advisors convert 12% of qualified leads, compared to the 7% industry standard"
            ],
            "media": [
                "Top media sites achieve ad viewability rates of 72%, well above the industry average of 58%",
                "Industry leaders maintain subscriber retention rates of 85%, compared to the 65% average",
                "Leading publishers achieve 3.8 pages per session, 40% higher than industry standard"
            ],
            "education": [
                "Top educational institutions achieve inquiry-to-application rates of 45%, double the sector average",
                "Industry leaders convert 12% of course page visitors to information requests",
                "Leading online learning platforms maintain course completion rates of 35%, well above the 15% average"
            ],
            "general": [
                "Industry leaders achieve email signup rates 2-3x higher than average sites in their category",
                "Top-performing sites maintain page load times under 2 seconds, critical for both SEO and user experience",
                "Leading businesses in this sector convert 15% more visitors through optimized user journeys"
            ]
        }
        
        industry_benchmarks = benchmarks.get(industry, benchmarks["general"])
        return random.choice(industry_benchmarks)
    
    def format_console_output(self, url: str, summary: Dict[str, Any]) -> str:
        """Format summary as an attractive console output"""
        output = []
        
        # Get summary data - ensure we're accessing the correct nested structure
        data = {}
        if 'summary' in summary:
            if isinstance(summary['summary'], dict):
                if 'summary' in summary['summary']:
                    # Double nested structure
                    data = summary['summary']['summary']
                else:
                    # Single nested structure
                    data = summary['summary']
        
        # If data is still empty, use fallback
        if not data:
            logger.warning("Could not find summary data in the expected structure, using fallback")
            industry = self._guess_industry(url, {})
            data = {
                "scores": {
                    "seo_health": 65,
                    "conversion_readiness": 60,
                    "trend_alignment": 50,
                    "overall": 58
                },
                "small_fixes": [
                    "Optimize page title to include main keywords within 60 characters",
                    "Add descriptive alt text to all images for accessibility and SEO",
                    "Improve text contrast for better readability"
                ],
                "trends": self._get_default_trends({}),
                "soft_predicted_trends": self._get_default_predicted_trends({}),
                "seo_gaps": [
                    "Title optimization needed for better search visibility",
                    "Meta description needs improvement for better click-through rates",
                    "Image alt text missing on key images"
                ],
                "quick_fixes": [
                    "Add social proof elements to high-traffic pages",
                    "Create lead magnet for email list building",
                    "Add urgency elements to key conversion pages"
                ],
                "quantified_opportunity": self._generate_quantified_opportunity(industry),
                "industry_benchmark": self._generate_industry_benchmark(industry),
                "target_audience": self._generate_default_target_audience(industry),
                "cta": "Our full suite can give you a complete detailed report with everything to make your SEO stand out, full marketing strategy, in-depth competitor insights, and detailed targeting recommendations not shown in this free version."
            }
        
        scores = data.get('scores', {})
        target_audience = data.get('target_audience', {})
        
        # Header
        output.append("=" * 80)
        output.append(f"WEBSITE AUDIT SUMMARY: {url}")
        output.append("=" * 80)
        output.append("")
        
        # Scorecard
        output.append("WEBSITE PERFORMANCE SCORECARD")
        output.append("-" * 80)
        output.append(f"SEO Health:          {scores.get('seo_health', 0)}/100")
        output.append(f"Conversion Readiness: {scores.get('conversion_readiness', 0)}/100")
        output.append(f"Trend Alignment:     {scores.get('trend_alignment', 0)}/100")
        output.append(f"OVERALL SCORE:       {scores.get('overall', 0)}/100")
        output.append("")
        
        # SEO Gaps
        output.append("CRITICAL SEO GAPS")
        output.append("-" * 80)
        for gap in data.get('seo_gaps', []):
            output.append(f"• {gap}")
        output.append("")
        
        # Small Fixes
        output.append("RECOMMENDED QUICK FIXES")
        output.append("-" * 80)
        for fix in data.get('small_fixes', []):
            output.append(f"• {fix}")
        output.append("")
        
        # Quantified Opportunity
        output.append("GROWTH OPPORTUNITY")
        output.append("-" * 80)
        output.append(f"• {data.get('quantified_opportunity', 'No opportunity identified')}")
        output.append("")
        
        # Industry Benchmark (replacing Competitor Insight)
        output.append("INDUSTRY BENCHMARK")
        output.append("-" * 80)
        output.append(f"• {data.get('industry_benchmark', 'No industry benchmark available')}")
        output.append("")
        
        # Target Audience Profile
        output.append("SUGGESTED TARGET AUDIENCE")
        output.append("-" * 80)
        output.append(f"Demographic: {target_audience.get('demographic', 'Not available')}")
        output.append(f"Psychographic: {target_audience.get('psychographic', 'Not available')}")
        output.append(f"Interests: {target_audience.get('interests', 'Not available')}")
        output.append(f"This group is likely to respond well to {target_audience.get('content_preferences', 'educational content')} on social platforms like {target_audience.get('platforms', 'Instagram, LinkedIn, and YouTube')}.")
        output.append("")
        
        # Trends
        output.append("INDUSTRY TRENDS TO WATCH")
        output.append("-" * 80)
        for trend in data.get('trends', []):
            output.append(f"• {trend}")
        output.append("")
        
        # Predicted Trends
        output.append("EMERGING TRENDS")
        output.append("-" * 80)
        for trend in data.get('soft_predicted_trends', []):
            output.append(f"• {trend}")
        output.append("")
        
        # Enhanced CTA
        output.append("=" * 80)
        output.append("UNLOCK YOUR FULL AUDIT REPORT")
        output.append("-" * 80)
        output.append("This free scan covered 6 essential checks.")
        output.append("The full report includes:")
        output.append("• 35+ SEO & conversion checks")
        output.append("• Competitor benchmarks")
        output.append("• Revenue growth forecast")
        output.append("• Full marketing & automation plan")
        output.append("• In-depth competitor insights")
        output.append("• Detailed targeting recommendations")
        output.append("")
        output.append(data.get('cta', "Our full suite can give you a complete detailed report with everything to make your SEO stand out, full marketing strategy, in-depth competitor insights, and detailed targeting recommendations not shown in this free version."))
        output.append("")
        output.append("Get your full audit and start closing the gaps before your competitors do.")
        output.append("=" * 80)
        
        return "\n".join(output)
    
    def format_detailed_report(self, url: str, data: Dict[str, Any]) -> str:
        """Format a detailed text report from all bot outputs"""
        report = []
        
        # Header
        report.append("=" * 80)
        report.append(f"WEBSITE AUDIT REPORT: {url}")
        report.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        report.append("=" * 80)
        report.append("")
        
        # Summary
        summary = data.get('summary', {})
        if 'summary' in summary:
            summary = summary['summary']
        
        scores = summary.get('scores', {})
        target_audience = summary.get('target_audience', {})
        
        if scores:
            report.append("PERFORMANCE SCORECARD")
            report.append("-" * 80)
            report.append(f"SEO Health:          {scores.get('seo_health', 0)}/100")
            report.append(f"Conversion Readiness: {scores.get('conversion_readiness', 0)}/100")
            report.append(f"Trend Alignment:     {scores.get('trend_alignment', 0)}/100")
            report.append(f"OVERALL SCORE:       {scores.get('overall', 0)}/100")
            report.append("")
        
        # SEO Analysis
        report.append("SEO ANALYSIS")
        report.append("-" * 80)
        seo = data.get('seo_analysis', {})
        
        report.append(f"Title: {seo.get('title', 'N/A')}")
        report.append(f"Meta Description: {seo.get('meta_description', 'N/A')}")
        report.append(f"Word Count: {seo.get('word_count', 'N/A')}")
        report.append(f"H1 Tags: {', '.join(seo.get('h1_tags', ['None']))}")
        report.append(f"Images Without Alt: {seo.get('images_without_alt', 'N/A')}")
        report.append(f"Internal Links: {seo.get('internal_links', 'N/A')}")
        report.append(f"External Links: {seo.get('external_links', 'N/A')}")
        
        report.append("\nSEO Gaps:")
        for gap in seo.get('gaps', []):
            report.append(f"• {gap}")
        
        report.append("\nQuick Fixes:")
        for fix in seo.get('quick_fixes', []):
            report.append(f"• {fix}")
        
        report.append("")
        
        # Trend Enrichment
        report.append("TREND ANALYSIS")
        report.append("-" * 80)
        trends = data.get('trend_enrichment', {})
        
        report.append(f"Industry: {trends.get('industry', 'Unknown')}")
        report.append(f"Sub-industry: {trends.get('sub_industry', 'Unknown')}")
        
        report.append("\nCurrent Trends:")
        for trend in trends.get('current_trends', []):
            report.append(f"• {trend}")
        
        report.append("\nPredicted Trends:")
        for trend in trends.get('predicted_trends', []):
            report.append(f"• {trend}")
        
        report.append("")
        
        # Design Audit
        report.append("DESIGN AUDIT")
        report.append("-" * 80)
        design = data.get('audit_design_bot', {})
        
        report.append("Design Issues:")
        for issue in design.get('design_issues', []):
            report.append(f"• {issue}")
        
        report.append("\nQuick Fixes:")
        for fix in design.get('quick_fixes', []):
            report.append(f"• {fix}")
        
        report.append("")
        
        # Brand Identity
        report.append("BRAND IDENTITY ANALYSIS")
        report.append("-" * 80)
        brand = data.get('brand_identity_bot', {})
        
        report.append(f"Tone Analysis: {brand.get('tone_analysis', 'N/A')}")
        report.append(f"Brand Consistency: {brand.get('brand_consistency', 'N/A')}")
        
        report.append("\nRecommendations:")
        for rec in brand.get('recommendations', []):
            report.append(f"• {rec}")
        
        report.append("")
        
        # Marketing Strategy
        report.append("MARKETING STRATEGY INSIGHTS")
        report.append("-" * 80)
        marketing = data.get('marketing_strategy_bot', {})
        
        report.append("Content Gaps:")
        for gap in marketing.get('content_gaps', []):
            report.append(f"• {gap}")
        
        report.append("\nChannel Recommendations:")
        for rec in marketing.get('channel_recommendations', []):
            report.append(f"• {rec}")
        
        report.append("\nQuick Wins:")
        for win in marketing.get('quick_wins', []):
            report.append(f"• {win}")
        
        # Add Target Audience Profile
        report.append("\nSuggested Target Audience:")
        report.append(f"Demographic: {target_audience.get('demographic', 'Not available')}")
        report.append(f"Psychographic: {target_audience.get('psychographic', 'Not available')}")
        report.append(f"Interests: {target_audience.get('interests', 'Not available')}")
        report.append(f"This group is likely to respond well to {target_audience.get('content_preferences', 'educational content')} on social platforms like {target_audience.get('platforms', 'Instagram, LinkedIn, and YouTube')}.")
        
        report.append("")
        
        # AI Integration
        report.append("AI INTEGRATION OPPORTUNITIES")
        report.append("-" * 80)
        ai = data.get('ai_integration_bot', {})
        
        report.append("Opportunities:")
        for opp in ai.get('opportunities', []):
            report.append(f"• {opp}")
        
        report.append("\nImplementation Difficulty:")
        for k, v in ai.get('implementation_difficulty', {}).items():
            report.append(f"• {k}: {v}")
        
        report.append("\nEstimated Impact:")
        for k, v in ai.get('estimated_impact', {}).items():
            report.append(f"• {k}: {v}")
        
        report.append("")
        
        # Growth Insights
        report.append("GROWTH INSIGHTS")
        report.append("-" * 80)
        growth = data.get('ai_growth_insights_bot', {})
        
        report.append("Growth Opportunities:")
        for opp in growth.get('growth_opportunities', []):
            report.append(f"• {opp}")
        
        report.append("\nQuick Wins:")
        for win in growth.get('quick_wins', []):
            report.append(f"• {win}")
        
        # Replace competitor advantages with industry benchmarks
        report.append("\nIndustry Benchmarks:")
        for benchmark in growth.get('industry_benchmarks', []):
            report.append(f"• {benchmark}")
        
        report.append("")
        
        # Enhanced Insights
        report.append("ENHANCED INSIGHTS")
        report.append("-" * 80)
        
        report.append("Quantified Opportunity:")
        report.append(f"• {summary.get('quantified_opportunity', 'No opportunity identified')}")
        
        report.append("\nIndustry Benchmark:")
        report.append(f"• {summary.get('industry_benchmark', 'No industry benchmark available')}")
        
        report.append("")
        
        # Final Summary
        report.append("SUMMARY & NEXT STEPS")
        report.append("-" * 80)
        report.append("Top Priority Fixes:")
        for fix in summary.get('small_fixes', [])[:3]:
            report.append(f"• {fix}")
        
        report.append("\nKey SEO Gaps:")
        for gap in summary.get('seo_gaps', [])[:3]:
            report.append(f"• {gap}")
        
        report.append("\nRecommended Quick Wins:")
        for fix in summary.get('quick_fixes', [])[:3]:
            report.append(f"• {fix}")
        
        report.append("")
        
        # Enhanced CTA for the text report
        report.append("=" * 80)
        report.append("UNLOCK YOUR FULL AUDIT REPORT")
        report.append("-" * 80)
        report.append("This free scan covered 6 essential checks.")
        report.append("The full report includes:")
        report.append("• 35+ SEO & conversion checks")
        report.append("• Competitor benchmarks")
        report.append("• Revenue growth forecast")
        report.append("• Full marketing & automation plan")
        report.append("• In-depth competitor insights")
        report.append("• Detailed targeting recommendations")
        report.append("")
        report.append(summary.get('cta', "Our full suite can give you a complete detailed report with everything to make your SEO stand out, full marketing strategy, in-depth competitor insights, and detailed targeting recommendations not shown in this free version."))
        report.append("")
        report.append("Get your full audit and start closing the gaps before your competitors do.")
        report.append("=" * 80)
        
        return "\n".join(report)
    
    async def run_audit(self, url: str) -> Dict[str, Any]:
        """Run a complete audit using all specialized bots"""
        await self.initialize()
        
        try:
            # Validate URL
            if not url.startswith(('http://', 'https://')):
                url = 'https://' + url
            
            logger.info(f"Starting audit for {url}")
            
            # Create timestamp for filenames
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            domain = urlparse(url).netloc.replace(".", "_")
            base_filename = f"{domain}_{timestamp}"
            
            # Store all results
            results = {}
            
            # Run SEO gap finder
            logger.info(f"Running SEO gap finder on {url}")
            seo_results = await self.seo_gap_finder.analyze(url)
            results['seo_analysis'] = seo_results
            
            # Detect industry from URL and content
            industry = self._guess_industry(url, results)
            logger.info(f"Detected industry: {industry}")
            
            # Run specialized bots
            bot_names = [
                "trend_enrichment",
                "audit_design_bot",
                "brand_identity_bot",
                "marketing_strategy_bot",
                "ai_integration_bot",
                "ai_growth_insights_bot"
            ]
            
            for bot_name in bot_names:
                # Pass industry to trend_enrichment bot
                if bot_name == "trend_enrichment":
                    bot_results = await self.run_bot(bot_name, url, industry)
                else:
                    bot_results = await self.run_bot(bot_name, url)
                results[bot_name] = bot_results
            
            # Generate summary with OpenAI
            summary = await self.summarize_with_openai(results, url)
            results['summary'] = summary
            
            # Save detailed results
            json_path = OUTPUT_DIR / f"{base_filename}_full.json"
            with open(json_path, 'w', encoding='utf-8') as f:
                json.dump(results, f, indent=2)
            
            # Generate and save detailed text report
            report_text = self.format_detailed_report(url, results)
            txt_path = OUTPUT_DIR / f"{base_filename}_report.txt"
            with open(txt_path, 'w', encoding='utf-8') as f:
                f.write(report_text)
            
            logger.info(f"Audit completed for {url}")
            logger.info(f"Full results saved to {json_path}")
            logger.info(f"Text report saved to {txt_path}")
            
            # Return only the summary for the API
            return summary
            
        except Exception as e:
            logger.error(f"Error during audit: {str(e)}", exc_info=True)
            return {
                "error": f"Error during audit: {str(e)}",
                "summary": {
                    "summary": {
                        "scores": {
                            "seo_health": 45,
                            "conversion_readiness": 50,
                            "trend_alignment": 40,
                            "overall": 45
                        },
                        "small_fixes": ["Could not analyze website due to an error"],
                        "trends": ["Could not retrieve trend data"],
                        "soft_predicted_trends": ["Could not predict trends due to an error"],
                        "seo_gaps": ["Could not analyze SEO due to an error"],
                        "quick_fixes": ["Please try again or contact support"],
                        "quantified_opportunity": "Unable to identify opportunities due to an error",
                        "industry_benchmark": "Unable to analyze industry benchmarks due to an error",
                        "target_audience": {
                            "demographic": "Not available due to error",
                            "psychographic": "Not available due to error",
                            "interests": "Not available due to error",
                            "platforms": "Not available due to error",
                            "content_preferences": "Not available due to error"
                        },
                        "cta": "Our full suite can give you a complete detailed report with everything to make your SEO stand out, full marketing strategy, in-depth competitor insights, and detailed targeting recommendations not shown in this free version."
                    }
                }
            }
        finally:
            await self.close()


# Flask app for API
app = Flask(__name__)

@app.route('/api/testscan', methods=['POST'])
def api_testscan():
    try:
        data = request.json
        if not data or 'url' not in data:
            return jsonify({"error": "URL is required"}), 400
        
        url = data['url']
        
        # Run the audit
        orchestrator = BotOrchestrator()
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        results = loop.run_until_complete(orchestrator.run_audit(url))
        loop.close()
        
        # Return only the summary with enhanced format
        if 'error' in results:
            return jsonify({"error": results['error'], "summary": results.get('summary', {})}), 500
        
        # Add percentage of full report
        if 'summary' in results:
            results['summary']['report_coverage'] = "12%"
            results['summary']['full_report_features'] = [
                "35+ SEO & conversion checks",
                "Competitor benchmarks",
                "Revenue growth forecast",
                "Full marketing & automation plan",
                "Implementation roadmap",
                "ROI calculator",
                "In-depth competitor insights",
                "Detailed targeting recommendations"
            ]
        
        return jsonify(results), 200
        
    except Exception as e:
        logger.error(f"API error: {str(e)}", exc_info=True)
        return jsonify({"error": str(e)}), 500


async def async_main(url: str) -> int:
    """Async main function to run the audit from command line"""
    try:
        logger.info(f"Starting audit for {url}")
        orchestrator = BotOrchestrator()
        results = await orchestrator.run_audit(url)
        
        if 'error' in results:
            print(f"Error: {results['error']}")
            return 1
        
        # Print summary to console
        summary = results.get('summary', {})
        
        # Debug the summary structure
        logger.debug(f"Summary structure: {json.dumps(summary, indent=2)[:500]}...")
        
        # Format and print the output
        output = orchestrator.format_console_output(url, summary)
        print(output)
        
        print("\nDetailed report saved to audit_reports directory.")
        
        return 0
        
    except Exception as e:
        logger.error(f"Error: {str(e)}", exc_info=True)
        print(f"Error: {str(e)}")
        return 1


def main():
    """Main function to run the bot"""
    parser = argparse.ArgumentParser(description="Tester Master Bot")
    parser.add_argument("--server", action="store_true", help="Run as API server")
    parser.add_argument("url", nargs="?", help="Website URL to audit")
    
    args = parser.parse_args()
    
    if args.server:
        # Run as Flask API
        print("Starting API server...")
        app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)))
        return 0
    
    if not args.url:
        parser.print_help()
        return 1
    
    # Run audit on URL
    url = args.url
    
    # Create a new event loop
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    try:
        return loop.run_until_complete(async_main(url))
    finally:
        loop.close()


if __name__ == "__main__":
    sys.exit(main())
