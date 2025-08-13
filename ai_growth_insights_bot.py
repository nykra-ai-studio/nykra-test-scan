#!/usr/bin/env python3
"""
AI Growth Insights Bot

A specialized tool for generating monetizable AI integration suggestions for websites.
The bot analyzes a website, detects its industry or use case, and provides structured,
actionable AI integration recommendations with pricing and ROI estimates.

Usage:
    python ai_growth_insights_bot.py <url>

Features:
    - Industry detection with 16 high-leverage verticals
    - Fallback use case detection for non-standard industries
    - AI integration suggestions with full tech stack recommendations
    - Monetization and ROI frameworks for consultancy offerings
    - Structured JSON output for further processing

Output:
    - Human-readable report printed to console
    - Structured JSON file saved to disk using the naming convention:
      <domain>_ai_growth_insights_bot.json (e.g., example_com_ai_growth_insights_bot.json)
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
    filename='ai_growth_insights_bot.log',
    filemode='a'
)
logger = logging.getLogger('ai_growth_insights_bot')

# Console handler for errors only
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.ERROR)
logger.addHandler(console_handler)

# Global constants
DEFAULT_TIMEOUT = 60  # seconds
MAX_RETRIES = 3
BACKOFF_FACTOR = 2

# Industry definitions with monetizable use cases
# This is a key enhancement over the original bot - specialized industry knowledge
INDUSTRY_DEFINITIONS = {
    "Travel Agencies & Nomad Tools": {
        "use_cases": [
            {
                "name": "AI Travel Itinerary Generator",
                "description": "Create personalized travel itineraries based on preferences, budget, and travel style",
                "value_proposition": "Reduces itinerary planning time from hours to minutes, increases booking conversion by 25-40%",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["Pinecone", "JSON"],
                    "tools": ["LangChain", "Streamlit"],
                    "hosting": ["Vercel", "Heroku"]
                },
                "monetization": {
                    "setup_cost": "$5K-$10K",
                    "ongoing_cost": "$300-$600/month",
                    "pricing_model": "$8K setup + $500/month maintenance or $15/itinerary revenue share",
                    "roi_timeline": "3-6 months"
                }
            },
            {
                "name": "Multilingual Booking Assistant",
                "description": "AI chatbot that handles booking inquiries in multiple languages",
                "value_proposition": "Expands market reach by 30-50%, reduces customer service costs by 40%",
                "tech_stack": {
                    "llms": ["GPT-4", "DeepL API"],
                    "data_layer": ["Redis", "MongoDB"],
                    "tools": ["Botpress", "Rasa"],
                    "hosting": ["AWS Lambda", "Google Cloud Functions"]
                },
                "monetization": {
                    "setup_cost": "$7K-$12K",
                    "ongoing_cost": "$500-$800/month",
                    "pricing_model": "$10K setup + $700/month or 5% of incremental bookings",
                    "roi_timeline": "4-8 months"
                }
            },
            {
                "name": "Dynamic Pricing Optimizer",
                "description": "AI system that adjusts package pricing based on demand, seasonality, and competitor analysis",
                "value_proposition": "Increases profit margins by 15-25%, maximizes occupancy rates",
                "tech_stack": {
                    "llms": ["GPT-4", "Custom ML models"],
                    "data_layer": ["PostgreSQL", "TimescaleDB"],
                    "tools": ["Python ML libraries", "Airflow"],
                    "hosting": ["AWS EC2", "Google Cloud Compute"]
                },
                "monetization": {
                    "setup_cost": "$15K-$25K",
                    "ongoing_cost": "$1K-$2K/month",
                    "pricing_model": "$20K setup + $1.5K/month or 10% of incremental profit",
                    "roi_timeline": "6-12 months"
                }
            }
        ],
        "keywords": ["travel", "booking", "itinerary", "vacation", "hotel", "flight", "tour", "destination", "nomad", "remote work"]
    },
    "Real Estate Agencies": {
        "use_cases": [
            {
                "name": "AI Property Description Generator",
                "description": "Generate compelling, SEO-optimized property listings from basic details and photos",
                "value_proposition": "Reduces listing creation time by 80%, improves engagement by 35%",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["Simple JSON", "Airtable"],
                    "tools": ["LangChain", "Custom web app"],
                    "hosting": ["Vercel", "Netlify"]
                },
                "monetization": {
                    "setup_cost": "$3K-$7K",
                    "ongoing_cost": "$200-$400/month",
                    "pricing_model": "$5K setup + $300/month for unlimited listings",
                    "roi_timeline": "2-4 months"
                }
            },
            {
                "name": "Virtual Property Assistant",
                "description": "AI chatbot that answers property inquiries 24/7, schedules viewings, and qualifies leads",
                "value_proposition": "Captures 3x more leads, reduces response time to seconds instead of hours",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude Instant"],
                    "data_layer": ["Pinecone", "MongoDB"],
                    "tools": ["Dialogflow", "Twilio"],
                    "hosting": ["Google Cloud", "AWS"]
                },
                "monetization": {
                    "setup_cost": "$8K-$15K",
                    "ongoing_cost": "$500-$900/month",
                    "pricing_model": "$12K setup + $700/month or $10 per qualified lead",
                    "roi_timeline": "3-6 months"
                }
            },
            {
                "name": "Market Analysis & Valuation Tool",
                "description": "AI-powered tool that analyzes market trends and provides accurate property valuations",
                "value_proposition": "Increases valuation accuracy by 15-20%, reduces time to market",
                "tech_stack": {
                    "llms": ["GPT-4", "Custom ML models"],
                    "data_layer": ["PostgreSQL", "TimescaleDB"],
                    "tools": ["Python ML libraries", "Streamlit"],
                    "hosting": ["AWS", "DigitalOcean"]
                },
                "monetization": {
                    "setup_cost": "$12K-$20K",
                    "ongoing_cost": "$800-$1.5K/month",
                    "pricing_model": "$15K setup + $1K/month or $50 per valuation",
                    "roi_timeline": "5-9 months"
                }
            }
        ],
        "keywords": ["real estate", "property", "listing", "agent", "broker", "home", "house", "apartment", "commercial", "residential"]
    },
    "Bookkeeping & Payroll Services": {
        "use_cases": [
            {
                "name": "Receipt & Invoice Processor",
                "description": "AI system that extracts data from receipts and invoices, categorizes expenses, and prepares for accounting",
                "value_proposition": "Reduces manual data entry by 90%, improves accuracy to 99.5%",
                "tech_stack": {
                    "llms": ["GPT-4 Vision", "Claude 2"],
                    "data_layer": ["MongoDB", "PostgreSQL"],
                    "tools": ["LangChain", "Tesseract OCR", "Custom API"],
                    "hosting": ["AWS Lambda", "Google Cloud Functions"]
                },
                "monetization": {
                    "setup_cost": "$10K-$18K",
                    "ongoing_cost": "$600-$1.2K/month",
                    "pricing_model": "$15K setup + $800/month or $2 per processed document",
                    "roi_timeline": "4-7 months"
                }
            },
            {
                "name": "Payroll Automation System",
                "description": "AI-powered system that automates payroll calculations, tax withholdings, and compliance checks",
                "value_proposition": "Reduces payroll processing time by 75%, eliminates compliance errors",
                "tech_stack": {
                    "llms": ["GPT-4", "Custom ML models"],
                    "data_layer": ["PostgreSQL", "Redis"],
                    "tools": ["Python libraries", "Custom web app"],
                    "hosting": ["AWS", "Azure"]
                },
                "monetization": {
                    "setup_cost": "$15K-$25K",
                    "ongoing_cost": "$800-$1.5K/month",
                    "pricing_model": "$20K setup + $1K/month or $10 per employee processed",
                    "roi_timeline": "6-10 months"
                }
            },
            {
                "name": "Financial Insights Generator",
                "description": "AI tool that analyzes financial data and generates actionable business insights and forecasts",
                "value_proposition": "Provides strategic financial guidance, improves decision-making",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["PostgreSQL", "DuckDB"],
                    "tools": ["Python ML libraries", "Streamlit", "Plotly"],
                    "hosting": ["AWS", "Heroku"]
                },
                "monetization": {
                    "setup_cost": "$12K-$20K",
                    "ongoing_cost": "$700-$1.3K/month",
                    "pricing_model": "$15K setup + $1K/month or premium tier for clients",
                    "roi_timeline": "5-9 months"
                }
            }
        ],
        "keywords": ["bookkeeping", "accounting", "payroll", "invoice", "receipt", "tax", "financial", "expense", "balance", "ledger"]
    },
    "E-Commerce Stores": {
        "use_cases": [
            {
                "name": "AI Product Description Generator",
                "description": "Generate SEO-optimized product descriptions and variations from basic product details",
                "value_proposition": "Reduces content creation time by 90%, improves SEO rankings by 30%",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["Simple JSON", "Airtable"],
                    "tools": ["LangChain", "Shopify App"],
                    "hosting": ["Vercel", "Netlify"]
                },
                "monetization": {
                    "setup_cost": "$4K-$8K",
                    "ongoing_cost": "$200-$500/month",
                    "pricing_model": "$6K setup + $300/month or $0.50 per description",
                    "roi_timeline": "2-4 months"
                }
            },
            {
                "name": "Personalized Shopping Assistant",
                "description": "AI chatbot that provides personalized product recommendations and answers customer questions",
                "value_proposition": "Increases conversion rates by 20-35%, reduces cart abandonment by 15%",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude Instant"],
                    "data_layer": ["Pinecone", "MongoDB"],
                    "tools": ["LangChain", "Custom web widget"],
                    "hosting": ["AWS Lambda", "Vercel"]
                },
                "monetization": {
                    "setup_cost": "$8K-$15K",
                    "ongoing_cost": "$500-$1K/month",
                    "pricing_model": "$10K setup + $700/month or 3% of attributable sales",
                    "roi_timeline": "3-6 months"
                }
            },
            {
                "name": "Dynamic Pricing & Inventory Optimizer",
                "description": "AI system that optimizes pricing and inventory levels based on demand, competition, and market trends",
                "value_proposition": "Increases profit margins by 10-20%, reduces overstock/stockout situations by 30%",
                "tech_stack": {
                    "llms": ["GPT-4", "Custom ML models"],
                    "data_layer": ["PostgreSQL", "TimescaleDB"],
                    "tools": ["Python ML libraries", "Custom dashboard"],
                    "hosting": ["AWS", "Google Cloud"]
                },
                "monetization": {
                    "setup_cost": "$15K-$25K",
                    "ongoing_cost": "$1K-$2K/month",
                    "pricing_model": "$20K setup + $1.5K/month or 5% of incremental profit",
                    "roi_timeline": "5-9 months"
                }
            }
        ],
        "keywords": ["ecommerce", "online store", "shop", "product", "retail", "shopping", "cart", "checkout", "inventory", "shopify"]
    },
    "Law Firms": {
        "use_cases": [
            {
                "name": "Legal Document Analyzer",
                "description": "AI system that reviews contracts and legal documents, highlighting risks and suggesting improvements",
                "value_proposition": "Reduces document review time by 70%, improves accuracy and consistency",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["Pinecone", "PostgreSQL"],
                    "tools": ["LangChain", "DocuSign Integration"],
                    "hosting": ["AWS", "Azure"]
                },
                "monetization": {
                    "setup_cost": "$15K-$30K",
                    "ongoing_cost": "$1K-$2K/month",
                    "pricing_model": "$25K setup + $1.5K/month or $100 per document analyzed",
                    "roi_timeline": "6-12 months"
                }
            },
            {
                "name": "Client Intake Automation",
                "description": "AI-powered system that automates client intake, case classification, and initial document preparation",
                "value_proposition": "Reduces intake processing time by 80%, improves client experience",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude Instant"],
                    "data_layer": ["MongoDB", "Airtable"],
                    "tools": ["LangChain", "Custom web portal"],
                    "hosting": ["AWS", "Heroku"]
                },
                "monetization": {
                    "setup_cost": "$10K-$20K",
                    "ongoing_cost": "$800-$1.5K/month",
                    "pricing_model": "$15K setup + $1K/month or $50 per client intake",
                    "roi_timeline": "4-8 months"
                }
            },
            {
                "name": "Legal Research Assistant",
                "description": "AI tool that conducts legal research, finds relevant cases, and summarizes findings",
                "value_proposition": "Reduces research time by 60%, improves case preparation quality",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["Pinecone", "Elasticsearch"],
                    "tools": ["LangChain", "LlamaIndex", "Custom UI"],
                    "hosting": ["AWS", "Google Cloud"]
                },
                "monetization": {
                    "setup_cost": "$20K-$35K",
                    "ongoing_cost": "$1.5K-$3K/month",
                    "pricing_model": "$30K setup + $2K/month or hourly billing offset",
                    "roi_timeline": "8-14 months"
                }
            }
        ],
        "keywords": ["law", "legal", "attorney", "lawyer", "firm", "practice", "litigation", "contract", "case", "client"]
    },
    "Accounting Firms": {
        "use_cases": [
            {
                "name": "Tax Planning AI Advisor",
                "description": "AI system that analyzes financial data and suggests tax optimization strategies",
                "value_proposition": "Identifies 15-30% more tax saving opportunities, reduces planning time by 60%",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["PostgreSQL", "Redis"],
                    "tools": ["LangChain", "Custom tax rules engine"],
                    "hosting": ["AWS", "Azure"]
                },
                "monetization": {
                    "setup_cost": "$18K-$30K",
                    "ongoing_cost": "$1.2K-$2.5K/month",
                    "pricing_model": "$25K setup + $2K/month or 10% of identified tax savings",
                    "roi_timeline": "6-12 months"
                }
            },
            {
                "name": "Financial Statement Analyzer",
                "description": "AI tool that analyzes financial statements, identifies anomalies, and generates insights",
                "value_proposition": "Reduces analysis time by 75%, improves audit accuracy by 25%",
                "tech_stack": {
                    "llms": ["GPT-4", "Custom ML models"],
                    "data_layer": ["PostgreSQL", "DuckDB"],
                    "tools": ["Python ML libraries", "Custom dashboard"],
                    "hosting": ["AWS", "Google Cloud"]
                },
                "monetization": {
                    "setup_cost": "$15K-$25K",
                    "ongoing_cost": "$1K-$2K/month",
                    "pricing_model": "$20K setup + $1.5K/month or premium client service tier",
                    "roi_timeline": "5-10 months"
                }
            },
            {
                "name": "Client Advisory Services Platform",
                "description": "AI-powered platform that provides automated financial insights and recommendations to clients",
                "value_proposition": "Enables scaling advisory services without proportional staff increases",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["PostgreSQL", "MongoDB"],
                    "tools": ["LangChain", "Streamlit", "Custom client portal"],
                    "hosting": ["AWS", "Heroku"]
                },
                "monetization": {
                    "setup_cost": "$20K-$35K",
                    "ongoing_cost": "$1.5K-$3K/month",
                    "pricing_model": "$30K setup + $2K/month or new revenue stream from clients",
                    "roi_timeline": "8-14 months"
                }
            }
        ],
        "keywords": ["accounting", "accountant", "cpa", "tax", "audit", "financial", "bookkeeping", "advisory", "compliance", "statement"]
    },
    "Medical Clinics & Private Practices": {
        "use_cases": [
            {
                "name": "Patient Intake & Triage System",
                "description": "AI system that automates patient intake, symptom assessment, and appointment scheduling",
                "value_proposition": "Reduces administrative workload by 60%, improves patient experience",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["HIPAA-compliant MongoDB", "PostgreSQL"],
                    "tools": ["LangChain", "Custom web portal", "EHR integration"],
                    "hosting": ["HIPAA-compliant AWS", "Azure Healthcare"]
                },
                "monetization": {
                    "setup_cost": "$15K-$30K",
                    "ongoing_cost": "$1K-$2.5K/month",
                    "pricing_model": "$25K setup + $1.5K/month or $5 per patient processed",
                    "roi_timeline": "6-12 months"
                }
            },
            {
                "name": "Medical Documentation Assistant",
                "description": "AI tool that generates clinical notes from patient encounters and conversations",
                "value_proposition": "Reduces documentation time by 70%, improves note quality and compliance",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["HIPAA-compliant storage", "Secure Redis"],
                    "tools": ["LangChain", "Speech-to-text", "EHR integration"],
                    "hosting": ["HIPAA-compliant AWS", "Azure Healthcare"]
                },
                "monetization": {
                    "setup_cost": "$20K-$35K",
                    "ongoing_cost": "$1.5K-$3K/month",
                    "pricing_model": "$30K setup + $2K/month or $10 per encounter",
                    "roi_timeline": "5-10 months"
                }
            },
            {
                "name": "Patient Engagement & Follow-up System",
                "description": "AI system that manages patient follow-ups, education, and adherence monitoring",
                "value_proposition": "Improves treatment adherence by 30%, reduces no-shows by 40%",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude Instant"],
                    "data_layer": ["HIPAA-compliant MongoDB", "Secure Redis"],
                    "tools": ["LangChain", "Twilio", "Custom patient portal"],
                    "hosting": ["HIPAA-compliant AWS", "Google Cloud Healthcare"]
                },
                "monetization": {
                    "setup_cost": "$12K-$25K",
                    "ongoing_cost": "$1K-$2K/month",
                    "pricing_model": "$20K setup + $1.5K/month or $3 per patient per month",
                    "roi_timeline": "4-9 months"
                }
            }
        ],
        "keywords": ["medical", "clinic", "doctor", "physician", "healthcare", "patient", "practice", "health", "appointment", "treatment"]
    },
    "Membership Communities & Clubs": {
        "use_cases": [
            {
                "name": "Community Onboarding Assistant",
                "description": "AI system that personalizes member onboarding, matches interests, and facilitates connections",
                "value_proposition": "Increases member activation by 40%, improves retention by 25%",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["MongoDB", "PostgreSQL"],
                    "tools": ["LangChain", "Custom community platform integration"],
                    "hosting": ["AWS", "Heroku"]
                },
                "monetization": {
                    "setup_cost": "$10K-$20K",
                    "ongoing_cost": "$800-$1.5K/month",
                    "pricing_model": "$15K setup + $1K/month or $10 per new member",
                    "roi_timeline": "4-8 months"
                }
            },
            {
                "name": "Content Curation & Recommendation Engine",
                "description": "AI tool that curates and recommends relevant content, discussions, and events to members",
                "value_proposition": "Increases engagement by 35%, improves content discovery",
                "tech_stack": {
                    "llms": ["GPT-4", "Custom ML models"],
                    "data_layer": ["MongoDB", "Redis"],
                    "tools": ["LangChain", "Python ML libraries", "Custom integration"],
                    "hosting": ["AWS", "Google Cloud"]
                },
                "monetization": {
                    "setup_cost": "$12K-$22K",
                    "ongoing_cost": "$1K-$2K/month",
                    "pricing_model": "$18K setup + $1.5K/month or engagement-based pricing",
                    "roi_timeline": "5-9 months"
                }
            },
            {
                "name": "Community Insights & Analytics Platform",
                "description": "AI system that analyzes community interactions and provides actionable insights",
                "value_proposition": "Improves strategic decision-making, identifies retention risks early",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["PostgreSQL", "Elasticsearch"],
                    "tools": ["Python ML libraries", "Custom dashboard"],
                    "hosting": ["AWS", "Azure"]
                },
                "monetization": {
                    "setup_cost": "$15K-$25K",
                    "ongoing_cost": "$1.2K-$2.5K/month",
                    "pricing_model": "$20K setup + $1.8K/month or value-based pricing",
                    "roi_timeline": "6-12 months"
                }
            }
        ],
        "keywords": ["community", "membership", "club", "member", "subscription", "forum", "group", "network", "association", "society"]
    },
    "Hotels, Guesthouses & Airbnbs": {
        "use_cases": [
            {
                "name": "Guest Experience Automation",
                "description": "AI system that handles guest communications, recommendations, and service requests",
                "value_proposition": "Reduces staff workload by 40%, improves guest satisfaction scores by 30%",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude Instant"],
                    "data_layer": ["MongoDB", "Redis"],
                    "tools": ["LangChain", "Twilio", "Custom guest portal"],
                    "hosting": ["AWS", "Heroku"]
                },
                "monetization": {
                    "setup_cost": "$10K-$20K",
                    "ongoing_cost": "$800-$1.5K/month",
                    "pricing_model": "$15K setup + $1K/month or $5 per room/unit per month",
                    "roi_timeline": "4-8 months"
                }
            },
            {
                "name": "Dynamic Pricing Optimizer",
                "description": "AI tool that optimizes room rates based on demand, events, seasonality, and competition",
                "value_proposition": "Increases revenue by 15-25%, maximizes occupancy rates",
                "tech_stack": {
                    "llms": ["GPT-4", "Custom ML models"],
                    "data_layer": ["PostgreSQL", "TimescaleDB"],
                    "tools": ["Python ML libraries", "PMS integration"],
                    "hosting": ["AWS", "Google Cloud"]
                },
                "monetization": {
                    "setup_cost": "$15K-$25K",
                    "ongoing_cost": "$1K-$2K/month",
                    "pricing_model": "$20K setup + $1.5K/month or 10% of incremental revenue",
                    "roi_timeline": "5-9 months"
                }
            },
            {
                "name": "Personalized Marketing Automation",
                "description": "AI system that creates personalized marketing campaigns and upsell opportunities",
                "value_proposition": "Increases direct bookings by 20-30%, reduces OTA commission costs",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["MongoDB", "PostgreSQL"],
                    "tools": ["LangChain", "Email automation", "Custom CRM integration"],
                    "hosting": ["AWS", "Heroku"]
                },
                "monetization": {
                    "setup_cost": "$12K-$22K",
                    "ongoing_cost": "$1K-$1.8K/month",
                    "pricing_model": "$18K setup + $1.2K/month or 15% of attributable revenue",
                    "roi_timeline": "4-8 months"
                }
            }
        ],
        "keywords": ["hotel", "accommodation", "lodging", "hospitality", "airbnb", "guesthouse", "booking", "reservation", "room", "guest"]
    },
    "Education Platforms & Online Courses": {
        "use_cases": [
            {
                "name": "Personalized Learning Assistant",
                "description": "AI tutor that provides personalized explanations, practice problems, and feedback",
                "value_proposition": "Improves learning outcomes by 25-40%, increases course completion rates by 35%",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["MongoDB", "PostgreSQL"],
                    "tools": ["LangChain", "LMS integration", "Custom learning platform"],
                    "hosting": ["AWS", "Google Cloud"]
                },
                "monetization": {
                    "setup_cost": "$15K-$30K",
                    "ongoing_cost": "$1K-$2.5K/month",
                    "pricing_model": "$25K setup + $1.5K/month or $10 per student per month",
                    "roi_timeline": "6-12 months"
                }
            },
            {
                "name": "Content Creation & Curriculum Assistant",
                "description": "AI system that helps create course materials, quizzes, and interactive content",
                "value_proposition": "Reduces content creation time by 70%, improves content quality and engagement",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["MongoDB", "S3"],
                    "tools": ["LangChain", "Custom authoring tools"],
                    "hosting": ["AWS", "Vercel"]
                },
                "monetization": {
                    "setup_cost": "$12K-$25K",
                    "ongoing_cost": "$1K-$2K/month",
                    "pricing_model": "$20K setup + $1.5K/month or per-course pricing",
                    "roi_timeline": "5-10 months"
                }
            },
            {
                                "name": "Student Engagement & Retention System",
                "description": "AI tool that identifies at-risk students and provides personalized interventions",
                "value_proposition": "Reduces dropout rates by 30-40%, improves student satisfaction scores",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude Instant"],
                    "data_layer": ["PostgreSQL", "Redis"],
                    "tools": ["Python ML libraries", "LMS integration", "Custom dashboard"],
                    "hosting": ["AWS", "Azure"]
                },
                "monetization": {
                    "setup_cost": "$15K-$25K",
                    "ongoing_cost": "$1.2K-$2K/month",
                    "pricing_model": "$20K setup + $1.5K/month or retention-based pricing",
                    "roi_timeline": "5-9 months"
                }
            }
        ],
        "keywords": ["education", "learning", "course", "training", "school", "student", "teacher", "curriculum", "lesson", "e-learning"]
    },
    "Logistics & Supply Chain Companies": {
        "use_cases": [
            {
                "name": "Route Optimization & Planning System",
                "description": "AI system that optimizes delivery routes, schedules, and resource allocation",
                "value_proposition": "Reduces transportation costs by 15-25%, improves delivery times by 20%",
                "tech_stack": {
                    "llms": ["GPT-4", "Custom ML models"],
                    "data_layer": ["PostgreSQL", "TimescaleDB"],
                    "tools": ["Python ML libraries", "Custom optimization engine", "Maps integration"],
                    "hosting": ["AWS", "Google Cloud"]
                },
                "monetization": {
                    "setup_cost": "$20K-$35K",
                    "ongoing_cost": "$1.5K-$3K/month",
                    "pricing_model": "$30K setup + $2K/month or percentage of cost savings",
                    "roi_timeline": "6-12 months"
                }
            },
            {
                "name": "Demand Forecasting & Inventory Optimization",
                "description": "AI tool that predicts demand patterns and optimizes inventory levels",
                "value_proposition": "Reduces inventory costs by 20-30%, minimizes stockouts and overstock situations",
                "tech_stack": {
                    "llms": ["GPT-4", "Custom ML models"],
                    "data_layer": ["PostgreSQL", "DuckDB"],
                    "tools": ["Python ML libraries", "Custom dashboard", "ERP integration"],
                    "hosting": ["AWS", "Azure"]
                },
                "monetization": {
                    "setup_cost": "$18K-$30K",
                    "ongoing_cost": "$1.5K-$2.5K/month",
                    "pricing_model": "$25K setup + $2K/month or inventory reduction share",
                    "roi_timeline": "5-10 months"
                }
            },
            {
                "name": "Supplier Management & Risk Assessment",
                "description": "AI system that evaluates suppliers, monitors risks, and optimizes sourcing decisions",
                "value_proposition": "Reduces supply chain disruptions by 30%, improves supplier performance",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["PostgreSQL", "Elasticsearch"],
                    "tools": ["LangChain", "Custom risk models", "Supplier portal"],
                    "hosting": ["AWS", "Google Cloud"]
                },
                "monetization": {
                    "setup_cost": "$15K-$28K",
                    "ongoing_cost": "$1.2K-$2.5K/month",
                    "pricing_model": "$22K setup + $1.8K/month or risk reduction share",
                    "roi_timeline": "6-12 months"
                }
            }
        ],
        "keywords": ["logistics", "supply chain", "shipping", "delivery", "transportation", "warehouse", "inventory", "freight", "distribution", "fulfillment"]
    },
    "Government Contractors & NGOs": {
        "use_cases": [
            {
                "name": "Grant Writing & Proposal Assistant",
                "description": "AI system that assists in writing grant proposals, RFP responses, and compliance documentation",
                "value_proposition": "Increases proposal win rates by 20-30%, reduces writing time by 60%",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["MongoDB", "PostgreSQL"],
                    "tools": ["LangChain", "Custom templates", "Compliance checker"],
                    "hosting": ["AWS GovCloud", "Azure Government"]
                },
                "monetization": {
                    "setup_cost": "$15K-$25K",
                    "ongoing_cost": "$1K-$2K/month",
                    "pricing_model": "$20K setup + $1.5K/month or success fee on won grants",
                    "roi_timeline": "6-12 months"
                }
            },
            {
                "name": "Program Monitoring & Evaluation System",
                "description": "AI tool that analyzes program data, tracks outcomes, and generates impact reports",
                "value_proposition": "Improves program effectiveness by 25%, streamlines reporting by 70%",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["PostgreSQL", "Elasticsearch"],
                    "tools": ["Python ML libraries", "Custom dashboards", "Data visualization"],
                    "hosting": ["AWS", "Azure"]
                },
                "monetization": {
                    "setup_cost": "$18K-$30K",
                    "ongoing_cost": "$1.2K-$2.5K/month",
                    "pricing_model": "$25K setup + $1.8K/month or per-program pricing",
                    "roi_timeline": "8-14 months"
                }
            },
            {
                "name": "Stakeholder Engagement & Communication Platform",
                "description": "AI system that manages stakeholder communications, feedback, and reporting",
                "value_proposition": "Improves stakeholder satisfaction by 35%, reduces communication overhead by 50%",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude Instant"],
                    "data_layer": ["MongoDB", "PostgreSQL"],
                    "tools": ["LangChain", "Custom portal", "Communication automation"],
                    "hosting": ["AWS", "Google Cloud"]
                },
                "monetization": {
                    "setup_cost": "$12K-$22K",
                    "ongoing_cost": "$1K-$1.8K/month",
                    "pricing_model": "$18K setup + $1.2K/month or per-stakeholder pricing",
                    "roi_timeline": "5-10 months"
                }
            }
        ],
        "keywords": ["government", "contractor", "ngo", "nonprofit", "grant", "proposal", "compliance", "program", "agency", "public sector"]
    },
    "Construction & Trade Businesses": {
        "use_cases": [
            {
                "name": "Estimating & Quoting Automation",
                "description": "AI system that generates accurate project estimates and quotes from specifications",
                "value_proposition": "Reduces estimating time by 70%, improves quote accuracy by 25%",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["MongoDB", "PostgreSQL"],
                    "tools": ["LangChain", "Custom estimation engine", "CAD integration"],
                    "hosting": ["AWS", "Azure"]
                },
                "monetization": {
                    "setup_cost": "$15K-$28K",
                    "ongoing_cost": "$1K-$2K/month",
                    "pricing_model": "$20K setup + $1.5K/month or per-quote fee",
                    "roi_timeline": "5-10 months"
                }
            },
            {
                "name": "Project Management & Scheduling Assistant",
                "description": "AI tool that optimizes project schedules, resource allocation, and task management",
                "value_proposition": "Reduces project delays by 30%, improves resource utilization by 25%",
                "tech_stack": {
                    "llms": ["GPT-4", "Custom ML models"],
                    "data_layer": ["PostgreSQL", "MongoDB"],
                    "tools": ["Python ML libraries", "Project management integration", "Custom dashboard"],
                    "hosting": ["AWS", "Google Cloud"]
                },
                "monetization": {
                    "setup_cost": "$18K-$30K",
                    "ongoing_cost": "$1.2K-$2.5K/month",
                    "pricing_model": "$25K setup + $1.8K/month or per-project pricing",
                    "roi_timeline": "6-12 months"
                }
            },
            {
                "name": "Safety Compliance & Documentation System",
                "description": "AI system that manages safety documentation, inspections, and compliance reporting",
                "value_proposition": "Reduces safety incidents by 40%, streamlines compliance by 60%",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["MongoDB", "PostgreSQL"],
                    "tools": ["LangChain", "Mobile app", "Document processing"],
                    "hosting": ["AWS", "Azure"]
                },
                "monetization": {
                    "setup_cost": "$15K-$25K",
                    "ongoing_cost": "$1K-$2K/month",
                    "pricing_model": "$20K setup + $1.5K/month or per-site pricing",
                    "roi_timeline": "5-9 months"
                }
            }
        ],
        "keywords": ["construction", "contractor", "builder", "trade", "project", "building", "renovation", "remodel", "estimate", "quote"]
    },
    "Intellectual Property & Patent Firms": {
        "use_cases": [
            {
                "name": "Patent Search & Analysis System",
                "description": "AI system that conducts comprehensive patent searches and analyzes patentability",
                "value_proposition": "Reduces search time by 80%, improves search quality and comprehensiveness",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["Elasticsearch", "PostgreSQL"],
                    "tools": ["LangChain", "LlamaIndex", "Custom search interface"],
                    "hosting": ["AWS", "Google Cloud"]
                },
                "monetization": {
                    "setup_cost": "$20K-$35K",
                    "ongoing_cost": "$1.5K-$3K/month",
                    "pricing_model": "$30K setup + $2K/month or per-search pricing",
                    "roi_timeline": "6-12 months"
                }
            },
            {
                "name": "Patent Drafting Assistant",
                "description": "AI tool that assists in drafting patent applications and responses to office actions",
                "value_proposition": "Reduces drafting time by 60%, improves consistency and quality",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["MongoDB", "PostgreSQL"],
                    "tools": ["LangChain", "Custom drafting interface", "Document automation"],
                    "hosting": ["AWS", "Azure"]
                },
                "monetization": {
                    "setup_cost": "$18K-$30K",
                    "ongoing_cost": "$1.2K-$2.5K/month",
                    "pricing_model": "$25K setup + $1.8K/month or per-application fee",
                    "roi_timeline": "5-10 months"
                }
            },
            {
                "name": "IP Portfolio Management & Strategy System",
                "description": "AI system that analyzes IP portfolios and provides strategic recommendations",
                "value_proposition": "Improves portfolio value by 20-30%, optimizes protection strategy",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["PostgreSQL", "Neo4j"],
                    "tools": ["LangChain", "Custom analytics", "Visualization tools"],
                    "hosting": ["AWS", "Google Cloud"]
                },
                "monetization": {
                    "setup_cost": "$20K-$35K",
                    "ongoing_cost": "$1.5K-$3K/month",
                    "pricing_model": "$30K setup + $2K/month or value-based pricing",
                    "roi_timeline": "8-14 months"
                }
            }
        ],
        "keywords": ["patent", "intellectual property", "ip", "trademark", "copyright", "legal", "invention", "innovation", "filing", "prosecution"]
    },
    "Architecture & Building Design": {
        "use_cases": [
            {
                "name": "Design Generation & Optimization",
                "description": "AI system that generates design options and optimizes for space, cost, and sustainability",
                "value_proposition": "Reduces design time by 50%, improves design quality and client satisfaction",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["MongoDB", "PostgreSQL"],
                    "tools": ["LangChain", "CAD integration", "3D visualization"],
                    "hosting": ["AWS", "Google Cloud"]
                },
                "monetization": {
                    "setup_cost": "$20K-$35K",
                    "ongoing_cost": "$1.5K-$3K/month",
                    "pricing_model": "$30K setup + $2K/month or per-project pricing",
                    "roi_timeline": "6-12 months"
                }
            },
            {
                "name": "Building Code & Compliance Checker",
                "description": "AI tool that verifies designs against building codes and regulations",
                "value_proposition": "Reduces compliance issues by 80%, accelerates approval processes",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["MongoDB", "PostgreSQL"],
                    "tools": ["LangChain", "CAD integration", "Compliance database"],
                    "hosting": ["AWS", "Azure"]
                },
                "monetization": {
                    "setup_cost": "$15K-$28K",
                    "ongoing_cost": "$1.2K-$2.5K/month",
                    "pricing_model": "$22K setup + $1.8K/month or per-check pricing",
                    "roi_timeline": "5-10 months"
                }
            },
            {
                "name": "Project Documentation & Specification Generator",
                "description": "AI system that generates comprehensive project documentation and specifications",
                "value_proposition": "Reduces documentation time by 70%, improves accuracy and completeness",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["MongoDB", "S3"],
                    "tools": ["LangChain", "Document automation", "BIM integration"],
                    "hosting": ["AWS", "Google Cloud"]
                },
                "monetization": {
                    "setup_cost": "$15K-$25K",
                    "ongoing_cost": "$1K-$2K/month",
                    "pricing_model": "$20K setup + $1.5K/month or per-document pricing",
                    "roi_timeline": "5-9 months"
                }
            }
        ],
        "keywords": ["architecture", "design", "building", "architect", "construction", "blueprint", "plan", "cad", "bim", "drawing"]
    },
    "Scientific Research & Labs": {
        "use_cases": [
            {
                "name": "Literature Review & Research Assistant",
                "description": "AI system that conducts literature reviews, summarizes findings, and identifies research gaps",
                "value_proposition": "Reduces research time by 70%, improves literature coverage and analysis",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["Elasticsearch", "PostgreSQL"],
                    "tools": ["LangChain", "LlamaIndex", "Custom research interface"],
                    "hosting": ["AWS", "Google Cloud"]
                },
                "monetization": {
                    "setup_cost": "$18K-$30K",
                    "ongoing_cost": "$1.5K-$3K/month",
                    "pricing_model": "$25K setup + $2K/month or per-research project",
                    "roi_timeline": "6-12 months"
                }
            },
            {
                "name": "Experiment Design & Analysis System",
                "description": "AI tool that assists in designing experiments and analyzing results",
                "value_proposition": "Improves experimental design quality by 30%, accelerates analysis by 60%",
                "tech_stack": {
                    "llms": ["GPT-4", "Custom ML models"],
                    "data_layer": ["PostgreSQL", "DuckDB"],
                    "tools": ["Python ML libraries", "Statistical analysis", "Custom interface"],
                    "hosting": ["AWS", "Google Cloud"]
                },
                "monetization": {
                    "setup_cost": "$20K-$35K",
                    "ongoing_cost": "$1.5K-$3K/month",
                    "pricing_model": "$30K setup + $2K/month or per-experiment pricing",
                    "roi_timeline": "8-14 months"
                }
            },
            {
                "name": "Grant Writing & Publication Assistant",
                "description": "AI system that assists in writing grant proposals and research publications",
                "value_proposition": "Increases grant success rates by 25%, reduces writing time by 50%",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["MongoDB", "PostgreSQL"],
                    "tools": ["LangChain", "Custom writing interface", "Citation management"],
                    "hosting": ["AWS", "Azure"]
                },
                "monetization": {
                    "setup_cost": "$15K-$25K",
                    "ongoing_cost": "$1K-$2K/month",
                    "pricing_model": "$20K setup + $1.5K/month or success-based pricing",
                    "roi_timeline": "5-10 months"
                }
            }
        ],
        "keywords": ["research", "science", "laboratory", "experiment", "scientific", "academic", "study", "data", "analysis", "publication"]
    }
}

# Fallback use case categories for when industry isn't detected
FALLBACK_USE_CASES = {
    "booking_scheduling": {
        "name": "Booking & Scheduling Automation",
        "use_cases": [
            {
                "name": "AI Appointment Scheduler",
                "description": "Intelligent scheduling system that optimizes appointments, reduces no-shows, and manages capacity",
                "value_proposition": "Reduces scheduling time by 80%, decreases no-shows by 40%",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude Instant"],
                    "data_layer": ["MongoDB", "Redis"],
                    "tools": ["LangChain", "Calendar API integration", "Custom booking interface"],
                    "hosting": ["AWS Lambda", "Vercel"]
                },
                "monetization": {
                    "setup_cost": "$8K-$15K",
                    "ongoing_cost": "$500-$1K/month",
                    "pricing_model": "$10K setup + $700/month or $2 per booking",
                    "roi_timeline": "3-6 months"
                }
            }
        ],
        "keywords": ["booking", "appointment", "schedule", "calendar", "reservation"]
    },
    "document_management": {
        "name": "Document Processing & Management",
        "use_cases": [
            {
                "name": "AI Document Processor",
                "description": "Intelligent system that extracts, categorizes, and summarizes information from documents",
                "value_proposition": "Reduces document processing time by 90%, improves data accuracy by 40%",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["MongoDB", "Pinecone"],
                    "tools": ["LangChain", "OCR integration", "Custom document interface"],
                    "hosting": ["AWS", "Google Cloud"]
                },
                "monetization": {
                    "setup_cost": "$12K-$20K",
                    "ongoing_cost": "$800-$1.5K/month",
                    "pricing_model": "$15K setup + $1K/month or per-document pricing",
                    "roi_timeline": "4-8 months"
                }
            }
        ],
        "keywords": ["document", "file", "paper", "scan", "pdf", "contract", "form"]
    },
    "customer_support": {
        "name": "Customer Support Automation",
        "use_cases": [
            {
                "name": "AI Support Assistant",
                "description": "Intelligent support system that handles inquiries, troubleshooting, and ticket management",
                "value_proposition": "Resolves 70% of inquiries without human intervention, reduces response time by 90%",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude Instant"],
                    "data_layer": ["MongoDB", "Pinecone"],
                    "tools": ["LangChain", "Helpdesk integration", "Custom chat interface"],
                    "hosting": ["AWS", "Vercel"]
                },
                "monetization": {
                    "setup_cost": "$10K-$18K",
                    "ongoing_cost": "$700-$1.2K/month",
                    "pricing_model": "$15K setup + $1K/month or per-ticket pricing",
                    "roi_timeline": "3-6 months"
                }
            }
        ],
        "keywords": ["support", "help", "ticket", "inquiry", "customer service", "assistance"]
    },
    "content_creation": {
        "name": "Content Creation & Marketing",
        "use_cases": [
            {
                "name": "AI Content Generator",
                "description": "Intelligent system that creates marketing content, social media posts, and email campaigns",
                "value_proposition": "Reduces content creation time by 80%, improves engagement by 30%",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["MongoDB", "Airtable"],
                    "tools": ["LangChain", "Marketing platform integrations", "Custom content interface"],
                    "hosting": ["AWS", "Vercel"]
                },
                "monetization": {
                    "setup_cost": "$8K-$15K",
                    "ongoing_cost": "$600-$1K/month",
                    "pricing_model": "$12K setup + $800/month or per-content piece pricing",
                    "roi_timeline": "3-6 months"
                }
            }
        ],
        "keywords": ["content", "marketing", "blog", "social media", "email", "campaign", "copy"]
    },
    "data_analysis": {
        "name": "Data Analysis & Business Intelligence",
        "use_cases": [
            {
                "name": "AI Business Analyst",
                "description": "Intelligent system that analyzes business data and provides actionable insights",
                "value_proposition": "Reduces analysis time by 70%, uncovers insights that drive 15-25% revenue growth",
                "tech_stack": {
                    "llms": ["GPT-4", "Claude 2"],
                    "data_layer": ["PostgreSQL", "DuckDB"],
                    "tools": ["LangChain", "Python ML libraries", "Custom dashboard"],
                    "hosting": ["AWS", "Google Cloud"]
                },
                "monetization": {
                    "setup_cost": "$15K-$25K",
                    "ongoing_cost": "$1K-$2K/month",
                    "pricing_model": "$20K setup + $1.5K/month or value-based pricing",
                    "roi_timeline": "5-9 months"
                }
            }
        ],
        "keywords": ["data", "analysis", "analytics", "dashboard", "report", "insight", "metrics"]
    }
}

@dataclass
class WebsiteData:
    url: str
    domain: str = ""
    html: str = ""
    text: str = ""
    title: str = ""
    meta_description: str = ""
    error: Optional[str] = None

@dataclass
class IndustryInfo:
    industry: str = "Unknown"
    sub_industry: str = "Unknown"
    confidence: float = 0.0
    related_industries: List[str] = field(default_factory=list)
    use_cases: List[Dict[str, Any]] = field(default_factory=list)

@dataclass
class FallbackUseCase:
    category: str = ""
    name: str = ""
    use_cases: List[Dict[str, Any]] = field(default_factory=list)

@dataclass
class TechStackRecommendation:
    llms: List[str] = field(default_factory=list)
    data_layer: List[str] = field(default_factory=list)
    tools: List[str] = field(default_factory=list)
    hosting: List[str] = field(default_factory=list)

@dataclass
class MonetizationModel:
    setup_cost: str = ""
    ongoing_cost: str = ""
    pricing_model: str = ""
    roi_timeline: str = ""

@dataclass
class AIIntegrationSuggestion:
    name: str
    description: str
    value_proposition: str
    tech_stack: TechStackRecommendation
    monetization: MonetizationModel
    implementation_steps: List[str] = field(default_factory=list)
    risks: List[Dict[str, str]] = field(default_factory=list)

@dataclass
class InsightResult:
    website_data: WebsiteData
    industry_info: IndustryInfo
    fallback_use_case: Optional[FallbackUseCase] = None
    ai_integration_suggestions: List[AIIntegrationSuggestion] = field(default_factory=list)
    scan_duration_ms: int = 0
    errors: List[Dict[str, str]] = field(default_factory=list)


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
            "model": "gpt-3.5-turbo",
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
        if "industry" in prompt.lower():
            return """
            {
                "industry": "E-Commerce",
                "sub_industry": "Retail",
                "confidence": 0.7,
                "related_industries": ["Technology", "Marketing"]
            }
            """
        
        if "integration" in prompt.lower() or "suggestion" in prompt.lower():
            return """
            {
                "name": "AI Product Recommendation Engine",
                "description": "Personalized product recommendations based on user behavior and preferences",
                "value_proposition": "Increases average order value by 15-25%, improves customer satisfaction",
                "tech_stack": {
                    "llms": ["GPT-4", "Custom ML models"],
                    "data_layer": ["MongoDB", "Redis"],
                    "tools": ["LangChain", "Custom recommendation engine"],
                    "hosting": ["AWS", "Google Cloud"]
                },
                "monetization": {
                    "setup_cost": "$10K-$18K",
                    "ongoing_cost": "$800-$1.5K/month",
                    "pricing_model": "$15K setup + $1K/month or 5% of incremental revenue",
                    "roi_timeline": "4-7 months"
                },
                "implementation_steps": [
                    "Data collection and preparation",
                    "Model training and tuning",
                    "Integration with e-commerce platform",
                    "A/B testing and optimization",
                    "Full deployment and monitoring"
                ],
                "risks": [
                    {
                        "risk": "Insufficient data for accurate recommendations",
                        "mitigation": "Start with rule-based recommendations while collecting data"
                    },
                    {
                        "risk": "Integration challenges with existing platform",
                        "mitigation": "Use platform-specific APIs and middleware if needed"
                    }
                ]
            }
            """
        
        return "Unable to generate a response due to service unavailability."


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
                
                html = await response.text()
                
                website_data.html = html
                
                # Parse domain
                parsed_url = urlparse(url)
                website_data.domain = parsed_url.netloc
                
                # Parse HTML with BeautifulSoup
                soup = BeautifulSoup(html, 'html.parser')
                
                # Extract basic information
                website_data.text = soup.get_text(separator=' ', strip=True)
                website_data.title = soup.title.string if soup.title else ""
                
                meta_desc_tag = soup.find('meta', attrs={'name': 'description'})
                if meta_desc_tag and 'content' in meta_desc_tag.attrs:
                    website_data.meta_description = meta_desc_tag['content']
            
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


class TrendEnrichmentClient:
    def __init__(self, config: ConfigManager):
        self.config = config
        
    async def get_trend_data(self, url: str) -> Dict[str, Any]:
        """Get trend data from existing JSON file"""
        logger.info(f"Getting trend data for {url}")
        
        # Extract domain name from URL for JSON filename
        parsed_url = urlparse(url)
        domain = parsed_url.netloc
        # Replace dots with underscores for filename
        domain_filename = domain.replace('.', '_')
        json_filename = f"{domain_filename}_trend_enrichment.json"
        
        logger.info(f"Looking for trend enrichment data in file: {json_filename}")
        
        try:
            # Try to load the JSON file
            with open(json_filename, 'r', encoding='utf-8') as f:
                result = json.load(f)
                logger.info(f"Successfully loaded trend data from {json_filename}")
                return result
        except FileNotFoundError:
            logger.warning(f"Trend enrichment file {json_filename} not found, using empty data")
            return {}
        except json.JSONDecodeError:
            logger.error(f"Error parsing trend enrichment file {json_filename}, using empty data")
            return {}
        except Exception as e:
            logger.error(f"Error loading trend enrichment data: {str(e)}, using empty data")
            return {}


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
        Focus on identifying if the website belongs to one of these specific industries:
        - Travel Agencies & Nomad Tools
        - Real Estate Agencies
        - Bookkeeping & Payroll Services
        - E-Commerce Stores
        - Law Firms
        - Accounting Firms
        - Medical Clinics & Private Practices
        - Membership Communities & Clubs
        - Hotels, Guesthouses & Airbnbs
        - Education Platforms & Online Courses
        - Logistics & Supply Chain Companies
        - Government Contractors & NGOs
        - Construction & Trade Businesses
        - Intellectual Property & Patent Firms
        - Architecture & Building Design
        - Scientific Research & Labs
        
        Website URL: {website_data.url}
        Title: {title}
        Meta Description: {meta_description}
        
        Content excerpt:
        {text[:2000]}
        
        Return ONLY a JSON object with this exact format:
        {{
            "industry": "The primary industry from the list above (or 'Other' if none match)",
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
            
            # Add use cases if industry is in our defined list
            if industry_info.industry in INDUSTRY_DEFINITIONS:
                industry_info.use_cases = INDUSTRY_DEFINITIONS[industry_info.industry]["use_cases"]
            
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
        meta_description = website_data.meta_description.lower() if website_data.meta_description else ""
        
        # Check against our industry definitions
        for industry, data in INDUSTRY_DEFINITIONS.items():
            keywords = data["keywords"]
            score = 0
            for keyword in keywords:
                score += text.count(keyword) * 1
                score += title.count(keyword) * 3
                score += meta_description.count(keyword) * 2
            
            if score >= 5:  # Arbitrary threshold
                industry_info = IndustryInfo(
                    industry=industry,
                    sub_industry="General",
                    confidence=0.6,
                    related_industries=[]
                )
                industry_info.use_cases = data["use_cases"]
                return industry_info
        
        # Default if no matches
        return IndustryInfo(
            industry="Other",
            sub_industry="General",
            confidence=0.3,
            related_industries=[]
        )


class FallbackUseCaseDetector:
    def __init__(self, config: ConfigManager, llm_client: LLMClient):
        self.config = config
        self.llm_client = llm_client
    
    async def detect_use_case(self, website_data: WebsiteData) -> FallbackUseCase:
        """Detect potential use cases when industry is unknown"""
        logger.info(f"Detecting fallback use cases for {website_data.url}")
        
        # Extract relevant text
        text = website_data.text.lower() if website_data.text else ""
        title = website_data.title.lower() if website_data.title else ""
        meta_description = website_data.meta_description.lower() if website_data.meta_description else ""
        
        # Check for keywords in each fallback category
        for category, data in FALLBACK_USE_CASES.items():
            keywords = data["keywords"]
            score = 0
            for keyword in keywords:
                score += text.count(keyword) * 1
                score += title.count(keyword) * 3
                score += meta_description.count(keyword) * 2
            
            if score >= 3:  # Arbitrary threshold
                return FallbackUseCase(
                    category=category,
                    name=data["name"],
                    use_cases=data["use_cases"]
                )
        
        # If no clear match, use LLM to suggest a use case
        return await self._suggest_use_case_with_llm(website_data)
    
    async def _suggest_use_case_with_llm(self, website_data: WebsiteData) -> FallbackUseCase:
        """Use LLM to suggest a use case based on website content"""
        text = website_data.text[:5000] if website_data.text else ""
        title = website_data.title
        meta_description = website_data.meta_description
        
        prompt = f"""
        Based on the following website content, determine the most suitable AI use case category from these options:
        - Booking & Scheduling Automation
        - Document Processing & Management
        - Customer Support Automation
        - Content Creation & Marketing
        - Data Analysis & Business Intelligence
        
        Website URL: {website_data.url}
        Title: {title}
        Meta Description: {meta_description}
        
        Content excerpt:
        {text[:2000]}
        
        Return ONLY a JSON object with this exact format:
        {{
            "category": "The category name from the list above",
            "justification": "Brief explanation of why this category fits"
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
            category = result.get("category", "").lower()
            
            # Map the category to our fallback use cases
            for key, data in FALLBACK_USE_CASES.items():
                if category.lower() in data["name"].lower():
                    return FallbackUseCase(
                        category=key,
                        name=data["name"],
                        use_cases=data["use_cases"]
                    )
            
            # Default to content creation if no match
            return FallbackUseCase(
                category="content_creation",
                name=FALLBACK_USE_CASES["content_creation"]["name"],
                use_cases=FALLBACK_USE_CASES["content_creation"]["use_cases"]
            )
            
        except Exception as e:
            logger.error(f"Error suggesting use case with LLM: {str(e)}")
            # Default fallback
            return FallbackUseCase(
                category="content_creation",
                name=FALLBACK_USE_CASES["content_creation"]["name"],
                use_cases=FALLBACK_USE_CASES["content_creation"]["use_cases"]
            )


class AIIntegrationSuggestionGenerator:
    def __init__(self, config: ConfigManager, llm_client: LLMClient):
        self.config = config
        self.llm_client = llm_client
    
    async def generate_suggestions(self, website_data: WebsiteData, industry_info: IndustryInfo, 
                                  fallback_use_case: Optional[FallbackUseCase] = None) -> List[AIIntegrationSuggestion]:
        """Generate AI integration suggestions based on industry or fallback use case"""
        logger.info(f"Generating AI integration suggestions for {website_data.url}")
        
        # If we have industry-specific use cases, use those
        if industry_info.industry != "Other" and industry_info.industry != "Unknown" and industry_info.use_cases:
            return await self._process_industry_use_cases(industry_info.use_cases)
        
        # Otherwise, use fallback use cases
        if fallback_use_case and fallback_use_case.use_cases:
            return await self._process_industry_use_cases(fallback_use_case.use_cases)
        
        # If all else fails, generate custom suggestions with LLM
        return await self._generate_custom_suggestions(website_data)
    
    async def _process_industry_use_cases(self, use_cases: List[Dict[str, Any]]) -> List[AIIntegrationSuggestion]:
        """Process predefined use cases into AIIntegrationSuggestion objects"""
        suggestions = []
        
        for use_case in use_cases:
            # Create tech stack recommendation
            tech_stack = TechStackRecommendation(
                llms=use_case.get("tech_stack", {}).get("llms", []),
                data_layer=use_case.get("tech_stack", {}).get("data_layer", []),
                tools=use_case.get("tech_stack", {}).get("tools", []),
                hosting=use_case.get("tech_stack", {}).get("hosting", [])
            )
            
            # Create monetization model
            monetization = MonetizationModel(
                setup_cost=use_case.get("monetization", {}).get("setup_cost", ""),
                ongoing_cost=use_case.get("monetization", {}).get("ongoing_cost", ""),
                pricing_model=use_case.get("monetization", {}).get("pricing_model", ""),
                roi_timeline=use_case.get("monetization", {}).get("roi_timeline", "")
            )
            
            # Generate implementation steps if not provided
            implementation_steps = []
            if "implementation_steps" not in use_case or not use_case["implementation_steps"]:
                implementation_steps = await self._generate_implementation_steps(use_case["name"], use_case["description"])
            else:
                implementation_steps = use_case.get("implementation_steps", [])
            
            # Generate risks if not provided
            risks = []
            if "risks" not in use_case or not use_case["risks"]:
                risks = await self._generate_risks(use_case["name"], use_case["description"])
            else:
                risks = use_case.get("risks", [])
            
            # Create suggestion
            suggestion = AIIntegrationSuggestion(
                name=use_case.get("name", ""),
                description=use_case.get("description", ""),
                value_proposition=use_case.get("value_proposition", ""),
                tech_stack=tech_stack,
                monetization=monetization,
                implementation_steps=implementation_steps,
                risks=risks
            )
            
            suggestions.append(suggestion)
        
        return suggestions
    
    async def _generate_implementation_steps(self, name: str, description: str) -> List[str]:
        """Generate implementation steps for a use case"""
        prompt = f"""
        Generate 5-7 implementation steps for this AI integration:
        
        Name: {name}
        Description: {description}
        
        Return ONLY a JSON array of implementation steps, like this:
        ["Step 1", "Step 2", "Step 3", "Step 4", "Step 5"]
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
            return result
        except Exception as e:
            logger.error(f"Error generating implementation steps: {str(e)}")
            return [
                "Requirements gathering and analysis",
                "System design and architecture",
                "Development and integration",
                "Testing and quality assurance",
                "Deployment and user training"
            ]
    
    async def _generate_risks(self, name: str, description: str) -> List[Dict[str, str]]:
        """Generate risks and mitigations for a use case"""
        prompt = f"""
        Generate 2-3 potential risks and their mitigations for this AI integration:
        
        Name: {name}
        Description: {description}
        
        Return ONLY a JSON array of risks and mitigations, like this:
        [
            {{
                "risk": "Risk description",
                "mitigation": "Mitigation strategy"
            }},
            {{
                "risk": "Another risk",
                "mitigation": "Another mitigation"
            }}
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
            return result
        except Exception as e:
            logger.error(f"Error generating risks: {str(e)}")
            return [
                {
                    "risk": "Implementation complexity may exceed estimates",
                    "mitigation": "Start with a pilot project to validate approach"
                },
                {
                    "risk": "User adoption may be lower than expected",
                    "mitigation": "Implement gradual rollout with user feedback loops"
                }
            ]
    
    async def _generate_custom_suggestions(self, website_data: WebsiteData) -> List[AIIntegrationSuggestion]:
        """Generate custom AI integration suggestions using LLM"""
        text = website_data.text[:5000] if website_data.text else ""
        title = website_data.title
        meta_description = website_data.meta_description
        
        prompt = f"""
        Based on the following website content, generate 2 AI integration suggestions that would provide business value.
        
        Website URL: {website_data.url}
        Title: {title}
        Meta Description: {meta_description}
        
        Content excerpt:
        {text[:2000]}
        
        For each suggestion, include:
        1. Name and description
        2. Value proposition with specific metrics
        3. Complete tech stack (LLMs, data layer, tools, hosting)
        4. Monetization model with setup costs, ongoing costs, pricing model, and ROI timeline
        5. Implementation steps
        6. Risks and mitigations
        
        Return ONLY a JSON array with this exact format:
        [
            {{
                "name": "Suggestion name",
                "description": "Detailed description",
                "value_proposition": "Value with metrics",
                "tech_stack": {{
                    "llms": ["LLM1", "LLM2"],
                    "data_layer": ["Data1", "Data2"],
                    "tools": ["Tool1", "Tool2"],
                    "hosting": ["Host1", "Host2"]
                }},
                "monetization": {{
                    "setup_cost": "$XK-$YK",
                    "ongoing_cost": "$A-$B/month",
                    "pricing_model": "Pricing structure",
                    "roi_timeline": "X-Y months"
                }},
                "implementation_steps": ["Step1", "Step2", "Step3", "Step4", "Step5"],
                "risks": [
                    {{
                        "risk": "Risk description",
                        "mitigation": "Mitigation strategy"
                    }},
                    {{
                        "risk": "Another risk",
                        "mitigation": "Another mitigation"
                    }}
                ]
            }},
            {{
                "name": "Second suggestion",
                ...
            }}
        ]
        """
        
        try:
            llm_response = await self.llm_client.ask(prompt, max_tokens=2000)
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', llm_response, re.DOTALL)
            if json_match:
                llm_response = json_match.group(1)
            
            # Clean up any non-JSON text
            llm_response = re.sub(r'^[^[]*', '', llm_response)
            llm_response = re.sub(r'[^\]]*$', '', llm_response)
            
            result = json.loads(llm_response)
            
            suggestions = []
            for item in result:
                # Create tech stack recommendation
                tech_stack = TechStackRecommendation(
                    llms=item.get("tech_stack", {}).get("llms", []),
                    data_layer=item.get("tech_stack", {}).get("data_layer", []),
                    tools=item.get("tech_stack", {}).get("tools", []),
                    hosting=item.get("tech_stack", {}).get("hosting", [])
                )
                
                # Create monetization model
                monetization = MonetizationModel(
                    setup_cost=item.get("monetization", {}).get("setup_cost", ""),
                    ongoing_cost=item.get("monetization", {}).get("ongoing_cost", ""),
                    pricing_model=item.get("monetization", {}).get("pricing_model", ""),
                    roi_timeline=item.get("monetization", {}).get("roi_timeline", "")
                )
                
                # Create suggestion
                suggestion = AIIntegrationSuggestion(
                    name=item.get("name", ""),
                    description=item.get("description", ""),
                    value_proposition=item.get("value_proposition", ""),
                    tech_stack=tech_stack,
                    monetization=monetization,
                    implementation_steps=item.get("implementation_steps", []),
                    risks=item.get("risks", [])
                )
                
                suggestions.append(suggestion)
            
            return suggestions
            
        except Exception as e:
            logger.error(f"Error generating custom suggestions: {str(e)}")
            # Return a default suggestion
            tech_stack = TechStackRecommendation(
                llms=["GPT-4", "Claude 2"],
                data_layer=["MongoDB", "Pinecone"],
                tools=["LangChain", "Streamlit"],
                hosting=["AWS", "Vercel"]
            )
            
            monetization = MonetizationModel(
                setup_cost="$10K-$18K",
                ongoing_cost="$800-$1.5K/month",
                pricing_model="$15K setup + $1K/month or usage-based pricing",
                roi_timeline="4-7 months"
            )
            
            return [AIIntegrationSuggestion(
                name="AI Content & Engagement Assistant",
                description="Intelligent system that creates personalized content and improves user engagement",
                value_proposition="Reduces content creation time by 80%, increases engagement by 25-40%",
                tech_stack=tech_stack,
                monetization=monetization,
                implementation_steps=[
                    "Requirements gathering and analysis",
                    "System design and architecture",
                    "Development and integration",
                    "Testing and quality assurance",
                    "Deployment and user training"
                ],
                risks=[
                    {
                        "risk": "Implementation complexity may exceed estimates",
                        "mitigation": "Start with a pilot project to validate approach"
                    },
                    {
                        "risk": "User adoption may be lower than expected",
                        "mitigation": "Implement gradual rollout with user feedback loops"
                    }
                ]
            )]


class AIGrowthInsightsBot:
    def __init__(self):
        self.config = ConfigManager()
        self.llm_client = LLMClient(self.config)
        self.website_crawler = WebsiteCrawler(self.config)
        self.trend_enrichment_client = TrendEnrichmentClient(self.config)
        self.industry_detector = IndustryDetector(self.config, self.llm_client)
        self.fallback_use_case_detector = FallbackUseCaseDetector(self.config, self.llm_client)
        self.suggestion_generator = AIIntegrationSuggestionGenerator(self.config, self.llm_client)
    
    async def initialize(self):
        """Initialize all clients"""
        await self.llm_client.initialize()
        await self.website_crawler.initialize()
    
    async def close(self):
        """Close all clients"""
        try:
            await self.llm_client.close()
            await self.website_crawler.close()
        except Exception as e:
            logger.error(f"Error closing clients: {str(e)}")
    
    async def analyze(self, url: str) -> InsightResult:
        """Analyze a website and generate AI growth insights"""
        start_time = time.time()
        logger.info(f"Starting analysis for {url}")
        
        # Initialize clients
        await self.initialize()
        
        try:
            # Step 1: Crawl website
            website_data = await self.website_crawler.crawl(url)
            if website_data.error:
                logger.error(f"Error crawling website: {website_data.error}")
            
            # Step 2: Get trend data from existing JSON file
            trend_data = await self.trend_enrichment_client.get_trend_data(url)
            
            # Step 3: Detect industry
            industry_info = await self.industry_detector.detect_industry(website_data)
            
            # Step 4: If industry is unknown, detect fallback use case
            fallback_use_case = None
            if industry_info.industry in ["Other", "Unknown"]:
                fallback_use_case = await self.fallback_use_case_detector.detect_use_case(website_data)
            
            # Step 5: Generate AI integration suggestions
            ai_integration_suggestions = await self.suggestion_generator.generate_suggestions(
                website_data, industry_info, fallback_use_case
            )
            
            # Calculate scan duration
            scan_duration_ms = int((time.time() - start_time) * 1000)
            
            # Create insight result
            insight_result = InsightResult(
                website_data=website_data,
                industry_info=industry_info,
                fallback_use_case=fallback_use_case,
                ai_integration_suggestions=ai_integration_suggestions,
                scan_duration_ms=scan_duration_ms
            )
            
            logger.info(f"Analysis completed for {url} in {scan_duration_ms/1000:.2f} seconds")
            return insight_result
            
        except Exception as e:
            logger.error(f"Error during analysis: {str(e)}", exc_info=True)
            
            # Create minimal insight result with error
            return InsightResult(
                website_data=WebsiteData(url=url, error=str(e)),
                industry_info=IndustryInfo(),
                errors=[{"component": "analysis", "message": str(e)}],
                scan_duration_ms=int((time.time() - start_time) * 1000)
            )
        finally:
            # Close all clients
            await self.close()
    
    def format_output(self, insight_result: InsightResult) -> str:
        """Format insight result as human-readable output"""
        output = []
        
        # Format header
        output.append("=" * 80)
        output.append(f"AI GROWTH INSIGHTS: {insight_result.website_data.url}")
        output.append(f"Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        output.append("=" * 80)
        output.append("")
        
        # Format overview
        output.append("OVERVIEW")
        output.append("-" * 80)
        output.append(f"Website: {insight_result.website_data.url}")
        
        if insight_result.industry_info.industry not in ["Other", "Unknown"]:
            output.append(f"Industry: {insight_result.industry_info.industry}")
            output.append(f"Sub-industry: {insight_result.industry_info.sub_industry}")
            output.append(f"Confidence: {insight_result.industry_info.confidence:.0%}")
        elif insight_result.fallback_use_case:
            output.append(f"Use Case Category: {insight_result.fallback_use_case.name}")
        else:
            output.append("Industry: Not detected")
        
        output.append(f"Analysis Duration: {insight_result.scan_duration_ms/1000:.2f} seconds")
        output.append("")
        
        if insight_result.website_data.error:
            output.append(f"ERROR: {insight_result.website_data.error}")
            output.append("")
        
        # Format AI integration suggestions
        output.append("AI INTEGRATION SUGGESTIONS")
        output.append("-" * 80)
        
        if insight_result.ai_integration_suggestions:
            for i, suggestion in enumerate(insight_result.ai_integration_suggestions, 1):
                output.append(f"SUGGESTION {i}: {suggestion.name}")
                output.append("")
                output.append(f"Description: {suggestion.description}")
                output.append("")
                output.append(f"Value Proposition: {suggestion.value_proposition}")
                output.append("")
                
                # Tech Stack
                output.append("Tech Stack:")
                output.append(f"  • LLMs: {', '.join(suggestion.tech_stack.llms)}")
                output.append(f"  • Data Layer: {', '.join(suggestion.tech_stack.data_layer)}")
                output.append(f"  • Tools: {', '.join(suggestion.tech_stack.tools)}")
                output.append(f"  • Hosting: {', '.join(suggestion.tech_stack.hosting)}")
                output.append("")
                
                # Monetization
                output.append("Monetization:")
                output.append(f"  • Setup Cost: {suggestion.monetization.setup_cost}")
                output.append(f"  • Ongoing Cost: {suggestion.monetization.ongoing_cost}")
                output.append(f"  • Pricing Model: {suggestion.monetization.pricing_model}")
                output.append(f"  • ROI Timeline: {suggestion.monetization.roi_timeline}")
                output.append("")
                
                # Implementation Steps
                output.append("Implementation Steps:")
                for j, step in enumerate(suggestion.implementation_steps, 1):
                    output.append(f"  {j}. {step}")
                output.append("")
                
                # Risks
                output.append("Risks & Mitigations:")
                for risk in suggestion.risks:
                    output.append(f"  • Risk: {risk.get('risk', '')}")
                    output.append(f"    Mitigation: {risk.get('mitigation', '')}")
                
                # Add separator between suggestions
                if i < len(insight_result.ai_integration_suggestions):
                    output.append("")
                    output.append("-" * 40)
                    output.append("")
        else:
            output.append("No AI integration suggestions available.")
        
        output.append("")
        
        # Format footer
        output.append("=" * 80)
        output.append("End of AI Growth Insights")
        output.append("=" * 80)
        
        return "\n".join(output)
    
    def to_json(self, insight_result: InsightResult) -> Dict[str, Any]:
        """Convert insight result to JSON-serializable dictionary"""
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
        
        # Convert the insight result to a dictionary
        result_dict = dataclass_to_dict(insight_result)
        
        # Add metadata
        result_dict["metadata"] = {
            "generated_at": datetime.now().isoformat(),
            "version": "1.0.0",
            "generator": "AI Growth Insights Bot"
        }
        
        return result_dict
    
    def save_json_output(self, insight_result: InsightResult) -> str:
        """Save insight result as JSON file using the domain-based naming convention"""
        # Convert to JSON-serializable dictionary
        result_dict = self.to_json(insight_result)
        
        # Create filename based on domain
        parsed_url = urlparse(insight_result.website_data.url)
        domain = parsed_url.netloc
        # Replace dots with underscores for filename
        domain_filename = domain.replace('.', '_')
        output_path = f"{domain_filename}_ai_growth_insights_bot.json"
        
        try:
            # Save to file
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(result_dict, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Saved JSON output to {output_path}")
            return output_path
        except Exception as e:
            logger.error(f"Error saving JSON output: {str(e)}")
            return ""


def is_running_in_event_loop():
    """Check if code is running in an existing event loop"""
    try:
        return asyncio.get_running_loop() is not None
    except RuntimeError:
        return False


async def async_main(url, verbose=False):
    """Async main function to run the AI Growth Insights Bot"""
    # Configure logging
    if verbose:
        console_handler.setLevel(logging.DEBUG)
        logger.setLevel(logging.DEBUG)
    
    # Validate URL
    if not url.startswith(('http://', 'https://')):
        url = 'https://' + url
    
    try:
        # Create and run bot
        bot = AIGrowthInsightsBot()
        
        logger.info(f"Starting AI Growth Insights analysis for {url}")
        
        # Run analysis
        insight_result = await bot.analyze(url)
        
        # Always save JSON output
        json_output_path = bot.save_json_output(insight_result)
        
        # Format human-readable output
        output = bot.format_output(insight_result)
        
        # Print output
        print(output)
        
        if json_output_path:
            print(f"\nJSON data saved to {json_output_path}")
        
        # Print summary to stderr for logging
        print(f"\nAnalysis completed in {insight_result.scan_duration_ms/1000:.2f} seconds", file=sys.stderr)
        print(f"Generated {len(insight_result.ai_integration_suggestions)} AI integration suggestions", file=sys.stderr)
        
        return 0
    
    except KeyboardInterrupt:
        logger.info("Analysis interrupted by user")
        return 1
    except Exception as e:
        logger.error(f"Error during analysis: {str(e)}", exc_info=True)
        print(f"Error during analysis: {str(e)}", file=sys.stderr)
        return 1


def main():
    """Main function to run the AI Growth Insights Bot"""
    parser = argparse.ArgumentParser(description="AI Growth Insights Bot")
    parser.add_argument("url", help="Website URL to analyze")
    parser.add_argument("--verbose", "-v", action="store_true", help="Enable verbose logging")
    
    args = parser.parse_args()
    
    # Run the async main function
    if is_running_in_event_loop():
        # We're already in an event loop
        loop = asyncio.get_event_loop()
        return loop.run_until_complete(async_main(args.url, args.verbose))
    else:
        # No event loop running, create a new one
        try:
            return asyncio.run(async_main(args.url, args.verbose))
        except RuntimeError as e:
            if "asyncio.run() cannot be called from a running event loop" in str(e):
                # Fallback for nested event loop situations
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                try:
                    return loop.run_until_complete(async_main(args.url, args.verbose))
                finally:
                    loop.close()
            else:
                raise


if __name__ == "__main__":
    sys.exit(main())
