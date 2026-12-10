import { app } from "../../../scripts/app.js";
import { api } from "../../../scripts/api.js";
import { ComfyWidgets } from "../../../scripts/widgets.js";

let metadata;
let activeMenu;
const clone = value => JSON.parse(JSON.stringify(value));
const norm = text => String(text).toLowerCase().replaceAll("_", " ");
const widget = (node, name) => node.widgets?.find(w => w.name === name);
const state = node => JSON.parse(widget(node, "selection").value);
const charState = node => state(node).character;
const labelOf = item => item.display || item.label || item.zh;
const OFF = "⛔";
const RANDOM = "🎲";
// Global modes affect the row display without rewriting the saved menu selection.
function displayedChoice(node, mode, selected) {
    const globalMode = state(node).random_mode ?? "partial";
    if (globalMode === "full" || (globalMode === "partial" && mode !== "fixed")) return RANDOM;
    if (mode === "off") return OFF;
    if (mode === "random") return RANDOM;
    return selected || OFF;
}

async function request(path, params) {
    const response = await api.fetchApi("/tagforge" + path + (params ? "?" + new URLSearchParams(params) : ""));
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || `请求失败（${response.status}）`);
    return data;
}

function resize(node) {
    const size = node.computeSize();
    node.setSize([Math.max(node.size[0], 340), size[1]]);
    node.setDirtyCanvas(true, true);
}

function save(node, next) {
    widget(node, "selection").value = JSON.stringify(next);
    delete node.properties.tf_last;
    node.properties.tf_error = "";
    node.graph?.change();
    resize(node);
}

function element(tag, text, className) {
    const item = document.createElement(tag);
    if (text) item.textContent = text;
    if (className) item.className = className;
    return item;
}

// A single, flat list. Paging is invisible and never restricts the backend random pool.
function menu(event, title, { load, choose, specials = [], selected = "" }) {
    activeMenu?.close();
    const host = element("div", "", "tf-dropdown");
    host.setAttribute("role", "dialog");
    host.setAttribute("aria-label", title);
    const search = element("input");
    search.placeholder = "搜索…";
    search.setAttribute("aria-label", `搜索${title}`);
    const list = element("div", "", "tf-menu-list");
    list.setAttribute("role", "listbox");
    const status = element("div", "", "tf-menu-status");
    status.setAttribute("role", "status");
    host.append(search, list, status);
    document.body.append(host);
    const width = Math.min(310, window.innerWidth - 16);
    host.style.width = `${width}px`;
    host.style.left = Math.max(8, Math.min(event?.clientX || 100, window.innerWidth - width - 8)) + "px";
    host.style.top = Math.max(8, Math.min(event?.clientY || 100, window.innerHeight - 400)) + "px";
    let offset = 0, total = 0, serial = 0, busy = false, timer;

    function close() {
        serial++;
        clearTimeout(timer);
        host.remove();
        document.removeEventListener("pointerdown", outside, true);
        document.removeEventListener("keydown", keyboard, true);
        if (activeMenu?.host === host) activeMenu = null;
    }
    function outside(e) { if (!host.contains(e.target)) close(); }
    function keyboard(e) {
        if (!host.isConnected) return;
        if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); close(); return; }
        if (!host.contains(e.target)) return;
        if (["ArrowDown", "ArrowUp", "Home", "End"].includes(e.key)) {
            e.preventDefault(); e.stopPropagation();
            const buttons = [...list.querySelectorAll("button")];
            let index = buttons.indexOf(document.activeElement);
            if (e.key === "ArrowDown") index = Math.min(index + 1, buttons.length - 1);
            if (e.key === "ArrowUp") index = Math.max(index - 1, 0);
            if (e.key === "Home") index = 0;
            if (e.key === "End") index = buttons.length - 1;
            buttons[index]?.focus();
        }
    }
    host.addEventListener("keydown", e => e.stopPropagation());
    document.addEventListener("keydown", keyboard, true);
    document.addEventListener("pointerdown", outside, true);
    activeMenu = { host, close };

    function itemButton(item, callback, special = false) {
        const button = element("button", labelOf(item));
        button.type = "button";
        button.setAttribute("role", "option");
        button.setAttribute("aria-selected", String(item.id === selected));
        button.dataset.id = item.id;
        if (special) button.dataset.special = "true";
        button.onclick = async () => {
            try { await callback(item); close(); }
            catch (error) { status.textContent = error.message; }
        };
        list.append(button);
    }
    async function refresh(append = false) {
        if (append && (busy || offset >= total)) return;
        const token = ++serial;
        busy = true;
        status.textContent = "";
        if (!append) {
            offset = 0;
            list.replaceChildren();
            for (const entry of specials) itemButton(entry, entry.action, true);
        }
        try {
            const data = await load(search.value.trim(), offset);
            if (token !== serial || !host.isConnected) return;
            total = data.total;
            for (const item of data.items) itemButton(item, choose);
            offset += data.items.length;
            if (!total) status.textContent = "没有匹配项";
            return true;
        } catch (error) {
            if (token === serial) status.textContent = error.message;
        } finally {
            if (token === serial) busy = false;
        }
    }
    list.onscroll = () => {
        if (list.scrollTop + list.clientHeight >= list.scrollHeight - 48) refresh(true);
    };
    search.oninput = () => {
        // Invalidate any previous request immediately, including its pending page append.
        serial++; clearTimeout(timer);
        busy = true;
        list.replaceChildren();
        timer = setTimeout(() => refresh(), 100);
    };
    search.onkeydown = async e => {
        if (e.key === "Enter") {
            e.preventDefault();
            clearTimeout(timer);
            if (await refresh()) {
                (search.value.trim() ? list.querySelector("button:not([data-special])") : list.querySelector("button"))?.click();
            }
        }
    };
    // LiteGraph restores canvas focus after this widget's pointerdown returns.
    search.focus({ preventScroll: true });
    requestAnimationFrame(() => {
        if (host.isConnected && !host.contains(document.activeElement)) search.focus({ preventScroll: true });
    });
    refresh();
}

