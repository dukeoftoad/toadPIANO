                             
                                                                         
                                                                          
                              
  
                                              
                                                        
                                                   
                                                                      
  
                
                                                                         
                                                                           
                                                            
                                                              
                                                                                

import http from 'node:http';

const PORT = Number(process.env.GATEWAY_PORT || 8090);
const GATEWAY_TOKEN = process.env.GATEWAY_TOKEN || '';
const AGENT_MAX_STEPS = Number(process.env.AGENT_MAX_STEPS || 6);
const TTS_MAX_CHARS = 1024;                                   

let zaiInstance = null;
let sdkConfigured = null;                         
const auditLog = [];                                           

async function getZai() {
  if (zaiInstance) return zaiInstance;
                                                                       
  const mod = await import('z-ai-web-dev-sdk');
  const ZAI = mod.default;
  zaiInstance = await ZAI.create();                                               
  sdkConfigured = true;
  return zaiInstance;
}

function recordAudit(tool, ms, status) {
  auditLog.push({ ts: new Date().toISOString(), tool, ms, status });
  if (auditLog.length > 200) auditLog.shift();
}

function sendJson(res, status, payload) {
  const body = JSON.stringify(payload);
  res.writeHead(status, { 'Content-Type': 'application/json' });
  res.end(body);
}

function readBody(req) {
  return new Promise((resolve, reject) => {
    let raw = '';
    req.on('data', (chunk) => {
      raw += chunk;
      if (raw.length > 25 * 1024 * 1024) reject(new Error('payload too large'));
    });
    req.on('end', () => {
      if (!raw) return resolve({});
      try {
        resolve(JSON.parse(raw));
      } catch {
        reject(new Error('invalid JSON body'));
      }
    });
    req.on('error', reject);
  });
}

                                                                     
                                                     
                                                                     

async function toolChat(body) {
  const zai = await getZai();
  const messages = Array.isArray(body.messages) ? body.messages : [];
  if (messages.length === 0) throw new Error('messages[] is required');
  const full = body.system ? [{ role: 'system', content: String(body.system) }, ...messages] : messages;
  const data = await zai.chat.completions.create({
    messages: full,
    thinking: { type: body.thinking === 'enabled' ? 'enabled' : 'disabled' },
  });
  const text = data?.choices?.[0]?.message?.content ?? '';
  return { text, model: data?.model ?? null, raw: data };
}

async function toolVision(body) {
  const zai = await getZai();
  const messages = Array.isArray(body.messages) ? body.messages : [];
  if (messages.length === 0) throw new Error('messages[] is required (multimodal content items)');
  const data = await zai.chat.completions.createVision({
    model: body.model || 'glm-4.5v',
    messages,
    thinking: { type: body.thinking === 'enabled' ? 'enabled' : 'disabled' },
  });
  return { text: data?.choices?.[0]?.message?.content ?? '', raw: data };
}

async function toolImageGenerate(body) {
  const zai = await getZai();
  if (!body.prompt) throw new Error('prompt is required');
  const data = await zai.images.generations.create({ prompt: String(body.prompt), size: body.size });
  const base64 = data?.data?.[0]?.base64 ?? '';
  return { image_base64: base64 };
}

async function toolImageEdit(body) {
  const zai = await getZai();
  if (!body.prompt || !body.image) throw new Error('prompt and image (base64 or URL) are required');
  const data = await zai.images.generations.edit({ prompt: String(body.prompt), image: body.image, size: body.size });
  const base64 = data?.data?.[0]?.base64 ?? '';
  return { image_base64: base64 };
}

async function toolImageSearch(body) {
  const zai = await getZai();
  if (!body.query) throw new Error('query is required');
  const data = await zai.images.search.create({ query: String(body.query), count: body.count, rank: body.rank });
  return { results: data?.results ?? [], count: data?.count ?? 0 };
}

async function toolTts(body) {
  const zai = await getZai();
  const text = String(body.text ?? body.input ?? '');
  if (!text) throw new Error('text is required');
  if (text.length > TTS_MAX_CHARS) {
    throw new Error(`text exceeds Z.ai TTS limit of ${TTS_MAX_CHARS} characters; split it first`);
  }
  const format = ['wav', 'mp3', 'pcm'].includes(body.format) ? body.format : 'wav';
  const response = await zai.audio.tts.create({
    input: text,
    voice: body.voice || 'tongtong',
    speed: Math.min(2.0, Math.max(0.5, Number(body.speed ?? 1.0))),
    response_format: format,
    stream: false,
  });
  const buf = Buffer.from(new Uint8Array(await response.arrayBuffer()));
  return { audio_base64: buf.toString('base64'), format, bytes: buf.length };
}

