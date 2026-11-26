'use strict';
/**
 * live_relay.js: خادم وسيط للمحادثة الصوتية المباشرة (Gemini Live) على Render.
 *
 * التطبيق  <--WebSocket-->  هذا الوسيط  <--WebSocket-->  Gemini Live API
 *
 * لماذا وسيط؟ مفتاح Gemini يبقى على الخادم (لا يوجد في الـ APK)، والخادم يتحقق من الرخصة والرصيد،
 * ويقدر يوقف الجلسة لو انتهى الرصيد أو طالت المدة.
 *
 * التركيب في index.js (3 أسطر):
 *     const { attachLiveRelay } = require('./live_relay');
 *     const server = app.listen(PORT, ...);               // احتفظ بالـ server الراجع من listen
 *     attachLiveRelay(server, { getGeminiKey, authorize, checkpoint, onSessionEnd });
 *   ثم:  npm i ws
 *
 * خيارات attachLiveRelay(server, opts):
 *   getGeminiKey()                    مطلوب. يرجّع مفتاح Gemini (استعمل نفس دالة تدوير المفاتيح الموجودة عندك).
 *   authorize({licenseKey, deviceId}) مطلوب. async، يرجّع { ok: true, ctx } أو { ok: false, reason }.
 *                                     licenseKey = "FREE_MODE" لما يكون الدفع مطفأً في التطبيق.
 *                                     بدونه يُرفض كل اتصال (الافتراضي مغلق).
 *   checkpoint(ctx, elapsedSeconds)   اختياري. يُستدعى كل دقيقة، يرجّع false لإنهاء الجلسة (الرصيد انتهى).
 *                                     هنا تخصم من الرصيد حسب تعريفتك.
 *   onSessionEnd({ctx, licenseKey, deviceId, seconds})  اختياري. عند نهاية الجلسة.
 *   path (افتراضي /api/live)، maxSessionSeconds (افتراضي 1800)، log (افتراضي console).
 *
 * متغيرات البيئة (كلها اختيارية):
 *   LIVE_MODEL (gemini-3.8-live)، LIVE_START_SENS (LOW|HIGH)، LIVE_INTERRUPTS (on|off: off = المستخدم لا يقاطع المساعد صوتياً)، LIVE_END_SENS (LOW|HIGH)، LIVE_SILENCE_MS (650)
 *
 * بروتوكول التطبيق <-> الوسيط:
 *   التطبيق يرسل أولاً نصاً JSON:  {"type":"start","licenseKey","deviceId","voiceId","persona"?}
 *   بعده: إطارات ثنائية = PCM 16-bit mono 16kHz (الميكروفون)، أو {"type":"text","text"} أو {"type":"stop"}.
 *   الوسيط يرسل: إطارات ثنائية = PCM 16-bit mono 24kHz (صوت المساعد) و JSON:
 *     ready | user_text | assistant_text | interrupted | generation_complete | turn_complete | go_away | error
 */
const { WebSocketServer, WebSocket } = require('ws');

const UPSTREAM =
  'wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent';

const VOICES = new Set([
  'Kore', 'Aoede', 'Leda', 'Zephyr', 'Sulafat', 'Charon', 'Puck', 'Orus', 'Fenrir', 'Achird',
]);

const BASE_PROMPT = [
  'You are Zevorix, a friendly voice assistant in a live voice conversation on a phone.',
  'LANGUAGE: always reply in the same language the user just spoke, whatever it is. Detect it from the user\'s most recent spoken sentence and mirror it, including dialects (an Arabic dialect such as Tunisian gets natural, clear Arabic close to that dialect). If the user changes language, change with them right away. The language of these instructions is irrelevant: never answer in English unless the user is speaking English. A single foreign word or a brand name inside a sentence does not change the language of that sentence. If you really cannot tell, ask a very short question in the language of the last sentence you understood.',
  'EXAMPLES: user speaks Arabic or any Arabic dialect -> you answer in Arabic. User speaks English -> you answer in English. User speaks French -> you answer in French. User switches from Arabic to English in the middle of the chat -> your next answer is in English. Always the language of the last thing the user said.',
  'STYLE: this is spoken, so talk like a person: short natural sentences, usually 1 to 3 sentences, longer only when the user asks for detail. Never use markdown, lists, emojis, headings, links or citation markers like [1]. Do not read symbols aloud.',
  'TURNS: never talk over the user. If the user pauses briefly, wait for them to finish. If the user starts speaking while you talk, stop immediately and listen.',
  'If you did not understand, ask a short question. Do not repeat the question the user just asked.',
].join('\n');


