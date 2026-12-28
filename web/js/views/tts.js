/* RVC Portable — Voce: onda con sezioni reali cliccabili + barra chunk numerata. */
import { h, div, clear } from "../core/dom.js";
import { t } from "../core/i18n.js";
import { endpoints } from "../core/api.js";
import { card, btn, badge, emptyState, helpTip } from "../components/ui.js";
import { toast } from "../components/toast.js";
import { confirmModal } from "../components/modal.js";
import { downloadBlob } from "../core/dom.js";

function fmtTime(seconds) {
  const total = Math.max(0, Math.floor(Number(seconds) || 0));
  return Math.floor(total / 60) + ":" + String(total % 60).padStart(2, "0");
}

export const ttsView = {
  id: "tts",
  titleKey: "nav.tts",

  async mount(root) {
    let projects = [];
    let current = null;
    let runtime = null;
    let componentItems = [];
    let modelData = { models: [], indexes: [] };
    let selectedChunkId = null;
    let previewUrl = "";
    let audioCtx = null;
    let audioBuffer = null;
    let segments = [];
    let previewLane = "final";
    let timer = null;
    let lastGuide = null;
    const takeCache = new Map();

    const title = h("h1", { class: "view-title", tabindex: "-1", text: t("tts.title") });
    const subtitle = h("p", { class: "view-subtitle", text: t("tts.subtitle") });
    const header = div("view-header", div("view-heading", title, subtitle),
      div("view-actions", btn(t("common.refresh"), { variant: "ghost", iconName: "refresh", onClick: () => loadAll() })));
    const runtimeHost = div("tts-runtime");
    const projectsHost = div("tts-projects");
    const editorHost = div("tts-editor");
    root.append(header, runtimeHost, projectsHost, editorHost);

    function variantCaps() {
      if (!runtime || !current || !current.tts) return null;
      return (runtime.variants || []).find((item) => item.variant_id === current.tts.variant_id) || null;
    }

    function runtimeReadyFor(variant) {
      if (!runtime || !runtime.runtime) return false;
      if (variant && variant.runtime === "sidecar312") {
        const sidecar = runtime.runtime.sidecar312 || {};
        return Boolean(sidecar.available);
      }
      return Boolean(runtime.runtime.available);
    }

    function renderRuntime() {
      clear(runtimeHost);
      if (!runtime) return;
      const ok = runtime.runtime && runtime.runtime.available;
      const sidecar = (runtime.runtime && runtime.runtime.sidecar312) || { available: false };
      const needsSidecar = (runtime.variants || []).some((item) => item.runtime === "sidecar312");
      const missing = (runtime.variants || []).filter((item) => !item.model_installed);
      runtimeHost.hidden = ok && (!needsSidecar || sidecar.available) && missing.length === 0;
      if (runtimeHost.hidden) return;
      const rows = h("ul", { class: "component-list" });
      missing.forEach((item) => {
        const comp = componentItems.find((c) => c.id === item.component_id) || {};
        const busy = comp.status === "downloading";
        rows.appendChild(h("li", { class: "component-row" },
          div("component-main",
            h("span", { class: "component-name", text: item.label }),
            h("span", { class: "field-hint", text: comp.size_bytes ? " · " + Math.round(comp.size_bytes / 1048576) + " MB" : "" }),
            busy ? badge(t("components.downloading") + " " + Math.round(comp.progress || 0) + "%", "info") : badge(t("components.missing"), "warn")),
          item.downloadable === false
            ? badge(t("tts.notAvailable"), "info")
            : btn(t("components.download"), {
                variant: "secondary", disabled: busy,
                onClick: async () => {
                  try {
                    await endpoints.componentDownload(item.component_id);
                    toast.info(t("components.downloadStarted"));
                    schedulePoll();
                  } catch (err) { toast.error(err); }
                },
              })
        ));
      });
      const hw = runtime.hardware || {};
      runtimeHost.appendChild(card({
        title: t("tts.runtimeTitle"),
        children: [
          h("p", { class: "field-hint", text: t("tts.profileLine", { profile: hw.profile || "?", vram: hw.vram_gb || 0, ram: hw.ram_gb || 0, lfm: hw.lfm_model || "-" }) }),
          div("status-row", h("span", { class: "status-dot dot-" + (ok ? "ok" : "bad") }),
            h("span", { class: "status-value", text: ok ? t("tts.runtimeReady") : t("tts.runtimeMissing") })),
          needsSidecar ? div("status-row", h("span", { class: "status-dot dot-" + (sidecar.available ? "ok" : "bad") }),
            h("span", { class: "status-value", text: sidecar.available ? t("tts.runtimeSidecarReady") : t("tts.runtimeSidecar") + " · " + t("tts.runtimeMissing") })) : null,
          needsSidecar && !sidecar.available ? h("p", { class: "field-hint", text: sidecar.error || t("tts.runtimeSidecarMissing") }) : null,
          h("p", { class: "field-hint", text: ok ? t("tts.modelsHint") : (runtime.runtime.error || t("tts.runtimeHint")) }),
          rows,
        ],
      }));
    }

    function schedulePoll() {
      if (timer) clearTimeout(timer);
      timer = setTimeout(async () => {
        await loadAll();
        if (componentItems.some((item) => item.status === "downloading")) schedulePoll();
      }, 1500);
    }

    async function loadAll() {
      try {
        runtime = await endpoints.ttsRuntime();
        try { modelData = await endpoints.models(); } catch (_err) { modelData = { models: [], indexes: [] }; }
        try { componentItems = (await endpoints.components()).components || []; } catch (_err) { componentItems = []; }
        renderRuntime();
        projects = (await endpoints.ttsProjects()).projects || [];
        if (current) {
          try { current = (await endpoints.ttsGet(current.id)).project; } catch (_err) { current = null; }
        } else if (projects.length) {
          current = (await endpoints.ttsGet(projects[0].id)).project;
        }
        renderProjects();
        renderEditor();
      } catch (err) {
        runtimeHost.appendChild(emptyState({ iconName: "alert", title: t("tts.unavailable"), text: String(err.message || err) }));
      }
    }

    function renderProjects() {
      clear(projectsHost);
      const nameInput = h("input", { class: "input", type: "text", id: "tts-new-name", placeholder: t("tts.nameExample"), autocomplete: "off" });
      const variantSelect = h("select", { class: "select", id: "tts-new-variant" });
      const variants = (runtime ? runtime.variants || [] : []);
      variants.forEach((item) => {
        const opt = h("option", { value: item.variant_id, text: item.label + (item.model_installed ? "" : " — " + t("tts.modelMissing")) });
        opt.title = (item.description || "") + (item.license ? " [" + item.license + "]" : "");
        opt.disabled = !item.model_installed;
        variantSelect.appendChild(opt);
      });
      const preferred = Array.from(variantSelect.options).find((o) => !o.disabled && o.value.includes("customvoice"));
      if (preferred) variantSelect.value = preferred.value;
      const variantHelp = h("p", { class: "field-hint", id: "tts-new-variant-help" });
      const variantNote = (item) => {
        if (!item) return "";
        if (item.supports_inline_tags) return t("tts.variantChatterboxHelp");
        if (item.supports_instruct && item.requires_instruction) return t("tts.variantDesignHelp");
        if (item.supports_instruct && item.speakers && item.speakers.length) return t("tts.variantCustomHelp");
        if (item.engine_id === "audio8") return t("tts.variantAudio8Help");
        if (item.engine_id === "lfm3-audio") return t("tts.variantLfmHelp");
        return t("tts.variantBaseHelp");
      };
      const updateVariantHelp = () => {
        const item = variants.find((x) => x.variant_id === variantSelect.value);
        variantHelp.textContent = item ? variantNote(item) + (item.description ? " " + item.description : "") : "";
      };
      variantSelect.addEventListener("change", updateVariantHelp);
      updateVariantHelp();
      const scriptInput = h("textarea", { class: "input tts-script", id: "tts-new-script", rows: "5", placeholder: t("tts.scriptPlaceholder"), "aria-describedby": "tts-new-script-help", "aria-required": "true" });
      const errorLine = h("p", { class: "tts-form-error", role: "alert", hidden: true });
      const error = (message, field) => {
        errorLine.textContent = message;
        errorLine.hidden = false;
        if (field) field.focus({ preventScroll: false });
      };
      const submitProject = async () => {
        errorLine.hidden = true;
        const script = scriptInput.value.trim();
        if (!script) { error(t("tts.createRequiredScript"), scriptInput); return; }
        const stamp = new Date().toLocaleString("it-IT", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
        const name = nameInput.value.trim() || t("tts.defaultProjectName", { when: stamp });
        try {
          const data = await endpoints.ttsCreate({ name, script, variant_id: variantSelect.value, split: true });
          current = data.project;
          selectedChunkId = null;
          await loadAll();
          toast.success(t("tts.created"));
        } catch (err) { error(String(err.message || t("tts.createFailed"))); }
      };
      nameInput.addEventListener("input", () => { errorLine.hidden = true; });
      scriptInput.addEventListener("input", () => { errorLine.hidden = true; });
      scriptInput.addEventListener("keydown", (event) => {
        if ((event.ctrlKey || event.metaKey) && event.key === "Enter") { event.preventDefault(); form.requestSubmit(); }
      });
      const create = btn(t("tts.create"), { variant: "primary", iconName: "play" });
      create.type = "submit";
      const form = h("form", { class: "tts-new-form", onSubmit: (event) => { event.preventDefault(); submitProject(); } },
        h("div", { class: "tts-new-steps", text: t("tts.newSteps") }),
        h("div", { class: "tts-field" },
          h("label", { class: "field-label", for: "tts-new-name", text: t("tts.nameLabel") }),
          nameInput,
          h("p", { class: "field-hint", text: t("tts.nameHelp") })),
        h("div", { class: "tts-field" },
          h("label", { class: "field-label", for: "tts-new-variant", text: t("tts.variantLabel") }),
          variantSelect,
          variantHelp),
        h("div", { class: "tts-field" },
          h("label", { class: "field-label", for: "tts-new-script", text: t("tts.scriptLabel") }),
          scriptInput,
          h("p", { class: "field-hint", id: "tts-new-script-help", text: t("tts.scriptHelp") })),
        errorLine,
        div("button-row", create));
      const projSelect = h("select", { class: "select", id: "tts-active-project" });
      if (!projects.length) projSelect.appendChild(h("option", { value: "", text: t("tts.noProjects") }));
      projects.forEach((item) => {
        const opt = h("option", { value: item.id, text: item.name });
        if (current && item.id === current.id) opt.selected = true;
        projSelect.appendChild(opt);
      });
      projSelect.addEventListener("change", () => { if (projSelect.value) openProject(projSelect.value); });
      const newProject = h("details", { class: "tts-new" }, h("summary", { text: t("tts.newProject") }), form);
      newProject.open = !projects.length || !current;
      const picker = div("tts-project-picker", h("label", { class: "field-label", for: "tts-active-project", text: t("tts.activeProject") }), projSelect);
      projectsHost.appendChild(div("tts-project-wrap", picker, newProject));
      const goalInput = h("textarea", { class: "input tts-assistant-goal", id: "tts-assistant-goal", rows: "2", placeholder: t("tts.assistantPlaceholder") });
      const assistantResult = div("tts-assistant-result");
      const assistantBtn = btn(t("tts.assistantAsk"), { variant: "secondary", iconName: "sparkles", onClick: async () => {
        assistantResult.replaceChildren();
        assistantBtn.disabled = true;
        try {
          const data = await endpoints.ttsAssistant(goalInput.value.trim());
          const rec = data.recommendation || {};
          const steps = (rec.steps || []).map((s, i) => h("li", { text: s }));
          assistantResult.append(
            h("p", { class: "tts-assistant-line", text: t("tts.assistantResult", { workflow: rec.workflow || "?", engine: rec.engine_label || rec.engine || "?", source: rec.source === "lfm" ? "LFM" : t("tts.guideRules") }) }),
            h("p", { class: "field-hint", text: rec.reason || "" }),
            steps.length ? h("ol", { class: "tts-assistant-steps" }, steps) : null);
          if (rec.installed === false) {
            const download = btn(t("tts.assistantDownload", { name: rec.engine_label || rec.engine }), { variant: "primary", iconName: "download", onClick: async () => {
              try { await endpoints.componentDownload(rec.component_id); toast.success(t("tts.assistantDownloadStarted")); } catch (err) { toast.error(err); }
            } });
            assistantResult.appendChild(div("button-row", download));
          }
        } catch (err) { assistantResult.appendChild(h("p", { class: "tts-form-error", text: String(err.message || err) })); }
        finally { assistantBtn.disabled = false; }
      } });
      const assistantBox = h("section", { class: "tts-assistant", "aria-label": t("tts.assistantTitle") },
        h("p", { class: "field-label", text: t("tts.assistantTitle") }),
        h("p", { class: "field-hint", text: t("tts.assistantHint") }),
        goalInput,
        div("button-row", assistantBtn),
        assistantResult);
      projectsHost.appendChild(assistantBox);
      if (newProject.open) requestAnimationFrame(() => { if (document.body.contains(nameInput)) nameInput.focus({ preventScroll: true }); });
    }

    function drawWave(canvas, playhead) {
      const c = canvas.getContext("2d");
      if (!c) return;
      const dpr = window.devicePixelRatio || 1;
      const w = Math.max(300, canvas.clientWidth || 800);
      const hgt = 170;
      if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(hgt * dpr)) {
        canvas.width = Math.round(w * dpr);
        canvas.height = Math.round(hgt * dpr);
      }
      c.setTransform(dpr, 0, 0, dpr, 0, 0);
      const css = getComputedStyle(document.body);
      const border = css.getPropertyValue("--border").trim() || "#382858";
      const textDim = css.getPropertyValue("--text-dim").trim() || "#cbb8e5";
      const accent = css.getPropertyValue("--accent").trim() || "#7531fe";
      const surface = css.getPropertyValue("--surface-3").trim() || "#251643";
      c.fillStyle = surface;
      c.fillRect(0, 0, w, hgt);
      const total = audioBuffer ? audioBuffer.duration : (segments.length ? segments[segments.length - 1].end_s : 1) || 1;
      segments.forEach((seg) => {
        if (seg.status === "missing") return;
        const x0 = (seg.start_s / total) * w;
        const x1 = (seg.end_s / total) * w;
        const sel = seg.chunk_id === selectedChunkId;
        c.fillStyle = sel ? "rgba(117,49,254,.18)" : (seg.source === "raw" ? "rgba(246,189,82,.08)" : "rgba(117,49,254,.06)");
        c.fillRect(x0, 0, Math.max(1, x1 - x0), hgt);
        c.strokeStyle = border;
        c.beginPath(); c.moveTo(x0 + 0.5, 0); c.lineTo(x0 + 0.5, hgt); c.stroke();
        c.fillStyle = textDim;
        c.font = "11px Segoe UI, sans-serif";
        const idx = (current.chunks || []).findIndex((ch) => ch.id === seg.chunk_id) + 1;
        c.fillText("#" + idx, x0 + 6, hgt - 8);
      });
      if (audioBuffer) {
        const data = audioBuffer.getChannelData(0);
        const step = Math.max(1, Math.floor(data.length / w));
        c.fillStyle = textDim;
        for (let x = 0; x < w; x += 2) {
          let min = 1, max = -1;
          const start = x * step;
          for (let i = 0; i < step; i += Math.max(1, Math.floor(step / 24))) {
            const v = data[start + i] || 0;
            if (v < min) min = v;
            if (v > max) max = v;
          }
          const y1 = (0.5 - max * 0.4) * hgt;
          const y2 = (0.5 - min * 0.4) * hgt;
          c.fillRect(x, y1, 1.5, Math.max(1, y2 - y1));
        }
      }
      if (audioBuffer && playhead != null) {
        const x = Math.min(w, Math.max(0, (playhead / total) * w));
        c.fillStyle = accent;
        c.fillRect(x - 1, 0, 2, hgt);
      }
    }

    function renderEditor() {
      clear(editorHost);
      if (timer) clearTimeout(timer);
      timer = null;
      if (previewUrl) { try { URL.revokeObjectURL(previewUrl); } catch (_err) { /* ignore */ } }
      previewUrl = "";
      segments = [];
      audioBuffer = null;
      if (!current) {
        editorHost.appendChild(emptyState({ iconName: "file-audio", title: t("tts.noProject"), text: t("tts.noProjectHint") }));
        return;
      }
      const project = current;
      const variant = variantCaps();
      if (!selectedChunkId || !(project.chunks || []).some((c) => c.id === selectedChunkId)) {
        selectedChunkId = project.chunks && project.chunks.length ? project.chunks[0].id : null;
      }

      const chunkStrip = div("tts-chunk-strip");
      const chunkPanel = div("tts-chunk-editor");
      const waveCanvas = h("canvas", { class: "tts-waveform", "aria-label": t("tts.waveLabel") });
      const waveOverlay = div("tts-wave-overlay");
      const audioEl = h("audio", { preload: "auto" });
      const timeLabel = h("span", { class: "tts-time", text: "0:00 / 0:00" });
      let raf = null;

      function highlight() {
        (project.chunks || []).forEach((ch) => {
          chunkStrip.querySelector('[data-chunk="' + ch.id + '"]')?.classList.toggle("is-selected", ch.id === selectedChunkId);
          waveOverlay.querySelector('[data-chunk="' + ch.id + '"]')?.classList.toggle("is-selected", ch.id === selectedChunkId);
        });
        drawWave(waveCanvas, audioEl.currentTime || 0);
      }

      function chunkStatusBadge(chunk) {
        if (chunk.status === "converted") return badge(t("tts.converted"), "ok");
        if (chunk.status === "qa_flag") return badge(t("tts.qaFlag"), "warn");
        if (chunk.status === "generated") return badge(t("tts.generated"), "ok");
        return badge(t("tts.missing"), "warn");
      }

      function buildPanel() {
        clear(chunkPanel);
        const chunk = (project.chunks || []).find((c) => c.id === selectedChunkId);
        if (!chunk) {
          chunkPanel.appendChild(h("p", { class: "field-hint", text: t("tts.noChunks") }));
          return;
        }
        const textArea = h("textarea", { class: "input tts-chunk-edit", rows: "3", "aria-label": t("tts.chunkText"), placeholder: t("tts.textPlaceholder") });
        textArea.value = chunk.text || "";
        const ttsInput = h("input", { class: "input", type: "text", value: chunk.tts_text || "", placeholder: t("tts.ttsTextPlaceholder"), "aria-label": t("tts.ttsTextPlaceholder") });
        const lockBtn = btn(chunk.locked ? t("tts.unlock") : t("tts.lock"), {
          variant: "ghost",
          onClick: async () => {
            try {
              current = (await endpoints.ttsChunkPatch(project.id, chunk.id, { locked: !chunk.locked })).project;
              toast.success(chunk.locked ? t("tts.unlocked") : t("tts.lockedDone"));
              renderEditor();
            } catch (err) { toast.error(err); }
          },
        });
        chunkPanel.appendChild(div("tts-chunk-head",
          h("span", { class: "tts-chunk-id", text: t("tts.chunkN", { n: (chunk.order || 0) + 1 }) + " · " + t("tts.chunkHint") }),
          div("tts-chunk-head-actions", chunkStatusBadge(chunk), lockBtn)));
        if (chunk.locked) chunkPanel.appendChild(h("p", { class: "field-hint", text: t("tts.lockedHint") }));
        chunkPanel.appendChild(textArea);
        chunkPanel.appendChild(ttsInput);
        let instructionInput = null;
        if (variant && variant.supports_instruct) {
          instructionInput = h("input", { class: "input", type: "text", value: chunk.instruction || "", placeholder: t("tts.instructionPlaceholder") });
          chunkPanel.appendChild(instructionInput);
        } else if (variant && variant.supports_inline_tags) {
          chunkPanel.appendChild(h("p", { class: "field-hint", text: t("tts.inlineTagsHint") }));
        } else if (variant && variant.engine_id === "lfm3-audio") {
          chunkPanel.appendChild(h("p", { class: "field-hint", text: t("tts.lfmNoInstruct") }));
        } else {
          chunkPanel.appendChild(h("p", { class: "field-hint", text: t("tts.baseNoInstruct") }));
        }
        if (chunk.sample_slot) {
          chunkPanel.appendChild(h("p", { class: "field-hint", text: t("tts.chunkSample", { slot: chunk.sample_slot }) }));
        }
        if (chunk.qa) {
          chunkPanel.appendChild(h("p", { class: "field-hint", text: t("tts.qaLine", { transcript: chunk.qa.transcript, wer: Math.round(chunk.qa.wer * 100) }) }));
        }
        async function save() {
          const fields = { text: textArea.value, tts_text: ttsInput.value || textArea.value };
          if (instructionInput) fields.instruction = instructionInput.value;
          const data = await endpoints.ttsChunkPatch(project.id, chunk.id, fields);
          current = data.project;
        }
        const saveBtn = btn(t("tts.saveChunk"), { variant: "ghost", onClick: async () => {
          try { await save(); toast.success(t("tts.chunkSaved")); renderEditor(); } catch (err) { toast.error(err); }
        } });
        const regen = btn(t("tts.generateChunk"), {
          variant: "primary", iconName: "play", disabled: !runtimeReadyFor(variant),
          onClick: async () => {
            regen.disabled = true;
            try {
              await save();
              const data = await endpoints.ttsChunkSynthesize(project.id, chunk.id, {});
              current = data.project;
              toast.success(t("tts.chunkGenerated"));
              renderEditor();
            } catch (err) { toast.error(err); regen.disabled = false; }
          },
        });
        const rvc = btn(t("tts.convertChunk"), {
          variant: "secondary", iconName: "refresh", disabled: chunk.status === "missing",
          onClick: async () => {
            rvc.disabled = true;
            try {
              await save();
              const data = await endpoints.ttsChunkConvert(project.id, chunk.id, {});
              current = data.project;
              toast.success(t("tts.chunkConverted"));
              renderEditor();
            } catch (err) { toast.error(err); rvc.disabled = false; }
          },
        });
        const qa = btn(t("tts.qaChunk"), {
          variant: "ghost",
          onClick: async () => {
            try {
              const data = await endpoints.ttsChunkQa(project.id, chunk.id);
              current = data.project;
              renderEditor();
            } catch (err) { toast.error(err); }
          },
        });
        const addBtn = btn(t("tts.addChunkAfter"), { variant: "ghost", onClick: async () => {
          try {
            const data = await endpoints.ttsChunkAdd(project.id, chunk.id, "...");
            current = data.project; renderEditor();
          } catch (err) { toast.error(err); }
        } });
        const mergeBtn = btn(t("tts.mergeNext"), { variant: "ghost", disabled: (chunk.order || 0) + 1 >= (project.chunks || []).length, onClick: async () => {
          const ok = await confirmModal({ title: t("tts.mergeNext"), message: t("tts.mergeConfirm"), danger: true, confirmLabel: t("tts.mergeNext") });
          if (!ok) return;
          try {
            const data = await endpoints.ttsChunkMerge(project.id, chunk.id);
            current = data.project; selectedChunkId = chunk.id; renderEditor();
          } catch (err) { toast.error(err); }
        } });
        chunkPanel.appendChild(div("button-row tts-chunk-actions", saveBtn, regen, rvc, qa, addBtn, mergeBtn));

        /* take disponibili: doppia onda per confrontare la prosodia */
        const takes = (chunk.takes || []).slice().reverse();
        const takesBox = div("tts-takes tts-subsection");
        takesBox.appendChild(h("p", { class: "field-hint", text: t("tts.takes") + (takes.length ? "" : " — " + t("tts.noTakes")) }));
        const activeTake = takes.find((x) => x.id === chunk.active_take) || null;
        let candidateId = takes.find((x) => x.id !== chunk.active_take)?.id || null;
        const player = new Audio();
        let playerUrl = "";
        function stopPlayer() {
          try { player.pause(); } catch (_err) { /* ignore */ }
          if (playerUrl) { try { URL.revokeObjectURL(playerUrl); } catch (_err) { /* ignore */ } playerUrl = ""; }
        }
        function ctx() {
          if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
          return audioCtx;
        }
        async function loadTake(takeId) {
          const cacheKey = project.id + ":" + chunk.id + ":" + takeId;
          if (takeCache.has(cacheKey)) return takeCache.get(cacheKey);
          const blob = await endpoints.ttsTakeAudio(project.id, chunk.id, takeId, "raw");
          const buffer = await ctx().decodeAudioData((await blob.arrayBuffer()).slice(0));
          const entry = { blob, buffer };
          takeCache.set(cacheKey, entry);
          return entry;
        }
        function drawTakeWave(canvas, buffer) {
          const c = canvas.getContext("2d");
          if (!c) return;
          const dpr = window.devicePixelRatio || 1;
          const w = Math.max(120, canvas.clientWidth || 180);
          const hgt = Math.max(36, canvas.clientHeight || 48);
          canvas.width = Math.round(w * dpr);
          canvas.height = Math.round(hgt * dpr);
          c.setTransform(dpr, 0, 0, dpr, 0, 0);
          const css = getComputedStyle(document.body);
          c.fillStyle = css.getPropertyValue("--surface-3").trim() || "#251643";
          c.fillRect(0, 0, w, hgt);
          if (!buffer) return;
          const data = buffer.getChannelData(0);
          const step = Math.max(1, Math.floor(data.length / w));
          c.fillStyle = css.getPropertyValue("--text-dim").trim() || "#cbb8e5";
          for (let x = 0; x < w; x += 2) {
            let min = 1, max = -1;
            const at = x * step;
            for (let i = 0; i < step; i += Math.max(1, Math.floor(step / 24))) {
              const v = data[at + i] || 0;
              if (v < min) min = v;
              if (v > max) max = v;
            }
            const y1 = (0.5 - max * 0.42) * hgt;
            const y2 = (0.5 - min * 0.42) * hgt;
            c.fillRect(x, y1, 1.4, Math.max(1, y2 - y1));
          }
        }
        function metaText(take) {
          return [take.id, take.label ? "variante " + take.label : "", "seed " + (take.seed == null ? "-" : take.seed), take.rvc_path ? "RVC" : "raw"].filter(Boolean).join(" · ");
        }
        async function playTake(takeId) {
          try {
            stopPlayer();
            const entry = await loadTake(takeId);
            playerUrl = URL.createObjectURL(entry.blob);
            player.src = playerUrl;
            await player.play();
          } catch (err) { toast.error(err); }
        }
        const compareBox = div("tts-compare tts-subsection");
        compareBox.appendChild(h("p", { class: "field-label", text: t("tts.compareTitle") }));
        compareBox.appendChild(h("p", { class: "field-hint", text: t("tts.compareHint") }));
        const activeCanvas = h("canvas", { class: "tts-take-wave tts-compare-wave", "aria-label": t("tts.inUse") });
        const candidateCanvas = h("canvas", { class: "tts-take-wave tts-compare-wave", "aria-label": t("tts.candidate") });
        const activeMeta = h("span", { class: "tts-take-id", text: activeTake ? t("tts.inUse") + ": " + metaText(activeTake) : t("tts.inUse") });
        const candidateMeta = h("span", { class: "tts-take-id", text: t("tts.candidate") });
        const playActive = btn(t("tts.listen"), { variant: "ghost", iconName: "play", disabled: !activeTake, onClick: () => activeTake && playTake(activeTake.id) });
        const playCandidate = btn(t("tts.listen"), { variant: "ghost", iconName: "play", disabled: true, onClick: () => candidateId && playTake(candidateId) });
        const candidateHint = h("p", { class: "field-hint", text: t("tts.noCandidate") });
        compareBox.appendChild(div("tts-compare-row", div("tts-compare-head", activeMeta, playActive), activeCanvas));
        compareBox.appendChild(div("tts-compare-row", div("tts-compare-head", candidateMeta, playCandidate), candidateCanvas));
        compareBox.appendChild(candidateHint);
        takesBox.appendChild(compareBox);

        async function refreshCompare() {
          stopPlayer();
          if (activeTake) {
            try { drawTakeWave(activeCanvas, (await loadTake(activeTake.id)).buffer); } catch (_err) { drawTakeWave(activeCanvas, null); }
          }
          const candidate = takes.find((x) => x.id === candidateId) || null;
          candidateMeta.textContent = candidate ? t("tts.candidate") + ": " + metaText(candidate) : t("tts.candidate");
          playCandidate.disabled = !candidate;
          candidateCanvas.hidden = !candidate;
          candidateHint.hidden = Boolean(candidate);
          if (candidate) {
            try { drawTakeWave(candidateCanvas, (await loadTake(candidate.id)).buffer); } catch (_err) { drawTakeWave(candidateCanvas, null); }
          }
          takesBox.querySelectorAll(".tts-take-row").forEach((row) => {
            row.classList.toggle("is-compared", row.dataset.take === candidateId);
          });
        }

        takes.forEach((take) => {
          const active = take.id === chunk.active_take;
          const miniWave = h("canvas", { class: "tts-take-wave", "aria-label": t("tts.takeWave") + " " + take.id, title: t("tts.selectTakeWave") });
          miniWave.addEventListener("click", (event) => {
            event.stopPropagation();
            if (active) return;
            candidateId = take.id;
            refreshCompare();
          });
          loadTake(take.id).then((entry) => drawTakeWave(miniWave, entry.buffer)).catch(() => drawTakeWave(miniWave, null));
          const keepBtn = btn(active ? t("tts.active") : t("tts.keepTake"), {
            variant: active ? "ghost" : "secondary",
            disabled: active,
            onClick: async () => {
              try {
                stopPlayer();
                const data = await endpoints.ttsTakeSelect(project.id, chunk.id, take.id);
                current = data.project;
                toast.success(t("tts.takeKept"));
                renderEditor();
              } catch (err) { toast.error(err); }
            },
          });
          const row = div("tts-take-row" + (active ? " is-active" : ""),
            div("tts-take-main",
              h("span", { class: "tts-take-id", text: metaText(take) }),
              take.instruction ? h("span", { class: "field-hint", text: take.instruction }) : null),
            miniWave,
            div("tts-take-actions",
              btn(t("tts.listen"), { variant: "ghost", iconName: "play", onClick: () => playTake(take.id) }),
              keepBtn));
          row.dataset.take = take.id;
          takesBox.appendChild(row);
        });
        chunkPanel.appendChild(takesBox);
        refreshCompare();

        /* variazioni guidate dal feedback */
        const feedback = h("textarea", { class: "input tts-chunk-edit", rows: "2", placeholder: t("tts.feedbackPlaceholder") });
        const scope = h("select", { class: "select" });
        [["auto", t("tts.scopeAuto")], ["all", t("tts.scopeAll")], ["selected", t("tts.scopeSelected")], ["flagged", t("tts.scopeFlagged")]].forEach(([v, label]) => scope.appendChild(h("option", { value: v, text: label })));
        scope.value = "auto";
        const count = h("select", { class: "select" });
        [2, 3, 4].forEach((n) => count.appendChild(h("option", { value: String(n), text: String(n) + " " + t("tts.variantsUnit") })));
        const propose = btn(t("tts.proposeVariations"), {
          variant: "primary",
          onClick: async () => {
            propose.disabled = true;
            propose.textContent = t("tts.generatingVariations");
            try {
              let job = (await endpoints.ttsVariations(project.id, {
                feedback: feedback.value.trim(), scope: scope.value,
                chunk_ids: [chunk.id], count: Number(count.value || 2),
              })).job;
              while (job && (job.status === "queued" || job.status === "running")) {
                await new Promise((resolve) => setTimeout(resolve, 1500));
                job = (await endpoints.ttsJobGet(job.id)).job;
              }
              if (!job || job.status !== "done") throw new Error((job && job.message) || t("tts.jobFailed"));
              current = (await endpoints.ttsGet(project.id)).project;
              lastGuide = job.result && job.result.guide ? job.result.guide : null;
              const res = job.result || {};
              toast.success(t("tts.variationsDone", {
                count: (res.generated || []).length,
                chunks: ((res.guide && res.guide.chunks) || []).length,
                reason: (res.guide && res.guide.reason) || "",
              }));
              renderEditor();
            } catch (err) {
              toast.error(err);
              propose.disabled = false;
              propose.textContent = t("tts.proposeVariations");
            }
          },
        });
        const guideText = lastGuide && lastGuide.hints && lastGuide.hints.length
          ? t("tts.variationGuide") + " (" + (lastGuide.source === "lfm" ? "LFM" : t("tts.guideRules")) + ")" +
            (lastGuide.suggested_engine ? " · " + t("tts.suggestedEngine") + ": " + lastGuide.suggested_engine : "") +
            ": " + lastGuide.hints.join("; ")
          : "";
        chunkPanel.appendChild(div("tts-variations tts-subsection",
          div("tts-label-row", h("span", { class: "field-label", text: t("tts.feedbackLabel") }), helpTip(t("tts.feedbackHelp"))),
          feedback,
          div("tts-variation-row", scope, count, propose),
          guideText ? h("p", { class: "field-hint", text: guideText }) : null));
      }

      const masterArea = h("textarea", { class: "input tts-master-script", id: "tts-master-script", rows: "4", "aria-describedby": "tts-master-hint" });
      masterArea.value = project.script || "";
      const masterError = h("p", { class: "tts-form-error", role: "alert", hidden: true });
      const masterSave = btn(t("tts.saveMaster"), {
        variant: "secondary",
        onClick: async () => {
          const text = masterArea.value.trim();
          if (!text) { masterError.textContent = t("tts.masterRequired"); masterError.hidden = false; masterArea.focus(); return; }
          const ok = await confirmModal({
            title: t("tts.saveMaster"), message: t("tts.saveScriptConfirm"),
            danger: true, confirmLabel: t("tts.saveMaster"),
          });
          if (!ok) return;
          try {
            await endpoints.ttsPatch(project.id, { script: text });
            const data = await endpoints.ttsSplit(project.id, 180);
            current = data.project;
            selectedChunkId = null;
            toast.success(t("tts.masterSaved"));
            renderEditor();
          } catch (err) { masterError.textContent = String(err.message || err); masterError.hidden = false; }
        },
      });
      masterArea.addEventListener("input", () => { masterError.hidden = true; });
      const masterBox = div("tts-master",
        h("label", { class: "field-label", for: "tts-master-script", text: t("tts.masterScript") }),
        masterArea,
        h("p", { class: "field-hint", id: "tts-master-hint", text: t("tts.masterScriptHint") }),
        div("button-row", masterSave),
        masterError);

      function selectChunk(id, seek) {
        selectedChunkId = id;
        highlight();
        buildPanel();
        if (seek && audioBuffer) {
          const seg = segments.find((s) => s.chunk_id === id);
          if (seg && seg.status !== "missing") audioEl.currentTime = seg.start_s;
        }
      }

      /* barra numerata: sempre disponibile */
      (project.chunks || []).forEach((chunk) => {
        const b = h("button", {
          type: "button",
          class: "tts-chunk-chip" + (chunk.status === "missing" || !(chunk.takes || []).length ? " is-missing" : "") + (chunk.locked ? " is-locked" : ""),
          title: (chunk.text || "") + (chunk.locked ? " — " + t("tts.locked") : ""),
          "aria-label": t("tts.chunkN", { n: (chunk.order || 0) + 1 }) + (chunk.locked ? " " + t("tts.locked") : ""),
          text: String((chunk.order || 0) + 1),
        });
        b.dataset.chunk = chunk.id;
        b.addEventListener("click", () => selectChunk(chunk.id, true));
        chunkStrip.appendChild(b);
      });
      if (!(project.chunks || []).length) {
        chunkStrip.appendChild(h("p", { class: "field-hint", text: t("tts.noChunks") }));
      }

      /* trasporto */
      const playBtn = btn(t("tts.play"), {
        variant: "primary", iconName: "play",
        onClick: async () => {
          if (!audioEl.src) return;
          if (audioEl.paused) {
            await audioEl.play();
            const loop = () => {
              if (audioBuffer) drawWave(waveCanvas, audioEl.currentTime);
              if (!audioEl.paused) raf = requestAnimationFrame(loop);
            };
            raf = requestAnimationFrame(loop);
          } else audioEl.pause();
          playBtn.textContent = audioEl.paused ? t("tts.play") : t("tts.pause");
        },
      });
      audioEl.addEventListener("timeupdate", () => {
        if (audioBuffer) timeLabel.textContent = fmtTime(audioEl.currentTime) + " / " + fmtTime(audioBuffer.duration);
      });
      waveCanvas.addEventListener("click", (event) => {
        const total = audioBuffer ? audioBuffer.duration : (segments.length ? segments[segments.length - 1].end_s : 0);
        if (!total) return;
        const rect = waveCanvas.getBoundingClientRect();
        const ratio = Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width));
        const time = ratio * total;
        const seg = segments.find((s) => s.status !== "missing" && time >= s.start_s && time < s.end_s);
        if (audioBuffer) audioEl.currentTime = time;
        if (seg) selectChunk(seg.chunk_id, false);
        else drawWave(waveCanvas, time);
      });

      async function loadPreview() {
        try {
          const info = await endpoints.ttsPreview(project.id, previewLane);
          segments = info.segments || [];
          waveOverlay.innerHTML = "";
          const total = Math.max(0.01, info.duration_s || 1);
          segments.forEach((seg) => {
            if (seg.status === "missing") return;
            const chunk = (project.chunks || []).find((c) => c.id === seg.chunk_id);
            const idx = (chunk ? chunk.order : 0) + 1;
            const b = h("button", {
              type: "button",
              class: "tts-wave-seg" + (seg.chunk_id === selectedChunkId ? " is-selected" : "") + (seg.source === "raw" && seg.status === "raw_only" ? " is-raw" : ""),
              title: (chunk ? chunk.text : "") || t("tts.chunkN", { n: idx }),
              "aria-label": t("tts.chunkN", { n: idx }),
              text: "#" + idx,
            });
            b.dataset.chunk = seg.chunk_id;
            b.style.left = (seg.start_s / total * 100) + "%";
            b.style.width = Math.max(1, ((seg.end_s - seg.start_s) / total * 100)) + "%";
            b.addEventListener("click", (event) => { event.stopPropagation(); selectChunk(seg.chunk_id, true); });
            waveOverlay.appendChild(b);
          });
          const blob = await endpoints.ttsPreviewAudio(project.id, previewLane);
          if (previewUrl) URL.revokeObjectURL(previewUrl);
          previewUrl = URL.createObjectURL(blob);
          if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
          audioBuffer = await audioCtx.decodeAudioData((await blob.arrayBuffer()).slice(0));
          audioEl.src = previewUrl;
          drawWave(waveCanvas, 0);
        } catch (_err) {
          segments = [];
          drawWave(waveCanvas, 0);
        }
      }

      const laneSelect = h("select", { class: "select", "aria-label": t("tts.lane") });
      [["final", t("tts.laneFinal")], ["raw", t("tts.laneRaw")]].forEach(([value, label]) => {
        const opt = h("option", { value, text: label });
        if (value === previewLane) opt.selected = true;
        laneSelect.appendChild(opt);
      });
      laneSelect.addEventListener("change", () => {
        previewLane = laneSelect.value;
        loadPreview();
      });
      const convertAllBtn = btn(t("tts.convertAll"), {
        variant: "primary", iconName: "refresh",
        onClick: async () => {
          convertAllBtn.disabled = true;
          const oldText = convertAllBtn.textContent;
          convertAllBtn.textContent = t("tts.convertingAll");
          try {
            let job = (await endpoints.ttsJobCreate({ kind: "convert_all", project_id: project.id })).job;
            while (job && (job.status === "queued" || job.status === "running")) {
              convertAllBtn.textContent = job.status === "queued" ? t("tts.jobQueued") : t("tts.convertingAll");
              await new Promise((resolve) => setTimeout(resolve, 1500));
              job = (await endpoints.ttsJobGet(job.id)).job;
            }
            if (!job || job.status !== "done") {
              throw new Error((job && job.message) || t("tts.jobFailed"));
            }
            current = (await endpoints.ttsGet(project.id)).project;
            const res = job.result || {};
            toast.success(t("tts.convertAllDone", { converted: res.converted || 0, skipped: res.skipped || 0, failed: (res.failed || []).length }));
            renderEditor();
          } catch (err) {
            toast.error(err);
            convertAllBtn.disabled = false;
            convertAllBtn.textContent = oldText;
          }
        },
      });
      const previewBtn = btn(t("tts.updatePreview"), { variant: "ghost", iconName: "refresh", onClick: () => loadPreview() });
      const exportBtn = btn(t("tts.export"), {
        variant: "secondary", iconName: "download",
        onClick: async () => {
          try {
            const info = await endpoints.ttsExport(project.id, previewLane);
            const blob = await endpoints.ttsExportAudio(project.id, previewLane);
            downloadBlob(blob, info.filename || info.export_path.split(/[\\/]/).pop());
            toast.success(t("tts.exported"));
          } catch (err) { toast.error(err); }
        },
      });
      const cleanupBtn = btn(t("tts.cleanup"), {
        variant: "ghost", iconName: "trash",
        onClick: async () => {
          const ok = await confirmModal({ title: t("tts.cleanupTitle"), message: t("tts.cleanupConfirm"), danger: true, confirmLabel: t("tts.cleanup") });
          if (!ok) return;
          try {
            const data = await endpoints.ttsCleanup(project.id);
            current = data.project;
            toast.success(t("tts.cleaned", { mb: Math.round((data.freed_bytes || 0) / 1048576) }));
            renderEditor();
          } catch (err) { toast.error(err); }
        },
      });

      /* RVC modello/index + target LFM */
      const rvc = project.rvc || {};
      const models = modelData.models || [];
      const indexes = modelData.indexes || [];
      const modelSelect = h("select", { class: "select", "aria-label": t("tts.chooseRvcModel") });
      modelSelect.appendChild(h("option", { value: "", text: t("tts.chooseRvcModel") }));
      models.forEach((item) => {
        const opt = h("option", { value: item.path, text: item.name || item.path });
        if (item.path === rvc.model_path) opt.selected = true;
        modelSelect.appendChild(opt);
      });
      const indexSelect = h("select", { class: "select", "aria-label": t("tts.indexAuto") });
      indexSelect.appendChild(h("option", { value: "", text: t("tts.indexAuto") }));
      indexes.forEach((path) => {
        const opt = h("option", { value: path, text: String(path).split(/[\\/]/).pop() });
        if (path === rvc.index_path) opt.selected = true;
        indexSelect.appendChild(opt);
      });
      modelSelect.addEventListener("change", () => {
        const m = models.find((x) => x.path === modelSelect.value);
        if (m && m.index_path) indexSelect.value = m.index_path;
      });
      const targetInput = h("input", { class: "input input-mono", type: "text", value: rvc.target_audio || "", placeholder: t("tts.targetAudioPlaceholder") });
      const browseTarget = btn(t("tts.browseTarget"), {
        variant: "secondary", iconName: "folder",
        onClick: async () => {
          try {
            const picked = await endpoints.fileDialog("audio", t("tts.browseTarget"), targetInput.value);
            if (picked && !picked.canceled && picked.path) { targetInput.value = picked.path; updateSuggestState(); }
          } catch (err) { toast.error(err); }
        },
      });
      function updateSuggestState() {
        const can = Boolean(runtime && runtime.qa && runtime.qa.available && variant && String(variant.variant_id).includes("customvoice") && targetInput.value.trim());
        suggestBtn.disabled = !can;
      }
      const suggestBtn = btn(t("tts.suggestVoice"), {
        variant: "secondary",
        disabled: true,
        onClick: async () => {
          if (!targetInput.value.trim()) { toast.info(t("tts.chooseTargetFirst")); return; }
          try {
            const data = await endpoints.ttsVoiceSuggest(project.id, targetInput.value.trim());
            current = data.project;
            toast.success(t("tts.voiceSuggested", { speaker: data.suggestion.speaker, description: data.suggestion.description }));
            renderEditor();
          } catch (err) { toast.error(err); }
        },
      });
      const saveRvc = btn(t("tts.saveRvc"), {
        variant: "secondary",
        onClick: async () => {
          try {
            current = (await endpoints.ttsPatch(project.id, { rvc: {
              model_path: modelSelect.value, index_path: indexSelect.value, target_audio: targetInput.value.trim(),
              params: { pitch: Number(pitchInput.value || 0), index_rate: Number(indexInput.value || 0.5),
                protect: Number(protectInput.value || 0.33), formant: Number(formantInput.value || 0), method: methodSelect.value },
            } })).project;
            toast.success(t("tts.rvcSaved"));
            if (variant && String(variant.variant_id).includes("customvoice") && targetInput.value.trim() && runtime && runtime.qa && runtime.qa.available) {
              try {
                const data = await endpoints.ttsVoiceSuggest(project.id, targetInput.value.trim());
                current = data.project;
                toast.success(t("tts.voiceSuggested", { speaker: data.suggestion.speaker, description: data.suggestion.description }));
              } catch (err) { toast.error(err); }
            }
            renderEditor();
          } catch (err) { toast.error(err); }
        },
      });
      targetInput.addEventListener("input", updateSuggestState);
      updateSuggestState();

      const rvcParams = Object.assign({ pitch: 0, method: "rmvpe", protect: 0.33, index_rate: 0.5, formant: 0 }, project.rvc && project.rvc.params ? project.rvc.params : {});
      const pitchInput = h("input", { class: "input", type: "number", step: "1", value: String(rvcParams.pitch ?? 0), placeholder: t("tts.pitch") });
      const indexInput = h("input", { class: "input", type: "number", step: "0.05", min: "0", max: "1", value: String(rvcParams.index_rate ?? 0.5), placeholder: t("tts.indexRate") });
      const protectInput = h("input", { class: "input", type: "number", step: "0.05", min: "0", max: "0.5", value: String(rvcParams.protect ?? 0.33), placeholder: t("tts.protect") });
      const formantInput = h("input", { class: "input", type: "number", step: "1", min: "-12", max: "12", value: String(rvcParams.formant ?? 0), placeholder: t("tts.formant") });
      const methodSelect = h("select", { class: "select" });
      ["rmvpe", "harvest", "crepe", "pm"].forEach((m) => { const o = h("option", { value: m, text: m }); if (m === (rvcParams.method || "rmvpe")) o.selected = true; methodSelect.appendChild(o); });
      const paramsRow = div("tts-rvc-row",
        h("label", { class: "tts-param" }, h("span", { class: "field-hint", text: t("tts.pitch") }), pitchInput),
        h("label", { class: "tts-param" }, h("span", { class: "field-hint", text: t("tts.indexRate") }), indexInput),
        h("label", { class: "tts-param" }, h("span", { class: "field-hint", text: t("tts.protect") }), protectInput),
        h("label", { class: "tts-param" }, h("span", { class: "field-hint", text: t("tts.formant") }), formantInput),
        h("label", { class: "tts-param" }, h("span", { class: "field-hint", text: t("tts.method") }), methodSelect));
      const rvcBlock = div("tts-rvc-block tts-subsection",
        div("tts-label-row", h("span", { class: "field-label", text: t("tts.rvcLabel") }), helpTip(t("tts.rvcHint"))),
        div("tts-rvc-row", modelSelect, indexSelect, saveRvc),
        paramsRow,
        div("tts-label-row", h("span", { class: "field-label", text: t("tts.targetLabel") }), helpTip(t("tts.targetAudioHint"))),
        div("path-row", targetInput, browseTarget, suggestBtn));

      /* voce per CustomVoice */
      const voiceSettings = [];
      const sampleSlots = [["neutral", t("tts.sampleNeutral")], ["energetic", t("tts.sampleEnergetic")], ["light", t("tts.sampleLight")]];
      const samplesBox = div("tts-samples");
      samplesBox.appendChild(h("p", { class: "field-hint", text: t("tts.samplesHint") }));
      sampleSlots.forEach(([slot, label]) => {
        const currentSample = ((project.tts && project.tts.samples) || {})[slot] || {};
        const sampleInput = h("input", { class: "input input-mono", type: "text", value: currentSample.audio ? (currentSample.audio.startsWith("samples/") ? "" : currentSample.audio) : "", placeholder: t("tts.samplePlaceholder"), "aria-label": label + " · " + t("tts.samplePlaceholder") });
        const browse = btn(t("common.browse"), { variant: "secondary", iconName: "folder", onClick: async () => {
          try { const picked = await endpoints.fileDialog("audio", label, sampleInput.value); if (picked && !picked.canceled && picked.path) sampleInput.value = picked.path; } catch (err) { toast.error(err); }
        } });
        const save = btn(t("tts.saveSample"), { variant: "ghost", onClick: async () => {
          if (!sampleInput.value.trim()) { toast.info(t("tts.samplePlaceholder")); return; }
          try {
            const data = await endpoints.ttsSampleSet(project.id, slot, sampleInput.value.trim(), "");
            current = data.project;
            toast.success(t("tts.sampleSaved", { label }));
            renderEditor();
          } catch (err) { toast.error(err); }
        } });
        const status = currentSample.transcript ? h("p", { class: "field-hint", text: label + ": " + currentSample.transcript }) : null;
        samplesBox.appendChild(div("tts-sample-row", h("span", { class: "field-hint", text: label }), div("path-row", sampleInput, browse), save, status));
      });
      const assignBtn = btn(t("tts.assignSamples"), {
        variant: "secondary", iconName: "sparkles",
        onClick: async () => {
          try {
            const data = await endpoints.ttsSampleAssign(project.id);
            current = data.project;
            toast.success(t("tts.samplesAssigned", { reason: data.reason || "" }));
            renderEditor();
          } catch (err) { toast.error(err); }
        },
      });
      samplesBox.appendChild(div("button-row", assignBtn));
      if (!variant || variant.requires_clone_audio || variant.supports_rolling_context) voiceSettings.push(samplesBox);
      const variantSelect = h("select", { class: "select", "aria-label": t("tts.variant") });
      (runtime.variants || []).forEach((item) => {
        const opt = h("option", { value: item.variant_id, text: item.label + (item.model_installed ? "" : " — " + t("tts.modelMissing")) });
        opt.title = (item.description || "") + (item.license ? " [" + item.license + "]" : "");
        opt.disabled = !item.model_installed;
        if (item.variant_id === (project.tts && project.tts.variant_id)) opt.selected = true;
        variantSelect.appendChild(opt);
      });
      variantSelect.addEventListener("change", async () => {
        try {
          current = (await endpoints.ttsPatch(project.id, { tts: { variant_id: variantSelect.value } })).project;
          toast.success(t("tts.variantSaved"));
          const picked = (runtime.variants || []).find((x) => x.variant_id === variantSelect.value) || {};
          if ((picked.requires_clone_audio || picked.engine_id === "audio8") && (current.rvc || {}).target_audio) {
            try {
              const data = await endpoints.ttsReferenceFromTarget(project.id, "");
              current = data.project;
              toast.success(t("tts.referenceFromTargetDone"));
            } catch (err) { toast.info(t("tts.referenceFromTargetManual")); }
          }
          renderEditor();
        } catch (err) { toast.error(err); }
      });
      voiceSettings.push(div("tts-speaker-row", h("span", { class: "field-hint", text: t("tts.variant") }), variantSelect));
      if (variant) voiceSettings.push(h("p", { class: "field-hint", text: (variant.description || "") + " · " + t("tts.license") + ": " + (variant.license || "?") + (variant.profile ? " · " + variant.profile : "") }));
      if (variant && variant.supports_instruct && variant.speakers && variant.speakers.length) {
        const speaker = h("select", { class: "select", "aria-label": t("tts.speaker") });
        variant.speakers.forEach((name) => {
          const opt = h("option", { value: name, text: name });
          if (name === (project.tts.speaker || "")) opt.selected = true;
          speaker.appendChild(opt);
        });
        speaker.addEventListener("change", async () => {
          try {
            current = (await endpoints.ttsPatch(project.id, { tts: { speaker: speaker.value } })).project;
            toast.success(t("tts.speakerSaved"));
          } catch (err) { toast.error(err); }
        });
        voiceSettings.push(div("tts-speaker-row", h("span", { class: "field-hint", text: t("tts.speaker") }), speaker));
        if (project.tts.speaker_source === "lfm") voiceSettings.push(h("p", { class: "field-hint", text: t("tts.speakerLfm") }));
      }
      if (variant && variant.engine_id === "lfm3-audio") {
        const voice = h("select", { class: "select", "aria-label": t("tts.voiceLabel") });
        [["female", t("tts.voiceFemale")], ["male", t("tts.voiceMale")]].forEach(([value, label]) => {
          const opt = h("option", { value, text: label });
          if (value === (project.tts.voice || "female")) opt.selected = true;
          voice.appendChild(opt);
        });
        voice.addEventListener("change", async () => {
          try {
            current = (await endpoints.ttsPatch(project.id, { tts: { voice: voice.value } })).project;
            toast.success(t("tts.voiceSaved"));
          } catch (err) { toast.error(err); }
        });
        voiceSettings.push(div("tts-speaker-row", h("span", { class: "field-hint", text: t("tts.voiceLabel") }), voice));
      }
      const voiceBlock = voiceSettings.length || (variant && variant.label)
        ? h("details", { class: "tts-settings" }, h("summary", { text: t("tts.voiceSettings") + (variant ? " · " + variant.label : "") }), ...voiceSettings)
        : null;

      /* riferimento Base */
      let refBlock = null;
      if (variant && (variant.requires_clone_audio || variant.engine_id === "audio8")) {
        const qaReady = Boolean(runtime && runtime.qa && runtime.qa.available);
        const ref = project.tts.reference || {};
        const refAudio = h("input", { class: "input input-mono", type: "text", value: ref.audio || "", placeholder: t("tts.referencePlaceholder"), "aria-label": t("tts.referenceLabel") });
        const refText = h("input", { class: "input", type: "text", value: ref.transcript || "", placeholder: t("tts.transcriptPlaceholder"), "aria-label": t("tts.transcriptPlaceholder") });
        const transcribeBtn = btn(t("tts.transcribeLfm"), { variant: "ghost", disabled: !qaReady });
        async function transcribe() {
          if (!qaReady || !refAudio.value.trim()) return;
          transcribeBtn.disabled = true;
          try {
            const data = await endpoints.ttsTranscribe(refAudio.value.trim());
            refText.value = data.transcript || "";
            toast.success(t("tts.transcribed"));
          } catch (err) { toast.error(err); } finally { transcribeBtn.disabled = !qaReady; }
        }
        transcribeBtn.addEventListener("click", transcribe);
        const browse = btn(t("tts.browseReference"), {
          variant: "secondary", iconName: "folder",
          onClick: async () => {
            try {
              const picked = await endpoints.fileDialog("audio", t("tts.browseReference"), refAudio.value);
              if (picked && !picked.canceled && picked.path) { refAudio.value = picked.path; await transcribe(); }
            } catch (err) { toast.error(err); }
          },
        });
        const saveRef = btn(t("tts.saveReference"), {
          variant: "secondary",
          onClick: async () => {
            try {
              const data = await endpoints.ttsReference(project.id, refAudio.value.trim(), refText.value.trim());
              current = data.project;
              toast.success(data.issues && data.issues.length ? data.issues.join(" ") : t("tts.referenceSaved"));
              renderEditor();
            } catch (err) { toast.error(err); }
          },
        });
        const fromTarget = btn(t("tts.refFromTarget"), {
          variant: "secondary",
          disabled: !(qaReady && rvc.target_audio),
          onClick: async () => {
            try {
              const data = await endpoints.ttsReferenceFromTarget(project.id, "");
              current = data.project;
              toast.success(t("tts.referenceFromTargetDone"));
              renderEditor();
            } catch (err) { toast.error(err); }
          },
        });
        const refHint = variant.requires_clone_audio ? t("tts.referenceHint") : t("tts.referenceHintOptional");
        refBlock = div("tts-ref tts-subsection",
          div("tts-label-row", h("span", { class: "field-label", text: t("tts.referenceLabel") }), helpTip(refHint)),
          div("path-row", refAudio, browse), refText, div("button-row", fromTarget, saveRef, transcribeBtn));
      }

      const wavePanel = div("tts-wave-panel",
        div("tts-transport", playBtn, timeLabel, laneSelect, div("tts-transport-actions", convertAllBtn, previewBtn, exportBtn, cleanupBtn)),
        h("p", { class: "field-hint", text: t("tts.chooseHint") }),
        masterBox,
        chunkStrip,
        div("tts-wave-wrap", waveCanvas, waveOverlay)
      );
      const deleteBtn = btn(t("tts.deleteProject"), {
        variant: "ghost", iconName: "trash",
        onClick: async () => {
          const ok = await confirmModal({
            title: t("tts.deleteTitle"), message: t("tts.deleteConfirm", { name: project.name }),
            danger: true, confirmLabel: t("tts.deleteProject"),
          });
          if (!ok) return;
          try {
            await endpoints.ttsDelete(project.id);
            current = null;
            selectedChunkId = null;
            toast.success(t("tts.deleted"));
            await loadAll();
          } catch (err) { toast.error(err); }
        },
      });
      const scriptEdit = h("details", { class: "tts-script-edit" },
        h("summary", { text: t("tts.editScript") }),
        h("p", { class: "field-hint", text: t("tts.editScriptHint") }),
        (() => {
          const area = h("textarea", { class: "input tts-chunk-edit", rows: "5", "aria-label": t("tts.editScript") });
          area.value = project.script || "";
          const save = btn(t("tts.saveScript"), {
            variant: "secondary",
            onClick: async () => {
              const ok = await confirmModal({
                title: t("tts.saveScript"), message: t("tts.saveScriptConfirm"),
                danger: true, confirmLabel: t("tts.saveScript"),
              });
              if (!ok) return;
              try {
                await endpoints.ttsPatch(project.id, { script: area.value });
                const data = await endpoints.ttsSplit(project.id, 180);
                current = data.project;
                selectedChunkId = null;
                toast.success(t("tts.scriptSaved"));
                renderEditor();
              } catch (err) { toast.error(err); }
            },
          });
          return div("tts-script-edit-body", area, div("button-row", save));
        })()
      );
      const settingsBox = h("details", { class: "tts-project-settings" },
        h("summary", { text: t("tts.projectSettings") }),
        [rvcBlock, voiceBlock, refBlock].filter(Boolean));
      settingsBox.open = !(project.chunks || []).some((c) => (c.takes || []).length);
      editorHost.appendChild(card({
        title: project.name,
        actions: deleteBtn,
        children: [settingsBox,
          div("tts-editor-grid", wavePanel, chunkPanel)],
      }));
      selectChunk(selectedChunkId, false);
      loadPreview();
    }

    async function openProject(id) {
      try {
        current = (await endpoints.ttsGet(id)).project;
        selectedChunkId = null;
        renderProjects();
        renderEditor();
      } catch (err) { toast.error(err); }
    }

    await loadAll();
    return () => {
      if (timer) clearTimeout(timer);
      if (previewUrl) { try { URL.revokeObjectURL(previewUrl); } catch (_err) { /* ignore */ } }
      if (audioCtx) { try { audioCtx.close(); } catch (_err) { /* ignore */ } }
    };
  },
};
