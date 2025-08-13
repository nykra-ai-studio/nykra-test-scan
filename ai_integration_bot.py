
#!/usr/bin/env python3
"""
AI Integration Bot

A tool for analyzing websites and generating AI integration and conversion audits.
The bot crawls a website, detects industry, analyzes friction points, and identifies
AI integration opportunities.

Usage:
    python ai_integration_bot.py scan <url>

Features:
    - Website crawling and analysis
    - Industry detection
    - Payment and checkout audit
    - Contact and communication audit
    - Conversion friction analysis
    - AI integration opportunity identification
    - Priority action planning
    - Implementation roadmap creation
    - KPI measurement planning
    - Tech stack recommendations
    - Risk analysis
    - Sustainability and ethics assessment

Output:
    - Human-readable report printed to console
    - Structured JSON file saved to disk using the naming convention:
      <domain>_ai_integration_bot.json (e.g., example_com_ai_integration_bot.json)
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
import traceback
import subprocess
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple, Union, Set
from dataclasses import dataclass, field, asdict
from urllib.parse import urlparse, urljoin
from pathlib import Path

# API and HTTP libraries
import aiohttp
from bs4 import BeautifulSoup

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
    filename='ai_integration_bot.log',
    filemode='a'
)
logger = logging.getLogger('ai_integration_bot')

# Console handler for errors only
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.ERROR)
logger.addHandler(console_handler)

# Global constants
DEFAULT_TIMEOUT = 60  # seconds
MAX_RETRIES = 3
BACKOFF_FACTOR = 2
DEFAULT_JSON_OUTPUT = "results.json"  # Default JSON output filename

# Severity score mapping
SEVERITY_SCORE_MAP = {
    "Critical": 5,
    "High": 4,
    "Medium": 3,
    "Low": 2,
    "Info": 1
}

# Effort estimate templates
EFFORT_TEMPLATES = {
    "Low": "2-5 developer hours ($200-$500)",
    "Medium": "5-15 developer hours ($500-$1500)",
    "High": "15-40 developer hours ($1500-$4000)",
    "Very High": "40+ developer hours ($4000+)"
}


@dataclass
class WebsiteData:
    url: str
    domain: str = ""
    html: str = ""
    text: str = ""
    title: str = ""
    meta_description: str = ""
    forms: List[Dict[str, Any]] = field(default_factory=list)
    links: List[Dict[str, Any]] = field(default_factory=list)
    images: List[Dict[str, Any]] = field(default_factory=list)
    checkout_pages: List[Dict[str, Any]] = field(default_factory=list)
    contact_pages: List[Dict[str, Any]] = field(default_factory=list)
    payment_methods: List[str] = field(default_factory=list)
    has_chat: bool = False
    has_ssl: bool = False
    trust_signals: List[Dict[str, Any]] = field(default_factory=list)
    cta_elements: List[Dict[str, Any]] = field(default_factory=list)
    page_load_times: Dict[str, float] = field(default_factory=dict)
    pages: List[Dict[str, Any]] = field(default_factory=list)
    error: Optional[str] = None


@dataclass
class IndustryInfo:
    industry: str = "Unknown"
    sub_industry: str = "Unknown"
    confidence: float = 0.0
    related_industries: List[str] = field(default_factory=list)


@dataclass
class FrictionPoint:
    type: str  # payment, contact, conversion
    description: str
    severity: str  # Critical, High, Medium, Low
    impact: str  # High, Medium, Low
    recommendations: List[str] = field(default_factory=list)
    page_url: Optional[str] = None
    element_type: Optional[str] = None
    element_id: Optional[str] = None
    severity_score: int = 3  # Default to Medium (3)
    priority_weight: float = 0.5  # Default to 50%
    effort_estimate: str = ""  # Effort estimate for fixing
    roi_estimate: str = ""  # ROI estimate for fixing


@dataclass
class AIIntegrationOpportunity:
    type: str  # chatbot, email_automation, personalization, etc.
    description: str
    implementation_difficulty: str  # High, Medium, Low
    potential_impact: str  # High, Medium, Low
    estimated_roi: str
    recommended_tools: List[str] = field(default_factory=list)
    implementation_steps: List[str] = field(default_factory=list)
    example_prompt: Optional[str] = None
    effort_estimate: str = ""  # Effort estimate for implementation
    roi_uplift: str = ""  # Expected ROI uplift
    sustainability_score: int = 3  # Default to medium (3)
    sustainability_justification: str = ""  # Justification for sustainability score
    risks: List[Dict[str, str]] = field(default_factory=list)  # Potential risks and mitigations


@dataclass
class TrendInsight:
    category: str
    insight: str
    source: str
    relevance: str  # High, Medium, Low


@dataclass
class AgentiveAPIResult:
    implementation_plan: Dict[str, Any] = field(default_factory=dict)
    suggested_tools: List[Dict[str, str]] = field(default_factory=list)
    task_breakdown: Dict[str, List[str]] = field(default_factory=dict)
    prompt_flows: Dict[str, str] = field(default_factory=dict)
    error: Optional[str] = None


@dataclass
class UserPainPoint:
    description: str
    source: str
    frequency: str  # High, Medium, Low
    recommendations: List[str] = field(default_factory=list)
    severity_score: int = 3  # Default to Medium (3)
    effort_estimate: str = ""  # Effort estimate for addressing
    roi_estimate: str = ""  # ROI estimate for addressing


@dataclass
class CompetitorInsight:
    competitor_name: str
    feature: str
    description: str
    differentiator: bool = False


@dataclass
class PriorityAction:
    timeframe: str  # Quick Win, Mid-Term, Long-Term
    action: str
    expected_impact: str
    resources_needed: str
    estimated_effort: str
    roi_estimate: str = ""  # ROI estimate
    risks: List[Dict[str, str]] = field(default_factory=list)  # Potential risks and mitigations


@dataclass
class ImplementationPhase:
    name: str  # Phase name (e.g., "Quick Wins")
    timeline: str  # Timeline (e.g., "Weeks 1-2")
    description: str  # Phase description
    tasks: List[Dict[str, Any]] = field(default_factory=list)  # Tasks in this phase


@dataclass
class KPIMeasurement:
    metric: str  # Metric name
    target_value: str  # Target value
    measurement_tool: str  # Tool to measure
    reporting_frequency: str  # How often to report
    baseline: str = ""  # Current baseline if known


@dataclass
class TechStackRecommendation:
    name: str  # Tool name
    description: str  # Tool description
    cost_estimate: str  # Cost estimate
    pros: List[str] = field(default_factory=list)  # Pros
    cons: List[str] = field(default_factory=list)  # Cons
    integration_ease: str = "Medium"  # Low, Medium, High
    best_use_cases: List[str] = field(default_factory=list)  # Best use cases


@dataclass
class RiskAnalysis:
    risk: str  # Risk description
    likelihood: str  # Likelihood (Low, Medium, High)
    impact: str  # Impact (Low, Medium, High)
    mitigation: str  # Mitigation strategy


@dataclass
class AuditResult:
    website_data: WebsiteData
    industry_info: IndustryInfo
    trend_insights: List[TrendInsight] = field(default_factory=list)
    payment_checkout_audit: Dict[str, Any] = field(default_factory=dict)
    contact_communication_audit: Dict[str, Any] = field(default_factory=dict)
    conversion_friction_audit: Dict[str, Any] = field(default_factory=dict)
    friction_points: List[FrictionPoint] = field(default_factory=list)
    ai_integration_opportunities: List[AIIntegrationOpportunity] = field(default_factory=list)
    agentive_api_result: AgentiveAPIResult = field(default_factory=AgentiveAPIResult)
    user_pain_points: List[UserPainPoint] = field(default_factory=list)
    competitor_insights: List[CompetitorInsight] = field(default_factory=list)
    priority_actions: List[PriorityAction] = field(default_factory=list)
    errors: List[Dict[str, str]] = field(default_factory=list)
    scan_duration_ms: int = 0
    # New fields for enhanced features
    implementation_roadmap: List[ImplementationPhase] = field(default_factory=list)
    kpi_measurements: List[KPIMeasurement] = field(default_factory=list)
    tech_stack_recommendations: List[TechStackRecommendation] = field(default_factory=list)
    risk_analysis: List[RiskAnalysis] = field(default_factory=list)
    sustainability_ethics_score: int = 3  # Default to medium (3)
    sustainability_ethics_justification: str = ""  # Justification for score


class ConfigManager:
    def __init__(self):
        self.config = self._load_config()
        
    def _load_config(self) -> Dict[str, Any]:
        config = {}
        # Load from environment variables
        for key in os.environ:
            config[key] = os.environ[key]
        return config
    
    def get(self, key: str, default: Any = None) -> Any:
        return self.config.get(key, default)


class LLMClient:
    def __init__(self, config: ConfigManager):
        self.config = config
        self.openai_key = config.get("OPENAI_API_KEY")
        self.session = None
        
    async def initialize(self):
        if self.session is None:
            self.session = aiohttp.ClientSession()
        
    async def close(self):
        if self.session:
            try:
                await self.session.close()
                self.session = None
            except Exception as e:
                logger.error(f"Error closing LLM client session: {str(e)}")
    
    async def ask(self, prompt: str, max_tokens: int = 1000, timeout: int = DEFAULT_TIMEOUT) -> str:
        """Use ChatGPT 3.5 for LLM requests"""
        logger.info("Making LLM request")
        
        if self.session is None:
            await self.initialize()
        
        # Use OpenAI ChatGPT 3.5
        if self.openai_key:
            try:
                return await self._ask_openai(prompt, max_tokens, timeout)
            except Exception as e:
                logger.warning(f"OpenAI request failed: {str(e)}")
        
        # Fallback to simple generation
        logger.warning("OpenAI provider failed, using fallback generation")
        return self._fallback_generation(prompt)
    
    async def _ask_openai(self, prompt: str, max_tokens: int = 1000, timeout: int = DEFAULT_TIMEOUT) -> str:
        """Call OpenAI API with ChatGPT 3.5"""
        if not self.session:
            await self.initialize()
            
        headers = {
            "Authorization": f"Bearer {self.openai_key}",
            "Content-Type": "application/json"
        }
        
        data = {
            "model": "gpt-3.5-turbo",  # Changed from gpt-4 to gpt-3.5-turbo
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens
        }
        
        try:
            async with self.session.post(
                "https://api.openai.com/v1/chat/completions",
                headers=headers,
                json=data,
                timeout=aiohttp.ClientTimeout(total=timeout)
            ) as response:
                if response.status == 200:
                    result = await response.json()
                    return result["choices"][0]["message"]["content"]
                else:
                    error_text = await response.text()
                    raise Exception(f"OpenAI API error: {response.status} - {error_text}")
        except aiohttp.ClientError as e:
            raise Exception(f"OpenAI API connection error: {str(e)}")
        except Exception as e:
            raise Exception(f"OpenAI API unexpected error: {str(e)}")
    
    def _fallback_generation(self, prompt: str) -> str:
        """Generate a simple response when all LLM providers fail"""
        if "payment" in prompt.lower() or "checkout" in prompt.lower():
            return "Based on industry best practices, we recommend simplifying the checkout process, adding multiple payment options, and ensuring clear error messaging. Consider implementing a progress indicator and guest checkout option to reduce abandonment rates."
        
        if "contact" in prompt.lower() or "communication" in prompt.lower():
            return "Our analysis suggests adding multiple contact options including email, phone, and live chat. Make contact information visible on all pages and implement an AI chatbot for 24/7 support. Consider adding an FAQ section to address common questions."
        
        if "conversion" in prompt.lower() or "friction" in prompt.lower():
            return "Key conversion friction points include unclear call-to-action buttons, complex forms, and lack of trust signals. We recommend simplifying forms, adding social proof elements, and implementing clear, action-oriented CTAs to improve conversion rates."
        
        if "ai" in prompt.lower() or "integration" in prompt.lower():
            return "AI integration opportunities include implementing a chatbot for customer support, email automation for abandoned carts, and personalization engines for product recommendations. These can significantly improve customer experience and conversion rates."
        
        return "Based on our analysis, we recommend focusing on simplifying user journeys, adding clear calls-to-action, and implementing AI-powered solutions to improve customer experience and conversion rates."


class AgentiveAPIClient:
    def __init__(self, config: ConfigManager):
        self.config = config
        self.api_key = config.get("AGENTIVE_API_KEY")
        self.session = None
        
    async def initialize(self):
        if self.session is None:
            self.session = aiohttp.ClientSession()
        
    async def close(self):
        if self.session:
            try:
                await self.session.close()
                self.session = None
            except Exception as e:
                logger.error(f"Error closing Agentive API client session: {str(e)}")
    
    async def get_implementation_plan(self, website_data: WebsiteData, industry_info: IndustryInfo, 
                                     friction_points: List[FrictionPoint], 
                                     ai_opportunities: List[AIIntegrationOpportunity]) -> AgentiveAPIResult:
        """Get implementation plan from Agentive API"""
        if not self.api_key:
            logger.warning("Agentive API key not available, using fallback implementation plan")
            return self._generate_fallback_plan(website_data, industry_info, friction_points, ai_opportunities)
        
        if not self.session:
            await self.initialize()
        
        try:
            # Prepare data for Agentive API
            data = {
                "website_url": website_data.url,
                "industry": industry_info.industry,
                "sub_industry": industry_info.sub_industry,
                "friction_points": [
                    {
                        "type": fp.type,
                        "description": fp.description,
                        "severity": fp.severity,
                        "impact": fp.impact
                    } for fp in friction_points
                ],
                "ai_opportunities": [
                    {
                        "type": ai.type,
                        "description": ai.description,
                        "implementation_difficulty": ai.implementation_difficulty,
                        "potential_impact": ai.potential_impact
                    } for ai in ai_opportunities
                ]
            }
            
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }
            
            async with self.session.post(
                "https://api.agentive.ai/v1/implementation-plan",
                headers=headers,
                json=data,
                timeout=aiohttp.ClientTimeout(total=DEFAULT_TIMEOUT)
            ) as response:
                if response.status == 200:
                    result = await response.json()
                    
                    return AgentiveAPIResult(
                        implementation_plan=result.get("implementation_plan", {}),
                        suggested_tools=result.get("suggested_tools", []),
                        task_breakdown=result.get("task_breakdown", {}),
                        prompt_flows=result.get("prompt_flows", {})
                    )
                else:
                    error_text = await response.text()
                    logger.error(f"Agentive API error: {response.status} - {error_text}")
                    return self._generate_fallback_plan(website_data, industry_info, friction_points, ai_opportunities)
                    
        except Exception as e:
            logger.error(f"Error calling Agentive API: {str(e)}")
            return self._generate_fallback_plan(website_data, industry_info, friction_points, ai_opportunities)
    
    def _generate_fallback_plan(self, website_data: WebsiteData, industry_info: IndustryInfo,
                               friction_points: List[FrictionPoint],
                               ai_opportunities: List[AIIntegrationOpportunity]) -> AgentiveAPIResult:
        """Generate fallback implementation plan when Agentive API fails"""
        # Create a basic implementation plan based on friction points and AI opportunities
        implementation_plan = {
            "phases": [
                {
                    "name": "Phase 1: Analysis and Planning",
                    "duration": "2-4 weeks",
                    "description": "Audit current website and develop implementation strategy",
                    "tasks": [
                        "Audit current website for conversion friction points",
                        "Prioritize issues based on severity and impact",
                        "Develop AI integration strategy",
                        "Select appropriate AI tools and platforms"
                    ]
                },
                {
                    "name": "Phase 2: Quick Wins Implementation",
                    "duration": "2-3 weeks",
                    "description": "Implement low effort, high impact changes",
                    "tasks": [
                        "Optimize CTAs and forms",
                        "Add trust signals",
                        "Implement basic chatbot functionality",
                        "Set up simple email automation"
                    ]
                },
                {
                    "name": "Phase 3: Advanced AI Integration",
                    "duration": "1-3 months",
                    "description": "Implement more complex AI solutions",
                    "tasks": [
                        "Develop advanced chatbot flows",
                        "Implement personalization engine",
                        "Set up AI-driven email campaigns",
                        "Integrate with existing systems"
                    ]
                }
            ],
            "estimated_timeline": "3-6 months total",
            "estimated_cost": "$10,000 - $50,000 depending on complexity",
            "roi_projection": "Expected 15-30% increase in conversion rates within 6 months"
        }
        
        # Suggest tools based on AI opportunities
        suggested_tools = []
        for ai in ai_opportunities:
            if ai.type == "chatbot":
                suggested_tools.append({
                    "name": "Intercom",
                    "purpose": "Customer support chatbot",
                    "integration_complexity": "Medium"
                })
                suggested_tools.append({
                    "name": "Dialogflow",
                    "purpose": "Advanced conversational AI",
                    "integration_complexity": "High"
                })
            elif ai.type == "email_automation":
                suggested_tools.append({
                    "name": "Klaviyo",
                    "purpose": "Email automation platform",
                    "integration_complexity": "Medium"
                })
            elif ai.type == "personalization":
                suggested_tools.append({
                    "name": "Dynamic Yield",
                    "purpose": "Personalization engine",
                    "integration_complexity": "High"
                })
        
        # Create task breakdown
        task_breakdown = {
            "developer": [
                "Implement chatbot integration",
                "Set up API connections",
                "Optimize page load times",
                "Implement tracking for conversion points"
            ],
            "marketer": [
                "Define chatbot conversation flows",
                "Create email automation sequences",
                "Define personalization rules",
                "Set up conversion tracking"
            ],
            "designer": [
                "Redesign checkout flow",
                "Improve form layouts",
                "Design chatbot interface",
                "Create trust signal elements"
            ]
        }
        
        # Create sample prompt flows
        prompt_flows = {
            "chatbot_welcome": "Welcome to [Company Name]! 👋 I'm here to help you find the perfect [product/service]. Would you like to:\n1. Browse our popular items\n2. Get personalized recommendations\n3. Check order status\n4. Speak with a human",
            
            "abandoned_cart": "Hi [Name], I noticed you left some items in your cart. Would you like to:\n1. Complete your purchase now\n2. Save your cart for later\n3. Have questions answered about these items",
            
            "feedback_request": "Thanks for your purchase! How would you rate your shopping experience today?\n1. 😀 Great\n2. 😐 Okay\n3. 😞 Could be better"
        }
        
        return AgentiveAPIResult(
            implementation_plan=implementation_plan,
            suggested_tools=suggested_tools,
            task_breakdown=task_breakdown,
            prompt_flows=prompt_flows
        )


class WebsiteCrawler:
    def __init__(self, config: ConfigManager):
        self.config = config
        self.session = None
        
    async def initialize(self):
        if self.session is None:
            self.session = aiohttp.ClientSession()
        
    async def close(self):
        if self.session:
            try:
                await self.session.close()
                self.session = None
            except Exception as e:
                logger.error(f"Error closing Website Crawler session: {str(e)}")
    
    async def crawl(self, url: str) -> WebsiteData:
        """Crawl website and extract relevant data"""
        if not self.session:
            await self.initialize()
        
        logger.info(f"Crawling website: {url}")
        
        # Ensure URL has a scheme
        if not url.startswith(('http://', 'https://')):
            url = 'https://' + url
        
        website_data = WebsiteData(url=url)
        
        try:
            # Fetch the main page
            async with self.session.get(url, allow_redirects=True, timeout=aiohttp.ClientTimeout(total=DEFAULT_TIMEOUT)) as response:
                if response.status != 200:
                    website_data.error = f"Failed to fetch URL: HTTP {response.status}"
                    return website_data
                
                start_time = time.time()
                html = await response.text()
                load_time = time.time() - start_time
                
                website_data.html = html
                website_data.page_load_times[url] = load_time
                
                # Parse domain
                parsed_url = urlparse(url)
                website_data.domain = parsed_url.netloc
                
                # Check for SSL
                website_data.has_ssl = url.startswith('https://')
                
                # Parse HTML with BeautifulSoup
                soup = BeautifulSoup(html, 'html.parser')
                
                # Extract basic information
                website_data.text = soup.get_text(separator=' ', strip=True)
                website_data.title = soup.title.string if soup.title else ""
                
                meta_desc_tag = soup.find('meta', attrs={'name': 'description'})
                if meta_desc_tag and 'content' in meta_desc_tag.attrs:
                    website_data.meta_description = meta_desc_tag['content']
                
                # Extract forms
                for form in soup.find_all('form'):
                    form_data = {
                        'action': form.get('action', ''),
                        'method': form.get('method', 'get'),
                        'fields': [],
                        'is_checkout': False,
                        'is_contact': False
                    }
                    
                    # Check if it's a checkout form
                    form_id = form.get('id', '').lower()
                    form_class = form.get('class', [])
                    form_class_str = ' '.join(form_class).lower() if form_class else ''
                    form_action = form.get('action', '').lower()
                    
                    checkout_indicators = ['checkout', 'cart', 'payment', 'order', 'purchase']
                    contact_indicators = ['contact', 'support', 'help', 'feedback', 'inquiry']
                    
                    # Check if form is checkout related
                    if any(indicator in form_id for indicator in checkout_indicators) or \
                       any(indicator in form_class_str for indicator in checkout_indicators) or \
                       any(indicator in form_action for indicator in checkout_indicators):
                        form_data['is_checkout'] = True
                    
                    # Check if form is contact related
                    if any(indicator in form_id for indicator in contact_indicators) or \
                       any(indicator in form_class_str for indicator in contact_indicators) or \
                       any(indicator in form_action for indicator in contact_indicators):
                        form_data['is_contact'] = True
                    
                    # Extract form fields
                    for input_field in form.find_all(['input', 'select', 'textarea']):
                        field_type = input_field.name
                        if field_type == 'input':
                            field_type = input_field.get('type', 'text')
                        
                        form_data['fields'].append({
                            'type': field_type,
                            'name': input_field.get('name', ''),
                            'id': input_field.get('id', ''),
                            'placeholder': input_field.get('placeholder', ''),
                            'required': input_field.has_attr('required')
                        })
                    
                    website_data.forms.append(form_data)
                
                # Extract links
                for link in soup.find_all('a', href=True):
                    href = link['href']
                    text = link.get_text(strip=True)
                    if href and not href.startswith('#') and not href.startswith('javascript:'):
                        # Convert relative URLs to absolute
                        if not href.startswith(('http://', 'https://')):
                            href = urljoin(url, href)
                        
                        link_data = {
                            'url': href,
                            'text': text,
                            'is_checkout': False,
                            'is_contact': False
                        }
                        
                        # Check if link is checkout related
                        checkout_indicators = ['checkout', 'cart', 'payment', 'order', 'purchase']
                        contact_indicators = ['contact', 'support', 'help', 'feedback', 'inquiry']
                        
                        if any(indicator in href.lower() for indicator in checkout_indicators) or \
                           any(indicator in text.lower() for indicator in checkout_indicators):
                            link_data['is_checkout'] = True
                        
                        if any(indicator in href.lower() for indicator in contact_indicators) or \
                           any(indicator in text.lower() for indicator in contact_indicators):
                            link_data['is_contact'] = True
                        
                        website_data.links.append(link_data)
                
                # Extract images
                for img in soup.find_all('img', src=True):
                    src = img['src']
                    alt = img.get('alt', '')
                    if src:
                        # Convert relative URLs to absolute
                        if not src.startswith(('http://', 'https://')):
                            src = urljoin(url, src)
                        website_data.images.append({
                            'src': src,
                            'alt': alt
                        })
                
                # Check for chat functionality
                website_data.has_chat = any(widget in html.lower() for widget in [
                    'intercom', 'drift', 'zendesk', 'livechat', 'tawk', 'crisp', 'chatbot',
                    'messenger', 'olark', 'freshchat', 'hubspot', 'helpscout'
                ])
                
                # Extract payment methods
                payment_indicators = {
                    'visa': 'Visa',
                    'mastercard': 'Mastercard',
                    'amex': 'American Express',
                    'american express': 'American Express',
                    'discover': 'Discover',
                    'paypal': 'PayPal',
                    'apple pay': 'Apple Pay',
                    'google pay': 'Google Pay',
                    'amazon pay': 'Amazon Pay',
                    'stripe': 'Stripe',
                    'klarna': 'Klarna',
                    'afterpay': 'Afterpay',
                    'affirm': 'Affirm',
                    'bitcoin': 'Bitcoin',
                    'cryptocurrency': 'Cryptocurrency'
                }
                
                for indicator, method in payment_indicators.items():
                    if indicator in html.lower() and method not in website_data.payment_methods:
                        website_data.payment_methods.append(method)
                
                # Extract trust signals
                trust_indicators = {
                    'ssl': {'name': 'SSL Certificate', 'found': website_data.has_ssl},
                    'norton': {'name': 'Norton Secured', 'found': 'norton' in html.lower()},
                    'mcafee': {'name': 'McAfee Secure', 'found': 'mcafee' in html.lower()},
                    'trustpilot': {'name': 'Trustpilot', 'found': 'trustpilot' in html.lower()},
                    'bbb': {'name': 'Better Business Bureau', 'found': 'bbb' in html.lower() or 'better business bureau' in html.lower()},
                    'money-back': {'name': 'Money-Back Guarantee', 'found': 'money back' in html.lower() or 'money-back' in html.lower()},
                    'free-returns': {'name': 'Free Returns', 'found': 'free return' in html.lower()},
                    'secure payment': {'name': 'Secure Payment', 'found': 'secure payment' in html.lower() or 'payment secure' in html.lower()},
                                        'privacy policy': {'name': 'Privacy Policy', 'found': 'privacy policy' in html.lower()},
                    'terms': {'name': 'Terms & Conditions', 'found': 'terms' in html.lower() and ('conditions' in html.lower() or 'service' in html.lower())},
                }
                
                for _, signal in trust_indicators.items():
                    if signal['found']:
                        website_data.trust_signals.append({
                            'name': signal['name'],
                            'found': True
                        })
                
                # Extract CTA elements
                for button in soup.find_all(['button', 'a', 'input']):
                    if button.name == 'input' and button.get('type') not in ['submit', 'button']:
                        continue
                    
                    # Get text content
                    if button.name == 'input':
                        text = button.get('value', '')
                    else:
                        text = button.get_text(strip=True)
                    
                    if text:
                        cta_data = {
                            'element_type': button.name,
                            'text': text,
                            'classes': button.get('class', []),
                            'id': button.get('id', ''),
                            'is_prominent': False
                        }
                        
                        # Check if CTA is prominent
                        classes = ' '.join(button.get('class', [])).lower()
                        prominent_indicators = ['primary', 'cta', 'btn-primary', 'main', 'action']
                        if any(indicator in classes for indicator in prominent_indicators):
                            cta_data['is_prominent'] = True
                        
                        website_data.cta_elements.append(cta_data)
            
            # Follow checkout and contact links to analyze those pages
            checkout_links = [link for link in website_data.links if link['is_checkout']]
            contact_links = [link for link in website_data.links if link['is_contact']]
            
            # Limit to 3 links of each type to avoid excessive crawling
            for link in checkout_links[:3]:
                checkout_page = await self._crawl_page(link['url'])
                if checkout_page:
                    website_data.checkout_pages.append(checkout_page)
            
            for link in contact_links[:3]:
                contact_page = await self._crawl_page(link['url'])
                if contact_page:
                    website_data.contact_pages.append(contact_page)
            
            # Add crawled pages to the pages list
            website_data.pages = website_data.checkout_pages + website_data.contact_pages
            
            logger.info(f"Website crawling completed for {url}")
            return website_data
            
        except aiohttp.ClientError as e:
            error_msg = f"Error crawling website: {str(e)}"
            logger.error(error_msg)
            website_data.error = error_msg
            return website_data
        except Exception as e:
            error_msg = f"Unexpected error crawling website: {str(e)}"
            logger.error(error_msg, exc_info=True)
            website_data.error = error_msg
            return website_data
    
    async def _crawl_page(self, url: str) -> Optional[Dict[str, Any]]:
        """Crawl a single page and extract basic information"""
        try:
            async with self.session.get(url, allow_redirects=True, timeout=aiohttp.ClientTimeout(total=DEFAULT_TIMEOUT)) as response:
                if response.status != 200:
                    return None
                
                start_time = time.time()
                html = await response.text()
                load_time = time.time() - start_time
                
                soup = BeautifulSoup(html, 'html.parser')
                
                page_data = {
                    'url': url,
                    'title': soup.title.string if soup.title else "",
                    'html': html,
                    'load_time': load_time,
                    'forms': []
                }
                
                # Extract forms on this page
                for form in soup.find_all('form'):
                    form_data = {
                        'action': form.get('action', ''),
                        'method': form.get('method', 'get'),
                        'fields': []
                    }
                    
                    for input_field in form.find_all(['input', 'select', 'textarea']):
                        field_type = input_field.name
                        if field_type == 'input':
                            field_type = input_field.get('type', 'text')
                        
                        form_data['fields'].append({
                            'type': field_type,
                            'name': input_field.get('name', ''),
                            'id': input_field.get('id', ''),
                            'placeholder': input_field.get('placeholder', ''),
                            'required': input_field.has_attr('required')
                        })
                    
                    page_data['forms'].append(form_data)
                
                return page_data
                
        except Exception as e:
            logger.error(f"Error crawling page {url}: {str(e)}")
            return None


class TrendEnrichmentClient:
    def __init__(self, config: ConfigManager):
        self.config = config
        self.website_crawler = None
        self.llm_client = None
        
    async def get_trend_data(self, url: str, industry_info: Optional[IndustryInfo] = None) -> Dict[str, Any]:
        """Get trend data from existing JSON file instead of calling trend_enrichment.py"""
        logger.info(f"Getting trend data for {url}")
        
        # Extract domain name from URL for JSON filename
        parsed_url = urlparse(url)
        domain = parsed_url.netloc
        # Replace dots with underscores for filename
        domain_filename = domain.replace('.', '_')
        json_filename = f"{domain_filename}.json"
        
        logger.info(f"Looking for trend enrichment data in file: {json_filename}")
        
        try:
            # Try to load the JSON file
            with open(json_filename, 'r', encoding='utf-8') as f:
                result = json.load(f)
                logger.info(f"Successfully loaded trend data from {json_filename}")
                
                # Check if the data is empty or incomplete
                if not result or not self._is_trend_data_complete(result):
                    logger.warning(f"Trend data from {json_filename} is incomplete, using fallback scraping")
                    return await self._generate_fallback_trend_data_from_scrape(url, industry_info)
                
                return result
        except FileNotFoundError:
            logger.warning(f"Trend enrichment file {json_filename} not found, using fallback scraping")
            return await self._generate_fallback_trend_data_from_scrape(url, industry_info)
        except json.JSONDecodeError:
            logger.error(f"Error parsing trend enrichment file {json_filename}, using fallback scraping")
            return await self._generate_fallback_trend_data_from_scrape(url, industry_info)
        except Exception as e:
            logger.error(f"Error loading trend enrichment data: {str(e)}, using fallback scraping")
            return await self._generate_fallback_trend_data_from_scrape(url, industry_info)
    
    def _is_trend_data_complete(self, data: Dict[str, Any]) -> bool:
        """Check if trend data is complete and has all required sections"""
        required_sections = [
            "industry_detection",
            "ai_integration_conversion_friction",
            "customer_journey_mapping",
            "industry_trends"
        ]
        
        for section in required_sections:
            if section not in data or not data[section]:
                return False
        
        return True
    
    async def _generate_fallback_trend_data_from_scrape(self, url: str, industry_info: Optional[IndustryInfo] = None) -> Dict[str, Any]:
        """Generate fallback trend data by scraping the website directly"""
        logger.warning(f"Using fallback scraping to generate trend data for {url}")
        
        # Initialize website crawler if not already done
        if self.website_crawler is None:
            self.website_crawler = WebsiteCrawler(ConfigManager())
            await self.website_crawler.initialize()
        
        # Initialize LLM client if needed for enhanced analysis
        if self.llm_client is None:
            self.llm_client = LLMClient(ConfigManager())
            await self.llm_client.initialize()
        
        try:
            # Scrape the website
            website_data = await self.website_crawler.crawl(url)
            
            # Detect industry if not provided
            if not industry_info or industry_info.industry == "Unknown":
                industry_info = self._detect_industry_from_scraped_data(website_data)
            
            # Generate trend data based on scraped content
            trend_data = self._generate_trend_data_from_scraped_content(website_data, industry_info)
            
            # Enhance trend data with LLM if possible
            try:
                enhanced_data = await self._enhance_trend_data_with_llm(website_data, industry_info, trend_data)
                if enhanced_data:
                    trend_data = enhanced_data
            except Exception as e:
                logger.error(f"Error enhancing trend data with LLM: {str(e)}")
            
            return trend_data
        except Exception as e:
            logger.error(f"Error in fallback scraping: {str(e)}")
            return self._generate_fallback_trend_data(url, industry_info)
        finally:
            # Close the website crawler
            if self.website_crawler:
                await self.website_crawler.close()
            
            # Close the LLM client
            if self.llm_client:
                await self.llm_client.close()
    
    async def _enhance_trend_data_with_llm(self, website_data: WebsiteData, industry_info: IndustryInfo, 
                                          base_trend_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Enhance trend data with LLM insights"""
        if not self.llm_client:
            return None
        
        try:
            # Create a prompt for the LLM to enhance the trend data
            prompt = f"""
            Based on the following website information, please enhance the trend data with more specific insights:
            
            Website URL: {website_data.url}
            Industry: {industry_info.industry}
            Sub-industry: {industry_info.sub_industry}
            Website Title: {website_data.title}
            Meta Description: {website_data.meta_description}
            Has Chat: {"Yes" if website_data.has_chat else "No"}
            Has SSL: {"Yes" if website_data.has_ssl else "No"}
            Payment Methods: {', '.join(website_data.payment_methods) if website_data.payment_methods else "None detected"}
            Trust Signals: {', '.join([signal['name'] for signal in website_data.trust_signals]) if website_data.trust_signals else "None detected"}
            
            Please provide additional insights for:
            1. Industry-specific trends
            2. AI integration opportunities specific to this website
            3. Conversion friction points specific to this industry
            4. User pain points common in this industry
            
            Return a JSON object with these sections enhanced with specific, actionable insights.
            """
            
            response = await self.llm_client.ask(prompt)
            
            # Try to extract JSON from the response
            try:
                # Find JSON in the response
                json_match = re.search(r'```json\s*(.*?)\s*```', response, re.DOTALL)
                if json_match:
                    response = json_match.group(1)
                
                # Clean up any non-JSON text
                response = re.sub(r'^[^{]*', '', response)
                response = re.sub(r'[^}]*$', '', response)
                
                enhanced_data = json.loads(response)
                
                # Merge enhanced data with base trend data
                merged_data = base_trend_data.copy()
                
                # Update industry trends if provided
                if "industry_trends" in enhanced_data and enhanced_data["industry_trends"]:
                    merged_data["industry_trends"] = enhanced_data["industry_trends"]
                
                # Update AI integration opportunities if provided
                if "ai_integration_opportunities" in enhanced_data and enhanced_data["ai_integration_opportunities"]:
                    if "ai_integration_conversion_friction" not in merged_data:
                        merged_data["ai_integration_conversion_friction"] = {}
                    merged_data["ai_integration_conversion_friction"]["ai_integration_opportunities"] = enhanced_data["ai_integration_opportunities"]
                
                # Update conversion friction if provided
                if "conversion_friction" in enhanced_data and enhanced_data["conversion_friction"]:
                    if "ai_integration_conversion_friction" not in merged_data:
                        merged_data["ai_integration_conversion_friction"] = {}
                    merged_data["ai_integration_conversion_friction"]["conversion_friction_audit"] = enhanced_data["conversion_friction"]
                
                # Update user pain points if provided
                if "user_pain_points" in enhanced_data and enhanced_data["user_pain_points"]:
                    merged_data["user_pain_points_summary"] = enhanced_data["user_pain_points"]
                
                return merged_data
            except Exception as e:
                logger.error(f"Error parsing LLM response for trend enhancement: {str(e)}")
                return None
        except Exception as e:
            logger.error(f"Error enhancing trend data with LLM: {str(e)}")
            return None
    
    def _detect_industry_from_scraped_data(self, website_data: WebsiteData) -> IndustryInfo:
        """Detect industry based on scraped website data"""
        text = website_data.text.lower() if website_data.text else ""
        title = website_data.title.lower() if website_data.title else ""
        meta_description = website_data.meta_description.lower() if website_data.meta_description else ""
        
        # Define industry keywords
        industry_keywords = {
            "Technology": ["software", "tech", "digital", "app", "cloud", "saas", "platform", "ai", "automation"],
            "E-Commerce": ["shop", "store", "buy", "cart", "checkout", "product", "purchase", "shipping"],
            "Healthcare": ["health", "medical", "doctor", "patient", "clinic", "wellness", "therapy", "treatment"],
            "Finance": ["bank", "finance", "money", "invest", "loan", "credit", "payment", "insurance"],
            "Education": ["learn", "course", "school", "training", "education", "student", "class", "teach"],
            "Real Estate": ["property", "home", "house", "apartment", "real estate", "rent", "mortgage"],
            "Travel": ["travel", "hotel", "flight", "booking", "vacation", "trip", "destination", "tour"],
            "Food & Beverage": ["food", "restaurant", "menu", "order", "delivery", "recipe", "catering"],
            "Marketing": ["marketing", "agency", "campaign", "brand", "advertising", "seo", "content"],
            "Professional Services": ["service", "consulting", "legal", "accounting", "business", "solution"]
        }
        
        # Count keyword occurrences
        industry_scores = {}
        for industry, keywords in industry_keywords.items():
            score = 0
            for keyword in keywords:
                score += text.count(keyword) * 1
                score += title.count(keyword) * 3
                score += meta_description.count(keyword) * 2
            industry_scores[industry] = score
        
        # Find industry with highest score
        if industry_scores:
            top_industry = max(industry_scores.items(), key=lambda x: x[1])[0]
            
            # Define sub-industries
            sub_industries = {
                "Technology": ["Software Development", "IT Services", "Cloud Computing", "Mobile Apps"],
                "E-Commerce": ["Retail", "Fashion", "Electronics", "Home Goods"],
                "Healthcare": ["Medical Services", "Wellness", "Fitness", "Mental Health"],
                "Finance": ["Banking", "Investment", "Insurance", "Financial Services"],
                "Education": ["Online Learning", "Higher Education", "Professional Training"],
                "Real Estate": ["Residential", "Commercial", "Property Management"],
                "Travel": ["Hotels", "Flights", "Vacation Packages", "Travel Agency"],
                "Food & Beverage": ["Restaurant", "Food Delivery", "Catering", "Grocery"],
                "Marketing": ["Digital Marketing", "Advertising", "PR", "Content Marketing"],
                "Professional Services": ["Consulting", "Legal", "Accounting", "Business Services"]
            }
            
            # Default sub-industry
            sub_industry = sub_industries.get(top_industry, ["General"])[0]
            
            # Get related industries (next 2 highest scores)
            sorted_industries = sorted(industry_scores.items(), key=lambda x: x[1], reverse=True)
            related_industries = [ind for ind, score in sorted_industries[1:3] if score > 0]
            
            return IndustryInfo(
                industry=top_industry,
                sub_industry=sub_industry,
                confidence=0.7,
                related_industries=related_industries
            )
        
        # Default if no matches
        return IndustryInfo(
            industry="E-Commerce",
            sub_industry="Retail",
            confidence=0.3,
            related_industries=["Technology"]
        )
    
    def _generate_trend_data_from_scraped_content(self, website_data: WebsiteData, industry_info: IndustryInfo) -> Dict[str, Any]:
        """Generate trend data based on scraped website content"""
        industry = industry_info.industry
        sub_industry = industry_info.sub_industry
        
        # Extract key information from website data
        has_checkout = any(form.get('is_checkout', False) for form in website_data.forms)
        has_contact = any(form.get('is_contact', False) for form in website_data.forms)
        has_chat = website_data.has_chat
        payment_methods = website_data.payment_methods
        trust_signals = [signal['name'] for signal in website_data.trust_signals]
        
        # Generate industry-specific issues and recommendations
        payment_checkout_issues = []
        contact_communication_issues = []
        conversion_friction_issues = []
        
        # Payment/checkout issues
        if not has_checkout:
            payment_checkout_issues.append("No clear checkout process detected")
        if not payment_methods:
            payment_checkout_issues.append("Limited payment options detected")
        
        # Contact/communication issues
        if not has_contact:
            contact_communication_issues.append("No clear contact methods detected")
        if not has_chat:
            contact_communication_issues.append("No live chat option detected")
        
        # Conversion friction issues
        if len(website_data.cta_elements) < 3:
            conversion_friction_issues.append("Limited call-to-action elements")
        if not trust_signals:
            conversion_friction_issues.append("Few trust signals detected")
        
        # Generate AI integration opportunities based on industry
        ai_opportunities = []
        
        # Common AI opportunities for all industries
        ai_opportunities.append({
            "opportunity": "AI chatbot for customer support",
            "potential_impact": "High",
            "implementation_complexity": "Medium",
            "recommended_solution": "Dialogflow or Intercom",
            "estimated_roi": "20-30% reduction in support costs, 10-15% increase in conversion rate",
            "effort_estimate": "40-60 developer hours ($4,000-$6,000)"
        })
        
        # Industry-specific AI opportunities
        if industry == "E-Commerce":
            ai_opportunities.append({
                "opportunity": "Product recommendation engine",
                "potential_impact": "High",
                "implementation_complexity": "Medium",
                "recommended_solution": "Dynamic Yield or Nosto",
                "estimated_roi": "10-20% increase in average order value",
                "effort_estimate": "60-80 developer hours ($6,000-$8,000)"
            })
            ai_opportunities.append({
                "opportunity": "Abandoned cart recovery automation",
                "potential_impact": "High",
                "implementation_complexity": "Low",
                "recommended_solution": "Klaviyo or Mailchimp",
                "estimated_roi": "15-25% recovery of abandoned carts",
                "effort_estimate": "20-30 developer hours ($2,000-$3,000)"
            })
        elif industry == "Healthcare":
            ai_opportunities.append({
                "opportunity": "Appointment scheduling automation",
                "potential_impact": "High",
                "implementation_complexity": "Medium",
                "recommended_solution": "Calendly with custom integration",
                "estimated_roi": "30-40% reduction in scheduling overhead",
                "effort_estimate": "40-60 developer hours ($4,000-$6,000)"
            })
        elif industry == "Finance":
            ai_opportunities.append({
                "opportunity": "Financial advice chatbot",
                "potential_impact": "Medium",
                "implementation_complexity": "High",
                "recommended_solution": "Custom GPT solution with compliance features",
                "estimated_roi": "15-25% increase in qualified leads",
                "effort_estimate": "80-120 developer hours ($8,000-$12,000)"
            })
        
        # Generate industry trends
        market_shifts = []
        
        # Common trends for all industries
        market_shifts.append({
            "trend": "Increasing adoption of AI for customer service",
            "relevance": "High",
            "source": "Industry Research"
        })
        market_shifts.append({
            "trend": "Mobile-first customer experiences",
            "relevance": "High",
            "source": "UX Research"
        })
        
        # Industry-specific trends
        if industry == "E-Commerce":
            market_shifts.append({
                "trend": "Voice commerce and visual search",
                "relevance": "Medium",
                "source": "Retail Technology Report"
            })
            market_shifts.append({
                "trend": "Augmented reality for product visualization",
                "relevance": "Medium",
                "source": "E-Commerce Trends 2025"
            })
        elif industry == "Healthcare":
            market_shifts.append({
                "trend": "Telemedicine and remote monitoring",
                "relevance": "High",
                "source": "Healthcare Digital Transformation Report"
            })
            market_shifts.append({
                "trend": "AI-powered diagnostics",
                "relevance": "Medium",
                "source": "Medical Technology Forecast"
            })
        elif industry == "Finance":
            market_shifts.append({
                "trend": "Robo-advisors and automated investing",
                "relevance": "High",
                "source": "FinTech Industry Report"
            })
            market_shifts.append({
                "trend": "Blockchain for secure transactions",
                "relevance": "Medium",
                "source": "Financial Technology Trends"
            })
        
        # Generate competitor analysis
        competitors = [
            {
                "name": f"Leading {industry} Provider",
                "strengths": ["Streamlined checkout", "Multiple payment options", "24/7 customer support"]
            },
            {
                "name": f"Innovative {industry} Startup",
                "strengths": ["AI-powered recommendations", "Mobile-first design", "Personalized experiences"]
            }
        ]
        
        # Generate friction points
        friction_points = [
            {
                "point": "Complex navigation menu" if len(website_data.links) > 20 else "Limited navigation options",
                "impact": "High",
                "solution": "Simplify menu structure" if len(website_data.links) > 20 else "Expand navigation options",
                "severity_score": 4 if len(website_data.links) > 20 else 3,
                "effort_estimate": "10-20 developer hours ($1,000-$2,000)",
                "roi_estimate": "5-10% improvement in user engagement"
            },
            {
                "point": "Lack of clear next steps",
                "impact": "High",
                "solution": "Implement clearer CTAs",
                "severity_score": 4,
                "effort_estimate": "5-10 developer hours ($500-$1,000)",
                "roi_estimate": "10-15% increase in click-through rates"
            }
        ]
        
        # Add industry-specific friction points
        if industry == "E-Commerce":
            friction_points.append({
                "point": "Complex checkout process",
                "impact": "High",
                "solution": "Streamline checkout to fewer steps",
                "severity_score": 5,
                "effort_estimate": "20-40 developer hours ($2,000-$4,000)",
                "roi_estimate": "15-25% reduction in cart abandonment"
            })
        elif industry == "Healthcare":
            friction_points.append({
                "point": "Complicated appointment booking",
                "impact": "High",
                "solution": "Implement online scheduling system",
                "severity_score": 4,
                "effort_estimate": "30-50 developer hours ($3,000-$5,000)",
                "roi_estimate": "20-30% increase in appointment bookings"
            })
        
        # Generate KPI measurements
        kpi_measurements = [
            {
                "metric": "Conversion Rate",
                "target_value": "Increase by 15-25%",
                "measurement_tool": "Google Analytics",
                "reporting_frequency": "Weekly"
            },
            {
                "metric": "Customer Support Tickets",
                "target_value": "Reduce by 20-30%",
                "measurement_tool": "Help Desk Software",
                "reporting_frequency": "Monthly"
            },
            {
                "metric": "Average Order Value",
                "target_value": "Increase by 10-20%",
                "measurement_tool": "E-commerce Platform Analytics",
                "reporting_frequency": "Monthly"
            }
        ]
        
        # Generate tech stack recommendations
        tech_stack_recommendations = [
            {
                "name": "Intercom",
                "description": "Customer messaging platform with chatbot capabilities",
                "cost_estimate": "$49-$499/month depending on features",
                "pros": ["Easy to implement", "Powerful automation", "Good analytics"],
                "cons": ["Can be expensive at scale", "Limited customization"],
                "integration_ease": "Medium",
                "best_use_cases": ["Customer support automation", "Lead qualification"]
            },
            {
                "name": "Klaviyo",
                "description": "Email marketing automation platform",
                "cost_estimate": "$20-$1,000+/month based on list size",
                "pros": ["Powerful segmentation", "E-commerce integrations", "Detailed analytics"],
                "cons": ["Learning curve", "Cost increases with list size"],
                "integration_ease": "Medium",
                "best_use_cases": ["Abandoned cart recovery", "Customer retention"]
            },
            {
                "name": "Dialogflow",
                "description": "Google's conversational AI platform",
                "cost_estimate": "Free tier available, $0.002-$0.006 per request for advanced features",
                "pros": ["Powerful NLP", "Google integration", "Multi-language support"],
                "cons": ["Technical implementation", "Complex for non-developers"],
                "integration_ease": "Low",
                "best_use_cases": ["Advanced chatbots", "Voice assistants"]
            }
        ]
        
        # Generate risk analysis
        risk_analysis = [
            {
                "risk": "Implementation delays due to technical complexity",
                "likelihood": "Medium",
                "impact": "High",
                "mitigation": "Start with simpler integrations first, use phased approach"
            },
            {
                "risk": "User adoption resistance",
                "likelihood": "Medium",
                "impact": "High",
                "mitigation": "Provide clear user guidance, implement gradual rollout"
            },
            {
                "risk": "Integration issues with existing systems",
                "likelihood": "High",
                "impact": "Medium",
                "mitigation": "Conduct thorough compatibility testing before full deployment"
            }
        ]
        
        # Generate implementation roadmap
        implementation_roadmap = [
            {
                "name": "Phase 1: Quick Wins",
                "timeline": "Weeks 1-4",
                "description": "Implement low-effort, high-impact changes",
                "tasks": [
                    {
                        "name": "Optimize CTAs",
                        "effort": "Low",
                        "impact": "High",
                        "owner": "Designer/Developer"
                    },
                    {
                        "name": "Add trust signals",
                        "effort": "Low",
                        "impact": "Medium",
                        "owner": "Developer"
                    },
                    {
                        "name": "Basic chatbot implementation",
                        "effort": "Medium",
                        "impact": "High",
                        "owner": "Developer/Marketer"
                    }
                ]
            },
            {
                "name": "Phase 2: Core Improvements",
                "timeline": "Weeks 5-12",
                "description": "Address major friction points",
                "tasks": [
                    {
                        "name": "Streamline checkout process",
                        "effort": "High",
                        "impact": "High",
                        "owner": "Developer"
                    },
                    {
                        "name": "Implement email automation",
                        "effort": "Medium",
                        "impact": "High",
                        "owner": "Marketer/Developer"
                    },
                    {
                        "name": "Enhance mobile experience",
                        "effort": "Medium",
                        "impact": "High",
                        "owner": "Developer/Designer"
                    }
                ]
            },
            {
                "name": "Phase 3: Advanced AI Integration",
                "timeline": "Months 4-6",
                "description": "Implement sophisticated AI solutions",
                "tasks": [
                    {
                        "name": "Personalization engine",
                        "effort": "High",
                        "impact": "High",
                        "owner": "Developer/Data Scientist"
                    },
                    {
                        "name": "Advanced chatbot flows",
                        "effort": "Medium",
                        "impact": "Medium",
                        "owner": "Developer/Marketer"
                    },
                    {
                        "name": "Analytics and optimization",
                        "effort": "Medium",
                        "impact": "High",
                        "owner": "Analyst/Marketer"
                    }
                ]
            }
        ]
        
        # Assemble the complete trend data
        return {
            "meta": {
                "url": website_data.url,
                "scan_date": datetime.now().isoformat(),
                "scan_duration_ms": 0,
                "is_fallback_data": True
            },
            "industry_detection": {
                "industry": industry,
                "sub_industry": sub_industry,
                "confidence": industry_info.confidence,
                "related_industries": industry_info.related_industries
            },
            "ai_integration_conversion_friction": {
                "payment_checkout_audit": {
                    "issues": payment_checkout_issues,
                    "recommendations": [
                        "Add more payment methods",
                        "Implement one-page checkout",
                        "Add guest checkout option"
                    ],
                    "severity_scores": {
                        "overall": 4 if payment_checkout_issues else 2,
                        "details": [
                            {"issue": issue, "score": 4 if "no" in issue.lower() else 3} 
                            for issue in payment_checkout_issues
                        ]
                    },
                                        "effort_estimates": {
                        "add_payment_methods": "5-10 developer hours ($500-$1,000)",
                        "one_page_checkout": "20-40 developer hours ($2,000-$4,000)",
                        "guest_checkout": "10-20 developer hours ($1,000-$2,000)"
                    },
                    "roi_estimates": {
                        "add_payment_methods": "5-10% increase in conversion rate",
                        "one_page_checkout": "15-25% reduction in cart abandonment",
                        "guest_checkout": "10-20% increase in conversion rate"
                    }
                },
                "contact_communication_audit": {
                    "issues": contact_communication_issues,
                    "recommendations": [
                        "Add floating contact button",
                        "Implement AI chatbot",
                        "Make contact information visible on all pages"
                    ],
                    "severity_scores": {
                        "overall": 4 if contact_communication_issues else 2,
                        "details": [
                            {"issue": issue, "score": 4 if "no" in issue.lower() else 3} 
                            for issue in contact_communication_issues
                        ]
                    },
                    "effort_estimates": {
                        "floating_contact_button": "3-5 developer hours ($300-$500)",
                        "ai_chatbot": "20-40 developer hours ($2,000-$4,000)",
                        "visible_contact_info": "2-4 developer hours ($200-$400)"
                    },
                    "roi_estimates": {
                        "floating_contact_button": "5-10% increase in contact form submissions",
                        "ai_chatbot": "20-30% reduction in support tickets, 5-10% increase in conversion",
                        "visible_contact_info": "3-8% increase in customer inquiries"
                    }
                },
                "conversion_friction_audit": {
                    "issues": conversion_friction_issues,
                    "recommendations": [
                        "Redesign CTAs with action-oriented text",
                        "Add trust signals throughout the site",
                        "Optimize page load speed"
                    ],
                    "severity_scores": {
                        "overall": 4 if conversion_friction_issues else 2,
                        "details": [
                            {"issue": issue, "score": 4 if "limited" in issue.lower() or "few" in issue.lower() else 3} 
                            for issue in conversion_friction_issues
                        ]
                    },
                    "effort_estimates": {
                        "redesign_ctas": "5-10 developer hours ($500-$1,000)",
                        "add_trust_signals": "5-15 developer hours ($500-$1,500)",
                        "optimize_page_load": "10-30 developer hours ($1,000-$3,000)"
                    },
                    "roi_estimates": {
                        "redesign_ctas": "10-20% increase in click-through rates",
                        "add_trust_signals": "5-15% increase in conversion rate",
                        "optimize_page_load": "7-12% reduction in bounce rate"
                    }
                },
                "ai_integration_opportunities": ai_opportunities
            },
            "customer_journey_mapping": {
                "friction_points": friction_points
            },
            "competitor_analysis": {
                "competitors": competitors
            },
            "industry_trends": {
                "market_shifts": market_shifts
            },
            "trend_insights": [
                {
                    "category": "AI Integration",
                    "insight": "AI chatbots can reduce customer service costs by 30%",
                    "source": "Industry Research",
                    "relevance": "High"
                },
                {
                    "category": "Conversion Optimization",
                    "insight": "Clear CTAs can increase conversion rates by 15-25%",
                    "source": "UX Research",
                    "relevance": "High"
                },
                {
                    "category": "Industry Trend",
                    "insight": f"Mobile traffic now accounts for over 60% of visits in the {industry} sector",
                    "source": "Market Analysis",
                    "relevance": "High"
                }
            ],
            "kpi_measurements": kpi_measurements,
            "tech_stack_recommendations": tech_stack_recommendations,
            "risk_analysis": risk_analysis,
            "implementation_roadmap": implementation_roadmap,
            "sustainability_ethics": {
                "overall_score": 3,
                "justification": "The recommended AI implementations balance automation efficiency with human oversight, ensuring ethical use of customer data while reducing resource consumption through digital optimization.",
                "scores_by_recommendation": [
                    {
                        "recommendation": "AI Chatbot",
                        "score": 4,
                        "justification": "Reduces paper waste and travel needs while maintaining human escalation options"
                    },
                    {
                        "recommendation": "Email Automation",
                        "score": 3,
                        "justification": "Efficient communication but requires careful data privacy considerations"
                    },
                    {
                        "recommendation": "Personalization Engine",
                        "score": 2,
                        "justification": "Higher computational resources required but can reduce marketing waste"
                    }
                ]
            },
            "is_fallback_data": True
        }
    
    def _generate_fallback_trend_data(self, url: str, industry_info: Optional[IndustryInfo] = None) -> Dict[str, Any]:
        """Generate fallback trend data when trend enrichment file is not found"""
        industry = "Unknown"
        sub_industry = "Unknown"
        
        if industry_info:
            industry = industry_info.industry
            sub_industry = industry_info.sub_industry
        
        return {
            "meta": {
                "url": url,
                "scan_date": datetime.now().isoformat(),
                "scan_duration_ms": 0
            },
            "industry_detection": {
                "industry": industry,
                "sub_industry": sub_industry,
                "confidence": 0.5,
                "related_industries": []
            },
            "ai_integration_conversion_friction": {
                "payment_checkout_audit": {
                    "issues": [
                        "Limited payment options",
                        "Multi-step checkout process"
                    ],
                    "recommendations": [
                        "Add more payment methods",
                        "Implement one-page checkout"
                    ],
                    "severity_scores": {
                        "overall": 4,
                        "details": [
                            {"issue": "Limited payment options", "score": 3},
                            {"issue": "Multi-step checkout process", "score": 4}
                        ]
                    },
                    "effort_estimates": {
                        "add_payment_methods": "5-10 developer hours ($500-$1,000)",
                        "one_page_checkout": "20-40 developer hours ($2,000-$4,000)"
                    },
                    "roi_estimates": {
                        "add_payment_methods": "5-10% increase in conversion rate",
                        "one_page_checkout": "15-25% reduction in cart abandonment"
                    }
                },
                "contact_communication_audit": {
                    "issues": [
                        "Contact form buried in navigation",
                        "No live chat option"
                    ],
                    "recommendations": [
                        "Add floating contact button",
                        "Implement AI chatbot"
                    ],
                    "severity_scores": {
                        "overall": 3,
                        "details": [
                            {"issue": "Contact form buried in navigation", "score": 3},
                            {"issue": "No live chat option", "score": 4}
                        ]
                    },
                    "effort_estimates": {
                        "floating_contact_button": "3-5 developer hours ($300-$500)",
                        "ai_chatbot": "20-40 developer hours ($2,000-$4,000)"
                    },
                    "roi_estimates": {
                        "floating_contact_button": "5-10% increase in contact form submissions",
                        "ai_chatbot": "20-30% reduction in support tickets, 5-10% increase in conversion"
                    }
                },
                "conversion_friction_audit": {
                    "issues": [
                        "Unclear call-to-action buttons",
                        "Slow page load speed"
                    ],
                    "recommendations": [
                        "Redesign CTAs with action-oriented text",
                        "Optimize images and scripts"
                    ],
                    "severity_scores": {
                        "overall": 4,
                        "details": [
                            {"issue": "Unclear call-to-action buttons", "score": 4},
                            {"issue": "Slow page load speed", "score": 4}
                        ]
                    },
                    "effort_estimates": {
                        "redesign_ctas": "5-10 developer hours ($500-$1,000)",
                        "optimize_images_scripts": "10-20 developer hours ($1,000-$2,000)"
                    },
                    "roi_estimates": {
                        "redesign_ctas": "10-20% increase in click-through rates",
                        "optimize_images_scripts": "7-12% reduction in bounce rate"
                    }
                },
                "ai_integration_opportunities": [
                    {
                        "opportunity": "AI chatbot for customer support",
                        "potential_impact": "High",
                        "implementation_complexity": "Medium",
                        "recommended_solution": "Dialogflow or Intercom",
                        "estimated_roi": "20-30% reduction in support costs, 5-10% increase in conversion",
                        "effort_estimate": "40-60 developer hours ($4,000-$6,000)"
                    },
                    {
                        "opportunity": "Email automation for abandoned carts",
                        "potential_impact": "Medium",
                        "implementation_complexity": "Low",
                        "recommended_solution": "Klaviyo or Mailchimp",
                        "estimated_roi": "15-25% recovery of abandoned carts",
                        "effort_estimate": "20-30 developer hours ($2,000-$3,000)"
                    }
                ]
            },
            "customer_journey_mapping": {
                "friction_points": [
                    {
                        "point": "Complex navigation menu",
                        "impact": "High",
                        "solution": "Simplify menu structure",
                        "severity_score": 4,
                        "effort_estimate": "10-20 developer hours ($1,000-$2,000)",
                        "roi_estimate": "5-10% improvement in user engagement"
                    },
                    {
                        "point": "Lack of clear next steps",
                        "impact": "High",
                        "solution": "Implement clearer CTAs",
                        "severity_score": 4,
                        "effort_estimate": "5-10 developer hours ($500-$1,000)",
                        "roi_estimate": "10-15% increase in click-through rates"
                    }
                ]
            },
            "competitor_analysis": {
                "competitors": [
                    {
                        "name": f"Leading {industry} Provider",
                        "strengths": ["Streamlined checkout", "Multiple payment options"]
                    }
                ]
            },
            "industry_trends": {
                "market_shifts": [
                    {
                        "trend": f"Increasing adoption of AI in {industry}",
                        "relevance": "High",
                        "source": "Industry Research"
                    },
                    {
                        "trend": "Mobile-first customer experiences",
                        "relevance": "High",
                        "source": "UX Research"
                    }
                ]
            },
            "kpi_measurements": [
                {
                    "metric": "Conversion Rate",
                    "target_value": "Increase by 15-25%",
                    "measurement_tool": "Google Analytics",
                    "reporting_frequency": "Weekly"
                },
                {
                    "metric": "Customer Support Tickets",
                    "target_value": "Reduce by 20-30%",
                    "measurement_tool": "Help Desk Software",
                    "reporting_frequency": "Monthly"
                }
            ],
            "tech_stack_recommendations": [
                {
                    "name": "Intercom",
                    "description": "Customer messaging platform with chatbot capabilities",
                    "cost_estimate": "$49-$499/month depending on features",
                    "pros": ["Easy to implement", "Powerful automation", "Good analytics"],
                    "cons": ["Can be expensive at scale", "Limited customization"],
                    "integration_ease": "Medium",
                    "best_use_cases": ["Customer support automation", "Lead qualification"]
                },
                {
                    "name": "Klaviyo",
                    "description": "Email marketing automation platform",
                    "cost_estimate": "$20-$1,000+/month based on list size",
                    "pros": ["Powerful segmentation", "E-commerce integrations", "Detailed analytics"],
                    "cons": ["Learning curve", "Cost increases with list size"],
                    "integration_ease": "Medium",
                    "best_use_cases": ["Abandoned cart recovery", "Customer retention"]
                }
            ],
            "risk_analysis": [
                {
                    "risk": "Implementation delays due to technical complexity",
                    "likelihood": "Medium",
                    "impact": "High",
                    "mitigation": "Start with simpler integrations first, use phased approach"
                },
                {
                    "risk": "User adoption resistance",
                    "likelihood": "Medium",
                    "impact": "High",
                    "mitigation": "Provide clear user guidance, implement gradual rollout"
                }
            ],
            "implementation_roadmap": [
                {
                    "name": "Phase 1: Quick Wins",
                    "timeline": "Weeks 1-4",
                    "description": "Implement low-effort, high-impact changes",
                    "tasks": [
                        {
                            "name": "Optimize CTAs",
                            "effort": "Low",
                            "impact": "High",
                            "owner": "Designer/Developer"
                        },
                        {
                            "name": "Add trust signals",
                            "effort": "Low",
                            "impact": "Medium",
                            "owner": "Developer"
                        }
                    ]
                },
                {
                    "name": "Phase 2: Core Improvements",
                    "timeline": "Weeks 5-12",
                    "description": "Address major friction points",
                    "tasks": [
                        {
                            "name": "Implement AI chatbot",
                            "effort": "Medium",
                            "impact": "High",
                            "owner": "Developer/Marketer"
                        },
                        {
                            "name": "Set up email automation",
                            "effort": "Medium",
                            "impact": "High",
                            "owner": "Marketer/Developer"
                        }
                    ]
                }
            ],
            "sustainability_ethics": {
                "overall_score": 3,
                "justification": "The recommended AI implementations balance automation efficiency with human oversight, ensuring ethical use of customer data while reducing resource consumption through digital optimization.",
                "scores_by_recommendation": [
                    {
                        "recommendation": "AI Chatbot",
                        "score": 4,
                        "justification": "Reduces paper waste and travel needs while maintaining human escalation options"
                    },
                    {
                        "recommendation": "Email Automation",
                        "score": 3,
                        "justification": "Efficient communication but requires careful data privacy considerations"
                    }
                ]
            },
            "is_fallback_data": True
        }


