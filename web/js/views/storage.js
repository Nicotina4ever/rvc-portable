/* RVC Portable — Spazio e manutenzione: pulizia temporanei, cache modelli, anteprime TTS. */
import { h, div, clear } from "../core/dom.js";
import { t, getLanguage } from "../core/i18n.js";
import { endpoints } from "../core/api.js";
import { card, btn, badge, emptyState } from "../components/ui.js";
import { toast } from "../components/toast.js";
import { confirmModal } from "../components/modal.js";

function formatBytes(bytes) {
  const mb = Number(bytes || 0) / 1048576;
  const locale = getLanguage() === "en" ? "en-US" : "it-IT";
  const fmt = (value, digits) =>
    new Intl.NumberFormat(locale, { minimumFractionDigits: digits, maximumFractionDigits: digits }).format(value);
  if (mb >= 1024) return fmt(mb / 1024, 2) + " GB";
  return fmt(mb, mb >= 10 ? 0 : 1) + " MB";
}

export const storageView = {
  id: "storage",
  titleKey: "nav.storage",

  async mount(root, ctx, options = {}) {
    let focusComponents = Boolean(options && options.focus === "components");
    const title = h("h1", { class: "view-title", tabindex: "-1", text: t("storage.title") });
    const subtitle = h("p", { class: "view-subtitle", text: t("storage.subtitle") });
    const refresh = btn(t("common.refresh"), { variant: "ghost", iconName: "refresh", onClick: () => load() });
    const content = div("storage-page");
    root.append(div("view-header", div("view-heading", title, subtitle), div("view-actions", refresh)), content);

    async function load() {
      clear(content);
      let data = null;
      try {
        data = await endpoints.storage();
      } catch (err) {
        content.appendChild(emptyState({ iconName: "alert", title: t("storage.title"), text: t("storage.unavailable") }));
        return;
      }
      const rows = h("ul", { class: "storage-list" });
      (data.items || []).forEach((item) => {
        rows.appendChild(h("li", { class: "storage-row" },
          div("storage-main",
            h("span", { class: "storage-name", text: item.title }),
            h("span", { class: "storage-size", text: formatBytes(item.bytes) }),
            h("p", { class: "field-hint", text: item.description })),
          item.safe && Number(item.bytes || 0) > 0
            ? btn(t("storage.cleanOne"), {
                variant: "ghost", iconName: "trash",
                onClick: async () => {
                  try {
                    const res = await endpoints.storageClean([item.id]);
                    toast.success(t("storage.cleaned", { mb: formatBytes(res.freed_bytes) }));
                    await load();
                  } catch (err) { toast.error(err); }
                },
              })
            : null));
      });
      const safeTotal = (data.items || []).filter((item) => item.safe).reduce((sum, item) => sum + Number(item.bytes || 0), 0);
      const optimize = btn(t("storage.optimize"), {
        variant: "primary", iconName: "trash", disabled: safeTotal <= 0,
        onClick: async () => {
          const ok = await confirmModal({
            title: t("storage.optimizeTitle"),
            message: t("storage.optimizeConfirm", { size: formatBytes(safeTotal) }),
            danger: true, confirmLabel: t("storage.optimize"),
          });
          if (!ok) return;
          try {
            const res = await endpoints.storageClean(null);
            toast.success(t("storage.cleaned", { mb: formatBytes(res.freed_bytes) }));
            await load();
          } catch (err) { toast.error(err); }
        },
      });
      content.appendChild(card({
        title: t("storage.title"),
        children: [
          div("status-row",
            h("span", { class: "storage-total", text: t("storage.total", { size: formatBytes(data.total_bytes) }) }),
            data.disk_free_gb != null ? badge(t("storage.free", { gb: data.disk_free_gb }), "neutral") : null),
          h("p", { class: "field-hint", text: t("storage.where", { dir: data.models_dir || "models" }) }),
          rows,
          div("button-row", optimize),
          h("p", { class: "field-hint", text: t("storage.projectsHint") }),
        ],
      }));
      await renderUpdates();
      await renderComponents();
      if (focusComponents) {
        focusComponents = false;
        const target = content.querySelector("#storage-components");
        if (target) {
          const behavior = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";
          setTimeout(() => target.scrollIntoView({ behavior, block: "start" }), 0);
        }
      }
    }

    async function renderComponents() {
      let data = null;
      try { data = await endpoints.components(); } catch (err) { return; }
      const items = data.components || [];
      const ttsKinds = new Set(["tts-model", "qa-model", "runtime"]);
      const removableTts = items.filter((item) => item.installed && ttsKinds.has(item.kind) && item.id !== "training-pretrained-v2-48k");
      const installed = items.filter((item) => item.installed);
      const installedSize = installed.reduce((sum, item) => sum + Number(item.installed_bytes || item.size_bytes || 0), 0);
      const kindKeys = {
        "tts-model": "components.kindTts",
        "qa-model": "components.kindQa",
        runtime: "components.kindRuntime",
        "training-assets": "components.kindTraining",
      };
      const groups = [
        { titleKey: "components.groupTts", kinds: ["tts-model"] },
        { titleKey: "components.groupTools", kinds: ["qa-model", "runtime"] },
        { titleKey: "components.groupTraining", kinds: ["training-assets"] },
      ];
      const componentRow = (item) => {
        const size = Number(item.installed ? (item.installed_bytes || item.size_bytes) : item.size_bytes) || 0;
        const meta = [t(kindKeys[item.kind] || "components.kindOther"), formatBytes(size)];
        return div("component-row",
          div("component-main",
            h("span", { class: "component-name", text: item.title || item.id }),
            h("span", { class: "field-hint", text: meta.join(" · ") }),
            item.installed ? badge(t("components.installed"), "ok") : badge(t("components.missing"), "warn")),
          item.installed
            ? btn(t("components.remove"), {
                variant: "ghost", iconName: "trash",
                onClick: async () => {
                  const ok = await confirmModal({ title: t("components.removeTitle"), message: t("components.removeConfirm", { name: item.title || item.id }), danger: true, confirmLabel: t("components.remove") });
                  if (!ok) return;
                  try {
                    const res = await endpoints.componentRemove(item.id);
                    toast.success(t("components.removed", { mb: formatBytes(res.component ? res.component.freed_bytes : 0) }));
                    await load();
                  } catch (err) { toast.error(err); }
                },
              })
            : btn(t("components.download"), {
                variant: "secondary", iconName: "download",
                onClick: async () => {
                  try {
                    await endpoints.componentDownload(item.id);
                    toast.info(t("components.downloadStarted"));
                    await load();
                  } catch (err) { toast.error(err); }
                },
              }));
      };
      const sections = groups.map((group) => {
        const groupItems = items.filter((item) => group.kinds.includes(item.kind));
        if (!groupItems.length) return null;
        const list = h("ul", { class: "component-list" });
        groupItems.forEach((item) => list.appendChild(componentRow(item)));
        return h("section", { class: "component-group" },
          h("h3", { class: "component-group-title", text: t(group.titleKey) }),
          list);
      }).filter(Boolean);
      const removeTts = btn(t("components.removeTts"), {
        variant: "ghost", iconName: "trash",
        disabled: removableTts.length === 0,
        onClick: async () => {
          const ok = await confirmModal({ title: t("components.removeTts"), message: t("components.removeTtsConfirm"), danger: true, confirmLabel: t("components.removeTts") });
          if (!ok) return;
          try {
            for (const item of removableTts) await endpoints.componentRemove(item.id);
            toast.success(t("components.removeTtsDone"));
            await load();
          } catch (err) { toast.error(err); }
        },
      });
      content.appendChild(card({
        id: "storage-components",
        title: t("components.title"),
        subtitle: t("components.summary", { count: installed.length, size: formatBytes(installedSize) }),
        className: "components-card",
        children: [
          h("p", { class: "field-hint components-hint", text: t("components.hint") }),
          ...sections,
          div("button-row component-actions", removeTts),
        ],
      }));
    }

    async function renderUpdates() {
      let info = null;
      try { info = await endpoints.updatesStatus(); } catch (err) { return; }
      const stateLine = h("p", { class: "field-hint", text: t("updates.checking") });
      const installBtn = btn(t("updates.installNow"), {
        variant: "primary", iconName: "download",
        onClick: async () => {
          const ok = await confirmModal({ title: t("updates.installNow"), message: t("updates.installConfirm"), confirmLabel: t("updates.installNow") });
          if (!ok) return;
          installBtn.disabled = true;
          try {
            const res = await endpoints.updatesInstall();
            if (res.updated) {
              stateLine.textContent = t("updates.installed", { version: res.version || "?" });
              toast.success(t("updates.installed", { version: res.version || "?" }));
            } else {
              stateLine.textContent = t("updates.upToDate", { version: res.current || info.version });
            }
          } catch (err) { toast.error(err); stateLine.textContent = String(err.message || err); }
          finally { installBtn.disabled = false; installBtn.hidden = true; }
        },
      });
      installBtn.hidden = true;
      const checkBtn = btn(t("updates.check"), {
        variant: "secondary", iconName: "refresh",
        onClick: () => check(true),
      });
      async function check(notify) {
        stateLine.textContent = t("updates.checking");
        try {
          const res = await endpoints.updatesCheck();
          if (res.available) {
            stateLine.textContent = t("updates.available", { current: res.current, latest: res.latest });
            installBtn.hidden = false;
            if (notify) toast.info(t("updates.available", { current: res.current, latest: res.latest }));
          } else {
            stateLine.textContent = t("updates.upToDate", { version: res.current });
            installBtn.hidden = true;
            if (notify) toast.success(t("updates.upToDate", { version: res.current }));
          }
        } catch (err) {
          stateLine.textContent = String(err.message || t("updates.checkFailed"));
        }
      }
      // Avanzate: percorso manuale per chi vuole applicare un pacchetto locale.
      const archive = h("input", { class: "input input-mono", type: "text", placeholder: t("updates.archive") });
      const manifest = h("input", { class: "input input-mono", type: "text", placeholder: t("updates.manifest") });
      const sha = h("input", { class: "input input-mono", type: "text", placeholder: t("updates.sha") });
      const apply = btn(t("updates.apply"), {
        variant: "secondary", iconName: "upload",
        onClick: async () => {
          const ok = await confirmModal({ title: t("updates.apply"), message: t("updates.applyConfirm"), danger: true, confirmLabel: t("updates.apply") });
          if (!ok) return;
          try {
            const res = await endpoints.updatesApply(archive.value.trim(), manifest.value.trim(), sha.value.trim());
            toast.success(t("updates.applied", { n: res.applied || 0 }));
          } catch (err) { toast.error(err); }
        },
      });
      const rollback = btn(t("updates.rollback"), {
        variant: "ghost", iconName: "refresh",
        onClick: async () => {
          const ok = await confirmModal({ title: t("updates.rollback"), message: t("updates.rollbackConfirm"), danger: true, confirmLabel: t("updates.rollback") });
          if (!ok) return;
          try {
            const res = await endpoints.updatesRollback();
            toast.success(t("updates.rolledBack", { n: res.restored || 0 }));
          } catch (err) { toast.error(err); }
        },
      });
      const advanced = h("details", { class: "tts-new" },
        h("summary", { text: t("updates.advanced") }),
        h("p", { class: "field-hint", text: t("updates.hint") }),
        archive, manifest, sha, div("button-row", apply));
      content.appendChild(card({
        title: t("updates.title"),
        children: [
          h("p", { class: "field-hint", text: t("updates.version", { version: info.version }) }),
          h("p", { class: "field-hint", text: info.last_update ? t("updates.last", { version: info.last_update.version || "?" }) : t("updates.none") }),
          stateLine,
          div("button-row", checkBtn, installBtn, info.rollback_available ? rollback : null),
          advanced,
        ],
      }));
      check(false);
    }

    await load();
  },
};