function trim(ctx, text, width) {
    text = String(text);
    if (ctx.measureText(text).width <= width) return text;
    while (text && ctx.measureText(text + "…").width > width) text = text.slice(0, -1);
    return text + "…";
}

function row(node, id, label, value, click, visible = () => true) {
    const control = {
        name: "tf_" + id, type: "tagforge-v3", value: null, options: { serialize: false },
        computeSize: () => [340, visible() ? 22 : -4],
        draw(ctx, n, width, y) {
            if (!visible()) return;
            ctx.save();
            ctx.font = '12px "Microsoft YaHei", Arial, sans-serif';
            ctx.textBaseline = "middle";
            ctx.fillStyle = "#222"; ctx.strokeStyle = "#555";
            ctx.beginPath(); ctx.roundRect(15, y + 1, width - 30, 20, 10); ctx.fill(); ctx.stroke();
            ctx.fillStyle = "#999"; ctx.fillText("‹", 22, y + 11);
            ctx.fillStyle = "#aaa"; ctx.fillText(label, 35, y + 11);
            ctx.textAlign = "right"; ctx.fillStyle = "#ddd";
            ctx.fillText(trim(ctx, value(), width - 90 - ctx.measureText(label).width), width - 36, y + 11);
            ctx.fillStyle = "#999"; ctx.fillText("›", width - 22, y + 11);
            ctx.restore();
        },
        mouse(event) {
            if (!visible() || !["pointerdown", "mousedown"].includes(event.type)) return false;
            click(event); return true;
        }
    };
    node.addCustomWidget(control);
    return control;
}

function drawSwitch(ctx, width, y, label, enabled) {
    ctx.save();
    ctx.font = '12px "Microsoft YaHei", Arial, sans-serif';
    ctx.textBaseline = "middle";
    ctx.fillStyle = "#222"; ctx.strokeStyle = "#555";
    ctx.beginPath(); ctx.roundRect(15, y + 1, width - 30, 20, 10); ctx.fill(); ctx.stroke();
    ctx.fillStyle = "#aaa"; ctx.fillText(label, 25, y + 11);
    ctx.fillStyle = enabled ? "#4e8b76" : "#555";
    ctx.beginPath(); ctx.roundRect(width - 61, y + 4, 36, 14, 7); ctx.fill();
    ctx.fillStyle = "#ddd";
    ctx.beginPath(); ctx.arc(enabled ? width - 32 : width - 54, y + 11, 5, 0, Math.PI * 2); ctx.fill();
    ctx.restore();
}