class IndustryDetector:
    def __init__(self, config: ConfigManager, llm_client: LLMClient):
        self.config = config
        self.llm_client = llm_client
        
    async def detect_industry(self, website_data: WebsiteData) -> IndustryInfo:
        """Detect industry and sub-industry from website data"""
        logger.info(f"Detecting industry for {website_data.url}")
        
        # Extract relevant text for industry detection
        text = website_data.text[:5000] if website_data.text else ""  # Limit to first 5000 chars
        title = website_data.title
        meta_description = website_data.meta_description
        
        # Use LLM to detect industry
        prompt = f"""
        Based on the following website content, determine the primary industry and sub-industry.
        
        Website URL: {website_data.url}
        Title: {title}
        Meta Description: {meta_description}
        
        Content excerpt:
        {text[:2000]}
        
        Return ONLY a JSON object with this exact format:
        {{
            "industry": "The primary industry (e.g., Technology, E-Commerce, Healthcare, etc.)",
            "sub_industry": "The specific sub-industry",
            "confidence": 0.XX,
            "related_industries": ["Related Industry 1", "Related Industry 2"]
        }}
        """
        
        try:
            llm_response = await self.llm_client.ask(prompt)
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', llm_response, re.DOTALL)
            if json_match:
                llm_response = json_match.group(1)
            
            # Clean up any non-JSON text
            llm_response = re.sub(r'^[^{]*', '', llm_response)
            llm_response = re.sub(r'[^}]*$', '', llm_response)
            
            result = json.loads(llm_response)
            
            industry_info = IndustryInfo(
                industry=result.get("industry", "Unknown"),
                sub_industry=result.get("sub_industry", "Unknown"),
                confidence=float(result.get("confidence", 0.5)),
                related_industries=result.get("related_industries", [])
            )
            
            logger.info(f"Detected industry: {industry_info.industry}/{industry_info.sub_industry} (confidence: {industry_info.confidence})")
            return industry_info
            
        except Exception as e:
            logger.error(f"Error detecting industry: {str(e)}")
            return self._fallback_industry_detection(website_data)
    
    def _fallback_industry_detection(self, website_data: WebsiteData) -> IndustryInfo:
        """Fallback method for industry detection"""
        logger.info("Using fallback industry detection")
        
        # Simple keyword-based detection
        text = website_data.text.lower() if website_data.text else ""
        title = website_data.title.lower() if website_data.title else ""
        
        # Define industry keywords
        industry_keywords = {
            "Technology": ["software", "tech", "digital", "app", "cloud", "saas", "platform"],
            "E-Commerce": ["shop", "store", "buy", "cart", "checkout", "product", "purchase"],
            "Healthcare": ["health", "medical", "doctor", "patient", "clinic", "wellness"],
            "Finance": ["bank", "finance", "money", "invest", "loan", "credit", "payment"],
            "Education": ["learn", "course", "school", "training", "education", "student"],
            "Real Estate": ["property", "home", "house", "apartment", "real estate", "rent"],
            "Travel": ["travel", "hotel", "flight", "booking", "vacation", "trip"],
            "Food & Beverage": ["food", "restaurant", "menu", "order", "delivery", "recipe"],
            "Marketing": ["marketing", "agency", "campaign", "brand", "advertising"],
            "Professional Services": ["service", "consulting", "legal", "accounting", "business"]
        }
        
        # Count keyword occurrences
        industry_scores = {}
        for industry, keywords in industry_keywords.items():
            score = 0
            for keyword in keywords:
                score += text.count(keyword) * 2
                score += title.count(keyword) * 5
            industry_scores[industry] = score
        
        # Find industry with highest score
        if industry_scores:
            top_industry = max(industry_scores.items(), key=lambda x: x[1])[0]
            
            # Define sub-industries
            sub_industries = {
                "Technology": ["Software Development", "IT Services", "Cloud Computing", "Mobile Apps"],
                "E-Commerce": ["Retail", "Fashion", "Electronics", "Home Goods"],
                "Healthcare": ["Medical Services", "Wellness", "Fitness", "Mental Health"],
                "Finance": ["Banking", "Investment", "Insurance", "Financial Services"],
                "Education": ["Online Learning", "Higher Education", "Professional Training"],
                "Real Estate": ["Residential", "Commercial", "Property Management"],
                "Travel": ["Hotels", "Flights", "Vacation Packages", "Travel Agency"],
                "Food & Beverage": ["Restaurant", "Food Delivery", "Catering", "Grocery"],
                "Marketing": ["Digital Marketing", "Advertising", "PR", "Content Marketing"],
                "Professional Services": ["Consulting", "Legal", "Accounting", "Business Services"]
            }
            
            # Default sub-industry
            sub_industry = sub_industries.get(top_industry, ["General"])[0]
            
            # Get related industries (next 2 highest scores)
            sorted_industries = sorted(industry_scores.items(), key=lambda x: x[1], reverse=True)
            related_industries = [ind for ind, score in sorted_industries[1:3] if score > 0]
            
            return IndustryInfo(
                industry=top_industry,
                sub_industry=sub_industry,
                confidence=0.6,
                related_industries=related_industries
            )
        
        # Default if no matches
        return IndustryInfo(
            industry="E-Commerce",
            sub_industry="Retail",
            confidence=0.3,
            related_industries=["Technology"]
        )


