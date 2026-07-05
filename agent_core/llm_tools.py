import os, json, requests
GROQ_CHAT_URL = 'https://api.groq.com/openai/v1/chat/completions'
TAVILY_SEARCH_URL = 'https://api.tavily.com/search'

def has_groq_key():
    """Execute has_groq_key with validated inputs."""
    return bool(os.environ.get('GROQ_API_KEY'))

def has_tavily_key():
    """Execute has_tavily_key with validated inputs."""
    return bool(os.environ.get('TAVILY_API_KEY'))

def groq_chat(prompt, model='llama-3.1-8b-instant', temperature=0.2, max_tokens=800):
    """Execute groq_chat with validated inputs."""
    api_key = os.environ.get('GROQ_API_KEY')
    if not api_key:
        return {'ok': False, 'provider': 'groq', 'error': 'GROQ_API_KEY is not set.', 'content': ''}
    payload = {'model': model, 'temperature': temperature, 'max_tokens': max_tokens, 'messages': [{'role': 'system', 'content': 'You are a careful software engineering refactoring advisor. Give safe, test-gated, behavior-preserving recommendations. Do not output secrets. Do not suggest destructive changes.'}, {'role': 'user', 'content': prompt}]}
    try:
        r = requests.post(GROQ_CHAT_URL, headers={'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'}, json=payload, timeout=45)
        data = r.json()
        if r.status_code >= 400:
            return {'ok': False, 'provider': 'groq', 'status_code': r.status_code, 'error': data, 'content': ''}
        return {'ok': True, 'provider': 'groq', 'model': model, 'content': data['choices'][0]['message']['content'], 'raw': data}
    except Exception as exc:
        return {'ok': False, 'provider': 'groq', 'error': str(exc), 'content': ''}

def tavily_search(query, max_results=5):
    """Execute tavily_search with validated inputs."""
    api_key = os.environ.get('TAVILY_API_KEY')
    if not api_key:
        return {'ok': False, 'provider': 'tavily', 'error': 'TAVILY_API_KEY is not set.', 'results': []}
    try:
        r = requests.post(TAVILY_SEARCH_URL, json={'api_key': api_key, 'query': query, 'search_depth': 'basic', 'include_answer': True, 'include_raw_content': False, 'max_results': max_results}, timeout=45)
        data = r.json()
        if r.status_code >= 400:
            return {'ok': False, 'provider': 'tavily', 'status_code': r.status_code, 'error': data, 'results': []}
        return {'ok': True, 'provider': 'tavily', 'answer': data.get('answer', ''), 'results': data.get('results', []), 'raw': data}
    except Exception as exc:
        return {'ok': False, 'provider': 'tavily', 'error': str(exc), 'results': []}

def build_llm_refactoring_prompt(summary, top_issues, clone_count, tavily_context=''):
    """Execute build_llm_refactoring_prompt with validated inputs."""
    issue_lines = [f"- {i.get('issue_type')} in {i.get('file_path')}::{i.get('function_name')} risk={i.get('risk_score')} recommendation={i.get('recommendation')}" for i in top_issues[:15]]
    return f'Analyze this code-quality state and recommend safe refactoring actions.\n\nRepository summary:\n{json.dumps(summary, indent=2)}\n\nClone count:\n{clone_count}\n\nTop issues:\n{chr(10).join(issue_lines)}\n\nExternal/literature context:\n{tavily_context}\n\nReturn:\n1. Highest priority risks\n2. Recommended safe refactorings\n3. What should be avoided\n4. Testing strategy\n5. Expected metric improvements\n'
