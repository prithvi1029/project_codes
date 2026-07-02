import os
import re
import json
import time
import requests
from datetime import datetime
import streamlit as st
from bs4 import BeautifulSoup
from groq import Groq
from dotenv import load_dotenv
from discord_webhook import DiscordWebhook
from urllib.parse import quote_plus, urlparse, parse_qs, unquote
load_dotenv()
GROQ_API_KEY = os.getenv('GROQ_API_KEY', '')
TAVILY_API_KEY = os.getenv('TAVILY_API_KEY', '')
DISCORD_WEBHOOK_URL = os.getenv('DISCORD_WEBHOOK_URL', '')
MEMORY_FILE = 'agent_memory.json'
ACTION_LOG_FILE = 'agent_action_log.json'
client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None

def call_groq(system_prompt, user_prompt, model='llama-3.1-8b-instant', temperature=0.2, max_tokens=1200):
    """Execute call_groq with validated inputs."""
    if not GROQ_API_KEY:
        return 'ERROR: Missing GROQ_API_KEY.'
    try:
        response = client.chat.completions.create(model=model, messages=[{'role': 'system', 'content': system_prompt}, {'role': 'user', 'content': user_prompt}], temperature=temperature, max_tokens=max_tokens)
        return response.choices[0].message.content
    except Exception as e:
        return f'ERROR from Groq: {str(e)}'

def load_json(path):
    """Execute load_json with validated inputs."""
    if not os.path.exists(path):
        return []
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return []

def save_json(path, data):
    """Execute save_json with validated inputs."""
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def load_memory():
    """Execute load_memory with validated inputs."""
    return load_json(MEMORY_FILE)

def save_memory(memory):
    """Execute save_memory with validated inputs."""
    save_json(MEMORY_FILE, memory)

def clear_memory():
    """Execute clear_memory with validated inputs."""
    save_memory([])

def load_action_log():
    """Execute load_action_log with validated inputs."""
    return load_json(ACTION_LOG_FILE)

def save_action_log(log):
    """Execute save_action_log with validated inputs."""
    save_json(ACTION_LOG_FILE, log)

def clear_action_log():
    """Execute clear_action_log with validated inputs."""
    save_action_log([])

def extract_urls(results):
    """Execute extract_urls with validated inputs."""
    return list(set([r.get('url', '') for r in results if r.get('url')]))

def extract_average_score(text):
    """Execute extract_average_score with validated inputs."""
    match = re.search('Average Score[^0-9]*(10|[1-9](?:\\.\\d+)?)', text, re.IGNORECASE)
    if match:
        return float(match.group(1))
    nums = re.findall('\\b(10|[1-9](?:\\.\\d+)?)\\b', text)
    if nums:
        return float(nums[-1])
    return 8.0

def build_memory_context(memory, max_items=5):
    """Execute build_memory_context with validated inputs."""
    if not memory:
        return 'No previous memory available.'
    recent = memory[-max_items:]
    context = []
    for (i, item) in enumerate(recent, 1):
        context.append(f"\n[MEMORY {i}]\nTimestamp: {item.get('timestamp')}\nGoal: {item.get('goal')}\nAverage Score: {item.get('average_score')}\nAction Taken: {item.get('action_taken', 'None')}\nEvidence URLs: {item.get('evidence_urls')}\nSummary: {item.get('summary', '')[:600]}\n")
    return '\n'.join(context)

def summarize_for_memory(final_output):
    """Execute summarize_for_memory with validated inputs."""
    return final_output[:1200]

