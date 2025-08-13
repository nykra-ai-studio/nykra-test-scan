#!/usr/bin/env python3

import os
import sys
import json
import time
import asyncio
import argparse
import logging
import re
import random
import hashlib
import urllib.parse
import traceback
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple, Union, Set

# API and HTTP libraries
import aiohttp
import requests
from bs4 import BeautifulSoup
import feedparser

# Data processing
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import DBSCAN
from collections import Counter, defaultdict

# LLM and AI services
import openai
try:
    import anthropic
except ImportError:
    anthropic = None

try:
    import google.generativeai as genai
except ImportError:
    genai = None

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# Google services
try:
    from pytrends.request import TrendReq
except ImportError:
    TrendReq = None

# Reddit
try:
    import praw
except ImportError:
    praw = None

try:
    from praw import PushshiftAPI
except ImportError:
    PushshiftAPI = None

# Image and color analysis
try:
    from PIL import Image
    import io
    from colorthief import ColorThief
except ImportError:
    Image = None
    ColorThief = None

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    stream=sys.stderr
)
logger = logging.getLogger('trend_enrichment')

# Global constants for timeouts
DEFAULT_LLM_TIMEOUT = 60  # seconds
DEFAULT_API_TIMEOUT = 30  # seconds
DEFAULT_ANALYZER_TIMEOUT = 120  # seconds
MAX_RETRIES = 3
BACKOFF_FACTOR = 2

# LLM model constants
OPENAI_MODEL = "gpt-3.5-turbo"
CLAUDE_MODEL = "claude-3.5-haiku"
GEMINI_MODEL = "gemini-pro"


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


class APIHub:
    def __init__(self, config: ConfigManager):
        self.config = config
        self.session = None
        self.openai_client = None
        self.anthropic_client = None
        self.gemini_client = None
        self.google_trends_client = None
        self.reddit_client = None
        self.pushshift_client = None
        self.news_api_key = config.get("NEWSAPI_KEY")
        self.serpapi_key = config.get("SERPAPI_KEY")
        self.semrush_key = config.get("SEMRUSH_KEY")
        self.moz_key = config.get("MOZ_KEY")
        self.twitter_bearer_token = config.get("TWITTER_BEARER_TOKEN")
        self.twitter_api_key = config.get("TWITTER_API_KEY")
        self.twitter_api_secret = config.get("TWITTER_API_SECRET")
        self.youtube_api_key = config.get("YOUTUBE_API_KEY")
        self.bing_search_key = config.get("BING_SEARCH_KEY")
        self.perplexity_api_key = config.get("PERPLEXITY_API_KEY")
        self.google_fonts_key = config.get("GOOGLE_FONTS_KEY")
        self.google_trends_retries = 3
        self.google_trends_backoff_factor = 2
        self.llm_timeout = config.get("LLM_TIMEOUT", DEFAULT_LLM_TIMEOUT)
        self.api_timeout = config.get("API_TIMEOUT", DEFAULT_API_TIMEOUT)
        
    async def initialize(self):
        timeout = aiohttp.ClientTimeout(total=self.api_timeout)
        self.session = aiohttp.ClientSession(timeout=timeout)
        
        # Initialize OpenAI
        openai_key = self.config.get("OPENAI_API_KEY")
        if openai_key:
            try:
                openai.api_key = openai_key
                self.openai_client = openai
                logger.info("OpenAI client initialized")
            except Exception as e:
                logger.warning(f"Failed to initialize OpenAI client: {str(e)}")
        
        # Initialize Anthropic
        anthropic_key = self.config.get("ANTHROPIC_API_KEY") or self.config.get("CLAUDE_API_KEY")
        if anthropic and anthropic_key:
            try:
                self.anthropic_client = anthropic.Anthropic(api_key=anthropic_key)
                logger.info("Anthropic client initialized")
            except Exception as e:
                logger.warning(f"Failed to initialize Anthropic client: {str(e)}")
        
        # Initialize Gemini
        gemini_key = self.config.get("GEMINI_API_KEY") or self.config.get("GOOGLE_API_KEY")
        if genai and gemini_key:
            try:
                genai.configure(api_key=gemini_key)
                self.gemini_client = genai
                logger.info("Gemini client initialized")
            except Exception as e:
                logger.warning(f"Failed to initialize Gemini client: {str(e)}")
        
        # Initialize Google Trends
        if TrendReq:
            try:
                # Use a session with timeout
                self.google_trends_client = TrendReq(hl='en-US', tz=360, timeout=(5, 15))
                logger.info("Google Trends client initialized")
            except Exception as e:
                logger.warning(f"Failed to initialize Google Trends client: {str(e)}")
        
        # Initialize Reddit
        reddit_client_id = self.config.get("REDDIT_CLIENT_ID")
        reddit_client_secret = self.config.get("REDDIT_CLIENT_SECRET")
        if praw and reddit_client_id and reddit_client_secret:
            try:
                self.reddit_client = praw.Reddit(
                    client_id=reddit_client_id,
                    client_secret=reddit_client_secret,
                    user_agent="trend_enrichment/1.0"
                )
                logger.info("Reddit client initialized")
            except Exception as e:
                logger.warning(f"Failed to initialize Reddit client: {str(e)}")
        
        # Initialize Pushshift
        if PushshiftAPI:
            try:
                self.pushshift_client = PushshiftAPI()
                logger.info("Pushshift client initialized")
            except Exception as e:
                logger.warning(f"Failed to initialize Pushshift client: {str(e)}")
    
    async def close(self):
        if self.session:
            await self.session.close()
            logger.info("API session closed")
    
    async def ask_llm(self, prompt: str, model: str = OPENAI_MODEL, max_tokens: int = 1000, timeout: int = None) -> str:
        """
        Ask an LLM with timeout protection
        """
        if timeout is None:
            timeout = self.llm_timeout
        
        logger.info(f"Making LLM request with model {model} (timeout: {timeout}s)")
        start_time = time.time()
        
        # Try OpenAI first
        if self.openai_client and (model == OPENAI_MODEL or model.startswith("gpt")):
            try:
                response = await asyncio.wait_for(
                    self._ask_openai(prompt, OPENAI_MODEL, max_tokens),
                    timeout=timeout
                )
                logger.info(f"OpenAI request completed in {time.time() - start_time:.2f}s")
                return response
            except asyncio.TimeoutError:
                logger.warning(f"OpenAI request timed out after {timeout}s")
                # Fall back to next option
            except Exception as e:
                logger.warning(f"OpenAI request failed: {str(e)}")
                # Fall back to next option
        
        # Try Anthropic Claude
        if self.anthropic_client:
            try:
                response = await asyncio.wait_for(
                    self._ask_anthropic(prompt, max_tokens),
                    timeout=timeout
                )
                logger.info(f"Anthropic request completed in {time.time() - start_time:.2f}s")
                return response
            except asyncio.TimeoutError:
                logger.warning(f"Anthropic request timed out after {timeout}s")
            except Exception as e:
                logger.warning(f"Anthropic request failed: {str(e)}")
        
        # Try Gemini if available
        if self.gemini_client:
            try:
                response = await asyncio.wait_for(
                    self._ask_gemini(prompt, max_tokens),
                    timeout=timeout
                )
                logger.info(f"Gemini request completed in {time.time() - start_time:.2f}s")
                return response
            except asyncio.TimeoutError:
                logger.warning(f"Gemini request timed out after {timeout}s")
            except Exception as e:
                logger.warning(f"Gemini request failed: {str(e)}")
        
        # Try Perplexity API if available
        if self.perplexity_api_key:
            try:
                response = await asyncio.wait_for(
                    self._ask_perplexity(prompt, max_tokens),
                    timeout=timeout
                )
                logger.info(f"Perplexity request completed in {time.time() - start_time:.2f}s")
                return response
            except asyncio.TimeoutError:
                logger.warning(f"Perplexity request timed out after {timeout}s")
            except Exception as e:
                logger.warning(f"Perplexity request failed: {str(e)}")
        
        # Last resort: Generate a simple response based on keywords
        logger.warning("All LLM options failed or timed out, using fallback text generation")
        return self._fallback_text_generation(prompt)
    
    async def _ask_openai(self, prompt: str, model: str = OPENAI_MODEL, max_tokens: int = 1000) -> str:
        try:
            response = await asyncio.to_thread(
                openai.ChatCompletion.create,
                model=model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=max_tokens,
                request_timeout=self.llm_timeout  # Add timeout to OpenAI request
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            # If primary model fails, try fallback
            if model != "gpt-3.5-turbo":
                logger.warning(f"{model} request failed: {str(e)}. Trying gpt-3.5-turbo...")
                return await self._ask_openai(prompt, "gpt-3.5-turbo", max_tokens)
            raise
    
    async def _ask_anthropic(self, prompt: str, max_tokens: int = 1000) -> str:
        response = await asyncio.to_thread(
            self.anthropic_client.completions.create,
            prompt=f"\n\nHuman: {prompt}\n\nAssistant:",
            model=CLAUDE_MODEL,
            max_tokens_to_sample=max_tokens,
            timeout=self.llm_timeout  # Add timeout to Anthropic request
        )
        return response.completion.strip()
    
    async def _ask_gemini(self, prompt: str, max_tokens: int = 1000) -> str:
        model = self.gemini_client.GenerativeModel(GEMINI_MODEL)
        response = await asyncio.to_thread(
            model.generate_content,
            prompt,
            generation_config={"max_output_tokens": max_tokens}
        )
        return response.text
    
    async def _ask_perplexity(self, prompt: str, max_tokens: int = 1000) -> str:
        headers = {
            "Authorization": f"Bearer {self.perplexity_api_key}",
            "Content-Type": "application/json"
        }
        data = {
            "model": "sonar-medium-online",
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens
        }
        
        async with self.session.post(
            "https://api.perplexity.ai/chat/completions",
            headers=headers,
            json=data,
            timeout=aiohttp.ClientTimeout(total=self.llm_timeout)
        ) as response:
            if response.status == 200:
                result = await response.json()
                return result["choices"][0]["message"]["content"]
            else:
                error_text = await response.text()
                raise Exception(f"Perplexity API error: {response.status} - {error_text}")
    
    def _fallback_text_generation(self, prompt: str) -> str:
        # Extract key terms from the prompt
        words = re.findall(r'\b\w+\b', prompt.lower())
        common_words = set(['the', 'and', 'or', 'in', 'on', 'at', 'to', 'a', 'an', 'for', 'with', 'by'])
        keywords = [w for w in words if w not in common_words and len(w) > 3]
        
        # Generate a simple response based on keywords
        if 'industry' in prompt.lower():
            return "Based on the website content, this appears to be in the technology industry, specifically in the software-as-a-service (SaaS) sector. The confidence level is moderate."
        
        if 'trends' in prompt.lower():
            return "Current trends include increased focus on user experience, sustainability initiatives, and data-driven decision making. Mobile optimization and social media integration are also important factors."
        
        return "Based on analysis of the available data, there are several opportunities for improvement in content strategy, user experience, and market positioning."
    
    async def get_embeddings(self, text: str, timeout: int = None) -> List[float]:
        if timeout is None:
            timeout = self.api_timeout
            
        if self.openai_client:
            try:
                response = await asyncio.wait_for(
                    asyncio.to_thread(
                        openai.Embedding.create,
                        input=text,
                        model="text-embedding-ada-002"
                    ),
                    timeout=timeout
                )
                return response["data"][0]["embedding"]
            except asyncio.TimeoutError:
                logger.warning(f"OpenAI embeddings timed out after {timeout}s")
            except Exception as e:
                logger.warning(f"OpenAI embeddings failed: {str(e)}")
        
        # Fallback: create a simple hash-based pseudo-embedding
        return self._fallback_embedding(text)
    
    def _fallback_embedding(self, text: str, dim: int = 1536) -> List[float]:
        # Create a deterministic but distributed embedding from text hash
        text_bytes = text.encode('utf-8')
        hash_obj = hashlib.sha256(text_bytes)
        seed = int.from_bytes(hash_obj.digest()[:4], byteorder='big')
        np.random.seed(seed)
        return list(np.random.normal(0, 0.1, dim))
    
    async def search_news(self, query: str, days: int = 30, timeout: int = None) -> List[Dict[str, Any]]:
        if timeout is None:
            timeout = self.api_timeout
            
        results = []
        
        # Try NewsAPI first
        if self.news_api_key:
            try:
                from_date = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
                url = f"https://newsapi.org/v2/everything?q={urllib.parse.quote(query)}&from={from_date}&sortBy=relevancy&apiKey={self.news_api_key}"
                
                async with self.session.get(url, timeout=aiohttp.ClientTimeout(total=timeout)) as response:
                    if response.status == 200:
                        data = await response.json()
                        if data.get("status") == "ok" and data.get("articles"):
                            for article in data["articles"][:10]:  # Limit to 10 articles
                                results.append({
                                    "title": article.get("title", ""),
                                    "source": article.get("source", {}).get("name", "Unknown"),
                                    "url": article.get("url", ""),
                                    "published_at": article.get("publishedAt", ""),
                                    "description": article.get("description", "")
                                })
                            return results
            except asyncio.TimeoutError:
                logger.warning(f"NewsAPI request timed out after {timeout}s")
            except Exception as e:
                logger.warning(f"NewsAPI request failed: {str(e)}")
        
        # Fallback to Bing News Search if available
        if self.bing_search_key:
            try:
                headers = {"Ocp-Apim-Subscription-Key": self.bing_search_key}
                url = f"https://api.bing.microsoft.com/v7.0/news/search?q={urllib.parse.quote(query)}&count=10"
                
                async with self.session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=timeout)) as response:
                    if response.status == 200:
                        data = await response.json()
                        if data.get("value"):
                            for article in data["value"]:
                                results.append({
                                    "title": article.get("name", ""),
                                    "source": article.get("provider", [{}])[0].get("name", "Unknown"),
                                    "url": article.get("url", ""),
                                    "published_at": article.get("datePublished", ""),
                                    "description": article.get("description", "")
                                })
                            return results
            except asyncio.TimeoutError:
                logger.warning(f"Bing News Search request timed out after {timeout}s")
            except Exception as e:
                logger.warning(f"Bing News Search request failed: {str(e)}")
        
        # Last resort: Try to scrape Google News
        try:
            url = f"https://news.google.com/rss/search?q={urllib.parse.quote(query)}"
            feed = await asyncio.wait_for(
                asyncio.to_thread(feedparser.parse, url),
                timeout=timeout
            )
            
            for entry in feed.entries[:10]:
                results.append({
                    "title": entry.get("title", ""),
                    "source": entry.get("source", {}).get("title", "Google News"),
                    "url": entry.get("link", ""),
                    "published_at": entry.get("published", ""),
                    "description": entry.get("summary", "")
                })
            
            return results
        except asyncio.TimeoutError:
            logger.warning(f"Google News scraping timed out after {timeout}s")
        except Exception as e:
            logger.warning(f"Google News scraping failed: {str(e)}")
        
        return results
    
    async def search_reddit(self, query: str, subreddits: Optional[List[str]] = None, limit: int = 10, timeout: int = None) -> List[Dict[str, Any]]:
        if timeout is None:
            timeout = self.api_timeout
            
        results = []
        
        # Try PRAW first if available
        if self.reddit_client:
            try:
                if subreddits:
                    subreddit = self.reddit_client.subreddit('+'.join(subreddits))
                else:
                    subreddit = self.reddit_client.subreddit('all')
                
                search_results = await asyncio.wait_for(
                    asyncio.to_thread(
                        lambda: list(subreddit.search(query, limit=limit, sort='relevance', time_filter='month'))
                    ),
                    timeout=timeout
                )
                
                for post in search_results:
                    results.append({
                        "title": post.title,
                        "subreddit": post.subreddit.display_name,
                        "url": f"https://www.reddit.com{post.permalink}",
                        "score": post.score,
                        "created_utc": post.created_utc,
                        "num_comments": post.num_comments,
                        "selftext": post.selftext[:500] if hasattr(post, 'selftext') else ""
                    })
                
                return results
            except asyncio.TimeoutError:
                logger.warning(f"Reddit PRAW search timed out after {timeout}s")
            except Exception as e:
                logger.warning(f"Reddit PRAW search failed: {str(e)}")
        
        # Try Pushshift API as fallback
        if self.pushshift_client:
            try:
                query_params = {
                    'q': query,
                    'limit': limit,
                    'sort': 'score',
                    'sort_type': 'desc'
                }
                
                if subreddits:
                    query_params['subreddit'] = subreddits
                
                search_results = await asyncio.wait_for(
                    asyncio.to_thread(
                        lambda: list(self.pushshift_client.search_submissions(**query_params))
                    ),
                    timeout=timeout
                )
                
                for post in search_results:
                    results.append({
                        "title": post.title if hasattr(post, 'title') else "",
                        "subreddit": post.subreddit if hasattr(post, 'subreddit') else "",
                        "url": f"https://www.reddit.com/comments/{post.id}" if hasattr(post, 'id') else "",
                        "score": post.score if hasattr(post, 'score') else 0,
                        "created_utc": post.created_utc if hasattr(post, 'created_utc') else 0,
                        "num_comments": post.num_comments if hasattr(post, 'num_comments') else 0,
                        "selftext": post.selftext[:500] if hasattr(post, 'selftext') else ""
                    })
                
                return results
            except asyncio.TimeoutError:
                logger.warning(f"Reddit Pushshift search timed out after {timeout}s")
            except Exception as e:
                logger.warning(f"Reddit Pushshift search failed: {str(e)}")
        
        return results
    
    async def get_google_trends(self, keywords: List[str], geo: str = '', timeout: int = None) -> Dict[str, Any]:
        if timeout is None:
            timeout = self.api_timeout
            
        if not self.google_trends_client:
            return self._generate_fallback_trends(keywords, geo)
        
        # Sanitize keywords
        sanitized_keywords = []
        for keyword in keywords:
            if keyword and isinstance(keyword, str):
                # Remove special characters and limit length
                sanitized = re.sub(r'[^\w\s]', '', keyword)[:100]
                if sanitized:
                    sanitized_keywords.append(sanitized)
        
        # Ensure we have valid keywords
        if not sanitized_keywords:
            logger.warning("No valid keywords for Google Trends, using fallback")
            return self._generate_fallback_trends(keywords, geo)
        
        # Limit to 5 keywords as per Google Trends limitation
        sanitized_keywords = sanitized_keywords[:5]
        
        # Implement retry logic with exponential backoff
        retry_count = 0
        max_retries = self.google_trends_retries
        backoff_time = 1  # Start with 1 second
        
        while retry_count <= max_retries:
            try:
                logger.info(f"Fetching Google Trends data (attempt {retry_count+1}/{max_retries+1})")
                
                # Get interest over time
                await asyncio.wait_for(
                    asyncio.to_thread(
                        self.google_trends_client.build_payload,
                        sanitized_keywords, cat=0, timeframe='today 12-m', geo=geo
                    ),
                    timeout=timeout
                )
                
                interest_over_time_df = await asyncio.wait_for(
                    asyncio.to_thread(self.google_trends_client.interest_over_time),
                    timeout=timeout
                )
                
                # Get related queries with error handling
                try:
                    related_queries_dict = await asyncio.wait_for(
                        asyncio.to_thread(self.google_trends_client.related_queries),
                        timeout=timeout
                    )
                except IndexError:
                    logger.warning("Google Trends related queries returned incomplete data, using empty dict")
                    related_queries_dict = {}
                except asyncio.TimeoutError:
                    logger.warning(f"Google Trends related queries timed out after {timeout}s")
                    related_queries_dict = {}
                except Exception as e:
                    logger.warning(f"Google Trends related queries failed: {str(e)}")
                    related_queries_dict = {}
                
                # Get related topics with error handling
                try:
                    related_topics_dict = await asyncio.wait_for(
                        asyncio.to_thread(self.google_trends_client.related_topics),
                        timeout=timeout
                    )
                except IndexError:
                    logger.warning("Google Trends related topics returned incomplete data, using empty dict")
                    related_topics_dict = {}
                except asyncio.TimeoutError:
                    logger.warning(f"Google Trends related topics timed out after {timeout}s")
                    related_topics_dict = {}
                except Exception as e:
                    logger.warning(f"Google Trends related topics failed: {str(e)}")
                    related_topics_dict = {}
                
                # Process interest over time
                interest_data = {}
                if not interest_over_time_df.empty:
                    for keyword in sanitized_keywords:
                        if keyword in interest_over_time_df.columns:
                            values = interest_over_time_df[keyword].tolist()
                            if values:  # Check if values list is not empty
                                interest_data[keyword] = {
                                    "values": values,
                                    "mean": sum(values) / len(values),
                                    "trend": "Up" if values[-1] > values[0] else "Down",
                                    "growth_rate": (values[-1] - values[0]) / max(values[0], 1)
                                }
                
                # Process related queries
                rising_queries = {}
                for keyword in sanitized_keywords:
                    if keyword in related_queries_dict and 'rising' in related_queries_dict[keyword]:
                        df = related_queries_dict[keyword]['rising']
                        if not df.empty:
                            rising_queries[keyword] = df.head(5).to_dict('records')
                
                # Process related topics
                rising_topics = {}
                for keyword in sanitized_keywords:
                    if keyword in related_topics_dict and 'rising' in related_topics_dict[keyword]:
                        df = related_topics_dict[keyword]['rising']
                        if not df.empty:
                            rising_topics[keyword] = df.head(5).to_dict('records')
                
                result = {
                    "interest_over_time": interest_data,
                    "rising_queries": rising_queries,
                    "rising_topics": rising_topics
                }
                
                # Check if we got meaningful data
                if not interest_data and not rising_queries and not rising_topics:
                    logger.warning("Google Trends returned empty results, using fallback")
                    return self._generate_fallback_trends(keywords, geo)
                
                logger.info("Successfully retrieved Google Trends data")
                return result
                
            except asyncio.TimeoutError:
                retry_count += 1
                logger.warning(f"Google Trends request timed out after {timeout}s (attempt {retry_count}/{max_retries+1})")
                if retry_count > max_retries:
                    logger.warning(f"Google Trends request failed after {max_retries} retries due to timeouts")
                    return self._generate_fallback_trends(keywords, geo)
                await asyncio.sleep(backoff_time)
                backoff_time *= self.google_trends_backoff_factor
                
            except Exception as e:
                retry_count += 1
                if retry_count > max_retries:
                    logger.warning(f"Google Trends request failed after {max_retries} retries: {str(e)}")
                    return self._generate_fallback_trends(keywords, geo)
                
                # Check if it's a rate limit error
                if "429" in str(e):
                    logger.warning(f"Google Trends rate limited. Retrying in {backoff_time} seconds...")
                    await asyncio.sleep(backoff_time)
                    backoff_time *= self.google_trends_backoff_factor
                else:
                    # For other errors, retry with shorter backoff
                    logger.warning(f"Google Trends error: {str(e)}. Retrying in {backoff_time} seconds...")
                    await asyncio.sleep(backoff_time)
                    backoff_time = min(backoff_time * 1.5, 10)  # Cap at 10 seconds
        
        # If we get here, all retries failed
        return self._generate_fallback_trends(keywords, geo)
    
    def _generate_fallback_trends(self, keywords: List[str], geo: str = '') -> Dict[str, Any]:
        """Generate fallback trend data when Google Trends fails"""
        logger.info(f"Generating fallback trend data for keywords: {keywords}")
        
        interest_data = {}
        rising_queries = {}
        rising_topics = {}
        
        # Generate synthetic trend data for each keyword
        for keyword in keywords:
            if not keyword or not isinstance(keyword, str):
                continue
                
            # Create synthetic interest over time with a slight upward trend
            values = []
            base_value = random.randint(30, 70)
            for i in range(12):  # 12 months
                value = base_value + random.randint(-10, 15)
                value = max(5, min(100, value))  # Keep between 5-100
                values.append(value)
            
            # Ensure the trend has a direction
            if random.random() > 0.5:
                # Upward trend
                values[-1] = values[0] + random.randint(5, 15)
                trend = "Up"
                growth_rate = (values[-1] - values[0]) / max(values[0], 1)
            else:
                # Downward trend
                values[-1] = max(5, values[0] - random.randint(5, 15))
                trend = "Down"
                growth_rate = (values[-1] - values[0]) / max(values[0], 1)
            
                interest_data[keyword] = {
                "values": values,
                "mean": sum(values) / len(values),
                "trend": trend,
                "growth_rate": growth_rate
            }
            
            # Generate synthetic rising queries
            rising_queries[keyword] = []
            for i in range(5):
                rising_queries[keyword].append({
                    "query": f"{keyword} {['best', 'top', 'new', 'trending', 'popular'][i]}",
                    "value": random.randint(50, 500)
                })
            
            # Generate synthetic rising topics
            rising_topics[keyword] = []
            for i in range(3):
                rising_topics[keyword].append({
                    "topic_title": f"{['Latest', 'New', 'Trending'][i]} {keyword}",
                    "value": random.randint(50, 500)
                })
        
        return {
            "interest_over_time": interest_data,
            "rising_queries": rising_queries,
            "rising_topics": rising_topics,
            "is_fallback_data": True
        }
    
    async def search_twitter(self, query: str, limit: int = 10, timeout: int = None) -> List[Dict[str, Any]]:
        if timeout is None:
            timeout = self.api_timeout
            
        results = []
        
        # Try Twitter API v2 with bearer token first
        if self.twitter_bearer_token:
            try:
                headers = {
                    "Authorization": f"Bearer {self.twitter_bearer_token}",
                    "Content-Type": "application/json"
                }
                
                url = f"https://api.twitter.com/2/tweets/search/recent?query={urllib.parse.quote(query)}&max_results={limit}&tweet.fields=created_at,public_metrics&expansions=author_id&user.fields=name,username,profile_image_url"
                
                async with self.session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=timeout)) as response:
                    if response.status == 200:
                        data = await response.json()
                        
                        # Create a map of user_id to user data
                        users = {}
                        if "includes" in data and "users" in data["includes"]:
                            for user in data["includes"]["users"]:
                                users[user["id"]] = user
                        
                        # Process tweets
                        if "data" in data:
                            for tweet in data["data"]:
                                user = users.get(tweet.get("author_id", ""), {})
                                results.append({
                                    "id": tweet.get("id", ""),
                                    "text": tweet.get("text", ""),
                                    "created_at": tweet.get("created_at", ""),
                                    "metrics": tweet.get("public_metrics", {}),
                                    "author": {
                                        "id": tweet.get("author_id", ""),
                                        "name": user.get("name", ""),
                                        "username": user.get("username", ""),
                                        "profile_image_url": user.get("profile_image_url", "")
                                    }
                                })
                        
                        return results
            except asyncio.TimeoutError:
                logger.warning(f"Twitter API v2 request timed out after {timeout}s")
            except Exception as e:
                logger.warning(f"Twitter API v2 request failed: {str(e)}")
        
        # Try Twitter API v1.1 with API key/secret as fallback
        if self.twitter_api_key and self.twitter_api_secret:
            try:
                import base64
                # Get bearer token using API key/secret
                auth_url = "https://api.twitter.com/oauth2/token"
                auth_headers = {
                    "Authorization": f"Basic {base64.b64encode(f'{self.twitter_api_key}:{self.twitter_api_secret}'.encode()).decode()}",
                    "Content-Type": "application/x-www-form-urlencoded;charset=UTF-8"
                }
                auth_data = "grant_type=client_credentials"
                
                async with self.session.post(auth_url, headers=auth_headers, data=auth_data, timeout=aiohttp.ClientTimeout(total=timeout)) as auth_response:
                    if auth_response.status == 200:
                        auth_data = await auth_response.json()
                        temp_bearer_token = auth_data.get("access_token")
                        
                        if temp_bearer_token:
                            # Use the temporary bearer token to search
                            headers = {
                                "Authorization": f"Bearer {temp_bearer_token}",
                                "Content-Type": "application/json"
                            }
                            
                            search_url = f"https://api.twitter.com/1.1/search/tweets.json?q={urllib.parse.quote(query)}&count={limit}&result_type=recent"
                            
                            async with self.session.get(search_url, headers=headers, timeout=aiohttp.ClientTimeout(total=timeout)) as response:
                                if response.status == 200:
                                    data = await response.json()
                                    
                                    if "statuses" in data:
                                        for tweet in data["statuses"]:
                                            results.append({
                                                "id": tweet.get("id_str", ""),
                                                "text": tweet.get("text", ""),
                                                "created_at": tweet.get("created_at", ""),
                                                "metrics": {
                                                    "retweet_count": tweet.get("retweet_count", 0),
                                                    "favorite_count": tweet.get("favorite_count", 0)
                                                },
                                                "author": {
                                                    "id": tweet.get("user", {}).get("id_str", ""),
                                                    "name": tweet.get("user", {}).get("name", ""),
                                                    "username": tweet.get("user", {}).get("screen_name", ""),
                                                    "profile_image_url": tweet.get("user", {}).get("profile_image_url_https", "")
                                                }
                                            })
                                    
                                    return results
            except asyncio.TimeoutError:
                logger.warning(f"Twitter API v1.1 request timed out after {timeout}s")
            except Exception as e:
                logger.warning(f"Twitter API v1.1 request failed: {str(e)}")
        
        return results
    
    async def search_youtube(self, query: str, limit: int = 5, timeout: int = None) -> List[Dict[str, Any]]:
        if timeout is None:
            timeout = self.api_timeout
            
        results = []
        
        if not self.youtube_api_key:
            return results
        
        try:
            url = f"https://www.googleapis.com/youtube/v3/search?part=snippet&q={urllib.parse.quote(query)}&type=video&maxResults={limit}&key={self.youtube_api_key}"
            
            async with self.session.get(url, timeout=aiohttp.ClientTimeout(total=timeout)) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    if "items" in data:
                        for item in data["items"]:
                            video_id = item.get("id", {}).get("videoId", "")
                            snippet = item.get("snippet", {})
                            
                            results.append({
                                "id": video_id,
                                "title": snippet.get("title", ""),
                                "description": snippet.get("description", ""),
                                "published_at": snippet.get("publishedAt", ""),
                                "channel_title": snippet.get("channelTitle", ""),
                                "thumbnail_url": snippet.get("thumbnails", {}).get("high", {}).get("url", ""),
                                "url": f"https://www.youtube.com/watch?v={video_id}"
                            })
            
            return results
        except asyncio.TimeoutError:
            logger.warning(f"YouTube API request timed out after {timeout}s")
        except Exception as e:
            logger.warning(f"YouTube API request failed: {str(e)}")
            return results
    
    async def get_serp_data(self, query: str, timeout: int = None) -> Dict[str, Any]:
        if timeout is None:
            timeout = self.api_timeout
            
        if not self.serpapi_key:
            return {"error": "SerpAPI key not available"}
        
        try:
            url = f"https://serpapi.com/search.json?q={urllib.parse.quote(query)}&api_key={self.serpapi_key}"
            
            async with self.session.get(url, timeout=aiohttp.ClientTimeout(total=timeout)) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    return {"error": f"SerpAPI returned status code {response.status}"}
        except asyncio.TimeoutError:
            logger.warning(f"SerpAPI request timed out after {timeout}s")
            return {"error": f"SerpAPI request timed out after {timeout}s"}
        except Exception as e:
            logger.warning(f"SerpAPI request failed: {str(e)}")
            return {"error": str(e)}
    
    async def get_semrush_data(self, domain: str, timeout: int = None) -> Dict[str, Any]:
        if timeout is None:
            timeout = self.api_timeout
            
        if not self.semrush_key:
            return {"error": "SEMrush API key not available"}
        
        try:
            # Get domain overview
            url = f"https://api.semrush.com/?type=domain_ranks&key={self.semrush_key}&export_columns=Dn,Rk,Or,Ot,Oc,Ad,At,Ac&domain={domain}&database=us"
            
            async with self.session.get(url, timeout=aiohttp.ClientTimeout(total=timeout)) as response:
                if response.status == 200:
                    text = await response.text()
                    lines = text.strip().split('\n')
                    if len(lines) >= 2:
                        headers = lines[0].split(';')
                        values = lines[1].split(';')
                        data = dict(zip(headers, values))
                        
                        # Get top keywords
                        keywords_url = f"https://api.semrush.com/?type=domain_organic&key={self.semrush_key}&export_columns=Ph,Po,Pp,Pd,Nq,Cp,Ur,Tr,Tc,Co,Nr,Td&domain={domain}&database=us&display_limit=10"
                        
                        async with self.session.get(keywords_url, timeout=aiohttp.ClientTimeout(total=timeout)) as keywords_response:
                            if keywords_response.status == 200:
                                keywords_text = await keywords_response.text()
                                keywords_lines = keywords_text.strip().split('\n')
                                keywords = []
                                
                                if len(keywords_lines) >= 2:
                                    keyword_headers = keywords_lines[0].split(';')
                                    
                                    for i in range(1, len(keywords_lines)):
                                        keyword_values = keywords_lines[i].split(';')
                                        if len(keyword_values) == len(keyword_headers):
                                            keywords.append(dict(zip(keyword_headers, keyword_values)))
                                
                                data["top_keywords"] = keywords
                        
                        return data
                    else:
                        return {"error": "Invalid response format from SEMrush"}
                else:
                    return {"error": f"SEMrush API returned status code {response.status}"}
        except asyncio.TimeoutError:
            logger.warning(f"SEMrush API request timed out after {timeout}s")
            return {"error": f"SEMrush API request timed out after {timeout}s"}
        except Exception as e:
            logger.warning(f"SEMrush API request failed: {str(e)}")
            return {"error": str(e)}
    
    async def get_moz_data(self, domain: str) -> Dict[str, Any]:
        if not self.moz_key:
            return {"error": "Moz API key not available"}
        
        # Implement Moz API call if needed
        return {"error": "Moz API not implemented yet"}
    
    async def get_crypto_data(self, timeout: int = None) -> Dict[str, Any]:
        if timeout is None:
            timeout = self.api_timeout
            
        try:
            url = "https://api.coingecko.com/api/v3/coins/markets?vs_currency=usd&order=market_cap_desc&per_page=10&page=1"
            
            async with self.session.get(url, timeout=aiohttp.ClientTimeout(total=timeout)) as response:
                if response.status == 200:
                    data = await response.json()
                    return {
                        "top_coins": [
                            {
                                "id": coin.get("id", ""),
                                "symbol": coin.get("symbol", ""),
                                "name": coin.get("name", ""),
                                "current_price": coin.get("current_price", 0),
                                "market_cap": coin.get("market_cap", 0),
                                "price_change_percentage_24h": coin.get("price_change_percentage_24h", 0)
                            }
                            for coin in data
                        ]
                    }
                else:
                    return {"error": f"CoinGecko API returned status code {response.status}"}
        except asyncio.TimeoutError:
            logger.warning(f"CoinGecko API request timed out after {timeout}s")
            return {"error": f"CoinGecko API request timed out after {timeout}s"}
        except Exception as e:
            logger.warning(f"CoinGecko API request failed: {str(e)}")
            return {"error": str(e)}
    
    async def get_facebook_ads(self, query: str, timeout: int = None) -> List[Dict[str, Any]]:
        if timeout is None:
            timeout = self.api_timeout
            
        # This is a simplified version as the actual Facebook Ads API requires app setup and auth
        # In a real implementation, you'd use the Facebook Marketing API
        try:
            # Use a public endpoint that doesn't require authentication
            url = f"https://www.facebook.com/ads/library/api/v4.0/search?q={urllib.parse.quote(query)}&count=10&ad_type=POLITICAL_AND_ISSUE_ADS&ad_active_status=ALL"
            
            async with self.session.get(url, timeout=aiohttp.ClientTimeout(total=timeout)) as response:
                if response.status == 200:
                    try:
                        data = await response.json()
                        return data.get("data", [])
                    except:
                        return []
                else:
                    return []
        except asyncio.TimeoutError:
            logger.warning(f"Facebook Ads Library request timed out after {timeout}s")
            return []
        except Exception as e:
            logger.warning(f"Facebook Ads Library request failed: {str(e)}")
            return []
    
    async def get_pinterest_trends(self, timeout: int = None) -> List[Dict[str, Any]]:
        if timeout is None:
            timeout = self.api_timeout
            
        try:
            # Pinterest doesn't have a public trends API, so we'll scrape their trends page
            url = "https://trends.pinterest.com/api/trends/"
            
            async with self.session.get(url, timeout=aiohttp.ClientTimeout(total=timeout)) as response:
                if response.status == 200:
                    try:
                        data = await response.json()
                        return data
                    except:
                        return []
                else:
                    return []
        except asyncio.TimeoutError:
            logger.warning(f"Pinterest trends request timed out after {timeout}s")
            return []
        except Exception as e:
            logger.warning(f"Pinterest trends request failed: {str(e)}")
            return []
    
    async def get_google_fonts(self, timeout: int = None) -> List[Dict[str, Any]]:
        if timeout is None:
            timeout = self.api_timeout
            
        try:
            url = "https://www.googleapis.com/webfonts/v1/webfonts?key=" + (self.google_fonts_key or "")
            
            if not self.google_fonts_key:
                # Use a public endpoint that doesn't require authentication
                url = "https://www.googleapis.com/webfonts/v1/webfonts?sort=popularity"
            
            async with self.session.get(url, timeout=aiohttp.ClientTimeout(total=timeout)) as response:
                if response.status == 200:
                    data = await response.json()
                    return data.get("items", [])[:20]  # Return top 20 fonts
                else:
                    return []
        except asyncio.TimeoutError:
            logger.warning(f"Google Fonts API request timed out after {timeout}s")
            return []
        except Exception as e:
            logger.warning(f"Google Fonts API request failed: {str(e)}")
            return []
    
    async def check_page_speed(self, url: str, timeout: int = None) -> Dict[str, Any]:
        """Get page speed metrics using Google PageSpeed Insights API"""
        if timeout is None:
            timeout = self.api_timeout
            
        try:
            api_url = f"https://www.googleapis.com/pagespeedonline/v5/runPagespeed?url={urllib.parse.quote(url)}&strategy=mobile"
            
            async with self.session.get(api_url, timeout=aiohttp.ClientTimeout(total=timeout)) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    # Extract key metrics
                    lighthouse_result = data.get("lighthouseResult", {})
                    audits = lighthouse_result.get("audits", {})
                    
                    return {
                        "performance_score": lighthouse_result.get("categories", {}).get("performance", {}).get("score", 0) * 100,
                        "first_contentful_paint": audits.get("first-contentful-paint", {}).get("displayValue", ""),
                        "speed_index": audits.get("speed-index", {}).get("displayValue", ""),
                        "largest_contentful_paint": audits.get("largest-contentful-paint", {}).get("displayValue", ""),
                        "interactive": audits.get("interactive", {}).get("displayValue", ""),
                        "total_blocking_time": audits.get("total-blocking-time", {}).get("displayValue", ""),
                        "cumulative_layout_shift": audits.get("cumulative-layout-shift", {}).get("displayValue", "")
                    }
                else:
                    return {"error": f"PageSpeed API returned status code {response.status}"}
        except asyncio.TimeoutError:
            logger.warning(f"PageSpeed API request timed out after {timeout}s")
            return {"error": f"PageSpeed API request timed out after {timeout}s"}
        except Exception as e:
            logger.warning(f"PageSpeed API request failed: {str(e)}")
            return {"error": str(e)}
    
    async def check_mobile_friendliness(self, url: str, timeout: int = None) -> Dict[str, Any]:
        """Check if a website is mobile-friendly using Google's Mobile-Friendly Test API"""
        if timeout is None:
            timeout = self.api_timeout
            
        try:
            api_url = f"https://searchconsole.googleapis.com/v1/urlTestingTools/mobileFriendlyTest:run"
            headers = {"Content-Type": "application/json"}
            data = {"url": url}
            
            if self.config.get("GOOGLE_API_KEY"):
                api_url += f"?key={self.config.get('GOOGLE_API_KEY')}"
            
            async with self.session.post(api_url, headers=headers, json=data, timeout=aiohttp.ClientTimeout(total=timeout)) as response:
                if response.status == 200:
                    result = await response.json()
                    return {
                        "is_mobile_friendly": result.get("mobileFriendliness") == "MOBILE_FRIENDLY",
                        "issues": [issue.get("rule") for issue in result.get("mobileFriendlyIssues", [])]
                    }
                else:
                    return {"error": f"Mobile-Friendly Test API returned status code {response.status}"}
        except asyncio.TimeoutError:
            logger.warning(f"Mobile-Friendly Test API request timed out after {timeout}s")
            return {"error": f"Mobile-Friendly Test API request timed out after {timeout}s"}
        except Exception as e:
            logger.warning(f"Mobile-Friendly Test API request failed: {str(e)}")
            return {"error": str(e)}
    
    async def search_competitors(self, domain: str, industry: str, keywords: List[str], timeout: int = None) -> List[Dict[str, Any]]:
        """Search for competitors using various methods"""
        if timeout is None:
            timeout = self.api_timeout
            
        competitors = []
        
        # Try SERP API first if available
        if self.serpapi_key:
            try:
                # Create a query that looks for competitors
                query = f"{domain} competitors {industry}"
                serp_data = await self.get_serp_data(query, timeout=timeout)
                
                if "error" not in serp_data and "organic_results" in serp_data:
                    for result in serp_data["organic_results"][:5]:
                        # Skip if the result is the original domain
                        result_domain = urllib.parse.urlparse(result.get("link", "")).netloc
                        if result_domain and domain not in result_domain:
                            competitors.append({
                                "name": result_domain,
                                "website": result.get("link", ""),
                                "strengths": ["Found in SERP results"],
                                "weaknesses": ["Unknown"]
                            })
            except Exception as e:
                logger.warning(f"SERP competitor search failed: {str(e)}")
        
        # Try keyword-based search
        if len(competitors) < 3 and keywords:
            try:
                # Use the first keyword to find competitors
                main_keyword = keywords[0]
                query = f"top {industry} {main_keyword}"
                
                # Try to scrape Google search results
                url = f"https://www.google.com/search?q={urllib.parse.quote(query)}"
                headers = {
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
                }
                
                async with self.session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=timeout)) as response:
                    if response.status == 200:
                        html = await response.text()
                        soup = BeautifulSoup(html, 'html.parser')
                        
                        # Extract search results
                        for result in soup.select(".tF2Cxc"):
                            link_element = result.select_one(".yuRUbf a")
                            if link_element and "href" in link_element.attrs:
                                link = link_element["href"]
                                result_domain = urllib.parse.urlparse(link).netloc
                                
                                # Skip if it's the original domain or already in competitors
                                if result_domain and domain not in result_domain and not any(c["name"] == result_domain for c in competitors):
                                    competitors.append({
                                        "name": result_domain,
                                        "website": link,
                                        "strengths": ["Found in search results for main keyword"],
                                        "weaknesses": ["Unknown"]
                                    })
                                    
                                    # Limit to 5 competitors
                                    if len(competitors) >= 5:
                                        break
            except Exception as e:
                logger.warning(f"Keyword-based competitor search failed: {str(e)}")
        
        # If we still don't have enough competitors, use industry-based fallback
        if len(competitors) < 2:
            industry_competitors = {
                "Technology": [
                    {"name": "techcrunch.com", "strengths": ["Strong industry coverage", "High domain authority"], "weaknesses": ["Broad focus"]},
                    {"name": "wired.com", "strengths": ["Established brand", "In-depth analysis"], "weaknesses": ["Less frequent updates"]}
                ],
                "E-Commerce": [
                    {"name": "shopify.com", "strengths": ["User-friendly platform", "Extensive app ecosystem"], "weaknesses": ["Higher costs at scale"]},
                    {"name": "bigcommerce.com", "strengths": ["Enterprise features", "No transaction fees"], "weaknesses": ["Steeper learning curve"]}
                ],
                "Finance": [
                    {"name": "nerdwallet.com", "strengths": ["Comprehensive comparisons", "User-friendly tools"], "weaknesses": ["Revenue from referrals"]},
                    {"name": "investopedia.com", "strengths": ["Educational content", "Industry authority"], "weaknesses": ["Less personalized advice"]}
                ],
                "Healthcare": [
                    {"name": "webmd.com", "strengths": ["Comprehensive medical information", "High trust"], "weaknesses": ["Sometimes alarmist content"]},
                    {"name": "healthline.com", "strengths": ["Evidence-based content", "User-friendly design"], "weaknesses": ["Some commercial influence"]}
                ],
                "Real Estate": [
                    {"name": "zillow.com", "strengths": ["Extensive listings", "Zestimate tool"], "weaknesses": ["Data accuracy issues"]},
                    {"name": "realtor.com", "strengths": ["Direct MLS access", "Professional focus"], "weaknesses": ["Less innovative features"]}
                ]
            }
            
            if industry in industry_competitors:
                for comp in industry_competitors[industry]:
                    if not any(c["name"] == comp["name"] for c in competitors):
                        competitors.append({
                            "name": comp["name"],
                            "website": f"https://{comp['name']}",
                            "strengths": comp["strengths"],
                            "weaknesses": comp["weaknesses"]
                        })
            else:
                # Generic fallback
                competitors.append({
                    "name": f"competitor1.{industry.lower().replace(' ', '')}.com",
                    "website": f"https://competitor1.{industry.lower().replace(' ', '')}.com",
                    "strengths": ["Market presence", "Brand recognition"],
                    "weaknesses": ["Higher pricing", "Limited feature set"]
                })
                competitors.append({
                    "name": f"competitor2.{industry.lower().replace(' ', '')}.com",
                    "website": f"https://competitor2.{industry.lower().replace(' ', '')}.com",
                    "strengths": ["Innovative features", "User experience"],
                    "weaknesses": ["Newer to market", "Smaller customer base"]
                })
        
        # Ensure we have at least 2 competitors
        return competitors[:5]  # Limit to 5 competitors