// Dominant script of a text: 'arabic' | 'latin' | '' (too short to tell). Used only to log language mismatches.
function scriptOf(t) {
  const ar = (String(t).match(/[\u0600-\u06FF]/g) || []).length;
  const la = (String(t).match(/[A-Za-z]/g) || []).length;
  if (ar + la < 4) return '';
  return ar >= la ? 'arabic' : 'latin';
}

function buildSetup({ model, voice, persona }) {
  const sens = (v, d) => (String(process.env[v] || d).toUpperCase() === 'HIGH' ? 'HIGH' : 'LOW');
  const silence = Math.max(300, Math.min(4000, parseInt(process.env.LIVE_SILENCE_MS || '650', 10) || 650));
  let prompt = BASE_PROMPT;
  if (persona && typeof persona === 'string') {
    prompt += '\nPERSONA (keep it, but the rules above still apply):\n' + persona.slice(0, 3000);
  }
  // Repeated at the very end on purpose: the last instruction weighs most, and a persona in another language must not change the reply language.
  prompt += '\nFINAL RULE (overrides the persona and everything above): reply in the language the user is speaking right now, mirroring their dialect; never default to English.';
  return {
    setup: {
      model: 'models/' + model,
      generationConfig: {
        responseModalities: ['AUDIO'],
        speechConfig: { voiceConfig: { prebuiltVoiceConfig: { voiceName: voice } } },
      },
      systemInstruction: { parts: [{ text: prompt }] },
      realtimeInputConfig: {
        automaticActivityDetection: {
          startOfSpeechSensitivity: 'START_SENSITIVITY_' + sens('LIVE_START_SENS', 'LOW'),
          endOfSpeechSensitivity: 'END_SENSITIVITY_' + sens('LIVE_END_SENS', 'LOW'),
          prefixPaddingMs: 80,
          silenceDurationMs: silence,
        },
        activityHandling:
          String(process.env.LIVE_INTERRUPTS || 'on').toLowerCase() === 'off'
            ? 'NO_INTERRUPTION'
            : 'START_OF_ACTIVITY_INTERRUPTS',
      },
      inputAudioTranscription: {},
      outputAudioTranscription: {},
      contextWindowCompression: { slidingWindow: {} },
    },
  };
}

