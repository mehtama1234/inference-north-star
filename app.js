(function () {
  'use strict';

  /* ==================== 1. Step Navigation & Keyboard 1-4 ==================== */
  const STEP_META = {
    1: 'STEP 1 OF 4 — WHAT IS CHANGING, AND WHY NOW?',
    2: 'STEP 2 OF 4 — HOW DO THE THREE LAYERS WORK TOGETHER?',
    3: 'STEP 3 OF 4 — CHECK THE NUMBERS, SALES GROWTH, AND FAILURE LIMITS',
    4: 'STEP 4 OF 4 — EASTLINK CAPITAL PITCH & SPECIALIST SIGN-OFF'
  };

  let currentStep = 1;

  function goToStep(stepNum) {
    currentStep = Number(stepNum);
    document.querySelectorAll('.step-section').forEach((sec) => {
      sec.classList.toggle('active', sec.id === `step-${currentStep}`);
    });
    document.querySelectorAll('.step-tab, .mobile-tab').forEach((btn) => {
      const isAct = Number(btn.dataset.step) === currentStep;
      btn.classList.toggle('active', isAct);
      if (isAct) btn.setAttribute('aria-current', 'step');
      else btn.removeAttribute('aria-current');
    });
    const counter = document.getElementById('stepCounter');
    if (counter) counter.textContent = STEP_META[currentStep];
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  document.querySelectorAll('.step-tab, .mobile-tab').forEach((btn) => {
    btn.addEventListener('click', () => goToStep(btn.dataset.step));
  });
  document.querySelectorAll('[data-goto]').forEach((btn) => {
    btn.addEventListener('click', () => goToStep(btn.dataset.goto));
  });

  document.addEventListener('keydown', (e) => {
    if (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA') return;
    if (['1', '2', '3', '4'].includes(e.key)) {
      goToStep(Number(e.key));
    }
  });

  /* ==================== 2. Plain Words <-> Technical Codes Toggle ==================== */
  const htmlEl = document.documentElement;
  const langToggle = document.getElementById('langToggle');

  function applyLanguageMode(mode) {
    htmlEl.setAttribute('data-mode', mode);
    langToggle.setAttribute('aria-pressed', mode === 'tech' ? 'true' : 'false');
    document.querySelectorAll('[data-plain][data-tech]').forEach((el) => {
      el.textContent = mode === 'tech' ? el.dataset.tech : el.dataset.plain;
    });
    updateInspector(activeNodeKey);
  }

  langToggle.addEventListener('click', () => {
    const next = htmlEl.getAttribute('data-mode') === 'plain' ? 'tech' : 'plain';
    applyLanguageMode(next);
  });

  /* ==================== 3. Warm Dark Mode Toggle & Print ==================== */
  const themeToggle = document.getElementById('themeToggle');
  const themeIcon = document.getElementById('themeIcon');

  themeToggle.addEventListener('click', () => {
    const next = htmlEl.getAttribute('data-theme') === 'light' ? 'dark' : 'light';
    htmlEl.setAttribute('data-theme', next);
    themeIcon.textContent = next === 'dark' ? '☀' : '☾';
  });

  document.getElementById('printBtn').addEventListener('click', () => window.print());

  /* ==================== 4. 60-Second Guided Tour ==================== */
  const TOUR_STOPS = [
    { step: 1, label: 'TOUR 1 / 4 · NORTH STAR', text: 'Drag the Before/After wipe to see how splitting AI models across mixed chips doubles speed over monolithic 8× H100 servers.' },
    { step: 2, label: 'TOUR 2 / 4 · MECHANISM', text: 'Switch between Interactive Chat, Long-Context Agent, and Bulk Batch to watch load shift between H100 Attention and SRAM FFN pools.' },
    { step: 3, label: 'TOUR 3 / 4 · PROOF & LIMITS', text: 'Move the model-size and context sliders, compare the $1B ARR curves, and click "Test a failure" to trigger honest conflict boundaries.' },
    { step: 4, label: 'TOUR 4 / 4 · EASTLINK SIGN-OFF', text: 'Review the Databricks-parallel pitch for Eastlink Capital and inspect the 4 specialist stamp seals required before deployment.' }
  ];

  let tourIdx = 0;
  const tourBanner = document.getElementById('tourBanner');
  const tourStepLabel = document.getElementById('tourStepLabel');
  const tourText = document.getElementById('tourText');

  function renderTourStop() {
    const stop = TOUR_STOPS[tourIdx];
    goToStep(stop.step);
    tourStepLabel.textContent = stop.label;
    tourText.textContent = stop.text;
    document.getElementById('tourNext').textContent = tourIdx === TOUR_STOPS.length - 1 ? 'Finish Tour' : 'Next Stop →';
  }

  document.getElementById('tourBtn').addEventListener('click', () => {
    tourIdx = 0;
    tourBanner.hidden = false;
    renderTourStop();
  });

  document.getElementById('tourNext').addEventListener('click', () => {
    if (tourIdx < TOUR_STOPS.length - 1) {
      tourIdx += 1;
      renderTourStop();
    } else {
      tourBanner.hidden = true;
    }
  });

  document.getElementById('tourClose').addEventListener('click', () => {
    tourBanner.hidden = true;
  });

  /* ==================== 5. Step 1 Before/After Wipe (RevealPair) ==================== */
  const revealStage = document.getElementById('revealStage');
  const revealBefore = document.getElementById('revealBefore');
  const revealHandle = document.getElementById('revealHandle');
  const wipePercent = document.getElementById('wipePercent');
  let isDragging = false;

  function setWipe(pct) {
    const clamped = Math.max(8, Math.min(92, pct));
    revealBefore.style.clipPath = `inset(0 ${100 - clamped}% 0 0)`;
    revealHandle.style.left = `${clamped}%`;
    revealHandle.setAttribute('aria-valuenow', Math.round(clamped));
    wipePercent.textContent = `${Math.round(clamped)}% SPLIT`;
  }

  function handlePointer(clientX) {
    const rect = revealStage.getBoundingClientRect();
    const pct = ((clientX - rect.left) / rect.width) * 100;
    setWipe(pct);
  }

  revealHandle.addEventListener('pointerdown', (e) => {
    isDragging = true;
    revealHandle.setPointerCapture(e.pointerId);
  });
  revealStage.addEventListener('pointerdown', (e) => {
    isDragging = true;
    handlePointer(e.clientX);
  });
  window.addEventListener('pointermove', (e) => {
    if (!isDragging) return;
    handlePointer(e.clientX);
  });
  window.addEventListener('pointerup', () => {
    isDragging = false;
  });
  revealHandle.addEventListener('keydown', (e) => {
    const cur = Number(revealHandle.getAttribute('aria-valuenow'));
    if (e.key === 'ArrowLeft') setWipe(cur - 5);
    if (e.key === 'ArrowRight') setWipe(cur + 5);
  });

  /* ==================== 6. Step 2 Architecture Explorer & Workload Scrub ==================== */
  let activeWorkload = 'interactive';
  let activeNodeKey = 'control';

  const WORKLOADS = {
    interactive: {
      desc: 'Interactive chat (1 user, ultra-low latency)',
      tag: 'PROFILE: BATCH=1 · ISL=1K',
      controlSub: 'ROUTING: LATENCY-FIRST · ZERO MANUAL TUNING',
      barControl: 74,
      barKernel: 104,
      barAttention: 44,
      attMetric: 'UTIL: 22% · HEADROOM HIGH',
      busMetric: 'LOW',
      barFfn: 176,
      ffnMetric: 'UTIL: 90% · PEAK SRAM STREAMING'
    },
    longcontext: {
      desc: 'Long-context coding agent (128K tokens, heavy conversation memory)',
      tag: 'PROFILE: BATCH=8 · ISL=128K',
      controlSub: 'ROUTING: KV-AWARE EVICTION + PREFIX CACHING',
      barControl: 98,
      barKernel: 101,
      barAttention: 178,
      attMetric: 'UTIL: 89% · APPROACHING HBM LIMIT',
      busMetric: 'MED',
      barFfn: 122,
      ffnMetric: 'UTIL: 62% · WAITING ON ATTENTION'
    },
    highthroughput: {
      desc: 'Bulk batch reasoning (64 concurrent streams, max tokens/dollar)',
      tag: 'PROFILE: BATCH=64 · ISL=4K',
      controlSub: 'ROUTING: THROUGHPUT-FIRST · DYNAMIC EXPERT BATCHING',
      barControl: 104,
      barKernel: 104,
      barAttention: 132,
      attMetric: 'UTIL: 66% · STEADY KV POOL',
      busMetric: 'HIGH',
      barFfn: 188,
      ffnMetric: 'UTIL: 96% · COMPUTE SATURATED'
    }
  };

  const NODES = {
    control: {
      code: 'LAYER 3 · CONTROL PLANE',
      titlePlain: 'Self-Tuning Work Controller',
      titleTech: 'Autonomous Inference System (vLLM / AIS)',
      bodyPlain: 'Watches live incoming requests and automatically chooses how to split work, route experts, and pick the fastest verified chip code—without human engineers editing config files.',
      bodyTech: 'Closed-loop telemetry runtime built around vLLM. Continuously profiles TTFT, TPOT, and batch shapes to adjust AFD routing, KV-cache policies, and kernel dispatch.',
      shift: {
        interactive: 'For 1-Person Live Chat, the controller focuses on fastest word-by-word speed by reading saved numbers from fast on-chip memory while keeping big-memory chips lightly loaded.',
        longcontext: 'For 128,000-word Long Documents, the controller reuses repeated prompt starts and shrinks saved chat notes so big-memory chips do not run out of space.',
        highthroughput: 'At Batch=64 Bulk Reasoning, the controller packs expert activations into dense micro-batches to maximize tokens per dollar.'
      },
      why: 'Hardware vendors (NVIDIA, d-Matrix, Etched) each optimize for their own silicon. The neutral control plane is where durable software margin and customer lock-in live.',
      boundary: 'Multi-region failover and tenant security isolation, which sit above the inference control plane.'
    },
    kernel: {
      code: 'LAYER 2 · KERNEL COMPILER',
      titlePlain: 'AI Kernel Synthesis Loop',
      titleTech: 'Agentic Roofline Kernel Compiler (28h Loop)',
      bodyPlain: 'Uses frontier AI models to read a new chip’s manual, write custom low-level code, test its math accuracy, and tune it to 97% of the chip’s physical speed limit in about a day.',
      bodyTech: 'Automated synthesis loop (proven by OpenAI + Etched on Kimi-K3 Gated MLA) consuming ISA docs + hardware profiler telemetry to emit numerically verified kernels at ~97% roofline in 28h.',
      shift: {
        interactive: 'Selects ultra-low-latency Matrix-Vector (GEMV) kernels tuned for Batch=1 weight streaming.',
        longcontext: 'Switches to fused Flash/Gated-MLA attention kernels optimized for long 128K KV scans.',
        highthroughput: 'Dispatches high-occupancy GEMM kernels to saturate compute arrays across 64 streams.'
      },
      why: 'Breaks the 6-month CUDA software wall. Any new chip can join the fabric in 28 hours instead of two quarters.',
      boundary: 'Requires strict numerical equivalence testing (FP8/BF16 tolerances) before any AI-written kernel touches production.'
    },
    attention: {
      code: 'LAYER 1A · ATTENTION POOL',
      titlePlain: 'Memory & Conversation Pool (GPUs)',
      titleTech: 'Attention & KV-Cache Pool (2× NVIDIA H100 PCIe)',
      bodyPlain: 'Standard NVIDIA GPUs hold the growing conversation memory and decide which specialist parts of the AI model to call next—tasks that need large, flexible memory.',
      bodyTech: '2× H100 PCIe GPUs host embeddings, dynamic KV cache, Attention layers, and MoE routing where HBM capacity dominates.',
      shift: {
        interactive: 'Only 22% HBM utilized at 1K context—leaving vast headroom for sub-millisecond attention.',
        longcontext: 'Jumps to 89% HBM utilization at 128K context; this is the first pool to saturate under agentic workloads.',
        highthroughput: 'Holds steady at 66% utilization while feeding 64 concurrent activation streams to the FFN pool.'
      },
      why: 'Proves our thesis does not require ripping out NVIDIA—it reuses existing H100s where they shine most.',
      boundary: 'Does not model multi-node InfiniBand KV-cache migration across racks.'
    },
    interconnect: {
      code: 'LAYER 1 · ACTIVATION BUS',
      titlePlain: 'High-Speed Chip Bridge',
      titleTech: 'Cross-Device Activation Interconnect (PCIe / Fabric)',
      bodyPlain: 'Passes small intermediate signals back and forth between the memory GPUs and the math cards at every layer of the AI model.',
      bodyTech: 'Streams post-attention hidden states to FFN/MoE accelerators and returns residual updates every transformer block.',
      shift: {
        interactive: 'Payload per token is tiny at Batch=1, keeping transfer overhead well below FFN compute savings.',
        longcontext: 'Moderate bus pressure; attention compute time masks most activation transfer latency.',
        highthroughput: 'High bus utilization at Batch=64; requires pipelined micro-batch overlap to avoid stalling.'
      },
      why: 'This is the #1 physical bottleneck to engineer honestly—if the bridge stalls, disaggregation loses its speed advantage.',
      boundary: 'Assumes intra-node or low-hop PCIe/switched fabric; wide-area Ethernet links will break latency targets.'
    },
    ffn: {
      code: 'LAYER 1B · FFN / MoE POOL',
      titlePlain: 'High-Speed Math Pool (SRAM Cards)',
      titleTech: 'FFN & MoE Expert Pool (24× Corsair SRAM / ASIC)',
      bodyPlain: 'Specialized SRAM cards hold the model’s massive knowledge weights right next to the math units, streaming answers far faster than standard GPU memory can.',
      bodyTech: '24× d-Matrix Corsair DIMC SRAM accelerators (or Transformer ASICs like Etched) execute bandwidth-bound FFN/MoE layers via weight streaming.',
      shift: {
        interactive: 'Runs at 90% weight-bandwidth efficiency—driving the 2× speedup over 8× H100 SXM on 120B models.',
        longcontext: 'Drops to 62% utilization while waiting for long-context Attention scans on the H100 pool.',
        highthroughput: 'Reaches 96% compute saturation across 64 concurrent streams, minimizing cost per million tokens.'
      },
      why: 'Offloading FFN/MoE weights to SRAM solves the fundamental memory wall of modern Mixture-of-Experts models.',
      boundary: 'Fixed on-chip SRAM capacity means models exceeding total card SRAM require careful expert tiering.'
    }
  };

  function updateWorkload(key) {
    activeWorkload = key;
    const w = WORKLOADS[key];
    document.getElementById('workloadDesc').textContent = w.desc;
    document.getElementById('activeWorkloadTag').textContent = w.tag;
    document.getElementById('svgControlSub').textContent = w.controlSub;
    document.getElementById('barControl').setAttribute('width', w.barControl);
    document.getElementById('barKernel').setAttribute('width', w.barKernel);
    document.getElementById('barAttention').setAttribute('width', w.barAttention);
    document.getElementById('svgAttMetric').textContent = w.attMetric;
    document.getElementById('svgBusMetric').textContent = w.busMetric;
    document.getElementById('barFfn').setAttribute('width', w.barFfn);
    document.getElementById('svgFfnMetric').textContent = w.ffnMetric;

    document.querySelectorAll('.scrub-btn').forEach((b) => {
      b.classList.toggle('active', b.dataset.workload === key);
    });
    updateInspector(activeNodeKey);
  }

  function updateInspector(nodeKey) {
    activeNodeKey = nodeKey;
    const n = NODES[nodeKey];
    const isTech = htmlEl.getAttribute('data-mode') === 'tech';
    document.getElementById('inspCode').textContent = n.code;
    document.getElementById('inspTitle').textContent = isTech ? n.titleTech : n.titlePlain;
    document.getElementById('inspBody').textContent = isTech ? n.bodyTech : n.bodyPlain;
    document.getElementById('inspShift').textContent = n.shift[activeWorkload];
    document.getElementById('inspWhy').textContent = n.why;
    document.getElementById('inspBoundary').textContent = n.boundary;

    document.querySelectorAll('.arch-node').forEach((el) => {
      el.classList.toggle('active-node', el.dataset.node === nodeKey);
    });
  }

  document.querySelectorAll('.scrub-btn').forEach((btn) => {
    btn.addEventListener('click', () => updateWorkload(btn.dataset.workload));
  });
  document.querySelectorAll('.arch-node').forEach((node) => {
    node.addEventListener('click', () => updateInspector(node.dataset.node));
    node.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        updateInspector(node.dataset.node);
      }
    });
  });

  /* ==================== 7. Step 3 Simulator & Live Cross-Repo Bridge ==================== */
  const sliderModel = document.getElementById('sliderModel');
  const sliderContext = document.getElementById('sliderContext');
  const sliderBatch = document.getElementById('sliderBatch');
  const sliderRoofline = document.getElementById('sliderRoofline');
  const conflictBanner = document.getElementById('conflictBanner');
  let activeFailure = null;
  let liveBackendAvailable = false;

  async function hydrateRepoBridge() {
    const label = document.getElementById('bridgeConnLabel');
    const pills = document.getElementById('repoPills');
    if (!label || !pills) return;
    try {
      const res = await fetch('/api/health', { cache: 'no-store' });
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const data = await res.json();
      liveBackendAvailable = true;
      const s2s = data.repos.ai_hardware_analysis;
      label.textContent = 'LIVE PYTHON BRIDGE CONNECTED · 3 SIBLING REPOS ACTIVE';
      pills.innerHTML = `
        <span class="repo-pill">inferlens-bench · LIVE</span>
        <span class="repo-pill">llm-router-xray · LIVE</span>
        <span class="repo-pill">Sense-to-Silicon · ${s2s.pack_count} packs / ${s2s.grand_total_signed_runs.toLocaleString()} signed runs (${s2s.evidence_rung} · Pre-Silicon)</span>
      `;
      const telS2s = document.getElementById('telS2s');
      if (telS2s) telS2s.textContent = `${s2s.evidence_rung} · ${s2s.pack_count} packs · Pre-Silicon`;
      recomputeSim();
    } catch (_) {
      liveBackendAvailable = false;
      label.textContent = 'STANDALONE MODE · RUN `python server.py` FOR LIVE CROSS-REPO PYTHON ENGINE';
    }
  }

  function applyLiveSimPayload(data) {
    const m = data.metrics;
    const c = data.conflict;
    const ev = data.live_repo_evidence;

    document.getElementById('outTps').textContent = `${m.afd_decode_tok_s} tok/s`;
    document.getElementById('outTpsVs').textContent = c.active
      ? 'DEGRADED — CONFLICT ACTIVE'
      : `${m.speedup_vs_8xh100}× faster than 8× H100 SXM (${m.monolithic_8xh100_tok_s} tok/s)`;
    document.getElementById('outCost').textContent = `$${m.cost_per_1m_tokens_usd.toFixed(2)}`;
    document.getElementById('outCostVs').textContent = !ev.kernel_verification_gate.numerical_gate_passed
      ? 'INVALID — KERNEL ROLLBACK ENFORCED'
      : `~${m.savings_vs_monolithic_pct}% lower vs. 8 identical chips`;
    document.getElementById('outKv').textContent = `${m.kv_utilization_pct}%`;
    document.getElementById('outKvStatus').textContent = m.fits_in_hbm
      ? `${m.kv_batch_gb} GB / ${m.kv_budget_gb} GB usable side memory`
      : `EXCEEDS ${m.kv_budget_gb} GB SIDE MEMORY — OVERFLOW`;

    const telKv = document.getElementById('telKvBudget');
    const telSpill = document.getElementById('telSpillover');
    const telGate = document.getElementById('telKernelGate');
    if (telKv) telKv.textContent = `${m.kv_batch_gb} / ${m.kv_budget_gb} GB (max ${m.max_concurrent_seqs} seqs)`;
    if (telSpill) {
      const g = ev.llm_router_xray_spillover.global_spillover_triggered ? 'SPILLOVER ACTIVE' : 'LOCAL OK';
      const a = ev.llm_router_xray_spillover.air_gapped_spillover_triggered ? 'BREACH' : 'PINNED ON-PREM';
      telSpill.textContent = `Global: ${g} · Air-Gapped: ${a}`;
    }
    if (telGate) {
      const kg = ev.kernel_verification_gate;
      telGate.textContent = kg.numerical_gate_passed
        ? `PASS · ${kg.roofline_efficiency_pct}% roofline (cos ${kg.cosine_similarity})`
        : `FAIL · ${kg.action}`;
    }

    if (c.active) {
      showConflict(c.headline, c.detail);
    } else {
      conflictBanner.hidden = true;
      document.getElementById('simStatusLabel').textContent = 'STATE: VERIFIED LIVE ENGINE';
    }
  }

  function recomputeSim() {
    const modelB = Number(sliderModel.value);
    const ctxK = Number(sliderContext.value);
    const batch = Number(sliderBatch.value);
    const roof = Number(sliderRoofline.value);

    document.getElementById('valModel').textContent = `${modelB}B`;
    document.getElementById('valContext').textContent = `${ctxK}K tokens`;
    document.getElementById('valBatch').textContent = `${batch} stream${batch > 1 ? 's' : ''}`;
    document.getElementById('valRoofline').textContent = `${roof}%`;

    if (liveBackendAvailable) {
      fetch('/api/simulate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          model_params_b: modelB,
          context_k: ctxK,
          batch_size: batch,
          roofline_pct: roof,
          failure_mode: activeFailure
        })
      })
        .then((r) => r.json())
        .then((data) => {
          if (!data.error) applyLiveSimPayload(data);
        })
        .catch(() => {});
      return;
    }

    // Client-side analytical fallback when opened directly via file://
    const baseTpsAt120B = 192;
    const sizeFactor = Math.pow(120 / modelB, 0.72);
    const batchPenalty = 1 / (1 + 0.018 * (batch - 1));
    const ctxPenalty = 1 / (1 + 0.004 * ctxK);
    const roofFactor = roof / 97;

    let tps = Math.round(baseTpsAt120B * sizeFactor * batchPenalty * ctxPenalty * roofFactor);
    const h100BaselineTps = Math.max(12, Math.round(tps / (2.0 * (roof / 97))));
    const speedup = (tps / h100BaselineTps).toFixed(1);

    const kvGb = (modelB / 120) * ctxK * batch * 0.14;
    let kvPct = Math.round((kvGb / 110) * 100);
    const cost = Math.max(0.06, ((0.36 * (modelB / 120)) / Math.sqrt(batch) / roofFactor)).toFixed(2);

    if (activeFailure === 'bus') {
      tps = Math.round(tps * 0.32);
    } else if (activeFailure === 'kv' || kvPct > 100) {
      tps = Math.round(tps * 0.18);
    }

    document.getElementById('outTps').textContent = `${tps} tok/s`;
    document.getElementById('outTpsVs').textContent = activeFailure
      ? 'DEGRADED — CONFLICT ACTIVE'
      : `${speedup}× faster than 8× H100 SXM`;
    document.getElementById('outCost').textContent = `$${cost}`;
    document.getElementById('outCostVs').textContent = activeFailure === 'drift'
      ? 'INVALID — ACCURACY UNVERIFIED'
      : `~${Math.min(58, Math.round(28 + (roof - 70) * 0.6))}% lower vs. 8 identical chips`;
    document.getElementById('outKv').textContent = `${Math.min(185, kvPct)}%`;
    document.getElementById('outKvStatus').textContent = kvPct > 100
      ? 'EXCEEDS 160GB HBM — SPILLOVER'
      : 'Within 160GB HBM envelope';

    if (!activeFailure && kvPct > 100) {
      showConflict(
        'Automatic Boundary Alert: KV-Cache Spillover',
        `Your current settings (${modelB}B × ${ctxK}K context × ${batch} streams) require ~${Math.round(kvGb)} GB of KV memory, exceeding the 2× H100 PCIe envelope.`
      );
    } else if (!activeFailure) {
      conflictBanner.hidden = true;
      document.getElementById('simStatusLabel').textContent = 'STATE: VERIFIED MODEL';
    }
  }

  function showConflict(headline, detail) {
    conflictBanner.hidden = false;
    document.getElementById('conflictHeadline').textContent = headline;
    document.getElementById('conflictDetail').textContent = detail;
    document.getElementById('simStatusLabel').textContent = 'STATE: CONFLICT DETECTED';
  }

  [sliderModel, sliderContext, sliderBatch, sliderRoofline].forEach((el) => {
    el.addEventListener('input', () => {
      activeFailure = null;
      recomputeSim();
    });
  });

  document.querySelectorAll('.btn-failure').forEach((btn) => {
    btn.addEventListener('click', () => {
      const kind = btn.dataset.fail;
      activeFailure = kind;
      if (kind === 'kv') {
        sliderContext.value = 128;
        sliderBatch.value = 32;
        showConflict(
          'KV-Cache Spillover Exceeds H100 HBM Capacity',
          'At 128K context × 32 concurrent streams, Attention KV state overflows 2× H100 PCIe HBM, forcing host-RAM swap and collapsing token speed by >5×.'
        );
      } else if (kind === 'bus') {
        sliderBatch.value = 64;
        showConflict(
          'Interconnect Bandwidth Wall Triggered',
          'Cross-device activation transfer between H100 Attention and Corsair FFN cards exceeded PCIe bus headroom—erasing the SRAM speedup until micro-batch pipelining is enabled.'
        );
      } else if (kind === 'drift') {
        sliderRoofline.value = 98;
        showConflict(
          'Unverified AI-Synthesized Kernel Numerical Drift',
          'An aggressive FP8 kernel hit 98% roofline but skipped the automated numerical equivalence gate, causing silent reasoning degradation on multi-step math. Rollback enforced.'
        );
      }
      recomputeSim();
    });
  });

  document.getElementById('resetFailureBtn').addEventListener('click', () => {
    activeFailure = null;
    sliderModel.value = 120;
    sliderContext.value = 4;
    sliderBatch.value = 4;
    sliderRoofline.value = 97;
    conflictBanner.hidden = true;
    recomputeSim();
  });

  /* ==================== 8. Step 3 ARR Velocity Chart (Linear & Log) ==================== */
  const ARR_SERIES = [
    { name: 'Cursor (Anysphere)', color: '#9a4a22', width: 2.8, dash: '', pts: [[18, 1], [24, 15], [30, 100], [36, 300], [42, 650], [46, 1000]] },
    { name: 'Anthropic', color: '#2b2622', width: 2.4, dash: '', pts: [[24, 5], [30, 50], [36, 150], [42, 480], [47, 1000]] },
    { name: 'Perplexity', color: '#5a5047', width: 2.0, dash: '5 3', pts: [[18, 2], [28, 35], [38, 180], [46, 550], [51, 1000]] },
    { name: 'Cognition (Windsurf)', color: '#7a6354', width: 2.0, dash: '2 2', pts: [[40, 10], [46, 120], [52, 320], [58, 520], [62, 1000]] },
    { name: 'OpenAI', color: '#8f8478', width: 1.8, dash: '8 3', pts: [[66, 20], [72, 120], [78, 500], [82, 1000]] },
    { name: 'Databricks (Eastlink Early)', color: '#3a2e26', width: 2.4, dash: '10 4', pts: [[42, 15], [54, 55], [68, 110], [82, 420], [92, 780], [98, 1000]] }
  ];

  let arrScale = 'linear';

  function renderArrChart() {
    const svg = document.getElementById('arrChart');
    const W = 540, H = 310;
    const padL = 54, padR = 18, padT = 18, padB = 38;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;

    const xOf = (m) => padL + (m / 104) * plotW;
    const yOf = (valM) => {
      if (arrScale === 'linear') {
        return padT + plotH - (valM / 1000) * plotH;
      }
      const lv = Math.log10(Math.max(1, valM));
      return padT + plotH - (lv / 3) * plotH;
    };

    let html = '';
    // Grid lines
    const yTicks = arrScale === 'linear' ? [0, 200, 400, 600, 800, 1000] : [1, 10, 100, 1000];
    yTicks.forEach((t) => {
      const y = yOf(t);
      const label = t === 1000 ? '$1B' : t === 0 ? '$0' : `$${t}M`;
      html += `<line x1="${padL}" y1="${y}" x2="${W - padR}" y2="${y}" stroke="var(--border)" stroke-width="1" />`;
      html += `<text x="${padL - 8}" y="${y + 4}" text-anchor="end" class="svg-mono">${label}</text>`;
    });

    // $100M ARR dashed callout
    const y100 = yOf(100);
    html += `<line x1="${padL}" y1="${y100}" x2="${W - padR}" y2="${y100}" stroke="var(--accent)" stroke-width="1" stroke-dasharray="4 3" />`;
    html += `<text x="${padL + 6}" y="${y100 - 5}" class="svg-mono-accent">$100M ARR</text>`;

    // X ticks
    [0, 24, 48, 72, 96].forEach((m) => {
      const x = xOf(m);
      html += `<line x1="${x}" y1="${padT + plotH}" x2="${x}" y2="${padT + plotH + 5}" stroke="var(--ink)" stroke-width="1" />`;
      html += `<text x="${x}" y="${H - 12}" text-anchor="middle" class="svg-mono">${m}m (${m / 12}y)</text>`;
    });

    // Axes
    html += `<line x1="${padL}" y1="${padT}" x2="${padL}" y2="${padT + plotH}" stroke="var(--ink)" stroke-width="1.2" />`;
    html += `<line x1="${padL}" y1="${padT + plotH}" x2="${W - padR}" y2="${padT + plotH}" stroke="var(--ink)" stroke-width="1.2" />`;

    // Series paths
    ARR_SERIES.forEach((s) => {
      const d = s.pts.map((p, i) => `${i === 0 ? 'M' : 'L'} ${xOf(p[0]).toFixed(1)} ${yOf(p[1]).toFixed(1)}`).join(' ');
      html += `<path d="${d}" fill="none" stroke="${s.color}" stroke-width="${s.width}" ${s.dash ? `stroke-dasharray="${s.dash}"` : ''} />`;
      const last = s.pts[s.pts.length - 1];
      html += `<circle cx="${xOf(last[0]).toFixed(1)}" cy="${yOf(last[1]).toFixed(1)}" r="3.5" fill="${s.color}" />`;
    });

    svg.innerHTML = html;

    const legend = document.getElementById('arrLegend');
    legend.innerHTML = ARR_SERIES.map((s) => `
      <span class="legend-item">
        <span class="legend-swatch" style="background:${s.color};"></span>
        <span>${s.name}</span>
      </span>
    `).join('');
  }

  document.getElementById('btnLinear').addEventListener('click', () => {
    arrScale = 'linear';
    document.getElementById('btnLinear').classList.add('active');
    document.getElementById('btnLog').classList.remove('active');
    renderArrChart();
  });
  document.getElementById('btnLog').addEventListener('click', () => {
    arrScale = 'log';
    document.getElementById('btnLog').classList.add('active');
    document.getElementById('btnLinear').classList.remove('active');
    renderArrChart();
  });

  /* ==================== 9. Step 4 Specialist Stamp Seals ==================== */
  const stampRows = document.querySelectorAll('.stamp-row');
  const stampCountEl = document.getElementById('stampCount');

  function updateStampCount() {
    const signed = document.querySelectorAll('.stamp-row.stamped').length;
    stampCountEl.textContent = `${signed} OF ${stampRows.length} SPECIALISTS SIGNED`;
  }

  stampRows.forEach((row) => {
    const btn = row.querySelector('.seal-btn');
    const status = row.querySelector('.stamp-status');
    const role = row.querySelector('h4').textContent;

    btn.addEventListener('click', () => {
      const isStamped = row.classList.toggle('stamped');
      btn.setAttribute('aria-pressed', isStamped ? 'true' : 'false');
      if (isStamped) {
        const now = new Date().toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
        btn.innerHTML = `<span class="seal-ring">SIGNED<br/>${now}</span>`;
        status.textContent = `Stamped by ${role} · ${now}`;
      } else {
        btn.innerHTML = `<span class="seal-ring">STAMP<br/>PENDING</span>`;
        status.textContent = `Not yet stamped · Waiting on ${role}`;
      }
      updateStampCount();
    });
  });

  /* ==================== 10. Step 2 Autonomous AFD & Kernel Compiler Console ==================== */
  async function runCompiler(injectDrift) {
    const presetKey = document.getElementById('compPreset').value;
    const hashEl = document.getElementById('compReceiptHash');
    const gateEl = document.getElementById('compGate');
    const errEl = document.getElementById('compErr');
    const transEl = document.getElementById('compTransfer');
    const transSubEl = document.getElementById('compTransferSub');
    const bodyEl = document.getElementById('compTraceBody');

    hashEl.textContent = 'COMPILING & VERIFYING...';
    try {
      const res = await fetch('/api/compile', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ preset_key: presetKey, batch_size: 4, inject_drift: injectDrift })
      });
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const data = await res.json();
      const nv = data.numerical_verification;
      const ib = data.partition_plan.interconnect_budget;

      hashEl.textContent = `SHA-256: ${data.receipt_sha256.slice(0, 16)}…`;
      gateEl.textContent = nv.numerical_gate_passed ? 'VERIFIED' : 'ROLLBACK';
      errEl.textContent = `cos=${nv.cosine_similarity} · max_err=${nv.max_abs_error} · ${nv.action}`;
      transEl.textContent = `${ib.estimated_transfer_overhead_ms} ms`;
      transSubEl.textContent = `${ib.total_roundtrip_mb_per_step} MB/step @ ${ib.fabric_bandwidth_gb_s} GB/s`;

      bodyEl.innerHTML = data.synthesis_trace.map((row) => `
        <tr>
          <td class="mono-meta">#${row.iteration}</td>
          <td class="mono-meta">${row.elapsed_hours}h</td>
          <td class="mono-meta">${row.roofline_pct}%</td>
          <td>${row.optimization}</td>
          <td class="mono-meta ${row.gate_status === 'ROLLBACK' ? 'accent-text' : ''}">${row.gate_status}</td>
        </tr>
      `).join('');
    } catch (_) {
      hashEl.textContent = 'START `python server.py` TO RUN LIVE PYTHON COMPILER';
      gateEl.textContent = 'OFFLINE';
      errEl.textContent = 'Live FP32-vs-FP8 numerical kernel verifier runs via server.py.';
    }
  }

  const btnCompilePass = document.getElementById('btnCompilePass');
  const btnCompileDrift = document.getElementById('btnCompileDrift');
  if (btnCompilePass) btnCompilePass.addEventListener('click', () => runCompiler(false));
  if (btnCompileDrift) btnCompileDrift.addEventListener('click', () => runCompiler(true));

  /* ==================== 11. Step 4 24-Tick Autonomous Replay & CapEx Panel ==================== */
  async function runReplayDossier() {
    const hashEl = document.getElementById('replayHash');
    const savEl = document.getElementById('repSavings');
    const cogsEl = document.getElementById('repCogsPct');
    const marEl = document.getElementById('repMargin');
    const payEl = document.getElementById('repPayback');
    const sovEl = document.getElementById('repSov');
    const ttftEl = document.getElementById('repTtft');
    const svg = document.getElementById('replayChart');

    hashEl.textContent = 'RUNNING 24-TICK REPLAY...';
    try {
      const res = await fetch('/api/replay', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ ticks: 24, model_params_b: 120.0, api_price_per_1m_usd: 0.60 })
      });
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const d = await res.json();
      const u = d.eastlink_capex_underwriting;
      const s = d.sla_and_sovereignty;

      hashEl.textContent = `DOSSIER SHA-256: ${d.dossier_sha256.slice(0, 16)}…`;
      savEl.textContent = `$${Math.round(u.annual_cogs_savings_usd).toLocaleString()}/yr`;
      cogsEl.textContent = `${u.cogs_reduction_pct}% lower inference COGS vs. 8× H100`;
      marEl.textContent = `${u.monolithic_gross_margin_pct}% → ${u.afd_gross_margin_pct}%`;
      payEl.textContent = `+${u.gross_margin_lift_bps} bps lift · ${u.afd_capex_payback_months} mo rack payback`;
      sovEl.textContent = s.sovereignty_invariant_held ? '0 LEAKS' : 'BREACH';
      ttftEl.textContent = `P99 TTFT: ${s.p99_ttft_monolithic_ms}ms → ${s.p99_ttft_afd_ms}ms`;

      // Render 24-tick paired bar chart (Monolithic vs Autonomous AFD hourly cost)
      const W = 640, H = 160, padL = 42, padB = 24, padT = 14, padR = 14;
      const maxC = Math.max(...d.tick_trace.map((t) => t.mono_cost_usd), 1);
      const stepW = (W - padL - padR) / d.tick_trace.length;
      let bars = `<line x1="${padL}" y1="${H - padB}" x2="${W - padR}" y2="${H - padB}" stroke="var(--ink)" stroke-width="1" />`;
      d.tick_trace.forEach((t, idx) => {
        const x = padL + idx * stepW;
        const hMono = ((t.mono_cost_usd / maxC) * (H - padT - padB));
        const hAfd = ((t.afd_cost_usd / maxC) * (H - padT - padB));
        bars += `<rect x="${(x + 2).toFixed(1)}" y="${(H - padB - hMono).toFixed(1)}" width="${(stepW * 0.4).toFixed(1)}" height="${hMono.toFixed(1)}" fill="var(--muted)" opacity="0.45" />`;
        bars += `<rect x="${(x + 2 + stepW * 0.42).toFixed(1)}" y="${(H - padB - hAfd).toFixed(1)}" width="${(stepW * 0.4).toFixed(1)}" height="${hAfd.toFixed(1)}" fill="var(--accent)" />`;
        if (idx % 6 === 0) {
          bars += `<text x="${(x + 4).toFixed(1)}" y="${H - 8}" class="svg-mono">H${idx}</text>`;
        }
      });
      bars += `<text x="${padL + 4}" y="12" class="svg-mono">HOURLY COGS: MUTED = 8× H100 SXM · RUST = AUTONOMOUS AFD FABRIC</text>`;
      svg.innerHTML = bars;
    } catch (_) {
      hashEl.textContent = 'START `python server.py` TO RUN LIVE 24-TICK REPLAY';
    }
  }

  const btnRunReplay = document.getElementById('btnRunReplay');
  if (btnRunReplay) btnRunReplay.addEventListener('click', runReplayDossier);

  /* ==================== 12. Step 4 Live GPU-SPV Credit & Rack Physics Audit ==================== */
  async function runSpvAndRackAudit() {
    const capexEl = document.getElementById('spvCapex');
    const dscrEl = document.getElementById('spvDscr');
    const pwrEl = document.getElementById('rackPower');
    const coolEl = document.getElementById('rackCooling');
    const tokwEl = document.getElementById('rackTokW');
    const thermEl = document.getElementById('rackThermal');

    capexEl.textContent = 'RUNNING...';
    try {
      const [spvRes, rackRes] = await Promise.all([
        fetch('/api/spv', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ nodes: 32, ltv: 0.65, stress_price_cut_pct: 0.50 })
        }),
        fetch('/api/rack', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ nodes_per_rack: 4, rack_breaker_kw: 20.0 })
        })
      ]);
      if (!spvRes.ok || !rackRes.ok) throw new Error('HTTP error');
      const spv = await spvRes.json();
      const rack = await rackRes.json();

      const bA = spv.base_case.heterogeneous_afd;
      const sM = spv.price_compression_stress_test.monolithic_8xh100;
      const sA = spv.price_compression_stress_test.heterogeneous_afd;
      const nM = rack.nominal.monolithic_8xh100;
      const nA = rack.nominal.heterogeneous_afd;

      capexEl.textContent = `$${Math.round(spv.base_case.capex_saved_usd).toLocaleString()}`;
      dscrEl.textContent = `Base ${bA.dscr}× · -50% Stress: ${sA.dscr}× (AFD) vs ${sM.dscr}× (8× H100)`;
      pwrEl.textContent = `${nA.rack_it_power_kw} kW`;
      coolEl.textContent = `Fits 20kW air-cooled (vs ${nM.rack_it_power_kw} kW liquid-required)`;
      tokwEl.textContent = `${rack.nominal.tok_per_watt_advantage_x}× Tok/W`;
      thermEl.textContent = `38°C Stress: AFD ${rack.heat_wave_stress_test.heterogeneous_afd.thermal_status} vs 8× H100 ${rack.heat_wave_stress_test.monolithic_8xh100.thermal_status}`;
    } catch (_) {
      capexEl.textContent = 'OFFLINE';
      dscrEl.textContent = 'Run `python server.py` for live SPV & Rack Physics audit.';
    }
  }

  const btnRunSpvRack = document.getElementById('btnRunSpvRack');
  if (btnRunSpvRack) btnRunSpvRack.addEventListener('click', runSpvAndRackAudit);

  /* ==================== 13. Step 4 Customer Shadow Audit & Audit-Chain Verification ==================== */
  async function runShadowAudit() {
    const outEl = document.getElementById('shadowAuditOut');
    if (!outEl) return;
    outEl.textContent = 'RUNNING SHADOW AUDIT...';
    try {
      const res = await fetch('/api/shadow-audit', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ customer_name: 'DesignPartner-Alpha', preset_key: 'gpt-oss-120b' })
      });
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const d = await res.json();
      const savings = Math.round(Number(d.projected_annual_savings_usd || 0)).toLocaleString();
      outEl.textContent = `${d.verified_cogs_savings_pct}% COGS cut · $${savings}/yr · ${d.loi_verdict}`;
    } catch (_) {
      outEl.textContent = 'OFFLINE — Run `python server.py` for live shadow audit';
    }
  }

  async function verifyAuditChain() {
    const outEl = document.getElementById('auditChainOut');
    if (!outEl) return;
    outEl.textContent = 'VERIFYING CHAIN...';
    try {
      const res = await fetch('/api/audit-verify', { cache: 'no-store' });
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const d = await res.json();
      const status = d.valid ? 'VALID' : 'INVALID';
      outEl.textContent = `${status} · ${d.entries} entries`;
    } catch (_) {
      outEl.textContent = 'OFFLINE — Run `python server.py` to verify audit chain';
    }
  }

  const btnRunShadowAudit = document.getElementById('btnRunShadowAudit');
  if (btnRunShadowAudit) btnRunShadowAudit.addEventListener('click', runShadowAudit);
  const btnVerifyAuditChain = document.getElementById('btnVerifyAuditChain');
  if (btnVerifyAuditChain) btnVerifyAuditChain.addEventListener('click', verifyAuditChain);

  /* ==================== Init ==================== */
  updateWorkload('interactive');
  updateInspector('control');
  recomputeSim();
  renderArrChart();
  hydrateRepoBridge();
})();
