import { app } from "../../../scripts/app.js";
import { api } from "../../../scripts/api.js";
import { ComfyWidgets } from "../../../scripts/widgets.js";

let metadata;
let activePopup;
let pageSize;
const norm = value => String(value).toLowerCase().replaceAll("_", " ");
const widget = (node, name) => node.widgets.find(w => w.name === name);
const state = node => JSON.parse(widget(node, "selection").value);
function save(node, data) {
    widget(node, "selection").value = JSON.stringify(data);
    node.graph?.change();
    node.setDirtyCanvas(true, true);
}
function resize(node) {
    const size = node.computeSize();
    node.setSize([Math.max(node.size[0], 360), size[1]]);
    node.setDirtyCanvas(true, true);
}
async function request(path, params, data) {
    const response = await api.fetchApi("/tagforge/legacy" + path + (params ? `?${new URLSearchParams(params)}` : ""), data ? {
        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data)
    } : {});
    const body = await response.json();
    if (!response.ok) throw new Error(body.error || `HTTP ${response.status}`);
    return body;
}
function element(tag, text, className) {
    const e = document.createElement(tag);
    if (text) e.textContent = text;
    if (className) e.className = className;
    return e;
}
function button(text, callback) {
    const b = element("button", text); b.type = "button"; b.onclick = callback; return b;
}
function popup(event, title, { load, choose, actions = [], query = "", category, field, scope }) {
    activePopup?.close();
    const host = element("div", "", "tf2-dropdown");
    host.role = "dialog"; host.setAttribute("aria-label", title);
    const search = element("input"); search.placeholder = "搜索中文名 / 别名 / 标签"; search.value = query;
    const top = element("div", "", "tf2-menu-head");
    const list = element("div", "", "tf2-menu-list"); list.role = "listbox";
    const foot = element("div", "", "tf2-menu-foot");
    top.append(element("span", title), button("×", () => close()));
    host.append(top, search);
    let pathSelect, quantity;
    if (category) {
        const filters = element("div", "", "tf2-menu-filters");
        pathSelect = element("select"); pathSelect.setAttribute("aria-label", "子分类");
        pathSelect.add(new Option("全部子分类", ""));
        for (const path of category.paths) pathSelect.add(new Option(path.join(" › ") || "常用", JSON.stringify(path)));
        pathSelect.value = field.path?.length ? JSON.stringify(field.path) : "";
        quantity = element("input"); quantity.type = "number"; quantity.min = 1; quantity.value = field.count || 1;
        quantity.title = "随机抽取数量"; quantity.setAttribute("aria-label", "抽取数量");
        filters.append(pathSelect, quantity); host.append(filters);
        pathSelect.onchange = () => { offset = 0; refresh(); };
    }
    const selectedScope = () => ({ query: search.value.trim(), path: pathSelect?.value ? JSON.parse(pathSelect.value) : [], count: Number(quantity?.value || 1) });
    for (const [label, action] of actions) host.append(button(label, () => { action(selectedScope()); close(); }));
    host.append(list, foot);
    document.body.append(host);
    const x = event?.clientX ?? window.innerWidth / 2, y = event?.clientY ?? window.innerHeight / 3;
    host.style.left = Math.max(8, Math.min(x, window.innerWidth - 370)) + "px";
    host.style.top = Math.max(8, Math.min(y, window.innerHeight - 510)) + "px";
    let offset = 0, ticket = 0, timer;
    function close() {
        clearTimeout(timer); ticket++;
        host.remove(); document.removeEventListener("pointerdown", outside, true);
        document.removeEventListener("keydown", escape, true);
        if (activePopup?.host === host) activePopup = null;
    }
    function outside(e) { if (!host.contains(e.target)) close(); }
    function escape(e) { if (e.key === "Escape") { e.stopPropagation(); close(); } }
    host.addEventListener("keydown", e => e.stopPropagation());
    document.addEventListener("keydown", escape, true);
    document.addEventListener("pointerdown", outside, true);
    activePopup = { host, close };
    async function refresh() {
        const current = ++ticket;
        try {
            const data = await load(search.value.trim(), offset, selectedScope());
            if (current !== ticket || !host.isConnected) return;
            list.replaceChildren();
            for (const item of data.items) {
                const b = button("", () => { choose(item, selectedScope()); close(); }); b.role = "option";
                b.append(element("span", item.label || item.zh || item.name));
                const secondary = item.original || item.identity?.join(", ") || item.tags?.join(", ");
                if (secondary) b.append(element("small", secondary));
                b.title = [item.series_zh, item.name_status, item.name_source, item.status].filter(Boolean).join(" · ");
                list.append(b);
            }
            if (!data.items.length) list.append(element("div", "没有匹配项", "tf2-empty"));
            foot.replaceChildren(element("span", `${data.total} 项`),
                button("上一页", () => { offset = Math.max(0, offset - pageSize); refresh(); }),
                button("下一页", () => { if (offset + pageSize < data.total) { offset += pageSize; refresh(); } }));
            scope?.(selectedScope());
        } catch (e) { if (current === ticket) list.textContent = e.message; }
    }
    search.oninput = () => { clearTimeout(timer); timer = setTimeout(() => { offset = 0; refresh(); }, 140); };
    search.onkeydown = e => {
        if (e.key === "ArrowDown") { e.preventDefault(); list.querySelector("button")?.focus(); }
        if (e.key === "Enter") { e.preventDefault(); list.querySelector("button")?.click(); }
    };
    search.focus(); refresh();
}