class AIIntegrationAnalyzer:
    def __init__(self, config: ConfigManager, llm_client: LLMClient):
        self.config = config
        self.llm_client = llm_client
        
    async def analyze_payment_checkout(self, website_data: WebsiteData, trend_data: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze payment and checkout processes"""
        logger.info(f"Analyzing payment and checkout for {website_data.url}")
        
        # Extract relevant data
        checkout_forms = [form for form in website_data.forms if form.get('is_checkout', False)]
        checkout_pages = website_data.checkout_pages
        payment_methods = website_data.payment_methods
        
        # Get AI integration trend data
        ai_integration_data = trend_data.get("ai_integration_conversion_friction", {})
        payment_checkout_trends = ai_integration_data.get("payment_checkout_audit", {})
        
        # Use LLM to analyze payment and checkout
        prompt = f"""
        Analyze the payment and checkout process for this website based on the following data:
        
        Website URL: {website_data.url}
        Number of checkout forms detected: {len(checkout_forms)}
        Number of checkout pages detected: {len(checkout_pages)}
        Payment methods detected: {', '.join(payment_methods) if payment_methods else 'None detected'}
        
        Trend data on payment/checkout:
        {json.dumps(payment_checkout_trends, indent=2) if payment_checkout_trends else 'No trend data available'}
        
        Provide a detailed analysis of:
        1. Payment & checkout issues
        2. Specific recommendations
        3. Severity of each issue (Critical/High/Medium/Low)
        4. Potential impact on conversion rate
        5. Effort estimate for each recommendation (in developer hours and cost)
        6. Expected ROI for each recommendation
        
        Return ONLY a JSON object with this exact format:
        {{
            "issues": [
                {{
                    "description": "Issue description",
                    "severity": "Critical/High/Medium/Low",
                    "severity_score": 1-5 (1=Low, 5=Critical),
                    "impact": "Description of impact on conversions",
                    "recommendations": ["Recommendation 1", "Recommendation 2"],
                    "effort_estimate": "X-Y developer hours ($A-$B)",
                    "roi_estimate": "Expected impact description"
                }},
                ...
            ],
            "general_recommendations": [
                "General recommendation 1",
                "General recommendation 2"
            ],
            "detected_payment_methods": ["Method 1", "Method 2"],
            "missing_recommended_payment_methods": ["Method 1", "Method 2"],
            "estimated_conversion_impact": "X% potential increase",
            "priority_weight": 0.XX (0.0-1.0 scale)
        }}
        """
        
        try:
            llm_response = await self.llm_client.ask(prompt)
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', llm_response, re.DOTALL)
            if json_match:
                llm_response = json_match.group(1)
            
            # Clean up any non-JSON text
            llm_response = re.sub(r'^[^{]*', '', llm_response)
            llm_response = re.sub(r'[^}]*$', '', llm_response)
            
            result = json.loads(llm_response)
            
            # Add severity scores if not present
            for issue in result.get("issues", []):
                if "severity_score" not in issue:
                    issue["severity_score"] = SEVERITY_SCORE_MAP.get(issue.get("severity", "Medium"), 3)
                
                # Add effort estimate if not present
                if "effort_estimate" not in issue:
                    difficulty = "High" if issue.get("severity") in ["Critical", "High"] else "Medium"
                    issue["effort_estimate"] = EFFORT_TEMPLATES.get(difficulty, EFFORT_TEMPLATES["Medium"])
                
                # Add ROI estimate if not present
                if "roi_estimate" not in issue:
                    if issue.get("severity") == "Critical":
                        issue["roi_estimate"] = "15-25% potential increase in conversion rate"
                    elif issue.get("severity") == "High":
                        issue["roi_estimate"] = "10-15% potential increase in conversion rate"
                    else:
                        issue["roi_estimate"] = "5-10% potential increase in conversion rate"
            
            # Add priority weight if not present
            if "priority_weight" not in result:
                # Calculate based on severity scores
                severity_scores = [issue.get("severity_score", 3) for issue in result.get("issues", [])]
                if severity_scores:
                    avg_severity = sum(severity_scores) / len(severity_scores)
                    result["priority_weight"] = min(1.0, avg_severity / 5.0)
                else:
                    result["priority_weight"] = 0.5
            
            logger.info("Payment and checkout analysis completed")
            return result
            
        except Exception as e:
            logger.error(f"Error analyzing payment and checkout: {str(e)}")
            return self._fallback_payment_checkout_analysis(website_data, payment_methods)
    
    def _fallback_payment_checkout_analysis(self, website_data: WebsiteData, payment_methods: List[str]) -> Dict[str, Any]:
        """Fallback payment and checkout analysis"""
        return {
            "issues": [
                {
                    "description": "Limited payment options detected",
                    "severity": "Medium",
                    "severity_score": 3,
                    "impact": "Potential loss of customers who prefer other payment methods",
                    "recommendations": [
                        "Add more payment options (PayPal, Apple Pay, etc.)",
                        "Display payment method icons prominently"
                    ],
                    "effort_estimate": "5-10 developer hours ($500-$1,000)",
                    "roi_estimate": "5-10% increase in conversion rate"
                },
                {
                    "description": "Checkout process may have multiple steps",
                    "severity": "Medium",
                    "severity_score": 3,
                    "impact": "Higher abandonment rate due to friction",
                    "recommendations": [
                        "Implement one-page checkout",
                        "Add progress indicator for multi-step checkout"
                    ],
                    "effort_estimate": "20-40 developer hours ($2,000-$4,000)",
                    "roi_estimate": "15-25% reduction in cart abandonment"
                }
            ],
            "general_recommendations": [
                "Implement guest checkout option",
                "Add order summary that remains visible throughout checkout",
                "Include trust signals near payment information"
            ],
            "detected_payment_methods": payment_methods,
            "missing_recommended_payment_methods": ["PayPal", "Apple Pay", "Google Pay"],
            "estimated_conversion_impact": "10-15% potential increase",
            "priority_weight": 0.6
        }
    
    async def analyze_contact_communication(self, website_data: WebsiteData, trend_data: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze contact and communication methods"""
        logger.info(f"Analyzing contact and communication for {website_data.url}")
        
        # Extract relevant data
        contact_forms = [form for form in website_data.forms if form.get('is_contact', False)]
        contact_pages = website_data.contact_pages
        has_chat = website_data.has_chat
        
        # Get AI integration trend data
        ai_integration_data = trend_data.get("ai_integration_conversion_friction", {})
        contact_communication_trends = ai_integration_data.get("contact_communication_audit", {})
        
        # Use LLM to analyze contact and communication
        prompt = f"""
        Analyze the contact and communication methods for this website based on the following data:
        
        Website URL: {website_data.url}
        Number of contact forms detected: {len(contact_forms)}
        Number of contact pages detected: {len(contact_pages)}
        Chat functionality detected: {'Yes' if has_chat else 'No'}
        
        Trend data on contact/communication:
        {json.dumps(contact_communication_trends, indent=2) if contact_communication_trends else 'No trend data available'}
        
        Provide a detailed analysis of:
        1. Contact & communication issues
        2. Specific recommendations
        3. Severity of each issue (Critical/High/Medium/Low)
        4. Potential impact on conversion rate
        5. Effort estimate for each recommendation (in developer hours and cost)
        6. Expected ROI for each recommendation
        
        Return ONLY a JSON object with this exact format:
        {{
            "issues": [
                {{
                    "description": "Issue description",
                    "severity": "Critical/High/Medium/Low",
                    "severity_score": 1-5 (1=Low, 5=Critical),
                    "impact": "Description of impact on conversions",
                    "recommendations": ["Recommendation 1", "Recommendation 2"],
                    "effort_estimate": "X-Y developer hours ($A-$B)",
                    "roi_estimate": "Expected impact description"
                }},
                ...
            ],
            "general_recommendations": [
                "General recommendation 1",
                "General recommendation 2"
            ],
            "detected_contact_methods": ["Method 1", "Method 2"],
            "missing_recommended_contact_methods": ["Method 1", "Method 2"],
            "ai_chatbot_recommendation": {{
                "recommended": true,
                "type": "Type of chatbot",
                "expected_benefits": ["Benefit 1", "Benefit 2"],
                "effort_estimate": "X-Y developer hours ($A-$B)",
                "roi_estimate": "Expected impact description"
            }},
            "priority_weight": 0.XX (0.0-1.0 scale)
        }}
        """
        
        try:
            llm_response = await self.llm_client.ask(prompt)
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', llm_response, re.DOTALL)
            if json_match:
                llm_response = json_match.group(1)
            
            # Clean up any non-JSON text
            llm_response = re.sub(r'^[^{]*', '', llm_response)
            llm_response = re.sub(r'[^}]*$', '', llm_response)
            
            # Fix boolean values in JSON
            llm_response = llm_response.replace('true/false', 'true')
            
            result = json.loads(llm_response)
            
            # Add severity scores if not present
            for issue in result.get("issues", []):
                if "severity_score" not in issue:
                    issue["severity_score"] = SEVERITY_SCORE_MAP.get(issue.get("severity", "Medium"), 3)
                
                # Add effort estimate if not present
                if "effort_estimate" not in issue:
                    difficulty = "High" if issue.get("severity") in ["Critical", "High"] else "Medium"
                    issue["effort_estimate"] = EFFORT_TEMPLATES.get(difficulty, EFFORT_TEMPLATES["Medium"])
                
                # Add ROI estimate if not present
                if "roi_estimate" not in issue:
                    if issue.get("severity") == "Critical":
                        issue["roi_estimate"] = "15-25% potential increase in engagement"
                    elif issue.get("severity") == "High":
                        issue["roi_estimate"] = "10-15% potential increase in engagement"
                    else:
                        issue["roi_estimate"] = "5-10% potential increase in engagement"
            
            # Add effort and ROI estimates to chatbot recommendation if not present
            if "ai_chatbot_recommendation" in result:
                chatbot_rec = result["ai_chatbot_recommendation"]
                if "effort_estimate" not in chatbot_rec:
                    chatbot_rec["effort_estimate"] = "20-40 developer hours ($2,000-$4,000)"
                if "roi_estimate" not in chatbot_rec:
                    chatbot_rec["roi_estimate"] = "20-30% reduction in support tickets, 5-10% increase in conversion"
            
            # Add priority weight if not present
            if "priority_weight" not in result:
                # Calculate based on severity scores
                severity_scores = [issue.get("severity_score", 3) for issue in result.get("issues", [])]
                if severity_scores:
                    avg_severity = sum(severity_scores) / len(severity_scores)
                    result["priority_weight"] = min(1.0, avg_severity / 5.0)
                else:
                    result["priority_weight"] = 0.5
            
            logger.info("Contact and communication analysis completed")
            return result
            
        except Exception as e:
            logger.error(f"Error analyzing contact and communication: {str(e)}")
            return self._fallback_contact_communication_analysis(has_chat)
    
    def _fallback_contact_communication_analysis(self, has_chat: bool) -> Dict[str, Any]:
        """Fallback contact and communication analysis"""
        detected_methods = []
        if has_chat:
            detected_methods.append("Chat")
        
        return {
            "issues": [
                {
                    "description": f"{'Limited' if has_chat else 'No'} real-time communication options",
                    "severity": "High",
                    "severity_score": 4,
                    "impact": "Customers may abandon if they can't get immediate assistance",
                    "recommendations": [
                        f"{'Enhance' if has_chat else 'Implement'} AI chatbot for 24/7 support",
                        "Add prominent contact information on all pages"
                    ],
                    "effort_estimate": "20-40 developer hours ($2,000-$4,000)",
                    "roi_estimate": "15-25% increase in customer satisfaction, 5-10% increase in conversion"
                },
                {
                    "description": "Contact forms may be too complex or buried",
                    "severity": "Medium",
                    "severity_score": 3,
                    "impact": "Reduced engagement and inquiry submissions",
                    "recommendations": [
                        "Simplify contact forms to essential fields only",
                        "Add floating contact button for easy access"
                    ],
                    "effort_estimate": "5-15 developer hours ($500-$1,500)",
                    "roi_estimate": "10-20% increase in form submissions"
                }
            ],
            "general_recommendations": [
                "Ensure contact information is visible on all pages",
                "Implement multiple contact channels (email, phone, chat)",
                "Add estimated response time expectations"
            ],
            "detected_contact_methods": detected_methods,
            "missing_recommended_contact_methods": ["AI Chatbot", "Phone", "Email", "Social Media"],
            "ai_chatbot_recommendation": {
                "recommended": True,
                "type": "AI-powered customer support chatbot",
                "expected_benefits": [
                    "24/7 customer support",
                    "Immediate response to common questions",
                    "Reduced support ticket volume",
                    "Improved customer satisfaction",
                    "Higher conversion rates"
                ],
                "effort_estimate": "20-40 developer hours ($2,000-$4,000)",
                "roi_estimate": "20-30% reduction in support tickets, 5-10% increase in conversion"
            },
            "priority_weight": 0.7
        }
    
    async def analyze_conversion_friction(self, website_data: WebsiteData, trend_data: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze conversion friction points"""
        logger.info(f"Analyzing conversion friction for {website_data.url}")
        
        # Extract relevant data
        cta_elements = website_data.cta_elements
        forms = website_data.forms
        trust_signals = website_data.trust_signals
        page_load_times = website_data.page_load_times
        
        # Get AI integration trend data
        ai_integration_data = trend_data.get("ai_integration_conversion_friction", {})
        conversion_friction_trends = ai_integration_data.get("conversion_friction_audit", {})
        
        # Calculate average page load time safely
        avg_load_time = "Unknown"
        if page_load_times:
            try:
                avg_load_time = f"{sum(page_load_times.values()) / len(page_load_times):.2f}"
            except Exception:
                avg_load_time = "Error calculating"
        
        # Use LLM to analyze conversion friction
        prompt = f"""
        Analyze the conversion friction points for this website based on the following data:
        
        Website URL: {website_data.url}
        Number of CTA elements detected: {len(cta_elements)}
        Number of forms detected: {len(forms)}
        Trust signals detected: {', '.join([signal['name'] for signal in trust_signals]) if trust_signals else 'None detected'}
        Average page load time: {avg_load_time} seconds
        
        Trend data on conversion friction:
        {json.dumps(conversion_friction_trends, indent=2) if conversion_friction_trends else 'No trend data available'}
        
        Provide a detailed analysis of:
        1. Conversion friction points
        2. Specific recommendations
        3. Severity of each issue (Critical/High/Medium/Low)
        4. Potential impact on conversion rate
        5. Effort estimate for each recommendation (in developer hours and cost)
        6. Expected ROI for each recommendation
        
        Return ONLY a JSON object with this exact format:
        {{
            "issues": [
                {{
                    "description": "Issue description",
                    "severity": "Critical/High/Medium/Low",
                    "severity_score": 1-5 (1=Low, 5=Critical),
                    "impact": "Description of impact on conversions",
                    "recommendations": ["Recommendation 1", "Recommendation 2"],
                    "effort_estimate": "X-Y developer hours ($A-$B)",
                    "roi_estimate": "Expected impact description"
                }},
                ...
            ],
            "general_recommendations": [
                "General recommendation 1",
                "General recommendation 2"
            ],
            "cta_analysis": {{
                "clarity": "High/Medium/Low",
                "prominence": "High/Medium/Low",
                "recommendations": ["Recommendation 1", "Recommendation 2"],
                "effort_estimate": "X-Y developer hours ($A-$B)",
                "roi_estimate": "Expected impact description"
            }},
            "form_analysis": {{
                "complexity": "High/Medium/Low",
                "recommendations": ["Recommendation 1", "Recommendation 2"],
                "effort_estimate": "X-Y developer hours ($A-$B)",
                "roi_estimate": "Expected impact description"
            }},
            "trust_signals_analysis": {{
                "sufficiency": "High/Medium/Low",
                "recommendations": ["Recommendation 1", "Recommendation 2"],
                "effort_estimate": "X-Y developer hours ($A-$B)",
                "roi_estimate": "Expected impact description"
            }},
            "estimated_conversion_impact": "X% potential increase",
            "priority_weight": 0.XX (0.0-1.0 scale)
        }}
        """
        
        try:
            llm_response = await self.llm_client.ask(prompt)
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', llm_response, re.DOTALL)
            if json_match:
                llm_response = json_match.group(1)
            
            # Clean up any non-JSON text
            llm_response = re.sub(r'^[^{]*', '', llm_response)
            llm_response = re.sub(r'[^}]*$', '', llm_response)
            
            result = json.loads(llm_response)
            
            # Add severity scores if not present
            for issue in result.get("issues", []):
                if "severity_score" not in issue:
                    issue["severity_score"] = SEVERITY_SCORE_MAP.get(issue.get("severity", "Medium"), 3)
                
                # Add effort estimate if not present
                if "effort_estimate" not in issue:
                    difficulty = "High" if issue.get("severity") in ["Critical", "High"] else "Medium"
                    issue["effort_estimate"] = EFFORT_TEMPLATES.get(difficulty, EFFORT_TEMPLATES["Medium"])
                
                # Add ROI estimate if not present
                if "roi_estimate" not in issue:
                    if issue.get("severity") == "Critical":
                        issue["roi_estimate"] = "15-25% potential increase in conversion rate"
                    elif issue.get("severity") == "High":
                        issue["roi_estimate"] = "10-15% potential increase in conversion rate"
                    else:
                        issue["roi_estimate"] = "5-10% potential increase in conversion rate"
            
            # Add effort and ROI estimates to analyses if not present
            for analysis_key in ["cta_analysis", "form_analysis", "trust_signals_analysis"]:
                if analysis_key in result:
                    analysis = result[analysis_key]
                    if "effort_estimate" not in analysis:
                        analysis["effort_estimate"] = "10-20 developer hours ($1,000-$2,000)"
                    if "roi_estimate" not in analysis:
                        analysis["roi_estimate"] = "10-15% improvement in related metrics"
            
            # Add priority weight if not present
            if "priority_weight" not in result:
                # Calculate based on severity scores
                severity_scores = [issue.get("severity_score", 3) for issue in result.get("issues", [])]
                if severity_scores:
                    avg_severity = sum(severity_scores) / len(severity_scores)
                    result["priority_weight"] = min(1.0, avg_severity / 5.0)
                else:
                    result["priority_weight"] = 0.5
            
            logger.info("Conversion friction analysis completed")
            return result
            
        except Exception as e:
            logger.error(f"Error analyzing conversion friction: {str(e)}")
            return self._fallback_conversion_friction_analysis(len(cta_elements), len(forms), len(trust_signals))
    
    def _fallback_conversion_friction_analysis(self, num_ctas: int, num_forms: int, num_trust_signals: int) -> Dict[str, Any]:
        """Fallback conversion friction analysis"""
        return {
            "issues": [
                {
                    "description": f"{'Limited' if num_ctas > 0 else 'No'} clear call-to-action elements",
                    "severity": "High",
                    "severity_score": 4,
                    "impact": "Visitors may not know what actions to take",
                    "recommendations": [
                        "Implement clear, action-oriented CTA buttons",
                        "Use contrasting colors for CTAs",
                        "Place CTAs in prominent locations"
                    ],
                    "effort_estimate": "5-10 developer hours ($500-$1,000)",
                    "roi_estimate": "10-20% increase in click-through rates"
                },
                {
                    "description": f"{'Complex' if num_forms > 0 else 'Missing'} forms",
                    "severity": "Medium",
                    "severity_score": 3,
                    "impact": "Higher abandonment rate during form completion",
                    "recommendations": [
                        "Simplify forms to essential fields only",
                        "Add progress indicators for multi-step forms",
                        "Implement inline validation"
                    ],
                    "effort_estimate": "10-20 developer hours ($1,000-$2,000)",
                    "roi_estimate": "15-25% increase in form completion rates"
                },
                {
                    "description": f"{'Limited' if num_trust_signals > 0 else 'No'} trust signals",
                    "severity": "Medium",
                    "severity_score": 3,
                    "impact": "Reduced trust and credibility",
                    "recommendations": [
                        "Add security badges and certifications",
                        "Display customer testimonials",
                        "Show social proof (e.g., number of customers)"
                    ],
                    "effort_estimate": "5-15 developer hours ($500-$1,500)",
                    "roi_estimate": "5-15% increase in conversion rate"
                }
            ],
            "general_recommendations": [
                "Implement A/B testing for CTAs and forms",
                "Add urgency and scarcity elements where appropriate",
                "Ensure mobile-friendly experience"
            ],
            "cta_analysis": {
                "clarity": "Low",
                "prominence": "Low",
                "recommendations": [
                    "Use action verbs in CTA text (e.g., 'Get Started', 'Buy Now')",
                    "Ensure CTAs stand out visually",
                    "Place primary CTA above the fold"
                ],
                "effort_estimate": "5-10 developer hours ($500-$1,000)",
                "roi_estimate": "10-20% increase in click-through rates"
            },
            "form_analysis": {
                "complexity": "Medium",
                "recommendations": [
                    "Remove unnecessary form fields",
                    "Group related fields together",
                    "Use autofill where possible"
                ],
                "effort_estimate": "10-20 developer hours ($1,000-$2,000)",
                "roi_estimate": "15-25% increase in form completion rates"
            },
            "trust_signals_analysis": {
                "sufficiency": "Low",
                "recommendations": [
                    "Add security badges near checkout",
                    "Display customer reviews and testimonials",
                    "Show industry certifications"
                ],
                "effort_estimate": "5-15 developer hours ($500-$1,500)",
                "roi_estimate": "5-15% increase in conversion rate"
            },
            "estimated_conversion_impact": "15-25% potential increase",
            "priority_weight": 0.7
        }
    
    async def identify_ai_integration_opportunities(self, website_data: WebsiteData, industry_info: IndustryInfo, trend_data: Dict[str, Any]) -> List[AIIntegrationOpportunity]:
        """Identify AI integration opportunities"""
        logger.info(f"Identifying AI integration opportunities for {website_data.url}")
        
        # Get AI integration trend data
        ai_integration_data = trend_data.get("ai_integration_conversion_friction", {})
        ai_opportunities_trends = ai_integration_data.get("ai_integration_opportunities", [])
        
        # Use LLM to identify AI integration opportunities
        prompt = f"""
        Identify AI integration opportunities for this website based on the following data:
        
        Website URL: {website_data.url}
        Industry: {industry_info.industry}
        Sub-industry: {industry_info.sub_industry}
        Chat functionality detected: {'Yes' if website_data.has_chat else 'No'}
        
        Trend data on AI integration:
        {json.dumps(ai_opportunities_trends, indent=2) if ai_opportunities_trends else 'No trend data available'}
        
        Provide a detailed analysis of AI integration opportunities including:
        1. Type of AI integration (chatbot, email automation, personalization, etc.)
        2. Implementation difficulty (High/Medium/Low)
        3. Potential impact (High/Medium/Low)
        4. Estimated ROI
        5. Recommended tools
        6. Implementation steps
        7. Effort estimate (in developer hours and cost)
        8. ROI uplift (expected percentage improvement)
        9. Sustainability score (1-5 scale, with justification)
        10. Potential risks and mitigations
        
        Return ONLY a JSON array with this exact format:
        [
            {{
                "type": "Type of AI integration",
                "description": "Detailed description",
                "implementation_difficulty": "High/Medium/Low",
                "potential_impact": "High/Medium/Low",
                "estimated_roi": "Description of ROI",
                "recommended_tools": ["Tool 1", "Tool 2"],
                "implementation_steps": ["Step 1", "Step 2"],
                "example_prompt": "Example prompt for chatbot/email automation",
                "effort_estimate": "X-Y developer hours ($A-$B)",
                "roi_uplift": "X-Y% improvement in [metric]",
                "sustainability_score": 1-5,
                "sustainability_justification": "Explanation of sustainability score",
                "risks": [
                    {{
                        "risk": "Risk description",
                        "mitigation": "Mitigation strategy"
                    }}
                ]
            }},
            ...
        ]
        """
        
        try:
            llm_response = await self.llm_client.ask(prompt)
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', llm_response, re.DOTALL)
            if json_match:
                llm_response = json_match.group(1)
            
            # Clean up any non-JSON text
            llm_response = re.sub(r'^[^[]*', '', llm_response)
            llm_response = re.sub(r'[^\]]*$', '', llm_response)
            
            result = json.loads(llm_response)
            
            # Convert to AIIntegrationOpportunity objects and add missing fields
            opportunities = []
            for item in result:
                # Add effort estimate if not present
                if "effort_estimate" not in item:
                    difficulty = item.get("implementation_difficulty", "Medium")
                    if difficulty == "High":
                        item["effort_estimate"] = "40-80 developer hours ($4,000-$8,000)"
                    elif difficulty == "Medium":
                        item["effort_estimate"] = "20-40 developer hours ($2,000-$4,000)"
                    else:
                        item["effort_estimate"] = "10-20 developer hours ($1,000-$2,000)"
                
                # Add ROI uplift if not present
                if "roi_uplift" not in item:
                    impact = item.get("potential_impact", "Medium")
                    if impact == "High":
                        item["roi_uplift"] = "15-25% improvement in related metrics"
                    elif impact == "Medium":
                        item["roi_uplift"] = "10-15% improvement in related metrics"
                    else:
                        item["roi_uplift"] = "5-10% improvement in related metrics"
                
                # Add sustainability score if not present
                if "sustainability_score" not in item:
                    item["sustainability_score"] = 3
                
                # Add sustainability justification if not present
                if "sustainability_justification" not in item:
                    item["sustainability_justification"] = "Balances automation efficiency with ethical considerations"
                
                # Add risks if not present
                if "risks" not in item:
                    item["risks"] = [
                        {
                            "risk": "Implementation complexity may exceed estimates",
                            "mitigation": "Start with a pilot project to validate approach"
                        },
                        {
                            "risk": "User adoption may be lower than expected",
                            "mitigation": "Implement gradual rollout with user feedback loops"
                        }
                    ]
                
                opportunity = AIIntegrationOpportunity(
                    type=item.get("type", ""),
                    description=item.get("description", ""),
                    implementation_difficulty=item.get("implementation_difficulty", "Medium"),
                    potential_impact=item.get("potential_impact", "Medium"),
                    estimated_roi=item.get("estimated_roi", ""),
                    recommended_tools=item.get("recommended_tools", []),
                    implementation_steps=item.get("implementation_steps", []),
                    example_prompt=item.get("example_prompt", None),
                    effort_estimate=item.get("effort_estimate", ""),
                    roi_uplift=item.get("roi_uplift", ""),
                    sustainability_score=item.get("sustainability_score", 3),
                    sustainability_justification=item.get("sustainability_justification", ""),
                    risks=item.get("risks", [])
                )
                opportunities.append(opportunity)
            
            logger.info(f"Identified {len(opportunities)} AI integration opportunities")
            return opportunities
            
        except Exception as e:
            logger.error(f"Error identifying AI integration opportunities: {str(e)}")
            return self._fallback_ai_integration_opportunities(website_data.has_chat)
    
    def _fallback_ai_integration_opportunities(self, has_chat: bool) -> List[AIIntegrationOpportunity]:
        """Fallback AI integration opportunities"""
        opportunities = []
        
        # Chatbot opportunity
        chatbot = AIIntegrationOpportunity(
            type="chatbot",
            description=f"{'Enhance existing' if has_chat else 'Implement new'} AI-powered customer support chatbot",
            implementation_difficulty="Medium",
            potential_impact="High",
            estimated_roi="20-30% reduction in support costs, 10-15% increase in conversion rate",
            recommended_tools=["Intercom", "Drift", "Dialogflow", "ManyChat"],
            implementation_steps=[
                "Select chatbot platform",
                "Define conversation flows",
                "Create FAQ database",
                "Design chatbot personality",
                "Implement on website",
                "Test and optimize"
            ],
            example_prompt="Welcome to our store! 👋 I'm here to help you find what you're looking for. Would you like to:\n1. Browse our popular items\n2. Get personalized recommendations\n3. Check order status\n4. Speak with a human",
            effort_estimate="20-40 developer hours ($2,000-$4,000)",
            roi_uplift="15-25% reduction in support tickets, 5-10% increase in conversion",
            sustainability_score=4,
            sustainability_justification="Reduces need for paper documentation and physical customer service resources",
            risks=[
                {
                    "risk": "Chatbot may not handle complex queries effectively",
                    "mitigation": "Implement clear escalation path to human support"
                },
                {
                    "risk": "User frustration with automated responses",
                    "mitigation": "Ensure natural language processing quality and regular optimization"
                }
            ]
        )
        opportunities.append(chatbot)
        
        # Email automation opportunity
        email_automation = AIIntegrationOpportunity(
            type="email_automation",
            description="Implement AI-powered email automation for abandoned carts and personalized follow-ups",
            implementation_difficulty="Low",
            potential_impact="Medium",
            estimated_roi="15-25% recovery of abandoned carts",
            recommended_tools=["Klaviyo", "Mailchimp", "ActiveCampaign", "HubSpot"],
            implementation_steps=[
                "Select email automation platform",
                "Set up abandoned cart triggers",
                "Create email templates",
                "Implement personalization",
                "Set up A/B testing",
                "Monitor and optimize"
            ],
            example_prompt="Hi [Name], I noticed you left some items in your cart. Would you like to complete your purchase now? Here's a 10% discount code: [CODE]",
            effort_estimate="10-20 developer hours ($1,000-$2,000)",
            roi_uplift="15-25% recovery of abandoned carts",
            sustainability_score=3,
            sustainability_justification="Digital communication reduces paper waste but requires careful data management",
            risks=[
                {
                    "risk": "Email fatigue leading to unsubscribes",
                    "mitigation": "Implement frequency caps and preference management"
                },
                {
                    "risk": "Privacy concerns with tracking",
                    "mitigation": "Ensure clear opt-in processes and privacy policy"
                }
            ]
        )
        opportunities.append(email_automation)
        
        # Personalization opportunity
        personalization = AIIntegrationOpportunity(
            type="personalization",
            description="Implement AI-powered product recommendations and personalized user experiences",
            implementation_difficulty="High",
            potential_impact="High",
            estimated_roi="10-20% increase in average order value",
            recommended_tools=["Dynamic Yield", "Nosto", "Clerk.io", "Algolia"],
            implementation_steps=[
                "Select personalization platform",
                "Implement tracking",
                "Define personalization rules",
                "Create recommendation widgets",
                "Test and optimize"
            ],
            effort_estimate="40-80 developer hours ($4,000-$8,000)",
            roi_uplift="10-20% increase in average order value, 15-25% increase in conversion rate",
            sustainability_score=2,
            sustainability_justification="Higher computational resources required but can reduce marketing waste",
            risks=[
                {
                    "risk": "Data quality issues affecting recommendations",
                    "mitigation": "Implement data validation and regular quality checks"
                },
                {
                    "risk": "Perceived privacy intrusion",
                    "mitigation": "Transparent data usage and preference controls"
                }
            ]
        )
        opportunities.append(personalization)
        
        return opportunities
    
    async def extract_user_pain_points(self, website_data: WebsiteData, industry_info: IndustryInfo, trend_data: Dict[str, Any]) -> List[UserPainPoint]:
        """Extract user pain points from trend data and generate recommendations"""
        logger.info(f"Extracting user pain points for {website_data.url}")
        
        # Get relevant data from trend enrichment
        user_pain_points_data = trend_data.get("user_pain_points_summary", {})
        customer_journey_data = trend_data.get("customer_journey_mapping", {})
        friction_points = customer_journey_data.get("friction_points", [])
        
        # Use LLM to extract and analyze user pain points
        prompt = f"""
        Based on the following data, identify common user pain points and objections for this website:
        
        Website URL: {website_data.url}
        Industry: {industry_info.industry}
        Sub-industry: {industry_info.sub_industry}
        
        User pain points from trend data:
        {json.dumps(user_pain_points_data, indent=2) if user_pain_points_data else 'No user pain points data available'}
        
        Friction points from trend data:
        {json.dumps(friction_points, indent=2) if friction_points else 'No friction point data available'}
        
        Provide a detailed analysis of:
        1. Common user pain points and objections
        2. Frequency of each pain point (High/Medium/Low)
        3. Specific recommendations to address each pain point
        4. Severity score (1-5 scale)
        5. Effort estimate to address (in developer hours and cost)
        6. Expected ROI from addressing each pain point
        
        Return ONLY a JSON array with this exact format:
        [
            {{
                "description": "Pain point description",
                "source": "Source of insight (e.g., trend data, industry knowledge)",
                "frequency": "High/Medium/Low",
                "recommendations": ["Recommendation 1", "Recommendation 2"],
                "severity_score": 1-5 (1=Low, 5=Critical),
                "effort_estimate": "X-Y developer hours ($A-$B)",
                "roi_estimate": "Expected impact description"
            }},
            ...
        ]
        """
        
        try:
            llm_response = await self.llm_client.ask(prompt)
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', llm_response, re.DOTALL)
            if json_match:
                llm_response = json_match.group(1)
            
            # Clean up any non-JSON text
            llm_response = re.sub(r'^[^[]*', '', llm_response)
            llm_response = re.sub(r'[^\]]*$', '', llm_response)
            
            result = json.loads(llm_response)
            
            # Convert to UserPainPoint objects and add missing fields
            pain_points = []
            for item in result:
                # Add severity score if not present
                if "severity_score" not in item:
                    frequency = item.get("frequency", "Medium")
                    if frequency == "High":
                        item["severity_score"] = 4
                    elif frequency == "Medium":
                        item["severity_score"] = 3
                    else:
                        item["severity_score"] = 2
                
                # Add effort estimate if not present
                if "effort_estimate" not in item:
                    severity = item.get("severity_score", 3)
                    if severity >= 4:
                        item["effort_estimate"] = "20-40 developer hours ($2,000-$4,000)"
                    elif severity == 3:
                        item["effort_estimate"] = "10-20 developer hours ($1,000-$2,000)"
                    else:
                        item["effort_estimate"] = "5-10 developer hours ($500-$1,000)"
                
                # Add ROI estimate if not present
                if "roi_estimate" not in item:
                    frequency = item.get("frequency", "Medium")
                    if frequency == "High":
                        item["roi_estimate"] = "15-25% improvement in related metrics"
                    elif frequency == "Medium":
                        item["roi_estimate"] = "10-15% improvement in related metrics"
                    else:
                        item["roi_estimate"] = "5-10% improvement in related metrics"
                
                pain_point = UserPainPoint(
                    description=item.get("description", ""),
                    source=item.get("source", ""),
                    frequency=item.get("frequency", "Medium"),
                    recommendations=item.get("recommendations", []),
                    severity_score=item.get("severity_score", 3),
                                        effort_estimate=item.get("effort_estimate", ""),
                    roi_estimate=item.get("roi_estimate", "")
                )
                pain_points.append(pain_point)
            
            logger.info(f"Extracted {len(pain_points)} user pain points")
            return pain_points
            
        except Exception as e:
            logger.error(f"Error extracting user pain points: {str(e)}")
            return self._fallback_user_pain_points()
    
    def _fallback_user_pain_points(self) -> List[UserPainPoint]:
        """Fallback user pain points"""
        pain_points = []
        
        # Checkout friction pain point
        checkout_friction = UserPainPoint(
            description="Complicated checkout process",
            source="Industry research",
            frequency="High",
            recommendations=[
                "Simplify checkout to one page if possible",
                "Add guest checkout option",
                "Implement progress indicator",
                "Save cart information for returning users"
            ],
            severity_score=4,
            effort_estimate="20-40 developer hours ($2,000-$4,000)",
            roi_estimate="15-25% reduction in cart abandonment"
        )
        pain_points.append(checkout_friction)
        
        # Support access pain point
        support_access = UserPainPoint(
            description="Difficulty contacting support",
            source="Common e-commerce pain point",
            frequency="Medium",
            recommendations=[
                "Add AI chatbot for 24/7 support",
                "Make contact information visible on all pages",
                "Implement callback request option",
                "Create comprehensive FAQ section"
            ],
            severity_score=3,
            effort_estimate="15-30 developer hours ($1,500-$3,000)",
            roi_estimate="10-20% increase in customer satisfaction, 5-10% increase in conversion"
        )
        pain_points.append(support_access)
        
        # Trust concerns pain point
        trust_concerns = UserPainPoint(
            description="Concerns about security and trustworthiness",
            source="E-commerce consumer research",
            frequency="High",
            recommendations=[
                "Add security badges and certifications",
                "Display customer reviews and testimonials",
                "Clearly communicate privacy policy",
                "Offer money-back guarantee"
            ],
            severity_score=4,
            effort_estimate="10-20 developer hours ($1,000-$2,000)",
            roi_estimate="10-15% increase in conversion rate"
        )
        pain_points.append(trust_concerns)
        
        return pain_points
    
    async def analyze_competitor_checkout(self, industry_info: IndustryInfo, trend_data: Dict[str, Any]) -> List[CompetitorInsight]:
        """Analyze competitor checkout and payment features"""
        logger.info(f"Analyzing competitor checkout for {industry_info.industry}")
        
        # Get competitor data from trend enrichment
        competitor_data = trend_data.get("competitor_checkout_comparison", {})
        if not competitor_data:
            competitor_data = trend_data.get("competitor_analysis", {})
        competitors = competitor_data.get("competitors", [])
        
        # Use LLM to analyze competitor checkout features
        prompt = f"""
        Based on the following data, analyze competitor checkout and payment features for this industry:
        
        Industry: {industry_info.industry}
        Sub-industry: {industry_info.sub_industry}
        
        Competitor data:
        {json.dumps(competitors, indent=2) if competitors else 'No competitor data available'}
        
        Provide insights on:
        1. Common checkout features among competitors
        2. Payment methods offered by competitors
        3. Unique differentiators in competitor checkout processes
        4. Best practices in this industry
        
        Return ONLY a JSON array with this exact format:
        [
            {{
                "competitor_name": "Competitor name or 'Industry standard'",
                "feature": "Feature name",
                "description": "Feature description",
                "differentiator": true
            }},
            ...
        ]
        """
        
        try:
            llm_response = await self.llm_client.ask(prompt)
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', llm_response, re.DOTALL)
            if json_match:
                llm_response = json_match.group(1)
            
            # Clean up any non-JSON text
            llm_response = re.sub(r'^[^[]*', '', llm_response)
            llm_response = re.sub(r'[^\]]*$', '', llm_response)
            
            result = json.loads(llm_response)
            
            # Convert to CompetitorInsight objects
            insights = []
            for item in result:
                insight = CompetitorInsight(
                    competitor_name=item.get("competitor_name", ""),
                    feature=item.get("feature", ""),
                    description=item.get("description", ""),
                    differentiator=item.get("differentiator", False)
                )
                insights.append(insight)
            
            logger.info(f"Extracted {len(insights)} competitor insights")
            return insights
            
        except Exception as e:
            logger.error(f"Error analyzing competitor checkout: {str(e)}")
            return self._fallback_competitor_insights(industry_info.industry)
    
    def _fallback_competitor_insights(self, industry: str) -> List[CompetitorInsight]:
        """Fallback competitor insights"""
        insights = []
        
        # One-click checkout insight
        one_click = CompetitorInsight(
            competitor_name=f"Leading {industry} competitors",
            feature="One-click checkout",
            description="Allows returning customers to complete purchase with a single click using saved payment and shipping information",
            differentiator=True
        )
        insights.append(one_click)
        
        # Multiple payment methods insight
        payment_methods = CompetitorInsight(
            competitor_name="Industry standard",
            feature="Multiple payment methods",
            description="Offering credit/debit cards, PayPal, Apple Pay, Google Pay, and buy-now-pay-later options",
            differentiator=False
        )
        insights.append(payment_methods)
        
        # Guest checkout insight
        guest_checkout = CompetitorInsight(
            competitor_name="Industry standard",
            feature="Guest checkout option",
            description="Allowing customers to complete purchase without creating an account",
            differentiator=False
        )
        insights.append(guest_checkout)
        
        # Trust signals insight
        trust_signals = CompetitorInsight(
            competitor_name="Top performers",
            feature="Prominent trust signals",
            description="Security badges, money-back guarantees, and customer reviews displayed throughout checkout process",
            differentiator=True
        )
        insights.append(trust_signals)
        
        return insights
    
    async def create_priority_action_plan(self, website_data: WebsiteData, friction_points: List[FrictionPoint], ai_opportunities: List[AIIntegrationOpportunity], trend_data: Dict[str, Any]) -> List[PriorityAction]:
        """Create prioritized action plan"""
        logger.info(f"Creating priority action plan for {website_data.url}")
        
        # Get priority action plan from trend data if available
        priority_action_plan_data = trend_data.get("priority_action_plan", {})
        
        # Use LLM to create priority action plan
        prompt = f"""
        Create a prioritized action plan based on the following data:
        
        Website URL: {website_data.url}
        
        Friction points:
        {json.dumps([{
            "type": fp.type,
            "description": fp.description,
            "severity": fp.severity,
            "impact": fp.impact,
            "severity_score": fp.severity_score
        } for fp in friction_points], indent=2)}
        
        AI integration opportunities:
        {json.dumps([{
            "type": ai.type,
            "description": ai.description,
            "implementation_difficulty": ai.implementation_difficulty,
            "potential_impact": ai.potential_impact,
            "effort_estimate": ai.effort_estimate,
            "roi_uplift": ai.roi_uplift
        } for ai in ai_opportunities], indent=2)}
        
        Priority action plan from trend data:
        {json.dumps(priority_action_plan_data, indent=2) if priority_action_plan_data else 'No priority action plan data available'}
        
        Create a prioritized action plan with:
        1. Quick wins (low effort, high impact)
        2. Mid-term actions (medium effort/impact)
        3. Long-term initiatives (high effort, high impact)
        
        For each action, include:
        - Clear action description
        - Expected impact
        - Resources needed
        - Estimated effort
        - ROI estimate
        - Potential risks and mitigations
        
        Return ONLY a JSON array with this exact format:
        [
            {{
                "timeframe": "Quick Win/Mid-Term/Long-Term",
                "action": "Action description",
                "expected_impact": "Impact description",
                "resources_needed": "Resources description",
                "estimated_effort": "Low/Medium/High",
                "roi_estimate": "ROI description",
                "risks": [
                    {{
                        "risk": "Risk description",
                        "mitigation": "Mitigation strategy"
                    }}
                ]
            }},
            ...
        ]
        """
        
        try:
            llm_response = await self.llm_client.ask(prompt)
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', llm_response, re.DOTALL)
            if json_match:
                llm_response = json_match.group(1)
            
            # Clean up any non-JSON text
            llm_response = re.sub(r'^[^[]*', '', llm_response)
            llm_response = re.sub(r'[^\]]*$', '', llm_response)
            
            result = json.loads(llm_response)
            
            # Convert to PriorityAction objects and add missing fields
            actions = []
            for item in result:
                # Add ROI estimate if not present
                if "roi_estimate" not in item:
                    timeframe = item.get("timeframe", "")
                    if timeframe == "Quick Win":
                        item["roi_estimate"] = "5-15% improvement in related metrics within 1-2 months"
                    elif timeframe == "Mid-Term":
                        item["roi_estimate"] = "10-20% improvement in related metrics within 3-6 months"
                    else:
                        item["roi_estimate"] = "20-30% improvement in related metrics within 6-12 months"
                
                # Add risks if not present
                if "risks" not in item or not item["risks"]:
                    item["risks"] = [
                        {
                            "risk": "Implementation may take longer than expected",
                            "mitigation": "Break down into smaller tasks with clear milestones"
                        },
                        {
                            "risk": "User adoption challenges",
                            "mitigation": "Provide clear guidance and training materials"
                        }
                    ]
                
                action = PriorityAction(
                    timeframe=item.get("timeframe", ""),
                    action=item.get("action", ""),
                    expected_impact=item.get("expected_impact", ""),
                    resources_needed=item.get("resources_needed", ""),
                    estimated_effort=item.get("estimated_effort", ""),
                    roi_estimate=item.get("roi_estimate", ""),
                    risks=item.get("risks", [])
                )
                actions.append(action)
            
            logger.info(f"Created priority action plan with {len(actions)} actions")
            return actions
            
        except Exception as e:
            logger.error(f"Error creating priority action plan: {str(e)}")
            return self._fallback_priority_actions()
    
    def _fallback_priority_actions(self) -> List[PriorityAction]:
        """Fallback priority actions"""
        actions = []
        
        # Quick win actions
        actions.append(PriorityAction(
            timeframe="Quick Win",
            action="Add trust signals (security badges, guarantees) to checkout page",
            expected_impact="5-10% increase in checkout completion rate",
            resources_needed="Web developer (1-2 hours)",
            estimated_effort="Low",
            roi_estimate="5-10% increase in checkout completion within 1 month",
            risks=[
                {
                    "risk": "Trust signals may not align with brand aesthetics",
                    "mitigation": "Work with designer to ensure cohesive integration"
                }
            ]
        ))
        
        actions.append(PriorityAction(
            timeframe="Quick Win",
            action="Optimize CTA button text and colors for better clarity",
            expected_impact="3-7% increase in click-through rate",
            resources_needed="Web developer (2-3 hours), Designer (1 hour)",
            estimated_effort="Low",
            roi_estimate="3-7% increase in click-through rate within 2 weeks",
            risks=[
                {
                    "risk": "Changes may not be noticeable enough to impact behavior",
                    "mitigation": "Use A/B testing to validate effectiveness"
                }
            ]
        ))
        
        # Mid-term actions
        actions.append(PriorityAction(
            timeframe="Mid-Term",
            action="Implement basic AI chatbot for customer support",
            expected_impact="15-20% reduction in support tickets, 5-10% increase in conversion",
            resources_needed="Developer (1-2 days), Marketer (1 day for content)",
            estimated_effort="Medium",
            roi_estimate="15-20% reduction in support costs within 3 months",
            risks=[
                {
                    "risk": "Chatbot may not handle complex queries effectively",
                    "mitigation": "Implement clear escalation path to human support"
                },
                {
                    "risk": "User frustration with automated responses",
                    "mitigation": "Ensure natural language processing quality and regular optimization"
                }
            ]
        ))
        
        actions.append(PriorityAction(
            timeframe="Mid-Term",
            action="Simplify checkout process and add guest checkout option",
            expected_impact="10-15% reduction in cart abandonment",
            resources_needed="Web developer (2-3 days), UX designer (1 day)",
            estimated_effort="Medium",
            roi_estimate="10-15% reduction in cart abandonment within 2-3 months",
            risks=[
                {
                    "risk": "Integration issues with existing payment system",
                    "mitigation": "Thorough testing before deployment"
                },
                {
                    "risk": "Security concerns with simplified process",
                    "mitigation": "Implement robust security measures behind the scenes"
                }
            ]
        ))
        
        # Long-term actions
        actions.append(PriorityAction(
            timeframe="Long-Term",
            action="Implement AI-powered personalization engine",
            expected_impact="10-20% increase in average order value",
            resources_needed="Development team (1-2 weeks), Data analyst, Marketing team",
            estimated_effort="High",
            roi_estimate="10-20% increase in average order value within 6 months",
            risks=[
                {
                    "risk": "Data quality issues affecting recommendations",
                    "mitigation": "Implement data validation and regular quality checks"
                },
                {
                    "risk": "Privacy concerns from customers",
                    "mitigation": "Clear opt-in processes and transparent data usage policies"
                }
            ]
        ))
        
        actions.append(PriorityAction(
            timeframe="Long-Term",
            action="Develop comprehensive AI-driven customer journey optimization",
            expected_impact="15-25% overall conversion rate improvement",
            resources_needed="Cross-functional team (3-4 weeks), External consultants",
            estimated_effort="High",
            roi_estimate="15-25% overall conversion rate improvement within 6-12 months",
            risks=[
                {
                    "risk": "Complex implementation requiring significant resources",
                    "mitigation": "Phased approach with clear milestones and ROI validation"
                },
                {
                    "risk": "Integration challenges with existing systems",
                    "mitigation": "Comprehensive technical assessment before beginning"
                }
            ]
        ))
        
        return actions
    
    async def create_implementation_roadmap(self, website_data: WebsiteData, friction_points: List[FrictionPoint], 
                                           ai_opportunities: List[AIIntegrationOpportunity], 
                                           priority_actions: List[PriorityAction],
                                           trend_data: Dict[str, Any]) -> List[ImplementationPhase]:
        """Create implementation roadmap with phases and tasks"""
        logger.info(f"Creating implementation roadmap for {website_data.url}")
        
        # Get implementation roadmap from trend data if available
        implementation_roadmap_data = trend_data.get("implementation_roadmap", [])
        
        if implementation_roadmap_data:
            # Convert existing roadmap data to ImplementationPhase objects
            roadmap = []
            for phase_data in implementation_roadmap_data:
                phase = ImplementationPhase(
                    name=phase_data.get("name", ""),
                    timeline=phase_data.get("timeline", ""),
                    description=phase_data.get("description", ""),
                    tasks=phase_data.get("tasks", [])
                )
                roadmap.append(phase)
            
            logger.info(f"Using existing implementation roadmap with {len(roadmap)} phases")
            return roadmap
        
        # Create implementation roadmap from priority actions
        quick_wins = [action for action in priority_actions if action.timeframe == "Quick Win"]
        mid_term = [action for action in priority_actions if action.timeframe == "Mid-Term"]
        long_term = [action for action in priority_actions if action.timeframe == "Long-Term"]
        
        roadmap = []
        
        # Phase 1: Quick Wins
        if quick_wins:
            tasks = []
            for i, action in enumerate(quick_wins, 1):
                tasks.append({
                    "name": action.action,
                    "effort": action.estimated_effort,
                    "impact": "High",
                    "owner": "Developer/Designer",
                    "timeline": "Weeks 1-4",
                    "dependencies": []
                })
            
            roadmap.append(ImplementationPhase(
                name="Phase 1: Quick Wins",
                timeline="Weeks 1-4",
                description="Implement low-effort, high-impact changes",
                tasks=tasks
            ))
        
        # Phase 2: Mid-Term Actions
        if mid_term:
            tasks = []
            for i, action in enumerate(mid_term, 1):
                tasks.append({
                    "name": action.action,
                    "effort": action.estimated_effort,
                    "impact": "Medium-High",
                    "owner": "Developer/Marketer",
                    "timeline": "Weeks 5-12",
                    "dependencies": ["Phase 1 completion"]
                })
            
            roadmap.append(ImplementationPhase(
                name="Phase 2: Core Improvements",
                timeline="Weeks 5-12",
                description="Address major friction points",
                tasks=tasks
            ))
        
        # Phase 3: Long-Term Initiatives
        if long_term:
            tasks = []
            for i, action in enumerate(long_term, 1):
                tasks.append({
                    "name": action.action,
                    "effort": action.estimated_effort,
                    "impact": "High",
                    "owner": "Cross-functional team",
                    "timeline": "Months 4-6",
                    "dependencies": ["Phase 2 completion"]
                })
            
            roadmap.append(ImplementationPhase(
                name="Phase 3: Advanced AI Integration",
                timeline="Months 4-6",
                description="Implement sophisticated AI solutions",
                tasks=tasks
            ))
        
        # Add a monitoring and optimization phase
        roadmap.append(ImplementationPhase(
            name="Phase 4: Monitoring & Optimization",
            timeline="Ongoing",
            description="Continuous improvement based on data and feedback",
            tasks=[
                {
                    "name": "Set up analytics and tracking",
                    "effort": "Medium",
                    "impact": "High",
                    "owner": "Analyst/Marketer",
                    "timeline": "Throughout all phases",
                    "dependencies": []
                },
                {
                    "name": "Regular performance reviews",
                    "effort": "Low",
                    "impact": "High",
                    "owner": "Project Manager",
                    "timeline": "Bi-weekly",
                    "dependencies": []
                },
                {
                    "name": "Iterative improvements",
                    "effort": "Medium",
                    "impact": "High",
                    "owner": "Cross-functional team",
                    "timeline": "Ongoing",
                    "dependencies": []
                }
            ]
        ))
        
        logger.info(f"Created implementation roadmap with {len(roadmap)} phases")
        return roadmap
    
    async def create_kpi_measurement_plan(self, website_data: WebsiteData, friction_points: List[FrictionPoint], 
                                         ai_opportunities: List[AIIntegrationOpportunity],
                                         trend_data: Dict[str, Any]) -> List[KPIMeasurement]:
        """Create KPI measurement plan"""
        logger.info(f"Creating KPI measurement plan for {website_data.url}")
        
        # Get KPI measurements from trend data if available
        kpi_measurements_data = trend_data.get("kpi_measurements", [])
        
        if kpi_measurements_data:
            # Convert existing KPI data to KPIMeasurement objects
            kpis = []
            for kpi_data in kpi_measurements_data:
                kpi = KPIMeasurement(
                    metric=kpi_data.get("metric", ""),
                    target_value=kpi_data.get("target_value", ""),
                    measurement_tool=kpi_data.get("measurement_tool", ""),
                    reporting_frequency=kpi_data.get("reporting_frequency", ""),
                    baseline=kpi_data.get("baseline", "")
                )
                kpis.append(kpi)
            
            logger.info(f"Using existing KPI measurement plan with {len(kpis)} metrics")
            return kpis
        
        # Create KPI measurement plan based on friction points and AI opportunities
        kpis = []
        
        # Add conversion rate KPI
        kpis.append(KPIMeasurement(
            metric="Conversion Rate",
            target_value="Increase by 15-25%",
            measurement_tool="Google Analytics",
            reporting_frequency="Weekly",
            baseline="Current baseline to be established"
        ))
        
        # Add cart abandonment KPI if there are payment/checkout friction points
        if any(fp.type == "payment" for fp in friction_points):
            kpis.append(KPIMeasurement(
                metric="Cart Abandonment Rate",
                target_value="Decrease by 15-25%",
                measurement_tool="E-commerce Platform Analytics",
                reporting_frequency="Weekly",
                baseline="Current baseline to be established"
            ))
        
        # Add support ticket KPI if there are contact/communication friction points
        if any(fp.type == "contact" for fp in friction_points):
            kpis.append(KPIMeasurement(
                metric="Support Ticket Volume",
                target_value="Decrease by 20-30%",
                measurement_tool="Help Desk Software",
                reporting_frequency="Monthly",
                baseline="Current baseline to be established"
            ))
        
        # Add click-through rate KPI if there are conversion friction points
        if any(fp.type == "conversion" for fp in friction_points):
            kpis.append(KPIMeasurement(
                metric="CTA Click-Through Rate",
                target_value="Increase by 10-20%",
                measurement_tool="Google Analytics / Heatmap Tool",
                reporting_frequency="Weekly",
                baseline="Current baseline to be established"
            ))
        
        # Add AI-specific KPIs based on opportunities
        for ai in ai_opportunities:
            if ai.type == "chatbot":
                kpis.append(KPIMeasurement(
                    metric="Chatbot Resolution Rate",
                    target_value="70-80% of inquiries resolved without human intervention",
                    measurement_tool="Chatbot Analytics Platform",
                    reporting_frequency="Weekly",
                    baseline="N/A - New implementation"
                ))
            elif ai.type == "email_automation":
                kpis.append(KPIMeasurement(
                    metric="Abandoned Cart Recovery Rate",
                    target_value="15-25% of abandoned carts recovered",
                    measurement_tool="Email Marketing Platform",
                    reporting_frequency="Weekly",
                    baseline="N/A - New implementation"
                ))
            elif ai.type == "personalization":
                kpis.append(KPIMeasurement(
                    metric="Average Order Value",
                    target_value="Increase by 10-20%",
                    measurement_tool="E-commerce Platform Analytics",
                    reporting_frequency="Monthly",
                    baseline="Current baseline to be established"
                ))
        
        # Add general user experience KPIs
        kpis.append(KPIMeasurement(
            metric="Page Load Time",
            target_value="Under 2 seconds",
            measurement_tool="Google PageSpeed Insights / GTmetrix",
            reporting_frequency="Monthly",
            baseline="Current baseline to be established"
        ))
        
        kpis.append(KPIMeasurement(
            metric="Customer Satisfaction Score",
            target_value="8.5+ out of 10",
            measurement_tool="Post-purchase surveys",
            reporting_frequency="Monthly",
            baseline="Current baseline to be established"
        ))
        
        logger.info(f"Created KPI measurement plan with {len(kpis)} metrics")
        return kpis
    
    async def create_tech_stack_recommendations(self, website_data: WebsiteData, industry_info: IndustryInfo, 
                                              ai_opportunities: List[AIIntegrationOpportunity],
                                              trend_data: Dict[str, Any]) -> List[TechStackRecommendation]:
        """Create tech stack recommendations"""
        logger.info(f"Creating tech stack recommendations for {website_data.url}")
        
        # Get tech stack recommendations from trend data if available
        tech_stack_data = trend_data.get("tech_stack_recommendations", [])
        
        if tech_stack_data:
            # Convert existing tech stack data to TechStackRecommendation objects
            tech_stack = []
            for tech_data in tech_stack_data:
                tech = TechStackRecommendation(
                    name=tech_data.get("name", ""),
                    description=tech_data.get("description", ""),
                    cost_estimate=tech_data.get("cost_estimate", ""),
                    pros=tech_data.get("pros", []),
                    cons=tech_data.get("cons", []),
                    integration_ease=tech_data.get("integration_ease", "Medium"),
                    best_use_cases=tech_data.get("best_use_cases", [])
                )
                tech_stack.append(tech)
            
            logger.info(f"Using existing tech stack recommendations with {len(tech_stack)} tools")
            return tech_stack
        
        # Create tech stack recommendations based on AI opportunities and industry
        tech_stack = []
        
        # Add chatbot recommendations if relevant
        if any(ai.type == "chatbot" for ai in ai_opportunities):
            tech_stack.append(TechStackRecommendation(
                name="Intercom",
                description="Customer messaging platform with chatbot capabilities",
                cost_estimate="$49-$499/month depending on features",
                pros=["Easy to implement", "Powerful automation", "Good analytics", "Multi-channel support"],
                cons=["Can be expensive at scale", "Limited customization for complex scenarios"],
                integration_ease="Medium",
                best_use_cases=["Customer support automation", "Lead qualification", "FAQ handling"]
            ))
            
            tech_stack.append(TechStackRecommendation(
                name="Dialogflow",
                description="Google's conversational AI platform",
                cost_estimate="Free tier available, $0.002-$0.006 per request for advanced features",
                pros=["Powerful NLP capabilities", "Google integration", "Multi-language support", "Voice integration"],
                cons=["Technical implementation", "Complex for non-developers", "Requires ongoing training"],
                integration_ease="Low",
                best_use_cases=["Advanced chatbots", "Voice assistants", "Complex conversation flows"]
            ))
            
            tech_stack.append(TechStackRecommendation(
                name="Tidio",
                description="Simple chatbot platform with live chat",
                cost_estimate="Free plan available, $18-$39/month for premium features",
                pros=["Easy setup", "Affordable", "Good for small businesses", "Visual builder"],
                cons=["Limited advanced features", "Basic analytics", "Less powerful NLP"],
                integration_ease="High",
                best_use_cases=["Simple customer support", "Small business websites", "Basic lead qualification"]
            ))
        
        # Add email automation recommendations if relevant
        if any(ai.type == "email_automation" for ai in ai_opportunities):
            tech_stack.append(TechStackRecommendation(
                name="Klaviyo",
                description="Email marketing automation platform",
                cost_estimate="$20-$1,000+/month based on list size",
                pros=["Powerful segmentation", "E-commerce integrations", "Detailed analytics", "Pre-built flows"],
                cons=["Learning curve", "Cost increases with list size", "Complex for beginners"],
                integration_ease="Medium",
                best_use_cases=["Abandoned cart recovery", "Customer retention", "E-commerce email marketing"]
            ))
            
            tech_stack.append(TechStackRecommendation(
                name="Mailchimp",
                description="Email marketing platform with automation features",
                cost_estimate="Free plan available, $11-$299/month for premium features",
                pros=["User-friendly", "Wide integration options", "Good templates", "All-in-one marketing"],
                cons=["Limited advanced automation", "Can get expensive at scale", "Basic segmentation"],
                integration_ease="High",
                best_use_cases=["Small business email marketing", "Basic automation", "Newsletter campaigns"]
            ))
            
            tech_stack.append(TechStackRecommendation(
                name="ActiveCampaign",
                description="Advanced marketing automation platform",
                cost_estimate="$9-$229+/month based on contacts and features",
                pros=["Sophisticated automation", "CRM integration", "Machine learning features", "Multi-channel"],
                cons=["Steep learning curve", "Can be complex", "Higher cost for advanced features"],
                integration_ease="Medium",
                best_use_cases=["Complex customer journeys", "B2B marketing", "Sales and marketing alignment"]
            ))
        
        # Add personalization recommendations if relevant
        if any(ai.type == "personalization" for ai in ai_opportunities):
            tech_stack.append(TechStackRecommendation(
                name="Dynamic Yield",
                description="Advanced personalization platform",
                cost_estimate="Custom pricing, typically $2,000-$10,000+/month",
                pros=["Enterprise-grade", "A/B testing built-in", "Omnichannel capabilities", "Advanced algorithms"],
                cons=["Expensive", "Complex implementation", "Requires dedicated resources"],
                integration_ease="Low",
                best_use_cases=["Enterprise e-commerce", "Omnichannel personalization", "Advanced recommendation engines"]
            ))
            
            tech_stack.append(TechStackRecommendation(
                name="Nosto",
                description="E-commerce personalization platform",
                cost_estimate="$500-$2,000+/month based on traffic and features",
                                pros=["E-commerce focused", "Easy implementation", "Good UI/UX", "Pre-built templates"],
                cons=["Limited to e-commerce", "Less customization than enterprise solutions"],
                integration_ease="Medium",
                best_use_cases=["Product recommendations", "Personalized content", "E-commerce personalization"]
            ))
            
            tech_stack.append(TechStackRecommendation(
                name="Algolia",
                description="Search and discovery platform with personalization",
                cost_estimate="$29-$999+/month based on operations and features",
                pros=["Fast search capabilities", "Easy implementation", "Developer-friendly", "AI-powered relevance"],
                cons=["Primarily search-focused", "Can get expensive with high volume"],
                integration_ease="Medium",
                best_use_cases=["Site search enhancement", "Product discovery", "Content recommendation"]
            ))
        
        # Add industry-specific recommendations
        if industry_info.industry == "E-Commerce":
            tech_stack.append(TechStackRecommendation(
                name="Shopify Flow",
                description="Automation platform for Shopify stores",
                cost_estimate="Included with Shopify Plus ($2,000+/month)",
                pros=["Native Shopify integration", "No-code automation builder", "E-commerce specific"],
                cons=["Requires Shopify Plus", "Limited to Shopify ecosystem"],
                integration_ease="High",
                best_use_cases=["Order processing automation", "Customer segmentation", "Inventory management"]
            ))
        elif industry_info.industry == "Finance":
            tech_stack.append(TechStackRecommendation(
                name="Plaid",
                description="Financial data connection API",
                cost_estimate="Custom pricing, typically $500+/month",
                pros=["Secure financial connections", "Wide bank coverage", "Developer-friendly"],
                cons=["Complex compliance requirements", "Can be expensive"],
                integration_ease="Low",
                best_use_cases=["Account verification", "Financial data aggregation", "Payment processing"]
            ))
        elif industry_info.industry == "Healthcare":
            tech_stack.append(TechStackRecommendation(
                name="Calendly",
                description="Appointment scheduling software",
                cost_estimate="$8-$16/user/month",
                pros=["Easy to use", "HIPAA compliance available", "Many integrations"],
                cons=["Limited customization on lower tiers", "Basic analytics"],
                integration_ease="High",
                best_use_cases=["Patient appointment booking", "Consultation scheduling", "Team availability management"]
            ))
        
        # Add general automation platform
        tech_stack.append(TechStackRecommendation(
            name="Zapier",
            description="No-code automation platform connecting 3000+ apps",
            cost_estimate="Free plan available, $19.99-$599+/month for premium features",
            pros=["Huge app ecosystem", "No coding required", "Quick implementation", "Reliable"],
            cons=["Limited complex logic", "Can get expensive with high task volume", "Some latency in triggers"],
            integration_ease="High",
            best_use_cases=["Cross-platform automation", "Data synchronization", "Notification workflows"]
        ))
        
        tech_stack.append(TechStackRecommendation(
            name="Make (formerly Integromat)",
            description="Advanced visual automation platform",
            cost_estimate="Free plan available, $9-$299+/month for premium features",
            pros=["Powerful visual builder", "More flexibility than Zapier", "Data transformation", "Error handling"],
            cons=["Steeper learning curve", "More complex setup", "Fewer native integrations than Zapier"],
            integration_ease="Medium",
            best_use_cases=["Complex workflow automation", "Data processing", "Multi-step business processes"]
        ))
        
        logger.info(f"Created tech stack recommendations with {len(tech_stack)} tools")
        return tech_stack
    
    async def create_risk_analysis(self, website_data: WebsiteData, friction_points: List[FrictionPoint], 
                                  ai_opportunities: List[AIIntegrationOpportunity],
                                  trend_data: Dict[str, Any]) -> List[RiskAnalysis]:
        """Create risk analysis"""
        logger.info(f"Creating risk analysis for {website_data.url}")
        
        # Get risk analysis from trend data if available
        risk_analysis_data = trend_data.get("risk_analysis", [])
        
        if risk_analysis_data:
            # Convert existing risk analysis data to RiskAnalysis objects
            risks = []
            for risk_data in risk_analysis_data:
                risk = RiskAnalysis(
                    risk=risk_data.get("risk", ""),
                    likelihood=risk_data.get("likelihood", "Medium"),
                    impact=risk_data.get("impact", "Medium"),
                    mitigation=risk_data.get("mitigation", "")
                )
                risks.append(risk)
            
            logger.info(f"Using existing risk analysis with {len(risks)} risks")
            return risks
        
        # Create risk analysis based on friction points and AI opportunities
        risks = []
        
        # Add implementation risks
        risks.append(RiskAnalysis(
            risk="Implementation delays due to technical complexity",
            likelihood="Medium",
            impact="High",
            mitigation="Use phased approach with clear milestones; start with simpler integrations first"
        ))
        
        risks.append(RiskAnalysis(
            risk="Budget overruns due to unforeseen technical challenges",
            likelihood="Medium",
            impact="High",
            mitigation="Include contingency in budget; prioritize work based on ROI; use agile methodology"
        ))
        
        # Add AI-specific risks
        if any(ai.type == "chatbot" for ai in ai_opportunities):
            risks.append(RiskAnalysis(
                risk="Chatbot unable to handle complex customer queries",
                likelihood="High",
                impact="Medium",
                mitigation="Implement clear escalation path to human support; continuously train AI with real conversations"
            ))
        
        if any(ai.type == "personalization" for ai in ai_opportunities):
            risks.append(RiskAnalysis(
                risk="Privacy concerns from customers regarding data collection",
                likelihood="Medium",
                impact="High",
                mitigation="Implement transparent data policies; provide clear opt-in/opt-out options; ensure GDPR/CCPA compliance"
            ))
        
        # Add friction point-specific risks
        if any(fp.type == "payment" for fp in friction_points):
            risks.append(RiskAnalysis(
                risk="Payment integration security vulnerabilities",
                likelihood="Low",
                impact="Critical",
                mitigation="Use established payment providers; implement regular security audits; maintain PCI DSS compliance"
            ))
        
        if any(fp.type == "conversion" for fp in friction_points):
            risks.append(RiskAnalysis(
                risk="Changes to UI/UX may initially decrease conversion rates",
                likelihood="Medium",
                impact="Medium",
                mitigation="Use A/B testing before full deployment; implement changes gradually; monitor metrics closely"
            ))
        
        # Add general project risks
        risks.append(RiskAnalysis(
            risk="User adoption resistance to new features",
            likelihood="Medium",
            impact="High",
            mitigation="Provide clear user guidance; collect feedback early; implement gradual rollout with option to use old version"
        ))
        
        risks.append(RiskAnalysis(
            risk="Integration issues with existing systems",
            likelihood="High",
            impact="Medium",
            mitigation="Conduct thorough compatibility testing; create fallback options; maintain documentation of all integrations"
        ))
        
        risks.append(RiskAnalysis(
            risk="Vendor reliability or continuity issues",
            likelihood="Low",
            impact="High",
            mitigation="Select established vendors; have contingency plans; ensure data portability"
        ))
        
        logger.info(f"Created risk analysis with {len(risks)} risks")
        return risks
    
    async def calculate_sustainability_ethics_score(self, website_data: WebsiteData, industry_info: IndustryInfo, 
                                                  ai_opportunities: List[AIIntegrationOpportunity],
                                                  trend_data: Dict[str, Any]) -> Tuple[int, str]:
        """Calculate sustainability and ethics score"""
        logger.info(f"Calculating sustainability and ethics score for {website_data.url}")
        
        # Get sustainability ethics data from trend data if available
        sustainability_ethics_data = trend_data.get("sustainability_ethics", {})
        
        if sustainability_ethics_data:
            score = sustainability_ethics_data.get("overall_score", 3)
            justification = sustainability_ethics_data.get("justification", "")
            
            logger.info(f"Using existing sustainability and ethics score: {score}")
            return score, justification
        
        # Calculate score based on AI opportunities
        scores = []
        justifications = []
        
        # Base score starts at 3 (neutral)
        base_score = 3
        
        # Adjust score based on AI opportunity types
        for ai in ai_opportunities:
            if ai.type == "chatbot":
                # Chatbots generally reduce paper waste and physical resources
                scores.append(4)
                justifications.append("Chatbots reduce paper documentation and physical customer service resources")
            elif ai.type == "email_automation":
                # Email automation is digital but requires careful data management
                scores.append(3)
                justifications.append("Digital communication reduces paper waste but requires careful data management")
            elif ai.type == "personalization":
                # Personalization requires more computational resources but can reduce marketing waste
                scores.append(2)
                justifications.append("Higher computational resources required but can reduce marketing waste")
        
        # Calculate final score
        if scores:
            final_score = round(sum(scores) / len(scores))
        else:
            final_score = base_score
        
        # Create justification
        if justifications:
            final_justification = "The recommended AI implementations " + \
                                 ("have positive sustainability impact" if final_score > 3 else 
                                  "have mixed sustainability impact" if final_score == 3 else 
                                  "have sustainability challenges that should be addressed") + \
                                 ". " + " ".join(justifications)
        else:
            final_justification = "The sustainability and ethics score is based on industry averages for similar implementations."
        
        # Add ethical considerations
        final_justification += " Ethical considerations include data privacy, transparency in AI usage, and maintaining human oversight for critical decisions."
        
        logger.info(f"Calculated sustainability and ethics score: {final_score}")
        return final_score, final_justification
    
    def generate_integration_suggestion_engine(self, website_data: WebsiteData, industry_info: IndustryInfo, 
                                              friction_points: List[FrictionPoint], 
                                              ai_opportunities: List[AIIntegrationOpportunity]) -> str:
        """Generate the Integration Suggestion Engine section"""
        logger.info(f"Generating Integration Suggestion Engine for {website_data.url}")
        
        # Determine industry-specific recommendations
        industry = industry_info.industry
        sub_industry = industry_info.sub_industry
        
        # Determine chatbot recommendation based on industry and detected chat
        if website_data.has_chat:
            chatbot_rec = "Enhance existing chat with AI capabilities"
            chatbot_tool = "Intercom or Tidio"
        else:
            chatbot_rec = "Implement new AI chatbot"
            chatbot_tool = "Tidio or ManyChat"
        
        # Determine email automation recommendation
        if "E-Commerce" in industry:
            email_rec = "Klaviyo"
        elif "B2B" in industry or "Professional Services" in sub_industry:
            email_rec = "ActiveCampaign"
        else:
            email_rec = "Mailchimp"
        
        # Determine payment recommendation
        payment_rec = "Stripe + Shopify Flow" if "E-Commerce" in industry else "Stripe Checkout"
        
        # Determine automation platform recommendation
        if any(fp.severity == "High" for fp in friction_points):
            automation_rec = "Agentive + Make"
        else:
            automation_rec = "Zapier"
        
        # Determine voice recommendation
        voice_rec = "ElevenLabs" if "Customer Service" in sub_industry or "Retail" in sub_industry else "Optional"
        
        # Build the output
        output = []
        output.append("===============================")
        output.append("INTEGRATION SUGGESTION ENGINE")
        output.append("===============================")
        output.append("")
        output.append(f"Based on the detected conversion friction and AI integration opportunities for {website_data.url}, here are detailed recommendations with categorized options, pros/cons, and suggested fits.")
        output.append("")
        output.append("---")
        output.append("")
        output.append("✅ **1. Chatbot & Conversational UI Tools**")
        output.append("")
        output.append("Recommended for: Reducing contact form friction, abandoned cart recovery, FAQ automation, onboarding.")
        output.append("")
        output.append("- **Dialogflow (Google)** – Pros: Natural language understanding, multi-language. Cons: Complex for small teams.")
        output.append("- **Intercom** – Pros: Sales/marketing automations. Cons: Costly.")
        output.append("- **Landbot** – Pros: No-code. Cons: Simpler logic.")
        output.append("- **Botpress** – Pros: Open-source. Cons: Developer needed.")
        output.append("- **ManyChat** – Pros: Facebook/Instagram/SMS. Cons: Channel-limited.")
        output.append("- **Tidio** – Pros: Affordable, ecommerce. Cons: Simpler.")
        output.append("- **ElevenLabs** – Pros: Voice interaction. Cons: Needs TTS integration.")
        output.append("")
        output.append(f"Recommended Combo: {chatbot_tool} + ElevenLabs for voice.")
        output.append("")
        output.append("---")
        output.append("")
        output.append("✅ **2. Email & Marketing Automation**")
        output.append("")
        output.append("- **Mailchimp** – Simple, easy start.")
        output.append("- **ActiveCampaign** – Advanced flows.")
        output.append("- **Klaviyo** – Best for Shopify.")
        output.append("- **ConvertKit** – Best for creators.")
        output.append("")
        output.append(f"Recommended Combo: {email_rec}")
        output.append("")
        output.append("---")
        output.append("")
        output.append("✅ **3. Ecommerce Platform Integrations**")
        output.append("")
        output.append("- **Shopify Flow** – Built-in automation.")
        output.append("- **WooCommerce AutomateWoo** – WordPress plugin.")
        output.append("- **Stripe Checkout + Webhooks** – Custom payments.")
        output.append("- **Checkout.com** – Enterprise payments.")
        output.append("")
        output.append(f"Recommended Combo: {payment_rec}")
        output.append("")
        output.append("---")
        output.append("")
        output.append("✅ **4. Customer Support AI & FAQs**")
        output.append("")
        output.append("- **Zendesk Answer Bot**")
        output.append("- **Freshdesk Freddy AI**")
        output.append("- **HelpScout Docs + Beacon**")
        output.append("- **Crisp Chatbot**")
        output.append("")
        output.append("Recommended Combo: Crisp or Zendesk.")
        output.append("")
        output.append("---")
        output.append("")
        output.append("✅ **5. Automation & Integration Platforms**")
        output.append("")
        output.append("- **Zapier** – Fast MVP.")
        output.append("- **Make (Integromat)** – Advanced visual scenarios.")
        output.append("- **n8n** – Self-hosted.")
        output.append("- **Agentive API** – Complex orchestrations.")
        output.append("")
        output.append(f"Recommended Combo: {automation_rec}")
        output.append("")
        output.append("---")
        output.append("")
        output.append("✅ **6. Voice & AI Content Generation**")
        output.append("")
        output.append("- **ElevenLabs** – Best voice AI.")
        output.append("- **Play.ht** – Large library.")
        output.append("- **OpenAI Whisper** – Transcription.")
        output.append("")
        output.append("---")
        output.append("")
        output.append("✅ **Recommended Stack for this Site**")
        output.append("")
        output.append(f"- Chatbot: {chatbot_tool}")
        output.append(f"- Email: {email_rec}")
        output.append(f"- Checkout: {payment_rec}")
        output.append(f"- Automation: {automation_rec}")
        output.append(f"- AI Voice: {voice_rec}")
        output.append("")
        output.append("---")
        output.append("")
        output.append("✅ **Integration Strategy**")
        output.append("")
        
        # Create integration strategy based on friction points
        strategy_steps = []
        payment_friction = any(fp.type == "payment" for fp in friction_points)
        contact_friction = any(fp.type == "contact" for fp in friction_points)
        conversion_friction = any(fp.type == "conversion" for fp in friction_points)
        
        if payment_friction:
            strategy_steps.append("1. Set up Stripe Checkout (High ROI)")
            strategy_steps.append("2. Deploy Intercom chatbot (Medium ROI)")
        elif contact_friction:
            strategy_steps.append("1. Deploy Intercom chatbot (High ROI)")
            strategy_steps.append("2. Set up Stripe Checkout (Medium ROI)")
        else:
            strategy_steps.append("1. Optimize CTAs and conversion paths (High ROI)")
            strategy_steps.append("2. Deploy chatbot for support (Medium ROI)")
        
        strategy_steps.append("3. Automate abandoned cart emails (High ROI)")
        strategy_steps.append("4. Connect Zapier/Make (Medium ROI)")
        strategy_steps.append("5. Use ElevenLabs for voice onboarding (Optional)")
        
        for step in strategy_steps:
            output.append(step)
        
        output.append("")
        output.append("---")
        output.append("")
        output.append("✅ **Developer/Marketer Task Breakdown**")
        output.append("")
        output.append("- Stripe customization")
        output.append("- Chatbot dialog design")
        output.append("- FAQ database creation")
        output.append("- Email sequence mapping")
        output.append("- Zapier/Make scenario building")
        output.append("- Voice asset recording")
        output.append("")
        output.append("---")
        output.append("")
        output.append("✅ **Severity Scoring**")
        output.append("")
        
        # Count severity levels
        payment_severity = "High" if payment_friction else "Medium"
        contact_severity = "High" if contact_friction else "Medium"
        conversion_severity = "High" if conversion_friction else "Medium"
        
        output.append(f"- Payment Friction: {payment_severity}")
        output.append(f"- Contact Friction: {contact_severity}")
        output.append(f"- CTA Weakness: {conversion_severity}")
        output.append("")
        output.append("✅ **ROI Estimate**")
        output.append("")
        output.append("- Payment Automation: 10-25% uplift")
        output.append("- Abandoned Cart Recovery: 5-15%")
        output.append("- Chatbot Conversion Assist: 10-20%")
        output.append("")
        output.append("---")
        output.append("")
        output.append("✅ **Recommended Action Plan**")
        output.append("")
        output.append("1. Simplify checkout")
        output.append("2. Deploy chatbot")
        output.append("3. Set up cart recovery")
        output.append("4. Automate flows")
        output.append("5. Monitor KPIs")
        output.append("")
        output.append("---")
        output.append("")
        output.append("✅ **Pros & Cons Summary**")
        output.append("")
        output.append("- Stripe: Trusted, reliable")
        output.append("- Intercom: Best UX, higher cost")
        output.append("- Klaviyo: Shopify-native, strong ROI")
        output.append("- Zapier: Easy, but pay per task")
        output.append("- ElevenLabs: Voice wow-factor")
        output.append("")
        output.append("---")
        output.append("")
        output.append("**End of Integration Suggestion Engine**")
        
        return "\n".join(output)


class AIIntegrationBot:
    def __init__(self):
        self.config = ConfigManager()
        self.llm_client = LLMClient(self.config)
        self.website_crawler = WebsiteCrawler(self.config)
        self.trend_enrichment_client = TrendEnrichmentClient(self.config)
        self.industry_detector = IndustryDetector(self.config, self.llm_client)
        self.ai_integration_analyzer = AIIntegrationAnalyzer(self.config, self.llm_client)
        self.agentive_api_client = AgentiveAPIClient(self.config)
    
    async def initialize(self):
        """Initialize all clients"""
        await self.llm_client.initialize()
        await self.website_crawler.initialize()
        await self.agentive_api_client.initialize()
    
    async def close(self):
        """Close all clients"""
        try:
            await self.llm_client.close()
            await self.website_crawler.close()
            await self.agentive_api_client.close()
        except Exception as e:
            logger.error(f"Error closing clients: {str(e)}")
    
    async def scan(self, url: str) -> AuditResult:
        """Scan a website and generate AI integration and conversion audit"""
        start_time = time.time()
        logger.info(f"Starting scan for {url}")
        
        # Initialize clients
        await self.initialize()
        
        try:
            # Step 1: Crawl website
            website_data = await self.website_crawler.crawl(url)
            if website_data.error:
                logger.error(f"Error crawling website: {website_data.error}")
            
            # Step 2: Detect industry
            industry_info = await self.industry_detector.detect_industry(website_data)
            
            # Step 3: Get trend data from existing JSON file
            trend_data = await self.trend_enrichment_client.get_trend_data(url, industry_info)
            
            # Step 4: Update industry info if available in trend data
            if "industry_detection" in trend_data:
                industry_detection = trend_data["industry_detection"]
                if industry_detection:
                    industry_info.industry = industry_detection.get("industry", industry_info.industry)
                    industry_info.sub_industry = industry_detection.get("sub_industry", industry_info.sub_industry)
                    industry_info.confidence = industry_detection.get("confidence", industry_info.confidence)
                    industry_info.related_industries = industry_detection.get("related_industries", industry_info.related_industries)
            
            # Step 5: Analyze payment and checkout
            payment_checkout_audit = await self.ai_integration_analyzer.analyze_payment_checkout(website_data, trend_data)
            
            # Step 6: Analyze contact and communication
            contact_communication_audit = await self.ai_integration_analyzer.analyze_contact_communication(website_data, trend_data)
            
            # Step 7: Analyze conversion friction
            conversion_friction_audit = await self.ai_integration_analyzer.analyze_conversion_friction(website_data, trend_data)
            
            # Step 8: Extract friction points
            friction_points = []
            
            # Add payment/checkout friction points
            for issue in payment_checkout_audit.get("issues", []):
                friction_points.append(FrictionPoint(
                    type="payment",
                    description=issue.get("description", ""),
                    severity=issue.get("severity", "Medium"),
                    impact=issue.get("impact", ""),
                    recommendations=issue.get("recommendations", []),
                    severity_score=issue.get("severity_score", SEVERITY_SCORE_MAP.get(issue.get("severity", "Medium"), 3)),
                    priority_weight=payment_checkout_audit.get("priority_weight", 0.5),
                    effort_estimate=issue.get("effort_estimate", ""),
                    roi_estimate=issue.get("roi_estimate", "")
                ))
            
            # Add contact/communication friction points
            for issue in contact_communication_audit.get("issues", []):
                friction_points.append(FrictionPoint(
                    type="contact",
                    description=issue.get("description", ""),
                    severity=issue.get("severity", "Medium"),
                    impact=issue.get("impact", ""),
                    recommendations=issue.get("recommendations", []),
                    severity_score=issue.get("severity_score", SEVERITY_SCORE_MAP.get(issue.get("severity", "Medium"), 3)),
                    priority_weight=contact_communication_audit.get("priority_weight", 0.5),
                    effort_estimate=issue.get("effort_estimate", ""),
                    roi_estimate=issue.get("roi_estimate", "")
                ))
            
            # Add conversion friction points
            for issue in conversion_friction_audit.get("issues", []):
                friction_points.append(FrictionPoint(
                    type="conversion",
                    description=issue.get("description", ""),
                    severity=issue.get("severity", "Medium"),
                    impact=issue.get("impact", ""),
                    recommendations=issue.get("recommendations", []),
                    severity_score=issue.get("severity_score", SEVERITY_SCORE_MAP.get(issue.get("severity", "Medium"), 3)),
                    priority_weight=conversion_friction_audit.get("priority_weight", 0.5),
                    effort_estimate=issue.get("effort_estimate", ""),
                    roi_estimate=issue.get("roi_estimate", "")
                ))
            
            # Step 9: Identify AI integration opportunities
            ai_integration_opportunities = await self.ai_integration_analyzer.identify_ai_integration_opportunities(
                website_data, industry_info, trend_data
            )
            
            # Step 10: Extract trend insights
            trend_insights = []
            
            # Extract trend insights from trend_insights section if available
            trend_insights_data = trend_data.get("trend_insights", [])
            if trend_insights_data:
                for insight in trend_insights_data:
                    if isinstance(insight, dict):
                        trend_insights.append(TrendInsight(
                            category=insight.get("category", "Industry Trend"),
                            insight=insight.get("insight", ""),
                            source=insight.get("source", "Trend Enrichment"),
                            relevance=insight.get("relevance", "Medium")
                        ))
            else:
                # Extract AI integration trends
                ai_integration_data = trend_data.get("ai_integration_conversion_friction", {})
                for key, value in ai_integration_data.items():
                    if isinstance(value, list):
                        for item in value:
                            if isinstance(item, dict) and "opportunity" in item:
                                trend_insights.append(TrendInsight(
                                    category="AI Integration",
                                    insight=item.get("opportunity", ""),
                                    source="Trend Enrichment",
                                    relevance="High"
                                ))
                    elif isinstance(value, dict) and "issues" in value:
                        for issue in value.get("issues", []):
                            trend_insights.append(TrendInsight(
                                category=key.replace("_", " ").title(),
                                insight=issue,
                                source="Trend Enrichment",
                                relevance="High"
                            ))
                
                # Extract industry trends
                industry_trends = trend_data.get("industry_trends", {})
                for shift_type, shifts in industry_trends.items():
                    if isinstance(shifts, list):
                        for shift in shifts:
                            if isinstance(shift, dict) and "trend" in shift:
                                trend_insights.append(TrendInsight(
                                    category="Industry Trend",
                                    insight=shift.get("trend", ""),
                                    source="Trend Enrichment",
                                    relevance="Medium"
                                ))
            
            # Step 11: Extract user pain points
            user_pain_points = await self.ai_integration_analyzer.extract_user_pain_points(
                website_data, industry_info, trend_data
            )
            
            # Step 12: Analyze competitor checkout
            competitor_insights = await self.ai_integration_analyzer.analyze_competitor_checkout(
                industry_info, trend_data
            )
            
            # Step 13: Get implementation plan from Agentive API
            agentive_api_result = await self.agentive_api_client.get_implementation_plan(
                website_data, industry_info, friction_points, ai_integration_opportunities
            )
            
            # Step 14: Create priority action plan
            priority_actions = await self.ai_integration_analyzer.create_priority_action_plan(
                website_data, friction_points, ai_integration_opportunities, trend_data
            )
            
            # Step 15: Create implementation roadmap
            implementation_roadmap = await self.ai_integration_analyzer.create_implementation_roadmap(
                website_data, friction_points, ai_integration_opportunities, priority_actions, trend_data
            )
            
            # Step 16: Create KPI measurement plan
            kpi_measurements = await self.ai_integration_analyzer.create_kpi_measurement_plan(
                website_data, friction_points, ai_integration_opportunities, trend_data
            )
            
            # Step 17: Create tech stack recommendations
            tech_stack_recommendations = await self.ai_integration_analyzer.create_tech_stack_recommendations(
                website_data, industry_info, ai_integration_opportunities, trend_data
            )
            
            # Step 18: Create risk analysis
            risk_analysis = await self.ai_integration_analyzer.create_risk_analysis(
                website_data, friction_points, ai_integration_opportunities, trend_data
            )
            
            # Step 19: Calculate sustainability and ethics score
            sustainability_ethics_score, sustainability_ethics_justification = await self.ai_integration_analyzer.calculate_sustainability_ethics_score(
                website_data, industry_info, ai_integration_opportunities, trend_data
            )
            
            # Calculate scan duration
            scan_duration_ms = int((time.time() - start_time) * 1000)
            
            # Create audit result
            audit_result = AuditResult(
                website_data=website_data,
                industry_info=industry_info,
                trend_insights=trend_insights,
                payment_checkout_audit=payment_checkout_audit,
                contact_communication_audit=contact_communication_audit,
                conversion_friction_audit=conversion_friction_audit,
                friction_points=friction_points,
                ai_integration_opportunities=ai_integration_opportunities,
                agentive_api_result=agentive_api_result,
                user_pain_points=user_pain_points,
                competitor_insights=competitor_insights,
                priority_actions=priority_actions,
                scan_duration_ms=scan_duration_ms,
                implementation_roadmap=implementation_roadmap,
                kpi_measurements=kpi_measurements,
                tech_stack_recommendations=tech_stack_recommendations,
                risk_analysis=risk_analysis,
                                sustainability_ethics_score=sustainability_ethics_score,
                sustainability_ethics_justification=sustainability_ethics_justification
            )
            
            logger.info(f"Scan completed for {url} in {scan_duration_ms/1000:.2f} seconds")
            return audit_result
            
        except Exception as e:
            logger.error(f"Error during scan: {str(e)}", exc_info=True)
            
            # Create minimal audit result with error
            return AuditResult(
                website_data=WebsiteData(url=url, error=str(e)),
                industry_info=IndustryInfo(),
                errors=[{"component": "scan", "message": str(e)}],
                scan_duration_ms=int((time.time() - start_time) * 1000)
            )
        finally:
            # Close all clients
            await self.close()
    
    def format_output(self, audit_result: AuditResult) -> str:
        """Format audit result as human-readable output"""
        output = []
        
        # Format header
        output.append("=" * 80)
        output.append(f"AI INTEGRATION & CONVERSION AUDIT: {audit_result.website_data.url}")
        output.append(f"Generated by House of Sora - {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        output.append("=" * 80)
        output.append("")
        
        # Format concise overview
        output.append("CONCISE OVERVIEW")
        output.append("-" * 80)
        output.append(f"Website: {audit_result.website_data.url}")
        output.append(f"Industry: {audit_result.industry_info.industry} / {audit_result.industry_info.sub_industry}")
        output.append(f"Scan Duration: {audit_result.scan_duration_ms/1000:.2f} seconds")
        output.append("")
        
        if audit_result.website_data.error:
            output.append(f"ERROR: {audit_result.website_data.error}")
            output.append("")
        
        # Format key findings
        output.append("KEY FINDINGS")
        output.append("-" * 80)
        
        # Count issues by severity
        severity_counts = {"Critical": 0, "High": 0, "Medium": 0, "Low": 0}
        for fp in audit_result.friction_points:
            if fp.severity in severity_counts:
                severity_counts[fp.severity] += 1
        
        output.append(f"• Found {len(audit_result.friction_points)} friction points: " +
                     f"{severity_counts.get('Critical', 0)} Critical, " +
                     f"{severity_counts.get('High', 0)} High, " +
                     f"{severity_counts.get('Medium', 0)} Medium, " +
                     f"{severity_counts.get('Low', 0)} Low")
        
        output.append(f"• Identified {len(audit_result.ai_integration_opportunities)} AI integration opportunities")
        
        # Add SSL status
        output.append(f"• SSL Security: {'Enabled' if audit_result.website_data.has_ssl else 'Not detected'}")
        
        # Add chat functionality
        output.append(f"• Chat Functionality: {'Detected' if audit_result.website_data.has_chat else 'Not detected'}")
        
        # Add payment methods
        if audit_result.website_data.payment_methods:
            output.append(f"• Payment Methods: {', '.join(audit_result.website_data.payment_methods)}")
        else:
            output.append("• Payment Methods: None detected")
        
        # Add sustainability score
        output.append(f"• Sustainability & Ethics Score: {audit_result.sustainability_ethics_score}/5")
        
        output.append("")
        
        # Format industry detection
        output.append("INDUSTRY DETECTION")
        output.append("-" * 80)
        output.append(f"Primary Industry: {audit_result.industry_info.industry}")
        output.append(f"Sub-Industry: {audit_result.industry_info.sub_industry}")
        output.append(f"Confidence: {audit_result.industry_info.confidence:.0%}")
        
        if audit_result.industry_info.related_industries:
            output.append(f"Related Industries: {', '.join(audit_result.industry_info.related_industries)}")
        
        output.append("")
        
        # Format trend insights
        output.append("TREND INSIGHTS")
        output.append("-" * 80)
        
        if audit_result.trend_insights:
            for insight in audit_result.trend_insights:
                output.append(f"• {insight.category}: {insight.insight} (Relevance: {insight.relevance})")
        else:
            output.append("❗ No data available for this section")
        
        output.append("")
        
        # Format payment & checkout audit
        output.append("PAYMENT & CHECKOUT AUDIT")
        output.append("-" * 80)
        
        payment_checkout = audit_result.payment_checkout_audit
        
        if payment_checkout:
            # Issues
            if "issues" in payment_checkout and payment_checkout["issues"]:
                output.append("Issues:")
                for issue in payment_checkout["issues"]:
                    output.append(f"• [{issue.get('severity', 'Medium')}] {issue.get('description', '')}")
                    output.append(f"  Severity Score: {issue.get('severity_score', 3)}/5")
                    output.append(f"  Impact: {issue.get('impact', '')}")
                    output.append(f"  Effort Estimate: {issue.get('effort_estimate', 'Unknown')}")
                    output.append(f"  ROI Estimate: {issue.get('roi_estimate', 'Unknown')}")
                    output.append("  Recommendations:")
                    for rec in issue.get("recommendations", []):
                        output.append(f"    - {rec}")
                    output.append("")
            
            # General recommendations
            if "general_recommendations" in payment_checkout and payment_checkout["general_recommendations"]:
                output.append("General Recommendations:")
                for rec in payment_checkout["general_recommendations"]:
                    output.append(f"• {rec}")
                output.append("")
            
            # Payment methods
            if "detected_payment_methods" in payment_checkout:
                detected = payment_checkout.get("detected_payment_methods", [])
                output.append(f"Detected Payment Methods: {', '.join(detected) if detected else 'None'}")
            
            if "missing_recommended_payment_methods" in payment_checkout:
                missing = payment_checkout.get("missing_recommended_payment_methods", [])
                output.append(f"Recommended Additional Payment Methods: {', '.join(missing) if missing else 'None'}")
            
            # Conversion impact
            if "estimated_conversion_impact" in payment_checkout:
                output.append(f"Estimated Conversion Impact: {payment_checkout.get('estimated_conversion_impact', '')}")
            
            # Priority weight
            if "priority_weight" in payment_checkout:
                output.append(f"Priority Weight: {payment_checkout.get('priority_weight', 0.5):.0%}")
        else:
            output.append("❗ No data available for this section")
        
        output.append("")
        
        # Format contact & communication audit
        output.append("CONTACT & COMMUNICATION AUDIT")
        output.append("-" * 80)
        
        contact_communication = audit_result.contact_communication_audit
        
        if contact_communication:
            # Issues
            if "issues" in contact_communication and contact_communication["issues"]:
                output.append("Issues:")
                for issue in contact_communication["issues"]:
                    output.append(f"• [{issue.get('severity', 'Medium')}] {issue.get('description', '')}")
                    output.append(f"  Severity Score: {issue.get('severity_score', 3)}/5")
                    output.append(f"  Impact: {issue.get('impact', '')}")
                    output.append(f"  Effort Estimate: {issue.get('effort_estimate', 'Unknown')}")
                    output.append(f"  ROI Estimate: {issue.get('roi_estimate', 'Unknown')}")
                    output.append("  Recommendations:")
                    for rec in issue.get("recommendations", []):
                        output.append(f"    - {rec}")
                    output.append("")
            
            # General recommendations
            if "general_recommendations" in contact_communication and contact_communication["general_recommendations"]:
                output.append("General Recommendations:")
                for rec in contact_communication["general_recommendations"]:
                    output.append(f"• {rec}")
                output.append("")
            
            # Contact methods
            if "detected_contact_methods" in contact_communication:
                detected = contact_communication.get("detected_contact_methods", [])
                output.append(f"Detected Contact Methods: {', '.join(detected) if detected else 'None'}")
            
            if "missing_recommended_contact_methods" in contact_communication:
                missing = contact_communication.get("missing_recommended_contact_methods", [])
                output.append(f"Recommended Additional Contact Methods: {', '.join(missing) if missing else 'None'}")
            
            # AI chatbot recommendation
            if "ai_chatbot_recommendation" in contact_communication:
                chatbot_rec = contact_communication["ai_chatbot_recommendation"]
                if chatbot_rec.get("recommended", False):
                    output.append(f"AI Chatbot Recommendation: {chatbot_rec.get('type', 'Recommended')}")
                    output.append(f"  Effort Estimate: {chatbot_rec.get('effort_estimate', 'Unknown')}")
                    output.append(f"  ROI Estimate: {chatbot_rec.get('roi_estimate', 'Unknown')}")
                    if "expected_benefits" in chatbot_rec:
                        output.append("  Expected Benefits:")
                        for benefit in chatbot_rec["expected_benefits"]:
                            output.append(f"    - {benefit}")
            
            # Priority weight
            if "priority_weight" in contact_communication:
                output.append(f"Priority Weight: {contact_communication.get('priority_weight', 0.5):.0%}")
        else:
            output.append("❗ No data available for this section")
        
        output.append("")
        
        # Format conversion friction audit
        output.append("CONVERSION FRICTION AUDIT")
        output.append("-" * 80)
        
        conversion_friction = audit_result.conversion_friction_audit
        
        if conversion_friction:
            # Issues
            if "issues" in conversion_friction and conversion_friction["issues"]:
                output.append("Issues:")
                for issue in conversion_friction["issues"]:
                    output.append(f"• [{issue.get('severity', 'Medium')}] {issue.get('description', '')}")
                    output.append(f"  Severity Score: {issue.get('severity_score', 3)}/5")
                    output.append(f"  Impact: {issue.get('impact', '')}")
                    output.append(f"  Effort Estimate: {issue.get('effort_estimate', 'Unknown')}")
                    output.append(f"  ROI Estimate: {issue.get('roi_estimate', 'Unknown')}")
                    output.append("  Recommendations:")
                    for rec in issue.get("recommendations", []):
                        output.append(f"    - {rec}")
                    output.append("")
            
            # CTA analysis
            if "cta_analysis" in conversion_friction:
                cta = conversion_friction["cta_analysis"]
                output.append("Call-to-Action Analysis:")
                output.append(f"• Clarity: {cta.get('clarity', 'Unknown')}")
                output.append(f"• Prominence: {cta.get('prominence', 'Unknown')}")
                output.append(f"• Effort Estimate: {cta.get('effort_estimate', 'Unknown')}")
                output.append(f"• ROI Estimate: {cta.get('roi_estimate', 'Unknown')}")
                if "recommendations" in cta:
                    output.append("  Recommendations:")
                    for rec in cta["recommendations"]:
                        output.append(f"    - {rec}")
                output.append("")
            
            # Form analysis
            if "form_analysis" in conversion_friction:
                form = conversion_friction["form_analysis"]
                output.append("Form Analysis:")
                output.append(f"• Complexity: {form.get('complexity', 'Unknown')}")
                output.append(f"• Effort Estimate: {form.get('effort_estimate', 'Unknown')}")
                output.append(f"• ROI Estimate: {form.get('roi_estimate', 'Unknown')}")
                if "recommendations" in form:
                    output.append("  Recommendations:")
                    for rec in form["recommendations"]:
                        output.append(f"    - {rec}")
                output.append("")
            
            # Trust signals analysis
            if "trust_signals_analysis" in conversion_friction:
                trust = conversion_friction["trust_signals_analysis"]
                output.append("Trust Signals Analysis:")
                output.append(f"• Sufficiency: {trust.get('sufficiency', 'Unknown')}")
                output.append(f"• Effort Estimate: {trust.get('effort_estimate', 'Unknown')}")
                output.append(f"• ROI Estimate: {trust.get('roi_estimate', 'Unknown')}")
                if "recommendations" in trust:
                    output.append("  Recommendations:")
                    for rec in trust["recommendations"]:
                        output.append(f"    - {rec}")
                output.append("")
            
            # Conversion impact
            if "estimated_conversion_impact" in conversion_friction:
                output.append(f"Estimated Conversion Impact: {conversion_friction.get('estimated_conversion_impact', '')}")
            
            # Priority weight
            if "priority_weight" in conversion_friction:
                output.append(f"Priority Weight: {conversion_friction.get('priority_weight', 0.5):.0%}")
        else:
            output.append("❗ No data available for this section")
        
        output.append("")
        
        # Format AI integration opportunities
        output.append("AI INTEGRATION OPPORTUNITIES")
        output.append("-" * 80)
        
        if audit_result.ai_integration_opportunities:
            for i, opportunity in enumerate(audit_result.ai_integration_opportunities, 1):
                output.append(f"{i}. {opportunity.type.upper()}")
                output.append(f"   Description: {opportunity.description}")
                output.append(f"   Implementation Difficulty: {opportunity.implementation_difficulty}")
                output.append(f"   Potential Impact: {opportunity.potential_impact}")
                output.append(f"   Estimated ROI: {opportunity.estimated_roi}")
                output.append(f"   Effort Estimate: {opportunity.effort_estimate}")
                output.append(f"   ROI Uplift: {opportunity.roi_uplift}")
                output.append(f"   Sustainability Score: {opportunity.sustainability_score}/5")
                output.append(f"   Sustainability Justification: {opportunity.sustainability_justification}")
                
                if opportunity.recommended_tools:
                    output.append(f"   Recommended Tools: {', '.join(opportunity.recommended_tools)}")
                
                if opportunity.implementation_steps:
                    output.append("   Implementation Steps:")
                    for step in opportunity.implementation_steps:
                        output.append(f"     - {step}")
                
                if opportunity.example_prompt:
                    output.append("   Example Prompt/Message:")
                    output.append(f"     {opportunity.example_prompt}")
                
                if opportunity.risks:
                    output.append("   Potential Risks:")
                    for risk in opportunity.risks:
                        output.append(f"     - Risk: {risk.get('risk', '')}")
                        output.append(f"       Mitigation: {risk.get('mitigation', '')}")
                
                output.append("")
        else:
            output.append("❗ No data available for this section")
        
        output.append("")
        
        # Format tech stack recommendations
        output.append("RECOMMENDED TECH STACK")
        output.append("-" * 80)
        
        if audit_result.tech_stack_recommendations:
            for i, tech in enumerate(audit_result.tech_stack_recommendations, 1):
                output.append(f"{i}. {tech.name}")
                output.append(f"   Description: {tech.description}")
                output.append(f"   Cost Estimate: {tech.cost_estimate}")
                output.append(f"   Integration Ease: {tech.integration_ease}")
                
                if tech.pros:
                    output.append("   Pros:")
                    for pro in tech.pros:
                        output.append(f"     - {pro}")
                
                if tech.cons:
                    output.append("   Cons:")
                    for con in tech.cons:
                        output.append(f"     - {con}")
                
                if tech.best_use_cases:
                    output.append("   Best Use Cases:")
                    for use_case in tech.best_use_cases:
                        output.append(f"     - {use_case}")
                
                output.append("")
        else:
            output.append("❗ No data available for this section")
        
        output.append("")
        
        # Format implementation roadmap
        output.append("IMPLEMENTATION ROADMAP")
        output.append("-" * 80)
        
        if audit_result.implementation_roadmap:
            for i, phase in enumerate(audit_result.implementation_roadmap, 1):
                output.append(f"{i}. {phase.name}")
                output.append(f"   Timeline: {phase.timeline}")
                output.append(f"   Description: {phase.description}")
                
                if phase.tasks:
                    output.append("   Tasks:")
                    for j, task in enumerate(phase.tasks, 1):
                        output.append(f"     {j}. {task.get('name', '')}")
                        output.append(f"        Effort: {task.get('effort', '')}")
                        output.append(f"        Impact: {task.get('impact', '')}")
                        output.append(f"        Owner: {task.get('owner', '')}")
                        
                        if task.get('dependencies'):
                            output.append(f"        Dependencies: {', '.join(task.get('dependencies', []))}")
                
                output.append("")
        else:
            output.append("❗ No data available for this section")
        
        output.append("")
        
        # Format KPI measurement plan
        output.append("KPI & MEASUREMENT PLAN")
        output.append("-" * 80)
        
        if audit_result.kpi_measurements:
            for i, kpi in enumerate(audit_result.kpi_measurements, 1):
                output.append(f"{i}. {kpi.metric}")
                output.append(f"   Target Value: {kpi.target_value}")
                output.append(f"   Measurement Tool: {kpi.measurement_tool}")
                output.append(f"   Reporting Frequency: {kpi.reporting_frequency}")
                
                if kpi.baseline:
                    output.append(f"   Current Baseline: {kpi.baseline}")
                
                output.append("")
        else:
            output.append("❗ No data available for this section")
        
        output.append("")
        
        # Format user pain points
        output.append("USER PAIN POINTS & OBJECTIONS")
        output.append("-" * 80)
        
        if audit_result.user_pain_points:
            for i, pain_point in enumerate(audit_result.user_pain_points, 1):
                output.append(f"{i}. {pain_point.description}")
                output.append(f"   Source: {pain_point.source}")
                output.append(f"   Frequency: {pain_point.frequency}")
                output.append(f"   Severity Score: {pain_point.severity_score}/5")
                output.append(f"   Effort Estimate: {pain_point.effort_estimate}")
                output.append(f"   ROI Estimate: {pain_point.roi_estimate}")
                output.append("   Recommendations:")
                for rec in pain_point.recommendations:
                    output.append(f"     - {rec}")
                output.append("")
        else:
            output.append("❗ No data available for this section")
        
        output.append("")
        
        # Format competitor insights
        output.append("COMPETITOR INSIGHTS")
        output.append("-" * 80)
        
        if audit_result.competitor_insights:
            for insight in audit_result.competitor_insights:
                differentiator_text = " [DIFFERENTIATOR]" if insight.differentiator else ""
                output.append(f"• {insight.competitor_name}: {insight.feature}{differentiator_text}")
                output.append(f"  {insight.description}")
                output.append("")
        else:
            output.append("❗ No data available for this section")
        
        output.append("")
        
        # Format priority action plan
        output.append("PRIORITY ACTION PLAN")
        output.append("-" * 80)
        
        if audit_result.priority_actions:
            # Group actions by timeframe
            timeframes = {"Quick Win": [], "Mid-Term": [], "Long-Term": []}
            for action in audit_result.priority_actions:
                if action.timeframe in timeframes:
                    timeframes[action.timeframe].append(action)
            
            for timeframe, actions in timeframes.items():
                if actions:
                    output.append(f"{timeframe.upper()} ACTIONS:")
                    for i, action in enumerate(actions, 1):
                        output.append(f"{i}. {action.action}")
                        output.append(f"   Expected Impact: {action.expected_impact}")
                        output.append(f"   Resources Needed: {action.resources_needed}")
                        output.append(f"   Estimated Effort: {action.estimated_effort}")
                        output.append(f"   ROI Estimate: {action.roi_estimate}")
                        
                        if action.risks:
                            output.append("   Potential Risks:")
                            for risk in action.risks:
                                output.append(f"     - Risk: {risk.get('risk', '')}")
                                output.append(f"       Mitigation: {risk.get('mitigation', '')}")
                        
                        output.append("")
        else:
            output.append("❗ No data available for this section")
        
        output.append("")
        
        # Format risk analysis
        output.append("RISK ANALYSIS")
        output.append("-" * 80)
        
        if audit_result.risk_analysis:
            for i, risk in enumerate(audit_result.risk_analysis, 1):
                output.append(f"{i}. {risk.risk}")
                output.append(f"   Likelihood: {risk.likelihood}")
                output.append(f"   Impact: {risk.impact}")
                output.append(f"   Mitigation: {risk.mitigation}")
                output.append("")
        else:
            output.append("❗ No data available for this section")
        
        output.append("")
        
        # Format sustainability and ethics
        output.append("SUSTAINABILITY & ETHICS ASSESSMENT")
        output.append("-" * 80)
        
        output.append(f"Overall Score: {audit_result.sustainability_ethics_score}/5")
        output.append(f"Justification: {audit_result.sustainability_ethics_justification}")
        output.append("")
        
        # Format Agentive API result
        output.append("AGENTIVE API IMPLEMENTATION PLAN")
        output.append("-" * 80)
        
        if audit_result.agentive_api_result and audit_result.agentive_api_result.implementation_plan:
            agentive_result = audit_result.agentive_api_result
            plan = agentive_result.implementation_plan
            
            if "phases" in plan:
                output.append("Implementation Phases:")
                for i, phase in enumerate(plan["phases"], 1):
                    output.append(f"{i}. {phase.get('name', f'Phase {i}')}")
                    output.append(f"   Duration: {phase.get('duration', 'Unknown')}")
                    output.append(f"   Description: {phase.get('description', '')}")
                    
                    if "tasks" in phase:
                        output.append("   Tasks:")
                        for task in phase["tasks"]:
                            output.append(f"     - {task}")
                    output.append("")
            
            if "estimated_timeline" in plan:
                output.append(f"Estimated Timeline: {plan['estimated_timeline']}")
            
            if "estimated_cost" in plan:
                output.append(f"Estimated Cost: {plan['estimated_cost']}")
            
            if "roi_projection" in plan:
                output.append(f"ROI Projection: {plan['roi_projection']}")
        else:
            output.append("❗ No data available for this section")
        
        output.append("")
        
        # Format errors if any
        if audit_result.errors:
            output.append("ERRORS & WARNINGS")
            output.append("-" * 80)
            for error in audit_result.errors:
                output.append(f"• {error.get('component', 'Unknown')}: {error.get('message', '')}")
            output.append("")
        
        # Add Integration Suggestion Engine section
        integration_suggestion_engine = self.ai_integration_analyzer.generate_integration_suggestion_engine(
            audit_result.website_data,
            audit_result.industry_info,
            audit_result.friction_points,
            audit_result.ai_integration_opportunities
        )
        output.append(integration_suggestion_engine)
        
        # Format footer
        output.append("")
        output.append("=" * 80)
        output.append("End of AI Integration & Conversion Audit")
        output.append("Generated by House of Sora AI Integration Bot")
        output.append("=" * 80)
        
        return "\n".join(output)
    
    def to_json(self, audit_result: AuditResult) -> Dict[str, Any]:
        """Convert audit result to JSON-serializable dictionary"""
        # Helper function to convert dataclass to dict
        def dataclass_to_dict(obj):
            if hasattr(obj, '__dataclass_fields__'):
                return {k: dataclass_to_dict(v) for k, v in asdict(obj).items()}
            elif isinstance(obj, list):
                return [dataclass_to_dict(item) for item in obj]
            elif isinstance(obj, dict):
                return {k: dataclass_to_dict(v) for k, v in obj.items()}
            else:
                return obj
        
        # Convert the audit result to a dictionary
        result_dict = dataclass_to_dict(audit_result)
        
        # Add metadata
        result_dict["metadata"] = {
            "generated_at": datetime.now().isoformat(),
            "version": "1.0.0",
            "generator": "House of Sora AI Integration Bot"
        }
        
        return result_dict
    
    def save_json_output(self, audit_result: AuditResult) -> str:
        """Save audit result as JSON file using the domain-based naming convention"""
        # Convert to JSON-serializable dictionary
        result_dict = self.to_json(audit_result)
        
        # Create filename based on domain
        parsed_url = urlparse(audit_result.website_data.url)
        domain = parsed_url.netloc
        # Replace dots with underscores for filename
        domain_filename = domain.replace('.', '_')
        output_path = f"{domain_filename}_ai_integration_bot.json"
        
        try:
            # Save to file
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(result_dict, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Saved JSON output to {output_path}")
            return output_path
        except Exception as e:
            logger.error(f"Error saving JSON output: {str(e)}")
            # Try to save to a default filename if the domain-based one fails
            try:
                fallback_path = DEFAULT_JSON_OUTPUT
                with open(fallback_path, 'w', encoding='utf-8') as f:
                    json.dump(result_dict, f, indent=2, ensure_ascii=False)
                logger.info(f"Saved JSON output to fallback path: {fallback_path}")
                return fallback_path
            except Exception as e2:
                logger.error(f"Error saving JSON to fallback path: {str(e2)}")
                return ""


def is_running_in_event_loop():
    """Check if code is running in an existing event loop"""
    try:
        return asyncio.get_running_loop() is not None
    except RuntimeError:
        return False


async def async_main(url, output_format="text", save_path=None, verbose=False):
    """Async main function to run the AI Integration Bot"""
    # Configure logging
    if verbose:
        console_handler.setLevel(logging.DEBUG)
        logger.setLevel(logging.DEBUG)
    
    # Validate URL
    if not url.startswith(('http://', 'https://')):
        url = 'https://' + url
    
    try:
        # Create and run bot
        bot = AIIntegrationBot()
        
        logger.info(f"Starting AI Integration & Conversion scan for {url}")
        
        # Run scan
        audit_result = await bot.scan(url)
        
        # Always save JSON output
        json_output_path = bot.save_json_output(audit_result)
        
        # Format human-readable output
        output = bot.format_output(audit_result)
        
        # Save or print output
        if save_path:
            with open(save_path, 'w', encoding='utf-8') as f:
                f.write(output)
            logger.info(f"Output saved to {save_path}")
            print(f"Output saved to {save_path}")
            if json_output_path:
                print(f"JSON data saved to {json_output_path}")
        else:
            print(output)
            if json_output_path:
                print(f"\nJSON data saved to {json_output_path}")
        
        # Print summary to stderr for logging
        if not save_path:
            print(f"\nScan completed in {audit_result.scan_duration_ms/1000:.2f} seconds", file=sys.stderr)
            print(f"Found {len(audit_result.friction_points)} friction points", file=sys.stderr)
            print(f"Identified {len(audit_result.ai_integration_opportunities)} AI integration opportunities", file=sys.stderr)
        
        return 0
    
    except KeyboardInterrupt:
        logger.info("Scan interrupted by user")
        return 1
    except Exception as e:
        logger.error(f"Error during scan: {str(e)}", exc_info=True)
        print(f"Error during scan: {str(e)}", file=sys.stderr)
        return 1


def main():
    """Main function to run the AI Integration Bot"""
    parser = argparse.ArgumentParser(description="AI Integration & Conversion Bot")
    parser.add_argument("command", choices=["scan"], help="Command to execute")
    parser.add_argument("url", help="Website URL to scan")
    parser.add_argument("--output", choices=["text"], default="text", help="Output format")
    parser.add_argument("--save", help="Save output to file")
    parser.add_argument("--verbose", "-v", action="store_true", help="Enable verbose logging")
    
    args = parser.parse_args()
    
    # Run the async main function
    if is_running_in_event_loop():
                # We're already in an event loop
        loop = asyncio.get_event_loop()
        return loop.run_until_complete(async_main(args.url, args.output, args.save, args.verbose))
    else:
        # No event loop running, create a new one
        try:
            return asyncio.run(async_main(args.url, args.output, args.save, args.verbose))
        except RuntimeError as e:
            if "asyncio.run() cannot be called from a running event loop" in str(e):
                # Fallback for nested event loop situations
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    return loop.run_until_complete(async_main(args.url, args.output, args.save, args.verbose))
                finally:
                    loop.close()
            else:
                raise


if __name__ == "__main__":
    sys.exit(main())