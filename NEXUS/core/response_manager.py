"""Normalizes provider output before it reaches the presentation layer."""
class ResponseManager:
    @staticmethod
    def normalize(response) -> str:
        if response is None:
            return ""
        if isinstance(response, str):
            return response.strip()
        return str(response).strip()