function trimText(ctx, text, width) {
    text = String(text);
    if (ctx.measureText(text).width <= width) return text;
    while (text && ctx.measureText(text + "…").width > width) text = text.slice(0, -1);
    return text + "…";
}
function row(node, id, label, text, click, { visible = () => true, icon, header = false } = {}) {
    const w = {
        name: `tf_${id}`, type: "tagforge", value: null, options: { serialize: false },
        computeSize: () => [360, visible() ? 28 : -4],
        draw(ctx, n, width, y, height) {
            if (!visible()) return;
            ctx.save(); ctx.font = "13px Arial, sans-serif"; ctx.textBaseline = "middle";
            ctx.fillStyle = header ? "#363636" : "#222"; ctx.strokeStyle = "#555";
            ctx.beginPath(); ctx.roundRect(12, y + 2, width - 24, 23, header ? 4 : 12); ctx.fill();
            if (!header) ctx.stroke();
            const symbol = icon?.() || "";
            ctx.fillStyle = "#ddd"; if (symbol) ctx.fillText(symbol, 21, y + 14);
            const left = symbol ? 45 : 23;
            const title = typeof label === "function" ? label() : label;
            ctx.fillStyle = header ? "#eee" : "#aaa"; ctx.fillText(title, left, y + 14);
            if (!header) {
                ctx.textAlign = "right"; ctx.fillStyle = "#ddd";
                ctx.fillText(trimText(ctx, text(), width - left - ctx.measureText(title).width - 40), width - 36, y + 14);
                ctx.fillStyle = "#aaa"; ctx.fillText("▾", width - 21, y + 14);
            }
            ctx.restore();
        },
        mouse(event, pos) {
            if (!visible() || !["pointerdown", "mousedown"].includes(event.type)) return false;
            click(event, pos[0]); return true;
        }
    };
    node.addCustomWidget(w); return w;
}