def save_run_to_memory(goal, results, final_output, evaluation, action_taken):
    """Execute save_run_to_memory with validated inputs."""
    memory = load_memory()
    memory.append({'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'goal': goal, 'evidence_urls': extract_urls(results), 'average_score': extract_average_score(evaluation), 'action_taken': action_taken, 'summary': summarize_for_memory(final_output)})
    memory = memory[-30:]
    save_memory(memory)

def log_action(goal, action, reason, discord_status, urls):
    """Execute log_action with validated inputs."""
    log = load_action_log()
    log.append({'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'goal': goal, 'action': action, 'reason': reason, 'discord_status': discord_status, 'urls': urls})
    log = log[-50:]
    save_action_log(log)

def normalize_url(url):
    """Execute normalize_url with validated inputs."""
    if not url:
        return ''
    url = str(url).strip()
    if 'duckduckgo.com/l/?uddg=' in url:
        try:
            parsed = urlparse(url)
            qs = parse_qs(parsed.query)
            if 'uddg' in qs:
                return unquote(qs['uddg'][0])
        except Exception:
            return url
    if url.startswith('//'):
        return 'https:' + url
    return url

def tavily_search(query, max_results=2):
    """Execute tavily_search with validated inputs."""
    if not TAVILY_API_KEY:
        return []
    try:
        payload = {'api_key': TAVILY_API_KEY, 'query': query, 'search_depth': 'basic', 'max_results': max_results, 'include_answer': False, 'include_raw_content': False}
        response = requests.post('https://api.tavily.com/search', json=payload, timeout=20)
        if response.status_code != 200:
            return []
        data = response.json()
        results = []
        for item in data.get('results', [])[:max_results]:
            results.append({'title': str(item.get('title', ''))[:140], 'url': item.get('url', ''), 'snippet': str(item.get('content', ''))[:420], 'query': query, 'source_engine': 'Tavily'})
        return results
    except Exception:
        return []

def duckduckgo_search(query, max_results=2):
    """Execute duckduckgo_search with validated inputs."""
    search_urls = [f'https://html.duckduckgo.com/html/?q={quote_plus(query)}', f'https://lite.duckduckgo.com/lite/?q={quote_plus(query)}']
    headers = {'User-Agent': 'Mozilla/5.0'}
    results = []
    for search_url in search_urls:
        try:
            response = requests.get(search_url, headers=headers, timeout=15)
            soup = BeautifulSoup(response.text, 'html.parser')
            for item in soup.select('.result')[:max_results]:
                title_tag = item.select_one('.result__a')
                snippet_tag = item.select_one('.result__snippet')
                title = title_tag.get_text(' ', strip=True) if title_tag else ''
                url = normalize_url(title_tag.get('href')) if title_tag else ''
                snippet = snippet_tag.get_text(' ', strip=True) if snippet_tag else ''
                if title or url or snippet:
                    results.append({'title': title[:140], 'url': url, 'snippet': snippet[:420], 'query': query, 'source_engine': 'DuckDuckGo'})
            if results:
                return results[:max_results]
        except Exception:
            continue
    return []

def demo_fallback_evidence(goal):
    """Execute demo_fallback_evidence with validated inputs."""
    return [{'title': 'Nimble Documentation', 'url': 'https://docs.nimbleway.com/home', 'snippet': 'Nimble provides web data extraction and search infrastructure for real-time structured web knowledge.', 'query': goal, 'source_engine': 'Demo Fallback Evidence'}, {'title': 'ClickHouse Documentation', 'url': 'https://clickhouse.com/docs', 'snippet': 'ClickHouse is a high-performance analytics database suitable for large event streams and monitoring logs.', 'query': goal, 'source_engine': 'Demo Fallback Evidence'}, {'title': 'Datadog Documentation', 'url': 'https://docs.datadoghq.com/', 'snippet': 'Datadog provides logs, monitoring, observability, alerting, and dashboards for production systems.', 'query': goal, 'source_engine': 'Demo Fallback Evidence'}, {'title': 'Luminai', 'url': 'https://www.luminai.com/', 'snippet': 'Luminai focuses on AI-powered workflow automation for operational and enterprise processes.', 'query': goal, 'source_engine': 'Demo Fallback Evidence'}]

def multi_search(goal, search_provider='Tavily', max_results=2):
    """Execute multi_search with validated inputs."""
    queries = [f'{goal} hospital operations AI patient flow command center', f'{goal} healthcare workflow automation staff scheduling AI', f'{goal} hospital bed management patient throughput AI', f'{goal} healthcare operations AI startup market pain points']
    all_results = []
    for query in queries:
        if search_provider == 'Tavily':
            results = tavily_search(query, max_results=max_results)
            if not results:
                results = duckduckgo_search(query, max_results=max_results)
        else:
            results = duckduckgo_search(query, max_results=max_results)
            if not results:
                results = tavily_search(query, max_results=max_results)
        all_results.extend(results)
        time.sleep(0.05)
    unique = {}
    for r in all_results:
        key = r.get('url') or r.get('title')
        if key and key not in unique:
            unique[key] = r
    final_results = list(unique.values())[:8]
    if not final_results:
        final_results = demo_fallback_evidence(goal)
    return (queries, final_results)

def build_evidence_context(results, max_items=8, max_snippet_chars=260):
    """Execute build_evidence_context with validated inputs."""
    if not results:
        return 'NO WEB RESULTS FOUND.'
    evidence = []
    for (i, r) in enumerate(results[:max_items], 1):
        evidence.append(f"\n[EVIDENCE {i}]\nTitle: {str(r.get('title', ''))[:140]}\nURL: {str(r.get('url', ''))[:240]}\nSnippet: {str(r.get('snippet', ''))[:max_snippet_chars]}\n")
    return '\n'.join(evidence)

def post_to_discord(message):
    """Execute post_to_discord with validated inputs."""
    if not DISCORD_WEBHOOK_URL:
        return 'Discord webhook not configured.'
    try:
        webhook = DiscordWebhook(url=DISCORD_WEBHOOK_URL, content=message[:1900])
        response = webhook.execute()
        return f'Posted to Discord. Status code: {response.status_code}'
    except Exception as e:
        return f'Discord posting failed: {str(e)}'

def winning_agent(goal, results, memory_context='No memory used.'):
    """Execute winning_agent with validated inputs."""
    evidence_context = build_evidence_context(results)
    system_prompt = '\nYou are AutoBid Arena AI, a hackathon-winning autonomous multi-agent system.\n\nYou simulate:\nPlanner Agent, Market Research Agent, Opportunity Extraction Agent,\nEvidence Validator Agent, Game-Theory Strategy Agent, Risk Analyst Agent,\nAction Policy Agent, Memory Agent, QA Checker Agent, and Final Demo Writer Agent.\n\nMISSION:\nFind the best AI healthcare OPERATIONS startup opportunity.\n\nPrioritize:\n- hospital operations\n- patient flow\n- staff scheduling\n- bed management\n- documentation/admin automation\n- workflow automation\n- operational bottleneck prediction\n- healthcare command centers\n\nMEMORY USAGE:\nCompare current evidence with memory.\nMention new, repeated, stronger, or weaker opportunities.\n\nACTION POLICY:\nRecommend one action:\n- ALERT_NOW: strong opportunity, publish immediately\n- WATCHLIST: promising but needs more evidence\n- IGNORE: weak/redundant opportunity\n- RESEARCH_MORE: evidence is insufficient\n\nSTRICT RULES:\n- Use only provided evidence and memory.\n- Use exact source URLs from evidence.\n- Do not invent statistics.\n- If evidence is limited, say "Evidence is limited".\n\nGAME-THEORY SCORING:\nScore 1-10:\nMarket Pain, Feasibility, Evidence Strength, Novelty, Demo Fit, Competitive Advantage, Autonomy Fit.\n\nPayoff =\n0.20*MarketPain +\n0.15*Feasibility +\n0.20*EvidenceStrength +\n0.15*Novelty +\n0.15*DemoFit +\n0.10*CompetitiveAdvantage +\n0.05*AutonomyFit\n\nReturn exactly:\n\n# Executive Summary\n# Memory-Aware Insight\n# Winning Product Concept\n# Top 3 Evidence-Grounded Opportunities\n# Game-Theory Payoff Ranking\n# Action Decision\nReturn:\nAction:\nReason:\nConfidence:\n# Why This Wins the Hackathon\n# MVP Build Plan\nInclude live monitoring, evidence extraction, memory comparison, scoring, and Discord/Slack alerting.\n# 3-Minute Demo Script\n# QA / Hallucination Check\n# Self-Evaluation\n# Discord-Ready Summary\nUnder 700 characters.\n'
    user_prompt = f'\nUser Goal:\n{goal}\n\nMemory:\n{memory_context}\n\nCurrent Web Evidence:\n{evidence_context}\n'
    return call_groq(system_prompt, user_prompt, temperature=0.2, max_tokens=1500)

def parse_action(final_output):
    """Execute parse_action with validated inputs."""
    text = final_output.upper()
    if 'ALERT_NOW' in text:
        return 'ALERT_NOW'
    if 'WATCHLIST' in text:
        return 'WATCHLIST'
    if 'RESEARCH_MORE' in text:
        return 'RESEARCH_MORE'
    if 'IGNORE' in text:
        return 'IGNORE'
    return 'WATCHLIST'

def should_publish_action(action, action_mode_publish):
    """Execute should_publish_action with validated inputs."""
    if not action_mode_publish:
        return False
    return action in ['ALERT_NOW', 'WATCHLIST', 'RESEARCH_MORE']

def build_action_message(goal, action, final_output, urls):
    """Execute build_action_message with validated inputs."""
    return f"\n🚨 **AutoBid Arena AI Autonomous Action**\n\n**Goal:** {goal}\n**Action:** {action}\n**Time:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n**Top Evidence URLs:**\n{chr(10).join(urls[:3])}\n\n**Agent Summary:**\n{final_output[:1200]}\n\n✅ This message was posted automatically by the agent after monitoring, scoring, memory comparison, and action decision.\n"

def evaluate_output(goal, results, final_output, memory_enabled=False):
    """Execute evaluate_output with validated inputs."""
    unique_urls = len(set([r.get('url') for r in results if r.get('url')]))
    total_results = len(results)
    system_prompt = '\nEvaluate the agent from 1 to 10:\nRelevance, Evidence Grounding, Completeness, Actionability,\nNovelty, Demo Quality, Autonomy, Strategic Reasoning, Memory Use, Web Action.\n\nReward:\n- exact source URLs\n- healthcare operations focus\n- game-theory ranking\n- memory comparison\n- autonomous action decision\n- Discord/Slack alerting action\n\nReturn concise:\n# Score Table\n# Average Score\n# Strengths\n# Weaknesses\n# Improvements\n'
    user_prompt = f'\nGoal:\n{goal}\n\nMemory Enabled:\n{memory_enabled}\n\nTotal Results:\n{total_results}\n\nUnique URLs:\n{unique_urls}\n\nFinal Output:\n{final_output[:2600]}\n'
    return call_groq(system_prompt, user_prompt, temperature=0.2, max_tokens=850)

def contains_bad_sources(text):
    """Execute contains_bad_sources with validated inputs."""
    patterns = ['Source URL:\\s*1\\b', 'Source URL:\\s*2\\b', 'Source URL:\\s*3\\b', 'Source:\\s*1\\b', 'URL:\\s*1\\b', 'URL:\\s*2\\b', 'URL:\\s*3\\b']
    return any((re.search(p, text, re.IGNORECASE) for p in patterns))

def refine_if_needed(goal, results, final_output, evaluation, memory_context):
    """Execute refine_if_needed with validated inputs."""
    avg = extract_average_score(evaluation)
    bad_sources = contains_bad_sources(final_output)
    if avg >= 8.2 and (not bad_sources):
        return (final_output, evaluation, False)
    evidence_context = build_evidence_context(results, max_items=6, max_snippet_chars=220)
    system_prompt = '\nImprove output:\n- Add explicit Action Decision with ALERT_NOW, WATCHLIST, RESEARCH_MORE, or IGNORE.\n- Strengthen autonomous workflow: monitor, reason, rank, remember, alert.\n- Use exact source URLs.\n- Remove unsupported claims.\n- Keep concise.\n'
    user_prompt = f'\nGoal:\n{goal}\n\nMemory:\n{memory_context}\n\nEvidence:\n{evidence_context}\n\nCurrent Output:\n{final_output[:2400]}\n\nEvaluation:\n{evaluation[:900]}\n'
    refined = call_groq(system_prompt, user_prompt, temperature=0.2, max_tokens=1300)
    new_eval = evaluate_output(goal, results, refined, memory_enabled=True)
    return (refined, new_eval, True)

def run_agent(goal, search_provider='Tavily', max_results=2, auto_refine=True, memory_enabled=True, action_publish=False):
    """Execute run_agent with validated inputs."""
    memory = load_memory() if memory_enabled else []
    memory_context = build_memory_context(memory) if memory_enabled else 'Memory disabled.'
    (search_queries, results) = multi_search(goal, search_provider, max_results)
    final_output = winning_agent(goal, results, memory_context)
    evaluation = evaluate_output(goal, results, final_output, memory_enabled=memory_enabled)
    refined = False
    if auto_refine:
        (final_output, evaluation, refined) = refine_if_needed(goal=goal, results=results, final_output=final_output, evaluation=evaluation, memory_context=memory_context)
    action = parse_action(final_output)
    urls = extract_urls(results)
    discord_status = 'No action publishing requested.'
    if should_publish_action(action, action_publish):
        action_message = build_action_message(goal, action, final_output, urls)
        discord_status = post_to_discord(action_message)
    if memory_enabled:
        save_run_to_memory(goal, results, final_output, evaluation, action_taken=action)
    log_action(goal=goal, action=action, reason='Parsed from Action Decision section.', discord_status=discord_status, urls=urls)
    discord_message = f'\n🚀 **AutoBid Arena AI**\n\n**Goal:** {goal}\n**Autonomous Action:** {action}\n\n{final_output}\n\n📊 **Evaluation**\n{evaluation}\n\n✅ **Workflow**\nTavily/DuckDuckGo Search → Evidence Validator → Game-Theory Scorer → Memory Agent → Action Policy Agent → Discord Publisher\n'
    return {'search_queries': search_queries, 'results': results, 'final_output': final_output, 'evaluation': evaluation, 'refined': refined, 'discord_message': discord_message, 'memory': load_memory(), 'memory_context': memory_context, 'action': action, 'discord_status': discord_status, 'action_log': load_action_log()}

def run_continuous_monitoring(goal, search_provider, max_results, auto_refine, memory_enabled, action_publish, cycles, interval_seconds):
    """Execute run_continuous_monitoring with validated inputs."""
    cycle_outputs = []
    for i in range(cycles):
        output = run_agent(goal=goal, search_provider=search_provider, max_results=max_results, auto_refine=auto_refine, memory_enabled=memory_enabled, action_publish=action_publish)
        cycle_outputs.append({'cycle': i + 1, 'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'action': output['action'], 'discord_status': output['discord_status'], 'evaluation': output['evaluation'], 'urls': extract_urls(output['results']), 'final_output': output['final_output'][:1200]})
        if i < cycles - 1:
            time.sleep(interval_seconds)
    return cycle_outputs
st.set_page_config(page_title='AutoBid Arena AI', page_icon='🚀', layout='wide')
st.title('🚀 AutoBid Arena AI')
st.subheader('Continuous-Action Memory-Augmented Web Agent')
st.markdown('\n**Search. Reason. Rank. Remember. Act. Publish.**\n\nThis version adds a continuous action layer:\n- repeated monitoring cycles\n- action policy decision\n- automatic Discord alerting\n- action logs\n- memory comparison across runs\n')
with st.sidebar:
    st.header('⚙️ Agent Settings')
    default_provider = 'Tavily' if TAVILY_API_KEY else 'DuckDuckGo'
    search_provider = st.radio('Search Provider', ['Tavily', 'DuckDuckGo'], index=0 if default_provider == 'Tavily' else 1)
    max_results = st.slider('Results per search query', min_value=1, max_value=3, value=2, step=1)
    auto_refine = st.checkbox('Auto-refine output quality', value=True)
    memory_enabled = st.checkbox('Enable Memory', value=True)
    show_memory = st.checkbox('Show Memory', value=False)
    st.markdown('### ⚡ Continuous Action')
    action_publish = st.checkbox('Allow autonomous Discord actions', value=False)
    continuous_mode = st.checkbox('Enable Continuous Monitoring Mode', value=False)
    cycles = st.slider('Monitoring cycles', 1, 5, 2)
    interval_seconds = st.slider('Seconds between cycles', 5, 60, 10)
    if st.button('Clear Memory'):
        clear_memory()
        st.success('Memory cleared.')
    if st.button('Clear Action Log'):
        clear_action_log()
        st.success('Action log cleared.')
    st.markdown('---')
    if TAVILY_API_KEY:
        st.success('Tavily key detected.')
    else:
        st.warning('No Tavily key found. DuckDuckGo + fallback evidence will be used.')
goal = st.text_input('Enter your autonomous agent goal:', value='Find AI healthcare operations command-center startup opportunities for hospital workflow, patient flow, and staff scheduling')
run_button = st.button('🚀 Run AutoBid Arena AI', type='primary')
if show_memory:
    st.subheader('🧠 Agent Memory')
    memory = load_memory()
    if memory:
        st.json(memory)
    else:
        st.info('No memory stored yet.')
if run_button:
    if not GROQ_API_KEY:
        st.error('Missing GROQ_API_KEY.')
    elif continuous_mode:
        with st.spinner('Running continuous autonomous monitoring...'):
            cycle_outputs = run_continuous_monitoring(goal=goal, search_provider=search_provider, max_results=max_results, auto_refine=auto_refine, memory_enabled=memory_enabled, action_publish=action_publish, cycles=cycles, interval_seconds=interval_seconds)
        st.success('Continuous monitoring completed.')
        st.subheader('⚡ Continuous Action Results')
        st.json(cycle_outputs)
        st.subheader('📜 Full Action Log')
        st.json(load_action_log())
    else:
        with st.spinner('Running single autonomous action cycle...'):
            output = run_agent(goal=goal, search_provider=search_provider, max_results=max_results, auto_refine=auto_refine, memory_enabled=memory_enabled, action_publish=action_publish)
        st.success('Agent completed successfully.')
        if output['refined']:
            st.info('Agent refined the output to improve hackathon quality.')
        st.info(f"Autonomous Action Decision: {output['action']}")
        st.info(f"Discord Action Status: {output['discord_status']}")
        (tab1, tab2, tab3, tab4, tab5, tab6, tab7) = st.tabs(['Search Queries', 'Web Evidence', 'Memory', 'Action Decision', 'Final Output', 'Evaluation', 'Action Log'])
        with tab1:
            st.subheader('Search Queries Used')
            for q in output['search_queries']:
                st.write(f'- {q}')
        with tab2:
            st.subheader('Collected Web Evidence')
            for (i, r) in enumerate(output['results'], 1):
                st.markdown(f"### Evidence {i}: {r.get('title')}")
                st.write(r.get('snippet'))
                st.caption(f"Search Query: {r.get('query')}")
                st.caption(f"Search Engine: {r.get('source_engine')}")
                st.caption(f"URL: {r.get('url')}")
        with tab3:
            st.subheader('Memory Used in This Run')
            st.markdown(output['memory_context'])
            st.subheader('Updated Memory Store')
            st.json(output['memory'])
        with tab4:
            st.subheader('Autonomous Action Decision')
            st.markdown(f"### Action: `{output['action']}`")
            st.markdown(f"**Discord Status:** {output['discord_status']}")
            st.markdown('\nAction meanings:\n- `ALERT_NOW`: publish immediately\n- `WATCHLIST`: monitor and publish watch alert\n- `RESEARCH_MORE`: publish research-needed alert\n- `IGNORE`: no external action\n')
        with tab5:
            st.subheader('Final Hackathon Output')
            st.markdown(output['final_output'])
        with tab6:
            st.subheader('Agent Performance Evaluation')
            st.markdown(output['evaluation'])
        with tab7:
            st.subheader('Action Log')
            st.json(output['action_log'])
