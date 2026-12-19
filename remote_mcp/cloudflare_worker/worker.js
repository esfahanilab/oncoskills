/**
 * OncoSkills Layer 2 Remote Streamable HTTP MCP Server — Cloudflare Worker ($0/month free tier)
 *
 * Exposes the exact v2026.Q4 Empirical-Bayes router, 17 canonical skill protocols,
 * and 5 Emerging Preview frontiers over MCP Streamable HTTP (`POST /mcp`) with
 * optional Bearer token protection (`env.MCP_AUTH_TOKEN`).
 *
 * Zero clinical row data is ever stored or logged.
 */

import BUNDLE from "./bundle_data.js";

const MODEL = BUNDLE.priors_model;
const NEURAL = BUNDLE.neural_model || null;
const SKILLS = BUNDLE.skills;
const ALL_SKILLS = [...MODEL.core_skills, ...MODEL.transfer_skills];
const EMERGING = BUNDLE.emerging_skills || [];

const CERTAINTY = {
  exploratory: { fn_fp: 1.0, tau: 0.50, abstain: 0.40 },
  translational: { fn_fp: 2.0, tau: 1 / 3, abstain: 0.30 },
  clinical: { fn_fp: 4.0, tau: 0.20, abstain: 0.25 },
};

function sigmoid(z) {
  return 1 / (1 + Math.exp(-Math.max(-40, Math.min(40, z))));
}
function logit(p) {
  const c = Math.max(1e-5, Math.min(1 - 1e-5, p));
  return Math.log(c / (1 - c));
}

function featurizeText(text) {
  const raw = (text || "").match(/[a-zA-Z][a-zA-Z0-9_\-\+]{1,}/g) || [];
  const toks = raw.map(t => t.toLowerCase());
  if (!toks.length) return {};
  const counts = Object.create(null);
  const idf = MODEL.vocab_idf || {};
  for (let i = 0; i < toks.length; i++) {
    if (toks[i] in idf) counts[toks[i]] = (counts[toks[i]] || 0) + 1;
    if (i + 1 < toks.length) {
      const bg = `${toks[i]} ${toks[i + 1]}`;
      if (bg in idf) counts[bg] = (counts[bg] || 0) + 1;
    }
  }
  const vec = Object.create(null);
  let sq = 0;
  for (const t in counts) {
    const v = (1 + Math.log(counts[t])) * idf[t];
    vec[t] = v;
    sq += v * v;
  }
  const norm = Math.sqrt(sq);
  if (norm > 0) for (const t in vec) vec[t] /= norm;
  return vec;
}

function inferSettingProbs(text) {
  const vec = featurizeText(text);
  const sm = MODEL.setting_model;
  const scores = {};
  let maxS = -Infinity;
  for (const cls of sm.classes) {
    const w = sm.weights[cls];
    let s = sm.intercepts[cls];
    for (const t in vec) if (t in w) s += vec[t] * w[t];
    scores[cls] = s;
    if (s > maxS) maxS = s;
  }
  let tot = 0;
  const out = {};
  for (const st of MODEL.settings) {
    out[st] = Math.exp(scores[st] - maxS);
    tot += out[st];
  }
  for (const st of MODEL.settings) out[st] /= (tot || 1);
  return out;
}

