#!/usr/bin/env python3
"""
audit_design_bot.py - Comprehensive Website Design Audit Bot
Analyzes design, accessibility, UX, branding, messaging, and automation opportunities
"""

import asyncio
import logging
import aiohttp
import requests
import json
import os
import re
import time
from datetime import datetime
from urllib.parse import urljoin, urlparse
from typing import Dict, List, Optional, Any
import argparse

# Third-party imports
from bs4 import BeautifulSoup
import openai
import anthropic
from dotenv import load_dotenv
from loguru import logger
import pandas as pd
from textstat import flesch_kincaid_grade, flesch_reading_ease

# Load environment variables
load_dotenv()

class WebsiteAuditor:
    def __init__(self, openai_api_key=None, claude_api_key=None):
        """Initialize the audit bot with API keys and configurations"""
        self.openai_key = openai_api_key or os.getenv('OPENAI_API_KEY')
        self.claude_key = claude_api_key or os.getenv('CLAUDE_API_KEY')
        self.google_fonts_key = os.getenv('GOOGLE_FONTS_API_KEY')
        self.azure_vision_key = os.getenv('AZURE_VISION_API_KEY')
        self.azure_vision_endpoint = os.getenv('AZURE_VISION_ENDPOINT')
        self.serpapi_key = os.getenv('SERPAPI_KEY')
        self.pagespeed_key = os.getenv('GOOGLE_PAGESPEED_API_KEY')
        
        self.setup_apis()
        self.setup_logging()
        self.enrichment_data = {}
        self.scraped_data = {}
        self.audit_results = {}
        self.start_time = time.time()
        self.url = None
        
    def setup_apis(self):
        """Setup API clients and keys"""
        # Initialize API clients
        if self.openai_key:
            openai.api_key = self.openai_key
        
        if self.claude_key:
            self.claude_client = anthropic.Anthropic(api_key=self.claude_key)
    
    def setup_logging(self):
        """Setup logging configuration"""
        logger.add("audit_design_bot.log", rotation="10 MB")
        logger.info("Audit Design Bot initialized")
    
    def load_enrichment_data(self, domain: str) -> Dict:
        """Load trend enrichment data from JSON file"""
        filename = f"{domain.replace('.', '_')}.json"
        try:
            with open(filename, 'r', encoding='utf-8') as f:
                data = json.load(f)
                logger.info(f"Loaded enrichment data from {filename}")
                return data
        except FileNotFoundError:
            logger.warning(f"Enrichment file {filename} not found, will scrape directly")
            return {}
        except Exception as e:
            logger.error(f"Error loading enrichment data: {e}")
            return {}
    
    async def scrape_website(self, url: str) -> Dict:
        """Scrape website content and structure"""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=30) as response:
                    html = await response.text()
                    
            soup = BeautifulSoup(html, 'html.parser')
            
            # Extract comprehensive data
            scraped_data = {
                'html': html,
                'soup': soup,
                'title': soup.find('title').get_text() if soup.find('title') else '',
                'meta_description': self.get_meta_description(soup),
                'headings': self.extract_headings(soup),
                'links': self.extract_links(soup, url),
                'images': self.extract_images(soup, url),
                'forms': self.extract_forms(soup),
                'styles': self.extract_styles(soup, url),
                'scripts': self.extract_scripts(soup),
                'text_content': soup.get_text(),
                'cta_buttons': self.extract_cta_buttons(soup),
                'navigation': self.extract_navigation(soup)
            }
            
            logger.info(f"Successfully scraped {url}")
            return scraped_data
            
        except Exception as e:
            logger.error(f"Error scraping {url}: {e}")
            return {}
    
    def get_meta_description(self, soup: BeautifulSoup) -> str:
        """Extract meta description"""
        meta_desc = soup.find('meta', attrs={'name': 'description'})
        return meta_desc.get('content', '') if meta_desc else ''
    
    def extract_headings(self, soup: BeautifulSoup) -> Dict:
        """Extract all heading tags"""
        headings = {}
        for i in range(1, 7):
            tag = f'h{i}'
            headings[tag] = [h.get_text().strip() for h in soup.find_all(tag)]
        return headings
    
    def extract_links(self, soup: BeautifulSoup, base_url: str) -> Dict:
        """Extract and categorize links"""
        links = {'internal': [], 'external': []}
        base_domain = urlparse(base_url).netloc
        
        for link in soup.find_all('a', href=True):
            href = link['href']
            full_url = urljoin(base_url, href)
            link_domain = urlparse(full_url).netloc
            
            link_data = {
                'url': full_url,
                'text': link.get_text().strip(),
                'title': link.get('title', '')
            }
            
            if link_domain == base_domain or not link_domain:
                links['internal'].append(link_data)
            else:
                links['external'].append(link_data)
        
        return links
    
    def extract_images(self, soup: BeautifulSoup, base_url: str) -> List[Dict]:
        """Extract image information"""
        images = []
        for img in soup.find_all('img'):
            src = img.get('src', '')
            if src:
                images.append({
                    'src': urljoin(base_url, src),
                    'alt': img.get('alt', ''),
                    'title': img.get('title', ''),
                    'width': img.get('width', ''),
                    'height': img.get('height', '')
                })
        return images
    
    def extract_forms(self, soup: BeautifulSoup) -> List[Dict]:
        """Extract form information"""
        forms = []
        for form in soup.find_all('form'):
            form_data = {
                'action': form.get('action', ''),
                'method': form.get('method', 'get'),
                'inputs': []
            }
            
            for input_tag in form.find_all(['input', 'textarea', 'select']):
                form_data['inputs'].append({
                    'type': input_tag.get('type', ''),
                    'name': input_tag.get('name', ''),
                    'placeholder': input_tag.get('placeholder', ''),
                    'required': input_tag.has_attr('required')
                })
            
            forms.append(form_data)
        return forms
    
    def extract_styles(self, soup: BeautifulSoup, base_url: str) -> Dict:
        """Extract CSS and style information"""
        styles = {
            'external_stylesheets': [],
            'inline_styles': [],
            'style_blocks': []
        }
        
        # External stylesheets
        for link in soup.find_all('link', rel='stylesheet'):
            href = link.get('href', '')
            if href:
                styles['external_stylesheets'].append(urljoin(base_url, href))
        
        # Inline styles
        for element in soup.find_all(style=True):
            styles['inline_styles'].append(element['style'])
        
        # Style blocks
        for style_tag in soup.find_all('style'):
            styles['style_blocks'].append(style_tag.get_text())
        
        return styles
    
    def extract_scripts(self, soup: BeautifulSoup) -> List[str]:
        """Extract JavaScript sources"""
        scripts = []
        for script in soup.find_all('script', src=True):
            scripts.append(script['src'])
        return scripts
    
    def extract_cta_buttons(self, soup: BeautifulSoup) -> List[Dict]:
        """Extract call-to-action buttons"""
        ctas = []
        
        # Look for buttons and links that look like CTAs
        for element in soup.find_all(['button', 'a']):
            text = element.get_text().strip().lower()
            classes = ' '.join(element.get('class', []))
            
            # Common CTA keywords
            cta_keywords = ['buy', 'shop', 'order', 'subscribe', 'sign up', 'get started', 
                          'learn more', 'contact', 'download', 'try', 'free', 'now']
            
            if any(keyword in text for keyword in cta_keywords) or 'btn' in classes:
                ctas.append({
                    'text': element.get_text().strip(),
                    'tag': element.name,
                    'classes': classes,
                    'href': element.get('href', ''),
                    'type': element.get('type', '')
                })
        
        return ctas
    
    def extract_navigation(self, soup: BeautifulSoup) -> Dict:
        """Extract navigation structure"""
        nav_data = {
            'main_nav': [],
            'footer_nav': [],
            'breadcrumbs': []
        }
        
        # Main navigation
        nav_tags = soup.find_all(['nav', 'ul', 'ol'])
        for nav in nav_tags:
            if nav.find_parent('footer'):
                continue
            links = [{'text': a.get_text().strip(), 'href': a.get('href', '')} 
                    for a in nav.find_all('a')]
            if links:
                nav_data['main_nav'].extend(links)
        
        # Footer navigation
        footer = soup.find('footer')
        if footer:
            footer_links = [{'text': a.get_text().strip(), 'href': a.get('href', '')} 
                          for a in footer.find_all('a')]
            nav_data['footer_nav'] = footer_links
        
        return nav_data
    
    async def analyze_design_visual_identity(self, url: str) -> Dict:
        """1. Design & Visual Identity Analysis"""
        logger.info("Analyzing Design & Visual Identity")
        
        analysis = {
            'font_families': [],
            'color_palette': [],
            'logo_analysis': {},
            'stylesheet_analysis': {},
            'image_style': {},
            'trend_matching': {},
            'enrichment_used': False
        }
        
        # Check enrichment data first
        if 'design_trends' in self.enrichment_data:
            analysis['trend_matching'] = self.enrichment_data['design_trends']
            analysis['enrichment_used'] = True
        
        # Analyze fonts
        analysis['font_families'] = await self.analyze_fonts()
        
        # Analyze colors
        analysis['color_palette'] = await self.analyze_colors()
        
        # Logo analysis
        analysis['logo_analysis'] = self.analyze_logo()
        
        # Stylesheet analysis
        analysis['stylesheet_analysis'] = self.analyze_stylesheets()
        
        # Image style detection
        analysis['image_style'] = self.analyze_image_styles()
        
        return analysis
    
    async def analyze_fonts(self) -> List[Dict]:
        """Analyze font usage"""
        fonts = []
        
        # Extract fonts from CSS
        for style_block in self.scraped_data.get('styles', {}).get('style_blocks', []):
            font_matches = re.findall(r'font-family:\s*([^;]+)', style_block, re.IGNORECASE)
            for match in font_matches:
                fonts.append({
                    'family': match.strip().replace('"', '').replace("'", ''),
                    'source': 'inline_css'
                })
        
        # Check Google Fonts if API key available
        if self.google_fonts_key:
            try:
                response = requests.get(
                    f'https://www.googleapis.com/webfonts/v1/webfonts?key={self.google_fonts_key}'
                )
                if response.status_code == 200:
                    google_fonts = response.json()
                    # Match found fonts with Google Fonts
                    for font in fonts:
                        for gfont in google_fonts.get('items', []):
                            if font['family'].lower() in gfont['family'].lower():
                                font['google_font'] = True
                                font['variants'] = gfont.get('variants', [])
                                break
            except Exception as e:
                logger.warning(f"Google Fonts API error: {e}")
        
        return fonts
    
    async def analyze_colors(self) -> List[Dict]:
        """Analyze color palette"""
        colors = []
        
        # Extract colors from CSS
        for style_block in self.scraped_data.get('styles', {}).get('style_blocks', []):
            # Find hex colors
            hex_colors = re.findall(r'#([A-Fa-f0-9]{6}|[A-Fa-f0-9]{3})', style_block)
            for color in hex_colors:
                colors.append({
                    'value': f'#{color}',
                    'type': 'hex',
                    'contrast_ratio': self.calculate_contrast_ratio(f'#{color}')
                })
            
            # Find RGB colors
            rgb_colors = re.findall(r'rgb\((\d+),\s*(\d+),\s*(\d+)\)', style_block)
            for r, g, b in rgb_colors:
                hex_color = f'#{int(r):02x}{int(g):02x}{int(b):02x}'
                colors.append({
                    'value': hex_color,
                    'type': 'rgb',
                    'contrast_ratio': self.calculate_contrast_ratio(hex_color)
                })
        
        return colors
    
    def calculate_contrast_ratio(self, color: str) -> str:
        """Calculate contrast ratio against white background"""
        try:
            # Simple contrast calculation
            hex_color = color.replace('#', '')
            if len(hex_color) == 3:
                hex_color = ''.join([c*2 for c in hex_color])
                
            r = int(hex_color[0:2], 16)
            g = int(hex_color[2:4], 16)
            b = int(hex_color[4:6], 16)
            
            # Calculate relative luminance
            luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255
            
            if luminance > 0.5:
                return "Good"
            elif luminance > 0.3:
                return "Fair"
            else:
                return "Poor"
        except Exception:
            return "Unknown"
    
    def analyze_logo(self) -> Dict:
        """Analyze logo placement and consistency"""
        logo_analysis = {
            'found': False,
            'placement': 'unknown',
            'alt_text': '',
            'consistency': 'unknown'
        }
        
        # Look for logo images
        for img in self.scraped_data.get('images', []):
            alt_text = img.get('alt', '').lower()
            src = img.get('src', '').lower()
            
            if any(keyword in alt_text or keyword in src 
                  for keyword in ['logo', 'brand', 'company']):
                logo_analysis['found'] = True
                logo_analysis['alt_text'] = img.get('alt', '')
                
                # Determine placement (simplified)
                if 'header' in str(img) or 'nav' in str(img):
                    logo_analysis['placement'] = 'header'
                elif 'footer' in str(img):
                    logo_analysis['placement'] = 'footer'
                break
        
        return logo_analysis
    
    def analyze_stylesheets(self) -> Dict:
        """Analyze stylesheet structure"""
        styles = self.scraped_data.get('styles', {})
        
        return {
            'external_count': len(styles.get('external_stylesheets', [])),
            'inline_count': len(styles.get('inline_styles', [])),
            'style_blocks_count': len(styles.get('style_blocks', [])),
            'recommendation': 'Use external stylesheets for better caching' 
                           if len(styles.get('inline_styles', [])) > 5 
                           else 'Good stylesheet organization'
        }
    
    def analyze_image_styles(self) -> Dict:
        """Analyze image styling consistency"""
        images = self.scraped_data.get('images', [])
        
        return {
            'total_images': len(images),
            'images_with_alt': len([img for img in images if img.get('alt')]),
            'alt_text_coverage': f"{len([img for img in images if img.get('alt')]) / max(len(images), 1) * 100:.1f}%",
            'style_consistency': 'Needs review'  # Simplified for now
        }
    
    async def analyze_accessibility(self, url: str) -> Dict:
        """2. Accessibility Analysis"""
        logger.info("Analyzing Accessibility")
        
        analysis = {
            'alt_text_coverage': {},
            'font_size_analysis': {},
            'color_contrast': {},
            'aria_attributes': {},
            'mobile_responsiveness': {},
            'enrichment_used': False
        }
        
        # Alt text coverage
        images = self.scraped_data.get('images', [])
        total_images = len(images)
        images_with_alt = len([img for img in images if img.get('alt', '').strip()])
        
        analysis['alt_text_coverage'] = {
            'total_images': total_images,
            'images_with_alt': images_with_alt,
            'coverage_percentage': (images_with_alt / max(total_images, 1)) * 100,
            'missing_alt_images': [img['src'] for img in images if not img.get('alt', '').strip()]
        }
        
        # Font size analysis
        analysis['font_size_analysis'] = await self.analyze_font_sizes()
        
        # Color contrast
        analysis['color_contrast'] = self.analyze_color_contrast()
        
        # ARIA attributes
        analysis['aria_attributes'] = self.analyze_aria_attributes()
        
        # Mobile responsiveness
        analysis['mobile_responsiveness'] = self.analyze_mobile_responsiveness()
        
        return analysis
    
    async def analyze_font_sizes(self) -> Dict:
        """Analyze font sizes for accessibility"""
        font_analysis = {
            'base_font_size': 'unknown',
            'small_text_count': 0,
            'accessibility_score': 'good'
        }
        
        # Look for font-size declarations in CSS
        small_fonts = []
        for style_block in self.scraped_data.get('styles', {}).get('style_blocks', []):
            font_sizes = re.findall(r'font-size:\s*(\d+(?:\.\d+)?)(px|em|rem|%)', style_block, re.IGNORECASE)
            for size, unit in font_sizes:
                size_val = float(size)
                if unit == 'px' and size_val < 14:
                    small_fonts.append(f"{size}{unit}")
                elif unit in ['em', 'rem'] and size_val < 0.875:
                    small_fonts.append(f"{size}{unit}")
        
        font_analysis['small_text_count'] = len(small_fonts)
        font_analysis['small_fonts_found'] = small_fonts
        
        if len(small_fonts) > 5:
            font_analysis['accessibility_score'] = 'poor'
        elif len(small_fonts) > 2:
            font_analysis['accessibility_score'] = 'fair'
        
        return font_analysis
    
    def analyze_color_contrast(self) -> Dict:
        """Analyze color contrast for accessibility"""
        colors = self.audit_results.get('design_visual_identity', {}).get('color_palette', [])
        
        contrast_analysis = {
            'total_colors': len(colors),
            'good_contrast': len([c for c in colors if c.get('contrast_ratio') == 'Good']),
            'poor_contrast': len([c for c in colors if c.get('contrast_ratio') == 'Poor']),
            'overall_score': 'needs_improvement',
            'color_contrast_issues': len([c for c in colors if c.get('contrast_ratio') == 'Poor'])
        }
        
        if contrast_analysis['poor_contrast'] == 0:
            contrast_analysis['overall_score'] = 'excellent'
        elif contrast_analysis['poor_contrast'] < 3:
            contrast_analysis['overall_score'] = 'good'
        
        return contrast_analysis
    
    def analyze_aria_attributes(self) -> Dict:
        """Analyze ARIA attributes usage"""
        soup = self.scraped_data.get('soup')
        if not soup:
            return {'error': 'No HTML data available'}
        
        aria_elements = soup.find_all(attrs={'aria-label': True})
        aria_elements.extend(soup.find_all(attrs={'aria-describedby': True}))
        aria_elements.extend(soup.find_all(attrs={'role': True}))
        
        return {
            'aria_elements_count': len(aria_elements),
            'has_aria_labels': len(soup.find_all(attrs={'aria-label': True})) > 0,
            'has_roles': len(soup.find_all(attrs={'role': True})) > 0,
            'accessibility_score': 'good' if len(aria_elements) > 5 else 'needs_improvement'
        }
    
    def analyze_mobile_responsiveness(self) -> Dict:
        """Analyze mobile responsiveness indicators"""
        soup = self.scraped_data.get('soup')
        if not soup:
            return {'error': 'No HTML data available'}
        
        viewport_meta = soup.find('meta', attrs={'name': 'viewport'})
        responsive_indicators = {
            'has_viewport_meta': viewport_meta is not None,
            'viewport_content': viewport_meta.get('content', '') if viewport_meta else '',
            'has_media_queries': False,
            'responsive_score': 'unknown'
        }
        
        # Check for media queries in CSS
        for style_block in self.scraped_data.get('styles', {}).get('style_blocks', []):
            if '@media' in style_block:
                responsive_indicators['has_media_queries'] = True
                break
        
        # Calculate responsive score
        score = 0
        if responsive_indicators['has_viewport_meta']:
            score += 1
        if responsive_indicators['has_media_queries']:
            score += 1
        
        if score == 2:
            responsive_indicators['responsive_score'] = 'good'
        elif score == 1:
            responsive_indicators['responsive_score'] = 'fair'
        else:
            responsive_indicators['responsive_score'] = 'poor'
        
        return responsive_indicators
    
    async def analyze_user_experience(self, url: str) -> Dict:
        """3. User Experience (UX) Analysis"""
        logger.info("Analyzing User Experience")
        
        analysis = {
            'navigation_clarity': {},
            'button_analysis': {},
            'page_layout': {},
            'scroll_behavior': {},
            'navigation_analysis': {},
            'page_hierarchy': {},
            'enrichment_used': False
        }
        
        # Navigation clarity
        analysis['navigation_clarity'] = self.analyze_navigation_clarity()
        analysis['navigation_analysis'] = self.analyze_navigation_clarity()  # Duplicate for compatibility
        
        # Button analysis
        analysis['button_analysis'] = self.analyze_buttons()
        
        # Page layout hierarchy
        analysis['page_layout'] = self.analyze_page_layout()
        analysis['page_hierarchy'] = self.analyze_page_layout()  # Duplicate for compatibility
        
        # Scroll behavior
        analysis['scroll_behavior'] = self.analyze_scroll_behavior()
        
        return analysis
    
    def analyze_navigation_clarity(self) -> Dict:
        """Analyze navigation structure and clarity"""
        nav_data = self.scraped_data.get('navigation', {})
        
        main_nav = nav_data.get('main_nav', [])
        footer_nav = nav_data.get('footer_nav', [])
        
        nav_clarity = {
            'main_nav_items': len(main_nav),
            'footer_nav_items': len(footer_nav),
            'nav_text_clarity': self.evaluate_nav_text_clarity(main_nav),
            'navigation_depth': self.calculate_navigation_depth(main_nav),
            'clarity_score': 'good' if len(main_nav) <= 7 else 'too_many_items',
            'navigation_score': 'good' if len(main_nav) <= 7 else 'fair'  # For compatibility
        }
        
        return nav_clarity
    
    def evaluate_nav_text_clarity(self, nav_items: List[Dict]) -> Dict:
        """Evaluate clarity of navigation text"""
        unclear_items = []
        clear_items = []
        
        for item in nav_items:
            text = item.get('text', '').strip().lower()
            if len(text) < 3 or text in ['click here', 'more', 'other']:
                unclear_items.append(text)
            else:
                clear_items.append(text)
        
        return {
            'clear_items': len(clear_items),
            'unclear_items': len(unclear_items),
            'unclear_examples': unclear_items[:5],
            'clarity_percentage': (len(clear_items) / max(len(nav_items), 1)) * 100
        }
    
    def calculate_navigation_depth(self, nav_items: List[Dict]) -> int:
        """Calculate navigation depth (simplified)"""
        # This is a simplified calculation
        return min(len(nav_items), 3)  # Assume max 3 levels for now
    
    def analyze_buttons(self) -> Dict:
        """Analyze button spacing and structure"""
        cta_buttons = self.scraped_data.get('cta_buttons', [])
        
        return {
            'total_buttons': len(cta_buttons),
            'button_text_analysis': self.analyze_button_text(cta_buttons),
            'cta_distribution': self.analyze_cta_distribution(cta_buttons),
            'button_clarity_score': self.calculate_button_clarity_score(cta_buttons)
        }
    
    def analyze_button_text(self, buttons: List[Dict]) -> Dict:
        """Analyze button text quality"""
        weak_ctas = []
        strong_ctas = []
        
        weak_words = ['click here', 'submit', 'button', 'link', 'more']
        strong_words = ['get', 'start', 'discover', 'join', 'download', 'buy', 'shop']
        
        for button in buttons:
            text = button.get('text', '').lower().strip()
            if any(weak in text for weak in weak_words):
                weak_ctas.append(text)
            elif any(strong in text for strong in strong_words):
                strong_ctas.append(text)
        
        return {
            'weak_ctas': len(weak_ctas),
            'strong_ctas': len(strong_ctas),
            'weak_examples': weak_ctas[:3],
            'strong_examples': strong_ctas[:3]
        }
    
    def analyze_cta_distribution(self, buttons: List[Dict]) -> Dict:
        """Analyze CTA button distribution"""
        return {
            'total_ctas': len(buttons),
            'unique_cta_texts': len(set(btn.get('text', '') for btn in buttons)),
            'repetitive_ctas': len(buttons) - len(set(btn.get('text', '') for btn in buttons)),
            'distribution_score': 'good' if len(buttons) >= 3 else 'needs_more_ctas'
        }
    
    def calculate_button_clarity_score(self, buttons: List[Dict]) -> str:
        """Calculate overall button clarity score"""
        if not buttons:
            return 'no_buttons_found'
        
        total_score = 0
        for button in buttons:
            text = button.get('text', '').strip()
            if len(text) > 2 and text.lower() not in ['click here', 'submit', 'button']:
                total_score += 1
        
        clarity_percentage = (total_score / len(buttons)) * 100
        
        if clarity_percentage >= 80:
            return 'excellent'
        elif clarity_percentage >= 60:
            return 'good'
        elif clarity_percentage >= 40:
            return 'fair'
        else:
            return 'poor'
    
    def analyze_page_layout(self) -> Dict:
        """Analyze page flow and layout hierarchy"""
        soup = self.scraped_data.get('soup')
        if not soup:
            return {'error': 'No HTML data available'}
        
        headings = self.scraped_data.get('headings', {})
        
        layout_analysis = {
            'heading_structure': self.analyze_heading_structure(headings),
            'content_sections': len(soup.find_all(['section', 'article', 'div'])),
            'layout_score': self.calculate_layout_score(headings),
            'hierarchy_score': self.calculate_layout_score(headings)  # For compatibility
        }
        
        return layout_analysis
    
    def analyze_heading_structure(self, headings: Dict) -> Dict:
        """Analyze heading hierarchy"""
        structure_analysis = {
            'h1_count': len(headings.get('h1', [])),
            'h2_count': len(headings.get('h2', [])),
            'h3_count': len(headings.get('h3', [])),
            'hierarchy_issues': []
        }
        
        # Check for multiple H1s
        if structure_analysis['h1_count'] > 1:
            structure_analysis['hierarchy_issues'].append('Multiple H1 tags found')
        
        # Check for missing H1
        if structure_analysis['h1_count'] == 0:
            structure_analysis['hierarchy_issues'].append('No H1 tag found')
        
        return structure_analysis
    
    def calculate_layout_score(self, headings: Dict) -> str:
        """Calculate layout hierarchy score"""
        h1_count = len(headings.get('h1', []))
        h2_count = len(headings.get('h2', []))
        
        if h1_count == 1 and h2_count >= 2:
            return 'good'
        elif h1_count == 1:
            return 'fair'
        else:
            return 'needs_improvement'
    
    def analyze_scroll_behavior(self) -> Dict:
        """Analyze scroll behavior and content length"""
        text_content = self.scraped_data.get('text_content', '')
        word_count = len(text_content.split())
        
        return {
            'estimated_word_count': word_count,
            'estimated_read_time': f"{word_count // 200} minutes",
            'content_length_score': self.evaluate_content_length(word_count),
            'scroll_indicators': self.check_scroll_indicators()
        }
    
    def evaluate_content_length(self, word_count: int) -> str:
        """Evaluate if content length is appropriate"""
        if word_count < 100:
            return 'too_short'
        elif word_count < 500:
            return 'short'
        elif word_count < 2000:
            return 'good'
        elif word_count < 5000:
            return 'long'
        else:
            return 'very_long'
    
    def check_scroll_indicators(self) -> Dict:
        """Check for scroll-related indicators"""
        soup = self.scraped_data.get('soup')
        if not soup:
            return {'error': 'No HTML data available'}
        
        # Look for scroll-related elements
        scroll_elements = soup.find_all(attrs={'class': re.compile(r'scroll|sticky|fixed', re.I)})
        
        return {
            'sticky_elements': len(soup.find_all(attrs={'class': re.compile(r'sticky|fixed', re.I)})),
            'scroll_elements': len(scroll_elements),
            'has_back_to_top': bool(soup.find_all(text=re.compile(r'back to top|top', re.I))),
            'scroll_ux_score': 'good' if len(scroll_elements) > 0 else 'basic'
        }
    
    async def analyze_content_quality(self, url: str) -> Dict:
        """4. Content Quality & Clarity Analysis"""
        logger.info("Analyzing Content Quality & Clarity")
        
        analysis = {
            'readability_score': {},
            'voice_analysis': {},
            'content_issues': {},
            'sentence_analysis': {},
            'enrichment_used': False
        }
        
        text_content = self.scraped_data.get('text_content', '')
        
        # Readability analysis
        analysis['readability_score'] = self.analyze_readability(text_content)
        
        # Voice analysis
        analysis['voice_analysis'] = await self.analyze_voice_tone(text_content)
        
        # Content issues
        analysis['content_issues'] = self.detect_content_issues(text_content)
        
        # Sentence analysis
        analysis['sentence_analysis'] = self.analyze_sentences(text_content)
        
        return analysis
    
    def analyze_readability(self, text: str) -> Dict:
        """Analyze text readability"""
        if not text.strip():
            return {'error': 'No text content available'}
        
        try:
            fk_grade = flesch_kincaid_grade(text)
            fk_ease = flesch_reading_ease(text)
            
            return {
                'flesch_kincaid_grade': fk_grade,
                'flesch_reading_ease': fk_ease,
                'readability_level': self.interpret_readability_score(fk_ease),
                'grade_level': f"Grade {fk_grade:.1f}",
                'recommendation': self.get_readability_recommendation(fk_ease)
            }
        except Exception as e:
            logger.warning(f"Readability analysis error: {e}")
            return {'error': 'Could not calculate readability scores'}
    
    def interpret_readability_score(self, score: float) -> str:
        """Interpret Flesch Reading Ease score"""
        if score >= 90:
            return "Very Easy"
        elif score >= 80:
            return "Easy"
        elif score >= 70:
            return "Fairly Easy"
        elif score >= 60:
            return "Standard"
        elif score >= 50:
            return "Fairly Difficult"
        elif score >= 30:
            return "Difficult"
        else:
            return "Very Difficult"
    
    def get_readability_recommendation(self, score: float) -> str:
        """Get readability improvement recommendation"""
        if score < 60:
            return "Consider simplifying sentences and using more common words"
        elif score < 70:
            return "Good readability, minor improvements possible"
        else:
            return "Excellent readability for general audience"
    
    async def analyze_voice_tone(self, text: str) -> Dict:
        """Analyze voice and tone using AI"""
        if not text.strip():
            return {'error': 'No text content available'}
        
        try:
            # Use GPT-3.5 for voice analysis
            if self.openai_key:
                response = await self.get_openai_analysis(
                    f"Analyze the voice and tone of this website content. "
                    f"Identify if it's formal/informal, active/passive voice ratio, "
                    f"and overall brand personality. Content: {text[:2000]}..."
                )
                
                return {
                    'ai_analysis': response,
                    'voice_consistency': 'analyzed',
                    'tone_detected': self.extract_tone_from_analysis(response)
                }
            else:
                return self.basic_voice_analysis(text)
        except Exception as e:
            logger.warning(f"Voice analysis error: {e}")
            return self.basic_voice_analysis(text)
    
    async def get_openai_analysis(self, prompt: str) -> str:
        """Get analysis from OpenAI API"""
        try:
            response = await openai.ChatCompletion.acreate(
                model="gpt-3.5-turbo",
                messages=[
                    {"role": "system", "content": "You are a website content analyzer."},
                    {"role": "user", "content": prompt}
                ],
                max_tokens=500,
                temperature=0.3
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.error(f"OpenAI API error: {e}")
            return "Analysis unavailable due to API error."
    
    def basic_voice_analysis(self, text: str) -> Dict:
        """Basic voice analysis without AI"""
        sentences = text.split('.')
        
        # Count passive voice indicators
        passive_indicators = ['was', 'were', 'been', 'being', 'is', 'are', 'am']
        passive_count = sum(1 for sentence in sentences 
                          for indicator in passive_indicators 
                          if indicator in sentence.lower())
        
        # Count personal pronouns
        personal_pronouns = ['we', 'our', 'us', 'you', 'your', 'i', 'my']
        personal_count = sum(1 for sentence in sentences 
                           for pronoun in personal_pronouns 
                           if pronoun in sentence.lower().split())
        
        return {
            'passive_voice_ratio': f"{(passive_count / max(len(sentences), 1)) * 100:.1f}%",
            'personal_tone_ratio': f"{(personal_count / max(len(sentences), 1)) * 100:.1f}%",
            'estimated_tone': 'personal' if personal_count > passive_count else 'formal',
            'analysis_method': 'basic_heuristic',
            'tone_detected': 'personal' if personal_count > passive_count else 'formal'
        }
    
    def extract_tone_from_analysis(self, analysis: str) -> str:
        """Extract tone from AI analysis"""
        analysis_lower = analysis.lower()
        
        if 'formal' in analysis_lower:
            return 'formal'
        elif 'casual' in analysis_lower or 'informal' in analysis_lower:
            return 'casual'
        elif 'friendly' in analysis_lower:
            return 'friendly'
        elif 'professional' in analysis_lower:
            return 'professional'
        else:
            return 'neutral'
    
    def detect_content_issues(self, text: str) -> Dict:
        """Detect common content issues"""
        issues = {
            'typos': [],
            'cliches': [],
            'jargon': [],
            'repetitive_words': {},
            'issue_count': 0
        }
        
        # Common clichés
        cliches = ['cutting edge', 'state of the art', 'best in class', 'world class', 
                  'revolutionary', 'game changer', 'paradigm shift', 'synergy']
        
        # Common jargon
        jargon_words = ['leverage', 'utilize', 'facilitate', 'optimize', 'streamline',
                       'scalable', 'robust', 'enterprise-grade', 'turnkey']
        
        text_lower = text.lower()
        
        # Detect clichés
        for cliche in cliches:
            if cliche in text_lower:
                issues['cliches'].append(cliche)
        
        # Detect jargon
        for jargon in jargon_words:
            if jargon in text_lower:
                issues['jargon'].append(jargon)
        
        # Find repetitive words
        words = text_lower.split()
        word_count = {}
        for word in words:
            if len(word) > 4:  # Only count longer words
                word_count[word] = word_count.get(word, 0) + 1
        
        # Find words used more than 5 times
        issues['repetitive_words'] = {word: count for word, count in word_count.items() 
                                    if count > 5}
        
        issues['issue_count'] = len(issues['cliches']) + len(issues['jargon']) + len(issues['repetitive_words'])
        
        return issues
    
    def analyze_sentences(self, text: str) -> Dict:
        """Analyze sentence structure"""
        sentences = [s.strip() for s in text.split('.') if s.strip()]
        
        if not sentences:
            return {'error': 'No sentences found'}
        
        sentence_lengths = [len(s.split()) for s in sentences]
        
        return {
            'total_sentences': len(sentences),
            'average_sentence_length': sum(sentence_lengths) / len(sentence_lengths),
            'long_sentences': len([s for s in sentence_lengths if s > 25]),
            'short_sentences': len([s for s in sentence_lengths if s < 10]),
            'sentence_variety_score': self.calculate_sentence_variety(sentence_lengths)
        }
    
    def calculate_sentence_variety(self, lengths: List[int]) -> str:
        """Calculate sentence variety score"""
        if not lengths:
            return 'unknown'
        
        # Calculate standard deviation
        avg = sum(lengths) / len(lengths)
        variance = sum((x - avg) ** 2 for x in lengths) / len(lengths)
        std_dev = variance ** 0.5
        
        if std_dev > 8:
            return 'excellent'
        elif std_dev > 5:
            return 'good'
        elif std_dev > 3:
            return 'fair'
        else:
            return 'poor'
    
    async def analyze_brand_consistency(self, url: str) -> Dict:
        """5. Brand Consistency Analysis"""
        logger.info("Analyzing Brand Consistency")
        
        analysis = {
            'voice_tone_alignment': {},
            'imagery_consistency': {},
            'mission_clarity': {},
            'target_audience_match': {},
            'enrichment_used': False
        }
        
        # Check enrichment data
        if 'brand_analysis' in self.enrichment_data:
            analysis.update(self.enrichment_data['brand_analysis'])
            analysis['enrichment_used'] = True
        
        # Voice/tone alignment
        analysis['voice_tone_alignment'] = await self.analyze_brand_voice()
        
        # Imagery consistency
        analysis['imagery_consistency'] = self.analyze_imagery_tone()
        
        # Mission clarity
        analysis['mission_clarity'] = self.analyze_mission_clarity()
        
        # Target audience match
        analysis['target_audience_match'] = await self.analyze_audience_match()
        
        return analysis
    
    async def analyze_brand_voice(self) -> Dict:
        """Analyze brand voice consistency"""
        content_analysis = self.audit_results.get('content_quality', {}).get('voice_analysis', {})
        
        return {
            'consistency_score': 'good',  # Simplified
            'detected_personality': content_analysis.get('tone_detected', 'unknown'),
            'voice_strength': 'moderate',
            'recommendations': ['Maintain consistent tone across all pages', 
                             'Consider developing a brand voice guide']
        }
    
    def analyze_imagery_tone(self) -> Dict:
        """Analyze imagery tone consistency"""
        images = self.scraped_data.get('images', [])
        
        return {
            'total_images': len(images),
            'images_with_alt': len([img for img in images if img.get('alt')]),
            'consistency_indicators': {
                'professional_images': 0,  # Would need image analysis
                'casual_images': 0,
                'mixed_style': True
            },
            'recommendation': 'Ensure all images align with brand personality'
        }
    
    def analyze_mission_clarity(self) -> Dict:
        """Analyze mission and value clarity"""
        text_content = self.scraped_data.get('text_content', '').lower()
        
        # Look for mission-related keywords
        mission_keywords = ['mission', 'vision', 'values', 'purpose', 'why we', 'believe']
        value_keywords = ['quality', 'service', 'customer', 'excellence', 'commitment']
        
        mission_mentions = sum(1 for keyword in mission_keywords if keyword in text_content)
        value_mentions = sum(1 for keyword in value_keywords if keyword in text_content)
        
        return {
            'mission_keyword_count': mission_mentions,
            'value_keyword_count': value_mentions,
            'clarity_score': 'good' if mission_mentions > 0 and value_mentions > 2 else 'needs_improvement',
            'has_about_section': 'about' in text_content,
            'recommendation': 'Add clear mission statement' if mission_mentions == 0 else 'Mission clarity is adequate'
        }
    
    async def analyze_audience_match(self) -> Dict:
        """Analyze target audience alignment"""
        try:
            if self.openai_key:
                content_sample = self.scraped_data.get('text_content', '')[:1500]
                response = await self.get_openai_analysis(
                    f"Based on this website content, identify the target audience "
                    f"and assess if the messaging matches that audience. "
                    f"Content: {content_sample}"
                )
                
                return {
                    'ai_analysis': response,
                    'audience_clarity': 'analyzed',
                    'match_score': 'good'  # Simplified
                }
            else:
                return self.basic_audience_analysis()
        except Exception as e:
            logger.warning(f"Audience analysis error: {e}")
            return self.basic_audience_analysis()
    
    def basic_audience_analysis(self) -> Dict:
        """Basic audience analysis without AI"""
        text_content = self.scraped_data.get('text_content', '').lower()
        
        # Look for audience indicators
        b2b_indicators = ['business', 'enterprise', 'company', 'organization', 'professional']
        b2c_indicators = ['you', 'your', 'personal', 'family', 'home', 'lifestyle']
        
        b2b_count = sum(1 for indicator in b2b_indicators if indicator in text_content)
        b2c_count = sum(1 for indicator in b2c_indicators if indicator in text_content)
        
        return {
            'likely_audience': 'B2B' if b2b_count > b2c_count else 'B2C',
            'b2b_indicators': b2b_count,
            'b2c_indicators': b2c_count,
            'analysis_method': 'keyword_heuristic'
        }
    async def analyze_messaging_clarity(self, url: str) -> Dict:
        """6. Messaging Clarity Analysis"""
        logger.info("Analyzing Messaging Clarity")
        
        analysis = {
            'weak_copy_detection': {},
            'cta_analysis': {},
            'buzzword_analysis': {},
            'value_prop_match': {},
            'enrichment_used': False
        }
        
        # Weak copy detection
        analysis['weak_copy_detection'] = self.detect_weak_copy()
        
        # CTA analysis
        analysis['cta_analysis'] = self.analyze_cta_clarity()
        
        # Buzzword analysis
        analysis['buzzword_analysis'] = self.analyze_buzzwords()
        
        # Value proposition match
        analysis['value_prop_match'] = await self.analyze_value_proposition()
        
        return analysis
    
    def detect_weak_copy(self) -> Dict:
        """Detect weak or vague copy"""
        text_content = self.scraped_data.get('text_content', '').lower()
        
        weak_phrases = [
            'we are the best', 'industry leading', 'trusted by many',
            'high quality', 'great service', 'competitive prices',
            'years of experience', 'professional team'
        ]
        
        vague_words = ['amazing', 'awesome', 'incredible', 'fantastic', 'perfect']
        
        weak_copy_found = []
        vague_words_found = []
        
        for phrase in weak_phrases:
            if phrase in text_content:
                weak_copy_found.append(phrase)
        
        for word in vague_words:
            if word in text_content:
                vague_words_found.append(word)
        
        return {
            'weak_phrases_count': len(weak_copy_found),
            'weak_phrases_found': weak_copy_found,
            'vague_words_count': len(vague_words_found),
            'vague_words_found': vague_words_found,
            'copy_strength_score': self.calculate_copy_strength(len(weak_copy_found), len(vague_words_found))
        }
    
    def calculate_copy_strength(self, weak_count: int, vague_count: int) -> str:
        """Calculate overall copy strength score"""
        total_issues = weak_count + vague_count
        
        if total_issues == 0:
            return 'excellent'
        elif total_issues <= 2:
            return 'good'
        elif total_issues <= 5:
            return 'fair'
        else:
            return 'poor'
    
    def analyze_cta_clarity(self) -> Dict:
        """Analyze CTA clarity and effectiveness"""
        cta_buttons = self.scraped_data.get('cta_buttons', [])
        
        confusing_ctas = []
        clear_ctas = []
        
        confusing_words = ['click here', 'learn more', 'read more', 'submit', 'go']
        action_words = ['get', 'start', 'join', 'buy', 'download', 'subscribe', 'contact']
        
        for cta in cta_buttons:
            text = cta.get('text', '').lower().strip()
            if any(confusing in text for confusing in confusing_words):
                confusing_ctas.append(text)
            elif any(action in text for action in action_words):
                clear_ctas.append(text)
        
        return {
            'total_ctas': len(cta_buttons),
            'confusing_ctas': len(confusing_ctas),
            'clear_ctas': len(clear_ctas),
            'confusing_examples': confusing_ctas[:3],
            'clear_examples': clear_ctas[:3],
            'cta_clarity_score': self.calculate_cta_clarity_score(len(clear_ctas), len(confusing_ctas))
        }
    
    def calculate_cta_clarity_score(self, clear_count: int, confusing_count: int) -> str:
        """Calculate CTA clarity score"""
        total = clear_count + confusing_count
        if total == 0:
            return 'no_ctas_found'
        
        clarity_ratio = clear_count / total
        
        if clarity_ratio >= 0.8:
            return 'excellent'
        elif clarity_ratio >= 0.6:
            return 'good'
        elif clarity_ratio >= 0.4:
            return 'fair'
        else:
            return 'poor'
    
    def analyze_buzzwords(self) -> Dict:
        """Analyze repetitive buzzwords"""
        text_content = self.scraped_data.get('text_content', '').lower()
        
        common_buzzwords = [
            'innovative', 'cutting-edge', 'revolutionary', 'game-changing',
            'world-class', 'industry-leading', 'state-of-the-art', 'next-generation',
            'seamless', 'robust', 'scalable', 'synergy', 'leverage', 'optimize'
        ]
        
        buzzwords_found = {}
        for buzzword in common_buzzwords:
            count = text_content.count(buzzword)
            if count > 0:
                buzzwords_found[buzzword] = count
        
        return {
            'total_buzzwords': len(buzzwords_found),
            'buzzword_instances': sum(buzzwords_found.values()),
            'most_used_buzzwords': dict(sorted(buzzwords_found.items(), key=lambda x: x[1], reverse=True)[:5]),
            'buzzword_density': self.calculate_buzzword_density(buzzwords_found, text_content),
            'recommendation': 'Replace buzzwords with specific benefits' if len(buzzwords_found) > 3 else 'Buzzword usage is acceptable'
        }
    
    def calculate_buzzword_density(self, buzzwords: Dict, text: str) -> str:
        """Calculate buzzword density"""
        total_words = len(text.split())
        buzzword_count = sum(buzzwords.values())
        
        if total_words == 0:
            return '0%'
        
        density = (buzzword_count / total_words) * 100
        
        if density > 2:
            return f'{density:.1f}% (high)'
        elif density > 1:
            return f'{density:.1f}% (moderate)'
        else:
            return f'{density:.1f}% (low)'
    
    async def analyze_value_proposition(self) -> Dict:
        """Analyze value proposition clarity"""
        try:
            if self.openai_key:
                content_sample = self.scraped_data.get('text_content', '')[:2000]
                response = await self.get_openai_analysis(
                    f"Identify the main value proposition from this website content. "
                    f"Is it clear what unique value they offer? "
                    f"Content: {content_sample}"
                )
                
                return {
                    'ai_analysis': response,
                    'value_prop_clarity': 'analyzed',
                    'has_clear_value_prop': 'yes' if 'clear' in response.lower() else 'unclear'
                }
            else:
                return self.basic_value_prop_analysis()
        except Exception as e:
            logger.warning(f"Value proposition analysis error: {e}")
            return self.basic_value_prop_analysis()
    
    def basic_value_prop_analysis(self) -> Dict:
        """Basic value proposition analysis"""
        text_content = self.scraped_data.get('text_content', '').lower()
        
        value_indicators = ['save', 'faster', 'easier', 'better', 'improve', 'increase', 'reduce']
        benefit_words = ['benefit', 'advantage', 'solution', 'result', 'outcome']
        
        value_count = sum(1 for indicator in value_indicators if indicator in text_content)
        benefit_count = sum(1 for word in benefit_words if word in text_content)
        
        return {
            'value_indicators': value_count,
            'benefit_mentions': benefit_count,
            'clarity_score': 'good' if value_count > 3 and benefit_count > 1 else 'needs_improvement',
            'analysis_method': 'keyword_analysis'
        }
    
    async def analyze_conversion_optimization(self, url: str) -> Dict:
        """7. Conversion Optimization (CRO) Analysis"""
        logger.info("Analyzing Conversion Optimization")
        
        analysis = {
            'cta_placement': {},
            'lead_magnet_analysis': {},
            'urgency_analysis': {},
            'trend_cta_rewrites': {},
            'enrichment_used': False
        }
        
        # Check enrichment data
        if 'cta_examples' in self.enrichment_data:
            analysis['trend_cta_rewrites'] = self.enrichment_data['cta_examples']
            analysis['enrichment_used'] = True
        
        # CTA placement analysis
        analysis['cta_placement'] = self.analyze_cta_placement()
        
        # Lead magnet analysis
        analysis['lead_magnet_analysis'] = self.analyze_lead_magnets()
        
        # Urgency analysis
        analysis['urgency_analysis'] = self.analyze_urgency_elements()
        
        # Generate CTA rewrites if no enrichment data
        if not analysis['enrichment_used']:
            analysis['trend_cta_rewrites'] = await self.generate_cta_rewrites()
        
        return analysis
    
    def analyze_cta_placement(self) -> Dict:
        """Analyze CTA button placement and effectiveness"""
        cta_buttons = self.scraped_data.get('cta_buttons', [])
        
        # Analyze CTA distribution
        cta_positions = {
            'above_fold': 0,  # Simplified - would need viewport analysis
            'middle_content': 0,
            'bottom_page': 0
        }
        
        # For now, assume even distribution
        total_ctas = len(cta_buttons)
        if total_ctas > 0:
            cta_positions['above_fold'] = min(2, total_ctas)
            cta_positions['middle_content'] = max(0, total_ctas - 2)
        
        return {
            'total_ctas': total_ctas,
            'cta_distribution': cta_positions,
            'placement_score': self.calculate_placement_score(cta_positions),
            'recommendations': self.get_cta_placement_recommendations(cta_positions)
        }
    
    def calculate_placement_score(self, positions: Dict) -> str:
        """Calculate CTA placement effectiveness score"""
        above_fold = positions.get('above_fold', 0)
        total = sum(positions.values())
        
        if total == 0:
            return 'no_ctas'
        elif above_fold >= 1 and total >= 3:
            return 'excellent'
        elif above_fold >= 1:
            return 'good'
        elif total >= 2:
            return 'fair'
        else:
            return 'poor'
    
    def get_cta_placement_recommendations(self, positions: Dict) -> List[str]:
        """Get CTA placement recommendations"""
        recommendations = []
        
        if positions.get('above_fold', 0) == 0:
            recommendations.append('Add at least one CTA above the fold')
        
        if sum(positions.values()) < 3:
            recommendations.append('Consider adding more CTAs throughout the page')
        
        if not recommendations:
            recommendations.append('CTA placement looks good')
        
        return recommendations
    
    def analyze_lead_magnets(self) -> Dict:
        """Analyze lead generation elements"""
        forms = self.scraped_data.get('forms', [])
        text_content = self.scraped_data.get('text_content', '').lower()
        
        # Look for lead magnet keywords
        lead_magnet_keywords = [
            'free', 'download', 'ebook', 'guide', 'checklist', 'template',
            'newsletter', 'subscribe', 'signup', 'trial', 'demo'
        ]
        
        lead_magnet_mentions = sum(1 for keyword in lead_magnet_keywords 
                                 if keyword in text_content)
        
        return {
            'total_forms': len(forms),
            'lead_magnet_mentions': lead_magnet_mentions,
            'has_newsletter_signup': 'newsletter' in text_content or 'subscribe' in text_content,
            'has_free_offers': 'free' in text_content,
            'lead_gen_score': self.calculate_lead_gen_score(len(forms), lead_magnet_mentions)
        }
    
    def calculate_lead_gen_score(self, form_count: int, magnet_mentions: int) -> str:
        """Calculate lead generation effectiveness score"""
        score = form_count + (magnet_mentions * 0.5)
        
        if score >= 3:
            return 'excellent'
        elif score >= 2:
            return 'good'
        elif score >= 1:
            return 'fair'
        else:
            return 'poor'
    
    def analyze_urgency_elements(self) -> Dict:
        """Analyze urgency, FOMO, and incentive usage"""
        text_content = self.scraped_data.get('text_content', '').lower()
        
        urgency_words = ['limited', 'hurry', 'now', 'today', 'urgent', 'deadline', 'expires']
        fomo_words = ['exclusive', 'limited', 'only', 'last chance', 'don\'t miss']
        incentive_words = ['discount', 'sale', 'offer', 'bonus', 'free', 'save']
        
        urgency_count = sum(1 for word in urgency_words if word in text_content)
        fomo_count = sum(1 for word in fomo_words if word in text_content)
        incentive_count = sum(1 for word in incentive_words if word in text_content)
        
        return {
            'urgency_elements': urgency_count,
            'fomo_elements': fomo_count,
            'incentive_elements': incentive_count,
            'total_persuasion_elements': urgency_count + fomo_count + incentive_count,
            'persuasion_score': self.calculate_persuasion_score(urgency_count, fomo_count, incentive_count),
            'recommendations': self.get_persuasion_recommendations(urgency_count, fomo_count, incentive_count)
        }
    
    def calculate_persuasion_score(self, urgency: int, fomo: int, incentive: int) -> str:
        """Calculate persuasion elements score"""
        total = urgency + fomo + incentive
        
        if total >= 5:
            return 'high'
        elif total >= 3:
            return 'moderate'
        elif total >= 1:
            return 'low'
        else:
            return 'none'
    
    def get_persuasion_recommendations(self, urgency: int, fomo: int, incentive: int) -> List[str]:
        """Get persuasion improvement recommendations"""
        recommendations = []
        
        if urgency == 0:
            recommendations.append('Consider adding urgency elements like "limited time"')
        
        if fomo == 0:
            recommendations.append('Add FOMO elements like "exclusive offer"')
        
        if incentive == 0:
            recommendations.append('Include incentives like discounts or bonuses')
        
        if not recommendations:
            recommendations.append('Good use of persuasion elements')
        
        return recommendations
    async def generate_cta_rewrites(self) -> Dict:
        """Generate improved CTA suggestions using AI"""
        try:
            if self.openai_key:
                current_ctas = [btn.get('text', '') for btn in self.scraped_data.get('cta_buttons', [])]
                
                response = await self.get_openai_analysis(
                    f"Rewrite these CTAs to be more compelling and conversion-focused. "
                    f"Current CTAs: {', '.join(current_ctas[:5])}"
                )
                
                return {
                    'ai_generated_rewrites': response,
                    'original_ctas': current_ctas[:5],
                    'generation_method': 'openai'
                }
            else:
                return self.basic_cta_rewrites()
        except Exception as e:
            logger.warning(f"CTA rewrite generation error: {e}")
            return self.basic_cta_rewrites()
    
    def basic_cta_rewrites(self) -> Dict:
        """Basic CTA improvement suggestions"""
        current_ctas = [btn.get('text', '') for btn in self.scraped_data.get('cta_buttons', [])]
        
        improved_ctas = []
        for cta in current_ctas[:5]:
            if 'learn more' in cta.lower():
                improved_ctas.append('Discover How It Works')
            elif 'click here' in cta.lower():
                improved_ctas.append('Get Started Now')
            elif 'submit' in cta.lower():
                improved_ctas.append('Send My Request')
            elif 'contact' in cta.lower():
                improved_ctas.append('Get Your Free Quote')
            else:
                improved_ctas.append(f"Get {cta}")
        
        return {
            'basic_rewrites': improved_ctas,
            'original_ctas': current_ctas[:5],
            'generation_method': 'heuristic'
        }
    
    async def analyze_seo_elements(self, url: str) -> Dict:
        """8. SEO Elements (Lite) Analysis"""
        logger.info("Analyzing SEO Elements")
        
        analysis = {
            'meta_tags': {},
            'heading_structure': {},
            'schema_analysis': {},
            'keyword_density': {},
            'enrichment_used': False
        }
        
        # Meta tags analysis
        analysis['meta_tags'] = self.analyze_meta_tags()
        
        # Heading structure
        analysis['heading_structure'] = self.analyze_seo_headings()
        
        # Schema.org analysis
        analysis['schema_analysis'] = self.analyze_schema()
        
        # Keyword density
        analysis['keyword_density'] = self.analyze_keyword_density()
        
        return analysis
    
    def analyze_meta_tags(self) -> Dict:
        """Analyze meta tags for SEO"""
        soup = self.scraped_data.get('soup')
        if not soup:
            return {'error': 'No HTML data available'}
        
        title_tag = soup.find('title')
        meta_desc = soup.find('meta', attrs={'name': 'description'})
        meta_keywords = soup.find('meta', attrs={'name': 'keywords'})
        
        analysis = {
            'title_tag': {
                'present': title_tag is not None,
                'content': title_tag.get_text() if title_tag else '',
                'length': len(title_tag.get_text()) if title_tag else 0,
                'seo_score': self.evaluate_title_seo(title_tag.get_text() if title_tag else '')
            },
            'meta_description': {
                'present': meta_desc is not None,
                'content': meta_desc.get('content', '') if meta_desc else '',
                'length': len(meta_desc.get('content', '')) if meta_desc else 0,
                'seo_score': self.evaluate_meta_desc_seo(meta_desc.get('content', '') if meta_desc else '')
            },
            'meta_keywords': {
                'present': meta_keywords is not None,
                'content': meta_keywords.get('content', '') if meta_keywords else ''
            }
        }
        
        return analysis
    
    def evaluate_title_seo(self, title: str) -> str:
        """Evaluate title tag for SEO"""
        if not title:
            return 'missing'
        
        length = len(title)
        if 30 <= length <= 60:
            return 'excellent'
        elif 20 <= length <= 70:
            return 'good'
        elif length < 20:
            return 'too_short'
        else:
            return 'too_long'
    
    def evaluate_meta_desc_seo(self, description: str) -> str:
        """Evaluate meta description for SEO"""
        if not description:
            return 'missing'
        
        length = len(description)
        if 120 <= length <= 160:
            return 'excellent'
        elif 100 <= length <= 180:
            return 'good'
        elif length < 100:
            return 'too_short'
        else:
            return 'too_long'
    
    def analyze_seo_headings(self) -> Dict:
        """Analyze heading structure for SEO"""
        headings = self.scraped_data.get('headings', {})
        
        return {
            'h1_count': len(headings.get('h1', [])),
            'h2_count': len(headings.get('h2', [])),
            'h3_count': len(headings.get('h3', [])),
            'h1_content': headings.get('h1', []),
            'hierarchy_score': self.evaluate_heading_hierarchy(headings),
            'seo_recommendations': self.get_heading_seo_recommendations(headings)
        }
    
    def evaluate_heading_hierarchy(self, headings: Dict) -> str:
        """Evaluate heading hierarchy for SEO"""
        h1_count = len(headings.get('h1', []))
        h2_count = len(headings.get('h2', []))
        
        if h1_count == 1 and h2_count >= 2:
            return 'excellent'
        elif h1_count == 1 and h2_count >= 1:
            return 'good'
        elif h1_count == 1:
            return 'fair'
        elif h1_count == 0:
            return 'missing_h1'
        else:
            return 'multiple_h1'
    
    def get_heading_seo_recommendations(self, headings: Dict) -> List[str]:
        """Get heading SEO recommendations"""
        recommendations = []
        
        h1_count = len(headings.get('h1', []))
        h2_count = len(headings.get('h2', []))
        
        if h1_count == 0:
            recommendations.append('Add exactly one H1 tag per page')
        elif h1_count > 1:
            recommendations.append('Use only one H1 tag per page')
        
        if h2_count == 0:
            recommendations.append('Add H2 tags to structure your content')
        
        if not recommendations:
            recommendations.append('Heading structure looks good for SEO')
        
        return recommendations
    
    def analyze_schema(self) -> Dict:
        """Analyze Schema.org structured data"""
        soup = self.scraped_data.get('soup')
        if not soup:
            return {'error': 'No HTML data available'}
        
        # Look for JSON-LD schema
        json_ld_scripts = soup.find_all('script', type='application/ld+json')
        
        # Look for microdata
        microdata_elements = soup.find_all(attrs={'itemscope': True})
        
        # Look for RDFa
        rdfa_elements = soup.find_all(attrs={'typeof': True})
        
        return {
            'json_ld_count': len(json_ld_scripts),
            'microdata_count': len(microdata_elements),
            'rdfa_count': len(rdfa_elements),
            'has_structured_data': len(json_ld_scripts) > 0 or len(microdata_elements) > 0 or len(rdfa_elements) > 0,
            'schema_score': self.calculate_schema_score(len(json_ld_scripts), len(microdata_elements), len(rdfa_elements))
        }
    
    def calculate_schema_score(self, json_ld: int, microdata: int, rdfa: int) -> str:
        """Calculate schema markup score"""
        total = json_ld + microdata + rdfa
        
        if total >= 3:
            return 'excellent'
        elif total >= 1:
            return 'good'
        else:
            return 'none'
    
    def analyze_keyword_density(self) -> Dict:
        """Analyze keyword density issues"""
        text_content = self.scraped_data.get('text_content', '').lower()
        words = text_content.split()
        
        if not words:
            return {'error': 'No text content available'}
        
        # Count word frequency
        word_count = {}
        for word in words:
            if len(word) > 3:  # Only count words longer than 3 characters
                word_count[word] = word_count.get(word, 0) + 1
        
        # Find most frequent words
        sorted_words = sorted(word_count.items(), key=lambda x: x[1], reverse=True)
        
        # Calculate density for top words
        total_words = len(words)
        keyword_analysis = []
        
        for word, count in sorted_words[:10]:
            density = (count / total_words) * 100
            keyword_analysis.append({
                'word': word,
                'count': count,
                'density': f'{density:.1f}%',
                'density_score': self.evaluate_keyword_density(density)
            })
        
        return {
            'total_words': total_words,
            'unique_words': len(word_count),
            'top_keywords': keyword_analysis,
            'keyword_stuffing_risk': any(item['density_score'] == 'too_high' for item in keyword_analysis)
        }
    
    def evaluate_keyword_density(self, density: float) -> str:
        """Evaluate keyword density"""
        if density > 5:
            return 'too_high'
        elif density > 3:
            return 'high'
        elif density > 1:
            return 'good'
        else:
            return 'low'
    
    async def analyze_link_analysis(self, url: str) -> Dict:
        """9. Link Analysis"""
        logger.info("Analyzing Links")
        
        analysis = {
            'link_distribution': {},
            'broken_links': {},
            'internal_linking': {},
            'enrichment_used': False
        }
        
        links = self.scraped_data.get('links', {})
        
        # Link distribution
        analysis['link_distribution'] = self.analyze_link_distribution(links)
        
        # Broken link detection
        analysis['broken_links'] = await self.check_broken_links(links)
        
        # Internal linking opportunities
        analysis['internal_linking'] = self.analyze_internal_linking(links)
        
        return analysis
    
    def analyze_link_distribution(self, links: Dict) -> Dict:
        """Analyze internal vs external link distribution"""
        internal_links = links.get('internal', [])
        external_links = links.get('external', [])
        
        return {
            'total_links': len(internal_links) + len(external_links),
            'internal_count': len(internal_links),
            'external_count': len(external_links),
            'internal_percentage': (len(internal_links) / max(len(internal_links) + len(external_links), 1)) * 100,
            'link_balance_score': self.evaluate_link_balance(len(internal_links), len(external_links))
        }
    
    def evaluate_link_balance(self, internal: int, external: int) -> str:
        """Evaluate link balance"""
        total = internal + external
        if total == 0:
            return 'no_links'
        
        internal_ratio = internal / total
        
        if 0.6 <= internal_ratio <= 0.8:
            return 'excellent'
        elif 0.4 <= internal_ratio <= 0.9:
            return 'good'
        else:
            return 'unbalanced'
    
    async def check_broken_links(self, links: Dict) -> Dict:
        """Check for broken links"""
        all_links = links.get('internal', []) + links.get('external', [])
        broken_links = []
        working_links = []
        
        # Sample only first 10 links to avoid too many requests
        sample_links = all_links[:10]
        
        for link_data in sample_links:
            url = link_data.get('url', '')
            if url and url.startswith('http'):
                try:
                    async with aiohttp.ClientSession() as session:
                        async with session.head(url, timeout=10) as response:
                            if response.status >= 400:
                                broken_links.append({
                                    'url': url,
                                    'status': response.status,
                                    'text': link_data.get('text', '')
                                })
                            else:
                                working_links.append(url)
                except Exception as e:
                    broken_links.append({
                        'url': url,
                        'error': str(e),
                        'text': link_data.get('text', '')
                    })
        
        return {
            'checked_links': len(sample_links),
            'broken_count': len(broken_links),
            'working_count': len(working_links),
            'broken_links': broken_links,
            'link_health_score': self.calculate_link_health_score(len(working_links), len(broken_links))
        }
    
    def calculate_link_health_score(self, working: int, broken: int) -> str:
        """Calculate link health score"""
        total = working + broken
        if total == 0:
            return 'no_links_checked'
        
        working_ratio = working / total
        
        if working_ratio == 1.0:
            return 'excellent'
        elif working_ratio >= 0.9:
            return 'good'
        elif working_ratio >= 0.8:
            return 'fair'
        else:
            return 'poor'
    def analyze_internal_linking(self, links: Dict) -> Dict:
        """Analyze internal linking opportunities"""
        internal_links = links.get('internal', [])
        
        # Analyze link anchor text
        anchor_texts = [link.get('text', '').strip() for link in internal_links if link.get('text', '').strip()]
        
        # Find generic anchor texts
        generic_anchors = ['click here', 'read more', 'learn more', 'here', 'more']
        generic_count = sum(1 for anchor in anchor_texts if anchor.lower() in generic_anchors)
        
        return {
            'total_internal_links': len(internal_links),
            'unique_anchor_texts': len(set(anchor_texts)),
            'generic_anchors': generic_count,
            'descriptive_anchors': len(anchor_texts) - generic_count,
            'anchor_quality_score': self.calculate_anchor_quality_score(len(anchor_texts), generic_count),
            'linking_opportunities': self.identify_linking_opportunities()
        }
    
    def calculate_anchor_quality_score(self, total: int, generic: int) -> str:
        """Calculate anchor text quality score"""
        if total == 0:
            return 'no_anchors'
        
        descriptive_ratio = (total - generic) / total
        
        if descriptive_ratio >= 0.9:
            return 'excellent'
        elif descriptive_ratio >= 0.7:
            return 'good'
        elif descriptive_ratio >= 0.5:
            return 'fair'
        else:
            return 'poor'
    
    def identify_linking_opportunities(self) -> List[str]:
        """Identify internal linking opportunities"""
        opportunities = []
        
        text_content = self.scraped_data.get('text_content', '').lower()
        
        # Look for common page types that should be linked
        if 'about' in text_content and 'contact' in text_content:
            opportunities.append('Link about page to contact page')
        
        if 'service' in text_content or 'product' in text_content:
            opportunities.append('Add links to specific service/product pages')
        
        if 'blog' in text_content or 'article' in text_content:
            opportunities.append('Link to related blog posts')
        
        if not opportunities:
            opportunities.append('Consider adding contextual internal links')
        
        return opportunities
    
    async def analyze_customer_journey(self, url: str) -> Dict:
        """10. Customer Journey Review"""
        logger.info("Analyzing Customer Journey")
        
        analysis = {
            'journey_flow': {},
            'entry_exit_points': {},
            'friction_points': {},
            'mobile_desktop_comparison': {},
            'enrichment_used': False
        }
        
        # Journey flow analysis
        analysis['journey_flow'] = self.analyze_journey_flow()
        
        # Entry/exit points
        analysis['entry_exit_points'] = self.analyze_entry_exit_points()
        
        # Friction points
        analysis['friction_points'] = self.identify_friction_points()
        
        # Mobile vs desktop flow
        analysis['mobile_desktop_comparison'] = self.compare_mobile_desktop_flow()
        
        return analysis
    
    def analyze_journey_flow(self) -> Dict:
        """Analyze customer journey flow"""
        nav_data = self.scraped_data.get('navigation', {})
        forms = self.scraped_data.get('forms', [])
        cta_buttons = self.scraped_data.get('cta_buttons', [])
        
        # Identify key journey stages
        journey_stages = {
            'awareness': self.check_awareness_elements(),
            'consideration': self.check_consideration_elements(),
            'decision': self.check_decision_elements(),
            'action': len(forms) + len(cta_buttons)
        }
        
        return {
            'journey_stages': journey_stages,
            'flow_completeness': self.calculate_flow_completeness(journey_stages),
            'navigation_support': len(nav_data.get('main_nav', [])),
            'conversion_paths': len(cta_buttons)
        }
    
    def check_awareness_elements(self) -> int:
        """Check for awareness stage elements"""
        text_content = self.scraped_data.get('text_content', '').lower()
        awareness_keywords = ['learn', 'discover', 'understand', 'guide', 'tips', 'how to']
        
        return sum(1 for keyword in awareness_keywords if keyword in text_content)
    
    def check_consideration_elements(self) -> int:
        """Check for consideration stage elements"""
        text_content = self.scraped_data.get('text_content', '').lower()
        consideration_keywords = ['compare', 'features', 'benefits', 'why choose', 'testimonial', 'review']
        
        return sum(1 for keyword in consideration_keywords if keyword in text_content)
    
    def check_decision_elements(self) -> int:
        """Check for decision stage elements"""
        text_content = self.scraped_data.get('text_content', '').lower()
        decision_keywords = ['price', 'cost', 'buy', 'purchase', 'order', 'guarantee', 'trial']
        
        return sum(1 for keyword in decision_keywords if keyword in text_content)
    
    def calculate_flow_completeness(self, stages: Dict) -> str:
        """Calculate journey flow completeness"""
        stage_scores = [1 if stages[stage] > 0 else 0 for stage in ['awareness', 'consideration', 'decision', 'action']]
        completeness = sum(stage_scores) / len(stage_scores)
        
        if completeness == 1.0:
            return 'complete'
        elif completeness >= 0.75:
            return 'mostly_complete'
        elif completeness >= 0.5:
            return 'partial'
        else:
            return 'incomplete'
    
    def analyze_entry_exit_points(self) -> Dict:
        """Analyze entry and exit points"""
        links = self.scraped_data.get('links', {})
        nav_data = self.scraped_data.get('navigation', {})
        
        # Count potential entry points
        entry_points = len(nav_data.get('main_nav', [])) + len(links.get('internal', []))
        
        # Count potential exit points
        exit_points = len(links.get('external', [])) + len(nav_data.get('footer_nav', []))
        
        return {
            'entry_points': entry_points,
            'exit_points': exit_points,
            'entry_exit_ratio': entry_points / max(exit_points, 1),
            'navigation_depth': min(len(nav_data.get('main_nav', [])), 7),
            'user_flow_score': self.calculate_user_flow_score(entry_points, exit_points)
        }
    
    def calculate_user_flow_score(self, entry: int, exit: int) -> str:
        """Calculate user flow effectiveness score"""
        if entry == 0:
            return 'no_entry_points'
        
        ratio = entry / max(exit, 1)
        
        if ratio >= 2:
            return 'excellent'
        elif ratio >= 1.5:
            return 'good'
        elif ratio >= 1:
            return 'fair'
        else:
            return 'too_many_exits'
    
    def identify_friction_points(self) -> Dict:
        """Identify potential friction points"""
        friction_points = []
        
        # Check forms for friction
        forms = self.scraped_data.get('forms', [])
        for form in forms:
            required_fields = len([inp for inp in form.get('inputs', []) if inp.get('required')])
            if required_fields > 5:
                friction_points.append(f'Form with {required_fields} required fields')
        
        # Check for missing contact info
        text_content = self.scraped_data.get('text_content', '').lower()
        if 'phone' not in text_content and 'email' not in text_content:
            friction_points.append('No visible contact information')
        
        # Check for unclear CTAs
        cta_analysis = self.audit_results.get('messaging_clarity', {}).get('cta_analysis', {})
        if cta_analysis.get('confusing_ctas', 0) > 2:
            friction_points.append('Multiple confusing CTAs')
        
        return {
            'friction_points': friction_points,
            'friction_count': len(friction_points),
            'friction_severity': self.calculate_friction_severity(len(friction_points)),
            'improvement_priority': 'high' if len(friction_points) > 3 else 'medium'
        }
    
    def calculate_friction_severity(self, friction_count: int) -> str:
        """Calculate friction severity"""
        if friction_count == 0:
            return 'none'
        elif friction_count <= 2:
            return 'low'
        elif friction_count <= 4:
            return 'medium'
        else:
            return 'high'
    
    def compare_mobile_desktop_flow(self) -> Dict:
        """Compare mobile vs desktop user flow"""
        # This is simplified - would need actual mobile testing
        responsive_analysis = self.audit_results.get('accessibility', {}).get('mobile_responsiveness', {})
        
        return {
            'mobile_optimized': responsive_analysis.get('responsive_score') == 'good',
            'viewport_configured': responsive_analysis.get('has_viewport_meta', False),
            'mobile_navigation': 'unknown',  # Would need mobile-specific analysis
            'touch_friendly_elements': 'unknown',  # Would need element size analysis
            'mobile_ux_score': responsive_analysis.get('responsive_score', 'unknown')
        }
    
    async def analyze_ai_automation_opportunities(self, url: str) -> Dict:
        """11. AI & Automation Opportunities"""
        logger.info("Analyzing AI & Automation Opportunities")
        
        analysis = {
            'content_automation': {},
            'support_automation': {},
            'email_automation': {},
            'automation_ideas': {},
            'enrichment_used': False
        }
        
        # Content automation opportunities
        analysis['content_automation'] = await self.identify_content_automation()
        
        # Support automation
        analysis['support_automation'] = self.identify_support_automation()
        
        # Email automation
        analysis['email_automation'] = self.identify_email_automation()
        
        # Generate automation ideas
        analysis['automation_ideas'] = await self.generate_automation_ideas()
        
        return analysis
    
    async def identify_content_automation(self) -> Dict:
        """Identify content automation opportunities"""
        try:
            if self.openai_key:
                content_sample = self.scraped_data.get('text_content', '')[:1500]
                response = await self.get_openai_analysis(
                    f"Identify repetitive content patterns that could be automated "
                    f"or generated dynamically. Look for product descriptions, "
                    f"service listings, or templated content. Content: {content_sample}"
                )
                
                return {
                    'ai_analysis': response,
                    'automation_potential': 'analyzed',
                    'dynamic_content_opportunities': self.extract_automation_opportunities(response)
                }
            else:
                return self.basic_content_automation_analysis()
        except Exception as e:
            logger.warning(f"Content automation analysis error: {e}")
            return self.basic_content_automation_analysis()
    
    def extract_automation_opportunities(self, analysis_text: str) -> List[str]:
        """Extract specific automation opportunities from AI analysis"""
        # Simple extraction - in practice, would use more sophisticated NLP
        opportunities = []
        
        if 'product' in analysis_text.lower():
            opportunities.append('Product description automation')
        
        if 'email' in analysis_text.lower():
            opportunities.append('Email sequence automation')
        
        if 'content' in analysis_text.lower():
            opportunities.append('Content generation automation')
        
        return opportunities if opportunities else ['General automation opportunities identified']
    
    def basic_content_automation_analysis(self) -> Dict:
        """Basic content automation analysis"""
        text_content = self.scraped_data.get('text_content', '').lower()
        
        # Look for repetitive patterns
        automation_indicators = [
            'product', 'service', 'feature', 'benefit', 'price', 'description'
        ]
        
        indicator_count = sum(1 for indicator in automation_indicators 
                            if text_content.count(indicator) > 3)
        
        return {
            'repetitive_content_indicators': indicator_count,
            'automation_potential': 'high' if indicator_count > 3 else 'medium',
            'suggested_automations': [
                'Product description templates',
                'Service page generation',
                'FAQ automation'
            ]
        }
    def identify_support_automation(self) -> Dict:
        """Identify support automation opportunities"""
        text_content = self.scraped_data.get('text_content', '').lower()
        forms = self.scraped_data.get('forms', [])
        
        # Look for support-related content
        support_keywords = ['help', 'support', 'contact', 'question', 'faq', 'assistance']
        support_mentions = sum(1 for keyword in support_keywords if keyword in text_content)
        
        # Check for contact forms
        contact_forms = len([form for form in forms if 'contact' in str(form).lower()])
        
        return {
            'support_content_mentions': support_mentions,
            'contact_forms': contact_forms,
            'chatbot_opportunity': support_mentions > 3,
            'faq_automation_potential': 'faq' in text_content,
            'automation_recommendations': [
                'Add chatbot for common questions',
                'Implement FAQ automation',
                'Set up auto-response for contact forms'
            ] if support_mentions > 2 else ['Consider adding support automation']
        }
    
    def identify_email_automation(self) -> Dict:
        """Identify email automation opportunities"""
        forms = self.scraped_data.get('forms', [])
        text_content = self.scraped_data.get('text_content', '').lower()
        
        # Look for email collection
        email_forms = []
        for form in forms:
            for input_field in form.get('inputs', []):
                if input_field.get('type') == 'email' or 'email' in input_field.get('name', ''):
                    email_forms.append(form)
                    break
        
        # Look for newsletter/subscription mentions
        email_keywords = ['newsletter', 'subscribe', 'email', 'updates', 'notifications']
        email_mentions = sum(1 for keyword in email_keywords if keyword in text_content)
        
        return {
            'email_collection_forms': len(email_forms),
            'newsletter_mentions': email_mentions,
            'automation_opportunities': [
                'Welcome email sequence',
                'Newsletter automation',
                'Abandoned form follow-up',
                'Customer onboarding emails'
            ] if len(email_forms) > 0 else ['Set up email collection first'],
            'email_automation_score': 'high' if len(email_forms) > 0 and email_mentions > 2 else 'medium'
        }
    
    async def generate_automation_ideas(self) -> Dict:
        """Generate AI-powered automation ideas"""
        try:
            if self.claude_key:
                content_sample = self.scraped_data.get('text_content', '')[:2000]
                
                message = self.claude_client.messages.create(
                    model="claude-3-haiku-20240307",
                    max_tokens=1000,
                    messages=[{
                        "role": "user",
                        "content": f"Based on this website content, suggest 5 specific automation opportunities that could improve efficiency and user experience. Focus on practical, implementable solutions. Content: {content_sample}"
                    }]
                )
                
                return {
                    'ai_generated_ideas': message.content[0].text,
                    'generation_method': 'claude_haiku',
                    'automation_categories': self.categorize_automation_ideas(message.content[0].text)
                }
            else:
                return self.basic_automation_ideas()
        except Exception as e:
            logger.warning(f"Automation ideas generation error: {e}")
            return self.basic_automation_ideas()
    
    def basic_automation_ideas(self) -> Dict:
        """Basic automation ideas without AI"""
        return {
            'basic_ideas': [
                'Implement chatbot for customer support',
                'Set up email marketing automation',
                'Add form auto-responders',
                'Create dynamic content based on user behavior',
                'Automate social media posting'
            ],
            'generation_method': 'template',
            'implementation_priority': 'medium'
        }
    
    def categorize_automation_ideas(self, ideas_text: str) -> Dict:
        """Categorize automation ideas"""
        ideas_lower = ideas_text.lower()
        
        categories = {
            'marketing': ['email', 'social', 'campaign', 'newsletter'],
            'support': ['chat', 'help', 'support', 'faq'],
            'content': ['content', 'blog', 'post', 'article'],
            'sales': ['lead', 'crm', 'follow-up', 'nurture']
        }
        
        categorized = {}
        for category, keywords in categories.items():
            score = sum(1 for keyword in keywords if keyword in ideas_lower)
            categorized[category] = score
        
        return categorized
    
    async def generate_quick_wins(self, url: str) -> Dict:
        """12. Quick Wins + Idea Generation"""
        logger.info("Generating Quick Wins and Ideas")
        
        analysis = {
            'scraped_examples': {},
            'quick_win_suggestions': [],
            'visual_improvements': [],
            'messaging_improvements': [],
            'usability_improvements': [],
            'enrichment_used': False
        }
        
        # Scrape examples from current site
        analysis['scraped_examples'] = self.extract_site_examples()
        
        # Generate quick wins
        analysis['quick_win_suggestions'] = await self.generate_quick_win_suggestions()
        
        # Categorize improvements
        analysis['visual_improvements'] = self.generate_visual_improvements()
        analysis['messaging_improvements'] = self.generate_messaging_improvements()
        analysis['usability_improvements'] = self.generate_usability_improvements()
        
        return analysis
    
    def extract_site_examples(self) -> Dict:
        """Extract examples from the current site for improvement suggestions"""
        examples = {
            'current_headlines': [],
            'current_ctas': [],
            'current_value_props': [],
            'current_navigation': []
        }
        
        # Extract headlines (H1, H2)
        headings = self.scraped_data.get('headings', {})
        examples['current_headlines'] = headings.get('h1', []) + headings.get('h2', [])[:3]
        
        # Extract CTAs
        cta_buttons = self.scraped_data.get('cta_buttons', [])
        examples['current_ctas'] = [btn.get('text', '') for btn in cta_buttons[:5]]
        
        # Extract potential value propositions (first few sentences)
        text_content = self.scraped_data.get('text_content', '')
        sentences = [s.strip() for s in text_content.split('.') if s.strip()]
        examples['current_value_props'] = sentences[:3]
        
        # Extract navigation
        nav_data = self.scraped_data.get('navigation', {})
        examples['current_navigation'] = nav_data.get('main_nav', [])[:7]
        
        return examples
    
    async def generate_quick_win_suggestions(self) -> List[Dict]:
        """Generate prioritized quick win suggestions"""
        quick_wins = []
        
        # Analyze audit results to identify quick wins
        
        # 1. CTA improvements
        cta_analysis = self.audit_results.get('messaging_clarity', {}).get('cta_analysis', {})
        if cta_analysis.get('confusing_ctas', 0) > 0:
            quick_wins.append({
                'category': 'CTA Optimization',
                'priority': 'high',
                'effort': 'low',
                'impact': 'high',
                'suggestion': 'Replace generic CTAs like "Learn More" with specific action-oriented text',
                'examples': await self.get_cta_examples()
            })
        
        # 2. Meta tag improvements
        seo_analysis = self.audit_results.get('seo_elements', {}).get('meta_tags', {})
        if seo_analysis.get('title_tag', {}).get('seo_score') in ['missing', 'too_short', 'too_long']:
            quick_wins.append({
                'category': 'SEO Quick Fix',
                'priority': 'high',
                'effort': 'low',
                'impact': 'medium',
                'suggestion': 'Optimize title tag length and content',
                'current_title': seo_analysis.get('title_tag', {}).get('content', ''),
                'recommendation': 'Keep title between 30-60 characters with primary keyword'
            })
        
        # 3. Form optimization
        forms = self.scraped_data.get('forms', [])
        long_forms = [f for f in forms if len(f.get('inputs', [])) > 5]
        if long_forms:
            quick_wins.append({
                'category': 'Form Optimization',
                'priority': 'medium',
                'effort': 'low',
                'impact': 'high',
                'suggestion': 'Reduce form fields to essential information only',
                'current_fields': len(long_forms[0].get('inputs', [])),
                'recommended_fields': 'Maximum 3-4 fields for lead generation'
            })
        
        # 4. Mobile responsiveness
        mobile_analysis = self.audit_results.get('accessibility', {}).get('mobile_responsiveness', {})
        if not mobile_analysis.get('has_viewport_meta', True):
            quick_wins.append({
                'category': 'Mobile Optimization',
                'priority': 'high',
                'effort': 'low',
                'impact': 'high',
                'suggestion': 'Add viewport meta tag for mobile responsiveness',
                'implementation': '<meta name="viewport" content="width=device-width, initial-scale=1">'
            })
        
        # 5. Content clarity
        readability = self.audit_results.get('content_quality', {}).get('readability_score', {})
        if readability.get('flesch_reading_ease', 100) < 60:
            quick_wins.append({
                'category': 'Content Clarity',
                'priority': 'medium',
                'effort': 'medium',
                'impact': 'medium',
                'suggestion': 'Simplify complex sentences and use more common words',
                'current_score': readability.get('readability_level', 'Unknown'),
                'target': 'Aim for "Fairly Easy" to "Easy" reading level'
            })
        
        # Sort by priority and impact
        priority_order = {'high': 3, 'medium': 2, 'low': 1}
        quick_wins.sort(key=lambda x: priority_order.get(x['priority'], 0), reverse=True)
        
        return quick_wins[:8]  # Return top 8 quick wins
    
    async def get_cta_examples(self) -> List[str]:
        """Get improved CTA examples"""
        current_ctas = [btn.get('text', '') for btn in self.scraped_data.get('cta_buttons', [])]
        
        # Generate improved versions
        improved_examples = []
        for cta in current_ctas[:3]:
            if 'learn more' in cta.lower():
                improved_examples.append('See How It Works')
            elif 'click here' in cta.lower():
                improved_examples.append('Get Started Today')
            elif 'submit' in cta.lower():
                improved_examples.append('Send My Request')
            elif 'contact' in cta.lower():
                improved_examples.append('Get Your Free Quote')
            else:
                improved_examples.append(f'Get {cta}')
        
        return improved_examples
    
    def generate_visual_improvements(self) -> List[Dict]:
        """Generate visual improvement suggestions"""
        improvements = []
        
        # Color contrast improvements
        accessibility_analysis = self.audit_results.get('accessibility', {})
        if accessibility_analysis.get('color_contrast', {}).get('color_contrast_issues', 0) > 0:
            improvements.append({
                'type': 'Color Contrast',
                'suggestion': 'Improve text contrast ratios for better readability',
                'impact': 'Accessibility and readability',
                'implementation': 'Use darker text on light backgrounds, ensure 4.5:1 contrast ratio'
            })
        
        # Image optimization
        images = self.scraped_data.get('images', [])
        images_without_alt = [img for img in images if not img.get('alt')]
        if len(images_without_alt) > 0:
            improvements.append({
                'type': 'Image Optimization',
                'suggestion': f'Add alt text to {len(images_without_alt)} images',
                'impact': 'SEO and accessibility',
                'implementation': 'Write descriptive alt text for each image'
            })
        
        # White space and layout
        improvements.append({
            'type': 'Visual Hierarchy',
            'suggestion': 'Increase white space around key elements',
            'impact': 'User focus and conversion',
            'implementation': 'Add padding around CTAs and important content sections'
        })
        
        # Typography improvements
        improvements.append({
            'type': 'Typography',
            'suggestion': 'Ensure consistent font hierarchy',
            'impact': 'Professional appearance and readability',
            'implementation': 'Use 2-3 font sizes maximum, maintain consistent spacing'
        })
        
        return improvements
    def generate_messaging_improvements(self) -> List[Dict]:
        """Generate messaging improvement suggestions"""
        improvements = []
        
        # Value proposition clarity
        improvements.append({
            'type': 'Value Proposition',
            'suggestion': 'Lead with specific benefits instead of features',
            'current_example': 'We provide quality services',
            'improved_example': 'Save 3 hours per week with our automated solution',
            'impact': 'Clearer value communication'
        })
        
        # Headline improvements
        current_headlines = self.scraped_data.get('headings', {}).get('h1', [])
        if current_headlines:
            improvements.append({
                'type': 'Headlines',
                'suggestion': 'Make headlines more specific and benefit-focused',
                'current_example': current_headlines[0] if current_headlines else 'Welcome to Our Site',
                'improved_example': 'Get [Specific Result] in [Timeframe] Without [Common Problem]',
                'impact': 'Higher engagement and clarity'
            })
        
        # Social proof
        text_content = self.scraped_data.get('text_content', '').lower()
        if 'testimonial' not in text_content and 'review' not in text_content:
            improvements.append({
                'type': 'Social Proof',
                'suggestion': 'Add customer testimonials or reviews',
                'implementation': 'Include 2-3 specific testimonials with customer names and results',
                'impact': 'Increased trust and credibility'
            })
        
        # Urgency and scarcity
        urgency_analysis = self.audit_results.get('conversion_optimization', {}).get('urgency_analysis', {})
        if urgency_analysis.get('persuasion_score') == 'none':
            improvements.append({
                'type': 'Urgency Elements',
                'suggestion': 'Add appropriate urgency or scarcity elements',
                'examples': ['Limited time offer', 'Only 5 spots remaining', 'Offer expires Friday'],
                'impact': 'Increased conversion motivation'
            })
        
        return improvements
    
    def generate_usability_improvements(self) -> List[Dict]:
        """Generate usability improvement suggestions"""
        improvements = []
        
        # Navigation improvements
        nav_data = self.scraped_data.get('navigation', {})
        main_nav = nav_data.get('main_nav', [])
        if len(main_nav) > 7:
            improvements.append({
                'type': 'Navigation Simplification',
                'suggestion': 'Reduce main navigation to 5-7 items maximum',
                'current_count': len(main_nav),
                'impact': 'Reduced decision paralysis, clearer user paths'
            })
        
        # Form usability
        forms = self.scraped_data.get('forms', [])
        for i, form in enumerate(forms):
            required_fields = len([inp for inp in form.get('inputs', []) if inp.get('required')])
            if required_fields > 4:
                improvements.append({
                    'type': 'Form Simplification',
                    'suggestion': f'Reduce form {i+1} from {required_fields} to 3-4 required fields',
                    'impact': 'Higher form completion rates'
                })
        
        # Loading speed (basic check)
        improvements.append({
            'type': 'Page Speed',
            'suggestion': 'Optimize images and minimize CSS/JS files',
            'implementation': 'Compress images, use WebP format, minify code',
            'impact': 'Better user experience and SEO'
        })
        
        # Mobile usability
        improvements.append({
            'type': 'Mobile Experience',
            'suggestion': 'Ensure buttons are at least 44px for touch targets',
            'implementation': 'Increase button size and spacing on mobile devices',
            'impact': 'Better mobile user experience'
        })
        
        # Search functionality
        if 'search' not in self.scraped_data.get('text_content', '').lower():
            improvements.append({
                'type': 'Site Search',
                'suggestion': 'Add search functionality for content-heavy sites',
                'impact': 'Improved user navigation and content discovery'
            })
        
        return improvements
    
    def generate_comprehensive_report(self) -> Dict:
        """Generate the final comprehensive audit report"""
        logger.info("Generating comprehensive audit report")
        
        # Calculate overall scores
        overall_scores = self.calculate_overall_scores()
        
        # Generate executive summary
        executive_summary = self.generate_executive_summary(overall_scores)
        
        # Prioritize recommendations
        prioritized_recommendations = self.prioritize_all_recommendations()
        
        # Create implementation roadmap
        implementation_roadmap = self.create_implementation_roadmap(prioritized_recommendations)
        
        report = {
            'audit_metadata': {
                'url': self.url,
                'audit_date': datetime.now().isoformat(),
                'audit_version': '1.0',
                'total_analysis_time': time.time() - self.start_time,
                'enrichment_data_used': any(result.get('enrichment_used', False) 
                                          for result in self.audit_results.values())
            },
            'executive_summary': executive_summary,
            'overall_scores': overall_scores,
            'detailed_analysis': self.audit_results,
            'prioritized_recommendations': prioritized_recommendations,
            'implementation_roadmap': implementation_roadmap,
            'quick_wins': self.audit_results.get('quick_wins', {}).get('quick_win_suggestions', []),
            'scraped_data_summary': self.get_scraped_data_summary()
        }
        
        return report
    
    def calculate_overall_scores(self) -> Dict:
        """Calculate overall scores for each analysis category"""
        scores = {}
        
        # Define scoring logic for each category
        scoring_map = {
            'accessibility': self.score_accessibility,
            'navigation_ux': self.score_navigation_ux,
            'content_quality': self.score_content_quality,
            'brand_consistency': self.score_brand_consistency,
            'messaging_clarity': self.score_messaging_clarity,
            'conversion_optimization': self.score_conversion_optimization,
            'seo_elements': self.score_seo_elements,
            'link_analysis': self.score_link_analysis,
            'customer_journey': self.score_customer_journey
        }
        
        for category, scoring_func in scoring_map.items():
            if category in self.audit_results:
                scores[category] = scoring_func(self.audit_results[category])
        
        # Calculate overall score
        if scores:
            scores['overall'] = sum(scores.values()) / len(scores)
        else:
            scores['overall'] = 0
        
        return scores
    
    def score_accessibility(self, analysis: Dict) -> float:
        """Score accessibility analysis (0-100)"""
        score = 70  # Base score
        
        # Mobile responsiveness
        mobile_score = analysis.get('mobile_responsiveness', {}).get('responsive_score', 'unknown')
        if mobile_score == 'excellent':
            score += 15
        elif mobile_score == 'good':
            score += 10
        elif mobile_score == 'fair':
            score += 5
        
        # Color contrast
        contrast_issues = analysis.get('color_contrast', {}).get('color_contrast_issues', 0)
        if contrast_issues == 0:
            score += 15
        elif contrast_issues <= 2:
            score += 10
        elif contrast_issues <= 5:
            score += 5
        
        return min(score, 100)
    
    def score_navigation_ux(self, analysis: Dict) -> float:
        """Score navigation and UX analysis (0-100)"""
        score = 60  # Base score
        
        # Navigation clarity
        nav_score = analysis.get('navigation_analysis', {}).get('navigation_score', 'unknown')
        if nav_score == 'excellent':
            score += 20
        elif nav_score == 'good':
            score += 15
        elif nav_score == 'fair':
            score += 10
        
        # Page hierarchy
        hierarchy_score = analysis.get('page_hierarchy', {}).get('hierarchy_score', 'unknown')
        if hierarchy_score == 'excellent':
            score += 20
        elif hierarchy_score == 'good':
            score += 15
        elif hierarchy_score == 'fair':
            score += 10
        
        return min(score, 100)
    
    def score_content_quality(self, analysis: Dict) -> float:
        """Score content quality analysis (0-100)"""
        score = 50  # Base score
        
        # Readability
        readability = analysis.get('readability_score', {}).get('flesch_reading_ease', 0)
        if readability >= 70:
            score += 25
        elif readability >= 60:
            score += 20
        elif readability >= 50:
            score += 15
        elif readability >= 40:
            score += 10
        
        # Content issues
        issues = analysis.get('content_issues', {}).get('issue_count', 0)
        if issues == 0:
            score += 25
        elif issues <= 2:
            score += 20
        elif issues <= 5:
            score += 15
        elif issues <= 8:
            score += 10
        
        return min(score, 100)
    
    def score_brand_consistency(self, analysis: Dict) -> float:
        """Score brand consistency analysis (0-100)"""
        score = 70  # Base score (harder to measure objectively)
        
        # Mission clarity
        mission_clarity = analysis.get('mission_clarity', {}).get('clarity_score', 'unknown')
        if mission_clarity == 'good':
            score += 15
        elif mission_clarity == 'needs_improvement':
            score += 5
        
        # Voice consistency
        voice_strength = analysis.get('voice_tone_alignment', {}).get('voice_strength', 'unknown')
        if voice_strength == 'strong':
            score += 15
        elif voice_strength == 'moderate':
            score += 10
        elif voice_strength == 'weak':
            score += 5
        
        return min(score, 100)
    
    def score_messaging_clarity(self, analysis: Dict) -> float:
        """Score messaging clarity analysis (0-100)"""
        score = 40  # Base score
        
        # Copy strength
        copy_strength = analysis.get('weak_copy_detection', {}).get('copy_strength_score', 'unknown')
        if copy_strength == 'excellent':
            score += 30
        elif copy_strength == 'good':
            score += 25
        elif copy_strength == 'fair':
            score += 15
        elif copy_strength == 'poor':
            score += 5
        
        # CTA clarity
        cta_clarity = analysis.get('cta_analysis', {}).get('cta_clarity_score', 'unknown')
        if cta_clarity == 'excellent':
            score += 30
        elif cta_clarity == 'good':
            score += 25
        elif cta_clarity == 'fair':
            score += 15
        elif cta_clarity == 'poor':
            score += 5
        
        return min(score, 100)
    def score_conversion_optimization(self, analysis: Dict) -> float:
        """Score conversion optimization analysis (0-100)"""
        score = 50  # Base score
        
        # CTA placement
        placement_score = analysis.get('cta_placement', {}).get('placement_score', 'unknown')
        if placement_score == 'excellent':
            score += 25
        elif placement_score == 'good':
            score += 20
        elif placement_score == 'fair':
            score += 10
        
        # Lead generation
        lead_gen_score = analysis.get('lead_magnet_analysis', {}).get('lead_gen_score', 'unknown')
        if lead_gen_score == 'excellent':
            score += 25
        elif lead_gen_score == 'good':
            score += 20
        elif lead_gen_score == 'fair':
            score += 10
        
        return min(score, 100)
    
    def score_seo_elements(self, analysis: Dict) -> float:
        """Score SEO elements analysis (0-100)"""
        score = 30  # Base score
        
        # Meta tags
        title_score = analysis.get('meta_tags', {}).get('title_tag', {}).get('seo_score', 'missing')
        if title_score == 'excellent':
            score += 25
        elif title_score == 'good':
            score += 20
        elif title_score in ['too_short', 'too_long']:
            score += 10
        
        desc_score = analysis.get('meta_tags', {}).get('meta_description', {}).get('seo_score', 'missing')
        if desc_score == 'excellent':
            score += 25
        elif desc_score == 'good':
            score += 20
        elif desc_score in ['too_short', 'too_long']:
            score += 10
        
        # Heading structure
        heading_score = analysis.get('heading_structure', {}).get('hierarchy_score', 'unknown')
        if heading_score == 'excellent':
            score += 20
        elif heading_score == 'good':
            score += 15
        elif heading_score == 'fair':
            score += 10
        
        return min(score, 100)
    
    def score_link_analysis(self, analysis: Dict) -> float:
        """Score link analysis (0-100)"""
        score = 60  # Base score
        
        # Link health
        link_health = analysis.get('broken_links', {}).get('link_health_score', 'unknown')
        if link_health == 'excellent':
            score += 20
        elif link_health == 'good':
            score += 15
        elif link_health == 'fair':
            score += 10
        
        # Internal linking
        anchor_quality = analysis.get('internal_linking', {}).get('anchor_quality_score', 'unknown')
        if anchor_quality == 'excellent':
            score += 20
        elif anchor_quality == 'good':
            score += 15
        elif anchor_quality == 'fair':
            score += 10
        
        return min(score, 100)
    
    def score_customer_journey(self, analysis: Dict) -> float:
        """Score customer journey analysis (0-100)"""
        score = 50  # Base score
        
        # Journey completeness
        flow_completeness = analysis.get('journey_flow', {}).get('flow_completeness', 'unknown')
        if flow_completeness == 'complete':
            score += 25
        elif flow_completeness == 'mostly_complete':
            score += 20
        elif flow_completeness == 'partial':
            score += 10
        
        # Friction points
        friction_severity = analysis.get('friction_points', {}).get('friction_severity', 'unknown')
        if friction_severity == 'none':
            score += 25
        elif friction_severity == 'low':
            score += 20
        elif friction_severity == 'medium':
            score += 10
        
        return min(score, 100)
    
    def generate_executive_summary(self, scores: Dict) -> Dict:
        """Generate executive summary of the audit"""
        overall_score = scores.get('overall', 0)
        
        # Determine overall grade
        if overall_score >= 90:
            grade = 'A'
            status = 'Excellent'
        elif overall_score >= 80:
            grade = 'B'
            status = 'Good'
        elif overall_score >= 70:
            grade = 'C'
            status = 'Fair'
        elif overall_score >= 60:
            grade = 'D'
            status = 'Needs Improvement'
        else:
            grade = 'F'
            status = 'Poor'
        
        # Identify top strengths and weaknesses
        strengths = []
        weaknesses = []
        
        for category, score in scores.items():
            if category != 'overall':
                if score >= 80:
                    strengths.append(category.replace('_', ' ').title())
                elif score < 60:
                    weaknesses.append(category.replace('_', ' ').title())
        
        return {
            'overall_score': round(overall_score, 1),
            'grade': grade,
            'status': status,
            'top_strengths': strengths[:3],
            'main_weaknesses': weaknesses[:3],
            'priority_focus_areas': weaknesses[:2] if weaknesses else ['Optimization opportunities'],
            'estimated_improvement_potential': f"{100 - overall_score:.0f} points available"
        }
    
    def prioritize_all_recommendations(self) -> List[Dict]:
        """Prioritize all recommendations across categories"""
        all_recommendations = []
        
        # Collect recommendations from all analyses
        for category, analysis in self.audit_results.items():
            if isinstance(analysis, dict):
                recommendations = self.extract_recommendations_from_analysis(category, analysis)
                all_recommendations.extend(recommendations)
        
        # Sort by priority and impact
        priority_order = {'high': 3, 'medium': 2, 'low': 1}
        impact_order = {'high': 3, 'medium': 2, 'low': 1}
        
        all_recommendations.sort(
            key=lambda x: (
                priority_order.get(x.get('priority', 'medium'), 2),
                impact_order.get(x.get('impact', 'medium'), 2)
            ),
            reverse=True
        )
        
        return all_recommendations[:15]  # Return top 15 recommendations
    
    def extract_recommendations_from_analysis(self, category: str, analysis: Dict) -> List[Dict]:
        """Extract recommendations from analysis results"""
        recommendations = []
        
        # This is a simplified extraction - in practice, would be more sophisticated
        if category == 'messaging_clarity':
            cta_analysis = analysis.get('cta_analysis', {})
            if cta_analysis.get('confusing_ctas', 0) > 0:
                recommendations.append({
                    'category': 'Messaging',
                    'title': 'Improve CTA Clarity',
                    'description': 'Replace generic CTAs with specific, action-oriented text',
                    'priority': 'high',
                    'impact': 'high',
                    'effort': 'low'
                })
        
        elif category == 'seo_elements':
            meta_tags = analysis.get('meta_tags', {})
            title_score = meta_tags.get('title_tag', {}).get('seo_score', '')
            if title_score in ['missing', 'too_short', 'too_long']:
                recommendations.append({
                    'category': 'SEO',
                    'title': 'Optimize Title Tag',
                    'description': 'Improve title tag length and keyword optimization',
                    'priority': 'high',
                    'impact': 'medium',
                    'effort': 'low'
                })
        
        elif category == 'accessibility':
            mobile_score = analysis.get('mobile_responsiveness', {}).get('responsive_score', '')
            if mobile_score in ['poor', 'fair']:
                recommendations.append({
                    'category': 'Accessibility',
                    'title': 'Improve Mobile Responsiveness',
                    'description': 'Enhance mobile user experience and responsiveness',
                    'priority': 'high',
                    'impact': 'high',
                    'effort': 'medium'
                })
        
        return recommendations
    
    def create_implementation_roadmap(self, recommendations: List[Dict]) -> Dict:
        """Create implementation roadmap based on recommendations"""
        roadmap = {
            'phase_1_immediate': [],  # 0-2 weeks
            'phase_2_short_term': [],  # 2-8 weeks
            'phase_3_long_term': []   # 2-6 months
        }
        
        for rec in recommendations:
            effort = rec.get('effort', 'medium')
            priority = rec.get('priority', 'medium')
            
            if effort == 'low' and priority == 'high':
                roadmap['phase_1_immediate'].append(rec)
            elif effort in ['low', 'medium'] and priority in ['high', 'medium']:
                roadmap['phase_2_short_term'].append(rec)
            else:
                roadmap['phase_3_long_term'].append(rec)
        
        # Limit each phase
        roadmap['phase_1_immediate'] = roadmap['phase_1_immediate'][:5]
        roadmap['phase_2_short_term'] = roadmap['phase_2_short_term'][:7]
        roadmap['phase_3_long_term'] = roadmap['phase_3_long_term'][:5]
        
        return roadmap
    
    def get_scraped_data_summary(self) -> Dict:
        """Get summary of scraped data for the report"""
        return {
            'total_text_length': len(self.scraped_data.get('text_content', '')),
            'total_images': len(self.scraped_data.get('images', [])),
            'total_links': len(self.scraped_data.get('links', {}).get('internal', [])) + 
                          len(self.scraped_data.get('links', {}).get('external', [])),
            'total_forms': len(self.scraped_data.get('forms', [])),
            'total_cta_buttons': len(self.scraped_data.get('cta_buttons', [])),
            'has_navigation': bool(self.scraped_data.get('navigation', {}).get('main_nav')),
            'page_title': self.scraped_data.get('title', 'No title found')
        }
    
    async def analyze_lighthouse_performance(self, url: str) -> Dict:
        """Analyze website performance using Google PageSpeed Insights API"""
        logger.info("Analyzing Lighthouse performance metrics")
        
        if not self.pagespeed_key:
            logger.warning("No PageSpeed API key provided, skipping Lighthouse analysis")
            return {
                'performance_score': None,
                'accessibility_score': None,
                'best_practices_score': None,
                'seo_score': None,
                'error': 'No PageSpeed API key provided'
            }
        
        try:
            api_url = f"https://www.googleapis.com/pagespeedonline/v5/runPagespeed?url={url}&key={self.pagespeed_key}&strategy=mobile"
            
            async with aiohttp.ClientSession() as session:
                async with session.get(api_url, timeout=60) as response:
                    if response.status != 200:
                        logger.error(f"PageSpeed API error: {response.status}")
                        return {
                            'performance_score': None,
                            'accessibility_score': None,
                            'best_practices_score': None,
                            'seo_score': None,
                            'error': f"API returned status code {response.status}"
                        }
                    
                    data = await response.json()
            
            # Extract Lighthouse scores
            lighthouse_result = data.get('lighthouseResult', {})
            categories = lighthouse_result.get('categories', {})
            
            return {
                'performance_score': round(categories.get('performance', {}).get('score', 0) * 100),
                'accessibility_score': round(categories.get('accessibility', {}).get('score', 0) * 100),
                'best_practices_score': round(categories.get('best-practices', {}).get('score', 0) * 100),
                'seo_score': round(categories.get('seo', {}).get('score', 0) * 100),
                'first_contentful_paint': lighthouse_result.get('audits', {}).get('first-contentful-paint', {}).get('displayValue', 'Unknown'),
                'speed_index': lighthouse_result.get('audits', {}).get('speed-index', {}).get('displayValue', 'Unknown'),
                'largest_contentful_paint': lighthouse_result.get('audits', {}).get('largest-contentful-paint', {}).get('displayValue', 'Unknown'),
                'interactive': lighthouse_result.get('audits', {}).get('interactive', {}).get('displayValue', 'Unknown'),
                'total_blocking_time': lighthouse_result.get('audits', {}).get('total-blocking-time', {}).get('displayValue', 'Unknown'),
                'cumulative_layout_shift': lighthouse_result.get('audits', {}).get('cumulative-layout-shift', {}).get('displayValue', 'Unknown')
            }
        except Exception as e:
            logger.error(f"Error in Lighthouse analysis: {e}")
            return {
                'performance_score': None,
                'accessibility_score': None,
                'best_practices_score': None,
                'seo_score': None,
                'error': str(e)
            }
    
    async def audit_website(self, url: str) -> Dict:
        """Run a comprehensive audit on the website"""
        self.url = url
        logger.info(f"Starting comprehensive audit for {url}")
        
        # Extract domain for enrichment data
        domain = urlparse(url).netloc
        
        # Load enrichment data if available
        self.enrichment_data = self.load_enrichment_data(domain)
        
        # Scrape website
        self.scraped_data = await self.scrape_website(url)
        if not self.scraped_data:
            logger.error(f"Failed to scrape {url}")
            return {"error": f"Failed to scrape {url}"}
        
        # Run all analyses
        self.audit_results = {}
        
        # 1. Design & Visual Identity
        self.audit_results['design_visual_identity'] = await self.analyze_design_visual_identity(url)
        
        # 2. Accessibility
        self.audit_results['accessibility'] = await self.analyze_accessibility(url)
        
        # 3. User Experience (UX)
        self.audit_results['user_experience'] = await self.analyze_user_experience(url)
        
        # 4. Content Quality & Clarity
        self.audit_results['content_quality'] = await self.analyze_content_quality(url)
        
        # 5. Brand Consistency
        self.audit_results['brand_consistency'] = await self.analyze_brand_consistency(url)
        
        # 6. Messaging Clarity
        self.audit_results['messaging_clarity'] = await self.analyze_messaging_clarity(url)
        
        # 7. Conversion Optimization (CRO)
        self.audit_results['conversion_optimization'] = await self.analyze_conversion_optimization(url)
        
        # 8. SEO Elements (Lite)
        self.audit_results['seo_elements'] = await self.analyze_seo_elements(url)
        
        # 9. Link Analysis
        self.audit_results['link_analysis'] = await self.analyze_link_analysis(url)
        
        # 10. Customer Journey
        self.audit_results['customer_journey'] = await self.analyze_customer_journey(url)
        
        # 11. AI & Automation Opportunities
        self.audit_results['ai_automation_opportunities'] = await self.analyze_ai_automation_opportunities(url)
        
        # 12. Quick Wins + Idea Generation
        self.audit_results['quick_wins'] = await self.generate_quick_wins(url)
        
        # 13. Lighthouse Performance (if API key available)
        self.audit_results['lighthouse_performance'] = await self.analyze_lighthouse_performance(url)
        
        # Generate comprehensive report
        report = self.generate_comprehensive_report()
        
        # Save report to file
        self.save_report_to_file(report, domain)
        
        # Print full report to console (FIX: Added this to print the full report)
        self.print_full_report(report)
        
        # Print summary to console
        self.print_report_summary(report)
        
        return report
    
    def save_report_to_file(self, report: Dict, domain: str) -> None:
        """Save the audit report to a JSON file"""
        filename = f"{domain.replace('.', '_')}_audit_design_bot.json"
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                json.dump(report, f, indent=2, ensure_ascii=False)
            logger.info(f"Report saved to {filename}")
        except Exception as e:
            logger.error(f"Error saving report to file: {e}")
    
    # FIX: Added method to print the full report to console
    def print_full_report(self, report: Dict) -> None:
        """Print the full audit report to the console"""
        print("\n" + "="*80)
        print("FULL WEBSITE AUDIT REPORT")
        print("="*80)
        
        # Print the report as formatted JSON
        print(json.dumps(report, indent=2))
        
        print("="*80)
    
    def print_report_summary(self, report: Dict) -> None:
        """Print a summary of the audit report to the console"""
        summary = report.get('executive_summary', {})
        
        print("\n" + "="*50)
        print("WEBSITE AUDIT EXECUTIVE SUMMARY")
        print("="*50)
        
        print(f"Overall Score: {summary.get('overall_score', 0)}/100 (Grade: {summary.get('grade', 'N/A')})")
        print(f"Status: {summary.get('status', 'Unknown')}")
        
        strengths = summary.get('top_strengths', [])
        if strengths:
            print(f"\nTop Strengths: {', '.join(strengths)}")
        
        weaknesses = summary.get('main_weaknesses', [])
        if weaknesses:
            print(f"Main Weaknesses: {', '.join(weaknesses)}")
        
        print(f"\nImprovement Potential: {summary.get('estimated_improvement_potential', 'Unknown')}")
        
        # Print quick wins
        quick_wins = report.get('quick_wins', {}).get('quick_win_suggestions', [])
        if quick_wins:
            print("\nQuick Wins:")
            for i, win in enumerate(quick_wins[:5], 1):
                print(f"{i}. {win.get('category', '')}: {win.get('suggestion', '')}")
        
        # Print lighthouse scores if available
        lighthouse = report.get('lighthouse_performance', {})
        if lighthouse and lighthouse.get('performance_score') is not None:
            print("\nLighthouse Scores:")
            print(f"Performance: {lighthouse.get('performance_score', 0)}/100")
            print(f"Accessibility: {lighthouse.get('accessibility_score', 0)}/100")
            print(f"Best Practices: {lighthouse.get('best_practices_score', 0)}/100")
            print(f"SEO: {lighthouse.get('seo_score', 0)}/100")
        
        print("="*50)
def create_html_report(report_data: Dict, output_file: str = None) -> str:
    """Create an HTML version of the audit report"""
    if not output_file:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = f"website_audit_report_{timestamp}.html"
    
    html_template = """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Website Audit Report</title>
        <style>
            body { font-family: Arial, sans-serif; line-height: 1.6; margin: 0; padding: 20px; background-color: #f4f4f4; }
            .container { max-width: 1200px; margin: 0 auto; background: white; padding: 30px; border-radius: 10px; box-shadow: 0 0 10px rgba(0,0,0,0.1); }
            .header { text-align: center; border-bottom: 3px solid #333; padding-bottom: 20px; margin-bottom: 30px; }
            .score-card { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 20px; border-radius: 10px; text-align: center; margin: 20px 0; }
            .score-number { font-size: 3em; font-weight: bold; margin: 10px 0; }
            .grade { font-size: 1.5em; margin: 10px 0; }
            .section { margin: 30px 0; padding: 20px; border-left: 4px solid #667eea; background: #f9f9f9; }
            .section h2 { color: #333; margin-top: 0; }
            .quick-wins { background: #e8f5e8; border-left-color: #28a745; }
            .recommendations { background: #fff3cd; border-left-color: #ffc107; }
            .strengths { background: #d1ecf1; border-left-color: #17a2b8; }
            .weaknesses { background: #f8d7da; border-left-color: #dc3545; }
            .priority-high { border-left: 4px solid #dc3545; }
            .priority-medium { border-left: 4px solid #ffc107; }
            .priority-low { border-left: 4px solid #28a745; }
            .roadmap { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 20px; margin: 20px 0; }
            .roadmap-phase { background: white; padding: 20px; border-radius: 8px; box-shadow: 0 2px 5px rgba(0,0,0,0.1); }
            .phase-1 { border-top: 4px solid #dc3545; }
            .phase-2 { border-top: 4px solid #ffc107; }
            .phase-3 { border-top: 4px solid #17a2b8; }
            ul { padding-left: 20px; }
            li { margin: 10px 0; }
            .metric { display: inline-block; margin: 10px 15px 10px 0; padding: 8px 12px; background: #e9ecef; border-radius: 5px; }
            .footer { text-align: center; margin-top: 40px; padding-top: 20px; border-top: 1px solid #ddd; color: #666; }
        </style>
    </head>
    <body>
        <div class="container">
            <div class="header">
                <h1>Website Audit Report</h1>
                <p><strong>URL:</strong> {url}</p>
                <p><strong>Audit Date:</strong> {audit_date}</p>
            </div>
            
            <div class="score-card">
                <div class="score-number">{overall_score}/100</div>
                <div class="grade">Grade: {grade}</div>
                <div>Status: {status}</div>
            </div>
            
            <div class="section strengths">
                <h2>🎯 Top Strengths</h2>
                <ul>
                    {strengths_list}
                </ul>
            </div>
            
            <div class="section weaknesses">
                <h2>⚠️ Areas for Improvement</h2>
                <ul>
                    {weaknesses_list}
                </ul>
            </div>
            
            <div class="section quick-wins">
                <h2>🚀 Quick Wins (High Impact, Low Effort)</h2>
                {quick_wins_content}
            </div>
            
            <div class="section">
                <h2>📊 Category Scores</h2>
                {category_scores}
            </div>
            
            <div class="section recommendations">
                <h2>💡 Prioritized Recommendations</h2>
                {recommendations_content}
            </div>
            
            <div class="section">
                <h2>🗺️ Implementation Roadmap</h2>
                <div class="roadmap">
                    <div class="roadmap-phase phase-1">
                        <h3>Phase 1: Immediate (0-2 weeks)</h3>
                        {phase_1_content}
                    </div>
                    <div class="roadmap-phase phase-2">
                        <h3>Phase 2: Short-term (2-8 weeks)</h3>
                        {phase_2_content}
                    </div>
                    <div class="roadmap-phase phase-3">
                        <h3>Phase 3: Long-term (2-6 months)</h3>
                        {phase_3_content}
                    </div>
                </div>
            </div>
            
            <div class="footer">
                <p>Report generated by Website Auditor v1.0</p>
                <p>Total analysis time: {analysis_time} seconds</p>
            </div>
        </div>
    </body>
    </html>
    """
    
    # Extract data for template
    metadata = report_data.get('audit_metadata', {})
    summary = report_data.get('executive_summary', {})
    scores = report_data.get('overall_scores', {})
    quick_wins = report_data.get('quick_wins', {}).get('quick_win_suggestions', [])
    recommendations = report_data.get('prioritized_recommendations', [])
    roadmap = report_data.get('implementation_roadmap', {})
    
    # Format strengths and weaknesses
    strengths_list = ''.join([f"<li>{strength}</li>" for strength in summary.get('top_strengths', [])])
    weaknesses_list = ''.join([f"<li>{weakness}</li>" for weakness in summary.get('main_weaknesses', [])])
    
    # Format quick wins
    quick_wins_content = ""
    for win in quick_wins[:5]:
        priority_class = f"priority-{win.get('priority', 'medium')}"
        quick_wins_content += f"""
        <div class="{priority_class}" style="margin: 15px 0; padding: 15px; background: white; border-radius: 5px;">
            <h4>{win.get('category', 'General')}: {win.get('suggestion', '')}</h4>
            <p><strong>Impact:</strong> {win.get('impact', 'Unknown')} | <strong>Effort:</strong> {win.get('effort', 'Unknown')}</p>
        </div>
        """
    
    # Format category scores
    category_scores = ""
    for category, score in scores.items():
        if category != 'overall':
            category_name = category.replace('_', ' ').title()
            category_scores += f'<div class="metric">{category_name}: {score:.1f}/100</div>'
    
    # Format recommendations
    recommendations_content = ""
    for i, rec in enumerate(recommendations[:10], 1):
        priority_class = f"priority-{rec.get('priority', 'medium')}"
        recommendations_content += f"""
        <div class="{priority_class}" style="margin: 15px 0; padding: 15px; background: white; border-radius: 5px;">
            <h4>{i}. {rec.get('title', 'Recommendation')}</h4>
            <p>{rec.get('description', '')}</p>
            <p><strong>Category:</strong> {rec.get('category', 'General')} | 
               <strong>Priority:</strong> {rec.get('priority', 'Medium')} | 
               <strong>Impact:</strong> {rec.get('impact', 'Medium')} | 
               <strong>Effort:</strong> {rec.get('effort', 'Medium')}</p>
        </div>
        """
    
    # Format roadmap phases
    def format_phase_content(phase_items):
        if not phase_items:
            return "<p>No items in this phase</p>"
        content = "<ul>"
        for item in phase_items:
            content += f"<li><strong>{item.get('title', 'Task')}:</strong> {item.get('description', '')}</li>"
        content += "</ul>"
        return content
    
    phase_1_content = format_phase_content(roadmap.get('phase_1_immediate', []))
    phase_2_content = format_phase_content(roadmap.get('phase_2_short_term', []))
    phase_3_content = format_phase_content(roadmap.get('phase_3_long_term', []))
    
    # Fill template
    html_content = html_template.format(
        url=metadata.get('url', 'Unknown'),
        audit_date=metadata.get('audit_date', 'Unknown'),
        overall_score=summary.get('overall_score', 0),
        grade=summary.get('grade', 'N/A'),
        status=summary.get('status', 'Unknown'),
        strengths_list=strengths_list or "<li>No specific strengths identified</li>",
        weaknesses_list=weaknesses_list or "<li>No specific weaknesses identified</li>",
        quick_wins_content=quick_wins_content or "<p>No quick wins identified</p>",
        category_scores=category_scores or "<p>No category scores available</p>",
        recommendations_content=recommendations_content or "<p>No recommendations available</p>",
        phase_1_content=phase_1_content,
        phase_2_content=phase_2_content,
        phase_3_content=phase_3_content,
        analysis_time=f"{metadata.get('total_analysis_time', 0):.1f}"
    )
    
    # Write HTML file
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    return output_file

def create_csv_export(report_data: Dict, output_file: str = None) -> str:
    """Create a CSV export of key audit findings"""
    if not output_file:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = f"website_audit_data_{timestamp}.csv"
    
    import csv
    
    # Prepare data for CSV
    csv_data = []
    
    # Add summary data
    summary = report_data.get('executive_summary', {})
    csv_data.append(['Summary', 'Overall Score', summary.get('overall_score', 0)])
    csv_data.append(['Summary', 'Grade', summary.get('grade', 'N/A')])
    csv_data.append(['Summary', 'Status', summary.get('status', 'Unknown')])
    
    # Add category scores
    scores = report_data.get('overall_scores', {})
    for category, score in scores.items():
        if category != 'overall':
            csv_data.append(['Category Score', category.replace('_', ' ').title(), f"{score:.1f}"])
    
    # Add recommendations
    recommendations = report_data.get('prioritized_recommendations', [])
    for rec in recommendations:
        csv_data.append([
            'Recommendation',
            rec.get('title', ''),
            rec.get('description', ''),
            rec.get('category', ''),
            rec.get('priority', ''),
            rec.get('impact', ''),
            rec.get('effort', '')
        ])
    
    # Add quick wins
    quick_wins = report_data.get('quick_wins', {}).get('quick_win_suggestions', [])
    for win in quick_wins:
        csv_data.append([
            'Quick Win',
            win.get('category', ''),
            win.get('suggestion', ''),
            win.get('priority', ''),
            win.get('impact', ''),
            win.get('effort', '')
        ])
    
    # Write CSV file
    with open(output_file, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(['Type', 'Category/Title', 'Description/Value', 'Extra1', 'Extra2', 'Extra3', 'Extra4'])
        writer.writerows(csv_data)
    
    return output_file

# FIX: Updated run_cli function to properly handle the scan command and URL
async def run_cli():
    """Run the CLI version"""
    parser = argparse.ArgumentParser(description='Comprehensive Website Design Audit Bot')
    parser.add_argument('command', choices=['scan'], help='Command to execute')
    parser.add_argument('url', help='Website URL to audit')
    parser.add_argument('--output-format', choices=['json', 'html', 'csv', 'all'], 
                       default='all', help='Output format (default: all)')
    parser.add_argument('--output-dir', default='.', help='Output directory (default: current)')
    parser.add_argument('--verbose', '-v', action='store_true', help='Verbose logging')
    
    args = parser.parse_args()
    
    # Set up logging
    if args.verbose:
        logging.basicConfig(level=logging.INFO)
    else:
        logging.basicConfig(level=logging.WARNING)
    
    # Initialize auditor
    auditor = WebsiteAuditor()
    
    try:
        print(f"Starting audit for: {args.url}")
        print("This may take 2-5 minutes depending on the website complexity...")
        
        # Run audit
        report = await auditor.audit_website(args.url)
        
        # Generate outputs
        domain = urlparse(args.url).netloc
        base_filename = f"{domain.replace('.', '_')}"
        
        outputs_created = []
        
        if args.output_format in ['json', 'all']:
            json_file = os.path.join(args.output_dir, f"{base_filename}_audit_design_bot.json")
            # Report is already saved by the audit_website method, no need to save again
            outputs_created.append(json_file)
        
        if args.output_format in ['html', 'all']:
            html_file = os.path.join(args.output_dir, f"{base_filename}_audit_report.html")
            create_html_report(report, html_file)
            outputs_created.append(html_file)
        
        if args.output_format in ['csv', 'all']:
            csv_file = os.path.join(args.output_dir, f"{base_filename}_audit_data.csv")
            create_csv_export(report, csv_file)
            outputs_created.append(csv_file)
        
        print(f"\nFiles created:")
        for output_file in outputs_created:
            print(f"  - {output_file}")
        
        print(f"\nTotal analysis time: {report['audit_metadata']['total_analysis_time']:.1f} seconds")
        
    except Exception as e:
        print(f"Error: {e}")
        return 1
    
    return 0

# Main execution
if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == 'scan':
        # CLI mode
        sys.exit(asyncio.run(run_cli()))
    else:
        # Interactive mode or incorrect usage
        print("Usage: python audit_design_bot.py scan https://example.com")
        print("Optional flags: --output-format [json|html|csv|all] --output-dir [directory] --verbose")