class DataCollector:
    def __init__(self, config: ConfigManager, api_hub: APIHub):
        self.config = config
        self.api_hub = api_hub
    
    async def collect_website_data(self, url: str, timeout: int = None) -> Dict[str, Any]:
        if timeout is None:
            timeout = DEFAULT_API_TIMEOUT
            
        try:
            # Ensure URL has a scheme
            if not url.startswith(('http://', 'https://')):
                url = 'https://' + url
            
            logger.info(f"Fetching website data from {url}")
            # Fetch the HTML content
            async with self.api_hub.session.get(url, allow_redirects=True, timeout=aiohttp.ClientTimeout(total=timeout)) as response:
                if response.status != 200:
                    logger.warning(f"Failed to fetch URL: HTTP {response.status}")
                    return {
                        "error": f"Failed to fetch URL: HTTP {response.status}",
                        "url": url,
                        "html": "",
                        "text": "",
                        "title": "",
                        "meta_description": "",
                        "meta_keywords": "",
                        "headings": {},
                        "links": [],
                        "images": []
                    }
                
                html = await response.text()
            
            # Parse the HTML with BeautifulSoup
            soup = BeautifulSoup(html, 'html.parser')
            
            # Extract text content
            text_content = soup.get_text(separator=' ', strip=True)
            
            # Extract title
            title = soup.title.string if soup.title else ""
            
            # Extract meta description
            meta_description = ""
            meta_desc_tag = soup.find('meta', attrs={'name': 'description'})
            if meta_desc_tag and 'content' in meta_desc_tag.attrs:
                meta_description = meta_desc_tag['content']
            
            # Extract meta keywords
            meta_keywords = ""
            meta_keywords_tag = soup.find('meta', attrs={'name': 'keywords'})
            if meta_keywords_tag and 'content' in meta_keywords_tag.attrs:
                meta_keywords = meta_keywords_tag['content']
            
            # Extract headings
            headings = {
                'h1': [h.get_text(strip=True) for h in soup.find_all('h1')],
                'h2': [h.get_text(strip=True) for h in soup.find_all('h2')],
                'h3': [h.get_text(strip=True) for h in soup.find_all('h3')]
            }
            
            # Extract links
            links = []
            for link in soup.find_all('a', href=True):
                href = link['href']
                text = link.get_text(strip=True)
                if href and not href.startswith('#') and not href.startswith('javascript:'):
                    # Convert relative URLs to absolute
                    if not href.startswith(('http://', 'https://')):
                        href = urllib.parse.urljoin(url, href)
                    links.append({
                        'url': href,
                        'text': text
                    })
            
            # Extract images
            images = []
            for img in soup.find_all('img', src=True):
                src = img['src']
                alt = img.get('alt', '')
                if src:
                    # Convert relative URLs to absolute
                    if not src.startswith(('http://', 'https://')):
                        src = urllib.parse.urljoin(url, src)
                    images.append({
                        'src': src,
                        'alt': alt
                    })
            
            # Extract CSS styles and fonts
            styles = []
            for style in soup.find_all('link', rel='stylesheet'):
                if 'href' in style.attrs:
                    href = style['href']
                    if not href.startswith(('http://', 'https://')):
                        href = urllib.parse.urljoin(url, href)
                    styles.append(href)
            
                        # Look for Google Fonts
            google_fonts = []
            for link in soup.find_all('link', href=True):
                href = link['href']
                if 'fonts.googleapis.com' in href:
                    google_fonts.append(href)
            
            # Extract colors from inline styles
            colors = set()
            for tag in soup.find_all(style=True):
                style = tag['style']
                # Look for color definitions
                color_matches = re.findall(r'color:\s*(#[0-9a-fA-F]{3,6}|rgba?\([^)]+\))', style)
                for color in color_matches:
                    colors.add(color)
                
                # Look for background-color definitions
                bg_color_matches = re.findall(r'background-color:\s*(#[0-9a-fA-F]{3,6}|rgba?\([^)]+\))', style)
                for color in bg_color_matches:
                    colors.add(color)
            
            # Extract domain and favicon
            domain = urllib.parse.urlparse(url).netloc
            favicon = urllib.parse.urljoin(url, '/favicon.ico')
            
            # Check for broken links (limit to 5 to avoid too many requests)
            broken_links = []
            link_check_timeout = min(5, timeout / 2)  # Use shorter timeout for link checks
            for link in links[:5]:
                try:
                    async with self.api_hub.session.head(
                        link['url'], 
                        timeout=aiohttp.ClientTimeout(total=link_check_timeout)
                    ) as link_response:
                        if link_response.status >= 400:
                            broken_links.append({
                                'url': link['url'],
                                'text': link['text'],
                                'status': link_response.status
                            })
                except Exception as e:
                    broken_links.append({
                        'url': link['url'],
                        'text': link['text'],
                        'status': f'Connection Error: {str(e)}'
                    })
            
            # Extract forms
            forms = []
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
                        'required': input_field.has_attr('required')
                    })
                
                forms.append(form_data)
            
            # Extract buttons and CTAs
            buttons = []
            for button in soup.find_all(['button', 'a', 'input']):
                if button.name == 'button' or (button.name == 'input' and button.get('type') in ['submit', 'button']):
                    button_text = button.get_text(strip=True) if button.name != 'input' else button.get('value', '')
                    if not button_text and button.name == 'button':
                        # Check for inner elements like icons with text
                        for span in button.find_all(['span']):
                            span_text = span.get_text(strip=True)
                            if span_text:
                                button_text = span_text
                                break
                    
                    # Check for common CTA classes
                    is_cta = False
                    if button.get('class'):
                        for cls in button.get('class'):
                            if any(cta_term in cls.lower() for cta_term in ['cta', 'btn', 'button', 'action']):
                                is_cta = True
                                break
                    
                    # Check if it's a link that looks like a button
                    if button.name == 'a':
                        if button.get('class') and any('btn' in cls.lower() or 'button' in cls.lower() for cls in button.get('class')):
                            is_cta = True
                        # Check for inline styles that suggest it's a button
                        if button.get('style') and ('background' in button.get('style') or 'padding' in button.get('style')):
                            is_cta = True
                    
                    if button_text or is_cta:
                        # Determine if it's above the fold (approximation)
                        # This is a simple heuristic - buttons at the top of the HTML are likely above the fold
                        above_fold = len(buttons) < 5  # First 5 buttons are likely above the fold
                        
                        buttons.append({
                            'text': button_text,
                            'type': button.name,
                            'is_cta': is_cta,
                            'above_fold': above_fold,
                            'classes': button.get('class', []),
                            'id': button.get('id', ''),
                            'href': button.get('href', '') if button.name == 'a' else ''
                        })
            
            logger.info(f"Successfully collected website data from {url}")
            return {
                "url": url,
                "domain": domain,
                "html": html,
                "text": text_content,
                "title": title,
                "meta_description": meta_description,
                "meta_keywords": meta_keywords,
                "headings": headings,
                "links": links,
                "images": images,
                "styles": styles,
                "google_fonts": google_fonts,
                "colors": list(colors),
                "favicon": favicon,
                "broken_links": broken_links,
                "forms": forms,
                "buttons": buttons
            }
        except asyncio.TimeoutError:
            logger.error(f"Timeout collecting website data from {url} after {timeout}s")
            return {
                "error": f"Timeout collecting website data after {timeout}s",
                "url": url,
                "html": "",
                "text": "",
                "title": "",
                "meta_description": "",
                "meta_keywords": "",
                "headings": {},
                "links": [],
                "images": []
            }
        except Exception as e:
            logger.error(f"Error collecting website data from {url}: {str(e)}")
            return {
                "error": str(e),
                "url": url,
                "html": "",
                "text": "",
                "title": "",
                "meta_description": "",
                "meta_keywords": "",
                "headings": {},
                "links": [],
                "images": []
            }
    
    async def collect_rss_feeds(self, industry: str, timeout: int = None) -> List[Dict[str, Any]]:
        if timeout is None:
            timeout = DEFAULT_API_TIMEOUT
            
        # Map industries to relevant RSS feeds
        industry_feeds = {
            "Technology": [
                "https://techcrunch.com/feed/",
                "https://www.wired.com/feed/rss",
                "https://www.theverge.com/rss/index.xml"
            ],
            "Finance": [
                "https://www.cnbc.com/id/10000664/device/rss/rss.html",
                "https://www.forbes.com/money/feed/",
                "https://www.ft.com/rss/home"
            ],
            "Retail": [
                "https://www.retaildive.com/feeds/news/",
                "https://www.retailwire.com/feed/",
                "https://www.businessoffashion.com/feed/"
            ],
            "Healthcare": [
                "https://www.fiercehealthcare.com/rss/xml",
                "https://www.healthcareitnews.com/feed",
                "https://www.mobihealthnews.com/feed"
            ],
            "Marketing": [
                "https://www.marketingdive.com/feeds/news/",
                "https://www.marketingweek.com/feed/",
                "https://www.adweek.com/feed/"
            ],
            "Real Estate": [
                "https://www.inman.com/feed/",
                "https://www.realestatebusiness.com.au/feed",
                "https://www.propertywire.com/feed/"
            ],
            "Travel": [
                "https://skift.com/feed/",
                "https://www.traveldailynews.com/feed/",
                "https://www.travelweekly.com/rss"
            ],
            "Food & Beverage": [
                "https://www.fooddive.com/feeds/news/",
                "https://www.foodnavigator.com/rss/feed/news",
                "https://www.foodbusinessnews.net/rss/topic/333-latest-news"
            ],
            "Education": [
                "https://www.edweek.org/feed",
                "https://www.insidehighered.com/rss.xml",
                "https://www.educationdive.com/feeds/news/"
            ],
            "Entertainment": [
                "https://variety.com/feed/",
                "https://deadline.com/feed/",
                "https://www.hollywoodreporter.com/feed/"
            ],
            "E-Commerce": [
                "https://www.digitalcommerce360.com/feed/",
                "https://www.ecommercetimes.com/feed/",
                "https://ecommercenews.eu/feed/"
            ]
        }
        
        # Default feeds for unknown industries
        default_feeds = [
            "https://news.google.com/rss",
            "https://rss.nytimes.com/services/xml/rss/nyt/HomePage.xml",
            "https://feeds.bbci.co.uk/news/rss.xml"
        ]
        
        # Get feeds for the industry or use defaults
        feeds = industry_feeds.get(industry, default_feeds)
        results = []
        
        for feed_url in feeds:
            try:
                feed = await asyncio.wait_for(
                    asyncio.to_thread(feedparser.parse, feed_url),
                    timeout=timeout
                )
                
                for entry in feed.entries[:5]:  # Limit to 5 entries per feed
                    results.append({
                        "title": entry.get("title", ""),
                        "link": entry.get("link", ""),
                        "published": entry.get("published", ""),
                        "summary": entry.get("summary", ""),
                        "source": feed.feed.get("title", feed_url)
                    })
            except asyncio.TimeoutError:
                logger.warning(f"RSS feed {feed_url} timed out after {timeout}s")
            except Exception as e:
                logger.warning(f"Failed to parse RSS feed {feed_url}: {str(e)}")
        
        return results
    
    async def collect_api_data(self, industry: str, sub_industry: str, timeout: int = None) -> Dict[str, Any]:
        if timeout is None:
            timeout = DEFAULT_API_TIMEOUT
            
        # Prepare search queries
        main_query = f"{industry} {sub_industry} trends"
        industry_query = f"{industry} industry trends"
        sub_industry_query = f"{sub_industry} trends"
        
        logger.info(f"Collecting API data for {industry}/{sub_industry}")
        
        # Run tasks concurrently with individual timeouts
        tasks = [
            self._safe_api_call(self.api_hub.search_news(main_query), "news", timeout),
            self._safe_api_call(self.api_hub.search_reddit(main_query), "reddit", timeout),
            self._safe_api_call(self.api_hub.search_twitter(main_query), "twitter", timeout),
            self._safe_api_call(self.api_hub.search_youtube(main_query), "youtube", timeout),
            self._safe_api_call(self.api_hub.get_google_trends([industry, sub_industry, main_query], geo='US'), "google_trends", timeout),
            self._safe_api_call(
                self.api_hub.get_crypto_data() if industry.lower() in ['finance', 'cryptocurrency', 'blockchain', 'technology'] else asyncio.sleep(0),
                "crypto",
                timeout
            ),
            self._safe_api_call(self.api_hub.get_facebook_ads(industry), "facebook_ads", timeout),
            self._safe_api_call(self.api_hub.get_pinterest_trends(), "pinterest_trends", timeout),
            self._safe_api_call(self.api_hub.get_google_fonts(), "google_fonts", timeout)
        ]
        
        results = await asyncio.gather(*tasks)
        
        # Process results, handling any exceptions
        news_data = results[0]
        reddit_data = results[1]
        twitter_data = results[2]
        youtube_data = results[3]
        google_trends_data = results[4]
        crypto_data = results[5]
        facebook_ads_data = results[6]
        pinterest_trends_data = results[7]
        google_fonts_data = results[8]
        
        logger.info(f"Finished collecting API data for {industry}/{sub_industry}")
        
        return {
            "news": news_data,
            "reddit": reddit_data,
            "twitter": twitter_data,
            "youtube": youtube_data,
            "google_trends": google_trends_data,
            "crypto": crypto_data,
            "facebook_ads": facebook_ads_data,
            "pinterest_trends": pinterest_trends_data,
            "google_fonts": google_fonts_data
        }
    
    async def _safe_api_call(self, coro, name: str, timeout: int = None) -> Any:
        """Safely execute an API call with timeout and error handling"""
        if timeout is None:
            timeout = DEFAULT_API_TIMEOUT
            
        try:
            logger.info(f"Starting API call: {name}")
            result = await asyncio.wait_for(coro, timeout=timeout)
            logger.info(f"Completed API call: {name}")
            return result
        except asyncio.TimeoutError:
            logger.warning(f"API call {name} timed out after {timeout}s")
            return []
        except Exception as e:
            logger.warning(f"API call {name} failed: {str(e)}")
            return []