function nativeSwitch(node) {
    const enabled = widget(node, "enabled");
    if (!enabled) return;
    enabled.draw = (ctx, n, width, y) => drawSwitch(ctx, width, y, "总开关", enabled.value);
    enabled.mouse = event => {
        if (!["pointerdown", "mousedown"].includes(event.type)) return false;
        enabled.value = !enabled.value;
        enabled.callback?.(enabled.value);
        node.graph?.change(); node.setDirtyCanvas(true, true);
        return true;
    };
}

function switchRow(node, id, label, getValue, change, visible) {
    const control = row(node, id, label, () => "", change, visible);
    control.draw = (ctx, n, width, y) => {
        if (!visible || visible()) drawSwitch(ctx, width, y, label, getValue());
    };
}

function listLoader(items) {
    return async (query, offset = 0) => {
        const tokens = query.split(/[,，]/).map(norm).map(t => t.trim()).filter(Boolean);
        const result = items.filter(item => tokens.every(token => norm([labelOf(item), item.option_group || "", ...(item.tags || []), ...(item.aliases || [])].join(" ")).includes(token)));
        return { total: result.length, items: result.slice(offset, offset + 80) };
    };
}

function setting(node, key, label, values, visible) {
    const options = Object.entries(values).map(([id, text]) => ({ id, label: text }));
    row(node, key, label, () => values[state(node)[key]], event => menu(event, label, {
        load: listLoader(options), selected: state(node)[key],
        choose: item => save(node, { ...state(node), [key]: item.id })
    }), visible);
}

function fieldVisible(node, category, meta, rootVisible) {
    if (!rootVisible()) return false;
    const current = state(node);
    const branch = category.module === "scene" ? current.scene_mode : current.outfit_mode;
    if (category.branch && category.branch !== branch) return false;
    if (category.color_for) {
        const parent = meta.categories.find(c => c.id === category.color_for);
        const field = current.fields[category.color_for] || { mode: "off" };
        if ((current.random_mode ?? "partial") === "manual" && field.mode === "off") return false;
        if (parent?.branch && parent.branch !== branch) return false;
        if (current.random_mode !== "full" && field.mode === "fixed") {
            const selected = parent?.options.filter(o => field.ids?.includes(o.id)) || [];
            if (selected.length && selected.every(o => o.color_exempt)) return false;
        }
    }
    return true;
}

function addFields(node, module, meta, rootVisible = () => true) {
    const casts = meta.cast_modes?.[module];
    const defaultCast = casts && Object.keys(casts)[0];
    const categories = meta.categories.filter(c => c.module === module);
    for (const category of categories) {
        // A field with no compatible option has no row, even if the field itself is unrestricted.
        const byCast = new Map();
        const options = () => {
            if (!casts) return category.options;
            const cast = state(node).cast ?? defaultCast;
            if (!Object.hasOwn(casts, cast)) return [];
            if (!byCast.has(cast)) byCast.set(cast, !category.casts || category.casts.includes(cast)
                ? category.options.filter(o => !o.casts || o.casts.includes(cast)) : []);
            return byCast.get(cast);
        };
        const get = () => state(node).fields[category.id] || { mode: "off" };
        const set = field => {
            const current = state(node);
            current.fields[category.id] = field;
            save(node, current);
        };
        row(node, category.id, category.label, () => {
            const field = get();
            const selected = options().filter(o => field.ids?.includes(o.id)).map(o => o.label).join("、");
            const mode = casts && field.mode === "fixed" && !selected ? "off" : field.mode;
            return displayedChoice(node, mode, selected);
        }, event => {
            const allowed = options(), field = get();
            menu(event, category.label, {
                load: listLoader(allowed),
                selected: field.mode === "fixed" ? allowed.find(o => field.ids?.includes(o.id))?.id ?? "off" : field.mode,
                specials: [
                    { id: "off", label: OFF, action: () => set({ mode: "off" }) },
                    { id: "random", label: RANDOM, action: () => set({ mode: "random" }) }
                ],
                choose: item => set({ mode: "fixed", ids: [item.id] })
            });
        }, () => (!casts || options().length > 0) && fieldVisible(node, category, meta, rootVisible));
    }
}

