"""Local Ollama and explicitly free EVREN only; credentials are never serialized."""
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import time

import httpx

from .protocol import Verdict, messages


class ProviderError(RuntimeError):
    pass


@dataclass(frozen=True)
class Settings:
    provider: str
    model: str
    key_file: str | None = None
    max_output_tokens: int = 700
    timeout: float = 120.

    def public(self):
        return {'provider': self.provider, 'model': self.model,
                'max_output_tokens': self.max_output_tokens, 'temperature': 0,
                'thinking': False, 'seed': 2209, 'context_tokens_local': 16384, 'free_only': True,
                'timeout_seconds': self.timeout, 'parallel_requests': 4 if self.provider == 'evren' else 1}


class Client:
    def __init__(self, settings, transport=None):
        if settings.provider not in ['ollama', 'evren'] or not settings.model or settings.model == 'auto':
            raise ValueError('Choose an explicit Ollama or EVREN model')
        if not 100 <= settings.max_output_tokens <= 4000:
            raise ValueError('Output token bound must be between100 and4000')
        self.settings = settings
        self.base = 'http://127.0.0.1:11434' if settings.provider == 'ollama' else 'https://evren-llmapi.ssyz.org.tr'
        headers = {}
        if settings.provider == 'evren':
            if not settings.key_file:
                raise ProviderError('EVREN key file is required')
            key = Path(settings.key_file).read_text(encoding='utf-8-sig').strip()
            if not key or any(c.isspace() for c in key):
                raise ProviderError('Invalid key file format')
            headers = {'X-API-Key': key}
        self.http = httpx.Client(base_url=self.base, headers=headers, timeout=settings.timeout,
                                 follow_redirects=False, transport=transport)

    def close(self):
        self.http.close()

    def request(self, method, path, **kwargs):
        try:
            response = self.http.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            raise ProviderError(type(exc).__name__) from None
        if response.status_code != 200:
            # Never copy a server error body: it can contain credentials or account details.
            raise ProviderError(f'HTTP_{response.status_code}')
        if len(response.content) > 2_000_000:
            raise ProviderError('Response exceeded size limit')
        try:
            return response.json()
        except ValueError:
            raise ProviderError('Invalid provider JSON') from None

    def verify_free(self):
        if self.settings.provider == 'ollama':
            data = self.request('GET', '/api/tags')
            matches = [m for m in data['models'] if m['name'] == self.settings.model]
            if len(matches) != 1 or not matches[0].get('digest'):
                raise ProviderError('Requested local model is not installed')
            return {'provider': 'ollama', 'model': self.settings.model,
                    'model_digest': matches[0]['digest'], 'price': 0, 'local': True}
        terms = self.request('GET', '/v1/terms/status')
        if terms.get('accepted') is not True:
            raise ProviderError('EVREN_TERMS_NOT_ACCEPTED')
        data = self.request('GET', '/v1/models')
        models = [m for m in data.get('data', []) if m['id'] == self.settings.model]
        if len(models) != 1:
            raise ProviderError('Requested EVREN model is unavailable')
        if models[0].get('task') not in ('chat', 'vision_chat'):
            raise ProviderError('Requested EVREN model does not support chat')
        price = models[0].get('pricing') or {}
        for key in ['prompt_token_price', 'completion_token_price']:
            try:
                zero = float(price[key]) == 0.
            except (KeyError, TypeError, ValueError):
                zero = False
            if not zero:
                raise ProviderError('EVREN model is not verified free')
        until = price.get('free_until')
        if until and str(until)[:10] < datetime.now(timezone.utc).date().isoformat():
            raise ProviderError('EVREN free period has expired')
        return {'provider': 'evren', 'model': self.settings.model, 'pricing': price, 'local': False}

    def infer(self, payload):
        settings = self.settings
        body = {'model': settings.model, 'messages': messages(payload), 'stream': False}
        if settings.provider == 'ollama':
            body.update(format=Verdict.model_json_schema(), think=False,
                        options={'temperature': 0, 'seed': 2209, 'num_ctx': 16384,
                                 'num_predict': settings.max_output_tokens})
            path = '/api/chat'
        else:
            # Gateway documents max_tokens; no paid model fallback or auto routing.
            body.update(temperature=0, max_tokens=settings.max_output_tokens,
                        response_format={'type': 'json_object'}, thinking=False, seed=2209)
            path = '/v1/chat/completions'
        started = time.monotonic()
        data = self.request('POST', path, json=body)
        if settings.provider == 'ollama':
            if data.get('done') is not True or data.get('done_reason') == 'length':
                raise ProviderError('Incomplete local generation')
            text = data['message']['content']
            usage = {'input_tokens': data.get('prompt_eval_count'), 'output_tokens': data.get('eval_count')}
        else:
            choice = data['choices'][0]
            if choice.get('finish_reason') != 'stop':
                raise ProviderError('Incomplete EVREN generation')
            text = choice['message']['content']
            usage = data.get('usage') or {}
        if not isinstance(text, str):
            raise ProviderError('Provider returned no textual answer')
        return {'text': text, 'usage': usage, 'elapsed_seconds': round(time.monotonic()-started, 3),
                'returned_model': data.get('model'), 'system_fingerprint': data.get('system_fingerprint')}