class IndustryDetector:
    def __init__(self, config: ConfigManager, api_hub: APIHub):
        self.config = config
        self.api_hub = api_hub
        self.industries = self._load_industries()
    
    def _load_industries(self) -> Dict[str, List[str]]:
        return {
            "Technology": [
                "Software Development", "Hardware Manufacturing", "IT Services",
                "Artificial Intelligence", "Cloud Computing", "Cybersecurity",
                "Blockchain", "Internet of Things", "Telecommunications",
                "Robotics", "Virtual Reality", "Augmented Reality"
            ],
            "E-Commerce": [
                "Online Retail", "Marketplace", "Subscription Services",
                "Dropshipping", "Direct-to-Consumer", "B2B E-Commerce",
                "Mobile Commerce", "Social Commerce"
            ],
            "Finance": [
                "Banking", "Investment", "Insurance", "Wealth Management",
                "Financial Technology", "Cryptocurrency", "Payment Processing",
                "Lending", "Personal Finance", "Accounting"
            ],
            "Healthcare": [
                "Medical Services", "Pharmaceuticals", "Health Insurance",
                "Medical Devices", "Telemedicine", "Mental Health",
                "Fitness", "Nutrition", "Biotechnology", "Healthcare IT"
            ],
            "Education": [
                "K-12 Education", "Higher Education", "Online Learning",
                "Educational Technology", "Professional Training",
                "Language Learning", "Tutoring", "Educational Content"
            ],
            "Real Estate": [
                "Residential Real Estate", "Commercial Real Estate",
                "Property Management", "Real Estate Technology",
                "Construction", "Architecture", "Interior Design",
                "Home Services"
            ],
            "Travel": [
                "Hospitality", "Airlines", "Cruises", "Travel Booking",
                "Tourism", "Travel Technology", "Adventure Travel",
                "Business Travel", "Vacation Rentals"
            ],
            "Food & Beverage": [
                "Restaurants", "Food Delivery", "Catering",
                "Grocery", "Beverage Production", "Food Production",
                "Specialty Foods", "Organic Foods", "Meal Kits"
            ],
            "Entertainment": [
                "Film & TV", "Music", "Gaming", "Sports",
                "Live Events", "Streaming Services", "Publishing",
                "Art & Culture", "Gambling & Casinos"
            ],
            "Manufacturing": [
                "Automotive", "Aerospace", "Electronics",
                "Textiles", "Machinery", "Chemical Production",
                "Food Processing", "Pharmaceuticals Manufacturing"
            ],
            "Retail": [
                "Fashion", "Electronics Retail", "Home Goods",
                "Luxury Goods", "Specialty Retail", "Department Stores",
                "Discount Retail", "Convenience Stores"
            ],
            "Marketing": [
                "Digital Marketing", "Advertising", "Public Relations",
                "Content Marketing", "Social Media Marketing",
                "Email Marketing", "SEO Services", "Marketing Analytics"
            ],
            "Professional Services": [
                "Legal Services", "Consulting", "Accounting Services",
                "Human Resources", "Recruitment", "Business Services",
                "Design Services", "Engineering Services"
            ],
            "Energy": [
                "Oil & Gas", "Renewable Energy", "Utilities",
                "Energy Storage", "Energy Efficiency", "Nuclear Energy",
                "Energy Trading", "Energy Technology"
            ],
            "Agriculture": [
                "Farming", "Agricultural Technology", "Livestock",
                "Forestry", "Fisheries", "Agricultural Products",
                "Organic Farming", "Sustainable Agriculture"
            ],
            "Non-Profit": [
                "Charities", "Foundations", "NGOs",
                "Social Services", "Environmental Organizations",
                "Educational Institutions", "Healthcare Organizations",
                "Arts & Culture Organizations"
            ],
            "Transportation": [
                "Logistics", "Shipping", "Public Transportation",
                "Ride-Sharing", "Autonomous Vehicles", "Aviation",
                "Maritime", "Railway"
            ],
            "Media": [
                "News", "Publishing", "Broadcasting",
                "Digital Media", "Social Media", "Content Creation",
                "Podcasting", "Video Production"
            ]
        }
    
    async def detect_industry(self, url: str, html_content: Optional[str] = None, timeout: int = None) -> Dict[str, Any]:
        if timeout is None:
            timeout = DEFAULT_LLM_TIMEOUT
            
        logger.info(f"Detecting industry for {url}")
        
        # If HTML content is not provided, fetch it
        if not html_content:
            try:
                website_data = await asyncio.wait_for(
                    self.api_hub.session.get(url),
                    timeout=timeout
                )
                html_content = await website_data.text()
            except asyncio.TimeoutError:
                logger.warning(f"Timeout fetching HTML content for industry detection after {timeout}s")
                html_content = ""
            except Exception as e:
                logger.warning(f"Error fetching HTML content for industry detection: {str(e)}")
                html_content = ""
        
        soup = BeautifulSoup(html_content, 'html.parser')
        
        # Extract text content
        text = soup.get_text(separator=' ', strip=True)
        title = soup.title.string if soup.title else ""
        
        # Extract meta description and keywords
        meta_description = ""
        meta_desc_tag = soup.find('meta', attrs={'name': 'description'})
        if meta_desc_tag and 'content' in meta_desc_tag.attrs:
            meta_description = meta_desc_tag['content']
        
        meta_keywords = ""
        meta_keywords_tag = soup.find('meta', attrs={'name': 'keywords'})
        if meta_keywords_tag and 'content' in meta_keywords_tag.attrs:
            meta_keywords = meta_keywords_tag['content']
        
        # Combine all text for analysis
        combined_text = f"{title} {meta_description} {meta_keywords} {text[:5000]}"
        
        # Use LLM to detect industry
        prompt = f"""
        Based on the following website content, determine the primary industry and sub-industry.
        
        Website URL: {url}
        Title: {title}
        Meta Description: {meta_description}
        Meta Keywords: {meta_keywords}
        
        Content excerpt:
        {text[:2000]}
        
        Available industries and sub-industries:
        {json.dumps(self.industries, indent=2)}
        
        Return ONLY a JSON object with this exact format:
        {{
            "industry": "The primary industry",
            "sub_industry": "The specific sub-industry",
            "confidence": 0.XX,
            "related_industries": ["Related Industry 1", "Related Industry 2"]
        }}
        """
        
        try:
            llm_response = await self.api_hub.ask_llm(prompt, timeout=timeout)
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', llm_response, re.DOTALL)
            if json_match:
                llm_response = json_match.group(1)
            
            # Clean up any non-JSON text
            llm_response = re.sub(r'^[^{]*', '', llm_response)
            llm_response = re.sub(r'[^}]*$', '', llm_response)
            
            result = json.loads(llm_response)
            
            # Validate result
            if not isinstance(result, dict):
                raise ValueError("LLM response is not a dictionary")
            
            if "industry" not in result or "sub_industry" not in result:
                raise ValueError("LLM response missing required fields")
            
            # Ensure industry is in our list
            if result["industry"] not in self.industries:
                # Find closest match
                for industry in self.industries:
                    if industry.lower() in result["industry"].lower():
                        result["industry"] = industry
                        break
                else:
                    # Default to most likely industry
                    result["industry"] = "Technology"
            
            # Ensure confidence is a float
            if "confidence" not in result or not isinstance(result["confidence"], (int, float)):
                result["confidence"] = 0.7
            
            # Ensure related_industries is a list
            if "related_industries" not in result or not isinstance(result["related_industries"], list):
                result["related_industries"] = []
            
            logger.info(f"Industry detected: {result['industry']}/{result['sub_industry']} (confidence: {result['confidence']})")
            return result
        except asyncio.TimeoutError:
            logger.warning(f"LLM industry detection timed out after {timeout}s")
            return self._fallback_industry_detection(combined_text)
        except Exception as e:
            logger.warning(f"LLM industry detection failed: {str(e)}")
            return self._fallback_industry_detection(combined_text)
    
    def _fallback_industry_detection(self, combined_text: str) -> Dict[str, Any]:
        """Fallback method for industry detection using keyword matching"""
        logger.info("Using fallback industry detection")
        
        # Use keyword matching
        industry_scores = {}
        for industry, sub_industries in self.industries.items():
            # Count occurrences of industry name in text
            industry_count = combined_text.lower().count(industry.lower())
            industry_scores[industry] = industry_count * 10  # Weight the main industry more
            
            # Count occurrences of sub-industries
            for sub_industry in sub_industries:
                sub_count = combined_text.lower().count(sub_industry.lower())
                industry_scores[industry] += sub_count
        
        # Find industry with highest score
        if industry_scores:
            top_industry = max(industry_scores.items(), key=lambda x: x[1])[0]
            
            # Find most mentioned sub-industry
            sub_industry_scores = {}
            for sub_industry in self.industries[top_industry]:
                sub_count = combined_text.lower().count(sub_industry.lower())
                sub_industry_scores[sub_industry] = sub_count
            
            top_sub_industry = max(sub_industry_scores.items(), key=lambda x: x[1])[0] if sub_industry_scores else self.industries[top_industry][0]
            
            # Find related industries (next 2 highest scores)
            related = sorted(industry_scores.items(), key=lambda x: x[1], reverse=True)[1:3]
            related_industries = [ind for ind, _ in related if ind != top_industry]
            
            logger.info(f"Fallback industry detection: {top_industry}/{top_sub_industry}")
            return {
                "industry": top_industry,
                "sub_industry": top_sub_industry,
                "confidence": 0.6,  # Lower confidence for keyword-based approach
                "related_industries": related_industries
            }
        else:
            # Last resort
            logger.info("Fallback industry detection defaulting to Technology/Software Development")
            return {
                "industry": "Technology",
                "sub_industry": "Software Development",
                "confidence": 0.3,
                "related_industries": ["E-Commerce", "Marketing"]
            }


class SEOAnalyzer:
    def __init__(self, config: ConfigManager, api_hub: APIHub):
        self.config = config
        self.api_hub = api_hub
    
    async def analyze(self, url: str, website_data: Dict[str, Any], industry: str, sub_industry: str, api_data: Dict[str, Any], timeout: int = None) -> Dict[str, Any]:
        if timeout is None:
            timeout = DEFAULT_ANALYZER_TIMEOUT
            
        logger.info(f"Starting SEO analysis for {url}")
        start_time = time.time()
        
        # Extract relevant data
        title = website_data.get("title", "")
        meta_description = website_data.get("meta_description", "")
        meta_keywords = website_data.get("meta_keywords", "")
        headings = website_data.get("headings", {})
        text = website_data.get("text", "")
        
        # Get Google Trends data
        google_trends = api_data.get("google_trends", {})
        
        # Generate keywords based on industry and content
        keywords_prompt = f"""
        Based on the following website information and industry, identify:
        1. 5 primary high-volume keywords
        2. 10 long-tail keyword opportunities
        3. 3 emerging search behaviors (like voice search patterns)
        4. 5 recommended SEO tactics specific to this site
        
        Website URL: {url}
        Title: {title}
        Meta Description: {meta_description}
        Industry: {industry}
        Sub-industry: {sub_industry}
        
        Return ONLY a JSON object with this exact format:
        {{
            "primary_keywords": [
                {{
                    "keyword": "main keyword 1",
                    "search_volume": 12000,
                    "competition": "High/Medium/Low",
                    "trend": "Up 15% YoY"
                }},
                ...
            ],
            "long_tail_opportunities": [
                {{
                    "keyword": "specific long tail keyword 1",
                    "search_volume": 1200,
                    "competition": "Low",
                    "trend": "Stable"
                }},
                ...
            ],
            "emerging_search_behaviors": [
                {{
                    "behavior": "Voice search for product comparisons",
                    "growth_rate": 0.35,
                    "platforms": ["Google Assistant", "Siri"]
                }},
                ...
            ],
            "seo_tactics": [
                {{
                    "tactic": "Implement FAQ Schema",
                    "potential_impact": "High",
                    "implementation_difficulty": "Low"
                }},
                ...
            ]
        }}
        """
        
        try:
            seo_analysis = await asyncio.wait_for(
                self.api_hub.ask_llm(keywords_prompt),
                timeout=timeout
            )
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', seo_analysis, re.DOTALL)
            if json_match:
                seo_analysis = json_match.group(1)
            
            # Clean up any non-JSON text
            seo_analysis = re.sub(r'^[^{]*', '', seo_analysis)
            seo_analysis = re.sub(r'[^}]*$', '', seo_analysis)
            
            result = json.loads(seo_analysis)
            
            # Enhance with Google Trends data if available
            if google_trends and "interest_over_time" in google_trends:
                for keyword_list in ["primary_keywords", "long_tail_opportunities"]:
                    for i, keyword_data in enumerate(result.get(keyword_list, [])):
                        keyword = keyword_data["keyword"]
                        # Check if we have trend data for this keyword or similar
                        for trend_keyword, trend_data in google_trends["interest_over_time"].items():
                            if keyword.lower() in trend_keyword.lower() or trend_keyword.lower() in keyword.lower():
                                result[keyword_list][i]["trend"] = f"{'Up' if trend_data['trend'] == 'Up' else 'Down'} {abs(int(trend_data['growth_rate']*100))}% YoY"
                                break
            
            logger.info(f"SEO analysis completed in {time.time() - start_time:.2f}s")
            return result
        except asyncio.TimeoutError:
            logger.warning(f"SEO analysis timed out after {timeout}s")
            return self._generate_fallback_seo_analysis(text)
        except Exception as e:
            logger.warning(f"SEO analysis failed: {str(e)}")
            return self._generate_fallback_seo_analysis(text)
    
    def _generate_fallback_seo_analysis(self, text: str) -> Dict[str, Any]:
        """Generate fallback SEO analysis when LLM fails"""
        logger.info("Generating fallback SEO analysis")
        
        # Fallback: Generate basic SEO analysis
        words = re.findall(r'\b\w+\b', text.lower())
        word_freq = Counter(words)
        common_words = set(['the', 'and', 'or', 'in', 'on', 'at', 'to', 'a', 'an', 'for', 'with', 'by', 'is', 'are', 'was', 'were'])
        keywords = [word for word, count in word_freq.most_common(20) if word not in common_words and len(word) > 3]
        
        primary_keywords = []
        for i, keyword in enumerate(keywords[:5]):
            primary_keywords.append({
                "keyword": keyword,
                "search_volume": random.randint(1000, 10000),
                "competition": random.choice(["High", "Medium", "Low"]),
                "trend": random.choice(["Up 10% YoY", "Down 5% YoY", "Stable"])
            })
        
            long_tail = []
        for i in range(5):
            if i < len(keywords) - 1:
                long_tail.append({
                    "keyword": f"{keywords[i]} {keywords[i+1]}",
                    "search_volume": random.randint(100, 1000),
                    "competition": "Low",
                    "trend": random.choice(["Up 20% YoY", "Stable", "New Opportunity"])
                })
        
        return {
            "primary_keywords": primary_keywords,
            "long_tail_opportunities": long_tail,
            "emerging_search_behaviors": [
                {
                    "behavior": "Voice search questions",
                    "growth_rate": 0.3,
                    "platforms": ["Google Assistant", "Alexa"]
                }
            ],
            "seo_tactics": [
                {
                    "tactic": "Improve meta descriptions",
                    "potential_impact": "Medium",
                    "implementation_difficulty": "Low"
                },
                {
                    "tactic": "Add more content around primary keywords",
                    "potential_impact": "High",
                    "implementation_difficulty": "Medium"
                }
            ],
            "is_fallback_data": True
        }