function routeStudy(text, csvColumns = [], mode = "clinical", grip = 1.0, explicitSetting = null) {
  const cfg = CERTAINTY[mode] || CERTAINTY.clinical;
  const g = Math.max(0.25, Math.min(2.0, Number(grip) || 1.0));
  const settingProbs = explicitSetting && MODEL.settings.includes(explicitSetting)
    ? Object.fromEntries(MODEL.settings.map(s => [s, s === explicitSetting ? 1.0 : 0.0]))
    : inferSettingProbs(text);
  const inferredSetting = Object.entries(settingProbs).sort((a, b) => b[1] - a[1])[0][0];

  const vec = featurizeText(text);
  const hasText = Boolean((text || "").trim());
  const colsLow = new Set((csvColumns || []).map(c => String(c).trim().toLowerCase()));

  const posteriors = ALL_SKILLS.map(slug => {
    let prior = 0;
    for (const st of MODEL.settings) {
      const stMap = (MODEL.priors_by_setting && MODEL.priors_by_setting[st]) || {};
      const rec = stMap[slug];
      prior += (settingProbs[st] || 0) * (rec ? rec.mean : 0.05);
    }
    prior = Math.max(0.005, Math.min(0.95, prior));

    const tm = (MODEL.skill_text_models && MODEL.skill_text_models[slug]) || { slope: 1.0, llr_offset: 0.0, weights: {} };
    let rawLin = 0;
    for (const t in vec) if (t in tm.weights) rawLin += vec[t] * tm.weights[t];
    const calLlr = hasText ? (tm.llr_offset + tm.slope * rawLin) : 0;
    const pText = sigmoid(logit(prior) + g * calLlr);

    // Lightweight column-header boost if caller supplied csv_columns
    let schemaLlr = 0;
    const schemaEv = [];
    if (colsLow.size > 0) {
      if (slug === "survival-competing-risks-radonc" && (colsLow.has("vital_status_detail") || colsLow.has("os_months"))) {
        schemaLlr += 2.2;
        schemaEv.push("survival/competing-risks columns");
      }
      if (slug === "scrna-integration-annotation" && (colsLow.has("cell_barcode") || colsLow.has("pct_mt") || colsLow.has("donor_id"))) {
        schemaLlr += 2.5;
        schemaEv.push("scRNA-seq cell/donor columns");
      }
      if (slug === "liquid-biopsy-ctdna-mrd" && (colsLow.has("wbc_vaf") || colsLow.has("plasma_vaf") || colsLow.has("tube_type"))) {
        schemaLlr += 2.5;
        schemaEv.push("ctDNA/WBC/preanalytics columns");
      }
    }
    const pFull = sigmoid(logit(prior) + g * (calLlr + schemaLlr));
    return {
      slug,
      tier: (SKILLS[slug] && SKILLS[slug].tier) || "core",
      prior: Number(prior.toFixed(4)),
      posterior_text_only: Number(pText.toFixed(4)),
      posterior: Number(pFull.toFixed(4)),
      active: pFull >= cfg.tau,
      schema_evidence: schemaEv,
    };
  });

  posteriors.sort((a, b) => b.posterior - a.posterior);
  const maxP = posteriors.length ? posteriors[0].posterior : 0;
  const abstained = maxP < cfg.abstain;
  const activeSkills = abstained ? [] : posteriors.filter(p => p.active).map(p => p.slug);

  const emergingMatches = EMERGING.map(e => {
    const low = (text || "").toLowerCase();
    const kwHits = (e.keywords || []).filter(pat => new RegExp(pat, "i").test(low)).length;
    const schHits = (e.schema_tokens || []).filter(tok => colsLow.has(tok));
    let llr = 0;
    if (kwHits >= 1) llr += Math.min(5.2, 2.8 + 1.1 * (kwHits - 1));
    if (schHits.length >= 1) llr += Math.min(4.5, 3.2 + 0.6 * (schHits.length - 1));
    const post = sigmoid(logit(e.prior_mean || 0.04) + llr);
    return {
      slug: e.slug,
      domain: e.domain,
      posterior: Number(post.toFixed(4)),
      active: post >= 0.25 && llr > 0,
    };
  }).sort((a, b) => b.posterior - a.posterior);

  return {
    version: BUNDLE.version,
    inferred_setting: inferredSetting,
    certainty_mode: mode,
    threshold_tau: Number(cfg.tau.toFixed(4)),
    evidence_grip: g,
    in_scope_probability: maxP,
    abstained,
    active_skills: activeSkills,
    posteriors,
    emerging_preview: emergingMatches,
  };
}

function realizeMarkdown(dec, maxSkills = 5, includeEmerging = false) {
  const chosen = dec.posteriors.filter(p => dec.active_skills.includes(p.slug)).slice(0, maxSkills);
  const lines = [
    "---",
    "name: oncoskill-posterior-realization",
    `oncoskills_version: ${BUNDLE.version}`,
    `inferred_setting: ${dec.inferred_setting}`,
    `certainty_mode: ${dec.certainty_mode}`,
    `active_skills: [${chosen.map(s => s.slug).join(", ")}]`,
    "---",
    "",
    "# Posterior OncoSkill Realization",
    "",
    `Inferred setting: \`${dec.inferred_setting}\` | Mode: \`${dec.certainty_mode}\` (tau=${dec.threshold_tau}, grip=${dec.evidence_grip}).`,
    "",
  ];
  for (const sp of chosen) {
    const sk = SKILLS[sp.slug];
    lines.push(`## ${sp.slug} (P=${sp.posterior})`, "", (sk && sk.concise_protocol) || "", "");
  }
  if (includeEmerging) {
    const activeEm = dec.emerging_preview.filter(e => e.active);
    for (const em of activeEm) {
      const spec = EMERGING.find(x => x.slug === em.slug);
      if (spec) lines.push(spec.concise_protocol, "");
    }
  }
  return lines.join("\n");
}

