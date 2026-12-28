(() => {
  const state = {
    currentScriptRecord: null,
    currentManhwaRecord: null,
    currentVideoRecord: null,
    selectedVideoFile: null,
    libraryFilter: "all",
    status: null,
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

    // Titles & IG
    $("manhwa-titles-list").innerHTML = (d.titles || [])
      .map(
        (t) => `
      <div class="copy-row">
        <span class="copy-text">${esc(t)}</span>
        <button class="btn btn-ghost btn-xs" onclick="window.__copyStr(${JSON.stringify(t).replace(/"/g, "&quot;")})">Copy</button>
      </div>`
      )
      .join("");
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
        <div class="lib-type ${esc(it.type)}">${it.type === "script" ? "Script" : it.type === "manhwa_script" ? "Manhwa Script" : "Video Analysis"}</div>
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

  // Initial load
  refreshStatus();
})();
