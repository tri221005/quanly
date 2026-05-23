import sys

try:
    import google.generativeai as gai
    print("google.generativeai:", gai.__version__)
except Exception as e:
    print('No google.generativeai:', e)

try:
    from google import genai
    print("google-genai:", genai.__version__)
except Exception as e:
    print('No google-genai:', e)