class DesignAnalyzer:
    def __init__(self, config: ConfigManager, api_hub: APIHub):
        self.config = config
        self.api_hub = api_hub
    
    async def analyze(self, url: str, website_data: Dict[str, Any], industry: str, sub_industry: str, api_data: Dict[str, Any], timeout: int = None) -> Dict[str, Any]:
        if timeout is None:
            timeout = DEFAULT_ANALYZER_TIMEOUT
            
        logger.info(f"Starting design analysis for {url}")
        start_time = time.time()
        
        # Extract relevant data
        colors = website_data.get("colors", [])
        google_fonts = website_data.get("google_fonts", [])
        
        # Get Google Fonts data from API
        google_fonts_data = api_data.get("google_fonts", [])
        
        # Get Pinterest trends for visual inspiration
        pinterest_trends = api_data.get("pinterest_trends", [])
        
        # Generate design analysis based on industry and extracted data
        design_prompt = f"""
        Based on the following website information and industry, analyze the design trends:
        
        Website URL: {url}
        Industry: {industry}
        Sub-industry: {sub_industry}
        Extracted colors: {colors}
        Google Fonts detected: {google_fonts}
        
        Provide:
        1. 2-3 trending color palettes for this industry
        2. Typography trends relevant to this industry
        3. Current layout patterns that are effective
        4. Visual expectations customers have for this type of website
        
        Return ONLY a JSON object with this exact format:
        {{
            "color_palettes": [
                {{
                    "palette_name": "Earth Tones 2025",
                    "colors": ["#5E503F", "#49111C", "#0A0908", "#A9927D", "#F2F4F3"],
                    "usage_percentage": 0.38
                }},
                ...
            ],
            "typography_trends": [
                {{
                    "trend": "Sans-serif minimalism",
                    "popular_fonts": ["Montserrat", "Open Sans", "Roboto"],
                    "usage_growth": 0.22
                }},
                ...
            ],
            "layout_patterns": [
                {{
                    "pattern": "Asymmetric product grids",
                    "adoption_rate": 0.45,
                    "user_engagement_impact": "Medium"
                }},
                ...
            ],
            "visual_expectations": [
                {{
                    "expectation": "Video demonstrations for each product",
                    "consumer_demand": "High",
                    "implementation_priority": "Medium"
                }},
                ...
            ]
        }}
        """
        
        try:
            design_analysis = await asyncio.wait_for(
                self.api_hub.ask_llm(design_prompt),
                timeout=timeout
            )
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', design_analysis, re.DOTALL)
            if json_match:
                design_analysis = json_match.group(1)
            
            # Clean up any non-JSON text
            design_analysis = re.sub(r'^[^{]*', '', design_analysis)
            design_analysis = re.sub(r'[^}]*$', '', design_analysis)
            
            result = json.loads(design_analysis)
            
            # Enhance with Google Fonts data if available
            if google_fonts_data:
                for i, typography in enumerate(result.get("typography_trends", [])):
                    # Add popularity data for fonts if available
                    popular_fonts = typography.get("popular_fonts", [])
                    for j, font in enumerate(popular_fonts):
                        for google_font in google_fonts_data:
                            if google_font.get("family", "").lower() == font.lower():
                                # Font found in Google Fonts data
                                popular_fonts[j] = f"{font} (Popular)"
                                break
            
            logger.info(f"Design analysis completed in {time.time() - start_time:.2f}s")
            return result
        except asyncio.TimeoutError:
            logger.warning(f"Design analysis timed out after {timeout}s")
            return self._generate_fallback_design_analysis()
        except Exception as e:
            logger.warning(f"Design analysis failed: {str(e)}")
            return self._generate_fallback_design_analysis()
    
    def _generate_fallback_design_analysis(self) -> Dict[str, Any]:
        """Generate fallback design analysis when LLM fails"""
        logger.info("Generating fallback design analysis")
        
        # Fallback: Generate basic design analysis
        return {
            "color_palettes": [
                {
                    "palette_name": "Industry Standard",
                    "colors": ["#0077B6", "#00B4D8", "#90E0EF", "#CAF0F8", "#FFFFFF"],
                    "usage_percentage": 0.45
                },
                {
                    "palette_name": "Modern Minimal",
                    "colors": ["#2B2D42", "#8D99AE", "#EDF2F4", "#EF233C", "#D90429"],
                    "usage_percentage": 0.30
                }
            ],
            "typography_trends": [
                {
                    "trend": "Sans-serif clean",
                    "popular_fonts": ["Roboto", "Open Sans", "Montserrat"],
                    "usage_growth": 0.25
                },
                {
                    "trend": "Mixed serif and sans-serif",
                    "popular_fonts": ["Playfair Display", "Roboto", "Lato"],
                    "usage_growth": 0.15
                }
            ],
            "layout_patterns": [
                {
                    "pattern": "Card-based content",
                    "adoption_rate": 0.65,
                    "user_engagement_impact": "High"
                },
                {
                    "pattern": "Full-width hero sections",
                    "adoption_rate": 0.80,
                    "user_engagement_impact": "High"
                },
                {
                    "pattern": "Sticky navigation",
                    "adoption_rate": 0.55,
                    "user_engagement_impact": "Medium"
                }
            ],
            "visual_expectations": [
                {
                    "expectation": "High-quality imagery",
                    "consumer_demand": "High",
                    "implementation_priority": "High"
                },
                {
                    "expectation": "Mobile-friendly design",
                    "consumer_demand": "Very High",
                    "implementation_priority": "High"
                }
            ],
            "is_fallback_data": True
        }


class ContentAnalyzer:
    def __init__(self, config: ConfigManager, api_hub: APIHub):
        self.config = config
        self.api_hub = api_hub
    
    async def analyze(self, url: str, website_data: Dict[str, Any], industry: str, sub_industry: str, api_data: Dict[str, Any], timeout: int = None) -> Dict[str, Any]:
        if timeout is None:
            timeout = DEFAULT_ANALYZER_TIMEOUT
            
        logger.info(f"Starting content analysis for {url}")
        start_time = time.time()
        
        # Extract relevant data
        text = website_data.get("text", "")
        title = website_data.get("title", "")
        headings = website_data.get("headings", {})
        
        # Get news and social data
        news_data = api_data.get("news", [])
        reddit_data = api_data.get("reddit", [])
        twitter_data = api_data.get("twitter", [])
        youtube_data = api_data.get("youtube", [])
        
        # Prepare news titles and social content for analysis
        news_titles = [item.get("title", "") for item in news_data]
        reddit_titles = [item.get("title", "") for item in reddit_data]
        twitter_texts = [item.get("text", "") for item in twitter_data]
        youtube_titles = [item.get("title", "") for item in youtube_data]
        
        # Combine for trend analysis
        all_content = news_titles + reddit_titles + twitter_texts + youtube_titles
        
        # Generate content analysis based on industry and collected data
        content_prompt = f"""
        Based on the following website information, industry, and trending content, analyze content and messaging trends:
        
        Website URL: {url}
        Industry: {industry}
        Sub-industry: {sub_industry}
        Website Title: {title}
        
        Sample of current trending content in this industry:
        {all_content[:15]}
        
        Provide:
        1. Tone of voice trends in this industry
        2. Effective persuasive frameworks
        3. Popular content types and formats
        
        Return ONLY a JSON object with this exact format:
        {{
            "tone_of_voice": [
                {{
                    "trend": "Authentic and transparent",
                    "effectiveness": "High",
                    "audience_response": "Strongly positive"
                }},
                ...
            ],
            "persuasive_frameworks": [
                {{
                    "framework": "Sustainability storytelling",
                    "effectiveness": 0.75,
                    "best_for": ["Brand loyalty", "Premium positioning"]
                }},
                ...
            ],
            "content_types": [
                {{
                    "type": "User-generated styling videos",
                    "performance_metric": "4.2x higher conversion",
                    "platform_fit": ["Instagram", "TikTok"]
                }},
                ...
            ]
        }}
        """
        
        try:
            content_analysis = await asyncio.wait_for(
                self.api_hub.ask_llm(content_prompt),
                timeout=timeout
            )
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', content_analysis, re.DOTALL)
            if json_match:
                content_analysis = json_match.group(1)
            
            # Clean up any non-JSON text
            content_analysis = re.sub(r'^[^{]*', '', content_analysis)
            content_analysis = re.sub(r'[^}]*$', '', content_analysis)
            
            result = json.loads(content_analysis)
            logger.info(f"Content analysis completed in {time.time() - start_time:.2f}s")
            return result
        except asyncio.TimeoutError:
            logger.warning(f"Content analysis timed out after {timeout}s")
            return self._generate_fallback_content_analysis()
        except Exception as e:
            logger.warning(f"Content analysis failed: {str(e)}")
            return self._generate_fallback_content_analysis()
    
    def _generate_fallback_content_analysis(self) -> Dict[str, Any]:
        """Generate fallback content analysis when LLM fails"""
        logger.info("Generating fallback content analysis")
        
        # Fallback: Generate basic content analysis
        return {
            "tone_of_voice": [
                {
                    "trend": "Professional and authoritative",
                    "effectiveness": "Medium",
                    "audience_response": "Positive for B2B"
                },
                {
                    "trend": "Conversational and friendly",
                    "effectiveness": "High",
                    "audience_response": "Positive for B2C"
                }
            ],
            "persuasive_frameworks": [
                {
                    "framework": "Problem-solution-benefit",
                    "effectiveness": 0.8,
                    "best_for": ["Direct response", "Product marketing"]
                },
                {
                    "framework": "Social proof and testimonials",
                    "effectiveness": 0.75,
                    "best_for": ["Trust building", "Conversion optimization"]
                }
            ],
            "content_types": [
                {
                    "type": "How-to guides and tutorials",
                    "performance_metric": "2x higher engagement",
                    "platform_fit": ["Blog", "YouTube"]
                },
                {
                    "type": "Short-form video content",
                    "performance_metric": "3x higher sharing rate",
                    "platform_fit": ["Instagram", "TikTok"]
                },
                {
                    "type": "Interactive tools and calculators",
                    "performance_metric": "4x higher lead generation",
                    "platform_fit": ["Website", "Landing pages"]
                }
            ],
            "is_fallback_data": True
        }


class AdPlatformAnalyzer:
    def __init__(self, config: ConfigManager, api_hub: APIHub):
        self.config = config
        self.api_hub = api_hub
    
    async def analyze(self, url: str, website_data: Dict[str, Any], industry: str, sub_industry: str, api_data: Dict[str, Any], timeout: int = None) -> Dict[str, Any]:
        if timeout is None:
            timeout = DEFAULT_ANALYZER_TIMEOUT
            
        logger.info(f"Starting ad platform analysis for {url}")
        start_time = time.time()
        
        # Get Facebook ads data
        facebook_ads = api_data.get("facebook_ads", [])
        
        # Generate ad platform analysis based on industry
        ad_prompt = f"""
        Based on the following website information and industry, analyze advertising platform trends:
        
        Website URL: {url}
        Industry: {industry}
        Sub-industry: {sub_industry}
        
        Provide:
        1. Recommended advertising platforms for this industry
        2. Effective ad formats
        3. Budget expectations and allocations
        
        Return ONLY a JSON object with this exact format:
        {{
            "recommended_platforms": [
                {{
                    "platform": "Instagram",
                    "fit_score": 0.89,
                    "target_demographics": ["25-34 female", "Urban professionals"],
                    "key_strengths": ["Visual showcase", "Shopping integration"]
                }},
                ...
            ],
            "ad_formats": [
                {{
                    "format": "Collection ads",
                    "effectiveness": "High",
                    "cost_efficiency": "Medium",
                    "best_platforms": ["Facebook", "Instagram"]
                }},
                ...
            ],
            "budget_expectations": {{
                "industry_average_cpc": 1.28,
                "recommended_monthly_spend": "$15,000-$25,000",
                "budget_allocation": [
                    {{"platform": "Instagram", "percentage": 40}},
                    {{"platform": "Google Search", "percentage": 30}},
                    {{"platform": "TikTok", "percentage": 20}},
                    {{"platform": "Pinterest", "percentage": 10}}
                ]
            }}
        }}
        """
        
        try:
            ad_analysis = await asyncio.wait_for(
                self.api_hub.ask_llm(ad_prompt),
                timeout=timeout
            )
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', ad_analysis, re.DOTALL)
            if json_match:
                ad_analysis = json_match.group(1)
            
            # Clean up any non-JSON text
            ad_analysis = re.sub(r'^[^{]*', '', ad_analysis)
            ad_analysis = re.sub(r'[^}]*$', '', ad_analysis)
            
            result = json.loads(ad_analysis)
            logger.info(f"Ad platform analysis completed in {time.time() - start_time:.2f}s")
            return result
        except asyncio.TimeoutError:
            logger.warning(f"Ad platform analysis timed out after {timeout}s")
            return self._generate_fallback_ad_analysis(industry)
        except Exception as e:
            logger.warning(f"Ad platform analysis failed: {str(e)}")
            return self._generate_fallback_ad_analysis(industry)
    
    def _generate_fallback_ad_analysis(self, industry: str) -> Dict[str, Any]:
        """Generate fallback ad platform analysis when LLM fails"""
        logger.info("Generating fallback ad platform analysis")
        
        # Fallback: Generate basic ad platform analysis
        return {
            "recommended_platforms": [
                {
                    "platform": "Google Search",
                    "fit_score": 0.85,
                    "target_demographics": ["All ages", "Intent-based"],
                    "key_strengths": ["High intent", "Keyword targeting"]
                },
                {
                    "platform": "Facebook",
                    "fit_score": 0.80,
                    "target_demographics": ["25-54", "Interest-based"],
                    "key_strengths": ["Detailed targeting", "Large audience"]
                },
                {
                    "platform": "Instagram",
                    "fit_score": 0.75,
                    "target_demographics": ["18-34", "Visual focus"],
                    "key_strengths": ["Visual showcase", "Engagement"]
                }
            ],
            "ad_formats": [
                {
                    "format": "Search ads",
                    "effectiveness": "High",
                    "cost_efficiency": "Medium",
                    "best_platforms": ["Google", "Bing"]
                },
                {
                    "format": "Image ads",
                    "effectiveness": "Medium",
                    "cost_efficiency": "High",
                    "best_platforms": ["Facebook", "Instagram", "Display Network"]
                },
                {
                    "format": "Video ads",
                    "effectiveness": "High",
                    "cost_efficiency": "Low",
                    "best_platforms": ["YouTube", "Instagram", "TikTok"]
                }
            ],
            "budget_expectations": {
                "industry_average_cpc": 1.50,
                "recommended_monthly_spend": "$5,000-$15,000",
                "budget_allocation": [
                    {"platform": "Google Search", "percentage": 40},
                    {"platform": "Facebook/Instagram", "percentage": 35},
                    {"platform": "Display/Remarketing", "percentage": 15},
                    {"platform": "LinkedIn/Industry Specific", "percentage": 10}
                ]
            },
            "is_fallback_data": True
        }


class SustainabilityAnalyzer:
    def __init__(self, config: ConfigManager, api_hub: APIHub):
        self.config = config
        self.api_hub = api_hub
    
    async def analyze(self, url: str, website_data: Dict[str, Any], industry: str, sub_industry: str, api_data: Dict[str, Any], timeout: int = None) -> Dict[str, Any]:
        if timeout is None:
            timeout = DEFAULT_ANALYZER_TIMEOUT
            
        logger.info(f"Starting sustainability analysis for {url}")
        start_time = time.time()
        
        # Extract relevant data
        text = website_data.get("text", "")
        
        # Get news data for sustainability trends
        news_data = api_data.get("news", [])
        
        # Generate sustainability analysis based on industry
        sustainability_prompt = f"""
        Based on the following website information and industry, analyze sustainability and ethical marketing trends:
        
        Website URL: {url}
        Industry: {industry}
        Sub-industry: {sub_industry}
        
        Provide:
        1. Relevant sustainability certifications for this industry
        2. Consumer demands around sustainability
        3. Effective green marketing angles
        
        Return ONLY a JSON object with this exact format:
        {{
            "certifications": [
                {{
                    "name": "Global Organic Textile Standard (GOTS)",
                    "relevance": "High",
                    "consumer_recognition": 0.65,
                    "implementation_complexity": "Medium"
                }},
                ...
            ],
            "consumer_demands": [
                {{
                    "demand": "Supply chain transparency",
                    "growth_rate": 0.38,
                    "audience_segments": ["Millennials", "Conscious consumers"]
                }},
                ...
            ],
            "green_marketing_angles": [
                {{
                    "angle": "Carbon-neutral shipping",
                    "effectiveness": "Medium",
                    "differentiation_potential": "High",
                    "implementation_difficulty": "Medium"
                }},
                ...
            ]
        }}
        """
        
        try:
            sustainability_analysis = await asyncio.wait_for(
                self.api_hub.ask_llm(sustainability_prompt),
                timeout=timeout
            )
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', sustainability_analysis, re.DOTALL)
            if json_match:
                sustainability_analysis = json_match.group(1)
            
            # Clean up any non-JSON text
            sustainability_analysis = re.sub(r'^[^{]*', '', sustainability_analysis)
            sustainability_analysis = re.sub(r'[^}]*$', '', sustainability_analysis)
            
            result = json.loads(sustainability_analysis)
            logger.info(f"Sustainability analysis completed in {time.time() - start_time:.2f}s")
            return result
        except asyncio.TimeoutError:
            logger.warning(f"Sustainability analysis timed out after {timeout}s")
            return self._generate_fallback_sustainability_analysis()
        except Exception as e:
            logger.warning(f"Sustainability analysis failed: {str(e)}")
            return self._generate_fallback_sustainability_analysis()
    
    def _generate_fallback_sustainability_analysis(self) -> Dict[str, Any]:
        """Generate fallback sustainability analysis when LLM fails"""
        logger.info("Generating fallback sustainability analysis")
        
        # Fallback: Generate basic sustainability analysis
        return {
            "certifications": [
                {
                    "name": "B Corp Certification",
                    "relevance": "Medium",
                    "consumer_recognition": 0.45,
                    "implementation_complexity": "High"
                },
                {
                    "name": "Carbon Trust Standard",
                    "relevance": "Medium",
                    "consumer_recognition": 0.35,
                    "implementation_complexity": "Medium"
                }
            ],
            "consumer_demands": [
                {
                    "demand": "Environmental responsibility",
                    "growth_rate": 0.25,
                    "audience_segments": ["Millennials", "Gen Z", "Eco-conscious consumers"]
                },
                {
                    "demand": "Ethical business practices",
                    "growth_rate": 0.30,
                    "audience_segments": ["Educated professionals", "Urban consumers"]
                }
            ],
            "green_marketing_angles": [
                {
                    "angle": "Sustainable materials/ingredients",
                    "effectiveness": "High",
                    "differentiation_potential": "Medium",
                    "implementation_difficulty": "Medium"
                },
                {
                    "angle": "Reduced packaging",
                    "effectiveness": "Medium",
                    "differentiation_potential": "Medium",
                    "implementation_difficulty": "Low"
                }
            ],
            "is_fallback_data": True
        }


class ConsumerBehaviorAnalyzer:
    def __init__(self, config: ConfigManager, api_hub: APIHub):
        self.config = config
        self.api_hub = api_hub
    
    async def analyze(self, url: str, website_data: Dict[str, Any], industry: str, sub_industry: str, api_data: Dict[str, Any], timeout: int = None) -> Dict[str, Any]:
        if timeout is None:
            timeout = DEFAULT_ANALYZER_TIMEOUT
            
        logger.info(f"Starting consumer behavior analysis for {url}")
        start_time = time.time()
        
        # Generate consumer behavior analysis based on industry
        consumer_prompt = f"""
        Based on the following website information and industry, analyze consumer behavior insights:
        
        Website URL: {url}
        Industry: {industry}
        Sub-industry: {sub_industry}
        
        Provide:
        1. Key demographic segments for this industry
        2. Psychographic profiles of typical customers
        3. Primary motivators for purchase
        4. Common objections in the buying process
        
        Return ONLY a JSON object with this exact format:
        {{
            "demographics": [
                {{
                    "segment": "Urban professionals 25-34",
                    "share_of_market": 0.32,
                    "growth_trend": "Stable",
                    "spending_power": "High"
                }},
                ...
            ],
            "psychographics": [
                {{
                    "segment": "Eco-conscious fashionistas",
                    "key_values": ["Sustainability", "Quality", "Uniqueness"],
                    "information_sources": ["Social media", "Influencers", "Sustainability blogs"]
                }},
                ...
            ],
            "motivators": [
                {{
                    "motivator": "Self-expression through unique style",
                    "strength": "High",
                    "activation_channels": ["Visual social platforms", "Personalization features"]
                }},
                ...
            ],
            "objections": [
                {{
                    "objection": "Price sensitivity",
                    "frequency": "High",
                    "counter_strategies": ["Value communication", "Quality emphasis", "Loyalty programs"]
                }},
                ...
            ]
        }}
        """
        
        try:
            consumer_analysis = await asyncio.wait_for(
                self.api_hub.ask_llm(consumer_prompt),
                timeout=timeout
            )
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', consumer_analysis, re.DOTALL)
            if json_match:
                consumer_analysis = json_match.group(1)
            
            # Clean up any non-JSON text
            consumer_analysis = re.sub(r'^[^{]*', '', consumer_analysis)
            consumer_analysis = re.sub(r'[^}]*$', '', consumer_analysis)
            
            result = json.loads(consumer_analysis)
            logger.info(f"Consumer behavior analysis completed in {time.time() - start_time:.2f}s")
            return result
        except asyncio.TimeoutError:
            logger.warning(f"Consumer behavior analysis timed out after {timeout}s")
            return self._generate_fallback_consumer_analysis()
        except Exception as e:
            logger.warning(f"Consumer behavior analysis failed: {str(e)}")
            return self._generate_fallback_consumer_analysis()
    
    def _generate_fallback_consumer_analysis(self) -> Dict[str, Any]:
        """Generate fallback consumer behavior analysis when LLM fails"""
        logger.info("Generating fallback consumer behavior analysis")
        
        # Fallback: Generate basic consumer behavior analysis
        return {
            "demographics": [
                {
                    "segment": "Adults 25-45",
                    "share_of_market": 0.45,
                    "growth_trend": "Stable",
                    "spending_power": "Medium to High"
                },
                {
                    "segment": "Young professionals 22-35",
                    "share_of_market": 0.30,
                    "growth_trend": "Growing",
                    "spending_power": "Medium"
                }
            ],
            "psychographics": [
                {
                    "segment": "Value-conscious pragmatists",
                    "key_values": ["Quality", "Reliability", "Value for money"],
                    "information_sources": ["Review sites", "Comparison tools", "Word of mouth"]
                },
                {
                    "segment": "Early adopters",
                    "key_values": ["Innovation", "Status", "Uniqueness"],
                    "information_sources": ["Tech blogs", "Social media", "Industry publications"]
                }
            ],
            "motivators": [
                {
                    "motivator": "Problem solving",
                    "strength": "High",
                    "activation_channels": ["Search engines", "Educational content", "Comparison tools"]
                },
                {
                    "motivator": "Social validation",
                    "strength": "Medium",
                    "activation_channels": ["Reviews", "Testimonials", "Social proof"]
                }
            ],
            "objections": [
                {
                    "objection": "Price concerns",
                    "frequency": "High",
                    "counter_strategies": ["Value demonstration", "ROI calculation", "Tiered pricing"]
                },
                {
                    "objection": "Trust and credibility",
                    "frequency": "Medium",
                    "counter_strategies": ["Social proof", "Guarantees", "Transparent policies"]
                }
            ],
            "is_fallback_data": True
        }


