"""Shared HTTP client factory with conservative defaults."""
import requests
def create_session(user_agent="NEXUS/1.0", timeout=30):
    session = requests.Session()
    session.headers.update({"User-Agent": user_agent})
    session.request_timeout = timeout
    return session
