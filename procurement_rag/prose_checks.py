"""Narrow surface guards; these do not establish semantic or legal accuracy."""
import re
import unicodedata

DEFINITE_VERDICT = re.compile(
    r'(?:mevzuata|hukuka|kanuna)\s+(?:aykırıdır|uygundur|aykırı\s+bulunmuştur)|'
    r'kamu\s+zararı\s+(?:oluşmuştur|vardır|mevcuttur|doğmuştur|gerçekleşmiştir|tespit\s+edilmiştir)|'
    r'ihlal(?:i)?\s+(?:edilmiştir|kesinleşmiştir|vardır|mevcuttur|söz\s+konusudur|'
    r'tespit\s+edilmiştir|saptanmıştır|gerçekleşmiştir)|'
    r'(?:suç|dolandırıcılık|suistimal)\s+(?:oluşmuştur|oluşturmaktadır|işlenmiştir|kanıtlanmıştır)|suçludur',
    re.I,
)


def definite_verdict(text):
    return bool(DEFINITE_VERDICT.search(text))


def hidden_formatting(text, *, allow_linebreaks=False):
    visible_whitespace = '\t\r\n' if allow_linebreaks else ''
    return any(unicodedata.category(char) in ('Cc', 'Cf') and char not in visible_whitespace for char in text)