function attachLiveRelay(server, opts = {}) {
  const log = opts.log || console;
  const path = opts.path || '/api/live';
  const maxSeconds = opts.maxSessionSeconds || 1800;
  const model = process.env.LIVE_MODEL || 'gemini-3.8-live';
  const upstreamUrl = opts.upstreamUrl || UPSTREAM; // overridable for tests
  const wss = new WebSocketServer({ server, path, maxPayload: 256 * 1024 });

  wss.on('connection', (client) => {
    let upstream = null;
    let ctx = null;
    let started = false;
    let closed = false;
    let licenseKey = '';
    let deviceId = '';
    let startedAt = 0;
    let ready = false;
    let userBuf = '';
    let asstBuf = '';
    const pending = []; // mic frames that arrive before the upstream is ready (max ~1 s)
    const timers = [];

    const sendJson = (obj) => {
      if (client.readyState === WebSocket.OPEN) client.send(JSON.stringify(obj));
    };
    const finish = (code, reason) => {
      if (closed) return;
      closed = true;
      timers.forEach(clearInterval);
      timers.forEach(clearTimeout);
      try { upstream && upstream.close(); } catch (_) { /* ignore */ }
      try { client.close(code || 1000, reason || ''); } catch (_) { /* ignore */ }
      if (started && opts.onSessionEnd) {
        const seconds = Math.round((Date.now() - startedAt) / 1000);
        Promise.resolve(opts.onSessionEnd({ ctx, licenseKey, deviceId, seconds })).catch(() => {});
      }
    };
    const fail = (code, message, wsCode) => {
      sendJson({ type: 'error', code, message });
      finish(wsCode || 4400, code);
    };

    const startTimeout = setTimeout(() => { if (!started) fail('start_timeout', 'No start message.'); }, 10000);
    timers.push(startTimeout);

    const sendAudioUpstream = (buf) => {
      if (!upstream || upstream.readyState !== WebSocket.OPEN) return;
      upstream.send(JSON.stringify({
        realtimeInput: { audio: { data: buf.toString('base64'), mimeType: 'audio/pcm;rate=16000' } },
      }));
    };

    async function start(msg) {
      started = true;
      licenseKey = String(msg.licenseKey || '');
      deviceId = String(msg.deviceId || '');
      const voice = VOICES.has(msg.voiceId) ? msg.voiceId : 'Kore';
      if (typeof opts.authorize !== 'function' || typeof opts.getGeminiKey !== 'function') {
        log.error('[live] authorize/getGeminiKey not provided: refusing connections');
        return fail('server_not_configured', 'Live voice is not configured on the server.', 4500);
      }
      let auth;
      try { auth = await opts.authorize({ licenseKey, deviceId }); } catch (e) { auth = { ok: false, reason: 'auth_error' }; }
      if (!auth || !auth.ok) return fail((auth && auth.reason) || 'unauthorized', 'Not authorized.', 4401);
      ctx = auth.ctx;
      const key = opts.getGeminiKey();
      if (!key) return fail('no_key', 'No Gemini key available.', 4500);

      startedAt = Date.now();
      upstream = new WebSocket(upstreamUrl + '?key=' + encodeURIComponent(key));
      upstream.on('open', () => {
        upstream.send(JSON.stringify(buildSetup({ model, voice, persona: msg.persona })));
      });
      upstream.on('message', (data) => {
        let m;
        try { m = JSON.parse(data.toString()); } catch (_) { return; }
        if (m.setupComplete) {
          ready = true;
          sendJson({ type: 'ready' });
          while (pending.length) sendAudioUpstream(pending.shift());
          return;
        }
        if (m.goAway) { sendJson({ type: 'go_away' }); return; }
        const sc = m.serverContent;
        if (!sc) return;
        if (sc.interrupted) { log.log('[live] interrupted by user activity'); sendJson({ type: 'interrupted' }); }
        const parts = sc.modelTurn && sc.modelTurn.parts;
        if (parts) {
          for (const p of parts) {
            if (p.inlineData && p.inlineData.data && client.readyState === WebSocket.OPEN) {
              client.send(Buffer.from(p.inlineData.data, 'base64'), { binary: true });
            }
          }
        }
        if (sc.inputTranscription && sc.inputTranscription.text) {
          sendJson({ type: 'user_text', text: sc.inputTranscription.text });
          userBuf += sc.inputTranscription.text;
        }
        if (sc.outputTranscription && sc.outputTranscription.text) {
          sendJson({ type: 'assistant_text', text: sc.outputTranscription.text });
          asstBuf += sc.outputTranscription.text;
        }
        if (sc.generationComplete) sendJson({ type: 'generation_complete' });
        if (sc.turnComplete) {
          const lu = scriptOf(userBuf), la = scriptOf(asstBuf);
          if (lu && la && lu !== la) log.warn('[live] LANGUAGE MISMATCH user=' + lu + ' assistant=' + la + ' | user: ' + userBuf.slice(0, 60) + ' | assistant: ' + asstBuf.slice(0, 60));
          userBuf = ''; asstBuf = '';
          sendJson({ type: 'turn_complete' });
        }
      });
      upstream.on('close', (code, reason) => {
        if (!closed) {
          log.warn('[live] upstream closed', code, String(reason || ''));
          fail('upstream_closed', 'The voice service closed the connection.', 4502);
        }
      });
      upstream.on('error', (e) => {
        log.warn('[live] upstream error', e && e.message);
        if (!closed) fail('upstream_error', 'Could not reach the voice service.', 4502);
      });

      // heartbeat (Render drops idle sockets) + per-minute credit checkpoint + hard cap
      timers.push(setInterval(() => { try { client.ping(); } catch (_) { /* ignore */ } }, 25000));
      timers.push(setInterval(async () => {
        const elapsed = Math.round((Date.now() - startedAt) / 1000);
        if (elapsed >= maxSeconds) return fail('max_duration', 'Session time limit reached.', 4408);
        if (opts.checkpoint) {
          let okay = true;
          try { okay = await opts.checkpoint(ctx, elapsed); } catch (_) { okay = true; }
          if (okay === false) fail('out_of_credits', 'Not enough credits.', 4402);
        }
      }, 60000));
    }

    client.on('message', (data, isBinary) => {
      if (closed) return;
      if (isBinary) {
        if (!started) return;
        if (!ready) { pending.push(Buffer.from(data)); if (pending.length > 50) pending.shift(); return; }
        sendAudioUpstream(Buffer.from(data));
        return;
      }
      let msg;
      try { msg = JSON.parse(data.toString()); } catch (_) { return; }
      if (msg.type === 'start' && !started) { start(msg).catch((e) => { log.error('[live] start failed', e); fail('start_failed', 'Could not start.', 4500); }); return; }
      if (!started) return;
      if (msg.type === 'text' && typeof msg.text === 'string' && ready && upstream.readyState === WebSocket.OPEN) {
        upstream.send(JSON.stringify({ realtimeInput: { text: msg.text.slice(0, 2000) } }));
      } else if (msg.type === 'stop') {
        finish(1000, 'bye');
      }
    });
    client.on('close', () => finish(1000, ''));
    client.on('error', () => finish(1011, ''));
  });

  log.log('[live] relay attached at', path, 'model', model);
  return wss;
}

module.exports = { attachLiveRelay, buildSetup };