function selectionRow(node, category, visible, label) {
    const field = () => state(node).fields[category.id] || { mode: "off", ids: [] };
    const last = () => node.properties.tf_last?.selected?.[category.id] || [];
    const set = next => {
        const s = state(node); s.fields[category.id] = next;
        if (node.properties.tf_last?.selected) delete node.properties.tf_last.selected[category.id];
        node.properties.tf_error = ""; save(node, s); resize(node);
    };
    const selected = () => field().mode === "fixed" ? category.options.filter(o => field().ids?.includes(o.id)) : last();
    row(node, category.id, label || category.label, () => {
        const f = field();
        if (f.mode === "off") return "不使用";
        const names = selected().map(o => o.label).join("、");
        return f.mode === "random" ? (names ? `随机 · ${names}` : "随机") : (names || "请选择");
    }, (event, x) => {
        const f = field();
        if (x < 43) {
            if (f.mode === "random" && last().length) set({ ...f, mode: "fixed", ids: last().map(o => o.id) });
            else set({ ...f, mode: f.mode === "fixed" ? "random" : f.mode === "off" ? "random" : "off" });
            return;
        }
        popup(event, category.label, {
            category, field: f, query: f.query || "",
            actions: [["— 不使用", () => set({ ...f, mode: "off" })],
                ["🎲 当前范围随机", filter => set({ ...filter, mode: "random" })]],
            load: async (q, offset, filter) => {
                const tokens = q.split(/[,，]/).map(t => t.trim()).filter(Boolean).map(norm);
                const options = category.options.filter(o => (!filter.path.length || o.path.slice(0, filter.path.length).join("/") === filter.path.join("/"))
                    && tokens.every(t => norm([o.label, ...o.tags, ...o.path].join(" ")).includes(t)));
                return { total: options.length, items: options.slice(offset, offset + pageSize) };
            },
            choose: o => set({ mode: "fixed", ids: [o.id], count: 1 })
        });
    }, { visible, icon: () => field().mode === "fixed" ? "🔒" : field().mode === "random" ? "🎲" : "—" });
}

function createModule(node, module, meta) {
    const categories = Object.fromEntries(meta.categories.map(c => [c.id, c]));
    node.properties.tf_collapsed ||= {};
    if (module === "clothing") row(node, "outfit_mode", "穿搭", () => meta.outfit_modes[state(node).outfit_mode || "ensemble"], event => {
        popup(event, "穿搭", { load: async () => ({ total: Object.keys(meta.outfit_modes).length, items: Object.entries(meta.outfit_modes).map(([id, label]) => ({id, label})) }),
            choose: item => {
                const s = state(node); s.outfit_mode = item.id;
                for (const key of item.id === "ensemble" ? [s.ensemble_category || "outfit"] : [s.top_category || "top", s.bottom_category || "bottom"]) {
                    if (!s.fields[key]) s.fields[key] = { mode: "random", count: 1 };
                }
                save(node, s); resize(node);
            }});
    });
    for (const group of meta.layout[module]) {
        const branchVisible = () => !group.branch || group.branch === (state(node).outfit_mode || "ensemble");
        const opened = () => !(node.properties.tf_collapsed[group.label] ?? !group.open);
        row(node, `group_${group.label}`, () => `${opened() ? "▼" : "▶"} ${group.label}`, () => "", () => {
            node.properties.tf_collapsed[group.label] = opened(); resize(node);
        }, { header: true, visible: branchVisible });
        const groupVisible = () => branchVisible() && opened();
        if (group.picker) row(node, group.picker, "分类", () => categories[state(node)[group.picker] || group.default]?.label || "请选择", event => {
            popup(event, group.label, { load: async q => {
                const options = group.fields.filter(id => categories[id]).map(id => ({ id, label: categories[id].label })).filter(o => norm(o.label).includes(norm(q)));
                return { total: options.length, items: options };
            }, choose: item => {
                const s = state(node); s[group.picker] = item.id;
                s.fields[item.id] ||= { mode: "random", count: 1 }; save(node, s); resize(node);
            }});
        }, { visible: groupVisible });
        for (const id of group.fields) if (categories[id]) selectionRow(node, categories[id],
            () => groupVisible() && (!group.picker || (state(node)[group.picker] || group.default) === id), group.picker ? "款式" : null);
    }
}