function artistControls(node, meta) {
    const source = () => state(node).artist_source || "anima";
    const currentArtist = () => state(node).artist || { mode: "off", id: "" };
    const setArtist = value => {
        const current = state(node);
        current.artist = value;
        save(node, current);
    };
    row(node, "artist_source", "画师来源", () => meta.artist_sources[source()] ?? "请选择画师来源", event => menu(event, "画师来源", {
        load: listLoader(Object.entries(meta.artist_sources).map(([id, label]) => ({ id, label }))),
        selected: source(),
        choose: item => {
            const current = state(node);
            current.artist_states ||= {};
            if (Object.hasOwn(meta.artist_sources, source())) current.artist_states[source()] = clone(currentArtist());
            current.artist_source = item.id;
            current.artist = clone(current.artist_states[item.id] || { mode: "off", id: "" });
            save(node, current);
            node.tfResolveLabels?.().catch(error => { node.properties.tf_error = error.message; });
        }
    }));
    const weights = () => state(node).artist_weights ?? meta.artist_weights_default;
    row(node, "artist_weights", "画师权重", weights, event => {
        app.canvas.prompt("画师权重", weights(), value => {
            save(node, { ...state(node), artist_weights: value });
        }, event);
    });
    row(node, "artist", "画师", () => {
        const selected = currentArtist();
        return displayedChoice(node, selected.mode, selected.label || selected.id);
    }, event => {
        const openedSource = source();
        menu(event, "画师", {
            load: (q, offset) => request("/artists", { source: openedSource, q, offset }),
            selected: currentArtist().mode === "fixed" ? currentArtist().id : currentArtist().mode,
            specials: [
                { id: "off", label: OFF, action: () => setArtist({ mode: "off", id: "" }) },
                { id: "random", label: RANDOM, action: () => setArtist({ mode: "random", id: "" }) }
            ],
            choose: item => { if (source() === openedSource) setArtist({ mode: "fixed", id: item.id, label: item.label }); }
        });
    });
    node.tfResolveLabels = async () => {
        const requestedSource = source(), selected = currentArtist();
        if (!Object.hasOwn(meta.artist_sources, requestedSource) || selected.mode !== "fixed" || !selected.id) return;
        const item = await request("/artist", { source: requestedSource, id: selected.id });
        if (source() !== requestedSource || currentArtist().id !== selected.id) return;
        const current = state(node);
        current.artist = { ...current.artist, label: item.label };
        widget(node, "selection").value = JSON.stringify(current);
        node.setDirtyCanvas(true, true);
    };
}