class CompetitorAnalyzer:
    def __init__(self, config: ConfigManager, api_hub: APIHub):
        self.config = config
        self.api_hub = api_hub
    
    async def analyze(self, url: str, website_data: Dict[str, Any], industry: str, sub_industry: str, api_data: Dict[str, Any], timeout: int = None) -> Dict[str, Any]:
        if timeout is None:
            timeout = DEFAULT_ANALYZER_TIMEOUT
            
        logger.info(f"Starting competitor analysis for {url}")
        start_time = time.time()
        
        # Extract domain
        domain = website_data.get("domain", "")
        
        # Extract keywords from website data
        text = website_data.get("text", "")
        title = website_data.get("title", "")
        meta_description = website_data.get("meta_description", "")
        meta_keywords = website_data.get("meta_keywords", "")
        
        # Extract potential keywords for competitor search
        keywords = []
        if meta_keywords:
            keywords.extend(meta_keywords.split(","))
        
        # Add keywords from title and description
        if title:
            keywords.append(title)
        if meta_description:
            keywords.append(meta_description)
        
        # Clean up keywords
        cleaned_keywords = []
        for keyword in keywords:
            keyword = keyword.strip()
            if keyword and len(keyword) > 3:
                cleaned_keywords.append(keyword)
        
        # Search for competitors using the API Hub
        competitors = await self.api_hub.search_competitors(domain, industry, cleaned_keywords, timeout=timeout/2)
        
        # Generate competitor analysis based on industry and domain
        competitor_prompt = f"""
        Based on the following website information and industry, identify and analyze key competitors:
        
        Website URL: {url}
        Domain: {domain}
        Industry: {industry}
        Sub-industry: {sub_industry}
        
        Provide:
        1. Top 3-5 competitors in this space
        2. Their strengths and weaknesses
        3. Opportunities based on competitor gaps
        4. SEO advantages they might have
        5. Content gaps that could be exploited
        
        Return ONLY a JSON object with this exact format:
        {{
            "competitors": [
                {{
                    "name": "Competitor A",
                    "website": "competitora.com",
                    "strengths": ["Strong brand recognition", "Wide product range"],
                    "weaknesses": ["Poor mobile experience", "Limited payment options"],
                    "market_position": "Market leader"
                }},
                ...
            ],
            "competitive_landscape": {{
                "saturation_level": "High",
                "barrier_to_entry": "Medium",
                "key_differentiators": ["Price", "Quality", "Service speed"]
            }},
            "opportunity_gaps": [
                {{
                    "gap": "Personalized customer experience",
                    "competitor_coverage": "Low",
                    "potential_impact": "High"
                }},
                ...
            ],
            "seo_advantages": [
                "Higher domain authority",
                "More backlinks from industry publications",
                "Better on-page optimization"
            ],
            "content_gaps": [
                "In-depth tutorials",
                "Industry research reports",
                "Customer success stories"
            ],
            "ranking_comparison": {{
                "keyword1": {{"competitor": 1, "client": 5}},
                "keyword2": {{"competitor": 3, "client": 10}}
            }}
        }}
        """
        
        try:
            competitor_analysis = await asyncio.wait_for(
                self.api_hub.ask_llm(competitor_prompt),
                timeout=timeout/2
            )
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', competitor_analysis, re.DOTALL)
            if json_match:
                competitor_analysis = json_match.group(1)
            
            # Clean up any non-JSON text
            competitor_analysis = re.sub(r'^[^{]*', '', competitor_analysis)
            competitor_analysis = re.sub(r'[^}]*$', '', competitor_analysis)
            
            result = json.loads(competitor_analysis)
            
            # Enhance with real competitor data if available
            if competitors:
                # Replace the LLM-generated competitors with real ones
                result["competitors"] = competitors
            
            logger.info(f"Competitor analysis completed in {time.time() - start_time:.2f}s")
            return result
        except asyncio.TimeoutError:
            logger.warning(f"Competitor analysis timed out after {timeout}s")
            # Use real competitors if available, otherwise fallback
            if competitors:
                return {
                    "competitors": competitors,
                    "competitive_landscape": {
                        "saturation_level": "Medium",
                        "barrier_to_entry": "Medium",
                        "key_differentiators": ["Price", "Features", "Support quality"]
                    },
                    "opportunity_gaps": [
                        {
                            "gap": "Premium service tier",
                            "competitor_coverage": "Low",
                            "potential_impact": "Medium"
                        },
                        {
                            "gap": "Mobile-first experience",
                            "competitor_coverage": "Medium",
                            "potential_impact": "High"
                        }
                    ],
                    "seo_advantages": [
                        "Higher domain authority",
                        "More backlinks from industry publications",
                        "Better on-page optimization"
                    ],
                    "content_gaps": [
                        "In-depth tutorials",
                        "Industry research reports",
                        "Customer success stories"
                    ],
                    "ranking_comparison": {
                        "main industry keyword": {"competitor": 1, "client": 5},
                        "secondary keyword": {"competitor": 3, "client": 10}
                    }
                }
            else:
                return self._generate_fallback_competitor_analysis(industry)
        except Exception as e:
            logger.warning(f"Competitor analysis failed: {str(e)}")
            # Use real competitors if available, otherwise fallback
            if competitors:
                return {
                    "competitors": competitors,
                    "competitive_landscape": {
                        "saturation_level": "Medium",
                        "barrier_to_entry": "Medium",
                        "key_differentiators": ["Price", "Features", "Support quality"]
                    },
                    "opportunity_gaps": [
                        {
                            "gap": "Premium service tier",
                            "competitor_coverage": "Low",
                            "potential_impact": "Medium"
                        },
                        {
                            "gap": "Mobile-first experience",
                            "competitor_coverage": "Medium",
                            "potential_impact": "High"
                        }
                    ],
                    "seo_advantages": [
                        "Higher domain authority",
                        "More backlinks from industry publications",
                        "Better on-page optimization"
                    ],
                    "content_gaps": [
                        "In-depth tutorials",
                        "Industry research reports",
                        "Customer success stories"
                    ],
                    "ranking_comparison": {
                        "main industry keyword": {"competitor": 1, "client": 5},
                        "secondary keyword": {"competitor": 3, "client": 10}
                    }
                }
            else:
                return self._generate_fallback_competitor_analysis(industry)
    
    def _generate_fallback_competitor_analysis(self, industry: str) -> Dict[str, Any]:
        """Generate fallback competitor analysis when LLM fails"""
        logger.info("Generating fallback competitor analysis")
        
        # Fallback: Generate basic competitor analysis
        return {
            "competitors": [
                {
                    "name": f"Leading {industry} Provider",
                    "website": f"leading{industry.lower().replace(' ', '')}.com",
                    "strengths": ["Market recognition", "Established customer base"],
                    "weaknesses": ["Higher pricing", "Slower innovation"],
                    "market_position": "Market leader"
                },
                {
                    "name": f"Innovative {industry} Solution",
                    "website": f"innovative{industry.lower().replace(' ', '')}.com",
                    "strengths": ["Cutting-edge features", "Modern design"],
                    "weaknesses": ["Less established", "Limited market reach"],
                    "market_position": "Challenger"
                },
                {
                    "name": f"Budget {industry} Option",
                    "website": f"budget{industry.lower().replace(' ', '')}.com",
                    "strengths": ["Competitive pricing", "Simplicity"],
                    "weaknesses": ["Fewer features", "Limited support"],
                    "market_position": "Budget option"
                }
            ],
            "competitive_landscape": {
                "saturation_level": "Medium",
                "barrier_to_entry": "Medium",
                "key_differentiators": ["Price", "Features", "Support quality"]
            },
            "opportunity_gaps": [
                {
                    "gap": "Premium service tier",
                    "competitor_coverage": "Low",
                    "potential_impact": "Medium"
                },
                {
                    "gap": "Mobile-first experience",
                    "competitor_coverage": "Medium",
                    "potential_impact": "High"
                },
                {
                    "gap": "Sustainability focus",
                    "competitor_coverage": "Low",
                    "potential_impact": "Growing"
                }
            ],
            "seo_advantages": [
                "Higher domain authority",
                "More backlinks from industry publications",
                "Better on-page optimization"
            ],
            "content_gaps": [
                "In-depth tutorials",
                "Industry research reports",
                "Customer success stories"
            ],
            "ranking_comparison": {
                "main industry keyword": {"competitor": 1, "client": 5},
                "secondary keyword": {"competitor": 3, "client": 10}
            },
            "is_fallback_data": True
        }


class LocalSEOAnalyzer:
    def __init__(self, config: ConfigManager, api_hub: APIHub):
        self.config = config
        self.api_hub = api_hub
    
    async def analyze(self, url: str, website_data: Dict[str, Any], industry: str, sub_industry: str, timeout: int = None) -> Dict[str, Any]:
        if timeout is None:
            timeout = DEFAULT_ANALYZER_TIMEOUT
            
        logger.info(f"Starting local SEO analysis for {url}")
        start_time = time.time()
        
        # Extract domain
        domain = website_data.get("domain", "")
        
        # Check for location information in the website
        text = website_data.get("text", "")
        
        # Generate local SEO analysis based on industry and domain
        local_seo_prompt = f"""
        Based on the following website information and industry, analyze local SEO opportunities:
        
        Website URL: {url}
        Domain: {domain}
        Industry: {industry}
        Sub-industry: {sub_industry}
        
        Provide:
        1. Google Business Profile status and optimization suggestions
        2. Local citation opportunities
        3. Reviews strategy recommendations
        
        Return ONLY a JSON object with this exact format:
        {{
            "google_business_profile": {{
                "status": "Missing/Basic/Complete",
                "optimization_suggestions": [
                    "Add more business categories",
                    "Upload more photos",
                    "Complete all contact information"
                ]
            }},
            "local_citations": [
                {{
                    "platform": "Yelp",
                    "importance": "High",
                    "industry_relevance": "High"
                }},
                ...
            ],
            "reviews_strategy": [
                {{
                    "tactic": "Post-purchase email sequence",
                    "potential_impact": "High",
                    "implementation_difficulty": "Low"
                }},
                ...
            ]
        }}
        """
        
        try:
            local_seo_analysis = await asyncio.wait_for(
                self.api_hub.ask_llm(local_seo_prompt),
                timeout=timeout
            )
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', local_seo_analysis, re.DOTALL)
            if json_match:
                local_seo_analysis = json_match.group(1)
            
            # Clean up any non-JSON text
            local_seo_analysis = re.sub(r'^[^{]*', '', local_seo_analysis)
            local_seo_analysis = re.sub(r'[^}]*$', '', local_seo_analysis)
            
            result = json.loads(local_seo_analysis)
            logger.info(f"Local SEO analysis completed in {time.time() - start_time:.2f}s")
            return result
        except asyncio.TimeoutError:
            logger.warning(f"Local SEO analysis timed out after {timeout}s")
            return self._generate_fallback_local_seo_analysis()
        except Exception as e:
            logger.warning(f"Local SEO analysis failed: {str(e)}")
            return self._generate_fallback_local_seo_analysis()
    
    def _generate_fallback_local_seo_analysis(self) -> Dict[str, Any]:
        """Generate fallback local SEO analysis when LLM fails"""
        logger.info("Generating fallback local SEO analysis")
        
        # Fallback: Generate basic local SEO analysis
        return {
            "google_business_profile": {
                "status": "Unknown",
                "optimization_suggestions": [
                    "Create and verify Google Business Profile",
                    "Add complete business information",
                    "Upload high-quality photos",
                    "Add products/services",
                    "Encourage customer reviews"
                ]
            },
            "local_citations": [
                {
                    "platform": "Yelp",
                    "importance": "High",
                    "industry_relevance": "High"
                },
                {
                    "platform": "Yellow Pages",
                    "importance": "Medium",
                    "industry_relevance": "Medium"
                },
                {
                    "platform": "Better Business Bureau",
                    "importance": "High",
                    "industry_relevance": "High"
                },
                {
                    "platform": "Industry-specific directories",
                    "importance": "High",
                    "industry_relevance": "Very High"
                }
            ],
            "reviews_strategy": [
                {
                    "tactic": "Post-purchase email sequence",
                    "potential_impact": "High",
                    "implementation_difficulty": "Low"
                },
                {
                    "tactic": "QR code on receipts/packaging",
                    "potential_impact": "Medium",
                    "implementation_difficulty": "Low"
                },
                {
                    "tactic": "Respond to all reviews (positive and negative)",
                    "potential_impact": "Medium",
                    "implementation_difficulty": "Medium"
                },
                {
                    "tactic": "Showcase positive reviews on website",
                    "potential_impact": "Medium",
                    "implementation_difficulty": "Low"
                }
            ],
            "is_fallback_data": True
        }


class TechnicalSEOAnalyzer:
    def __init__(self, config: ConfigManager, api_hub: APIHub):
        self.config = config
        self.api_hub = api_hub
    
    async def analyze(self, url: str, website_data: Dict[str, Any], timeout: int = None) -> Dict[str, Any]:
        if timeout is None:
            timeout = DEFAULT_ANALYZER_TIMEOUT
            
        logger.info(f"Starting technical SEO analysis for {url}")
        start_time = time.time()
        
        # Extract broken links
        broken_links = website_data.get("broken_links", [])
        
        # Check mobile-friendliness with timeout
        try:
            mobile_friendly_result = await asyncio.wait_for(
                self.api_hub.check_mobile_friendliness(url),
                timeout=timeout/2  # Split timeout between the two API calls
            )
        except asyncio.TimeoutError:
            logger.warning(f"Mobile-friendliness check timed out after {timeout/2}s")
            mobile_friendly_result = {"is_mobile_friendly": False, "issues": ["Check timed out"]}
        except Exception as e:
            logger.warning(f"Mobile-friendliness check failed: {str(e)}")
            mobile_friendly_result = {"is_mobile_friendly": False, "issues": [f"Check failed: {str(e)}"]}
        
        # Check page speed with timeout
        try:
            page_speed_result = await asyncio.wait_for(
                self.api_hub.check_page_speed(url),
                timeout=timeout/2  # Split timeout between the two API calls
            )
        except asyncio.TimeoutError:
            logger.warning(f"Page speed check timed out after {timeout/2}s")
            page_speed_result = {"performance_score": 0, "error": "Check timed out"}
        except Exception as e:
            logger.warning(f"Page speed check failed: {str(e)}")
            page_speed_result = {"performance_score": 0, "error": f"Check failed: {str(e)}"}
        
        # Analyze technical SEO aspects
        result = {
            "mobile_friendliness": {
                "is_mobile_friendly": mobile_friendly_result.get("is_mobile_friendly", False),
                "issues": mobile_friendly_result.get("issues", [])
            },
            "page_speed": {
                "performance_score": page_speed_result.get("performance_score", 0),
                "first_contentful_paint": page_speed_result.get("first_contentful_paint", "Unknown"),
                "speed_index": page_speed_result.get("speed_index", "Unknown"),
                "largest_contentful_paint": page_speed_result.get("largest_contentful_paint", "Unknown"),
                "interactive": page_speed_result.get("interactive", "Unknown"),
                "total_blocking_time": page_speed_result.get("total_blocking_time", "Unknown"),
                "cumulative_layout_shift": page_speed_result.get("cumulative_layout_shift", "Unknown")
            },
            "broken_links": broken_links,
            "recommendations": [
                {
                    "issue": "Page speed optimization",
                    "importance": "High",
                    "suggestions": [
                        "Optimize images",
                        "Minify CSS and JavaScript",
                        "Implement browser caching",
                        "Reduce server response time"
                    ]
                },
                {
                    "issue": "Mobile optimization",
                    "importance": "High",
                    "suggestions": [
                        "Use responsive design",
                        "Optimize tap targets",
                        "Ensure text is readable without zooming",
                        "Eliminate horizontal scrolling"
                    ]
                },
                {
                    "issue": "Fix broken links",
                    "importance": "Medium",
                    "suggestions": [
                        "Regularly audit for broken links",
                        "Implement proper redirects",
                        "Update internal links"
                    ]
                }
            ]
        }
        
        logger.info(f"Technical SEO analysis completed in {time.time() - start_time:.2f}s")
        return result


