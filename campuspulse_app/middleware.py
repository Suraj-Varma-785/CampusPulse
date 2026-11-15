"""
CampusPulse Custom Middlewares
"""

class CsrfHeaderMiddleware:
    """
    Ensures 'X-CSRF-Token' header sent by client JavaScript
    is mapped to Django's expected 'HTTP_X_CSRFTOKEN' key.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if 'HTTP_X_CSRF_TOKEN' in request.META and 'HTTP_X_CSRFTOKEN' not in request.META:
            request.META['HTTP_X_CSRFTOKEN'] = request.META['HTTP_X_CSRF_TOKEN']
        return self.get_response(request)