function characterControls(node, meta) {
    const isModel = () => state(node).profile !== "original";
    let selectedCharacter;
    const supports = key => {
        const current = state(node), char = current.character;
        if (current.profile === "original") return false;
        const mode = current.random_mode ?? "partial";
        if (mode === "full" || (mode === "partial" && char.mode !== "fixed") || char.mode === "random")
            return !!meta.profile_capabilities?.[current.profile]?.[key];
        if (char.mode !== "fixed" || selectedCharacter?.profile !== current.profile ||
            selectedCharacter.item.id !== char.selected_id) return false;
        const column = key === "full_appearance" ? "appearance_tags" : "clothing_tags";
        return !!selectedCharacter.item[column]?.length;
    };
    const setCharacter = changes => {
        const current = state(node);
        current.character = { ...current.character, ...changes };
        save(node, current);
    };
    row(node, "profile", "角色来源", () => meta.profile_labels[state(node).profile], event => menu(event, "角色来源", {
        load: listLoader(Object.entries(meta.profile_labels).map(([id, label]) => ({ id, label }))),
        selected: state(node).profile,
        choose: item => {
            const current = state(node);
            current.profile_states ||= {};
            if (current.profile !== "original") current.profile_states[current.profile] = clone(current.character);
            current.profile = item.id;
            if (item.id !== "original") current.character = clone(current.profile_states[item.id] || {
                version: 2, mode: "off", selected_id: "", series: "", series_mode: "off", query: "", gender: ""
            });
            save(node, current);
            node.tfResolveLabels?.().catch(error => { node.properties.tf_error = error.message; });
        }
    }));
    row(node, "series", "系列", () => {
        const char = charState(node);
        const label = char.series_label?.startsWith('未译名') ? '' : char.series_label;
        return displayedChoice(node, char.series_mode, label || char.series);
    }, event => menu(event, "系列", {
        load: (q, offset) => request("/series", { profile: state(node).profile, q, offset }),
        selected: charState(node).series_mode === "fixed" ? charState(node).series : charState(node).series_mode,
        specials: [
            { id: "off", label: OFF, action: () => setCharacter({ series: "", series_mode: "off", series_label: "" }) },
            { id: "random", label: RANDOM, action: () => setCharacter({ series: "", series_mode: "random", series_label: "", mode: "random", selected_id: "", selected_label: "" }) }
        ],
        choose: async item => {
            const current = state(node), char = current.character;
            let keep = false;
            if (char.mode === "fixed" && char.selected_id) {
                const selected = await request("/character", { profile: current.profile, id: char.selected_id });
                if (state(node).profile !== current.profile || charState(node).selected_id !== char.selected_id) return;
                keep = selected.series_id === item.id;
            }
            setCharacter({ series: item.id, series_mode: "fixed", series_label: labelOf(item), query: "",
                ...(keep ? {} : { selected_id: "", selected_label: "", mode: char.mode === "fixed" ? "off" : char.mode }) });
        }
    }), isModel);
    row(node, "character", "角色", () => {
        const char = charState(node);
        const label = char.selected_label?.startsWith('未译名') ? '' : char.selected_label;
        return displayedChoice(node, char.mode, label || char.selected_id);
    }, event => menu(event, "角色", {
        load: (q, offset) => request("/characters", { profile: state(node).profile, q, offset,
            series: charState(node).series_mode === "fixed" ? charState(node).series : "" }),
        selected: charState(node).mode === "fixed" ? charState(node).selected_id : charState(node).mode,
        specials: [
            { id: "off", label: OFF, action: () => setCharacter({ mode: "off" }) },
            { id: "random", label: RANDOM, action: () => setCharacter({ mode: "random", query: "", selected_id: "", selected_label: "" }) }
        ],
        choose: item => {
            selectedCharacter = { profile: state(node).profile, item };
            setCharacter({ mode: "fixed", selected_id: item.id, selected_label: labelOf(item), query: "",
                series: item.series_id, series_mode: "fixed", series_label: item.series_display });
        }
    }), isModel);
    switchRow(node, "full_appearance", "完整外观", () => !!state(node).full_appearance,
        () => save(node, { ...state(node), full_appearance: !state(node).full_appearance }), () => supports("full_appearance"));
    switchRow(node, "full_clothing", "完整服装", () => !!state(node).full_clothing,
        () => save(node, { ...state(node), full_clothing: !state(node).full_clothing }), () => supports("full_clothing"));
    switchRow(node, "appearance", "调整外观", () => state(node).appearance_enabled,
        () => save(node, { ...state(node), appearance_enabled: !state(node).appearance_enabled }), isModel);
    addFields(node, "appearance", meta, () => !isModel() || state(node).appearance_enabled);
    node.tfResolveLabels = async () => {
        const current = state(node), char = current.character;
        if (current.profile === "original") return;
        const [person, series] = await Promise.all([
            char.selected_id ? request("/character", { profile: current.profile, id: char.selected_id }) : null,
            char.series ? request("/series", { profile: current.profile, id: char.series }) : null
        ]);
        if (state(node).profile !== current.profile) return;
        const latest = charState(node), labels = {};
        if (person && latest.selected_id === char.selected_id) {
            selectedCharacter = { profile: current.profile, item: person };
            labels.selected_label = person.display;
        }
        if (series?.items[0] && latest.series === char.series) labels.series_label = labelOf(series.items[0]);
        if (Object.entries(labels).some(([key, value]) => latest[key] !== value)) setCharacter(labels);
        else resize(node);
    };
}