function createCharacter(node, profile, meta) {
    const set = values => {
        if (["series", "mode", "query", "gender", "selected_id"].some(key => key in values)) delete node.properties.tf_last;
        node.properties.tf_error = "";
        save(node, { ...state(node), ...values }); resize(node);
    };
    row(node, "series", "系列", () => state(node).series_label || (state(node).series ? "载入中…" : "全部系列"), event => {
        popup(event, "系列", {
            actions: [["全部系列", () => set({ series: "", series_label: "全部系列" })]],
            load: (q, offset) => request("/series", { profile, q, offset }),
            choose: async item => {
                const s = state(node);
                if (s.series === item.id) return;
                let keep = false;
                if (s.mode === "fixed" && s.selected_id) {
                    try { keep = (await request("/character", { profile, id: s.selected_id })).series_id === item.id; }
                    catch { keep = false; }
                    if (state(node).selected_id !== s.selected_id || state(node).series !== s.series) return;
                }
                set({ series: item.id, series_label: item.label, query: "",
                    ...(keep ? {} : { selected_id: "", selected_label: "", mode: s.mode === "fixed" ? "off" : s.mode }) });
                if (s.mode === "fixed" && !keep) { node.properties.tf_error = "系列已切换，请重新选择角色"; resize(node); }
            }
        });
    });
    row(node, "character", "角色", () => {
        const s = state(node);
        if (s.mode === "off") return "请选择 / 不使用";
        return s.mode === "random" ? "随机" + (node.properties.tf_last?.zh ? ` · ${node.properties.tf_last.zh}` : "") : (s.selected_label || "载入中…");
    }, (event, x) => {
        const s = state(node), last = node.properties.tf_last;
        if (x < 43) {
            if (s.mode === "random" && last?.id && (!s.series || last.series_id === s.series)) set({ mode: "fixed", selected_id: last.id, selected_label: last.zh, query: "" });
            else set({ mode: s.mode === "fixed" ? "random" : s.mode === "random" ? "off" : "random" });
            return;
        }
        popup(event, "角色", {
            query: s.query || "",
            actions: [["— 不使用", () => set({ mode: "off" })], ["🎲 当前范围随机", f => set({ mode: "random", selected_id: "", selected_label: "", query: f.query })]],
            load: (q, offset) => request("/characters", { profile, q, offset, series: state(node).series || "", gender: state(node).gender || "" }),
            choose: item => set({ mode: "fixed", selected_id: item.id, selected_label: item.zh,
                series: item.series_id, series_label: item.series_zh, query: "" })
        });
    }, { icon: () => state(node).mode === "fixed" ? "🔒" : state(node).mode === "random" ? "🎲" : "—" });
    row(node, "traits", "附加外观", () => state(node).include_traits ? "开启" : "关闭", () => set({ include_traits: !state(node).include_traits }));
    row(node, "gender", "性别", () => meta.genders[state(node).gender || ""], event => {
        popup(event, "性别", { load: async () => ({ total: Object.keys(meta.genders).length, items: Object.entries(meta.genders).map(([id, label]) => ({ id, label })) }),
            choose: item => set({ gender: item.id, selected_id: "", selected_label: "", mode: state(node).mode === "fixed" ? "off" : state(node).mode }) });
    });
    node.tfResolveLabels = async () => {
        const s = state(node);
        if (s.selected_id && !s.selected_label) {
            const r = await request("/character", { profile, id: s.selected_id });
            // Discard a response for a selection changed while the request was in flight.
            if (state(node).selected_id === s.selected_id) set({ selected_label: r.zh, series_label: r.series_zh });
        } else if (s.series && !s.series_label) {
            const rows = await request("/series", { profile, q: s.series });
            const series = rows.items.find(r => r.id === s.series);
            if (series && state(node).series === s.series) set({ series_label: series.label });
        }
    };
}

function oldState(info, character) {
    const named = info.widgets_values_named || {};
    if (named.selection) return named.selection;
    const values = info.widgets_values || [];
    if (!character) return values.find(v => typeof v === "string" && v.includes('"fields"'));
    if (named.mode || ["fixed", "random"].includes(values[0])) return JSON.stringify({ version: 2,
        mode: named.mode ?? values[0], selected_id: named.selected_id ?? values[3] ?? "",
        query: named.query ?? values[4] ?? "", series: (named.copyright ?? values[5] ?? "").replaceAll(" ", "_").toLowerCase(),
        gender: named.gender ?? values[6] ?? "", include_traits: named.include_traits ?? values[7] ?? false });
    return typeof values[1] === "string" ? values[1] : null;
}

