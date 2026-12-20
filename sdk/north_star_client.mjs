/**
 * Zero-dependency Node.js (18+) ESM Client SDK for Inference North Star.
 *
 * Uses built-in global `fetch` to drive the Autonomous Heterogeneous Inference
 * Fabric Gateway & Control Plane with zero external packages.
 */

function wrapHeaders(headers) {
  const plain = Object.fromEntries(headers.entries());
  return new Proxy(plain, {
    get(target, prop, receiver) {
      if (typeof prop === "string" && !(prop in target)) {
        return target[prop.toLowerCase()];
      }
      return Reflect.get(target, prop, receiver);
    },
  });
}

export class NorthStarClient {
  /**
   * @param {string} [baseUrl="http://127.0.0.1:8765"]
   */
  constructor(baseUrl = "http://127.0.0.1:8765") {
    this.baseUrl = String(baseUrl).replace(/\/+$/, "");
  }

  async _request(path, { method = "GET", body = undefined, expectJson = true } = {}) {
    const init = { method, headers: {} };
    if (body !== undefined) {
      init.headers["Content-Type"] = "application/json";
      init.body = JSON.stringify(body);
    }
    const res = await fetch(`${this.baseUrl}${path}`, init);
    if (!res.ok) {
      const errText = await res.text();
      throw new Error(`NorthStar HTTP ${res.status} on ${method} ${path}: ${errText}`);
    }
    const data = expectJson ? await res.json() : await res.text();
    return { body: data, headers: wrapHeaders(res.headers) };
  }

  /**
   * GET /api/health
   */
  async health() {
    const { body } = await this._request("/api/health");
    return body;
  }

  /**
   * POST /v1/chat/completions
   * @param {Array<{role: string, content: string}>} messages
   * @param {object} [opts={}]
   * @returns {Promise<{body: any, headers: Record<string, string>}>}
   */
  async chat(messages, opts = {}) {
    const {
      model = "auto",
      sovereign_tier = "global",
      tenant_id = "sdk-default",
      stream = false,
      max_tokens = 256,
      ...rest
    } = opts;
    return this._request("/v1/chat/completions", {
      method: "POST",
      body: {
        model,
        messages,
        sovereign_tier,
        tenant_id,
        stream,
        max_tokens,
        ...rest,
      },
      expectJson: !stream,
    });
  }

  /**
   * POST /api/compile
   * @param {string} [presetKey="kimi-k3-mla"]
   * @param {boolean} [injectDrift=false]
   */
  async compileKernel(presetKey = "kimi-k3-mla", injectDrift = false) {
    const { body } = await this._request("/api/compile", {
      method: "POST",
      body: {
        preset_key: presetKey,
        inject_drift: injectDrift,
        write_receipt: false,
      },
    });
    return body;
  }

  /**
   * POST /api/shadow-audit
   * @param {string} [customerName="NodeSDK-Pilot"]
   * @param {Array<object>|null} [records=null]
   */
  async shadowAudit(customerName = "NodeSDK-Pilot", records = null) {
    const { body } = await this._request("/api/shadow-audit", {
      method: "POST",
      body: {
        customer_name: customerName,
        records,
        write_receipt: false,
      },
    });
    return body;
  }

  /**
   * GET /api/audit-verify
   */
  async auditVerify() {
    const { body } = await this._request("/api/audit-verify");
    return body;
  }

  /**
   * GET /metrics
   * @returns {Promise<string>}
   */
  async metrics() {
    const { body } = await this._request("/metrics", { expectJson: false });
    return body;
  }
}

export default NorthStarClient;
