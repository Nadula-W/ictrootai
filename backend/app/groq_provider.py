"""The sole authorized external inference boundary. No automatic retries."""
import json
import httpx
from .config import settings

MODELS=('openai/gpt-oss-120b','openai/gpt-oss-20b')
ENDPOINT='https://api.groq.com/openai/v1/chat/completions'

class GroqError(ValueError):
    def __init__(self,code,message,status=503,retry_after=0):
        self.code=code;self.status=status;self.retry_after=retry_after
        super().__init__(message)

def configured():return bool(settings.groq_api_key.get_secret_value().strip())

def complete(model,messages,schema,max_tokens):
    if not configured():raise GroqError('groq_key_missing','Add GROQ_API_KEY to backend/.env, then restart the backend. Create your free key at console.groq.com/keys. Keep the key out of chat and browser settings.')
    if model not in MODELS:raise GroqError('groq_model_unavailable','Choose a supported Groq model in Teaching resources.')
    payload={'model':model,'messages':messages,'stream':False,'temperature':0.3,'reasoning_effort':'low','include_reasoning':False,'max_completion_tokens':max(2048,min(4096,max_tokens+1024)),
        'response_format':{'type':'json_schema','json_schema':{'name':'ictroot_question_draft','strict':True,'schema':schema}}}
    try:
        # Fixed HTTPS destination; no browser-supplied URL, redirects, tools,
        # student fields, proxy credentials or provider fallbacks are accepted.
        with httpx.Client(timeout=settings.groq_timeout,trust_env=False,follow_redirects=False) as client:
            response=client.post(ENDPOINT,headers={'Authorization':'Bearer '+settings.groq_api_key.get_secret_value().strip(),'Content-Type':'application/json'},json=payload)
    except httpx.TimeoutException:raise GroqError('groq_timeout','Groq took too long to respond. No drafts were saved. Retry later or use approved bank questions.') from None
    except httpx.HTTPError:raise GroqError('groq_unavailable','Cannot reach Groq. Check the internet connection or try later. Approved bank questions remain available.') from None
    if response.status_code in (401,403):raise GroqError('groq_auth','Groq rejected the API key or model access. Check the private GROQ_API_KEY and account permissions.')
    if response.status_code==429:
        try:delay=max(1,min(86400,int(float(response.headers.get('retry-after','60')))))
        except (ValueError,OverflowError):delay=60
        raise GroqError('groq_rate_limit','Groq usage limit reached. Check your Groq account limits and wait before generating again. No automatic retry was made; saved drafts and approved questions remain available.',429,delay)
    if response.status_code in (400,404,422):raise GroqError('groq_response_rejected','Groq could not complete the requested question format. Try a supported model or manual drafting. No drafts were saved.')
    if response.status_code!=200:raise GroqError('groq_unavailable','Groq is temporarily unavailable. Retry later or use approved bank questions.')
    try:
        result=response.json();choice=result['choices'][0]
        if choice.get('finish_reason')=='length':raise GroqError('generation_incomplete','Groq reached its response limit before finishing. Neither draft was saved. Try a shorter question or retry later.')
        if choice.get('finish_reason')!='stop' or choice['message'].get('refusal'):raise ValueError('Incomplete response')
        raw=choice['message']['content']
        if not isinstance(raw,str) or len(raw)>100000:raise ValueError('Invalid content')
        return json.loads(raw)
    except GroqError:raise
    except (KeyError,IndexError,TypeError,ValueError,AttributeError):raise GroqError('groq_invalid_response','Groq returned an incomplete or invalid question response. Neither draft was saved. Retry later or use manual drafting.') from None