app.registerExtension({
    name: "TagForge.Legacy",
    setup() {
        const link = element("link"); link.rel = "stylesheet"; link.href = new URL("./tagforge-legacy.css", import.meta.url).href; document.head.append(link);
    },
    async beforeRegisterNodeDef(nodeType, nodeData) {
        if (!/^TagForge_[a-z]/.test(nodeData.name)) return;
        metadata ||= request("/catalog");
        const meta = await metadata;
        pageSize = meta.page_size;
        const merge = nodeData.name === "TagForge_merge";
        const character = nodeData.name.endsWith("_character");
        const scope = nodeData.name.slice(9).replace(/_character$/, "");
        const previous = nodeType.prototype.onNodeCreated;
        nodeType.prototype.onNodeCreated = function () {
            previous?.apply(this, arguments);
            this.properties ||= {};
            if (merge) {
                const extra = widget(this, "extra");
                if (extra?.inputEl) extra.inputEl.placeholder = "补充标签";
                const preview = ComfyWidgets.STRING(this, "预览", ["STRING", { multiline: true }], app).widget;
                preview.options.serialize = false; preview.inputEl.readOnly = true;
                preview.value = this.properties.tf_preview || ""; this.tfPreviewWidget = preview;
                return;
            }
            const hidden = widget(this, "selection");
            hidden.type = "tagforge-hidden"; hidden.computeSize = () => [0, -4]; hidden.draw = () => {};
            if (character) createCharacter(this, scope, meta); else createModule(this, scope, meta);
            this.addWidget("button", "随机未锁定项", null, async () => {
                const selectedState = widget(this, "selection").value;
                const enabled = widget(this, "enabled").value;
                try {
                    const result = await request("/preview", null, { [character ? "profile" : "module"]: scope,
                        selection: selectedState, enabled });
                    if (widget(this, "selection").value !== selectedState || widget(this, "enabled").value !== enabled) return;
                    this.properties.tf_last = result.report; this.properties.tf_error = "";
                    resize(this);
                } catch (e) { if (widget(this, "selection").value === selectedState) { this.properties.tf_error = e.message; resize(this); } }
            }, { serialize: false });
            this.addWidget("button", "重置", null, () => {
                widget(this, "selection").value = nodeData.input.required.selection[1].default;
                delete this.properties.tf_last; delete this.properties.tf_error; this.graph?.change(); resize(this);
            }, { serialize: false });
            row(this, "error", () => this.properties.tf_error || "", () => "", () => {}, { header: true, visible: () => !!this.properties.tf_error });
            resize(this);
        };
        const configured = nodeType.prototype.configure;
        nodeType.prototype.configure = function (info) {
            let payload = info;
            if (!merge) {
                const selected = oldState(info, character);
                if (selected) {
                    const enabled = info.widgets_values_named?.enabled ?? (typeof info.widgets_values?.[0] === "boolean" ? info.widgets_values[0] : true);
                    payload = { ...info, widgets_values: [enabled, selected], widgets_values_named: { enabled, selection: selected } };
                }
            }
            const result = configured.call(this, payload);
            this.properties.tf_collapsed = { ...this.properties.tf_collapsed };
            // ComfyUI may wrap clipboard properties in Vue proxies; JSON state is portable.
            if (this.properties.tf_last) this.properties.tf_last = JSON.parse(JSON.stringify(this.properties.tf_last));
            if (this.tfPreviewWidget) this.tfPreviewWidget.value = this.properties.tf_preview || "";
            if (!merge) { resize(this); this.tfResolveLabels?.().catch(e => { this.properties.tf_error = e.message; }); }
            return result;
        };
        const executed = nodeType.prototype.onExecuted;
        nodeType.prototype.onExecuted = function (message) {
            executed?.apply(this, arguments);
            if (message.tagforge?.[0]) { this.properties.tf_last = message.tagforge[0]; this.properties.tf_error = ""; }
            if (merge && message.text) {
                this.properties.tf_preview = message.text.join("\n");
                this.tfPreviewWidget.value = this.properties.tf_preview;
            }
            if (!merge) resize(this); else this.setDirtyCanvas(true, true);
        };
        const removed = nodeType.prototype.onRemoved;
        nodeType.prototype.onRemoved = function () { activePopup?.close(); removed?.apply(this, arguments); };
    }
});