app.registerExtension({
    name: "TagForge.NativeV3",
    setup() {
        const style = element("link"); style.rel = "stylesheet";
        style.href = new URL("./tagforge.css?v=7", import.meta.url).href; document.head.append(style);
    },
    async beforeRegisterNodeDef(nodeType, nodeData) {
        if (nodeData.category !== "RainSounds/Wildcard" || !/^TagForge_[A-Z]/.test(nodeData.name)) return;
        metadata ||= request("/catalog");
        const meta = await metadata;
        const isPrompt = nodeData.name === "TagForge_Prompt";
        const isCharacter = nodeData.name === "TagForge_Character";
        const module = nodeData.name.slice(9).toLowerCase();
        const created = nodeType.prototype.onNodeCreated;
        nodeType.prototype.onNodeCreated = function () {
            created?.apply(this, arguments);
            this.properties ||= {};
            if (isPrompt) {
                const extra = widget(this, "extra");
                if (extra?.inputEl) extra.inputEl.placeholder = "补充标签";
                const preview = ComfyWidgets.STRING(this, "预览", ["STRING", { multiline: true }], app).widget;
                preview.options.serialize = false;
                preview.inputEl.readOnly = true;
                preview.inputEl.placeholder = "执行后显示合并结果";
                this.tfPreviewWidget = preview;
                return;
            }
            nativeSwitch(this);
            const hidden = widget(this, "selection");
            hidden.type = "tagforge-hidden";
            hidden.computeSize = () => [0, -4]; hidden.draw = () => {};
            const casts = meta.cast_modes?.[module];
            if (casts) {
                const options = Object.entries(casts).map(([id, label]) => ({ id, label }));
                const currentCast = () => state(this).cast ?? options[0].id;
                row(this, "cast", "参与者组合", () => casts[currentCast()] ?? "已停用，请重选", event => menu(event, "参与者组合", {
                    load: listLoader(options), selected: currentCast(),
                    choose: item => save(this, { ...state(this), ...(!Object.hasOwn(casts, currentCast()) ? { fields: {}, random_mode: "manual" } : {}), cast: item.id, cast_selected: true })
                }));
            }
            setting(this, "random_mode", "模式选择", meta.mode_labels);
            if (isCharacter) characterControls(this, meta);
            else {
                if (module === "clothing") setting(this, "outfit_mode", "穿搭方式", meta.outfit_modes);
                if (module === "scene") setting(this, "scene_mode", "场景类型", meta.scene_modes);
                if (module === "style") artistControls(this, meta);
                addFields(this, module, meta);
            }
            resize(this);
        };
        const serialize = nodeType.prototype.onSerialize;
        nodeType.prototype.onSerialize = function (info) {
            serialize?.apply(this, arguments);
            if (!isPrompt) {
                const named = { enabled: widget(this, "enabled").value, selection: widget(this, "selection").value };
                info.widgets_values_named = named;
                info.properties = { ...info.properties, tf_state: clone(named) };
            }
        };
        const configure = nodeType.prototype.configure;
        nodeType.prototype.configure = function (info) {
            let data = info;
            if (!isPrompt) {
                const named = info.widgets_values_named || info.properties?.tf_state;
                if (named?.selection) data = { ...info, widgets_values: [named.enabled ?? true, named.selection] };
            }
            const result = configure.call(this, data);
            if (this.properties.tf_last) this.properties.tf_last = clone(this.properties.tf_last);
            if (isPrompt) this.tfPreviewWidget.value = this.properties.tf_preview || "";
            else {
                resize(this);
                this.tfResolveLabels?.().catch(error => { this.properties.tf_error = error.message; });
            }
            return result;
        };
        const execute = nodeType.prototype.onExecuted;
        nodeType.prototype.onExecuted = function (message) {
            execute?.apply(this, arguments);
            if (message.tagforge?.[0]) this.properties.tf_last = message.tagforge[0];
            if (isPrompt && message.text) {
                this.properties.tf_preview = message.text.join("\n");
                this.tfPreviewWidget.value = this.properties.tf_preview;
            }
            this.setDirtyCanvas(true, true);
        };
        const remove = nodeType.prototype.onRemoved;
        nodeType.prototype.onRemoved = function () { activeMenu?.close(); remove?.apply(this, arguments); };
    }
});