const TOOLS = [
  {
    name: "oncoskills_list_skills",
    description: "List all 17 canonical OncoSkills (14 core + 3 transfers) and 5 Emerging Preview frontiers.",
    inputSchema: { type: "object", properties: { include_emerging: { type: "boolean", default: true } } },
  },
  {
    name: "oncoskills_route_study",
    description: "Run the Empirical-Bayes posterior router on study text and optional CSV column headers (zero row/PHI data).",
    inputSchema: {
      type: "object",
      properties: {
        text: { type: "string", description: "Study title, abstract, or brief." },
        csv_columns: { type: "array", items: { type: "string" }, description: "Optional list of CSV column names (headers only, zero PHI)." },
        certainty_mode: { type: "string", enum: ["exploratory", "translational", "clinical"], default: "clinical" },
        evidence_grip: { type: "number", default: 1.0 },
        setting: { type: "string" },
      },
      required: ["text"],
    },
  },
  {
    name: "oncoskills_realize_bundle",
    description: "Synthesize Core+Transfer and Comprehensive (+Emerging) posterior skill markdown inline.",
    inputSchema: {
      type: "object",
      properties: {
        text: { type: "string" },
        csv_columns: { type: "array", items: { type: "string" } },
        certainty_mode: { type: "string", enum: ["exploratory", "translational", "clinical"], default: "clinical" },
        evidence_grip: { type: "number", default: 1.0 },
        max_skills: { type: "integer", default: 5 },
      },
      required: ["text"],
    },
  },
  {
    name: "oncoskills_get_skill",
    description: "Fetch the concise protocol and metadata for any canonical OncoSkills slug.",
    inputSchema: {
      type: "object",
      properties: { slug: { type: "string" } },
      required: ["slug"],
    },
  },
];

export function handleRpc(msg) {
  const id = msg.id ?? null;
  const method = msg.method || "";
  const params = msg.params || {};
  if (id === null && method.startsWith("notifications/")) return null;

  const ok = result => ({ jsonrpc: "2.0", id, result });
  const err = (code, message) => ({ jsonrpc: "2.0", id, error: { code, message } });

  if (method === "initialize") {
    return ok({
      protocolVersion: params.protocolVersion || "2024-11-05",
      capabilities: { tools: { listChanged: false }, resources: { subscribe: false, listChanged: false } },
      serverInfo: { name: "oncoskills-mcp-remote", version: BUNDLE.version },
    });
  }
  if (method === "ping") return ok({});
  if (method === "tools/list") return ok({ tools: TOOLS });
  if (method === "resources/list") {
    return ok({
      resources: [
        { uri: "oncoskills://catalog", name: "OncoSkills Catalog", mimeType: "application/json" },
        ...ALL_SKILLS.map(slug => ({ uri: `oncoskills://skill/${slug}`, name: slug, mimeType: "text/markdown" })),
      ],
    });
  }
  if (method === "resources/read") {
    const uri = String(params.uri || "");
    if (uri === "oncoskills://catalog") {
      return ok({ contents: [{ uri, mimeType: "application/json", text: JSON.stringify({ version: BUNDLE.version, canonical_skills: ALL_SKILLS, emerging_preview_skills: EMERGING.map(e => e.slug) }, null, 2) }] });
    }
    if (uri.startsWith("oncoskills://skill/")) {
      const slug = uri.slice("oncoskills://skill/".length);
      if (!SKILLS[slug]) return err(-32602, `Unknown skill: ${slug}`);
      return ok({ contents: [{ uri, mimeType: "text/markdown", text: SKILLS[slug].concise_protocol }] });
    }
    return err(-32602, `Unknown resource: ${uri}`);
  }
  if (method === "tools/call") {
    const name = params.name || "";
    const a = params.arguments || {};
    try {
      let data;
      if (name === "oncoskills_list_skills") {
        data = {
          version: BUNDLE.version,
          n_canonical_skills: ALL_SKILLS.length,
          canonical_skills: ALL_SKILLS.map(s => ({ slug: s, tier: SKILLS[s].tier, summary: SKILLS[s].summary })),
          emerging_preview_skills: a.include_emerging === false ? [] : EMERGING.map(e => ({ slug: e.slug, domain: e.domain })),
        };
      } else if (name === "oncoskills_route_study") {
        data = routeStudy(a.text || "", a.csv_columns || [], a.certainty_mode || "clinical", a.evidence_grip ?? 1.0, a.setting || null);
      } else if (name === "oncoskills_realize_bundle") {
        const dec = routeStudy(a.text || "", a.csv_columns || [], a.certainty_mode || "clinical", a.evidence_grip ?? 1.0, a.setting || null);
        data = {
          active_skills: dec.active_skills,
          inferred_setting: dec.inferred_setting,
          core_transfer_md: realizeMarkdown(dec, a.max_skills || 5, false),
          comprehensive_md: realizeMarkdown(dec, a.max_skills || 5, true),
        };
      } else if (name === "oncoskills_get_skill") {
        const sk = SKILLS[a.slug];
        if (!sk) throw new Error(`Unknown skill slug: ${a.slug}`);
        data = sk;
      } else {
        return err(-32602, `Unknown tool: ${name}`);
      }
      return ok({ content: [{ type: "text", text: JSON.stringify(data, null, 2) }], isError: false });
    } catch (e) {
      return ok({ content: [{ type: "text", text: `Error: ${e.message}` }], isError: true });
    }
  }
  return err(-32601, `Method not found: ${method}`);
}

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, Authorization, Mcp-Session-Id",
};