async function toolAsr(body) {
  const zai = await getZai();
  if (!body.file_base64 && !body.file) throw new Error('file_base64 (or file) is required');
  const data = await zai.audio.asr.create({
    file_base64: body.file_base64 || undefined,
    file: body.file || undefined,
  });
  return data;                                                    
}

async function toolVideoGenerate(body) {
  const zai = await getZai();
  const data = await zai.video.generations.create({
    prompt: body.prompt,
    image_url: body.image_url,
    quality: body.quality || 'quality',
    with_audio: body.with_audio ?? false,
    fps: body.fps,
    size: body.size,
    duration: body.duration,
  });
  return { task_id: data?.id ?? null, task_status: data?.task_status ?? null, raw: data };
}

async function toolVideoQuery(body) {
  const zai = await getZai();
  if (!body.task_id) throw new Error('task_id is required');
  const data = await zai.async.result.query(String(body.task_id));
  return { task_status: data?.task_status ?? null, video_url: data?.video_result?.[0]?.url ?? data?.video_url ?? null, raw: data };
}

async function toolWebSearch(body) {
  const zai = await getZai();
  if (!body.query) throw new Error('query is required');
  const results = await zai.functions.invoke('web_search', {
    query: String(body.query),
    num: Number(body.num ?? 5),
    recency_days: body.recency_days,
  });
  return { results: results ?? [] };
}

async function toolPageReader(body) {
  const zai = await getZai();
  if (!body.url) throw new Error('url is required');
  const page = await zai.functions.invoke('page_reader', { url: String(body.url) });
  return {
    title: page?.data?.title ?? null,
    url: page?.data?.url ?? body.url,
    html: page?.data?.html ?? '',
    tokens: page?.meta?.usage?.tokens ?? page?.data?.usage?.tokens ?? null,
  };
}

                                                                     
                                                                    
                                                                     
                                                                     

const AGENT_TOOLS = {
  chat: {
    description: 'Answer a question or draft text with the LLM. args: { messages: [{ role, content }], system? }',
    run: toolChat,
  },
  web_search: {
    description: 'Search the web. args: { query, num? }',
    run: toolWebSearch,
  },
  page_reader: {
    description: 'Read one web page and extract its content. args: { url }',
    run: toolPageReader,
  },
  image_generate: {
    description: 'Generate an image from a prompt. args: { prompt, size? }',
    run: toolImageGenerate,
  },
  tts: {
    description: 'Convert text to spoken audio. args: { text, voice?, speed? }',
    run: toolTts,
  },
};

async function toolAgent(body) {
  const goal = String(body.goal ?? '').trim();
  if (!goal) throw new Error('goal is required');
  const maxSteps = Math.min(Number(body.max_steps ?? AGENT_MAX_STEPS), AGENT_MAX_STEPS);

  const toolLines = Object.entries(AGENT_TOOLS)
    .map(([name, spec]) => `- ${name}: ${spec.description}`)
    .join('\n');
  const system = [
    'You are the toadPIANO practice agent. You complete a goal by calling tools, one per step.',
    'Reply ONLY with a single JSON object, no prose around it:',
    '  {"tool": "<name>", "args": {...}}   to run one tool, or',
    '  {"final": "<answer to the goal>"}   when the goal is achieved.',
    `Registered tools:\n${toolLines}`,
    'Use web_search/page_reader when factual research would help; be concise.',
  ].join('\n');

  const steps = [];
  let final = null;
  const transcript = [];

  for (let i = 0; i < maxSteps && final === null; i++) {
    const messages = [
      { role: 'user', content: `Goal: ${goal}${transcript.length ? `\n\nSteps so far (JSON):\n${JSON.stringify(transcript)}` : ''}` },
    ];
    const decisionRaw = await toolChat({ system, messages });
    let decision;
    try {
      decision = JSON.parse(decisionRaw.text.trim().replace(/^```(json)?|```$/g, '').trim());
    } catch {
      final = decisionRaw.text.trim();                                             
      break;
    }
    if (decision.final) {
      final = String(decision.final);
      break;
    }
    const toolName = decision.tool;
    const spec = AGENT_TOOLS[toolName];
    if (!spec) {
      transcript.push({ step: i + 1, tool: toolName, error: `unknown tool '${toolName}'` });
      continue;
    }
    try {
      const result = await spec.run(decision.args || {});
      const summary = typeof result === 'string' ? result : summarizeForAgent(result);
      transcript.push({ step: i + 1, tool: toolName, args: decision.args ?? {}, result: summary });
      steps.push({ step: i + 1, tool: toolName, ok: true });
    } catch (err) {
      transcript.push({ step: i + 1, tool: toolName, error: String(err.message || err) });
      steps.push({ step: i + 1, tool: toolName, ok: false });
    }
  }

  if (final === null) final = 'Agent stopped at the step limit without a final answer.';
  return { goal, final, steps, max_steps: maxSteps };
}

