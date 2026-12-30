(() => {
  const state = {
    currentScriptRecord: null,
    currentManhwaRecord: null,
    currentWebNovelRecord: null,
    currentVideoRecord: null,
    selectedVideoFile: null,
    libraryFilter: "all",
    status: null,
    wnAbort: null,
    botHistory: [],
  };

  // Helpers
  const $ = (id) => document.getElementById(id);
  const esc = (str) =>
    String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");

  function toast(msg = "Copied!") {
    const el = $("toast");
    const txt = $("toast-text");
    if (txt) txt.textContent = msg;
    else el.textContent = msg;
    el.classList.add("show");
    clearTimeout(toast._t);
    toast._t = setTimeout(() => el.classList.remove("show"), 2000);
  }

  function animateStepPills(containerId, intervalMs = 4500) {
    const box = $(containerId);
    if (!box) return () => {};
    const pills = Array.from(box.querySelectorAll(".step-pill"));
    let idx = 0;
    pills.forEach((p, i) => {
      p.classList.toggle("active", i === 0);
      p.classList.remove("done");
    });
    const timer = setInterval(() => {
      if (idx < pills.length - 1) {
        pills[idx].classList.remove("active");
        pills[idx].classList.add("done");
        idx += 1;
        pills[idx].classList.add("active");
      }
    }, intervalMs);
    return () => {
      clearInterval(timer);
      pills.forEach((p) => {
        p.classList.remove("active");
        p.classList.add("done");
      });
    };
  }

  function animateCounter(el, target, suffix = "") {
    if (!el) return;
    const end = Number(target) || 0;
    const duration = 650;
    const start = performance.now();
    const tick = (now) => {
      const t = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      el.textContent = `${Math.round(end * eased)}${suffix}`;
      if (t < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }

  async function copyText(text, label = "Copied to clipboard!") {
    try {
      await navigator.clipboard.writeText(text);
      toast(label);
    } catch {
      const ta = document.createElement("textarea");
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
      toast(label);
    }
  }

  function switchView(viewId) {
    document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
    document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active"));
    const target = $(viewId);
    if (target) target.classList.add("active");
    const btn = document.querySelector(`.nav-btn[data-view="${viewId}"]`);
    if (btn) btn.classList.add("active");
    if (viewId === "library-view") loadLibrary();
    if (viewId === "settings-view") refreshStatus();
    if (viewId === "bot-view") syncBotContextLabel();
  }

  // Navigation
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view));
  });
  $("sidebar-status-card").addEventListener("click", () => switchView("settings-view"));

  // Tabs
  document.querySelectorAll(".tabs").forEach((tabBar) => {
    tabBar.querySelectorAll(".tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        const container = tabBar.parentElement;
        tabBar.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
        container.querySelectorAll(":scope > .tab-panel").forEach((p) => p.classList.remove("active"));
        tab.classList.add("active");
        const target = $(tab.dataset.tab);
        if (target) target.classList.add("active");
      });
    });
  });

  // Niche quick chips with active highlight
  document.querySelectorAll("#niche-chips .chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      document.querySelectorAll("#niche-chips .chip").forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
      $("script-niche").value = chip.dataset.niche;
    });
  });

  // Copy command buttons
  document.querySelectorAll(".copy-cmd").forEach((btn) => {
    btn.addEventListener("click", () => copyText(btn.dataset.cmd, "Command copied!"));
  });

  // Status & Settings
  async function refreshStatus() {
    try {
      const res = await fetch("/api/status");
      const data = await res.json();
      state.status = data;
      const llm = data.llm || {};
      const settings = data.settings || {};

      // Sidebar badge
      const dot = $("status-dot");
      const label = $("status-label");
      const modelEl = $("status-model");
      if (llm.connected) {
        dot.classList.remove("offline");
        dot.classList.add("online");
        label.textContent = `Local AI Ready (${llm.provider})`;
        modelEl.textContent = llm.active_model || "No model pulled yet";
      } else {
        dot.classList.remove("online");
        dot.classList.add("offline");
        label.textContent = "Local AI Offline";
        modelEl.textContent = "Click to connect Ollama / LM Studio";
      }

      // Populate settings form
      $("set-provider").value = settings.provider || "ollama";
      $("set-ollama-url").value = settings.ollama_url || "http://localhost:11434";
      $("set-openai-url").value = settings.openai_url || "http://localhost:1234/v1";
      $("set-whisper").value = settings.whisper_model || "base";
      $("video-whisper").value = settings.whisper_model || "base";
      $("set-temp").value = settings.temperature ?? 0.78;
      $("temp-val").textContent = Number(settings.temperature ?? 0.78).toFixed(2);
      toggleProviderFields();

      // Model selects
      const models = llm.models || [];
      const visionModels = llm.vision_models || [];
      const fillSelect = (el, list, selected, placeholder) => {
        el.innerHTML = `<option value="">${placeholder}</option>`;
        list.forEach((m) => {
          const opt = document.createElement("option");
          opt.value = m;
          opt.textContent = m;
          if (m === selected) opt.selected = true;
          el.appendChild(opt);
        });
      };
      fillSelect($("set-model"), models, settings.model || "", "Auto-detect installed model");
      fillSelect($("set-vision-model"), visionModels.length ? visionModels : models, settings.vision_model || "", "Auto-detect vision model");

      // Detail box
      const detail = $("settings-status-detail");
      if (llm.connected) {
        detail.innerHTML = `
          <div class="subcard-label">Connection Status</div>
          <p><strong>Connected</strong> to <code>${esc(llm.url)}</code></p>
          <p class="muted" style="margin-top:6px;">
            Installed models: <strong>${models.length}</strong>${models.length ? ` (${models.map(esc).join(", ")})` : " — run <code>ollama pull qwen2.5:7b</code>"}
            <br/>Local Whisper transcription: <strong>${data.whisper_available ? "Ready" : "Unavailable"}</strong>
          </p>`;
      } else {
        detail.innerHTML = `
          <div class="subcard-label">Connection Status</div>
          <p style="color: var(--amber);"><strong>Not connected</strong> to <code>${esc(llm.url)}</code></p>
          <p class="muted" style="margin-top:6px;">
            Start Ollama or LM Studio on your PC, then click <strong>Save &amp; Test Connection</strong>.<br/>
            Local Whisper transcription still works: <strong>${data.whisper_available ? "Ready" : "Unavailable"}</strong>
          </p>`;
      }
    } catch (err) {
      console.error(err);
    }
  }

  function toggleProviderFields() {
    const p = $("set-provider").value;
    $("group-ollama-url").classList.toggle("hidden", p !== "ollama");
    $("group-openai-url").classList.toggle("hidden", p === "ollama");
  }
  $("set-provider").addEventListener("change", toggleProviderFields);
  $("set-temp").addEventListener("input", (e) => ($("temp-val").textContent = Number(e.target.value).toFixed(2)));
  $("btn-refresh-status").addEventListener("click", () => {
    refreshStatus();
    toast("Refreshed local AI status");
  });

  $("btn-save-settings").addEventListener("click", async () => {
    const payload = {
      provider: $("set-provider").value,
      ollama_url: $("set-ollama-url").value.trim(),
      openai_url: $("set-openai-url").value.trim(),
      model: $("set-model").value,
      vision_model: $("set-vision-model").value,
      whisper_model: $("set-whisper").value,
      temperature: Number($("set-temp").value),
    };
    const res = await fetch("/api/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const out = await res.json();
    await refreshStatus();
    toast(out.status?.connected ? "Connected & saved!" : "Saved (server offline)");
  });

  // SCRIPT STUDIO
  $("btn-generate-script").addEventListener("click", async () => {
    const niche = $("script-niche").value.trim();
    const topic = $("script-topic").value.trim();
    const errEl = $("script-error");
    errEl.classList.add("hidden");

    if (!niche || !topic) {
      errEl.textContent = "Please enter both a niche and a video topic/idea.";
      errEl.classList.remove("hidden");
      return;
    }

    const btn = $("btn-generate-script");
    const prog = $("script-progress");
    btn.disabled = true;
    prog.classList.remove("hidden");
    const stopSteps = animateStepPills("script-step-pills", 5500);

    try {
      const res = await fetch("/api/scripts/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          niche,
          topic,
          platform: $("script-platform").value,
          duration: $("script-duration").value,
          tone: $("script-tone").value,
          audience: $("script-audience").value.trim(),
          key_points: $("script-points").value.trim(),
          cta_goal: $("script-cta").value.trim(),
          use_multi_agent: $("script-multi-agent").checked,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Script generation failed.");
      renderScriptRecord(data);
      toast("Script ready & saved locally!");
    } catch (err) {
      errEl.textContent = err.message;
      errEl.classList.remove("hidden");
    } finally {
      stopSteps();
      btn.disabled = false;
      prog.classList.add("hidden");
    }
  });

  function renderScriptRecord(record) {
    state.currentScriptRecord = record;
    const d = record.data || {};
    $("script-empty").classList.add("hidden");
    $("script-result").classList.remove("hidden");
    $("script-actions").style.display = "flex";

    const readSec = d.estimated_read_time_sec || 0;
    const mins = Math.floor(readSec / 60);
    const secs = readSec % 60;
    const readLabel = mins > 0 ? `${mins}m ${secs}s` : `${secs}s`;

    $("script-metrics").innerHTML = `
      <div class="metric-card"><div class="metric-label">Retention Score</div><div class="metric-value good" id="script-score-val">0/100</div></div>
      <div class="metric-card"><div class="metric-label">Word Count</div><div class="metric-value">${esc(d.word_count ?? 0)}</div></div>
      <div class="metric-card"><div class="metric-label">Est. Read Time</div><div class="metric-value accent">${readLabel}</div></div>
      <div class="metric-card"><div class="metric-label">Local Model</div><div class="metric-value" style="font-size:13px; margin-top:8px;">${esc(d.model_used || "")}</div></div>
    `;
    animateCounter($("script-score-val"), d.retention_score ?? 82, "/100");

    $("script-final-text").textContent = d.final_script || d.draft_script || "";

    // Hooks tab
    const strat = d.strategy || {};
    $("script-core-angle").textContent = strat.core_angle || "—";
    $("script-open-loop").textContent = strat.open_loop || "—";
    $("script-hooks-list").innerHTML = (strat.hooks || [])
      .map(
        (h) => `
      <div class="subcard">
        <div class="subcard-head">
          <span class="subcard-label">${esc(h.type || "Hook")}</span>
          <button class="btn btn-ghost btn-xs" onclick="window.__copyStr(${JSON.stringify(h.line || "").replace(/"/g, "&quot;")})">Copy Hook</button>
        </div>
        <p style="font-weight:600; font-size:14.5px;">"${esc(h.line || "")}"</p>
        <p class="muted" style="margin-top:6px;"><strong>Visual:</strong> ${esc(h.visual || "—")}</p>
      </div>`
      )
      .join("");

    // B-roll & titles
    $("script-titles-list").innerHTML = (d.title_ideas || [])
      .map(
        (t) => `
      <div class="copy-row">
        <span class="copy-text">${esc(t)}</span>
        <button class="btn btn-ghost btn-xs" onclick="window.__copyStr(${JSON.stringify(t).replace(/"/g, "&quot;")})">Copy</button>
      </div>`
      )
      .join("") || '<p class="muted">Enable 3-agent Humanizer mode to auto-generate title ideas.</p>';

    $("script-broll-list").innerHTML = (d.broll_shotlist || []).map((s) => `<li>${esc(s)}</li>`).join("") || '<li class="muted">Visual cues are embedded directly inside the final script.</li>';

    // Notes & agent log
    $("script-notes-list").innerHTML = (d.retention_notes || []).map((n) => `<li>${esc(n)}</li>`).join("") || '<li class="muted">No additional editorial notes.</li>';
    $("script-agent-log").innerHTML = (d.agent_log || [])
      .map((a) => `<div class="agent-step"><strong>${esc(a.agent)}:</strong> <span>${esc(a.summary)}</span></div>`)
      .join("");
  }

  $("btn-copy-script").addEventListener("click", () => {
    const text = state.currentScriptRecord?.data?.final_script || "";
    if (text) copyText(text, "Script copied!");
  });

  $("btn-export-script").addEventListener("click", () => {
    const rec = state.currentScriptRecord;
    if (!rec) return;
    const d = rec.data || {};
    const md = `# ${rec.title}\n\n**Platform:** ${d.input?.platform || ""}\n**Duration:** ${d.input?.duration || ""}\n**Tone:** ${d.input?.tone || ""}\n**Retention Score:** ${d.retention_score || ""}/100\n\n## Final Humanized Script\n\n${d.final_script || ""}\n`;
    const blob = new Blob([md], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${(rec.title || "script").replace(/[^a-z0-9]+/gi, "_").toLowerCase()}.md`;
    a.click();
    URL.revokeObjectURL(url);
  });

  function renderVoAuditCard(elId, audit) {
    const el = $(elId);
    if (!el || !audit || !audit.word_count) {
      if (el) el.classList.add("hidden");
      return;
    }
    const cls = audit.vo_score >= 85 ? "good" : audit.vo_score >= 65 ? "warn" : "bad";
    const tipsHtml = (audit.tips || []).map((t) => `<li>${esc(t)}</li>`).join("");
    el.innerHTML = `
      <div class="vo-audit-top">
        <div style="display:flex; align-items:center; gap:8px;">
          <span class="vo-verdict ${cls}">${esc(audit.verdict)} (${esc(audit.vo_score)}/100)</span>
        </div>
        <span class="vo-audit-stats">Quotes: ${esc(audit.dialogue_quotes)} • Novel words: ${esc((audit.novel_words_found || []).length)} • Avg: ${esc(audit.avg_words_per_sentence)}w/sent</span>
      </div>
      ${tipsHtml ? `<ul class="vo-audit-tips">${tipsHtml}</ul>` : ""}
    `;
    el.classList.remove("hidden");
  }

  function clientQuickCaptions(text, wordsPerLine = 5) {
    const words = String(text || "").replace(/\s+/g, " ").trim().split(" ").filter(Boolean);
    const lines = [];
    let chunk = [];
    for (const w of words) {
      chunk.push(w);
      if (chunk.length >= wordsPerLine || (chunk.length >= 3 && /[.!?,]$/.test(w))) {
        lines.push(chunk.join(" "));
        chunk = [];
      }
    }
    if (chunk.length) lines.push(chunk.join(" "));
    return lines.join("\n");
  }

  // MANHWA SCRIPTS
  document.querySelectorAll("#manhwa-chips .chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      document.querySelectorAll("#manhwa-chips .chip").forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
      $("manhwa-name").value = chip.dataset.manhwa;
    });
  });

  document.querySelectorAll("#manhwa-narration-grid .narration-card").forEach((card) => {
    card.addEventListener("click", () => {
      document.querySelectorAll("#manhwa-narration-grid .narration-card").forEach((c) => c.classList.remove("active"));
      card.classList.add("active");
      $("manhwa-style").value = card.dataset.style;
    });
  });

  $("btn-generate-manhwa").addEventListener("click", async () => {
    const manhwaName = $("manhwa-name").value.trim();
    const errEl = $("manhwa-error");
    errEl.classList.add("hidden");
    if (!manhwaName) {
      errEl.textContent = "Please enter a manhwa name first!";
      errEl.classList.remove("hidden");
      return;
    }

    const btn = $("btn-generate-manhwa");
    const prog = $("manhwa-progress");
    btn.disabled = true;
    prog.classList.remove("hidden");
    const stopSteps = animateStepPills("manhwa-step-pills", 5500);

    try {
      const res = await fetch("/api/manhwa/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          manhwa_name: manhwaName,
          focus_arc: $("manhwa-arc").value.trim(),
          style: $("manhwa-style").value,
          duration: $("manhwa-duration").value,
          platform: $("manhwa-platform").value,
          language: $("manhwa-lang").value,
          sample_style: $("manhwa-sample").value.trim(),
          use_multi_agent: $("manhwa-multi-agent").checked,
          generate_variants: $("manhwa-variants").checked,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Manhwa script generation failed.");
      renderManhwaRecord(data);
      toast("Manhwa panel script ready!");
    } catch (err) {
      errEl.textContent = err.message;
      errEl.classList.remove("hidden");
    } finally {
      stopSteps();
      btn.disabled = false;
      prog.classList.add("hidden");
    }
  });

  function renderManhwaRecord(record) {
    state.currentManhwaRecord = record;
    const d = record.data || {};
    $("manhwa-empty").classList.add("hidden");
    $("manhwa-result").classList.remove("hidden");
    $("manhwa-actions").style.display = "flex";

    $("manhwa-metrics").innerHTML = `
      <div class="metric-card"><div class="metric-label">Retention Score</div><div class="metric-value good" id="mw-score-val">0/100</div></div>
      <div class="metric-card"><div class="metric-label">Panel Beats</div><div class="metric-value accent">${(d.beats || []).length}</div></div>
      <div class="metric-card"><div class="metric-label">VO Words</div><div class="metric-value">${esc(d.word_count ?? 0)}</div></div>
      <div class="metric-card"><div class="metric-label">Est. Length</div><div class="metric-value">${esc(d.estimated_read_time_sec ?? 0)}s</div></div>
    `;
    animateCounter($("mw-score-val"), d.retention_score ?? 88, "/100");

    // Beats
    $("manhwa-beats-list").innerHTML = (d.beats || [])
      .map((b, i) => {
        const isHook = i === 0 || String(b.section || "").toUpperCase().includes("HOOK");
        return `
      <div class="beat-card ${isHook ? "is-hook" : ""}" style="animation-delay:${i * 0.04}s">
        <div class="beat-head">
          <span class="beat-badge">${esc(b.section || `Beat ${i + 1}`)}</span>
          <span class="beat-time">${esc(b.time || "")}</span>
        </div>
        <div class="beat-vo">"${esc(b.vo || "")}"</div>
        <div class="beat-meta">
          <div><strong>Panel:</strong> ${esc(b.panel || "—")}</div>
          <div><strong>SFX / Edit:</strong> ${esc(b.sfx || "—")}</div>
        </div>
      </div>`;
      })
      .join("") || `<div class="subcard"><div class="pre-wrap">${esc(d.clean_vo_script || "")}</div></div>`;

    const loopBox = $("manhwa-loop-box");
    if (d.loop_line) {
      $("manhwa-loop-text").textContent = `"${d.loop_line}"`;
      loopBox.classList.remove("hidden");
    } else {
      loopBox.classList.add("hidden");
    }

    // Full Clean VO & Script Variants (duration-matched)
    renderVoAuditCard("manhwa-vo-audit-card", d.vo_audit);
    const variants = (d.script_variants && d.script_variants.length)
      ? d.script_variants
      : (d.clean_vo_script ? [{
          label: "Main VO Script",
          hook: "",
          angle: d.viral_angle || "",
          script: d.clean_vo_script,
          word_count: d.word_count ?? d.clean_vo_script.split(/\s+/).length,
          estimated_read_time_sec: d.estimated_read_time_sec ?? 0,
        }] : []);

    state.activeManhwaVariantIndex = 0;
    const renderActiveVariant = (idx) => {
      state.activeManhwaVariantIndex = idx;
      const v = variants[idx] || variants[0];
      if (!v) return;
      document.querySelectorAll("#manhwa-variant-pills .variant-pill").forEach((el, i) => {
        el.classList.toggle("active", i === idx);
      });
      $("manhwa-clean-vo").textContent = v.script || "";
      const targetRange = d.target_word_range ? ` • Target ${d.target_word_range}w` : "";
      $("manhwa-vo-meta").textContent = `${v.word_count || 0} words • ~${v.estimated_read_time_sec || 0}s${targetRange}`;
      const infoEl = $("manhwa-variant-info");
      if (v.angle || v.hook) {
        infoEl.innerHTML = `<strong>${esc(v.label || "Variant")}:</strong> ${esc(v.angle || "")}${v.hook ? ` — <em>"${esc(v.hook)}"</em>` : ""}`;
        infoEl.classList.remove("hidden");
      } else {
        infoEl.classList.add("hidden");
      }
    };

    const pillsEl = $("manhwa-variant-pills");
    pillsEl.innerHTML = variants
      .map((v, i) => `<button type="button" class="variant-pill ${i === 0 ? "active" : ""}" data-vidx="${i}">${i + 1}. ${esc(v.label || `Variant ${i + 1}`)}</button>`)
      .join("");
    pillsEl.querySelectorAll(".variant-pill").forEach((btn) => {
      btn.addEventListener("click", () => renderActiveVariant(Number(btn.dataset.vidx)));
    });
    renderActiveVariant(0);

    // Hooks
    $("manhwa-premise").textContent = d.premise_summary || "—";
    $("manhwa-angle").textContent = d.viral_angle || "—";
    $("manhwa-hooks-list").innerHTML = (d.hooks || [])
      .map(
        (h) => `
      <div class="subcard">
        <div class="subcard-head">
          <span class="subcard-label">${esc(h.type || "Hook")}</span>
          <button class="btn btn-ghost btn-xs" onclick="window.__copyStr(${JSON.stringify(h.line || "").replace(/"/g, "&quot;")})">Copy Hook</button>
        </div>
        <p style="font-weight:700; font-size:15px;">"${esc(h.line || "")}"</p>
        <p class="muted" style="margin-top:6px;"><strong>Panel:</strong> ${esc(h.panel_visual || "—")} • <strong>SFX:</strong> ${esc(h.sfx || "—")}</p>
      </div>`
      )
      .join("");

    // YT SEO & IG
    const ytSeo = d.youtube_seo || {};
    const ytTitles = Array.isArray(ytSeo.titles) && ytSeo.titles.length
      ? ytSeo.titles
      : (d.titles || []).map((t) => ({ style: "Viral", title: t }));

    $("manhwa-titles-list").innerHTML = ytTitles
      .map((t) => {
        const titleStr = typeof t === "string" ? t : (t.title || "");
        const styleTag = typeof t === "string" ? "Title" : (t.style || "Title");
        return `
      <div class="copy-row">
        <div><span class="style-tag">${esc(styleTag)}</span><span class="copy-text">${esc(titleStr)}</span></div>
        <button class="btn btn-ghost btn-xs" onclick="window.__copyStr(${JSON.stringify(titleStr).replace(/"/g, "&quot;")})">Copy</button>
      </div>`;
      })
      .join("");

    const seoBox = $("manhwa-yt-seo-box");
    const ytDesc = ytSeo.description || "";
    const ytTags = Array.isArray(ytSeo.tags) ? ytSeo.tags : [];
    const ytTagsStr = ytTags.join(", ");
    const ytHash = Array.isArray(ytSeo.hashtags) ? ytSeo.hashtags.join(" ") : "";
    const fullDesc = `${ytDesc}${ytHash ? `\n\n${ytHash}` : ""}`.trim();

    if (ytDesc || ytTags.length || ytSeo.pinned_comment || ytSeo.thumbnail_hook) {
      seoBox.innerHTML = `
        ${ytSeo.thumbnail_hook ? `<div class="subcard ready-box"><div class="subcard-head"><span class="subcard-label">Cover / Thumbnail Hook Text</span><button class="btn btn-ghost btn-xs" onclick="window.__copyStr(${JSON.stringify(ytSeo.thumbnail_hook).replace(/"/g, "&quot;")})">Copy</button></div><p style="font-size:17px; font-weight:800;">"${esc(ytSeo.thumbnail_hook)}"</p></div>` : ""}
        ${fullDesc ? `<div class="subcard"><div class="subcard-head"><span class="subcard-label">YouTube SEO Description</span><button class="btn btn-ghost btn-xs" onclick="window.__copyStr(${JSON.stringify(fullDesc).replace(/"/g, "&quot;")})">Copy Description</button></div><div class="pre-wrap">${esc(fullDesc)}</div></div>` : ""}
        ${ytTags.length ? `<div class="subcard"><div class="subcard-head"><span class="subcard-label">YouTube Tags (Comma-Ready)</span><button class="btn btn-ghost btn-xs" onclick="window.__copyStr(${JSON.stringify(ytTagsStr).replace(/"/g, "&quot;")})">Copy All Tags</button></div><div class="tag-cloud">${ytTags.map((t) => `<span class="tag-pill">${esc(t)}</span>`).join("")}</div></div>` : ""}
        ${ytSeo.pinned_comment ? `<div class="subcard"><div class="subcard-head"><span class="subcard-label">Pinned Comment Idea</span><button class="btn btn-ghost btn-xs" onclick="window.__copyStr(${JSON.stringify(ytSeo.pinned_comment).replace(/"/g, "&quot;")})">Copy</button></div><p>${esc(ytSeo.pinned_comment)}</p></div>` : ""}
      `;
    } else {
      seoBox.innerHTML = "";
    }

    $("manhwa-ig-caption").textContent = d.ig_caption || "";
    const tags = d.hashtags || [];
    $("manhwa-hashtags").innerHTML = tags.map((h) => `<span class="tag-pill hash">${esc(h)}</span>`).join("");
  }

  $("btn-copy-manhwa-vo").addEventListener("click", () => {
    const d = state.currentManhwaRecord?.data || {};
    const variants = d.script_variants || [];
    const active = variants[state.activeManhwaVariantIndex || 0];
    const vo = active?.script || d.clean_vo_script || "";
    if (vo) copyText(vo, "Voiceover script copied!");
  });

  $("btn-smooth-vo").addEventListener("click", async () => {
    const raw = ($("manhwa-clean-vo").textContent || "").trim();
    if (!raw) return;
    const btn = $("btn-smooth-vo");
    const orig = btn.innerHTML;
    btn.disabled = true;
    btn.textContent = "Smoothing...";
    try {
      const res = await fetch("/api/manhwa/smooth", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          raw_script: raw,
          style: $("manhwa-style").value,
          language: $("manhwa-lang").value,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Could not smooth script.");
      $("manhwa-clean-vo").textContent = data.smoothed_script || raw;
      const d = state.currentManhwaRecord?.data || {};
      const targetRange = d.target_word_range ? ` • Target ${d.target_word_range}w` : "";
      $("manhwa-vo-meta").textContent = `${data.word_count || 0} words • ~${data.estimated_read_time_sec || 0}s${targetRange}`;
      // Update active variant in memory too
      if (d.script_variants && d.script_variants[state.activeManhwaVariantIndex || 0]) {
        d.script_variants[state.activeManhwaVariantIndex || 0].script = data.smoothed_script;
        d.script_variants[state.activeManhwaVariantIndex || 0].word_count = data.word_count;
        d.script_variants[state.activeManhwaVariantIndex || 0].estimated_read_time_sec = data.estimated_read_time_sec;
      }
      if (data.vo_audit) renderVoAuditCard("manhwa-vo-audit-card", data.vo_audit);
      toast("Converted to smooth video voiceover!");
    } catch (err) {
      toast(err.message);
    } finally {
      btn.disabled = false;
      btn.innerHTML = orig;
    }
  });

  $("btn-copy-mw-captions").addEventListener("click", () => {
    const vo = $("manhwa-clean-vo").textContent || "";
    if (!vo) return;
    copyText(clientQuickCaptions(vo, 5), "Subtitle lines copied for CapCut!");
  });

  $("btn-copy-active-variant").addEventListener("click", () => {
    const vo = $("manhwa-clean-vo").textContent || "";
    if (vo) copyText(vo, "Variant VO copied!");
  });

  $("btn-copy-all-variants").addEventListener("click", () => {
    const d = state.currentManhwaRecord?.data || {};
    const variants = d.script_variants || [];
    if (!variants.length) return;
    const allTxt = variants
      .map((v, i) => `=== VARIANT ${i + 1}: ${v.label || ""} (${v.word_count || 0}w / ~${v.estimated_read_time_sec || 0}s) ===\n${v.script || ""}`)
      .join("\n\n");
    copyText(allTxt, `All ${variants.length} variants copied!`);
  });

  $("btn-copy-manhwa-ig").addEventListener("click", () => {
    const d = state.currentManhwaRecord?.data || {};
    const txt = `${d.ig_caption || ""}\n\n${(d.hashtags || []).join(" ")}`.trim();
    if (txt) copyText(txt, "Caption + hashtags copied!");
  });

  $("btn-export-manhwa").addEventListener("click", () => {
    const rec = state.currentManhwaRecord;
    if (!rec) return;
    const d = rec.data || {};
    const beatsMd = (d.beats || [])
      .map((b) => `### [${b.time || ""}] ${b.section || ""}\n- **VO:** ${b.vo || ""}\n- **Panel:** ${b.panel || ""}\n- **SFX:** ${b.sfx || ""}`)
      .join("\n\n");
    const md = `# ${d.manhwa_name || rec.title}\n\n**Style:** ${d.input?.style || ""} | **Retention Score:** ${d.retention_score || ""}/100\n\n## Panel Beats\n\n${beatsMd}\n\n## Clean Voiceover\n\n${d.clean_vo_script || ""}\n\n## Instagram Caption\n\n${d.ig_caption || ""}\n\n${(d.hashtags || []).join(" ")}\n`;
    const blob = new Blob([md], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${(d.manhwa_name || "manhwa").replace(/[^a-z0-9]+/gi, "_").toLowerCase()}_script.md`;
    a.click();
    URL.revokeObjectURL(url);
  });

  // WEB NOVELS (UP TO 1 HOUR — LIVE SSE STREAMING)
  document.querySelectorAll("#wn-chips .chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      document.querySelectorAll("#wn-chips .chip").forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
      $("wn-name").value = chip.dataset.wn;
    });
  });

  function formatDurationLabel(sec) {
    const s = Math.max(0, Math.round(Number(sec) || 0));
    const m = Math.floor(s / 60);
    const rem = s % 60;
    return m >= 60 ? `${Math.floor(m / 60)}h ${m % 60}m` : (m > 0 ? `${m}m ${rem}s` : `${rem}s`);
  }

  function renderWebNovelMetrics(doneCount, totalCount, totalWords, targetWords, modelName = "") {
    const estSec = Math.round(totalWords / 2.42);
    $("wn-metrics").innerHTML = `
      <div class="metric-card"><div class="metric-label">Chapters</div><div class="metric-value accent">${doneCount}/${totalCount}</div></div>
      <div class="metric-card"><div class="metric-label">Words Written</div><div class="metric-value">${totalWords.toLocaleString()}</div></div>
      <div class="metric-card"><div class="metric-label">Est. Narration</div><div class="metric-value good">${formatDurationLabel(estSec)}</div></div>
      <div class="metric-card"><div class="metric-label">Target Words</div><div class="metric-value">${targetWords ? targetWords.toLocaleString() : "—"}</div></div>
    `;
  }

  function renderWebNovelChapterCard(ch) {
    const safeText = JSON.stringify(ch.text || "").replace(/"/g, "&quot;");
    return `
      <div class="wn-chapter-card">
        <div class="wn-chapter-head">
          <div>
            <span class="beat-badge">Part ${esc(ch.number)}</span>
            <span class="wn-chapter-title" style="margin-left:6px;">${esc(ch.title || "")}</span>
          </div>
          <div style="display:flex; align-items:center; gap:8px;">
            <span class="vo-meta-pill">${esc(ch.time_range || ch.timestamp || "")} • ${esc(ch.word_count || 0)}w</span>
            <button class="btn btn-ghost btn-xs" onclick="window.__copyStr(${safeText})">Copy</button>
          </div>
        </div>
        <div class="wn-chapter-body">${esc(ch.text || "")}</div>
      </div>`;
  }

  function renderWebNovelSeo(seo) {
    const box = $("wn-seo-content");
    if (!seo) {
      box.innerHTML = `<p class="muted">YouTube SEO will appear here once chapters finish.</p>`;
      return;
    }
    const chaptersTxt = (seo.chapters || []).map((c) => `${c.timestamp} ${c.label}`).join("\n");
    const fullDesc = `${seo.description || ""}${chaptersTxt ? `\n\nChapters:\n${chaptersTxt}` : ""}`.trim();
    const tags = Array.isArray(seo.tags) ? seo.tags : [];
    const tagsStr = tags.join(", ");
    box.innerHTML = `
      ${seo.thumbnail_hook ? `<div class="subcard ready-box"><div class="subcard-head"><span class="subcard-label">Thumbnail Hook Text</span><button class="btn btn-ghost btn-xs" onclick="window.__copyStr(${JSON.stringify(seo.thumbnail_hook).replace(/"/g, "&quot;")})">Copy</button></div><p style="font-size:17px; font-weight:800;">"${esc(seo.thumbnail_hook)}"</p></div>` : ""}
      <div class="subcard">
        <div class="subcard-label">5 High-CTR Long-Form Titles</div>
        <div class="stack-sm">
          ${(seo.titles || []).map((t) => `
            <div class="copy-row">
              <div><span class="style-tag">${esc(t.style || "Title")}</span><span class="copy-text">${esc(t.title || t)}</span></div>
              <button class="btn btn-ghost btn-xs" onclick="window.__copyStr(${JSON.stringify(t.title || t).replace(/"/g, "&quot;")})">Copy</button>
            </div>`).join("")}
        </div>
      </div>
      <div class="subcard">
        <div class="subcard-head">
          <span class="subcard-label">Description + Real Timestamped Chapters</span>
          <button class="btn btn-ghost btn-xs" onclick="window.__copyStr(${JSON.stringify(fullDesc).replace(/"/g, "&quot;")})">Copy Description</button>
        </div>
        <div class="pre-wrap">${esc(fullDesc)}</div>
      </div>
      ${tags.length ? `<div class="subcard"><div class="subcard-head"><span class="subcard-label">YouTube Tags</span><button class="btn btn-ghost btn-xs" onclick="window.__copyStr(${JSON.stringify(tagsStr).replace(/"/g, "&quot;")})">Copy All Tags</button></div><div class="tag-cloud">${tags.map((t) => `<span class="tag-pill">${esc(t)}</span>`).join("")}</div></div>` : ""}
      ${seo.pinned_comment ? `<div class="subcard"><div class="subcard-head"><span class="subcard-label">Pinned Comment Idea</span><button class="btn btn-ghost btn-xs" onclick="window.__copyStr(${JSON.stringify(seo.pinned_comment).replace(/"/g, "&quot;")})">Copy</button></div><p>${esc(seo.pinned_comment)}</p></div>` : ""}
    `;
  }

  function renderWebNovelRecord(record) {
    state.currentWebNovelRecord = record;
    const d = record.data || {};
    const chapters = d.chapters || [];
    $("wn-empty").classList.add("hidden");
    $("wn-result").classList.remove("hidden");
    $("wn-actions").style.display = "flex";
    if (d.premise) {
      $("wn-premise-text").textContent = d.premise;
      $("wn-premise-box").classList.remove("hidden");
    }
    renderWebNovelMetrics(chapters.length, chapters.length, d.total_words || 0, d.total_target_words || 0, d.model_used);
    $("wn-chapters-list").innerHTML = chapters.map(renderWebNovelChapterCard).join("");
    $("wn-full-text").textContent = d.full_script || chapters.map((c) => c.text).join("\n\n");
    renderVoAuditCard("wn-vo-audit-card", d.vo_audit);
    renderWebNovelSeo(d.youtube_seo);
  }

  $("btn-stop-wn").addEventListener("click", () => {
    if (state.wnAbort) {
      state.wnAbort.abort();
      toast("Stopped generation — completed chapters kept!");
    }
  });

  $("btn-generate-wn").addEventListener("click", async () => {
    const novelName = $("wn-name").value.trim();
    const errEl = $("wn-error");
    errEl.classList.add("hidden");
    if (!novelName) {
      errEl.textContent = "Please enter a web novel name first!";
      errEl.classList.remove("hidden");
      return;
    }

    const btn = $("btn-generate-wn");
    const stopBtn = $("btn-stop-wn");
    const prog = $("wn-progress");
    btn.disabled = true;
    stopBtn.classList.remove("hidden");
    prog.classList.remove("hidden");
    $("wn-empty").classList.add("hidden");
    $("wn-result").classList.remove("hidden");
    $("wn-actions").style.display = "flex";
    $("wn-chapters-list").innerHTML = "";
    $("wn-full-text").textContent = "";
    $("wn-bar-fill").style.width = "4%";
    $("wn-progress-title").textContent = `Planning ${$("wn-duration").value}-minute narration...`;
    $("wn-live-stats").textContent = "Building chapter outline...";

    const chapters = [];
    let totalCount = 1;
    let targetWords = Number($("wn-duration").value) * 145;
    let totalWords = 0;
    let currentSeo = null;

    state.wnAbort = new AbortController();

    try {
      const res = await fetch("/api/webnovel/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        signal: state.wnAbort.signal,
        body: JSON.stringify({
          novel_name: novelName,
          focus_arc: $("wn-arc").value.trim(),
          duration_minutes: Number($("wn-duration").value),
          style: $("wn-style").value,
          language: $("wn-lang").value,
          sample_style: $("wn-sample").value.trim(),
          target_wpm: Number($("wn-wpm").value || 150),
          include_seo: $("wn-include-seo").checked,
        }),
      });
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || "Failed to start web novel stream.");
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buf = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        const parts = buf.split("\n\n");
        buf = parts.pop() || "";

        for (const chunk of parts) {
          const evMatch = chunk.match(/^event:\s*(.+)$/m);
          const dataMatch = chunk.match(/^data:\s*(.+)$/m);
          if (!evMatch || !dataMatch) continue;
          const ev = evMatch[1].trim();
          const data = JSON.parse(dataMatch[1]);

          if (ev === "status") {
            $("wn-progress-title").textContent = data.message || "Working...";
          } else if (ev === "plan") {
            totalCount = data.chapter_count || 1;
            targetWords = data.total_target_words || targetWords;
            $("wn-premise-text").textContent = data.premise || "";
            $("wn-premise-box").classList.remove("hidden");
            renderWebNovelMetrics(0, totalCount, 0, targetWords, data.model_used);
            $("wn-live-stats").textContent = `0 / ${totalCount} chapters • Target ~${targetWords.toLocaleString()} words`;
            $("wn-bar-fill").style.width = "10%";
          } else if (ev === "chapter_start") {
            $("wn-progress-title").textContent = `Writing Part ${data.number} of ${data.total}: ${data.title}`;
          } else if (ev === "chapter_done") {
            chapters.push(data);
            totalWords += data.word_count || 0;
            const pct = Math.min(94, 10 + Math.round((chapters.length / totalCount) * 80));
            $("wn-bar-fill").style.width = `${pct}%`;
            $("wn-live-stats").textContent = `${chapters.length} / ${totalCount} chapters • ${totalWords.toLocaleString()} words written`;
            $("wn-chapters-list").insertAdjacentHTML("beforeend", renderWebNovelChapterCard(data));
            $("wn-full-text").textContent = chapters.map((c) => c.text).join("\n\n");
            renderWebNovelMetrics(chapters.length, totalCount, totalWords, targetWords);
            state.currentWebNovelRecord = {
              title: `Novel: ${novelName}`,
              data: { novel_name: novelName, duration_minutes: Number($("wn-duration").value), chapters, full_script: $("wn-full-text").textContent, total_words: totalWords, youtube_seo: currentSeo },
            };
          } else if (ev === "seo_done") {
            currentSeo = data;
            renderWebNovelSeo(data);
          } else if (ev === "done") {
            $("wn-bar-fill").style.width = "100%";
            renderWebNovelRecord(data);
            toast(`Done! ${totalWords.toLocaleString()} words saved locally!`);
          } else if (ev === "error") {
            throw new Error(data.detail || "Generation error.");
          }
        }
      }
    } catch (err) {
      if (err.name !== "AbortError") {
        errEl.textContent = err.message;
        errEl.classList.remove("hidden");
      }
    } finally {
      state.wnAbort = null;
      btn.disabled = false;
      stopBtn.classList.add("hidden");
      prog.classList.add("hidden");
    }
  });

  $("btn-copy-wn-full").addEventListener("click", () => {
    const txt = $("wn-full-text").textContent || "";
    if (txt) copyText(txt, "Full narration script copied!");
  });

  $("btn-copy-wn-full-inline").addEventListener("click", () => {
    const txt = $("wn-full-text").textContent || "";
    if (txt) copyText(txt, "Full VO copied!");
  });

  $("btn-copy-wn-captions").addEventListener("click", () => {
    const txt = $("wn-full-text").textContent || "";
    if (txt) copyText(clientQuickCaptions(txt, 5), "Subtitle lines copied for CapCut!");
  });

  $("btn-wn-fix-vo").addEventListener("click", async () => {
    const raw = ($("wn-full-text").textContent || "").trim();
    if (!raw) return;
    const btn = $("btn-wn-fix-vo");
    const orig = btn.innerHTML;
    btn.disabled = true;
    btn.textContent = "Converting...";
    try {
      const res = await fetch("/api/manhwa/smooth", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          raw_script: raw.slice(0, 6000),
          style: $("wn-style").value,
          language: $("wn-lang").value,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Conversion failed.");
      $("wn-full-text").textContent = data.smoothed_script || raw;
      renderVoAuditCard("wn-vo-audit-card", data.vo_audit);
      toast("Converted into clean video voiceover!");
    } catch (err) {
      toast(err.message);
    } finally {
      btn.disabled = false;
      btn.innerHTML = orig;
    }
  });

  $("btn-export-wn-txt").addEventListener("click", () => {
    const txt = $("wn-full-text").textContent || "";
    if (!txt) return;
    const name = (state.currentWebNovelRecord?.data?.novel_name || "web_novel").replace(/[^a-z0-9]+/gi, "_").toLowerCase();
    const blob = new Blob([txt], { type: "text/plain" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${name}_narration.txt`;
    a.click();
    URL.revokeObjectURL(url);
  });

  $("btn-export-wn-md").addEventListener("click", () => {
    const rec = state.currentWebNovelRecord;
    if (!rec) return;
    const d = rec.data || {};
    const chMd = (d.chapters || []).map((c) => `## [${c.time_range || c.timestamp}] Part ${c.number}: ${c.title}\n\n${c.text}`).join("\n\n---\n\n");
    const md = `# ${d.novel_name || rec.title} (${d.duration_minutes || ""} min)\n\n${d.premise || ""}\n\n${chMd}\n`;
    const name = (d.novel_name || "web_novel").replace(/[^a-z0-9]+/gi, "_").toLowerCase();
    const blob = new Blob([md], { type: "text/markdown" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${name}_narration.md`;
    a.click();
    URL.revokeObjectURL(url);
  });

  // MANHWA AI BOT CO-PILOT
  function getActiveBotContext() {
    if (!$("bot-use-context").checked) return null;
    const mw = state.currentManhwaRecord?.data;
    if (mw && mw.manhwa_name) {
      const variants = mw.script_variants || [];
      const activeVo = variants[state.activeManhwaVariantIndex || 0]?.script || mw.clean_vo_script || "";
      return {
        manhwa_name: mw.manhwa_name,
        style: mw.input?.style || "",
        premise: mw.premise_summary || "",
        script: activeVo,
      };
    }
    const wn = state.currentWebNovelRecord?.data;
    if (wn && wn.novel_name) {
      return {
        manhwa_name: wn.novel_name,
        style: wn.style || "",
        premise: wn.premise || "",
        script: (wn.full_script || "").slice(0, 2200),
      };
    }
    return null;
  }

  function syncBotContextLabel() {
    const lbl = $("bot-context-label");
    if (!lbl) return;
    const mw = state.currentManhwaRecord?.data;
    const wn = state.currentWebNovelRecord?.data;
    if (mw && mw.manhwa_name) {
      lbl.innerHTML = `Attached script context: <strong>${esc(mw.manhwa_name)}</strong> (Manhwa)`;
    } else if (wn && wn.novel_name) {
      lbl.innerHTML = `Attached script context: <strong>${esc(wn.novel_name)}</strong> (Web Novel)`;
    } else {
      lbl.textContent = "Attach active Manhwa script context (none loaded yet — still works for any question!)";
    }
  }

  function formatBotText(text) {
    return esc(text)
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/`([^`]+)`/g, "<code>$1</code>");
  }

  function appendBotMessage(role, text, modelName = "") {
    const box = $("bot-messages");
    const div = document.createElement("div");
    div.className = `bot-msg ${role}`;
    const safeCopy = JSON.stringify(text).replace(/"/g, "&quot;");
    const metaLabel = role === "user" ? "You" : `🤖 CreatorKit Bot${modelName ? ` • ${esc(modelName)}` : ""}`;
    div.innerHTML = `
      <div class="bot-msg-meta">
        <span>${metaLabel}</span>
        ${role === "assistant" ? `<button type="button" class="btn btn-ghost btn-xs" onclick="window.__copyStr(${safeCopy})">Copy</button>` : ""}
      </div>
      <div class="bot-msg-body">${formatBotText(text)}</div>
    `;
    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
  }

  async function sendBotMessage(overrideText = null) {
    const input = $("bot-input");
    const text = (overrideText !== null ? overrideText : input.value).trim();
    if (!text) return;
    if (overrideText === null) input.value = "";

    appendBotMessage("user", text);
    state.botHistory.push({ role: "user", content: text });

    const sendBtn = $("btn-bot-send");
    sendBtn.disabled = true;

    const typing = document.createElement("div");
    typing.className = "bot-msg assistant";
    typing.innerHTML = `<div class="bot-msg-meta"><span>🤖 CreatorKit Bot</span></div><div class="bot-typing"><span></span><span></span><span></span></div>`;
    $("bot-messages").appendChild(typing);
    $("bot-messages").scrollTop = $("bot-messages").scrollHeight;

    try {
      const res = await fetch("/api/assistant/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          messages: state.botHistory,
          context: getActiveBotContext(),
        }),
      });
      const data = await res.json();
      typing.remove();
      if (!res.ok) throw new Error(data.detail || "Bot request failed.");
      const reply = data.reply || "No response received.";
      state.botHistory.push({ role: "assistant", content: reply });
      appendBotMessage("assistant", reply, data.model_used || "");
    } catch (err) {
      typing.remove();
      appendBotMessage("assistant", `Error: ${err.message}`);
    } finally {
      sendBtn.disabled = false;
      input.focus();
    }
  }

  $("btn-bot-send").addEventListener("click", () => sendBotMessage());
  $("bot-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendBotMessage();
    }
  });
  document.querySelectorAll("#bot-quick-chips .chip").forEach((chip) => {
    chip.addEventListener("click", () => sendBotMessage(chip.dataset.prompt));
  });
  $("btn-bot-clear").addEventListener("click", () => {
    state.botHistory = [];
    $("bot-messages").innerHTML = `
      <div class="bot-msg assistant">
        <div class="bot-msg-meta"><span>🤖 CreatorKit Bot</span></div>
        <div class="bot-msg-body">Chat cleared! Ask me anything about panels, SFX, transitions, hooks, thumbnails, SEO, or similar manhwa.</div>
      </div>`;
    toast("Chat cleared");
  });
  $("btn-ask-bot-from-mw").addEventListener("click", () => {
    switchView("bot-view");
    syncBotContextLabel();
    const name = state.currentManhwaRecord?.data?.manhwa_name || "this manhwa";
    $("bot-input").focus();
    toast(`${name} loaded into AI Bot!`);
  });

  // VIDEO ANALYZER
  const dz = $("video-dropzone");
  const fileInput = $("video-file-input");

  function setSelectedVideo(file) {
    state.selectedVideoFile = file;
    if (file) {
      const mb = (file.size / (1024 * 1024)).toFixed(1);
      $("drop-title").textContent = file.name;
      $("drop-sub").textContent = `${mb} MB • Ready for local analysis`;
      $("btn-analyze-video").disabled = false;
    } else {
      $("drop-title").textContent = "Drop your video here or click to browse";
      $("drop-sub").textContent = "MP4, MOV, MKV, WEBM, AVI — processed 100% locally on your PC";
      $("btn-analyze-video").disabled = true;
    }
  }

  dz.addEventListener("click", () => fileInput.click());
  fileInput.addEventListener("change", () => setSelectedVideo(fileInput.files[0]));
  dz.addEventListener("dragover", (e) => {
    e.preventDefault();
    dz.classList.add("dragover");
  });
  dz.addEventListener("dragleave", () => dz.classList.remove("dragover"));
  dz.addEventListener("drop", (e) => {
    e.preventDefault();
    dz.classList.remove("dragover");
    if (e.dataTransfer.files[0]) setSelectedVideo(e.dataTransfer.files[0]);
  });

  $("btn-analyze-video").addEventListener("click", async () => {
    if (!state.selectedVideoFile) return;
    const errEl = $("video-error");
    errEl.classList.add("hidden");
    const btn = $("btn-analyze-video");
    const prog = $("video-progress");
    btn.disabled = true;
    prog.classList.remove("hidden");
    const stopVideoSteps = animateStepPills("video-step-pills", 4800);

    const form = new FormData();
    form.append("file", state.selectedVideoFile);
    form.append("whisper_model", $("video-whisper").value);
    form.append("niche_hint", $("video-niche").value.trim());
    form.append("tone_hint", $("video-tone").value.trim());
    form.append("use_vision", $("video-use-vision").checked ? "true" : "false");
    form.append("skip_ai_seo", $("video-skip-ai").checked ? "true" : "false");

    try {
      const res = await fetch("/api/videos/analyze", { method: "POST", body: form });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Video analysis failed.");
      renderVideoRecord(data);
      toast("Video analysis complete!");
    } catch (err) {
      errEl.textContent = err.message;
      errEl.classList.remove("hidden");
    } finally {
      stopVideoSteps();
      btn.disabled = false;
      prog.classList.add("hidden");
    }
  });

  function renderVideoRecord(record) {
    state.currentVideoRecord = record;
    const d = record.data || {};
    const meta = d.metadata || {};
    const vis = d.visuals || {};
    const sil = d.silence || {};
    const tr = d.transcript || {};
    const ai = d.ai || null;
    const audit = ai?.retention_audit || {};
    const score = audit.retention_score ?? d.baseline_score ?? 0;

    $("video-results").classList.remove("hidden");

    const warn = $("video-ai-warning");
    if (d.ai_warning) {
      warn.textContent = `Local AI SEO skipped/offline: ${d.ai_warning} (Your local Whisper transcript, keyframes, and pacing metrics are still ready below!)`;
      warn.classList.remove("hidden");
    } else {
      warn.classList.add("hidden");
    }

    $("video-metrics-grid").innerHTML = `
      <div class="metric-card"><div class="metric-label">Retention Score</div><div class="metric-value good" id="video-score-val">0/100</div></div>
      <div class="metric-card"><div class="metric-label">Duration</div><div class="metric-value">${esc(meta.duration_formatted || "00:00")}</div></div>
      <div class="metric-card"><div class="metric-label">Speech Pace</div><div class="metric-value accent">${esc(d.wpm ?? 0)} WPM</div></div>
      <div class="metric-card"><div class="metric-label">Scene Cuts / Min</div><div class="metric-value">${esc(vis.cuts_per_minute ?? 0)}</div></div>
      <div class="metric-card"><div class="metric-label">Silence Ratio</div><div class="metric-value">${esc(sil.silence_ratio_pct ?? 0)}%</div></div>
      <div class="metric-card"><div class="metric-label">Visual Energy</div><div class="metric-value" style="font-size:16px; margin-top:6px;">${esc(vis.visual_energy || "—")}</div></div>
    `;
    animateCounter($("video-score-val"), score, "/100");

    // YouTube SEO tab
    const yt = ai?.youtube_seo;
    if (yt) {
      const chaptersText = (yt.chapters || []).map((c) => `${c.timestamp} ${c.label}`).join("\n");
      const fullDesc = `${yt.description || ""}${chaptersText ? `\n\nChapters:\n${chaptersText}` : ""}`;
      const tagsStr = (yt.tags || []).join(", ");

      $("yt-seo-content").innerHTML = `
        <div class="subcard">
          <div class="subcard-label">5 High-CTR Humanized Titles</div>
          <div class="stack-sm">
            ${(yt.titles || [])
              .map(
                (t) => `
              <div class="copy-row">
                <div><span class="style-tag">${esc(t.style || "Title")}</span><span class="copy-text">${esc(t.title || "")}</span></div>
                <button class="btn btn-ghost btn-xs" onclick="window.__copyStr(${JSON.stringify(t.title || "").replace(/"/g, "&quot;")})">Copy</button>
              </div>`
              )
              .join("")}
          </div>
        </div>

        <div class="subcard">
          <div class="subcard-head">
            <span class="subcard-label">SEO Description + Timestamped Chapters</span>
            <button class="btn btn-ghost btn-xs" onclick="window.__copyStr(${JSON.stringify(fullDesc).replace(/"/g, "&quot;")})">Copy Description</button>
          </div>
          <div class="pre-wrap">${esc(fullDesc)}</div>
        </div>

        <div class="subcard">
          <div class="subcard-head">
            <span class="subcard-label">YouTube Tags (Comma-Ready)</span>
            <button class="btn btn-ghost btn-xs" onclick="window.__copyStr(${JSON.stringify(tagsStr).replace(/"/g, "&quot;")})">Copy All Tags</button>
          </div>
          <div class="tag-cloud">${(yt.tags || []).map((t) => `<span class="tag-pill">${esc(t)}</span>`).join("")}</div>
        </div>

        <div class="row-2">
          <div class="subcard">
            <div class="subcard-label">Thumbnail Concepts</div>
            <ul class="clean-list">
              ${(yt.thumbnail_ideas || []).map((th) => `<li><strong>"${esc(th.text_overlay || "")}"</strong> — ${esc(th.concept || "")}</li>`).join("") || "<li class='muted'>—</li>"}
            </ul>
          </div>
          <div class="subcard">
            <div class="subcard-head">
              <span class="subcard-label">Pinned Comment Idea</span>
              <button class="btn btn-ghost btn-xs" onclick="window.__copyStr(${JSON.stringify(yt.pinned_comment || "").replace(/"/g, "&quot;")})">Copy</button>
            </div>
            <p>${esc(yt.pinned_comment || "—")}</p>
          </div>
        </div>
      `;
    } else {
      $("yt-seo-content").innerHTML = `<div class="empty-state"><p>Connect a local AI model (Ollama or LM Studio) and re-run to generate YouTube titles, description, chapters, and tags.</p></div>`;
    }

    // Instagram Captions tab
    const ig = ai?.instagram;
    if (ig) {
      const allTags = [
        ...(ig.hashtags?.niche || []),
        ...(ig.hashtags?.mid || []),
        ...(ig.hashtags?.broad || []),
      ];
      const allTagsStr = allTags.join(" ");

      $("ig-seo-content").innerHTML = `
        ${ig.on_screen_hook_text ? `<div class="subcard"><div class="subcard-label">Cover Frame / On-Screen Hook Text</div><p style="font-size:17px; font-weight:700;">"${esc(ig.on_screen_hook_text)}"</p></div>` : ""}
        <div class="stack">
          ${(ig.captions || [])
            .map((c) => {
              const fullCap = `${c.body || ""}${c.cta ? `\n\n${c.cta}` : ""}`;
              const fullWithTags = `${fullCap}\n\n${allTagsStr}`.trim();
              return `
            <div class="subcard">
              <div class="subcard-head">
                <span class="subcard-label">${esc(c.style || "Caption")}</span>
                <div style="display:flex; gap:6px;">
                  <button class="btn btn-ghost btn-xs" onclick="window.__copyStr(${JSON.stringify(fullCap).replace(/"/g, "&quot;")})">Copy Caption</button>
                  <button class="btn btn-ghost btn-xs" onclick="window.__copyStr(${JSON.stringify(fullWithTags).replace(/"/g, "&quot;")})">Copy + Hashtags</button>
                </div>
              </div>
              <div class="pre-wrap">${esc(fullCap)}</div>
            </div>`;
            })
            .join("")}
        </div>
        <div class="subcard" style="margin-top:12px;">
          <div class="subcard-head">
            <span class="subcard-label">Tiered Hashtags (Niche + Mid + Broad)</span>
            <button class="btn btn-ghost btn-xs" onclick="window.__copyStr(${JSON.stringify(allTagsStr).replace(/"/g, "&quot;")})">Copy Hashtags</button>
          </div>
          <div class="tag-cloud">${allTags.map((h) => `<span class="tag-pill hash">${esc(h)}</span>`).join("")}</div>
        </div>
      `;
    } else {
      $("ig-seo-content").innerHTML = `<div class="empty-state"><p>Connect a local AI model to generate humanized Instagram captions and hashtags.</p></div>`;
    }

    // Retention audit tab
    $("retention-audit-content").innerHTML = `
      <div class="subcard">
        <div class="subcard-label">Detected Niche &amp; Summary</div>
        <p><strong>${esc(audit.detected_niche || d.niche_hint || "General")}</strong> — ${esc(audit.one_line_summary || "Local pacing & audio metrics extracted successfully.")}</p>
      </div>
      <div class="subcard">
        <div class="subcard-label">First 3–5 Seconds Hook Verdict</div>
        <p>${esc(audit.hook_verdict || "Keep your opening punchy — skip greetings and jump straight into tension or payoff.")}</p>
        ${audit.rewritten_hook ? `<p class="muted" style="margin-top:8px;"><strong>Stronger Hook Idea:</strong> "${esc(audit.rewritten_hook)}"</p>` : ""}
      </div>
      <div class="row-2">
        <div class="subcard">
          <div class="subcard-label">What's Working</div>
          <ul class="clean-list">${(audit.strengths || [`Speech pace: ${d.wpm ?? 0} WPM`, `${vis.cuts_per_minute ?? 0} visual cuts per minute`]).map((s) => `<li>${esc(s)}</li>`).join("")}</ul>
        </div>
        <div class="subcard">
          <div class="subcard-label">Timestamped Retention Fixes</div>
          <ul class="clean-list">${(audit.fixes || []).map((f) => `<li><code style="color:var(--teal);">[${esc(f.timestamp)}]</code> <strong>${esc(f.issue)}</strong> — ${esc(f.fix)}</li>`).join("") || "<li class='muted'>No major drop-off issues flagged.</li>"}</ul>
        </div>
      </div>
    `;

    // Keyframes tab
    const vsBox = $("vision-summary-box");
    if (ai?.visual_summary) {
      vsBox.innerHTML = `<div class="subcard-label">Vision Model Observations (${esc(ai.vision_model_used || "")})</div><div class="pre-wrap">${esc(ai.visual_summary)}</div>`;
      vsBox.classList.remove("hidden");
    } else {
      vsBox.classList.add("hidden");
    }
    $("keyframe-grid").innerHTML = (vis.keyframes || [])
      .map(
        (kf) => `
      <div class="kf-card">
        <img src="${esc(kf.url)}" alt="${esc(kf.label)}" loading="lazy" />
        <div class="kf-meta"><span>${esc(kf.label)}</span><span class="kf-ts">${esc(kf.timestamp)}</span></div>
      </div>`
      )
      .join("") || '<p class="muted">No keyframes extracted.</p>';

    // Transcript tab
    renderTranscriptList(tr.segments || [], "");
  }

  function renderTranscriptList(segments, query) {
    const q = query.trim().toLowerCase();
    const filtered = q ? segments.filter((s) => (s.text || "").toLowerCase().includes(q)) : segments;
    $("transcript-list").innerHTML =
      filtered
        .map((s) => `<div class="tr-row"><span class="tr-ts">${esc(s.timestamp)}</span><span>${esc(s.text)}</span></div>`)
        .join("") || '<p class="muted" style="padding:12px;">No speech segments detected.</p>';
  }

  $("transcript-search").addEventListener("input", (e) => {
    const segs = state.currentVideoRecord?.data?.transcript?.segments || [];
    renderTranscriptList(segs, e.target.value);
  });

  $("btn-copy-transcript").addEventListener("click", () => {
    const text = state.currentVideoRecord?.data?.transcript?.full_text || "";
    if (text) copyText(text, "Transcript copied!");
  });

  // Expose safe copy helper for dynamic buttons
  window.__copyStr = (str) => copyText(str);

  // LIBRARY
  async function loadLibrary() {
    const typeParam = state.libraryFilter === "all" ? "" : `?project_type=${state.libraryFilter}`;
    const res = await fetch(`/api/projects${typeParam}`);
    const items = await res.json();
    const grid = $("library-list");
    if (!items.length) {
      grid.innerHTML = '<div class="empty-state" style="grid-column:1/-1;"><p>No saved projects yet. Generate a script or analyze a video to save it locally!</p></div>';
      return;
    }
    grid.innerHTML = items
      .map(
        (it) => `
      <div class="lib-card">
        <div class="lib-type ${esc(it.type)}">${it.type === "script" ? "Script" : it.type === "manhwa_script" ? "Manhwa Script" : it.type === "web_novel" ? "Web Novel" : "Video Analysis"}</div>
        <div class="lib-title">${esc(it.title)}</div>
        <div class="lib-preview">${esc(it.preview || "")}</div>
        <div class="lib-actions">
          <button class="btn btn-ghost btn-xs" onclick="window.__openProject('${esc(it.id)}')">Open</button>
          <button class="btn btn-danger btn-xs" onclick="window.__deleteProject('${esc(it.id)}')">Delete</button>
        </div>
      </div>`
      )
      .join("");
  }

  document.querySelectorAll(".library-filters .chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      document.querySelectorAll(".library-filters .chip").forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
      state.libraryFilter = chip.dataset.filter;
      loadLibrary();
    });
  });

  $("btn-refresh-library").addEventListener("click", loadLibrary);

  window.__openProject = async (id) => {
    const res = await fetch(`/api/projects/${id}`);
    if (!res.ok) return;
    const rec = await res.json();
    if (rec.type === "script") {
      renderScriptRecord(rec);
      switchView("script-view");
    } else if (rec.type === "manhwa_script") {
      renderManhwaRecord(rec);
      switchView("manhwa-view");
    } else if (rec.type === "web_novel") {
      renderWebNovelRecord(rec);
      switchView("webnovel-view");
    } else {
      renderVideoRecord(rec);
      switchView("video-view");
    }
  };

  window.__deleteProject = async (id) => {
    await fetch(`/api/projects/${id}`, { method: "DELETE" });
    toast("Deleted from local library");
    loadLibrary();
  };

  // Theme Toggle (Light / Dark Mode)
  const themeBtn = $("btn-theme-toggle");
  function syncThemeUI() {
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";
    $("theme-icon").textContent = isDark ? "☀️" : "🌙";
    $("theme-label").textContent = isDark ? "Light Mode" : "Dark Mode";
  }
  syncThemeUI();
  themeBtn.addEventListener("click", () => {
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";
    if (isDark) {
      document.documentElement.removeAttribute("data-theme");
      localStorage.setItem("ck-theme", "light");
    } else {
      document.documentElement.setAttribute("data-theme", "dark");
      localStorage.setItem("ck-theme", "dark");
    }
    syncThemeUI();
  });

  // Initial load
  refreshStatus();
})();