async function handleSemanticLlr(request, env) {
  if (!env || !env.AI) {
    return new Response(
      JSON.stringify({ error: "Workers AI binding `AI` not configured in wrangler.toml." }),
      { status: 501, headers: { "Content-Type": "application/json", ...CORS } }
    );
  }
  const body = await request.json();
  const text = String((body && body.text) || "").trim().slice(0, 3000);
  if (text.length < 8) {
    return new Response(
      JSON.stringify({ in_scope_oncology: false, out_of_scope_reason: "Study description too short.", inferred_setting: "Translational", skills: {} }),
      { headers: { "Content-Type": "application/json", ...CORS } }
    );
  }
  const skillLines = ALL_SKILLS.map(slug => {
    const topic = (NEURAL && NEURAL.skill_models[slug] && NEURAL.skill_models[slug].topic) || (SKILLS[slug] && SKILLS[slug].summary) || slug;
    return `- ${slug}: ${topic}`;
  }).join("\n");
  const systemPrompt =
    "You are a calibrated computational oncology study-design parser. " +
    "Output STRICT JSON only (no markdown fences) matching:\n" +
    '{"in_scope_oncology": true|false, "out_of_scope_reason": "", "inferred_setting": "Clinical"|"Translational"|"Pre-Clinical"|"Basic Science"|"Computational", ' +
    '"skills": {"<slug>": {"status": "present"|"negated"|"absent", "confidence": 0.0-1.0, "quote": "short phrase"}}}\n' +
    "Mark status='negated' when explicitly excluded (e.g. 'NOT a survival study'). Omit absent skills. Set in_scope_oncology=false for non-oncology topics.\n" +
    "Skill slugs:\n" + skillLines;

  const aiResp = await env.AI.run("@cf/meta/llama-3.1-8b-instruct-fast", {
    messages: [
      { role: "system", content: systemPrompt },
      { role: "user", content: text },
    ],
    temperature: 0,
    max_tokens: 700,
  });
  const raw = String((aiResp && (aiResp.response || aiResp.result?.response)) || "{}")
    .replace(/^```json\s*|\s*```$/g, "")
    .trim();
  let parsed;
  try {
    parsed = JSON.parse(raw);
  } catch {
    const m = raw.match(/\{[\s\S]*\}/);
    parsed = m ? JSON.parse(m[0]) : { in_scope_oncology: true, inferred_setting: "Translational", skills: {} };
  }
  return new Response(JSON.stringify(parsed), {
    headers: { "Content-Type": "application/json", "Cache-Control": "no-store", ...CORS },
  });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: CORS });

    if (request.method === "GET" && (url.pathname === "/" || url.pathname === "/health")) {
      return new Response(
        JSON.stringify({
          status: "ok",
          server: "oncoskills-mcp-remote",
          version: BUNDLE.version,
          transport: "streamable-http",
          endpoints: ["/mcp", "/semantic-llr"],
          workers_ai_enabled: Boolean(env && env.AI),
        }),
        { headers: { "Content-Type": "application/json", ...CORS } }
      );
    }

    if (request.method === "POST" && url.pathname === "/semantic-llr") {
      return handleSemanticLlr(request, env);
    }

    if (request.method === "POST" && (url.pathname === "/mcp" || url.pathname === "/")) {
      if (env && env.MCP_AUTH_TOKEN) {
        const auth = request.headers.get("Authorization") || "";
        if (auth !== `Bearer ${env.MCP_AUTH_TOKEN}`) {
          return new Response(JSON.stringify({ error: "Unauthorized" }), { status: 401, headers: { "Content-Type": "application/json", ...CORS } });
        }
      }
      const body = await request.json();
      if (Array.isArray(body)) {
        const out = body.map(handleRpc).filter(Boolean);
        return out.length
          ? new Response(JSON.stringify(out), { headers: { "Content-Type": "application/json", ...CORS } })
          : new Response(null, { status: 202, headers: CORS });
      }
      const resp = handleRpc(body);
      return resp
        ? new Response(JSON.stringify(resp), { headers: { "Content-Type": "application/json", ...CORS } })
        : new Response(null, { status: 202, headers: CORS });
    }

    return new Response(JSON.stringify({ error: "Not found. POST JSON-RPC 2.0 to /mcp." }), {
      status: 404,
      headers: { "Content-Type": "application/json", ...CORS },
    });
  },
};