function summarizeForAgent(result) {
                                                                       
  const clone = JSON.parse(JSON.stringify(result ?? {}));
  for (const key of ['image_base64', 'audio_base64', 'raw', 'html']) {
    if (clone && typeof clone === 'object' && key in clone) {
      clone[key] = clone[key] ? `<${key}: omitted>` : clone[key];
    }
  }
  const text = JSON.stringify(clone);
  return text.length > 1500 ? text.slice(0, 1500) + '…' : text;
}

                                                                     

const TOOL_ROUTES = {
  '/v1/chat': toolChat,
  '/v1/vision': toolVision,
  '/v1/images/generate': toolImageGenerate,
  '/v1/images/edit': toolImageEdit,
  '/v1/images/search': toolImageSearch,
  '/v1/audio/tts': toolTts,
  '/v1/audio/asr': toolAsr,
  '/v1/video/generate': toolVideoGenerate,
  '/v1/video/query': toolVideoQuery,
  '/v1/search': toolWebSearch,
  '/v1/reader': toolPageReader,
  '/v1/agent': toolAgent,
};

const TOOL_NAMES = Object.fromEntries(
  Object.entries({
    '/v1/chat': 'chat',
    '/v1/vision': 'vision',
    '/v1/images/generate': 'image_generate',
    '/v1/images/edit': 'image_edit',
    '/v1/images/search': 'image_search',
    '/v1/audio/tts': 'tts',
    '/v1/audio/asr': 'asr',
    '/v1/video/generate': 'video_generate',
    '/v1/video/query': 'video_query',
    '/v1/search': 'web_search',
    '/v1/reader': 'page_reader',
    '/v1/agent': 'agent',
  }).map(([path, name]) => [path, name])
);

async function probeSdk() {
  try {
    await getZai();
    return true;
  } catch {
    zaiInstance = null;                                                  
    return false;
  }
}

const server = http.createServer(async (req, res) => {
  const started = Date.now();
  const urlPath = (req.url || '/').split('?')[0];

  try {
    if (req.method === 'GET' && (urlPath === '/health' || urlPath === '/')) {
      const configured = sdkConfigured ?? (await probeSdk());
      return sendJson(res, 200, {
        ok: true,
        service: 'toadpiano-ai-gateway',
        sdk_configured: configured,
        tools: Object.values(TOOL_NAMES),
        hint: configured ? undefined : 'Provide Z.ai credentials (.z-ai-config with baseUrl+apiKey) — see docs/zai-token-qa.md',
      });
    }

    if (req.method === 'GET' && urlPath === '/v1/audit') {
      return sendJson(res, 200, { ok: true, calls: auditLog.slice(-100) });
    }

    const toolName = TOOL_NAMES[urlPath];
    if (req.method !== 'POST' || !toolName) {
      return sendJson(res, 404, { ok: false, error: `Unknown route ${req.method} ${urlPath}`, routes: Object.keys(TOOL_ROUTES) });
    }

    if (GATEWAY_TOKEN && req.headers.authorization !== `Bearer ${GATEWAY_TOKEN}`) {
      return sendJson(res, 401, { ok: false, error: 'unauthorized' });
    }

    let body;
    try {
      body = await readBody(req);
    } catch (err) {
      return sendJson(res, 400, { ok: false, error: String(err.message || err) });
    }

    try {
      const data = await TOOL_ROUTES[urlPath](body);
      recordAudit(toolName, Date.now() - started, 'ok');
      return sendJson(res, 200, { ok: true, tool: toolName, data });
    } catch (err) {
      const message = String(err.message || err);
      const notConfigured = message.includes('.z-ai-config') || message.includes('Configuration file not found');
      recordAudit(toolName, Date.now() - started, notConfigured ? 'not_configured' : 'error');
      if (notConfigured) {
        return sendJson(res, 503, {
          ok: false,
          error: 'zai_not_configured',
          hint: 'Create a .z-ai-config JSON file ({baseUrl, apiKey}) in the gateway working directory, home directory, or /etc — see docs/zai-token-qa.md',
        });
      }
      return sendJson(res, 502, { ok: false, error: message });
    }
  } catch (err) {
    return sendJson(res, 500, { ok: false, error: String(err.message || err) });
  }
});

server.listen(PORT, () => {
  console.log(`toadPIANO AI Tools Gateway listening on http://127.0.0.1:${PORT}`);
  console.log(`SDK configured: ${sdkConfigured === true ? 'yes' : 'not yet probed (lazy)'}`);
  console.log(`Tools: ${Object.values(TOOL_NAMES).join(', ')}`);
  console.log(`Auth: ${GATEWAY_TOKEN ? 'GATEWAY_TOKEN required' : 'open (set GATEWAY_TOKEN to lock down)'}`);
});