class CTAAnalyzer:
    def __init__(self, config: ConfigManager, api_hub: APIHub):
        self.config = config
        self.api_hub = api_hub
    
    async def analyze(self, url: str, website_data: Dict[str, Any], industry: str, sub_industry: str, timeout: int = None) -> Dict[str, Any]:
        if timeout is None:
            timeout = DEFAULT_ANALYZER_TIMEOUT
            
        logger.info(f"Starting CTA analysis for {url}")
        start_time = time.time()
        
        # Extract buttons and CTAs
        buttons = website_data.get("buttons", [])
        
        # Prepare button data for analysis
        button_texts = []
        for button in buttons:
            if button.get("text"):
                button_texts.append({
                    "text": button.get("text"),
                    "is_cta": button.get("is_cta", False),
                    "above_fold": button.get("above_fold", False)
                })
        
        # Generate CTA analysis based on extracted buttons
        cta_prompt = f"""
        Based on the following website information and industry, analyze the Call-to-Action (CTA) elements:
        
        Website URL: {url}
        Industry: {industry}
        Sub-industry: {sub_industry}
        
        Extracted CTA buttons:
        {json.dumps(button_texts[:10])}
        
        Provide:
        1. Analysis of each CTA's effectiveness
        2. Clarity score (Weak/Medium/Strong)
        3. Suggested rewrites to improve conversion
        4. Placement score (0.0-1.0 where 1.0 is optimal)
        
        Return ONLY a JSON object with this exact format:
        {{
            "cta_frameworks": [
                {{
                    "cta_example": "Shop Now",
                    "analysis": "Weak clarity, generic",
                    "recommended_rewrite": "Embrace Sustainable Style – Shop Now",
                    "placement_score": 0.45
                }},
                ...
            ]
        }}
        """
        
        try:
            cta_analysis = await asyncio.wait_for(
                self.api_hub.ask_llm(cta_prompt),
                timeout=timeout
            )
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', cta_analysis, re.DOTALL)
            if json_match:
                cta_analysis = json_match.group(1)
            
            # Clean up any non-JSON text
            cta_analysis = re.sub(r'^[^{]*', '', cta_analysis)
            cta_analysis = re.sub(r'[^}]*$', '', cta_analysis)
            
            result = json.loads(cta_analysis)
            logger.info(f"CTA analysis completed in {time.time() - start_time:.2f}s")
            return result
        except asyncio.TimeoutError:
            logger.warning(f"CTA analysis timed out after {timeout}s")
            return self._generate_fallback_cta_analysis(button_texts)
        except Exception as e:
            logger.warning(f"CTA analysis failed: {str(e)}")
            return self._generate_fallback_cta_analysis(button_texts)
    
    def _generate_fallback_cta_analysis(self, button_texts: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generate fallback CTA analysis when LLM fails"""
        logger.info("Generating fallback CTA analysis")
        
        cta_frameworks = []
        
        # Use the actual button texts if available
        if button_texts:
            for button in button_texts[:5]:  # Limit to 5 buttons
                text = button.get("text", "")
                if text:
                    # Determine clarity based on text length and common CTA words
                    clarity = "Weak"
                    if len(text) > 3 and len(text) < 20:
                        clarity = "Medium"
                        if any(action in text.lower() for action in ["buy", "shop", "get", "download", "try", "start"]):
                            clarity = "Strong"
                    
                    # Generate a recommended rewrite
                    rewrite = text
                    if clarity == "Weak":
                        rewrite = f"Get Your {text} Today"
                    elif clarity == "Medium":
                        rewrite = f"{text} - Limited Time Offer"
                    
                    # Determine placement score
                    placement_score = 0.5
                    if button.get("above_fold", False):
                        placement_score = 0.8
                    
                    cta_frameworks.append({
                        "cta_example": text,
                        "analysis": f"{clarity} clarity, {'good placement' if placement_score > 0.7 else 'suboptimal placement'}",
                        "recommended_rewrite": rewrite,
                        "placement_score": placement_score
                    })
        
        # If no buttons were found or extracted, provide generic examples
        if not cta_frameworks:
            cta_frameworks = [
                {
                    "cta_example": "Submit",
                    "analysis": "Weak clarity, generic",
                    "recommended_rewrite": "Get Your Free Quote Now",
                    "placement_score": 0.4
                },
                {
                    "cta_example": "Learn More",
                    "analysis": "Medium clarity, common but unexciting",
                    "recommended_rewrite": "Discover How It Works For You",
                    "placement_score": 0.6
                },
                {
                    "cta_example": "Buy Now",
                    "analysis": "Strong clarity, direct",
                    "recommended_rewrite": "Secure Yours Today - Limited Stock!",
                    "placement_score": 0.8
                }
            ]
        
        return {
            "cta_frameworks": cta_frameworks,
            "is_fallback_data": True
        }


class ConversionRateOptimizer:
    def __init__(self, config: ConfigManager, api_hub: APIHub):
        self.config = config
        self.api_hub = api_hub
    
    async def analyze(self, url: str, website_data: Dict[str, Any], industry: str, sub_industry: str, timeout: int = None) -> Dict[str, Any]:
        if timeout is None:
            timeout = DEFAULT_ANALYZER_TIMEOUT
            
        logger.info(f"Starting CRO analysis for {url}")
        start_time = time.time()
        
        # Extract forms
        forms = website_data.get("forms", [])
        
        # Generate CRO analysis based on industry and forms
        cro_prompt = f"""
        Based on the following website information and industry, provide conversion rate optimization ideas:
        
        Website URL: {url}
        Industry: {industry}
        Sub-industry: {sub_industry}
        Forms detected: {len(forms)}
        
        Provide 3-5 specific CRO ideas tailored to this website and industry.
        
        Return ONLY a JSON object with this exact format:
        {{
            "cro_ideas": [
                {{
                    "idea": "Implement exit-intent popup with discount",
                    "potential_impact": "High",
                    "implementation_difficulty": "Low",
                    "best_practices": [
                        "Keep form fields minimal",
                        "Use compelling offer",
                        "Test different triggers"
                    ]
                }},
                ...
            ],
            "estimated_conversion_rate": {{
                "current": 0.025,
                "potential": 0.04,
                "industry_average": 0.03
            }},
            "revenue_impact": {{
                "monthly_visitors": 10000,
                "average_order_value": 75,
                "current_monthly_revenue": 18750,
                "potential_monthly_revenue": 30000,
                "monthly_increase": 11250
            }}
        }}
        """
        
        try:
            cro_analysis = await asyncio.wait_for(
                self.api_hub.ask_llm(cro_prompt),
                timeout=timeout
            )
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', cro_analysis, re.DOTALL)
            if json_match:
                cro_analysis = json_match.group(1)
            
            # Clean up any non-JSON text
            cro_analysis = re.sub(r'^[^{]*', '', cro_analysis)
            cro_analysis = re.sub(r'[^}]*$', '', cro_analysis)
            
            result = json.loads(cro_analysis)
            
            # Add revenue estimate section if not present
            if "revenue_estimate" not in result:
                # Use the data from estimated_conversion_rate and revenue_impact
                est_conv = result.get("estimated_conversion_rate", {})
                rev_impact = result.get("revenue_impact", {})
                
                current_rate = est_conv.get("current", 0.02)
                potential_rate = est_conv.get("potential", 0.035)
                monthly_visitors = rev_impact.get("monthly_visitors", 5000)
                avg_order_value = rev_impact.get("average_order_value", 50)
                
                # Calculate estimated revenue increase
                current_revenue = monthly_visitors * current_rate * avg_order_value
                potential_revenue = monthly_visitors * potential_rate * avg_order_value
                revenue_increase = potential_revenue - current_revenue
                
                result["revenue_estimate"] = {
                    "current_conversion_rate_estimate": current_rate,
                    "potential_conversion_rate_with_improvements": potential_rate,
                    "estimated_monthly_revenue_increase": f"${int(revenue_increase)} - ${int(revenue_increase * 1.5)}",
                    "methodology_note": "Based on industry average improvements of 50-75% for key UX fixes."
                }
            
            logger.info(f"CRO analysis completed in {time.time() - start_time:.2f}s")
            return result
        except asyncio.TimeoutError:
            logger.warning(f"CRO analysis timed out after {timeout}s")
            return self._generate_fallback_cro_analysis()
        except Exception as e:
            logger.warning(f"CRO analysis failed: {str(e)}")
            return self._generate_fallback_cro_analysis()
    
    def _generate_fallback_cro_analysis(self) -> Dict[str, Any]:
        """Generate fallback CRO analysis when LLM fails"""
        logger.info("Generating fallback CRO analysis")
        
        # Fallback: Generate basic CRO analysis
        return {
            "cro_ideas": [
                {
                    "idea": "Simplify checkout process",
                    "potential_impact": "High",
                    "implementation_difficulty": "Medium",
                    "best_practices": [
                        "Reduce form fields",
                        "Add progress indicator",
                        "Provide guest checkout option"
                    ]
                },
                {
                    "idea": "Add social proof elements",
                    "potential_impact": "Medium",
                    "implementation_difficulty": "Low",
                    "best_practices": [
                        "Show customer reviews",
                        "Display trust badges",
                        "Highlight user statistics"
                    ]
                },
                {
                    "idea": "Implement exit-intent popup",
                    "potential_impact": "Medium",
                    "implementation_difficulty": "Low",
                    "best_practices": [
                        "Offer valuable incentive",
                        "Keep design simple",
                        "Make it easy to dismiss"
                    ]
                }
            ],
            "estimated_conversion_rate": {
                "current": 0.02,
                "potential": 0.035,
                "industry_average": 0.025
            },
            "revenue_impact": {
                "monthly_visitors": 5000,
                "average_order_value": 50,
                "current_monthly_revenue": 5000,
                "potential_monthly_revenue": 8750,
                "monthly_increase": 3750
            },
            "revenue_estimate": {
                "current_conversion_rate_estimate": 0.02,
                "potential_conversion_rate_with_improvements": 0.035,
                "estimated_monthly_revenue_increase": "$3,750 - $5,625",
                "methodology_note": "Based on industry average improvements of 50-75% for key UX fixes."
            },
            "is_fallback_data": True
        }


class CustomerJourneyAnalyzer:
    def __init__(self, config: ConfigManager, api_hub: APIHub):
        self.config = config
        self.api_hub = api_hub
    
    async def analyze(self, url: str, website_data: Dict[str, Any], industry: str, sub_industry: str, timeout: int = None) -> Dict[str, Any]:
        if timeout is None:
            timeout = DEFAULT_ANALYZER_TIMEOUT
            
        logger.info(f"Starting customer journey analysis for {url}")
        start_time = time.time()
        
        # Generate customer journey analysis based on industry
        journey_prompt = f"""
        Based on the following website information and industry, analyze the customer journey:
        
        Website URL: {url}
        Industry: {industry}
        Sub-industry: {sub_industry}
        
        Provide:
        1. Touchpoints in the awareness stage
        2. Touchpoints in the consideration stage
        3. Touchpoints in the conversion stage
        4. Potential friction points in the journey
        
        Return ONLY a JSON object with this exact format:
        {{
            "awareness_stage": [
                {{
                    "touchpoint": "Social media discovery",
                    "effectiveness": "Medium",
                    "improvement_suggestions": [
                        "Increase posting frequency",
                        "Use more video content"
                    ]
                }},
                ...
            ],
            "consideration_stage": [
                {{
                    "touchpoint": "Product comparison page",
                    "effectiveness": "Low",
                    "improvement_suggestions": [
                        "Add feature comparison table",
                        "Include customer testimonials"
                    ]
                }},
                ...
            ],
                        "conversion_stage": [
                {{
                    "touchpoint": "Checkout process",
                    "effectiveness": "Medium",
                    "improvement_suggestions": [
                        "Simplify form fields",
                        "Add progress indicator"
                    ]
                }},
                ...
            ],
            "friction_points": [
                {{
                    "point": "Complex navigation menu",
                    "impact": "High",
                    "solution": "Simplify menu structure and improve categorization"
                }},
                ...
            ]
        }}
        """
        
        try:
            journey_analysis = await asyncio.wait_for(
                self.api_hub.ask_llm(journey_prompt),
                timeout=timeout
            )
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', journey_analysis, re.DOTALL)
            if json_match:
                journey_analysis = json_match.group(1)
            
            # Clean up any non-JSON text
            journey_analysis = re.sub(r'^[^{]*', '', journey_analysis)
            journey_analysis = re.sub(r'[^}]*$', '', journey_analysis)
            
            result = json.loads(journey_analysis)
            logger.info(f"Customer journey analysis completed in {time.time() - start_time:.2f}s")
            return result
        except asyncio.TimeoutError:
            logger.warning(f"Customer journey analysis timed out after {timeout}s")
            return self._generate_fallback_journey_analysis()
        except Exception as e:
            logger.warning(f"Customer journey analysis failed: {str(e)}")
            return self._generate_fallback_journey_analysis()
    
    def _generate_fallback_journey_analysis(self) -> Dict[str, Any]:
        """Generate fallback customer journey analysis when LLM fails"""
        logger.info("Generating fallback customer journey analysis")
        
        # Fallback: Generate basic customer journey analysis
        return {
            "awareness_stage": [
                {
                    "touchpoint": "Organic search",
                    "effectiveness": "Medium",
                    "improvement_suggestions": [
                        "Optimize for more long-tail keywords",
                        "Create more educational content"
                    ]
                },
                {
                    "touchpoint": "Social media presence",
                    "effectiveness": "Low",
                    "improvement_suggestions": [
                        "Increase posting frequency",
                        "Develop platform-specific content strategy"
                    ]
                }
            ],
            "consideration_stage": [
                {
                    "touchpoint": "Product/service pages",
                    "effectiveness": "Medium",
                    "improvement_suggestions": [
                        "Add more detailed specifications",
                        "Include comparison tables",
                        "Add customer testimonials"
                    ]
                },
                {
                    "touchpoint": "Blog/resource section",
                    "effectiveness": "Medium",
                    "improvement_suggestions": [
                        "Create more decision-stage content",
                        "Add case studies"
                    ]
                }
            ],
            "conversion_stage": [
                {
                    "touchpoint": "Call-to-action buttons",
                    "effectiveness": "Medium",
                    "improvement_suggestions": [
                        "Test different button colors and text",
                        "Improve button placement"
                    ]
                },
                {
                    "touchpoint": "Contact/checkout forms",
                    "effectiveness": "Low",
                    "improvement_suggestions": [
                        "Reduce number of form fields",
                        "Add progress indicators",
                        "Implement autofill where possible"
                    ]
                }
            ],
            "friction_points": [
                {
                    "point": "Navigation complexity",
                    "impact": "High",
                    "solution": "Simplify menu structure and improve categorization"
                },
                {
                    "point": "Lack of clear next steps",
                    "impact": "High",
                    "solution": "Implement clearer CTAs and user flow guidance"
                },
                {
                    "point": "Mobile responsiveness issues",
                    "impact": "Medium",
                    "solution": "Improve mobile design and functionality"
                }
            ],
            "is_fallback_data": True
        }


class AIIntegrationAnalyzer:
    def __init__(self, config: ConfigManager, api_hub: APIHub):
        self.config = config
        self.api_hub = api_hub
    
    async def analyze(self, url: str, website_data: Dict[str, Any], industry: str, sub_industry: str, timeout: int = None) -> Dict[str, Any]:
        if timeout is None:
            timeout = DEFAULT_ANALYZER_TIMEOUT
            
        logger.info(f"Starting AI integration analysis for {url}")
        start_time = time.time()
        
        # Extract forms and check for chat functionality
        forms = website_data.get("forms", [])
        html = website_data.get("html", "")
        
        # Check for common chat widgets
        has_chat = any(widget in html.lower() for widget in [
            "intercom", "drift", "zendesk", "livechat", "tawk", "crisp", "chatbot"
        ])
        
        # Generate AI integration analysis based on industry
        ai_prompt = f"""
        Based on the following website information and industry, analyze AI integration and conversion friction:
        
        Website URL: {url}
        Industry: {industry}
        Sub-industry: {sub_industry}
        Has chat functionality: {has_chat}
        Number of forms: {len(forms)}
        
        Provide:
        1. Payment & checkout audit
        2. Contact & communication audit
        3. Conversion friction audit
        4. AI integration opportunities
        
        Return ONLY a JSON object with this exact format:
        {{
            "payment_checkout_audit": {{
                "issues": [
                    "Limited payment options",
                    "Multi-step checkout process"
                ],
                "recommendations": [
                    "Add more payment methods",
                    "Implement one-page checkout"
                ]
            }},
            "contact_communication_audit": {{
                "issues": [
                    "Contact form buried in navigation",
                    "No live chat option"
                ],
                "recommendations": [
                    "Add floating contact button",
                    "Implement AI chatbot"
                ]
            }},
            "conversion_friction_audit": {{
                "issues": [
                    "Unclear call-to-action buttons",
                    "Slow page load speed"
                ],
                "recommendations": [
                    "Redesign CTAs with action-oriented text",
                    "Optimize images and scripts"
                ]
            }},
            "ai_integration_opportunities": [
                {{
                    "opportunity": "AI chatbot for customer support",
                    "potential_impact": "High",
                    "implementation_complexity": "Medium",
                    "recommended_solution": "Dialogflow or Intercom"
                }},
                ...
            ]
        }}
        """
        
        try:
            ai_analysis = await asyncio.wait_for(
                self.api_hub.ask_llm(ai_prompt),
                timeout=timeout
            )
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', ai_analysis, re.DOTALL)
            if json_match:
                ai_analysis = json_match.group(1)
            
            # Clean up any non-JSON text
            ai_analysis = re.sub(r'^[^{]*', '', ai_analysis)
            ai_analysis = re.sub(r'[^}]*$', '', ai_analysis)
            
            result = json.loads(ai_analysis)
            logger.info(f"AI integration analysis completed in {time.time() - start_time:.2f}s")
            return result
        except asyncio.TimeoutError:
            logger.warning(f"AI integration analysis timed out after {timeout}s")
            return self._generate_fallback_ai_analysis(has_chat)
        except Exception as e:
            logger.warning(f"AI integration analysis failed: {str(e)}")
            return self._generate_fallback_ai_analysis(has_chat)
    
    def _generate_fallback_ai_analysis(self, has_chat: bool) -> Dict[str, Any]:
        """Generate fallback AI integration analysis when LLM fails"""
        logger.info("Generating fallback AI integration analysis")
        
        # Fallback: Generate basic AI integration analysis
        return {
            "payment_checkout_audit": {
                "issues": [
                    "Unknown payment options",
                    "Potential checkout friction"
                ],
                "recommendations": [
                    "Offer multiple payment methods (credit card, PayPal, Apple Pay)",
                    "Implement one-page checkout",
                    "Add guest checkout option"
                ]
            },
            "contact_communication_audit": {
                "issues": [
                    "Standard contact methods only",
                    f"{'AI-powered chat detected' if has_chat else 'No AI-powered communication detected'}"
                ],
                "recommendations": [
                    "Add AI chatbot for 24/7 support",
                    "Implement live chat during business hours",
                    "Create an FAQ section with common questions"
                ]
            },
            "conversion_friction_audit": {
                "issues": [
                    "Potential unclear CTAs",
                    "Possible form complexity"
                ],
                "recommendations": [
                    "Use action-oriented CTA text",
                    "Simplify forms and reduce fields",
                    "Add progress indicators for multi-step processes"
                ]
            },
            "ai_integration_opportunities": [
                {
                    "opportunity": "AI chatbot for customer support",
                    "potential_impact": "High",
                    "implementation_complexity": "Medium",
                    "recommended_solution": "Dialogflow or Intercom"
                },
                {
                    "opportunity": "Personalized product recommendations",
                    "potential_impact": "High",
                    "implementation_complexity": "Medium",
                    "recommended_solution": "AI-powered recommendation engine"
                },
                {
                    "opportunity": "Automated email responses",
                    "potential_impact": "Medium",
                    "implementation_complexity": "Low",
                    "recommended_solution": "AI email responder integration"
                },
                {
                    "opportunity": "Smart search functionality",
                    "potential_impact": "Medium",
                    "implementation_complexity": "Medium",
                    "recommended_solution": "AI-powered search with natural language processing"
                }
            ],
            "is_fallback_data": True
        }


class OpportunityAnalyzer:
    def __init__(self, config: ConfigManager, api_hub: APIHub):
        self.config = config
        self.api_hub = api_hub
    
    async def analyze(self, url: str, website_data: Dict[str, Any], industry: str, sub_industry: str, api_data: Dict[str, Any], all_analyses: Dict[str, Any], timeout: int = None) -> Dict[str, Any]:
        if timeout is None:
            timeout = DEFAULT_ANALYZER_TIMEOUT
            
        logger.info(f"Starting opportunity analysis for {url}")
        start_time = time.time()
        
        # Generate opportunity analysis based on all previous analyses
        opportunity_prompt = f"""
        Based on the following website information, industry, and previous analyses, identify key opportunities:
        
        Website URL: {url}
        Industry: {industry}
        Sub-industry: {sub_industry}
        
        Previous analyses summary:
        SEO Analysis: {json.dumps(all_analyses.get('seo_keyword_trends', {}))[:500]}
        Design Analysis: {json.dumps(all_analyses.get('design_ux_trends', {}))[:500]}
        Content Analysis: {json.dumps(all_analyses.get('content_messaging_trends', {}))[:500]}
        Ad Platform Analysis: {json.dumps(all_analyses.get('ad_platform_trends', {}))[:500]}
        Sustainability Analysis: {json.dumps(all_analyses.get('sustainability_ethical_trends', {}))[:500]}
        Consumer Behavior Analysis: {json.dumps(all_analyses.get('consumer_behavior_insights', {}))[:500]}
        Competitor Analysis: {json.dumps(all_analyses.get('competitor_analysis', {}))[:500]}
        
        Provide:
        1. Quick wins (low effort, high impact)
        2. Long-term strategic opportunities
        3. Industry-specific unique angles
        
        Return ONLY a JSON object with this exact format:
        {{
            "quick_wins": [
                {{
                    "opportunity": "Implement product FAQ schema markup",
                    "potential_impact": "High",
                    "implementation_effort": "Low",
                    "estimated_timeframe": "1-2 weeks"
                }},
                ...
            ],
            "long_term_strategy": [
                {{
                    "opportunity": "Develop AI-powered virtual stylist",
                    "potential_impact": "Very High",
                    "implementation_effort": "High",
                    "estimated_timeframe": "6-12 months",
                    "key_milestones": [
                        "Data collection phase",
                        "Algorithm development",
                        "Beta testing",
                        "Full rollout"
                    ]
                }},
                ...
            ],
            "industry_specific_angles": [
                {{
                    "angle": "Seasonal capsule collections",
                    "differentiation_potential": "Medium",
                    "market_readiness": "High",
                    "competitive_advantage": "Medium-term"
                }},
                ...
            ]
        }}
        """
        
        try:
            opportunity_analysis = await asyncio.wait_for(
                self.api_hub.ask_llm(opportunity_prompt),
                timeout=timeout
            )
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', opportunity_analysis, re.DOTALL)
            if json_match:
                opportunity_analysis = json_match.group(1)
            
            # Clean up any non-JSON text
            opportunity_analysis = re.sub(r'^[^{]*', '', opportunity_analysis)
            opportunity_analysis = re.sub(r'[^}]*$', '', opportunity_analysis)
            
            result = json.loads(opportunity_analysis)
            logger.info(f"Opportunity analysis completed in {time.time() - start_time:.2f}s")
            return result
        except asyncio.TimeoutError:
            logger.warning(f"Opportunity analysis timed out after {timeout}s")
            return self._generate_fallback_opportunity_analysis(industry)
        except Exception as e:
            logger.warning(f"Opportunity analysis failed: {str(e)}")
            return self._generate_fallback_opportunity_analysis(industry)
    
    def _generate_fallback_opportunity_analysis(self, industry: str) -> Dict[str, Any]:
        """Generate fallback opportunity analysis when LLM fails"""
        logger.info("Generating fallback opportunity analysis")
        
        # Fallback: Generate basic opportunity analysis
        return {
            "quick_wins": [
                {
                    "opportunity": "Optimize meta descriptions for top pages",
                    "potential_impact": "Medium",
                    "implementation_effort": "Low",
                    "estimated_timeframe": "1 week"
                },
                {
                    "opportunity": "Add social proof elements to product pages",
                    "potential_impact": "High",
                    "implementation_effort": "Low",
                    "estimated_timeframe": "2 weeks"
                },
                {
                    "opportunity": "Implement basic schema markup",
                    "potential_impact": "Medium",
                    "implementation_effort": "Low",
                    "estimated_timeframe": "1-2 weeks"
                }
            ],
            "long_term_strategy": [
                {
                    "opportunity": "Develop comprehensive content marketing strategy",
                    "potential_impact": "High",
                    "implementation_effort": "Medium",
                    "estimated_timeframe": "3-6 months",
                    "key_milestones": [
                        "Content audit",
                        "Topic research",
                        "Content calendar development",
                        "Production and publishing",
                        "Performance analysis"
                    ]
                },
                {
                    "opportunity": "Implement personalization system",
                    "potential_impact": "High",
                    "implementation_effort": "High",
                    "estimated_timeframe": "6-12 months",
                    "key_milestones": [
                        "Data collection setup",
                        "Segmentation strategy",
                        "Initial personalization rules",
                        "Testing and optimization",
                        "Full deployment"
                    ]
                }
            ],
            "industry_specific_angles": [
                {
                    "angle": f"{industry} expertise content hub",
                    "differentiation_potential": "Medium",
                    "market_readiness": "High",
                    "competitive_advantage": "Long-term"
                },
                {
                    "angle": "Community-driven approach",
                    "differentiation_potential": "High",
                    "market_readiness": "Medium",
                    "competitive_advantage": "Long-term"
                }
            ],
            "is_fallback_data": True
        }


class TrendAnalyzer:
    def __init__(self, config: ConfigManager, api_hub: APIHub):
        self.config = config
        self.api_hub = api_hub
        self.seo_analyzer = SEOAnalyzer(config, api_hub)
        self.design_analyzer = DesignAnalyzer(config, api_hub)
        self.content_analyzer = ContentAnalyzer(config, api_hub)
        self.ad_platform_analyzer = AdPlatformAnalyzer(config, api_hub)
        self.sustainability_analyzer = SustainabilityAnalyzer(config, api_hub)
        self.consumer_behavior_analyzer = ConsumerBehaviorAnalyzer(config, api_hub)
        self.competitor_analyzer = CompetitorAnalyzer(config, api_hub)
        self.opportunity_analyzer = OpportunityAnalyzer(config, api_hub)
        self.local_seo_analyzer = LocalSEOAnalyzer(config, api_hub)
        self.technical_seo_analyzer = TechnicalSEOAnalyzer(config, api_hub)
        self.conversion_rate_optimizer = ConversionRateOptimizer(config, api_hub)
        self.customer_journey_analyzer = CustomerJourneyAnalyzer(config, api_hub)
        self.ai_integration_analyzer = AIIntegrationAnalyzer(config, api_hub)
        self.cta_analyzer = CTAAnalyzer(config, api_hub)
    
    async def analyze_general_trends(self, industry: str, sub_industry: str, api_data: Dict[str, Any], timeout: int = None) -> Dict[str, Any]:
        if timeout is None:
            timeout = DEFAULT_ANALYZER_TIMEOUT
            
        logger.info(f"Starting general trends analysis for {industry}/{sub_industry}")
        start_time = time.time()
        
        # Extract relevant data
        news_data = api_data.get("news", [])
        reddit_data = api_data.get("reddit", [])
        twitter_data = api_data.get("twitter", [])
        google_trends = api_data.get("google_trends", {})
        
        # Generate general trends analysis based on industry and collected data
        general_trends_prompt = f"""
        Based on the following industry information and collected data, analyze general industry trends:
        
        Industry: {industry}
        Sub-industry: {sub_industry}
        
        Provide:
        1. Real-time shifts happening in the industry
        2. Predictive shifts expected in the next 6-12 months
        3. Consumer trends affecting purchasing decisions
        
        Return ONLY a JSON object with this exact format:
        {{{{
            "real_time_shifts": [
                {{{{
                    "trend": "Virtual Try-On Technology",
                    "velocity": "Growing",
                    "adoption_rate": 0.68,
                    "sources": ["news", "social_media", "competitor_analysis"]
                }}}},
                ...
            ],
            "predictive_shifts": [
                {{{{
                    "trend": "Subscription-Based Fashion",
                    "expected_impact": "High",
                    "timeframe": "6-12 months",
                    "confidence": 0.85
                }}}},
                ...
            ],
            "consumer_trends": [
                {{{{
                    "trend": "Sustainable Fashion",
                    "momentum": "Accelerating",
                    "audience_segments": ["Millennials", "Gen Z"]
                }}}},
                ...
            ]
        }}}}
        """
        
        try:
            general_trends_analysis = await asyncio.wait_for(
                self.api_hub.ask_llm(general_trends_prompt),
                timeout=timeout
            )
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', general_trends_analysis, re.DOTALL)
            if json_match:
                general_trends_analysis = json_match.group(1)
            
            # Clean up any non-JSON text
            general_trends_analysis = re.sub(r'^[^{]*', '', general_trends_analysis)
            general_trends_analysis = re.sub(r'[^}]*$', '', general_trends_analysis)
            
            result = json.loads(general_trends_analysis)
            logger.info(f"General trends analysis completed in {time.time() - start_time:.2f}s")
            return result
        except asyncio.TimeoutError:
            logger.warning(f"General trends analysis timed out after {timeout}s")
            return self._generate_fallback_general_trends(industry)
        except Exception as e:
            logger.warning(f"General trends analysis failed: {str(e)}")
            return self._generate_fallback_general_trends(industry)
    
    def _generate_fallback_general_trends(self, industry: str) -> Dict[str, Any]:
        """Generate fallback general trends when LLM fails"""
        logger.info("Generating fallback general trends")
        
        # Fallback: Generate basic general trends analysis
        return {
            "real_time_shifts": [
                {
                    "trend": f"Digital transformation in {industry}",
                    "velocity": "Growing",
                    "adoption_rate": 0.65,
                    "sources": ["news", "industry reports"]
                },
                {
                    "trend": "Mobile-first customer experience",
                    "velocity": "Steady",
                    "adoption_rate": 0.75,
                    "sources": ["consumer behavior", "competitor analysis"]
                },
                {
                    "trend": "Data privacy emphasis",
                    "velocity": "Accelerating",
                    "adoption_rate": 0.55,
                    "sources": ["regulatory changes", "consumer demands"]
                }
            ],
            "predictive_shifts": [
                {
                    "trend": "AI-powered personalization",
                    "expected_impact": "High",
                    "timeframe": "6-12 months",
                    "confidence": 0.80
                },
                {
                    "trend": "Voice search optimization",
                    "expected_impact": "Medium",
                    "timeframe": "12-18 months",
                    "confidence": 0.70
                },
                {
                    "trend": "Sustainability as core value",
                    "expected_impact": "Medium-High",
                    "timeframe": "Ongoing",
                    "confidence": 0.85
                }
            ],
            "consumer_trends": [
                {
                    "trend": "Demand for transparency",
                    "momentum": "Strong",
                    "audience_segments": ["Millennials", "Gen Z", "Conscious consumers"]
                },
                {
                    "trend": "Preference for experiences over products",
                    "momentum": "Growing",
                    "audience_segments": ["Urban consumers", "Millennials"]
                },
                {
                    "trend": "Value-based purchasing",
                    "momentum": "Steady",
                    "audience_segments": ["All demographics"]
                }
            ],
            "is_fallback_data": True
        }
    
    async def generate_suggested_themes_vibes(self, industry: str, sub_industry: str, all_analyses: Dict[str, Any], timeout: int = None) -> Dict[str, Any]:
        """Generate suggested themes and vibes based on all analyses"""
        if timeout is None:
            timeout = DEFAULT_ANALYZER_TIMEOUT
            
        logger.info(f"Generating suggested themes and vibes for {industry}/{sub_industry}")
        start_time = time.time()
        
        # Extract relevant data from analyses
        design_data = all_analyses.get("design_ux_trends", {})
        content_data = all_analyses.get("content_messaging_trends", {})
        industry_trends = all_analyses.get("general_industry_trends", {})
        
        # Create a prompt for the LLM
        themes_prompt = f"""
        Based on the following industry information and analyses, suggest themes and vibes that would resonate with the target audience:
        
        Industry: {industry}
        Sub-industry: {sub_industry}
        
        Design Trends:
        {json.dumps(design_data)[:1000]}
        
        Content & Messaging Trends:
        {json.dumps(content_data)[:1000]}
        
        Industry Trends:
        {json.dumps(industry_trends)[:1000]}
        
        Provide:
        1. 3-5 visual themes that would resonate with the target audience
        2. 3-5 content/messaging themes that would be effective
        3. 3-5 emotional vibes/tones that would connect with the audience
        4. 2-3 innovative theme combinations that could differentiate the brand
        
        Return ONLY a JSON object with this exact format:
        {{{{
            "visual_themes": [
                {{{{
                    "theme": "Minimalist with bold accent colors",
                    "description": "Clean white space with strategic pops of vibrant color to draw attention to key elements",
                    "audience_resonance": "High with younger professionals seeking clarity and simplicity"
                }}}},
                ...
            ],
            "content_themes": [
                {{{{
                    "theme": "Expert guides with actionable insights",
                    "description": "In-depth but practical content that positions the brand as a thought leader while providing immediate value",
                    "audience_resonance": "High with decision-makers seeking reliable information"
                }}}},
                ...
            ],
            "emotional_vibes": [
                {{{{
                    "vibe": "Confident yet approachable",
                    "description": "Projecting expertise without being intimidating, using conversational language with authoritative insights",
                    "audience_resonance": "Strong with professionals seeking trusted advisors"
                }}}},
                ...
            ],
            "innovative_combinations": [
                {{{{
                    "combination": "Playful professionalism",
                    "description": "Blending serious expertise with unexpected moments of delight through subtle animations, conversational asides, or clever microcopy",
                    "differentiation_potential": "High in a traditionally formal industry"
                }}}},
                ...
            ]
        }}}}
        """
        
        try:
            themes_analysis = await asyncio.wait_for(
                self.api_hub.ask_llm(themes_prompt),
                timeout=timeout
            )
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', themes_analysis, re.DOTALL)
            if json_match:
                themes_analysis = json_match.group(1)
            
            # Clean up any non-JSON text
            themes_analysis = re.sub(r'^[^{]*', '', themes_analysis)
            themes_analysis = re.sub(r'[^}]*$', '', themes_analysis)
            
            result = json.loads(themes_analysis)
            logger.info(f"Themes and vibes generation completed in {time.time() - start_time:.2f}s")
            return result
        except asyncio.TimeoutError:
            logger.warning(f"Themes and vibes generation timed out after {timeout}s")
            return self._generate_fallback_themes_vibes()
        except Exception as e:
            logger.warning(f"Themes and vibes generation failed: {str(e)}")
            return self._generate_fallback_themes_vibes()
    
    def _generate_fallback_themes_vibes(self) -> Dict[str, Any]:
        """Generate fallback themes and vibes when LLM fails"""
        logger.info("Generating fallback themes and vibes")
        
        # Fallback: Generate basic themes and vibes
        return {
            "visual_themes": [
                {
                    "theme": "Modern minimalism",
                    "description": "Clean layouts with ample white space, focused on content and usability",
                    "audience_resonance": "High with professionals and younger audiences"
                },
                {
                    "theme": "Bold typography and color accents",
                    "description": "Strong typographic hierarchy with strategic color highlights",
                    "audience_resonance": "Good for creating memorable brand impressions"
                },
                {
                    "theme": "Authentic imagery",
                    "description": "Real, diverse people and situations rather than obvious stock photography",
                    "audience_resonance": "Strong with audiences seeking authenticity"
                }
            ],
            "content_themes": [
                {
                    "theme": "Educational storytelling",
                    "description": "Informative content presented through engaging narratives",
                    "audience_resonance": "High with information-seeking audiences"
                },
                {
                    "theme": "Problem-solution frameworks",
                    "description": "Content structured around identifying pain points and providing clear solutions",
                    "audience_resonance": "Strong with decision-makers"
                },
                {
                    "theme": "Community and belonging",
                    "description": "Content that fosters a sense of community and shared values",
                    "audience_resonance": "High with loyalty-focused strategies"
                }
            ],
            "emotional_vibes": [
                {
                    "vibe": "Confident expertise",
                    "description": "Authoritative but accessible tone that builds trust",
                    "audience_resonance": "Strong with B2B and professional services audiences"
                },
                {
                    "vibe": "Friendly and conversational",
                    "description": "Warm, approachable tone that feels like talking to a knowledgeable friend",
                    "audience_resonance": "High with consumer brands and services"
                },
                {
                    "vibe": "Innovative and forward-thinking",
                    "description": "Excitement about possibilities and future developments",
                    "audience_resonance": "Strong with early adopters and technology audiences"
                }
            ],
            "innovative_combinations": [
                {
                    "combination": "Tech-enabled humanity",
                    "description": "Balancing cutting-edge technology with human warmth and connection",
                    "differentiation_potential": "High in technology and digital service sectors"
                },
                {
                    "combination": "Serious playfulness",
                    "description": "Professional content delivered with unexpected moments of delight",
                    "differentiation_potential": "Medium-high in traditional industries"
                }
            ],
            "is_fallback_data": True
        }
    
    async def extract_color_font_trends(self, design_data: Dict[str, Any]) -> Dict[str, Any]:
        """Extract color and font trends from design analysis"""
        logger.info("Extracting color and font trends from design data")
        
        color_palettes = design_data.get("color_palettes", [])
        typography_trends = design_data.get("typography_trends", [])
        
        # If we have the data, format it properly
        if color_palettes and typography_trends:
            return {
                "color_palettes": color_palettes,
                "typography_trends": typography_trends
            }
        
        # Otherwise, generate fallback data
        logger.info("Using fallback color and font trends data")
        return {
                        "color_palettes": [
                {
                    "palette_name": "Modern Professional",
                    "colors": ["#2D3142", "#4F5D75", "#BFC0C0", "#FFFFFF", "#EF8354"],
                    "usage_percentage": 0.40
                },
                {
                    "palette_name": "Clean Minimal",
                    "colors": ["#FFFFFF", "#F5F5F5", "#E0E0E0", "#333333", "#4A90E2"],
                    "usage_percentage": 0.35
                }
            ],
            "typography_trends": [
                {
                    "trend": "Sans-serif dominance",
                    "popular_fonts": ["Roboto", "Open Sans", "Montserrat"],
                    "usage_growth": 0.25
                },
                {
                    "trend": "Variable fonts",
                    "popular_fonts": ["Inter", "Roboto Flex", "Source Sans Variable"],
                    "usage_growth": 0.15
                }
            ],
            "is_fallback_data": True
        }
    
    async def generate_imagery_guidelines(self, industry: str, sub_industry: str, design_data: Dict[str, Any], timeout: int = None) -> Dict[str, Any]:
        """Generate imagery guidelines based on industry and design data"""
        if timeout is None:
            timeout = DEFAULT_ANALYZER_TIMEOUT
            
        logger.info(f"Generating imagery guidelines for {industry}/{sub_industry}")
        start_time = time.time()
        
        # Create a prompt for the LLM
        imagery_prompt = f"""
        Based on the following industry information and design trends, provide imagery guidelines:
        
        Industry: {industry}
        Sub-industry: {sub_industry}
        
        Design Trends:
        {json.dumps(design_data)[:1000]}
        
        Provide 3-5 imagery style recommendations that would resonate with the target audience.
        
        Return ONLY a JSON object with this exact format:
        {{
            "imagery_guidelines": [
                {{
                    "style": "Muted earth tones",
                    "trend_enriched": true,
                    "recommendations": [
                        "Use lifestyle shots with consistent lighting",
                        "Avoid heavy filters"
                    ]
                }},
                ...
            ]
        }}
        """
        
        try:
            imagery_analysis = await asyncio.wait_for(
                self.api_hub.ask_llm(imagery_prompt),
                timeout=timeout
            )
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', imagery_analysis, re.DOTALL)
            if json_match:
                imagery_analysis = json_match.group(1)
            
            # Clean up any non-JSON text
            imagery_analysis = re.sub(r'^[^{]*', '', imagery_analysis)
            imagery_analysis = re.sub(r'[^}]*$', '', imagery_analysis)
            
            result = json.loads(imagery_analysis)
            logger.info(f"Imagery guidelines generation completed in {time.time() - start_time:.2f}s")
            return result
        except asyncio.TimeoutError:
            logger.warning(f"Imagery guidelines generation timed out after {timeout}s")
            return self._generate_fallback_imagery_guidelines()
        except Exception as e:
            logger.warning(f"Imagery guidelines generation failed: {str(e)}")
            return self._generate_fallback_imagery_guidelines()
    
    def _generate_fallback_imagery_guidelines(self) -> Dict[str, Any]:
        """Generate fallback imagery guidelines when LLM fails"""
        logger.info("Generating fallback imagery guidelines")
        
        # Fallback: Generate basic imagery guidelines
        return {
            "imagery_guidelines": [
                {
                    "style": "Authentic lifestyle photography",
                    "trend_enriched": True,
                    "recommendations": [
                        "Use real people in natural settings",
                        "Avoid overly posed or stock-looking images",
                        "Ensure diverse representation"
                    ]
                },
                {
                    "style": "Clean product photography",
                    "trend_enriched": True,
                    "recommendations": [
                        "Use consistent lighting and backgrounds",
                        "Show products from multiple angles",
                        "Include context of use where appropriate"
                    ]
                },
                {
                    "style": "Minimalist graphics",
                    "trend_enriched": True,
                    "recommendations": [
                        "Use simple, clean illustrations",
                        "Maintain consistent line weights",
                        "Limit color palette to brand colors"
                    ]
                }
            ],
            "is_fallback_data": True
        }
    
    async def generate_design_ux_trends(self, industry: str, sub_industry: str, timeout: int = None) -> Dict[str, Any]:
        """Generate design and UX trends based on industry"""
        if timeout is None:
            timeout = DEFAULT_ANALYZER_TIMEOUT
            
        logger.info(f"Generating design and UX trends for {industry}/{sub_industry}")
        start_time = time.time()
        
        # Create a prompt for the LLM
        design_ux_prompt = f"""
        Based on the following industry information, provide current design and UX trends:
        
        Industry: {industry}
        Sub-industry: {sub_industry}
        
        Provide 3-5 design and UX trends that are effective in this industry.
        
        Return ONLY a JSON object with this exact format:
        {{
            "design_ux_trends": [
                {{
                    "trend": "Minimalist Navigation with Hero Imagery",
                    "adoption_rate": 0.62,
                    "user_engagement_impact": "High",
                    "recommendations": [
                        "Reduce clutter",
                        "Add large, consistent hero image"
                    ]
                }},
                ...
            ]
        }}
        """
        
        try:
            design_ux_analysis = await asyncio.wait_for(
                self.api_hub.ask_llm(design_ux_prompt),
                timeout=timeout
            )
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', design_ux_analysis, re.DOTALL)
            if json_match:
                design_ux_analysis = json_match.group(1)
            
            # Clean up any non-JSON text
            design_ux_analysis = re.sub(r'^[^{]*', '', design_ux_analysis)
            design_ux_analysis = re.sub(r'[^}]*$', '', design_ux_analysis)
            
            result = json.loads(design_ux_analysis)
            logger.info(f"Design and UX trends generation completed in {time.time() - start_time:.2f}s")
            return result
        except asyncio.TimeoutError:
            logger.warning(f"Design and UX trends generation timed out after {timeout}s")
            return self._generate_fallback_design_ux_trends()
        except Exception as e:
            logger.warning(f"Design and UX trends generation failed: {str(e)}")
            return self._generate_fallback_design_ux_trends()
    
    def _generate_fallback_design_ux_trends(self) -> Dict[str, Any]:
        """Generate fallback design and UX trends when LLM fails"""
        logger.info("Generating fallback design and UX trends")
        
        # Fallback: Generate basic design and UX trends
        return {
            "design_ux_trends": [
                {
                    "trend": "Minimalist Navigation with Hero Imagery",
                    "adoption_rate": 0.62,
                    "user_engagement_impact": "High",
                    "recommendations": [
                        "Reduce clutter",
                        "Add large, consistent hero image",
                        "Use clear typography hierarchy"
                    ]
                },
                {
                    "trend": "Mobile-First Design",
                    "adoption_rate": 0.85,
                    "user_engagement_impact": "Very High",
                    "recommendations": [
                        "Prioritize mobile experience",
                        "Use responsive design principles",
                        "Optimize tap targets for mobile"
                    ]
                },
                {
                    "trend": "Micro-interactions",
                    "adoption_rate": 0.45,
                    "user_engagement_impact": "Medium",
                    "recommendations": [
                        "Add subtle animations on hover/click",
                        "Provide visual feedback for user actions",
                        "Keep animations subtle and purposeful"
                    ]
                }
            ],
            "is_fallback_data": True
        }
    
    async def generate_tone_messaging_trends(self, industry: str, sub_industry: str, timeout: int = None) -> Dict[str, Any]:
        """Generate tone and messaging trends based on industry"""
        if timeout is None:
            timeout = DEFAULT_ANALYZER_TIMEOUT
            
        logger.info(f"Generating tone and messaging trends for {industry}/{sub_industry}")
        start_time = time.time()
        
        # Create a prompt for the LLM
        tone_messaging_prompt = f"""
        Based on the following industry information, provide current tone and messaging trends:
        
        Industry: {industry}
        Sub-industry: {sub_industry}
        
        Provide 3-5 tone and messaging trends that are effective in this industry.
        
        Return ONLY a JSON object with this exact format:
        {{
            "tone_messaging_trends": [
                {{
                    "trend": "Authentic and transparent",
                    "effectiveness": "High",
                    "recommended_use": "Brand storytelling and about pages"
                }},
                ...
            ]
        }}
        """
        
        try:
            tone_messaging_analysis = await asyncio.wait_for(
                self.api_hub.ask_llm(tone_messaging_prompt),
                timeout=timeout
            )
            
            # Extract JSON from response
            json_match = re.search(r'```json\s*(.*?)\s*```', tone_messaging_analysis, re.DOTALL)
            if json_match:
                tone_messaging_analysis = json_match.group(1)
            
            # Clean up any non-JSON text
            tone_messaging_analysis = re.sub(r'^[^{]*', '', tone_messaging_analysis)
            tone_messaging_analysis = re.sub(r'[^}]*$', '', tone_messaging_analysis)
            
            result = json.loads(tone_messaging_analysis)
            logger.info(f"Tone and messaging trends generation completed in {time.time() - start_time:.2f}s")
            return result
        except asyncio.TimeoutError:
            logger.warning(f"Tone and messaging trends generation timed out after {timeout}s")
            return self._generate_fallback_tone_messaging_trends()
        except Exception as e:
            logger.warning(f"Tone and messaging trends generation failed: {str(e)}")
            return self._generate_fallback_tone_messaging_trends()
    
    def _generate_fallback_tone_messaging_trends(self) -> Dict[str, Any]:
        """Generate fallback tone and messaging trends when LLM fails"""
        logger.info("Generating fallback tone and messaging trends")
        
        # Fallback: Generate basic tone and messaging trends
        return {
            "tone_messaging_trends": [
                {
                    "trend": "Authentic and transparent",
                    "effectiveness": "High",
                    "recommended_use": "Brand storytelling and about pages"
                },
                {
                    "trend": "Conversational and approachable",
                    "effectiveness": "High",
                    "recommended_use": "Customer service and product descriptions"
                },
                {
                    "trend": "Data-driven and authoritative",
                    "effectiveness": "Medium",
                    "recommended_use": "Technical content and industry reports"
                },
                {
                    "trend": "Empathetic and solution-focused",
                    "effectiveness": "High",
                    "recommended_use": "Problem-solving content and sales pages"
                }
            ],
            "is_fallback_data": True
        }
    
    async def analyze_trends(self, url: str, industry_info: Dict[str, Any], website_data: Dict[str, Any], api_data: Dict[str, Any]) -> Dict[str, Any]:
        industry = industry_info.get("industry", "Technology")
        sub_industry = industry_info.get("sub_industry", "Software Development")
        
        logger.info(f"Starting trend analysis for {url} ({industry}/{sub_industry})")
        
        # Track errors for reporting
        analysis_errors = []
        
        # Define analyzer tasks with timeouts
        analyzer_tasks = {
            "general_industry_trends": self.analyze_general_trends(industry, sub_industry, api_data),
            "seo_keyword_trends": self.seo_analyzer.analyze(url, website_data, industry, sub_industry, api_data),
            "design_ux_trends": self.design_analyzer.analyze(url, website_data, industry, sub_industry, api_data),
            "content_messaging_trends": self.content_analyzer.analyze(url, website_data, industry, sub_industry, api_data),
            "ad_platform_trends": self.ad_platform_analyzer.analyze(url, website_data, industry, sub_industry, api_data),
            "sustainability_ethical_trends": self.sustainability_analyzer.analyze(url, website_data, industry, sub_industry, api_data),
            "consumer_behavior_insights": self.consumer_behavior_analyzer.analyze(url, website_data, industry, sub_industry, api_data),
            "competitor_analysis": self.competitor_analyzer.analyze(url, website_data, industry, sub_industry, api_data),
            "local_seo_opportunities": self.local_seo_analyzer.analyze(url, website_data, industry, sub_industry),
            "technical_seo_check": self.technical_seo_analyzer.analyze(url, website_data),
            "conversion_rate_optimization": self.conversion_rate_optimizer.analyze(url, website_data, industry, sub_industry),
            "customer_journey_mapping": self.customer_journey_analyzer.analyze(url, website_data, industry, sub_industry),
            "ai_integration_conversion_friction": self.ai_integration_analyzer.analyze(url, website_data, industry, sub_industry),
            "cta_frameworks": self.cta_analyzer.analyze(url, website_data, industry, sub_industry)
        }
        
        # Execute all analyzer tasks with individual timeouts and collect results
        all_analyses = {}
        for name, task in analyzer_tasks.items():
            try:
                logger.info(f"Running analyzer: {name}")
                start_time = time.time()
                result = await asyncio.wait_for(task, timeout=DEFAULT_ANALYZER_TIMEOUT)
                logger.info(f"Completed analyzer: {name} in {time.time() - start_time:.2f}s")
                all_analyses[name] = result
            except asyncio.TimeoutError:
                error_info = {
                    "analyzer": name,
                    "error": f"Analysis timed out after {DEFAULT_ANALYZER_TIMEOUT}s",
                    "traceback": ""
                }
                analysis_errors.append(error_info)
                logger.error(f"Analyzer {name} timed out after {DEFAULT_ANALYZER_TIMEOUT}s")
                
                # Use fallback data for the timed-out analyzer
                if name == "general_industry_trends":
                    all_analyses[name] = self._generate_fallback_general_trends(industry)
                elif name == "seo_keyword_trends":
                    all_analyses[name] = self.seo_analyzer._generate_fallback_seo_analysis(website_data.get("text", ""))
                elif name == "design_ux_trends":
                    all_analyses[name] = self.design_analyzer._generate_fallback_design_analysis()
                elif name == "content_messaging_trends":
                    all_analyses[name] = self.content_analyzer._generate_fallback_content_analysis()
                elif name == "ad_platform_trends":
                    all_analyses[name] = self.ad_platform_analyzer._generate_fallback_ad_analysis(industry)
                elif name == "sustainability_ethical_trends":
                    all_analyses[name] = self.sustainability_analyzer._generate_fallback_sustainability_analysis()
                elif name == "consumer_behavior_insights":
                    all_analyses[name] = self.consumer_behavior_analyzer._generate_fallback_consumer_analysis()
                elif name == "competitor_analysis":
                    all_analyses[name] = self.competitor_analyzer._generate_fallback_competitor_analysis(industry)
                elif name == "local_seo_opportunities":
                    all_analyses[name] = self.local_seo_analyzer._generate_fallback_local_seo_analysis()
                elif name == "technical_seo_check":
                    all_analyses[name] = {"error": "Analysis timed out"}
                elif name == "conversion_rate_optimization":
                    all_analyses[name] = self.conversion_rate_optimizer._generate_fallback_cro_analysis()
                elif name == "customer_journey_mapping":
                    all_analyses[name] = self.customer_journey_analyzer._generate_fallback_journey_analysis()
                elif name == "ai_integration_conversion_friction":
                    all_analyses[name] = self.ai_integration_analyzer._generate_fallback_ai_analysis(False)
                elif name == "cta_frameworks":
                    all_analyses[name] = self.cta_analyzer._generate_fallback_cta_analysis([])
            except Exception as e:
                error_info = {
                    "analyzer": name,
                    "error": str(e),
                    "traceback": traceback.format_exc()
                }
                analysis_errors.append(error_info)
                logger.error(f"Analyzer {name} failed: {str(e)}")
                
                # Use fallback data for the failed analyzer
                if name == "general_industry_trends":
                    all_analyses[name] = self._generate_fallback_general_trends(industry)
                elif name == "seo_keyword_trends":
                    all_analyses[name] = self.seo_analyzer._generate_fallback_seo_analysis(website_data.get("text", ""))
                elif name == "design_ux_trends":
                    all_analyses[name] = self.design_analyzer._generate_fallback_design_analysis()
                elif name == "content_messaging_trends":
                    all_analyses[name] = self.content_analyzer._generate_fallback_content_analysis()
                elif name == "ad_platform_trends":
                    all_analyses[name] = self.ad_platform_analyzer._generate_fallback_ad_analysis(industry)
                elif name == "sustainability_ethical_trends":
                    all_analyses[name] = self.sustainability_analyzer._generate_fallback_sustainability_analysis()
                elif name == "consumer_behavior_insights":
                    all_analyses[name] = self.consumer_behavior_analyzer._generate_fallback_consumer_analysis()
                elif name == "competitor_analysis":
                    all_analyses[name] = self.competitor_analyzer._generate_fallback_competitor_analysis(industry)
                elif name == "local_seo_opportunities":
                    all_analyses[name] = self.local_seo_analyzer._generate_fallback_local_seo_analysis()
                elif name == "technical_seo_check":
                    all_analyses[name] = {"error": f"Analysis failed: {str(e)}"}
                elif name == "conversion_rate_optimization":
                    all_analyses[name] = self.conversion_rate_optimizer._generate_fallback_cro_analysis()
                elif name == "customer_journey_mapping":
                    all_analyses[name] = self.customer_journey_analyzer._generate_fallback_journey_analysis()
                elif name == "ai_integration_conversion_friction":
                    all_analyses[name] = self.ai_integration_analyzer._generate_fallback_ai_analysis(False)
                elif name == "cta_frameworks":
                    all_analyses[name] = self.cta_analyzer._generate_fallback_cta_analysis([])
        
        # Run opportunity analyzer with all previous results
        try:
            logger.info("Running opportunity analyzer")
            start_time = time.time()
            opportunity_result = await asyncio.wait_for(
                self.opportunity_analyzer.analyze(
                    url, website_data, industry, sub_industry, api_data, all_analyses
                ),
                timeout=DEFAULT_ANALYZER_TIMEOUT
            )
            logger.info(f"Completed opportunity analyzer in {time.time() - start_time:.2f}s")
            all_analyses["recommended_opportunities"] = opportunity_result
        except asyncio.TimeoutError:
            error_info = {
                "analyzer": "opportunity",
                "error": f"Analysis timed out after {DEFAULT_ANALYZER_TIMEOUT}s",
                "traceback": ""
            }
            analysis_errors.append(error_info)
            logger.error(f"Opportunity analyzer timed out after {DEFAULT_ANALYZER_TIMEOUT}s")
            all_analyses["recommended_opportunities"] = self.opportunity_analyzer._generate_fallback_opportunity_analysis(industry)
        except Exception as e:
            error_info = {
                "analyzer": "opportunity",
                "error": str(e),
                "traceback": traceback.format_exc()
            }
            analysis_errors.append(error_info)
            logger.error(f"Opportunity analyzer failed: {str(e)}")
            all_analyses["recommended_opportunities"] = self.opportunity_analyzer._generate_fallback_opportunity_analysis(industry)
        
        # Generate suggested themes and vibes
        try:
            logger.info("Generating suggested themes and vibes")
            start_time = time.time()
            themes_vibes = await asyncio.wait_for(
                self.generate_suggested_themes_vibes(industry, sub_industry, all_analyses),
                timeout=DEFAULT_ANALYZER_TIMEOUT
            )
            logger.info(f"Completed themes and vibes generation in {time.time() - start_time:.2f}s")
            all_analyses["suggested_themes_vibes"] = themes_vibes
        except asyncio.TimeoutError:
            error_info = {
                "analyzer": "themes_vibes",
                "error": f"Analysis timed out after {DEFAULT_ANALYZER_TIMEOUT}s",
                "traceback": ""
            }
            analysis_errors.append(error_info)
            logger.error(f"Themes and vibes generation timed out after {DEFAULT_ANALYZER_TIMEOUT}s")
            all_analyses["suggested_themes_vibes"] = self._generate_fallback_themes_vibes()
        except Exception as e:
            error_info = {
                "analyzer": "themes_vibes",
                "error": str(e),
                "traceback": traceback.format_exc()
            }
            analysis_errors.append(error_info)
            logger.error(f"Themes and vibes generation failed: {str(e)}")
            all_analyses["suggested_themes_vibes"] = self._generate_fallback_themes_vibes()
        
        # Extract color and font trends
        try:
            logger.info("Extracting color and font trends")
            start_time = time.time()
            color_font_trends = await self.extract_color_font_trends(all_analyses.get("design_ux_trends", {}))
            logger.info(f"Completed color and font trends extraction in {time.time() - start_time:.2f}s")
            all_analyses["color_font_trends"] = color_font_trends
        except Exception as e:
            error_info = {
                "analyzer": "color_font_trends",
                "error": str(e),
                "traceback": traceback.format_exc()
            }
            analysis_errors.append(error_info)
            logger.error(f"Color and font trends extraction failed: {str(e)}")
            all_analyses["color_font_trends"] = {
                "color_palettes": [],
                "typography_trends": [],
                "is_fallback_data": True
            }
        
        # Generate imagery guidelines
        try:
            logger.info("Generating imagery guidelines")
            start_time = time.time()
            imagery_guidelines = await asyncio.wait_for(
                self.generate_imagery_guidelines(industry, sub_industry, all_analyses.get("design_ux_trends", {})),
                timeout=DEFAULT_ANALYZER_TIMEOUT
            )
            logger.info(f"Completed imagery guidelines generation in {time.time() - start_time:.2f}s")
            all_analyses["imagery_guidelines"] = imagery_guidelines
        except asyncio.TimeoutError:
            error_info = {
                "analyzer": "imagery_guidelines",
                "error": f"Analysis timed out after {DEFAULT_ANALYZER_TIMEOUT}s",
                "traceback": ""
            }
            analysis_errors.append(error_info)
            logger.error(f"Imagery guidelines generation timed out after {DEFAULT_ANALYZER_TIMEOUT}s")
            all_analyses["imagery_guidelines"] = self._generate_fallback_imagery_guidelines()
        except Exception as e:
            error_info = {
                "analyzer": "imagery_guidelines",
                "error": str(e),
                "traceback": traceback.format_exc()
            }
            analysis_errors.append(error_info)
            logger.error(f"Imagery guidelines generation failed: {str(e)}")
            all_analyses["imagery_guidelines"] = self._generate_fallback_imagery_guidelines()
        
        # Generate design UX trends if not already present
        if "design_ux_trends" not in all_analyses or not all_analyses.get("design_ux_trends", {}).get("design_ux_trends"):
            try:
                logger.info("Generating design UX trends")
                start_time = time.time()
                design_ux_trends = await asyncio.wait_for(
                    self.generate_design_ux_trends(industry, sub_industry),
                    timeout=DEFAULT_ANALYZER_TIMEOUT
                )
                logger.info(f"Completed design UX trends generation in {time.time() - start_time:.2f}s")
                all_analyses["design_ux_trends"] = design_ux_trends
            except asyncio.TimeoutError:
                error_info = {
                    "analyzer": "design_ux_trends",
                    "error": f"Analysis timed out after {DEFAULT_ANALYZER_TIMEOUT}s",
                    "traceback": ""
                }
                analysis_errors.append(error_info)
                logger.error(f"Design UX trends generation timed out after {DEFAULT_ANALYZER_TIMEOUT}s")
                all_analyses["design_ux_trends"] = self._generate_fallback_design_ux_trends()
            except Exception as e:
                error_info = {
                    "analyzer": "design_ux_trends",
                    "error": str(e),
                    "traceback": traceback.format_exc()
                }
                analysis_errors.append(error_info)
                logger.error(f"Design UX trends generation failed: {str(e)}")
                all_analyses["design_ux_trends"] = self._generate_fallback_design_ux_trends()
        
        # Generate tone messaging trends if not already present
        if "tone_messaging_trends" not in all_analyses or not all_analyses.get("tone_messaging_trends", {}).get("tone_messaging_trends"):
            try:
                logger.info("Generating tone messaging trends")
                start_time = time.time()
                tone_messaging_trends = await asyncio.wait_for(
                    self.generate_tone_messaging_trends(industry, sub_industry),
                    timeout=DEFAULT_ANALYZER_TIMEOUT
                )
                logger.info(f"Completed tone messaging trends generation in {time.time() - start_time:.2f}s")
                all_analyses["tone_messaging_trends"] = tone_messaging_trends
            except asyncio.TimeoutError:
                error_info = {
                    "analyzer": "tone_messaging_trends",
                    "error": f"Analysis timed out after {DEFAULT_ANALYZER_TIMEOUT}s",
                    "traceback": ""
                }
                analysis_errors.append(error_info)
                logger.error(f"Tone messaging trends generation timed out after {DEFAULT_ANALYZER_TIMEOUT}s")
                all_analyses["tone_messaging_trends"] = self._generate_fallback_tone_messaging_trends()
            except Exception as e:
                error_info = {
                    "analyzer": "tone_messaging_trends",
                    "error": str(e),
                    "traceback": traceback.format_exc()
                }
                analysis_errors.append(error_info)
                logger.error(f"Tone messaging trends generation failed: {str(e)}")
                all_analyses["tone_messaging_trends"] = self._generate_fallback_tone_messaging_trends()
        
        # Add errors to the output
        all_analyses["errors"] = analysis_errors
        
        logger.info(f"Completed trend analysis for {url}")
        return all_analyses


class OutputFormatter:
    def format_output(self, url: str, industry_info: Dict[str, Any], analysis_results: Dict[str, Any], scan_duration_ms: int) -> Dict[str, Any]:
        # Format the output according to the required schema
        output = {
            "meta": {
                "url": url,
                "scan_date": datetime.now().isoformat(),
                "scan_duration_ms": scan_duration_ms
            },
            "industry_detection": industry_info,
            "errors": analysis_results.get("errors", [])
        }
        
        # Map fields to the required output format
        output["industry_trends"] = analysis_results.get("general_industry_trends", {})
        output["design_imagery_trends"] = analysis_results.get("design_ux_trends", {})
        output["tone_messaging_trends"] = analysis_results.get("content_messaging_trends", {})
        output["color_font_trends"] = analysis_results.get("color_font_trends", {})
        output["suggested_themes_vibes"] = analysis_results.get("suggested_themes_vibes", {})
        
        # Add new fields
        output["design_ux_trends"] = analysis_results.get("design_ux_trends", {}).get("design_ux_trends", [])
        output["cta_frameworks"] = analysis_results.get("cta_frameworks", {}).get("cta_frameworks", [])
        output["imagery_guidelines"] = analysis_results.get("imagery_guidelines", {}).get("imagery_guidelines", [])
        
        # Add revenue estimate
        if "conversion_rate_optimization" in analysis_results and "revenue_estimate" in analysis_results["conversion_rate_optimization"]:
            output["revenue_estimate"] = analysis_results["conversion_rate_optimization"]["revenue_estimate"]
        elif "conversion_rate_optimization" in analysis_results:
            # Create revenue estimate from existing data
            cro_data = analysis_results["conversion_rate_optimization"]
            est_conv = cro_data.get("estimated_conversion_rate", {})
            rev_impact = cro_data.get("revenue_impact", {})
            
            current_rate = est_conv.get("current", 0.02)
            potential_rate = est_conv.get("potential", 0.035)
            monthly_visitors = rev_impact.get("monthly_visitors", 5000)
            avg_order_value = rev_impact.get("average_order_value", 50)
            
            # Calculate estimated revenue increase
            current_revenue = monthly_visitors * current_rate * avg_order_value
            potential_revenue = monthly_visitors * potential_rate * avg_order_value
            revenue_increase = potential_revenue - current_revenue
            
            output["revenue_estimate"] = {
                "current_conversion_rate_estimate": current_rate,
                "potential_conversion_rate_with_improvements": potential_rate,
                "estimated_monthly_revenue_increase": f"${int(revenue_increase)} - ${int(revenue_increase * 1.5)}",
                "methodology_note": "Based on industry average improvements of 50-75% for key UX fixes."
            }
        else:
            # Create default revenue estimate
            output["revenue_estimate"] = {
                "current_conversion_rate_estimate": 0.02,
                "potential_conversion_rate_with_improvements": 0.035,
                "estimated_monthly_revenue_increase": "$5,000 - $7,500",
                "methodology_note": "Based on industry average improvements of 50-75% for key UX fixes."
            }
        
        # Add all other sections
        for key in [
            "seo_keyword_trends",
            "ad_platform_trends",
            "sustainability_ethical_trends",
            "consumer_behavior_insights",
            "competitor_analysis",
            "local_seo_opportunities",
            "technical_seo_check",
            "conversion_rate_optimization",
            "customer_journey_mapping",
            "ai_integration_conversion_friction",
            "recommended_opportunities"
        ]:
            output[key] = analysis_results.get(key, {})
        
        # Ensure all required fields are present
        required_fields = [
            "industry_trends", 
            "design_imagery_trends", 
            "tone_messaging_trends", 
            "color_font_trends", 
            "suggested_themes_vibes",
            "design_ux_trends",
            "cta_frameworks",
            "imagery_guidelines",
            "revenue_estimate"
        ]
        
        for field in required_fields:
            if field not in output or not output[field]:
                logger.warning(f"Required field '{field}' is missing or empty in output, adding empty object")
                output[field] = {}
        
        return output


class TrendEnrichment:
    def __init__(self):
        self.config = ConfigManager()
        self.api_hub = APIHub(self.config)
        self.data_collector = DataCollector(self.config, self.api_hub)
        self.industry_detector = IndustryDetector(self.config, self.api_hub)
        self.trend_analyzer = TrendAnalyzer(self.config, self.api_hub)
        self.output_formatter = OutputFormatter()
    
    async def analyze_url(self, url: str) -> Dict[str, Any]:
        start_time = time.time()
        errors = []
        
        try:
            # Initialize API clients
            await self.api_hub.initialize()
            
            # Collect website data with timeout
            logger.info(f"Collecting website data for {url}")
            try:
                website_data = await asyncio.wait_for(
                    self.data_collector.collect_website_data(url),
                    timeout=DEFAULT_API_TIMEOUT
                )
            except asyncio.TimeoutError:
                error_info = {
                    "component": "data_collector",
                    "error": f"Website data collection timed out after {DEFAULT_API_TIMEOUT}s",
                    "traceback": ""
                }
                errors.append(error_info)
                logger.error(f"Website data collection timed out after {DEFAULT_API_TIMEOUT}s")
                website_data = {
                    "error": f"Website data collection timed out after {DEFAULT_API_TIMEOUT}s",
                    "url": url,
                    "html": "",
                    "text": "",
                    "title": "",
                    "meta_description": "",
                    "meta_keywords": "",
                    "headings": {},
                    "links": [],
                    "images": []
                }
            except Exception as e:
                error_info = {
                    "component": "data_collector",
                    "error": str(e),
                    "traceback": traceback.format_exc()
                }
                errors.append(error_info)
                logger.error(f"Website data collection failed: {str(e)}")
                website_data = {
                    "error": str(e),
                    "url": url,
                    "html": "",
                    "text": "",
                    "title": "",
                    "meta_description": "",
                    "meta_keywords": "",
                    "headings": {},
                    "links": [],
                    "images": []
                }
            
            # Detect industry and sub-industry with timeout
            logger.info("Detecting industry")
            try:
                industry_info = await asyncio.wait_for(
                    self.industry_detector.detect_industry(url, website_data.get('html')),
                    timeout=DEFAULT_LLM_TIMEOUT
                )
            except asyncio.TimeoutError:
                error_info = {
                    "component": "industry_detector",
                    "error": f"Industry detection timed out after {DEFAULT_LLM_TIMEOUT}s",
                    "traceback": ""
                }
                errors.append(error_info)
                logger.error(f"Industry detection timed out after {DEFAULT_LLM_TIMEOUT}s")
                industry_info = {
                    "industry": "Technology",
                    "sub_industry": "Software Development",
                    "confidence": 0.3,
                    "related_industries": []
                }
            except Exception as e:
                error_info = {
                    "component": "industry_detector",
                    "error": str(e),
                    "traceback": traceback.format_exc()
                }
                errors.append(error_info)
                logger.error(f"Industry detection failed: {str(e)}")
                industry_info = {
                    "industry": "Technology",
                    "sub_industry": "Software Development",
                    "confidence": 0.3,
                    "related_industries": []
                }
            
            # Collect API data based on industry with timeout
            logger.info(f"Collecting API data for {industry_info['industry']}/{industry_info['sub_industry']}")
            try:
                api_data = await asyncio.wait_for(
                    self.data_collector.collect_api_data(
                        industry_info['industry'],
                        industry_info['sub_industry']
                    ),
                    timeout=DEFAULT_API_TIMEOUT * 2  # Give more time for API data collection
                )
            except asyncio.TimeoutError:
                error_info = {
                    "component": "data_collector",
                    "error": f"API data collection timed out after {DEFAULT_API_TIMEOUT * 2}s",
                    "traceback": ""
                }
                errors.append(error_info)
                logger.error(f"API data collection timed out after {DEFAULT_API_TIMEOUT * 2}s")
                api_data = {}
            except Exception as e:
                error_info = {
                    "component": "data_collector",
                    "error": str(e),
                    "traceback": traceback.format_exc()
                }
                errors.append(error_info)
                logger.error(f"API data collection failed: {str(e)}")
                api_data = {}
            
            # Analyze trends
            logger.info("Analyzing trends")
            try:
                analysis_results = await self.trend_analyzer.analyze_trends(
                    url, industry_info, website_data, api_data
                )
                # Add any errors from analyzers
                if "errors" in analysis_results:
                    errors.extend(analysis_results.pop("errors", []))
            except Exception as e:
                error_info = {
                    "component": "trend_analyzer",
                    "error": str(e),
                    "traceback": traceback.format_exc()
                }
                errors.append(error_info)
                logger.error(f"Trend analysis failed: {str(e)}")
                analysis_results = {}
            
            # Calculate scan duration
            scan_duration_ms = int((time.time() - start_time) * 1000)
            
            # Format output
            logger.info("Formatting output")
            output = self.output_formatter.format_output(
                url, industry_info, analysis_results, scan_duration_ms
            )
            
            # Add collected errors to output
            if errors:
                output["errors"] = errors
            
            # Ensure all required fields are present, even if empty
            required_fields = [
                "industry_trends", 
                "design_imagery_trends", 
                "tone_messaging_trends", 
                "color_font_trends", 
                "suggested_themes_vibes",
                "design_ux_trends",
                "cta_frameworks",
                "imagery_guidelines",
                "revenue_estimate"
            ]
            
            for field in required_fields:
                if field not in output or not output[field]:
                    logger.warning(f"Required field '{field}' is missing or empty, generating fallback data")
                    output[field] = self._generate_fallback_data(field, industry_info)
            
            logger.info(f"Analysis completed in {scan_duration_ms/1000:.2f}s")
            
            # Save output to JSON file
            self._save_output_to_file(url, output)
            
            return output
        except Exception as e:
            logger.error(f"Error analyzing URL {url}: {str(e)}", exc_info=True)
            
            # Return a minimal valid output with error information
            scan_duration_ms = int((time.time() - start_time) * 1000)
            error_info = {
                "component": "trend_enrichment",
                "error": str(e),
                "traceback": traceback.format_exc()
            }
            errors.append(error_info)
            
            output = {
                "meta": {
                    "url": url,
                    "scan_date": datetime.now().isoformat(),
                    "scan_duration_ms": scan_duration_ms
                },
                "industry_detection": {
                    "industry": "Unknown",
                    "sub_industry": "Unknown",
                    "confidence": 0.0,
                    "related_industries": []
                },
                "industry_trends": self._generate_fallback_data("industry_trends", {"industry": "Unknown"}),
                "design_imagery_trends": self._generate_fallback_data("design_imagery_trends", {"industry": "Unknown"}),
                "tone_messaging_trends": self._generate_fallback_data("tone_messaging_trends", {"industry": "Unknown"}),
                "color_font_trends": self._generate_fallback_data("color_font_trends", {"industry": "Unknown"}),
                "suggested_themes_vibes": self._generate_fallback_data("suggested_themes_vibes", {"industry": "Unknown"}),
                "design_ux_trends": self._generate_fallback_data("design_ux_trends", {"industry": "Unknown"})["design_ux_trends"],
                "cta_frameworks": self._generate_fallback_data("cta_frameworks", {"industry": "Unknown"})["cta_frameworks"],
                "imagery_guidelines": self._generate_fallback_data("imagery_guidelines", {"industry": "Unknown"})["imagery_guidelines"],
                "revenue_estimate": {
                    "current_conversion_rate_estimate": 0.02,
                    "potential_conversion_rate_with_improvements": 0.035,
                    "estimated_monthly_revenue_increase": "$5,000 - $7,500",
                    "methodology_note": "Based on industry average improvements of 50-75% for key UX fixes."
                },
                "errors": errors
            }
            
            # Save output to JSON file even in case of error
            self._save_output_to_file(url, output)
            
            return output
        finally:
            # Close API connections
            try:
                await self.api_hub.close()
            except Exception as e:
                logger.warning(f"Error closing API connections: {str(e)}")
    
    def _generate_fallback_data(self, field_name: str, industry_info: Dict[str, Any]) -> Dict[str, Any]:
        """Generate fallback data for missing fields"""
        industry = industry_info.get("industry", "Unknown")
        
        if field_name == "industry_trends":
            return {
                "real_time_shifts": [
                    {
                        "trend": f"Digital transformation in {industry}",
                        "velocity": "Growing",
                        "adoption_rate": 0.65,
                        "sources": ["fallback generation"]
                    },
                    {
                        "trend": "Mobile-first customer experience",
                        "velocity": "Steady",
                        "adoption_rate": 0.75,
                        "sources": ["fallback generation"]
                    }
                ],
                "predictive_shifts": [
                    {
                        "trend": "AI-powered personalization",
                        "expected_impact": "High",
                        "timeframe": "6-12 months",
                        "confidence": 0.80
                    }
                ],
                "consumer_trends": [
                    {
                        "trend": "Demand for transparency",
                        "momentum": "Strong",
                        "audience_segments": ["Millennials", "Gen Z"]
                    }
                ],
                "is_fallback_data": True
            }
        
        elif field_name == "design_imagery_trends":
            return {
                "color_palettes": [
                    {
                        "palette_name": "Modern Professional",
                        "colors": ["#2D3142", "#4F5D75", "#BFC0C0", "#FFFFFF", "#EF8354"],
                        "usage_percentage": 0.40
                    }
                ],
                "typography_trends": [
                    {
                        "trend": "Sans-serif minimalism",
                        "popular_fonts": ["Roboto", "Open Sans", "Montserrat"],
                        "usage_growth": 0.22
                    }
                ],
                "layout_patterns": [
                    {
                        "pattern": "Card-based content",
                        "adoption_rate": 0.65,
                        "user_engagement_impact": "High"
                    }
                ],
                "visual_expectations": [
                    {
                        "expectation": "High-quality imagery",
                        "consumer_demand": "High",
                        "implementation_priority": "High"
                    }
                ],
                "is_fallback_data": True
            }
        
        elif field_name == "tone_messaging_trends":
            return {
                "tone_of_voice": [
                    {
                        "trend": "Professional and authoritative",
                        "effectiveness": "Medium",
                        "audience_response": "Positive for B2B"
                    },
                    {
                        "trend": "Conversational and friendly",
                        "effectiveness": "High",
                        "audience_response": "Positive for B2C"
                    }
                ],
                "persuasive_frameworks": [
                    {
                        "framework": "Problem-solution-benefit",
                        "effectiveness": 0.8,
                        "best_for": ["Direct response", "Product marketing"]
                    }
                ],
                "content_types": [
                    {
                        "type": "How-to guides and tutorials",
                        "performance_metric": "2x higher engagement",
                        "platform_fit": ["Blog", "YouTube"]
                    }
                ],
                "is_fallback_data": True
            }
        
        elif field_name == "color_font_trends":
            return {
                "color_palettes": [
                    {
                        "palette_name": "Modern Professional",
                        "colors": ["#2D3142", "#4F5D75", "#BFC0C0", "#FFFFFF", "#EF8354"],
                        "usage_percentage": 0.40
                    },
                    {
                        "palette_name": "Clean Minimal",
                        "colors": ["#FFFFFF", "#F5F5F5", "#E0E0E0", "#333333", "#4A90E2"],
                        "usage_percentage": 0.35
                    }
                ],
                "typography_trends": [
                    {
                        "trend": "Sans-serif dominance",
                        "popular_fonts": ["Roboto", "Open Sans", "Montserrat"],
                        "usage_growth": 0.25
                    },
                    {
                        "trend": "Variable fonts",
                        "popular_fonts": ["Inter", "Roboto Flex", "Source Sans Variable"],
                        "usage_growth": 0.15
                    }
                ],
                "is_fallback_data": True
            }
        
        elif field_name == "suggested_themes_vibes":
            return {
                "visual_themes": [
                    {
                        "theme": "Modern minimalism",
                        "description": "Clean layouts with ample white space, focused on content and usability",
                        "audience_resonance": "High with professionals and younger audiences"
                    },
                    {
                        "theme": "Bold typography and color accents",
                        "description": "Strong typographic hierarchy with strategic color highlights",
                        "audience_resonance": "Good for creating memorable brand impressions"
                    }
                ],
                "content_themes": [
                    {
                        "theme": "Educational storytelling",
                        "description": "Informative content presented through engaging narratives",
                        "audience_resonance": "High with information-seeking audiences"
                    },
                    {
                        "theme": "Problem-solution frameworks",
                        "description": "Content structured around identifying pain points and providing clear solutions",
                        "audience_resonance": "Strong with decision-makers"
                    }
                ],
                "emotional_vibes": [
                    {
                        "vibe": "Confident expertise",
                        "description": "Authoritative but accessible tone that builds trust",
                        "audience_resonance": "Strong with B2B and professional services audiences"
                    },
                    {
                        "vibe": "Friendly and conversational",
                        "description": "Warm, approachable tone that feels like talking to a knowledgeable friend",
                        "audience_resonance": "High with consumer brands and services"
                    }
                ],
                "innovative_combinations": [
                    {
                        "combination": "Tech-enabled humanity",
                        "description": "Balancing cutting-edge technology with human warmth and connection",
                        "differentiation_potential": "High in technology and digital service sectors"
                    }
                ],
                "is_fallback_data": True
            }
        
        elif field_name == "design_ux_trends":
            return {
                "design_ux_trends": [
                    {
                        "trend": "Minimalist Navigation with Hero Imagery",
                        "adoption_rate": 0.62,
                        "user_engagement_impact": "High",
                        "recommendations": [
                            "Reduce clutter",
                            "Add large, consistent hero image",
                            "Use clear typography hierarchy"
                        ]
                    },
                    {
                        "trend": "Mobile-First Design",
                        "adoption_rate": 0.85,
                        "user_engagement_impact": "Very High",
                        "recommendations": [
                            "Prioritize mobile experience",
                            "Use responsive design principles",
                            "Optimize tap targets for mobile"
                        ]
                    },
                    {
                        "trend": "Micro-interactions",
                        "adoption_rate": 0.45,
                        "user_engagement_impact": "Medium",
                        "recommendations": [
                            "Add subtle animations on hover/click",
                            "Provide visual feedback for user actions",
                            "Keep animations subtle and purposeful"
                        ]
                    }
                ],
                "is_fallback_data": True
            }
        
        elif field_name == "cta_frameworks":
            return {
                "cta_frameworks": [
                    {
                        "cta_example": "Submit",
                        "analysis": "Weak clarity, generic",
                        "recommended_rewrite": "Get Your Free Quote Now",
                        "placement_score": 0.4
                    },
                    {
                        "cta_example": "Learn More",
                        "analysis": "Medium clarity, common but unexciting",
                        "recommended_rewrite": "Discover How It Works For You",
                        "placement_score": 0.6
                    },
                    {
                        "cta_example": "Buy Now",
                        "analysis": "Strong clarity, direct",
                        "recommended_rewrite": "Secure Yours Today - Limited Stock!",
                        "placement_score": 0.8
                    }
                ],
                "is_fallback_data": True
            }
        
        elif field_name == "imagery_guidelines":
            return {
                "imagery_guidelines": [
                    {
                        "style": "Authentic lifestyle photography",
                        "trend_enriched": True,
                        "recommendations": [
                            "Use real people in natural settings",
                            "Avoid overly posed or stock-looking images",
                            "Ensure diverse representation"
                        ]
                    },
                    {
                        "style": "Clean product photography",
                        "trend_enriched": True,
                        "recommendations": [
                            "Use consistent lighting and backgrounds",
                            "Show products from multiple angles",
                            "Include context of use where appropriate"
                        ]
                    },
                    {
                        "style": "Minimalist graphics",
                        "trend_enriched": True,
                        "recommendations": [
                            "Use simple, clean illustrations",
                            "Maintain consistent line weights",
                            "Limit color palette to brand colors"
                        ]
                    }
                ],
                "is_fallback_data": True
            }
        
        else:
            return {"is_fallback_data": True}
    
    def _save_output_to_file(self, url: str, output: Dict[str, Any]) -> None:
        """Save the output to a JSON file named after the URL domain"""
        try:
            # Create a filename from the URL
            parsed_url = urllib.parse.urlparse(url)
            domain = parsed_url.netloc
            if not domain:
                # If URL doesn't have a domain (e.g., it's just a path), use the whole URL
                domain = url
            
            # Replace non-alphanumeric characters with underscores
            safe_domain = re.sub(r'[^a-zA-Z0-9]', '_', domain)
            filename = f"{safe_domain}.json"
            
            # Ensure the filename is not too long
            if len(filename) > 100:
                filename = filename[:100] + ".json"
            
            # Write the output to the file
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(output, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Output saved to {filename}")
        except Exception as e:
            logger.error(f"Error saving output to file: {str(e)}")


async def main(url: str) -> Dict[str, Any]:
    trend_enrichment = TrendEnrichment()
    try:
        result = await asyncio.wait_for(
            trend_enrichment.analyze_url(url),
            timeout=600  # 10 minutes total timeout for the entire process
        )
        return result
    except asyncio.TimeoutError:
        logger.error(f"Complete analysis timed out after 600s")
        error_result = {
            "meta": {
                "url": url,
                "scan_date": datetime.now().isoformat(),
                "scan_duration_ms": 600000,
                "status": "timeout"
            },
            "industry_detection": {
                "industry": "Unknown",
                "sub_industry": "Unknown",
                "confidence": 0.0,
                "related_industries": []
            },
            "industry_trends": {},
            "design_imagery_trends": {},
            "tone_messaging_trends": {},
            "color_font_trends": {},
            "suggested_themes_vibes": {},
            "design_ux_trends": [],
            "cta_frameworks": [],
            "imagery_guidelines": [],
            "revenue_estimate": {
                "current_conversion_rate_estimate": 0.02,
                "potential_conversion_rate_with_improvements": 0.035,
                "estimated_monthly_revenue_increase": "$5,000 - $7,500",
                "methodology_note": "Based on industry average improvements of 50-75% for key UX fixes."
            },
            "errors": [
                {
                    "component": "main",
                    "error": "Complete analysis timed out after 600s",
                    "traceback": ""
                }
            ]
        }
        
        # Save error result to file
        trend_enrichment._save_output_to_file(url, error_result)
        
        return error_result


def cli_main():
    parser = argparse.ArgumentParser(description="Trend Enrichment Tool")
    subparsers = parser.add_subparsers(dest="command", help="Command to run")
    
    # Scan command
    scan_parser = subparsers.add_parser("scan", help="Scan a URL for trend enrichment")
    scan_parser.add_argument("url", help="URL to analyze")
    scan_parser.add_argument("--timeout", type=int, default=600, help="Total timeout in seconds")
    
    args = parser.parse_args()
    
    if args.command == "scan":
        try:
            result = asyncio.run(asyncio.wait_for(main(args.url), timeout=args.timeout))
            print(json.dumps(result, indent=2), file=sys.stdout)
        except asyncio.TimeoutError:
            error_result = {
                "meta": {
                    "url": args.url,
                    "scan_date": datetime.now().isoformat(),
                    "scan_duration_ms": args.timeout * 1000,
                    "status": "timeout"
                },
                "errors": [
                    {
                        "component": "main",
                        "error": f"Complete analysis timed out after {args.timeout}s",
                        "traceback": ""
                    }
                ]
            }
            print(json.dumps(error_result, indent=2), file=sys.stdout)
            
            # Save error result to file
            trend_enrichment = TrendEnrichment()
            trend_enrichment._save_output_to_file(args.url, error_result)
        except Exception as e:
            error_result = {
                "meta": {
                    "url": args.url,
                    "scan_date": datetime.now().isoformat(),
                    "status": "error"
                },
                "errors": [
                    {
                        "component": "main",
                        "error": str(e),
                        "traceback": traceback.format_exc()
                    }
                ]
            }
            print(json.dumps(error_result, indent=2), file=sys.stdout)
            
            # Save error result to file
            trend_enrichment = TrendEnrichment()
            trend_enrichment._save_output_to_file(args.url, error_result)
    else:
        parser.print_help()


if __name__ == "__main__":
    cli_main()
