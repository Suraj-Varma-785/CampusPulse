"""
CampusPulse - Server-Side Google Gemini AI Client
Supports primary & backup API keys with bounded failover,
structured JSON output parsing, and safe degradation when unconfigured.
"""

import json
import urllib.parse
import requests
from django.conf import settings

class GeminiClient:

    @classmethod
    def is_configured(cls) -> bool:
        k_or = getattr(settings, 'OPENROUTER_API_KEY', '').strip()
        k1 = getattr(settings, 'GEMINI_API_KEY', '').strip()
        k2 = getattr(settings, 'GEMINI_API_KEY_BACKUP', '').strip()
        return bool(k_or or k1 or k2)

    @classmethod
    def generate(cls, system_prompt: str, user_prompt: str, options: dict = None) -> dict:
        options = options or {}
        if not cls.is_configured():
            return {
                'success': False,
                'configured': False,
                'content': None,
                'error': 'Gemini API key is not configured.'
            }

        k_or = getattr(settings, 'OPENROUTER_API_KEY', '').strip()
        k1 = getattr(settings, 'GEMINI_API_KEY', '').strip()
        k2 = getattr(settings, 'GEMINI_API_KEY_BACKUP', '').strip()

        keys_to_try = []
        if k1:
            keys_to_try.append(('primary', k1))
        elif k_or:
            keys_to_try.append(('openrouter', k_or))
        if k2 and k2 != k1:
            keys_to_try.append(('backup', k2))

        last_error = 'Unknown error'

        for key_name, api_key in keys_to_try:
            result = cls._execute_http_request(api_key, system_prompt, user_prompt, options)
            if result['success']:
                return {
                    'success': True,
                    'configured': True,
                    'content': result['content'],
                    'error': None,
                    'key_used': key_name
                }

            last_error = result['error']
            http_code = result.get('http_code', 0)

            # Retryable failover criteria: 429, 403, 401, >= 500, or 0
            is_retryable = (http_code in (429, 403, 401) or http_code >= 500 or http_code == 0)
            if not is_retryable:
                break

        return {
            'success': False,
            'configured': True,
            'content': None,
            'error': f"All available AI API keys failed. {last_error}"
        }

    @classmethod
    def _execute_http_request(cls, api_key: str, system_prompt: str, user_prompt: str, options: dict) -> dict:
        api_key = api_key.strip()

        # OpenRouter Endpoint
        if api_key.startswith('sk-or-'):
            model = getattr(settings, 'OPENROUTER_MODEL', 'google/gemini-2.0-flash-001') or 'google/gemini-2.0-flash-001'
            url = "https://openrouter.ai/api/v1/chat/completions"
            messages = []
            if system_prompt:
                messages.append({'role': 'system', 'content': system_prompt})
            messages.append({'role': 'user', 'content': user_prompt})

            payload = {
                'model': model,
                'messages': messages,
                'temperature': options.get('temperature', 0.3),
                'max_tokens': options.get('max_tokens', 2048),
            }
            if options.get('json_mode'):
                payload['response_format'] = {'type': 'json_object'}

            try:
                resp = requests.post(
                    url,
                    json=payload,
                    headers={
                        'Authorization': f'Bearer {api_key}',
                        'Content-Type': 'application/json',
                        'HTTP-Referer': 'https://campuspulse.edu',
                        'X-Title': 'CampusPulse',
                        'User-Agent': 'CampusPulse-Django/1.0'
                    },
                    timeout=14
                )
                if resp.status_code != 200:
                    err_detail = f"HTTP {resp.status_code}"
                    try:
                        err_json = resp.json()
                        if 'error' in err_json:
                            err_detail += f" - {err_json['error'].get('message', err_json['error'])}"
                    except Exception:
                        pass
                    return {
                        'success': False,
                        'http_code': resp.status_code,
                        'error': err_detail
                    }

                data = resp.json()
                choices = data.get('choices', [])
                if not choices or 'message' not in choices[0]:
                    return {
                        'success': False,
                        'http_code': resp.status_code,
                        'error': 'Empty response from OpenRouter.'
                    }
                content = choices[0]['message'].get('content', '')
                return {
                    'success': True,
                    'http_code': 200,
                    'content': content
                }
            except requests.exceptions.RequestException as e:
                return {
                    'success': False,
                    'http_code': 0,
                    'error': f"OpenRouter network error: {str(e)}"
                }

        # Google Generative Language API
        model = getattr(settings, 'GEMINI_MODEL', 'gemini-1.5-flash') or 'gemini-1.5-flash'
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={urllib.parse.quote(api_key)}"

        payload = {
            'contents': [
                {
                    'role': 'user',
                    'parts': [{'text': user_prompt}]
                }
            ],
            'generationConfig': {
                'temperature': options.get('temperature', 0.3),
                'maxOutputTokens': options.get('max_tokens', 2048),
            }
        }

        if system_prompt:
            payload['systemInstruction'] = {
                'parts': [{'text': system_prompt}]
            }

        if options.get('json_mode'):
            payload['generationConfig']['responseMimeType'] = 'application/json'

        try:
            resp = requests.post(
                url,
                json=payload,
                headers={
                    'Content-Type': 'application/json',
                    'User-Agent': 'CampusPulse-Django/1.0'
                },
                timeout=12
            )

            if resp.status_code != 200:
                err_detail = f"HTTP {resp.status_code}"
                try:
                    err_json = resp.json()
                    if 'error' in err_json and 'message' in err_json['error']:
                        err_detail += f" - {err_json['error']['message']}"
                except Exception:
                    pass
                return {
                    'success': False,
                    'http_code': resp.status_code,
                    'error': err_detail
                }

            data = resp.json()
            candidates = data.get('candidates', [])
            if not candidates or 'content' not in candidates[0]:
                return {
                    'success': False,
                    'http_code': resp.status_code,
                    'error': 'Empty or unexpected model response format.'
                }

            parts = candidates[0]['content'].get('parts', [])
            extracted_text = parts[0].get('text', '') if parts else ''

            return {
                'success': True,
                'http_code': 200,
                'content': extracted_text
            }

        except requests.exceptions.RequestException as e:
            return {
                'success': False,
                'http_code': 0,
                'error': f"Connection failure: {str(e)}"
            }

    @classmethod
    def suggest_event_details(cls, idea_prompt: str) -> dict:
        system_prompt = (
            "You are an expert university event coordinator for CampusPulse. Given an event idea, generate structured "
            "JSON with creative, practical details for a campus event. Output ONLY valid JSON matching this schema:\n"
            "{\n"
            '  "title": "Catchy descriptive title",\n'
            '  "summary": "1-2 sentence compelling summary (max 200 chars)",\n'
            '  "description": "Full 2-3 paragraph detailed event description",\n'
            '  "category_slug": "one of: technical, hackathon, cultural, workshop, seminar, sports",\n'
            '  "tags": "comma,separated,tags",\n'
            '  "eligibility": "Who can attend",\n'
            '  "required_materials": "What students should bring",\n'
            '  "suggested_capacity": 60,\n'
            '  "suggested_duration_hours": 3,\n'
            '  "faqs": [\n'
            '    {"question": "...", "answer": "..."},\n'
            '    {"question": "...", "answer": "..."}\n'
            '  ]\n'
            "}"
        )

        res = cls.generate(system_prompt, f"Event Idea: {idea_prompt}", {'json_mode': True, 'temperature': 0.5})
        if not res['success']:
            return res

        try:
            data = json.loads(res['content'])
            return {'success': True, 'suggestion': data}
        except Exception:
            return {'success': False, 'error': 'Failed to parse AI output into structured event fields.'}

    @classmethod
    def answer_event_faq(cls, event: dict, faqs: list, student_question: str) -> dict:
        faq_context = ""
        for i, faq in enumerate(faqs, 1):
            faq_context += f"FAQ #{i}:\nQ: {faq.get('question')}\nA: {faq.get('answer')}\n\n"

        event_context = (
            "EVENT DATA (SOURCE OF TRUTH):\n"
            f"Title: {event.get('title')}\n"
            f"Category: {event.get('category_name')}\n"
            f"Start Time: {event.get('start_time')}\n"
            f"End Time: {event.get('end_time')}\n"
            f"Registration Deadline: {event.get('registration_deadline')}\n"
            f"Venue: {event.get('venue')}\n"
            f"Eligibility: {event.get('eligibility')}\n"
            f"Required Materials: {event.get('required_materials')}\n"
            f"Summary: {event.get('summary')}\n"
            f"Full Description: {event.get('description')}\n\n"
            f"OFFICIAL FAQs:\n{faq_context or 'No custom FAQs posted yet.'}"
        )

        system_prompt = (
            "You are the CampusPulse Event Assistant. Your job is to answer questions from students about this "
            "specific event using ONLY the provided EVENT DATA and OFFICIAL FAQs.\n"
            "RULES:\n"
            "1. Strict Grounding: Use ONLY facts explicitly stated in the source data.\n"
            "2. DO NOT hallucinate, guess, or assume missing details.\n"
            "3. If the answer cannot be verified from the provided text, politely explain: "
            '"I cannot confirm that from the official event details. Please contact the event organizer for clarification."\n'
            "4. Keep answers friendly, concise, and direct (2-4 sentences)."
        )

        user_prompt = f"{event_context}\n\nStudent Question: {student_question}\n\nAssistant Response:"
        res = cls.generate(system_prompt, user_prompt, {'temperature': 0.2})
        if not res['success']:
            return res

        return {'success': True, 'answer': res['content'].strip()}

    @classmethod
    def parse_natural_language_search(cls, nl_query: str, available_categories: list) -> dict:
        cat_slugs = [c['slug'] for c in available_categories]
        cat_list = ", ".join(cat_slugs)

        system_prompt = (
            "You are a search query parser for CampusPulse. Given a student's natural search request, convert it "
            "into structured search filters. Return ONLY a JSON object:\n"
            "{\n"
            f'  "category": "one of [{cat_list}] or null",\n'
            '  "date_filter": "one of: today, this_week, next_week, this_month, all or null",\n'
            '  "keywords": "cleaned text search keywords for title/description matching",\n'
            '  "eligibility_hint": "e.g. 1st year, open, or null"\n'
            "}"
        )

        res = cls.generate(system_prompt, f"Query: {nl_query}", {'json_mode': True, 'temperature': 0.1})
        if not res['success']:
            return res

        try:
            data = json.loads(res['content'])
        except Exception:
            return {
                'success': True,
                'filters': {
                    'category': None,
                    'date_filter': None,
                    'keywords': nl_query.strip()
                }
            }

        validated_category = data.get('category') if data.get('category') in cat_slugs else None
        allowed_date_filters = {'today', 'this_week', 'next_week', 'this_month', 'all'}
        validated_date = data.get('date_filter') if data.get('date_filter') in allowed_date_filters else None
        validated_keywords = (data.get('keywords') or nl_query).strip()[:100]

        return {
            'success': True,
            'filters': {
                'category': validated_category,
                'date_filter': validated_date,
                'keywords': validated_keywords,
                'original': nl_query
            }
        }

    @classmethod
    def polish_retrospective(cls, draft_data: dict) -> dict:
        system_prompt = (
            "You are an executive event analyst for CampusPulse. Polish the manager's post-event retrospective "
            "report draft into cohesive, professional prose. Maintain all factual numeric figures and specific "
            "observations exactly as stated. Output ONLY JSON:\n"
            "{\n"
            '  "overview": "Polished 2-3 paragraph summary",\n'
            '  "outcomes": "Polished key outcomes and metrics",\n'
            '  "what_went_well": "Polished bulleted highlights",\n'
            '  "challenges": "Polished critical challenges encountered",\n'
            '  "lessons_learned": "Polished key takeaways",\n'
            '  "recommendations": "Actionable recommendations for future organizers"\n'
            "}"
        )

        user_prompt = f"Draft Notes:\n{json.dumps(draft_data, indent=2)}"
        res = cls.generate(system_prompt, user_prompt, {'json_mode': True, 'temperature': 0.3})
        if not res['success']:
            return res

        try:
            data = json.loads(res['content'])
            return {'success': True, 'polished': data}
        except Exception:
            return {'success': False, 'error': 'Unable to parse polished retrospective report.'}
