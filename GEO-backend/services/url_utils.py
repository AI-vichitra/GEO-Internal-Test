import requests


def unwrap_url(redirect_url):
    """Follows the Google redirect wrapper to get the clean destination URL."""
    # If it's not a Google redirect, return it as-is
    if "vertexaisearch.cloud.google.com/grounding-api-redirect" not in redirect_url:
        return redirect_url

    try:
        # Use a quick HEAD request to follow the redirect without downloading the page
        response = requests.head(redirect_url, allow_redirects=True, timeout=5)
        return response.url
    except Exception:
        # If the request fails (e.g., timeout), fallback to the original URL
        return redirect_url
